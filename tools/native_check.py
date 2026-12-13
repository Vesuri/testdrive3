#!/usr/bin/env python3
"""A native replacement against the original, call by call (open work 3; make native-check).

The host image (build/host/td3.elf, `make host`) driven by host-play's keys: at every call of
an annotations/hle.csv row whose hook has a native path (NATIVE: the service, the byte that
turns the native path on, off in the host image, and the host-only plant byte), the original
runs from the range's first instruction to the return to its caller (the 68k return address
on the stack at the first, the range's exits all leaving through the caller's return); the guest state is then put back
as it was at the first (every 68k register, guest RAM and the state block above it) and the
range runs again with the native path on, to the same return; both ends must agree: the guest registers (AX, CX, DX,
BX, SI, DI low words; SP and BP mirrored in d4/d5; the segment bases a1-a3, a6, a7) and every
guest byte but the dead stack below SS:SP and the lazy flag bytes. The original's end is the
state kept. Interrupts are held while a call is checked (a harness sync: the sync build takes
them at the original's poll points, which the native path has none of) and posted after; a call
entered with one already pending is left to the original, counted.

NATIVE CHECK PASS needs every call compared equal, the native path taken at each (its counter
risen; for a service in DECLINES, which may decline a call before any store, a declined call is
the original run again, still compared and counted; for one in MULTI, a range inside its
routine's loop entered again before the caller's return, risen by one or more) and at least --min calls; with --plant (the plant byte set: the native path's own
defect) the check must part: exit 0 then only if it does (NATIVE CHECK PLANT CAUGHT).
"""
from __future__ import annotations

import argparse
import csv
import os
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tools'))
import host_play  # noqa: E402
from host_play import U  # noqa: E402

# service: (the byte that turns the native path on, its counter, the plant byte)
NATIVE = {
    'depth_sort': ('port_sort_native', 'port_sorts', 'port_sort_plant'),
    'projection': ('port_proj_native', 'port_projs', 'port_proj_plant'),
    'span_fill': ('port_span_native', 'port_spans', 'port_span_plant'),
    'pair_search': ('port_pair_native', 'port_pairs', 'port_pair_plant'),
}
DECLINES = {'span_fill', 'pair_search'}   # the OR fill's calls; an object with no lower one
# Entered more than once to the caller's return (a range inside its routine's loop): the
# counter rises by at least one, or not at all for a call whose every entry declined.
MULTI = {'pair_search'}
REGS = ['d0', 'd1', 'd2', 'd3', 'd4', 'd5', 'd6', 'd7', 'a0', 'a1', 'a2', 'a3', 'a4', 'a5', 'a6', 'a7']
GUEST16 = {'d0': 'AX', 'd1': 'CX', 'd2': 'DX', 'd3': 'BX', 'd4': 'SP^7FFF', 'd5': 'BP^7FFF',
           'a4': 'SI', 'a5': 'DI'}
FULL = ['a1', 'a2', 'a3', 'a6', 'a7']
TOP = host_play.TOP
LO = TOP - host_play.GUEST_BYTES + 1    # guest linear GUEST_BYTES-1
STATE = 17                              # rt_guest[1..16]: segments, then the flag bytes
FLAGS = range(10, 17)                   # G_TF..G_CCR: lazy, not compared
DEAD = 0x20


def row(service):
    with open(ROOT / 'annotations/hle.csv', newline='') as f:
        for r in csv.DictReader(f):
            if r['service'] == service:
                return r['module'], int(r['first'], 16), int(r['last'], 16)
    raise SystemExit(f'native_check: no hle.csv row {service}')


