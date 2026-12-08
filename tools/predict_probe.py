#!/usr/bin/env python3
"""Frames predicted from the original's pass (open work 2e): make predict-probe, a measurement.

The original's pass stays the authority, run once a pass as the game runs it. Between passes
the frames come from a prediction: at each head k of the host image (build/host/td3.elf) the
machine is kept (tools/substep_probe.py's Machine), the pass run --k times from it as
substep_probe.py runs it (the continuous fields advanced a 1/k of each run's change), the
newest input given before each run, and the state after run i is what the frame at k + i/k
would show; then the machine is put back and the pass run once, the authority's head k+1.
The prediction is thrown away there: the frame at k+1 shows the authority.

Measured: the correction at each head, the prediction's end (after run k) against the
authority's head k+1, for each shown field, against the field's change a pass and a sub-step
(a correction of a sub-step's change shows as a doubled or a missing step). With --press P
the route drives straight and right is pressed partway through pass P (before run --press-at
of its prediction): the authority reads it in pass P+1 (pressed at head P+1), the
prediction from the run it was pressed before. The frames' heading is printed from P-1 to P+3
for the prediction and for the interpolation the scheduler draws now (between the last two
heads: the frame at j + a shows head j-1 mixed toward head j by a), and the first frame where
each turns.

The authority's heads are checked against a control run without predictions (equal at every
head, guest memory and the shown fields): the prediction's runs must leave no trace (the exit
status). --plant leaves the machine as the prediction's last run left it: that must fail.
"""
from __future__ import annotations

import argparse
import sys
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tools'))
import substep_probe as S  # noqa: E402

SHOW = ['speed', 'heading', 'x', 'z']


def predict(m: S.Machine, k: int, press_before: int | None, plant: bool = False):
    """The states after runs 1..k from the head (the machine left at the last run's end)."""
    s = m.save()
    run = {f[0]: Fraction(m.get(f[0], f[1])) for f in S.FIELDS}
    out = []
    pressed = False
    for i in range(k):
        m.restore(s)
        if press_before is not None and i + 1 >= press_before:
            pressed = True
            m.h.press('right+')
            m.h.key_fill()
        for off, n, mod, _ in S.FIELDS:
            cur = m.get(off, n)
            m.put(off, n, cur - cur % mod + round(run[off]) % mod)
        before = {f[0]: m.get(f[0], f[1]) for f in S.FIELDS}
        m.run_pass()
        for off, n, mod, name in S.FIELDS:
            run[off] += Fraction(S.signed(m.get(off, n) - before[off], mod), k)
        out.append({f[3]: round(run[f[0]]) % f[2] for f in S.FIELDS})
    if not plant:
        m.restore(s)
    return out, pressed


def fields(m):
    return {f[3]: m.get(f[0], f[1]) % f[2] for f in S.FIELDS}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--keys', required=True, help="host-play's key script (without the press)")
    ap.add_argument('--start', type=int, default=400)
    ap.add_argument('--passes', type=int, default=60)
    ap.add_argument('--k', type=int, default=5)
    ap.add_argument('--tick', type=int, default=40_000)
    ap.add_argument('--press', type=int, help='right pressed partway through this pass')
    ap.add_argument('--press-at', type=int, default=3, help='before this run of its prediction')
    ap.add_argument('--plant', action='store_true',
                    help='the machine not put back after the prediction: the authority must part')
    ap.add_argument('--no-control', action='store_true', help='leave out the control run')
    a = ap.parse_args()
    keys = [tuple(x.split('=', 1)) for x in a.keys.split(',') if x]
    m = S.Machine(keys, a.start, a.tick)
    ctl = None if a.no_control else S.Machine(keys, a.start, a.tick)
    mod = {f[3]: f[2] for f in S.FIELDS}
    heads = [fields(m)]
    preds = {}
    corr = {n: [] for n in SHOW}
    step = {n: [] for n in SHOW}
    trace_ok = True
    print('pass ' + ' '.join(f'{"corr " + n:>14s}' for n in SHOW) + ' ' + ' '.join(f'{"pass " + n:>14s}' for n in SHOW))
    for p in range(a.start, a.start + a.passes):
        pb = a.press_at if a.press == p else None
        if a.press and p == a.press + 1:
            # the authority's press, at head P+1 (pressed here, not by a key script's head
            # count: the harness counts a head again when a run starts at it)
            for x in (m, ctl):
                if x:
                    x.h.press('right+')
        out, _ = predict(m, a.k, pb, a.plant)
        preds[p] = out
        m.run_pass()
        heads.append(fields(m))
        if ctl:
            ctl.run_pass()
            if ctl.guest() != m.guest() or fields(ctl) != heads[-1]:
                trace_ok = False
        h0, h1 = heads[-2], heads[-1]
        c = {n: S.signed(h1[n] - out[-1][n], mod[n]) for n in SHOW}
        d = {n: S.signed(h1[n] - h0[n], mod[n]) for n in SHOW}
        for n in SHOW:
            corr[n].append(abs(c[n]))
            step[n].append(abs(d[n]))
        print(f'{p + 1:4d} ' + ' '.join(f'{c[n]:14d}' for n in SHOW) + ' ' + ' '.join(f'{d[n]:14d}' for n in SHOW), flush=True)
    print('correction at a head, mean and largest, against the change a pass and a sub-step:')
    for n in SHOW:
        mc, xc = sum(corr[n]) / len(corr[n]), max(corr[n])
        ms = sum(step[n]) / len(step[n])
        print(f'  {n:8s} mean {mc:8.1f} largest {xc:6d}   a pass {ms:8.1f}, a sub-step {ms / a.k:8.1f}'
              + (f'   (mean {mc / (ms / a.k):.2f} sub-steps)' if ms else ''))
    if a.press:
        P = a.press
        base = a.start
        h = lambda j: heads[j - base]['heading']
        print(f'heading in the frames, pass {P - 1} to {P + 3} (right pressed in pass {P} before run {a.press_at}):')
        first = {}
        for j in range(P - 1, P + 4):
            for i in range(a.k):
                t = f'{j}+{i}/{a.k}'
                pv = h(j) if i == 0 else preds[j][i - 1]['heading']
                iv = (h(j - 1) + Fraction(i, a.k) * S.signed(h(j) - h(j - 1), mod['heading'])) % mod['heading']
                for name, v in (('prediction', pv), ('interpolation', round(iv))):
                    if name not in first and v != h(P - 1):
                        first[name] = (j, i)
                print(f'  {t:>9s} prediction {pv:6d} interpolation {round(iv):6d}')
        press = Fraction(P) + Fraction(a.press_at - 1, a.k)
        for name in ('prediction', 'interpolation'):
            if name in first:
                j, i = first[name]
                print(f'{name} turns first at frame {j}+{i}/{a.k}: {float(Fraction(j) + Fraction(i, a.k) - press):.1f} passes after the press')
            else:
                print(f'{name} does not turn in the window')
    if ctl:
        print('authority equal to the control at every head: ' + ('yes' if trace_ok else 'NO'))
    print('PREDICT PROBE ' + ('PASS' if trace_ok or not ctl else 'FAIL'))
    return 0 if trace_ok or not ctl else 1


if __name__ == '__main__':
    sys.exit(main())
