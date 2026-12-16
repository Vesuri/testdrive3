#!/usr/bin/env python3
"""The drawing left out of alternate passes (open work 2f): make skip-draw.

The host image (build/host/td3.elf, `make host`) run freely as tools/host_play.py runs it
(IRQ0 by instruction count, the frame cap on, the same keys), twice: a control, and a run that
steps over the drawing calls of annotations/render-calls.csv in every other pass from --start
(the PC moved from the call's label to the next instruction's: every drawing site is a call
without arguments, or `push cs` and a near call, so the stack is as the call leaves it; the
control checks that SP at each resume label equals SP at its start label). Guest RAM is
compared at every visit of the driving loop's head T_0794A after --start, less the frame
buffer (the frame copy's source, linear 7EDB0h-8546Fh at its tallest), VRAM, the stack below
the head's SP and the interrupt delivery's frames, the generator's discarded result in the
loop's frame, and the bytes declared as drawing scratch in
annotations/render-scratch.csv. The generator's long word DGROUP:00D2 steps once a wait
iteration, so it follows the pass's speed: the skipping run takes the control's at every head
(a harness sync).

In a skipped pass the side effects of annotations/render-effects.csv stand in for the calls
stepped over: at each resume label the control's values there of the bytes its site's
calls are listed as writing for the world (a harness sync, as the generator's), so equal heads
show the list complete: nothing else the drawing does, in memory or registers, reaches the
world.

The world reads the ticks a pass took (DGROUP:B6C2: the steering at 096F:112A, the race clock
at 0E0A:0C3E, 078C:043A), which the frame cap holds at 29 unless a pass runs longer (the message
box's wait): a pass whose B6C2 differs between the runs is reported as such, its world then
following the time and not the drawing.

SKIP DRAW PASS needs B6C2 equal and every compared head equal and the skip seen in every skipped pass (each
start label reached). --plant ROW leaves one row of render-effects.csv (by its offset) unsynced:
it must fail.
"""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tools'))
import host_play  # noqa: E402
import uc as U  # noqa: E402

HEAD = 'T_0794A'
DGROUP = 0x2C120
# (start label, resume label, the frame paths it steps over): 078C:0249, the dashboard's four
# calls (078C:0267-0274), the frame copy's call, 0E0A:33D2-33D5, 33DF, 33E2-33E5, 078C:04BA-04BB.
SITES = (
    ('07B09', '07B0E', ('07B09',)),
    ('07B27', '07B37', ('07B28', '07B2C', '07B30', '07B34')),
    ('07B45', '07B4A', ('07B45',)),
    ('11472', '11478', ('07AFA/1576C/11472', '07AFA/1576C/11475')),
    ('1147F', '11482', ('07AFA/1576C/1147F',)),
    ('11482', '11488', ('07AFA/1576C/11482', '07AFA/1576C/11485')),
    ('07D7A', '07D7E', ('07B03/07D7B', '07B13/07D7B', '07B4F/07D7B')),
)
CALLS = ROOT / 'annotations/render-calls.csv'
EFFECTS = ROOT / 'annotations/render-effects.csv'
SCRATCH = ROOT / 'annotations/render-scratch.csv'
FRAME_BUFFER = (0x7EDB0, 0x8546F)
GENERATOR = (0x00D2, 4)               # DGROUP:00D2, 0000:0F30's long word (source inventory)
PASS_TICKS = 0xB6C2                   # DGROUP:B6C2, the ticks since the previous pass
RESULT = (0xF822, 0xF823)             # the driving loop's [bp-2] (BP F824): 078C:029A and 0330
                                      # store the generator's result there, never read
STACK = (0xF700, 0xF81D)              # DGROUP below the head's SP F81E: the main level's frames
                                      # (lowest F7D6) and an interrupt's under them
IRQ_FRAMES = (0xB7F00, 0xB7FFF)       # the interrupt delivery's frames
VRAM = (0xA0000, 0xAFFFF)


