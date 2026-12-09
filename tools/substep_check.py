#!/usr/bin/env python3
"""The sub-stepped world against the original (open work 2e): make substep-check.

The host image (build/host/td3.elf) driven to the driving loop's head T_0794A#--start as
tools/substep_probe.py drives it, twice: the original (port_substep 0) and the sub-stepped
world (port_substep set there, src/port/port_substep.c), each run on for --ticks of the game's
own ticks (DGROUP:00A0). The host's slow drawing makes a run 13-23 ticks, so the sub-stepped
world takes 1.3-2 runs a pass here; the check is that it keeps the original's course and
pace over the same time:

- the pass counter DGROUP:BCED (once a pass) within 1 of the original's;
- the race clock (B6C0 minutes, B6BF seconds, B6BC fifths) within 1 s;
- the position's x and z within three passes of the original's travel (the original's mean
  change a pass over the run; make substep-probe measured 1 to 2 passes of drift with the
  steering held);
- the heading within two passes of the original's mean turn a pass, plus 64.

--mode fixed runs the fixed step instead (port_substep 2, open work 2f: each run a tenth of a
pass, the drawing left out while steps are owed), the same checks, and reports the drawn runs.

--climb checks the pitch instead, over the climb from pass 1008 of the straight route (the
pitch DS:9445 0 to 9 at pass 1014, 15 at 1046, MEASURED): the original's largest change of the
pitch in a pass bounds its change between any two drawn runs (a frame) of the sub-stepped or
fixed world. --plant pitch leaves the pitch's and the vertical speed's hooks untaken
(port_substep_scaled), so each run adds a whole pass's change: it must fail (2026-12-09, the
owner's drive: the pitch flipping every frame).

--plant clock takes the race clock out of the once-a-pass table in the image
(src/port/port_substep.c's ps_once, the span at B6BC: its length zeroed), so it is counted every
run: the check must fail.
"""
from __future__ import annotations

import argparse
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tools'))
import substep_probe as S  # noqa: E402

DGROUP = S.DGROUP


def clock(m):
    return m.get(0xB6C0, 1) * 60 + m.get(0xB6BF, 1) + m.get(0xB6BC, 1) / 5


def run(keys, start, ticks, on, plant, mode=1, alone=True, tick=40_000):
    m = S.Machine(keys, start, tick)
    h = m.h
    if on:
        h.e.write(h.syms['port_substep'], bytes([mode]))
        if not alone:
            h.e.write(h.syms['port_substep_alone'], b'\0')
    if plant:
        t = h.syms['ps_once']
        for k in range(512):
            lin, n = struct.unpack('>IH', h.mem(t + 6 * k, 6))   # 6 bytes an entry: the 68k aligns to 2
            if lin == DGROUP + 0xB6BC:
                h.e.write(t + 6 * k + 4, b'\0\0')
                break
        else:
            raise SystemExit('substep check: no once-a-pass span at B6BC to plant')
    a0, b0, c0 = m.get(0xA0, 2), m.get(0xBCED, 1), clock(m)
    x0, z0, hd0 = m.get(0x125A, 4), m.get(0x125E, 4), m.get(0x1246, 2)
    runs = moved = turned = drawn = 0
    last = (x0, z0, hd0)
    while (m.get(0xA0, 2) - a0) & 0xFFFF < ticks:
        m.run_pass()
        runs += 1
        drawn += not h.mem(h.syms['port_substep_skip'], 1)[0]
        x, z, hd = m.get(0x125A, 4), m.get(0x125E, 4), m.get(0x1246, 2)
        moved += abs(x - last[0]) + abs(z - last[1])
        turned += abs(S.signed(hd - last[2], 1 << 16))
        last = (x, z, hd)
    return dict(runs=runs, drawn=drawn, ticks=(m.get(0xA0, 2) - a0) & 0xFFFF, passes=(m.get(0xBCED, 1) - b0) & 0xFF,
                clock=clock(m) - c0, x=last[0], z=last[1], heading=last[2], moved=moved, turned=turned)


def pitch(m):
    return S.signed(m.get(0x9445, 2), 1 << 16)


