#!/usr/bin/env python3
"""Map the driving pass on the host image (open work 2): make pass-map.

host-play's free run (the bypass, out of Park, up-arrow taps; --keys) to the visit START of
the loop head 078C:008A (image 0794A), then PASSES passes with every guest instruction (the
image's per-instruction labels T_xxxxx) and every guest memory access attributed to the call
path it ran under, up to DEPTH calls deep: a shadow stack of the call sites, a frame ending
when the guest SP (d4, mirrored: offset ^ 7FFFh, translator/lower.py) is back at its value
before the call; an interrupt handler's instructions (IRQ0 0C15:10E6, IRQ1 0C15:0E96) to the
handler, from its entry until the SP is back above the interrupt's frame (an iret, or the
BIOS's when the handler chains it). Each byte's last writer gives the edges writer -> reader,
with the passes between them.

At every pass head it keeps the SP, whether SS is DS (a2 and a3, translator/lower.py
SEGBASE) and the main level's lowest SP in the pass; with --dgroup ADDR also the 64 KiB at
linear ADDR (make render-seam's values).

Writes tmp/work/pass-map/map.json (or --out) and prints the call tree (instructions, bytes written, VRAM
bytes) and the edges read in a later pass. PASS MAP PASS needs: every pass mapped and every
pass head reached with an empty shadow stack; the route's known calls at their sites (the race
clock 0EA0:00BC from 156B0, the steering 096F:0000 from 156C5, the frame copy's 0C15:13D6 from
07B45 with frame_copy 0C15:15B3 under it); the frame copy writing VRAM and reading at least
as many bytes; no interrupt handler writing VRAM. --plant also checks that the SP read
unmirrored, interrupts ended only at a guest iret and the translated blocks kept unflushed
(the memory hooks then miss them) each fail.
"""
from __future__ import annotations

import argparse
import collections
import json
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / 'tools')]
import host_play as HP  # noqa: E402
import uc as U  # noqa: E402
from translator import emit  # noqa: E402

MOD = 'TD3.EXE'
HEAD = 0x0794A
IRQS = {0x0D236: 'irq0', 0x0CFE6: 'irq1'}
VRAM = (0xA0000, 0xAFFFF)
# (path, callee): the race clock 0EA0:00BC, the steering 096F:0000, the frame copy's call
KNOWN = (('07AFA/156B0', 0x0EABC), ('07AFA/156C5', 0x096F0), ('07B45', 0x0D526))
FRAME_COPY = 0x0D703
OUT = ROOT / 'tmp/work/pass-map'
PLANTS = ('sp', 'iret', 'noflush')


class Fail(Exception):
    pass


def ranges(s):
    r = []
    for x in sorted(s):
        if r and x == r[-1][1] + 1:
            r[-1][1] = x
        else:
            r.append([x, x])
    return r


def vram_bytes(rs):
    return sum(min(b, VRAM[1]) - max(a, VRAM[0]) + 1 for a, b in rs if b >= VRAM[0] and a <= VRAM[1])