def check_sites():
    """Every frame path of render-calls.csv stepped over by exactly one site."""
    with open(CALLS) as f:
        frame = {r['path'] for r in csv.DictReader(f) if r['role'] == 'frame'}
    covered = [p for _, _, ps in SITES for p in ps]
    if sorted(covered) != sorted(frame):
        raise SystemExit(f'skip draw: the sites cover {sorted(set(covered) ^ frame)} unlike '
                         f'{CALLS.name}')


def effects(plant):
    """{site's start label: [linear addresses of the effect bytes its calls write]}"""
    out = {a: [] for a, _, _ in SITES}
    with open(EFFECTS) as f:
        for r in csv.DictReader(f):
            if r['offset'] == plant:
                continue
            o = r['offset']
            base = int(o[1:], 16) if o.startswith('L') else DGROUP + int(o, 16)
            site = [a for a, _, ps in SITES
                    if any(r['writer'] == p or r['writer'].startswith(p + '/') for p in ps)]
            if len(site) != 1:
                raise SystemExit(f'skip draw: effect {r["writer"]} {o} under {len(site)} sites')
            out[site[0]] += range(base, base + int(r['size']))
    return out


def excluded():
    out = [FRAME_BUFFER, VRAM, (DGROUP + STACK[0], DGROUP + STACK[1]), IRQ_FRAMES,
           (DGROUP + RESULT[0], DGROUP + RESULT[1])]
    if SCRATCH.exists():
        with open(SCRATCH) as f:
            for r in csv.DictReader(f):
                o = r['offset']
                a = int(o[1:], 16) if o.startswith('L') else DGROUP + int(o, 16)
                out.append((a, a + int(r['size']) - 1))
    return out


def run(keys, start, passes, budget, skip: bool, eff, sync=None, vals=None, every=2, on_head=None):
    h = host_play.Host(host_play.ELF, host_play.TREE, 40_000)
    S = dict(n=0, sp={}, bad=[], seen=set(), occ={})
    vals = {} if vals is None else vals
    heads = []
    sites = [(h.syms[f'T_{a}'], h.syms[f'T_{b}'], a) for a, b, _ in SITES]
    starts = {s: (r, name) for s, r, name in sites}
    resumes = {r: name for s, r, name in sites}

    def skipping():
        k = S['n'] - start
        return skip and 0 < k <= passes and k % every != 0

    @U.CODE_CB
    def head(uc, addr, size, user):
        S['n'] += 1
        k = S['n'] - start
        if sync and 0 < k <= passes + 1:
            # The generator steps once a wait iteration, so its state follows the machine's
            # speed (source inventory): the control's at every head, a harness sync.
            g = DGROUP + GENERATOR[0]
            h.e.write(host_play.TOP - (g + GENERATOR[1] - 1), sync[k - 1][g:g + GENERATOR[1]][::-1])
        if 0 < k <= passes + 1:
            heads.append(h.guest(0, host_play.GUEST_BYTES) if on_head is None else on_head(h))
        S['occ'] = {}
        if skipping():
            S['seen'].add(S['n'])

    @U.CODE_CB
    def site(uc, addr, size, user):
        sp = h.r('a7')
        if addr in starts:
            r, name = starts[addr]
            if skipping():
                while True:     # a resume label that starts another site (33DF, then 33E2)
                    occ = S['occ'][name] = S['occ'].get(name, 0) + 1
                    for x, v in zip(eff[name], vals.get((S['n'], name, occ), b'')):
                        h.e.write(host_play.TOP - x, bytes([v]))
                    if r not in starts:
                        break
                    r, name = starts[r]
                h.e.reg_write(U.M68K['pc'], r)
                if h.r('pc') == r:
                    S.setdefault('hit', set()).add((S['n'], name))
                return
            S['sp'][name] = sp
        if addr in resumes and not skipping():
            name = resumes[addr]
            if name in S['sp'] and S['sp'].pop(name) != sp:
                S['bad'].append(f'pass {S["n"]}: SP at the resume of {name} unlike its start')
            if not skip and eff[name]:
                occ = S['occ'][name] = S['occ'].get(name, 0) + 1
                vals[(S['n'], name, occ)] = bytes(h.guest(x, 1)[0] for x in eff[name])

    h.e.hook_range(U.HOOK_CODE, head, h.syms[HEAD], h.syms[HEAD])
    for s, r, _ in sites:
        h.e.hook_range(U.HOOK_CODE, site, s, s)
        h.e.hook_range(U.HOOK_CODE, site, r, r)
    h.hooks = getattr(h, 'hooks', []) + [head, site]
    h.run(keys, f'{HEAD}#{start + passes + 1}', budget)
    if not h.reached:
        why = h.stop_why or (f'plat_exit({h.exit})' if h.exit is not None else 'budget spent')
        raise SystemExit(f'skip draw: {HEAD}#{start + passes + 1} not reached '
                         f'({"skipping" if skip else "control"}): {why}')
    S['vals'] = vals
    return heads, S


