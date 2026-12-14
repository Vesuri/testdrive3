#!/usr/bin/env python3
"""The drive's function keys on the reference (make fkeys): their screens' video writers traced.

The port brackets the far calls whose callees store to A000h (annotations/frame-calls.csv,
tools/frame_calls.py), and those come from the writers the reference traces saw. The drive's
function keys draw with writers no other route reaches: F5 (the chase car view, its arrows
moving the viewpoint) and F10 (the instant replay, F9 pausing it) the Viewpoint Control panel,
F1 the detail level. Each route is the right-answer drive of tools/ref_loop.py, then the keys
in the drive with VGA dumps; its trace stays in tmp/dos/runs for make frame-calls.

FKEYS PASS needs every route to reach DONE and the routes together to store to A000h at the
panel's writers (TD3.EXE 0CDDB, 0CDDE, 0CDEE and 0CDF1); the control (the same drive, no key)
must store at none of them, so the writers come from the keys (a negative needs its control).
"""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

import code_wheel
import dosref_run
import ref_loop

ROOT = Path(__file__).resolve().parent.parent
PANEL = {0x0CDDB, 0x0CDDE, 0x0CDEE, 0x0CDF1}
ROUTES = {
    'fkeys-f5': ['key f5', 'delay 3000', 'vga view.vga', 'key up', 'delay 1500', 'key left',
                 'delay 1500', 'key right', 'delay 1500', 'key down', 'delay 1500', 'key f5',
                 'delay 3000', 'vga back.vga'],
    'fkeys-f10': ['key f10', 'delay 3000', 'vga replay.vga', 'key f9', 'delay 2000', 'key f9',
                  'delay 2000', 'key up', 'delay 1500', 'key f10', 'delay 3000', 'vga back.vga'],
    'fkeys-f1': ['key f1', 'delay 3000', 'vga low.vga', 'key f1', 'delay 3000', 'vga back.vga'],
    'fkeys-control': ['delay 12000', 'vga drive.vga'],
}


def run(name: str, keys: list[str], cycles: str, answer: str):
    r = code_wheel.script(ref_loop.TEMPLATE, answer, ROOT / f'tmp/dos/{name}.script',
                          stop_after_answer=True)
    lines = r.read_text().splitlines()[:-2] + ['delay 35000'] + keys + ['done']
    r.write_text('\n'.join(lines) + '\n')
    drive = ','.join(f'{ref_loop.HEAD}#{n}={k}' for n, k in ref_loop.DRIVE_KEYS)
    env = dict(code_wheel.TRACE_ENV, DOSREF_BIOS_TICKS='0', DOSREF_KEYS=drive,
               DOSREF_KEY_HOLD=str(ref_loop.KEY_HOLD))
    return dosref_run.run(name, c_from=ROOT / 'tmp/dos/configured', autoexec=code_wheel.AUTOEXEC,
                          script=r, cycles=cycles, time_limit_ms=200_000, cpu_seconds=900,
                          wall_seconds=1800, extra_env=env)


def writers(rd: Path) -> set[int]:
    return {int(r['source_offset'], 16) for r in csv.DictReader(open(rd / 'trace/vga.csv'))
            if r['direction'] == 'write' and r['source_module'] == 'TD3.EXE'}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--cycles', default='fixed 1800')
    a = ap.parse_args()
    answer = code_wheel.answer(ref_loop.TEMPLATE, a.cycles)
    ok, seen = True, set()
    for name, keys in ROUTES.items():
        status, rd = run(name, keys, a.cycles, answer)
        w = writers(rd)
        panel = sorted(f'{x:05X}' for x in w & PANEL)
        print(f'{name}: status {status}, {len(w)} writers, the panel\'s {panel}  ({rd.relative_to(ROOT)})')
        if status != 0:
            print(f'{name}: NO DONE')
            ok = False
        if name == 'fkeys-control':
            if w & PANEL:
                print('fkeys-control: the panel\'s writers without a key')
                ok = False
        else:
            seen |= w
    if not PANEL <= seen:
        print('the routes miss the panel\'s writers', sorted(f'{x:05X}' for x in PANEL - seen))
        ok = False
    print('FKEYS PASS' if ok else 'FKEYS FAIL')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