def run(keys: str, start: int, passes: int, depth: int, plant: str | None,
        dgroup: int | None = None):
    insns = emit.Program().units[MOD].insns
    h = HP.Host(HP.ELF, HP.TREE, 40_000)
    st = h.run([tuple(k.split('=', 1)) for k in keys.split(',') if k], f'T_{HEAD:05X}#{start}',
               3_000_000_000)
    if not h.reached:
        raise Fail(f'PASS MAP / HEAD {start} NOT REACHED ({h.stop_why or st})')
    byaddr = collections.defaultdict(list)
    for k, v in h.syms.items():
        if re.fullmatch(r'T_[0-9A-F]{5}', k):
            byaddr[v].append(int(k[2:], 16))
    for v in byaddr.values():
        v.sort()
    mirror = 0 if plant == 'sp' else 0x7FFF
    S = dict(irq=None, irq_sp=0, pending=False, pass_=0, unwound=0, copy=0, sp_min=0xFFFF)
    heads = []   # each pass head: the SP, SS equal to DS (a2 and a3, translator/lower.py SEGBASE)
    stack, paths = [], [()]
    lastw, edges = {}, collections.defaultdict(set)
    rec = []

    def new():
        return collections.defaultdict(lambda: {'n': 0, 'callee': None, 'r': set(), 'w': set()})
    cur = [new()]

    def setpaths():
        t = tuple(f'{x:05X}' for x, _ in stack[:depth])
        paths[:] = [t[:k] for k in range(len(t) + 1)]

    @U.CODE_CB
    def code(e, addr, size, user):
        offs = byaddr.get(addr)
        if not offs:
            return
        for o in offs:
            c = cur[0]
            sp = (h.e.reg_read(U.M68K['d4']) & 0xFFFF) ^ mirror
            if S['irq'] and plant != 'iret' and sp >= S['irq_sp']:
                S['irq'] = None
            if o in IRQS and S['irq'] is None:
                S['irq'], S['irq_sp'] = (IRQS[o],), sp + 6
            if S['irq']:
                c[S['irq']]['n'] += 1
                if insns[o].op == 'iret':
                    S['irq'] = None
                continue
            if o == HEAD:
                if S['pass_'] >= 1:
                    heads[-1]['sp_min'] = S['sp_min']
                a3, a6 = h.e.reg_read(U.M68K['a3']), h.e.reg_read(U.M68K['a6'])
                heads.append({'sp': sp, 'ss_is_ds': h.e.reg_read(U.M68K['a2']) == a3,
                              'a3': a3 & 0xFFFFFFFF, 'a6': a6 & 0xFFFFFFFF})
                if dgroup is not None:
                    heads[-1]['dgroup'] = h.guest(dgroup, 0x10000).hex()
                S['sp_min'] = sp
                if stack:
                    S['unwound'] += 1
                    stack.clear()
                    setpaths()
                S['pass_'] += 1
                if S['pass_'] > 1:
                    rec.append(c)
                    c = cur[0] = new()
                if S['pass_'] > passes:
                    h.e.stop()
                    return
            S['sp_min'] = min(S['sp_min'], sp)
            if stack and sp >= stack[-1][1]:
                while stack and sp >= stack[-1][1]:
                    stack.pop()
                setpaths()
            if S['pending']:
                S['pending'] = False
                if len(stack) <= depth:
                    c[paths[-1]]['callee'] = o
            if o == FRAME_COPY and S['pass_'] >= 1 and paths[1:2] == [('07B45',)]:
                S['copy'] += 1
            for q in paths:
                c[q]['n'] += 1
            i = insns[o]
            if i.op.startswith('call'):
                stack.append((o, sp))
                setpaths()
                S['pending'] = True

    def who():
        return [S['irq']] if S['irq'] else paths

    @U.MEM_CB
    def rd(e, kind, addr, size, value, user):
        lin = HP.TOP - addr - size + 1
        q = who()
        for x in q:
            cur[0][x]['r'].update(range(lin, lin + size))
        me = q[-1]
        for b in range(lin, lin + size):
            w = lastw.get(b)
            if w is not None and w[0] != me:
                edges[(w[0], me, S['pass_'] - w[1])].add(b)
        return True

    @U.MEM_CB
    def wr(e, kind, addr, size, value, user):
        lin = HP.TOP - addr - size + 1
        q = who()
        for x in q:
            cur[0][x]['w'].update(range(lin, lin + size))
        for b in range(lin, lin + size):
            lastw[b] = (q[-1], S['pass_'])
        return True

    lo, hi = min(byaddr), max(byaddr)
    h.e.hook_range(U.HOOK_CODE, code, lo, hi)
    h.e.hook_range(U.HOOK_MEM_READ, rd, HP.BLOCK, HP.TOP)
    h.e.hook_range(U.HOOK_MEM_WRITE, wr, HP.BLOCK, HP.TOP)
    if plant != 'noflush':
        h.e.flush()
    pc, ticks = h.r('pc'), 0
    while S['pass_'] <= passes:          # host_play.Host.run's loop, resumed
        h.e.start(pc, 0xFFFFFFFF, count=h.tick)
        if h.exit is not None or h.stop_why:
            raise Fail(f'PASS MAP / STOPPED IN PASS {S["pass_"]}: {h.stop_why or h.exit}')
        pc = h.r('pc')
        if h.divisor:
            ticks += 1
            h.post(8)
            if ticks % 2 == 0:
                f = int.from_bytes(h.mem(h.syms['rt_fields'], 4), 'big')
                h.e.write(h.syms['rt_fields'], ((f + 1) & 0xFFFFFFFF).to_bytes(4, 'big'))
        h.key_fill()
    tree = [{'/'.join(k): {'n': v['n'], 'callee': v['callee'], 'r': ranges(v['r']),
                           'w': ranges(v['w'])} for k, v in pr.items()} for pr in rec]
    return {'start': start, 'passes': tree, 'unwound': S['unwound'], 'copy': S['copy'],
            'heads': heads[:-1],
            'edges': [['/'.join(a), '/'.join(b), g, ranges(v)] for (a, b, g), v in edges.items()]}