def runs(xs):
    r = []
    for x in xs:
        if r and x == r[-1][1] + 1:
            r[-1][1] = x
        else:
            r.append([x, x])
    return r


def name(a):
    return f'{a - DGROUP:04X}' if DGROUP <= a < DGROUP + 0x10000 else f'L{a:05X}'


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--keys', required=True, help="host-play's key script")
    ap.add_argument('--start', type=int, default=150)
    ap.add_argument('--passes', type=int, default=40)
    ap.add_argument('--budget', type=int, default=3_000_000_000)
    ap.add_argument('--plant', help='an offset of render-effects.csv left unsynced')
    a = ap.parse_args()
    check_sites()
    keys = [tuple(k.split('=', 1)) for k in a.keys.split(',') if k]
    ctl, cs = run(keys, a.start, a.passes, a.budget, False, effects(None))
    got, gs = run(keys, a.start, a.passes, a.budget, True, effects(a.plant), sync=ctl,
                  vals=cs['vals'])
    bad = cs['bad'] + gs['bad']
    want = {a.start + k for k in range(1, a.passes + 1, 2)}
    if gs['seen'] != want:
        bad.append(f'skipped passes {sorted(gs["seen"])[:4]}... unlike {sorted(want)[:4]}...')
    hit = {n for n, _ in gs.get('hit', set())}
    if not want <= hit:
        bad.append(f'no site stepped over in passes {sorted(want - hit)[:8]}')
    ex = excluded()
    first = None
    t = DGROUP + PASS_TICKS
    for k, (x, y) in enumerate(zip(ctl, got)):
        if x[t] != y[t]:
            bad.append(f'head {a.start + 1 + k}: the pass took {x[t]} ticks in the control and '
                       f'{y[t]} skipping: the world reads them, so the runs part by time')
            break
        if x == y:
            continue
        diff = [L for c in range(0, len(x), 4096) if x[c:c + 4096] != y[c:c + 4096]
                for L in range(c, min(c + 4096, len(x))) if x[L] != y[L]]
        diff = [L for L in diff if not any(lo <= L <= hi for lo, hi in ex)]
        if diff:
            first = first or k
            if len(bad) < 12:
                bad.append(f'head {a.start + 1 + k}: {len(diff)} bytes differ: ' + ' '.join(
                    name(p) + (f'+{q - p + 1}' if q > p else '') for p, q in runs(diff)[:24]))
    if bad:
        print('SKIP DRAW FAIL' + (f' (plant {a.plant})' if a.plant else '') + ':\n  ' + '\n  '.join(bad))
        return 1
    print(f'SKIP DRAW PASS: passes {a.start + 1}-{a.start + a.passes}, the drawing left out of '
          f'{len(want)}, {len(ctl)} heads equal outside the frame buffer, VRAM and the scratch')
    return 0


if __name__ == '__main__':
    sys.exit(main())
