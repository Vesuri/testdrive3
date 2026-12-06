#!/usr/bin/env python3
"""The quit route on the reference (make quit): how the game leaves to DOS.

The right-answer route of tools/ref_loop.py into the drive, then Esc ("exit to the main
select screen", Y/N), Y, and at the select screen Esc and Y again, with the software
interrupts logged (DOSREF_SERVICES). QUIT PASS needs the run to reach DONE, an INT 21h
AH=4Ch (terminate) after the last Y, and prints the INT 21h functions from the first Esc
on, each with its site, so the port's services for the exit are read from the reference.
The control route answers N at the select screen's prompt, and must not terminate (a run
without the terminate is no evidence by itself: the control shows the keys arrive).
"""
from __future__ import annotations

import argparse
import csv
import gzip
import sys
from pathlib import Path

import code_wheel
import dosref_run
import ref_loop

ROOT = Path(__file__).resolve().parent.parent


def route(name: str, last: str, answer: str) -> Path:
    r = code_wheel.script(ref_loop.TEMPLATE, answer, ROOT / f'tmp/dos/{name}.script',
                          stop_after_answer=True)
    lines = r.read_text().splitlines()[:-2]
    lines += ['delay 35000', 'key esc', 'delay 3000', 'key y', 'delay 10000',
              'key esc', 'delay 3000', f'key {last}', 'delay 10000', 'done']
    r.write_text('\n'.join(lines) + '\n')
    return r


def run(name: str, last: str, cycles: str, answer: str):
    keys = ','.join(f'{ref_loop.HEAD}#{n}={k}' for n, k in ref_loop.DRIVE_KEYS)
    env = dict(code_wheel.TRACE_ENV, DOSREF_SERVICES='1', DOSREF_BIOS_TICKS='0',
               DOSREF_KEYS=keys, DOSREF_KEY_HOLD=str(ref_loop.KEY_HOLD))
    status, rd = dosref_run.run(name, c_from=ROOT / 'tmp/dos/configured',
                                autoexec=code_wheel.AUTOEXEC, script=route(name, last, answer),
                                cycles=cycles, time_limit_ms=120_000, cpu_seconds=900,
                                wall_seconds=1800, extra_env=env)
    return status, rd


def int21(rd: Path):
    """The INT 21h calls in order: (AH, AL, DS, DX, module, offset)."""
    out = []
    with gzip.open(rd / 'trace/events.csv.gz', 'rt', newline='') as f:
        for r in csv.DictReader(f):
            if r['kind'] != 'svc':
                continue
            vec, *kv = r['detail'].split()
            if int(vec, 16) != 0x21:
                continue
            regs = {k: int(v, 16) for k, v in (x.split('=') for x in kv)}
            ax = regs.get('ax', 0)
            out.append((ax >> 8, ax & 0xff, regs.get('ds', 0), regs.get('dx', 0),
                        r['module'], r['offset']))
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--cycles', default='fixed 1800')
    ap.add_argument('--no-control', action='store_true')
    a = ap.parse_args()
    answer = code_wheel.answer(ref_loop.TEMPLATE, a.cycles)
    ok = True
    for name, last, want in [('quit', 'y', True)] + ([] if a.no_control else [('quit-control', 'n', False)]):
        status, rd = run(name, last, a.cycles, answer)
        calls = int21(rd)
        ends = [c for c in calls if c[0] == 0x4C]
        tail = calls[-12:]
        print(f'{name}: status {status}, {len(calls)} INT 21h calls, terminate {len(ends)}  ({rd.relative_to(ROOT)})')
        for ah, al, ds, dx, mod, off in tail:
            print(f'  {name}: AH={ah:02X} AL={al:02X} DS:DX={ds:04X}:{dx:04X} at {mod}+{off}')
        if status != 0:
            print(f'{name}: NO DONE')
            ok = False
        elif bool(ends) != want:
            print(f'{name}: terminate {"missing" if want else "reached without the last Y"}')
            ok = False
    print('QUIT PASS' if ok else 'QUIT FAIL')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