def check(m, passes: int) -> list[str]:
    bad = []
    if len(m['passes']) != passes:
        bad.append(f'{len(m["passes"])} passes mapped of {passes}')
    if m['unwound']:
        bad.append(f'{m["unwound"]} pass heads reached with calls open')
    if m['copy'] < len(m['passes']):
        bad.append(f'frame_copy reached {m["copy"]} times under 07B45 in {len(m["passes"])} passes')
    for k, pr in enumerate(m['passes']):
        for path, callee in KNOWN:
            got = pr.get(path, {}).get('callee')
            if got != callee:
                bad.append(f'pass {k}: {path} calls {got if got is None else hex(got)}, not {callee:#x}')
        fc = pr.get('07B45', {'w': [], 'r': []})
        v, r = vram_bytes(fc['w']), sum(b - a + 1 for a, b in fc['r'])
        if not v or r < v:
            bad.append(f'pass {k}: the frame copy writes {v} VRAM bytes and reads {r}')
        for q, x in pr.items():
            if q.startswith('irq') and vram_bytes(x['w']):
                bad.append(f'pass {k}: {q} writes {vram_bytes(x["w"])} VRAM bytes')
    return bad


def report(m, depth_shown: int = 3, least: int = 500):
    for k, pr in enumerate(m['passes']):
        irq = {q: v['n'] for q, v in pr.items() if q.startswith('irq')}
        print(f'pass {m["start"] + k}: {pr[""]["n"]:,} instructions at the main level, '
              f'interrupts {irq}')
        for key, v in sorted(pr.items()):
            d = key.count('/') + 1 if key else 0
            if key.startswith('irq') or d > depth_shown or (d > 1 and v['n'] < least):
                continue
            c = f'{v["callee"]:05X}' if v['callee'] is not None else '-'
            print(f'  {"  " * d}{key.split("/")[-1] or "pass":5} -> {c}  {v["n"]:7,}  '
                  f'written {sum(b - a + 1 for a, b in v["w"]):6,}  VRAM {vram_bytes(v["w"]):6,}')
    later = collections.defaultdict(collections.Counter)
    for w, r, g, rs in m['edges']:
        a, b = '/'.join(w.split('/')[:3]) or 'loop', '/'.join(r.split('/')[:3]) or 'loop'
        if g >= 1 and a != b:
            later[a][b] += sum(y - x + 1 for x, y in rs)
    print('read in a later pass (writer -> reader: bytes):')
    for a in sorted(later):
        print(f'  {a} -> ' + ', '.join(f'{b}: {n}' for b, n in later[a].most_common(8)))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--keys', required=True, help="host-play's key script")
    ap.add_argument('--start', type=int, default=150)
    ap.add_argument('--passes', type=int, default=4)
    ap.add_argument('--depth', type=int, default=4)
    ap.add_argument('--plant', choices=PLANTS)
    ap.add_argument('--quiet', action='store_true')
    ap.add_argument('--dgroup', type=lambda x: int(x, 0),
                    help='also keep the 64 KiB at this linear address at every pass head')
    ap.add_argument('--out', type=Path, help='the map file (default tmp/work/pass-map/map.json)')
    a = ap.parse_args()
    t0 = time.monotonic()
    try:
        m = run(a.keys, a.start, a.passes, a.depth, a.plant, a.dgroup)
    except Fail as e:
        print(e)
        return 1
    OUT.mkdir(parents=True, exist_ok=True)
    (a.out or OUT / (f'map-{a.plant}.json' if a.plant else 'map.json')).write_text(json.dumps(m))
    if not a.quiet:
        report(m)
    bad = check(m, a.passes)
    print(f'{time.monotonic() - t0:.0f} s')
    if bad:
        print('PASS MAP FAIL' + (f' (plant {a.plant})' if a.plant else '') + ':\n  ' + '\n  '.join(bad[:12]))
        return 1
    print(f'PASS MAP PASS: passes {a.start}-{a.start + a.passes - 1}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