def climb(keys, a):
    start = 1008 if a.start == 400 else a.start
    seen = {}
    for name, mode in (('original', 0), ('world', 2 if a.mode == 'fixed' else 1)):
        m = S.Machine(keys, start, a.tick)
        h = m.h
        if mode:
            h.e.write(h.syms['port_substep'], bytes([mode]))
            if a.plant == 'pitch':
                h.e.write(h.syms['port_substep_scaled'], struct.pack('>H', 0xF0FF))
        t0, last, worst, frames, top = m.get(0xA0, 2), pitch(m), 0, 0, 0
        while (m.get(0xA0, 2) - t0) & 0xFFFF < 1200:
            m.run_pass()
            if mode and h.mem(h.syms['port_substep_skip'], 1)[0]:
                continue
            p = pitch(m)
            worst, frames, top, last = max(worst, abs(p - last)), frames + 1, max(top, abs(p)), p
        seen[name] = (worst, frames, top)
    (ow, of, ot), (ww, wf, wt) = seen['original'], seen['world']
    tag = (' (fixed step)' if a.mode == 'fixed' else '') + (f' (plant {a.plant})' if a.plant else '')
    print(f'climb from pass {start}: the original {of} passes, the pitch to {ot}, at most {ow} a pass; '
          f'the world {wf} frames, the pitch to {wt}, at most {ww} a frame')
    if ot == 0:
        print('SUBSTEP CHECK FAIL' + tag + ': the original\'s pitch never moved: no climb in the window')
        return 1
    if ww > ow:
        print('SUBSTEP CHECK FAIL' + tag + f': the pitch changes {ww} between frames, more than the '
              f'original\'s {ow} in a pass')
        return 1
    print('SUBSTEP CHECK PASS' + tag + ' (climb)')
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--keys', required=True)
    ap.add_argument('--start', type=int, default=400)
    ap.add_argument('--ticks', type=int, default=2900)
    ap.add_argument('--plant', choices=['clock', 'pitch'])
    ap.add_argument('--climb', action='store_true')
    ap.add_argument('--mode', choices=['f', 'fixed'], default='f')
    ap.add_argument('--tick', type=int, default=40_000, help='host instructions an IRQ0 tick')
    ap.add_argument('--draw-all', action='store_true', help='with --mode fixed, every step drawn (a control)')
    a = ap.parse_args()
    keys = [tuple(x.split('=', 1)) for x in a.keys.split(',') if x]
    if a.climb:
        return climb(keys, a)
    o = run(keys, a.start, a.ticks, False, False, tick=a.tick)
    s = run(keys, a.start, a.ticks, True, a.plant == 'clock', 2 if a.mode == 'fixed' else 1,
            not a.draw_all, a.tick)
    per_pass = o['moved'] / max(o['passes'], 1)
    turn = o['turned'] / max(o['passes'], 1)
    bad = []
    if abs(s['passes'] - o['passes']) > 1:
        bad.append(f"the pass counter +{s['passes']} against the original's +{o['passes']}")
    if abs(s['clock'] - o['clock']) > 1:
        bad.append(f"the race clock +{s['clock']:.1f} s against the original's +{o['clock']:.1f} s")
    dist = abs(s['x'] - o['x']) + abs(s['z'] - o['z'])
    if dist > 3 * per_pass:
        bad.append(f'the position {dist} off, more than three passes of travel ({3 * per_pass:.0f})')
    dh = abs(S.signed(s['heading'] - o['heading'], 1 << 16))
    if dh > 2 * turn + 64:
        bad.append(f'the heading {dh} off, more than two passes of turn ({2 * turn:.0f}) + 64')
    print(f"original: {o['runs']} runs in {o['ticks']} ticks, passes +{o['passes']}, clock +{o['clock']:.1f} s")
    print(f"{'fixed step' if a.mode == 'fixed' else 'sub-stepped'}: {s['runs']} runs ({s['drawn']} drawn) in {s['ticks']} ticks, passes +{s['passes']}, clock +{s['clock']:.1f} s, "
          f"position {dist} off (a pass {per_pass:.0f}), heading {dh} off (a pass {turn:.0f})")
    tag = (' (fixed step)' if a.mode == 'fixed' else '') + (f' (plant {a.plant})' if a.plant else '')
    if bad:
        print('SUBSTEP CHECK FAIL' + tag + ':\n  ' + '\n  '.join(bad))
        return 1
    print('SUBSTEP CHECK PASS' + tag)
    return 0


if __name__ == '__main__':
    sys.exit(main())
