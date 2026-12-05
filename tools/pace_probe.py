#!/usr/bin/env python3
"""Measure the driving loop's pacing on the reference (design "Frame rate"): make pace CYCLES='fixed N'.

A traced run of the configured game (tools/dos/drive.script: through the main select screen,
the code-wheel answer derived by tools/code_wheel.py, then driving on up-arrow taps)
with call probes (DOSREF_PROBES, emulated ms per visit) at:
  irq0   0C15:10E6  the game's own IRQ0 handler (the timebase control: must run at 145.6 Hz)
  pass   078C:008A  the loop head that stores the ticks elapsed per pass in DGROUP:B6C2
  wait5  078C:031D  the loop that waits until 5 ticks have passed since the last pass
Prints the pass rate and the elapsed-tick histogram over the driving passes, and keeps the
script's VGA dumps (render with tools/vga_png.py; the race clock is at the top left).
PACE PASS needs the script's DONE, the right-answer path taken (a snapshot at 0000:0182, its
answer box as manifest/scenes.tsv's right row, a blanked box planted to fail), the IRQ0 rate within 0.5% of 1193182/8192 Hz over the
run, and at least 100 passes (driving reached).
"""
from __future__ import annotations

import argparse
import collections
import sys
from pathlib import Path

import code_wheel
import dosref_run
import scenes

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / 'tools/dos/drive.script'
IMAGE_BYTES = 165744                  # TD3.EXE's unpacked image (source inventory)
PIT_HZ = 1193182 / 0x2000
PROBES = {'irq0': 0x0D236, 'pass': 0x0794A, 'wait5': 0x07BDD}


def analyse(probe_csv: Path):
    ticks, last, irq, passes = 0, None, [], []
    elapsed = collections.Counter()
    for line in probe_csv.read_text().splitlines()[1:]:
        ms, name, _ = line.split(',', 2)
        if name == 'irq0':
            ticks += 1
            irq.append(float(ms))
        elif name == 'pass':
            if last is not None:
                elapsed[ticks - last] += 1
            last = ticks
            passes.append(float(ms))
    return irq, passes, elapsed


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--cycles', default='fixed 1800')
    ap.add_argument('--script', default=SCRIPT, help='another route (planted defects)')
    a = ap.parse_args()
    template = Path(a.script)
    try:
        key = code_wheel.answer(template, a.cycles)
    except code_wheel.Fail as e:
        sys.exit(f'PACE FAIL: {e}')
    probes = ','.join(f'TD3.EXE+{off:05X}:0={name}' for name, off in PROBES.items())
    env = dict(DOSREF_TRACE='1', DOSREF_ROOT='TD3.EXE', DOSREF_DATE='1991-08-02',
               DOSREF_IMAGE_BYTES=str(IMAGE_BYTES), DOSREF_TRACE_DIR='trace',
               DOSREF_PROBES=probes, DOSREF_SNAPSHOTS=code_wheel.RIGHT_SNAPSHOT)
    (ROOT / 'tmp/dos').mkdir(parents=True, exist_ok=True)
    route = code_wheel.script(template, key, ROOT / 'tmp/dos/pace.script')
    status, rd = dosref_run.run('pace-' + a.cycles.replace(' ', ''), c_from=ROOT / 'tmp/dos/configured',
                                autoexec=['c:', 'cd \\td3', 'loadfix -a td3'], script=route,
                                cycles=a.cycles, time_limit_ms=90_000, cpu_seconds=900,
                                wall_seconds=1800, extra_env=env)
    where = rd.relative_to(ROOT)
    if status != 0:
        sys.exit(f'PACE FAIL: run ended with status {status} ({where})')
    if not (rd / 'trace/snap-right').is_dir():
        sys.exit(f'PACE FAIL: the code-wheel answer was not taken as right ({where})')
    snap = rd / 'trace/snap-right'
    vram, dac = (snap / 'vram.bin').read_bytes(), (snap / 'dac.bin').read_bytes()
    problems = scenes.check('right', vram, dac)
    if problems:
        sys.exit(f'PACE FAIL: the right snapshot: {"; ".join(problems)} ({where})')
    blank = bytearray(vram)                 # planted: the answer box blanked must fail
    for y in range(160, 200):
        for x in range(320):
            a_ = y * 320 + x
            blank[((a_ & ~3) << 2) | (a_ & 3)] = 0
    if not scenes.check('right', bytes(blank), dac):
        sys.exit('PACE FAIL: THE PLANTED BLANK ANSWER BOX PASSED THE SCENE CHECK')
    irq, passes, elapsed = analyse(rd / 'trace/probe.csv')
    hz = (len(irq) - 1) / ((irq[-1] - irq[0]) / 1000) if len(irq) > 1 else 0
    if abs(hz / PIT_HZ - 1) > 0.005:
        sys.exit(f'PACE FAIL: IRQ0 at {hz:.2f} Hz, not {PIT_HZ:.2f} ({where})')
    if len(passes) < 100:
        sys.exit(f'PACE FAIL: {len(passes)} passes, fewer than 100: driving not reached ({where})')
    span = (passes[-1] - passes[0]) / 1000
    print(f'cycles {a.cycles}: IRQ0 {hz:.2f} Hz; {len(passes)} passes over {span:.1f} s, '
          f'{(len(passes) - 1) / span:.2f} a second; ticks per pass {dict(sorted(elapsed.items()))}')
    print('PACE PASS -', where)


if __name__ == '__main__':
    main()
