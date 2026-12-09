#!/usr/bin/env python3
"""The world run without the drawing (open work 2e, the fixed step's first part): make world-alone.

The host image run as tools/skip_draw.py runs it, a control and a run that steps over the
drawing calls (annotations/render-calls.csv, skip_draw.SITES) in all but one pass of every
--every from --start, so that the world runs alone between drawn passes, as N world steps a
frame would run it. The world reads bytes the drawing computes (annotations/render-effects.csv:
what lies under the car, BA39/BA4F/BC90, from 0E0A:367A and 397B; 957E; the projection's
6610 span, read by 0E0A:13F9D in the same pass; the cars' screen entries' bytes read by
0E0A:4C5F). Two modes:

- --sync-effects: the control's values of those bytes written where each skipped call would
  return (skip_draw's harness sync): every head must equal the control's outside the frame
  buffer, VRAM, the stack, the interrupt frames and the drawing's scratch, so the drawing
  hands the world nothing else at any --every (the check; --plant ROW leaves one
  render-effects.csv row unsynced and must part);
- without it (the measurement): the bytes stay as the last drawn pass left them, as they
  would between frames; reported: whether the drive reaches its last pass, the first head that
  parts and the player's speed, heading and position against the control's at every head.

Keys pressed by pass are queued at once (host_play.Host.press then key_fill, a harness sync):
queued at the next IRQ0 tick, as host_play does, a key reaches the input poll (0E0A:070B, which
latches DS:9112 into B6B8/B6B9) of a drawn pass after that tick but of a pass without the
drawing before it, so the runs would part by when the key arrives (MEASURED: left released at
pass 396, B6B8 a pass later alone).

WORLD ALONE PASS (--sync-effects) needs every head equal and every skipped pass skipped;
the measurement prints WORLD ALONE MEASURED with its figures, or WORLD ALONE ENDED when the
drive does not reach its last pass.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tools'))
import host_play  # noqa: E402
import skip_draw as S  # noqa: E402

DGROUP = S.DGROUP
PLAYER = [(0x124A, 4, 'speed'), (0x1246, 2, 'heading'), (0x125A, 4, 'x'), (0x125E, 4, 'z'),
          (0x1262, 4, 'y'), (0x12A0, 4, 'distance')]
EFFECTS = [(0xBA39, 1, 'BA39'), (0xBA4F, 1, 'BA4F'), (0xBC90, 3, 'BC90'), (0x957E, 1, '957E')]


_press = host_play.Host.press


def press_now(self, key):
    _press(self, key)
    self.key_fill()


host_play.Host.press = press_now


def value(img, off, n):
    L = DGROUP + off
    v = int.from_bytes(bytes(img[L:L + n]), 'little')
    return v - (1 << 8 * n) if v >> (8 * n - 1) else v


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--keys', required=True, help="host-play's key script")
    ap.add_argument('--start', type=int, default=380)
    ap.add_argument('--passes', type=int, default=60)
    ap.add_argument('--every', type=int, default=3, help='one pass drawn in every N')
    ap.add_argument('--budget', type=int, default=4_000_000_000)
    ap.add_argument('--sync-effects', action='store_true')
    ap.add_argument('--plant', help='with --sync-effects, a render-effects.csv offset left unsynced')
    a = ap.parse_args()
    S.check_sites()
    keys = [tuple(k.split('=', 1)) for k in a.keys.split(',') if k]
    ctl, cs = S.run(keys, a.start, a.passes, a.budget, False, S.effects(None))
    want = {a.start + k for k in range(1, a.passes + 1) if k % a.every}
    tag = f'every {a.every}, passes {a.start + 1}-{a.start + a.passes}'
    try:
        got, gs = S.run(keys, a.start, a.passes, a.budget, True, S.effects(a.plant), sync=ctl,
                        vals=cs['vals'] if a.sync_effects else {}, every=a.every)
    except SystemExit as e:
        if a.sync_effects:
            print(f'WORLD ALONE FAIL ({tag}): {e}')
            return 1
        print(f'WORLD ALONE ENDED ({tag}): {e}')
        return 0
    bad = cs['bad'] + gs['bad']
    if gs['seen'] != want:
        bad.append(f'skipped passes {sorted(gs["seen"])[:4]}... unlike {sorted(want)[:4]}...')
    ex = S.excluded()
    t = DGROUP + S.PASS_TICKS
    parted = None
    for k, (x, y) in enumerate(zip(ctl, got)):
        if x[t] != y[t] and not bad:
            bad.append(f'head {a.start + 1 + k}: the pass took {x[t]} ticks in the control, '
                       f'{y[t]} alone: the runs part by time')
        if parted is None and x != y:
            diff = [L for c in range(0, len(x), 4096) if x[c:c + 4096] != y[c:c + 4096]
                    for L in range(c, min(c + 4096, len(x))) if x[L] != y[L]
                    and not any(lo <= L <= hi for lo, hi in ex)]
            if diff:
                parted = (k, diff)
    if a.sync_effects:
        if parted:
            k, diff = parted
            bad.append(f'head {a.start + 1 + k}: {len(diff)} bytes differ: ' + ' '.join(
                S.name(p) + (f'+{q - p + 1}' if q > p else '') for p, q in S.runs(diff)[:24]))
        if bad:
            print(f'WORLD ALONE FAIL ({tag}' + (f', plant {a.plant}' if a.plant else '') + '):\n  '
                  + '\n  '.join(bad))
            return 1
        print(f'WORLD ALONE PASS ({tag}): the drawing left out of {len(want)} passes, '
              f'{len(ctl)} heads equal with the effects synced')
        return 0
    for b in bad:
        print('  note:', b)
    print(' head  ' + ' '.join(f'{n:>12}' for _, _, n in PLAYER) + '   effects (alone/control)')
    for k, (x, y) in enumerate(zip(ctl, got)):
        n = a.start + 1 + k
        drawn = ' ' if (n - a.start - 1) % a.every == 0 else '-'
        cols = ' '.join(f'{value(y, o, s) - value(x, o, s):>12}' for o, s, _ in PLAYER)
        eff = ' '.join(f'{nm}={bytes(y[DGROUP + o:DGROUP + o + s]).hex()}/'
                       f'{bytes(x[DGROUP + o:DGROUP + o + s]).hex()}'
                       for o, s, nm in EFFECTS if x[DGROUP + o:DGROUP + o + s] != y[DGROUP + o:DGROUP + o + s])
        print(f'{n:5}{drawn} ' + cols + '   ' + eff)
    first = (f'head {a.start + 1 + parted[0]} ({len(parted[1])} bytes: ' + ' '.join(
        S.name(p) + (f'+{q - p + 1}' if q > p else '') for p, q in S.runs(parted[1])[:16]) + ')'
        if parted else 'none')
    last = ctl[-1], got[-1]
    print(f'WORLD ALONE MEASURED ({tag}): reached the last pass; first head apart {first}; at the '
          f'last ' + ', '.join(f'{nm} {value(last[1], o, s) - value(last[0], o, s):+}'
                               for o, s, nm in PLAYER))
    return 0


if __name__ == '__main__':
    sys.exit(main())