def resume_label(syms, first, last):
    """The label of the instruction after the range (the generated T_ labels are offsets)."""
    labs = sorted(int(k[2:], 16) for k in syms if k.startswith('T_') and len(k) == 7
                  and all(c in '0123456789ABCDEF' for c in k[2:]))
    nxt = [x for x in labs if x > last]
    return f'T_{nxt[0]:05X}'


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--service', default='depth_sort', choices=sorted(NATIVE))
    ap.add_argument('--keys', required=True, help="host-play's key script")
    ap.add_argument('--until', default='T_0794A#260')
    ap.add_argument('--min', type=int, default=200, help='calls needed')
    ap.add_argument('--budget', type=int, default=4_000_000_000)
    ap.add_argument('--plant', action='store_true')
    ap.add_argument('--debug', action='store_true')
    a = ap.parse_args()
    mod, first, last = row(a.service)
    on, counter, plant = NATIVE[a.service]
    h = host_play.Host(host_play.ELF, host_play.TREE, 40_000)
    e, s = h.e, h.syms
    entry_lab = f'T_{first:05X}'
    res_lab = resume_label(s, first, last)
    entry, resume = s[entry_lab], s[res_lab]
    if e.read(s[on], 1) != b'\0':
        print(f'NATIVE CHECK FAIL: {on} is not 0 in the host image')
        return 1
    e.write(s[plant], b'\1' if a.plant else b'\0')
    st = dict(phase=0, calls=0, bad=None, sizes=[], held=[], pending=0, declined=0, exits={False: 0, True: 0})
    post = host_play.Host.post

    def held_post(self, vector):
        if st['phase']:
            st['held'].append(vector)
        else:
            post(self, vector)

    host_play.Host.post = held_post

    def snap():
        return [h.r(n) for n in REGS], bytes(e.read(LO, TOP + STATE - LO + 1))

    def count():
        return struct.unpack('>I', bytes(e.read(s[counter], 4)))[0]

    def compare(o, n):
        (ro, mo), (rn, mn) = o, n
        diff = []
        for i, name in enumerate(REGS):
            if name in GUEST16 and (ro[i] ^ rn[i]) & 0xFFFF:
                diff.append(f'{GUEST16[name]} {ro[i] & 0xFFFF:04X}/{rn[i] & 0xFFFF:04X}')
            elif name in FULL and ro[i] != rn[i]:
                diff.append(f'{name} {ro[i]:08X}/{rn[i]:08X}')
        ss = struct.unpack('>H', mo[TOP + 3 - LO:TOP + 5 - LO])[0]
        sp = (ro[REGS.index('d4')] & 0xFFFF) ^ 0x7FFF
        lin = ss * 16 + sp
        dead = range(TOP - (lin - 1) - LO, TOP - (lin - DEAD) - LO + 1)
        flags = range(TOP + FLAGS.start - LO, TOP + FLAGS.stop - LO)
        if mo != mn:
            for c in range(0, len(mo), 4096):
                if mo[c:c + 4096] == mn[c:c + 4096]:
                    continue
                for k in range(c, min(c + 4096, len(mo))):
                    if mo[k] != mn[k] and k not in dead and k not in flags:
                        L = TOP - (k + LO)
                        what = f'L{L:05X}' if L >= 0 else f'state+{-L}'
                        diff.append(f'{what} {mo[k]:02X}/{mn[k]:02X}')
                        if len(diff) > int(os.environ.get("NATIVE_DIFF_MAX", "12")):
                            return diff
        return diff

    @U.CODE_CB
    def at_resume(uc, addr, size, user):
        if st['phase'] and h.r('a7') != st['a7']:
            return
        if st['phase'] == 1:
            st['out'] = snap()
            regs, mem = st['in']
            e.write(LO, mem)
            for n, v in zip(REGS, regs):
                e.reg_write(U.M68K[n], v)
            e.write(s[on], b'\1')
            st['count'] = count()
            st['phase'] = 2
            e.reg_write(U.M68K['pc'], entry)
        elif st['phase'] == 2:
            got = snap()
            e.write(s[on], b'\0')
            st['calls'] += 1
            if count() == st['count'] and a.service in DECLINES:
                st['declined'] += 1
                diff = compare(st['out'], got)
                if diff:
                    st['bad'] = f'call {st["calls"]} (declined): ' + ', '.join(diff)
            elif count() != st['count'] + 1 and not (a.service in MULTI and count() > st['count']):
                st['bad'] = f'call {st["calls"]}: the native path not taken'
            else:
                diff = compare(st['out'], got)
                if diff:
                    st['bad'] = f'call {st["calls"]}: ' + ', '.join(diff)
            ro = st['out'][0]
            if a.service == 'depth_sort':   # which exit: SI back at the start, AX start+4: the bound's
                st['exits'][(ro[REGS.index('a4')] - ro[REGS.index('d0')] + 4) & 0xFFFF == 0] += 1
            regs, mem = st['out']
            e.write(LO, mem)
            for n, v in zip(REGS, regs):
                e.reg_write(U.M68K[n], v)
            st['phase'] = 0
            for v in st['held']:
                post(h, v)
            st['held'] = []
            if st['bad']:
                e.stop()

    rets = {}

    @U.CODE_CB
    def at_entry(uc, addr, size, user):
        if st['phase'] == 0 and st['bad'] is None:
            if e.read(host_play.G_IRQ, 1) != b'\0':
                st['pending'] += 1      # an interrupt the original takes inside: not compared
                return
            st['in'] = snap()
            st['phase'] = 1
            a7 = h.r('a7')
            st['a7'] = a7 + 4
            ret = struct.unpack('>I', bytes(e.read(a7, 4)))[0]
            if ret not in rets:
                rets[ret] = e.hook_range(U.HOOK_CODE, at_resume, ret, ret)
            if a.debug:
                regs, mem = st['in']
                ss = struct.unpack('>H', mem[TOP + 3 - LO:TOP + 5 - LO])[0]
                es = struct.unpack('>H', mem[TOP + 5 - LO:TOP + 7 - LO])[0]
                sp = (regs[REGS.index('d4')] & 0xFFFF) ^ 0x7FFF
                g = lambda L: struct.unpack('>H', mem[TOP - L - 1 - LO:TOP - L + 1 - LO])[0]
                if a.service == 'span_fill':
                    ds = struct.unpack('>H', mem[TOP + 1 - LO:TOP + 3 - LO])[0]
                    v = {o: g(ds * 16 + o) for o in (0x9086, 0xBA50, 0xBA45, 0xBA75, 0xBA77, 0xBA79,
                                                    0xBA4E, 0xBA65, 0xBA67, 0xBA69, 0xBA63)}
                    print(f'call {st["calls"] + 1}: si={regs[REGS.index("a4")] & 0xFFFF:04X} '
                          f'bp={(regs[REGS.index("d5")] & 0xFFFF) ^ 0x7FFF:04X} '
                          + ' '.join(f'[{o:04X}]={x:04X}' for o, x in v.items()))
                    return
                end, start = g(ss * 16 + sp + 2), g(ss * 16 + sp + 4)
                keys = [g(es * 16 + o) for o in range(start, end + 2, 2)]
                print(f'call {st["calls"] + 1}: es={es:04X} start={start:04X} end={end:04X} '
                      f'cx={regs[1] & 0xFFFF:04X} keys={" ".join(f"{k:04X}" for k in keys[:40])}')

    e.hook_range(U.HOOK_CODE, at_entry, entry, entry)
    h.hooks = [at_entry, at_resume]
    keys = [tuple(k.split('=', 1)) for k in a.keys.split(',') if k]
    h.run(keys, a.until, a.budget)
    tag = f'{a.service} ({mod} {entry_lab}..{last:05X}, resume {res_lab})'
    if st['bad'] is None and not h.reached:
        print(f'NATIVE CHECK FAIL {tag}: {a.until} not reached ({h.stop_why or h.exit})')
        return 1
    if a.plant:
        if st['bad']:
            print(f'NATIVE CHECK PLANT CAUGHT {tag}: {st["bad"]}')
            return 0
        print(f'NATIVE CHECK PLANT MISSED {tag}: {st["calls"]} calls equal')
        return 1
    if st['bad']:
        print(f'NATIVE CHECK FAIL {tag}: {st["bad"]}')
        return 1
    if st['calls'] - st['declined'] < a.min:
        print(f'NATIVE CHECK FAIL {tag}: {st["calls"]} calls, fewer than {a.min}')
        return 1
    print(f'NATIVE CHECK PASS {tag}: {st["calls"]} calls, the native path equal to the original '
          f'in every register and guest byte ({st["pending"]} with an interrupt pending at entry '
          f'left to the original' + (f'; {st["exits"][False]} left by a pass without a swap, '
          f'{st["exits"][True]} by the bound' if a.service == 'depth_sort' else '')
          + (f'; {st["declined"]} declined, the original run again' if a.service in DECLINES else '') + ')')
    return 0


if __name__ == '__main__':
    sys.exit(main())
