#!/usr/bin/env python3
"""The quit route on the reference (make quit): how the game leaves to DOS.

The right-answer route of tools/ref_loop.py into the drive, then Esc ("exit to the main
select screen", Y/N), Y, and at the select screen Esc and Y again, with the software
interrupts logged (DOSREF_SERVICES). QUIT PASS needs the run to reach DONE, an INT 21h
AH=4Ch (terminate) after the last Y, and prints the INT 21h functions from the first Esc
on, with the services from the exit's string to the terminate (every vector, the returned
registers), so the port's services for the exit are read from the reference.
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


def services(rd: Path):
    """The game's software interrupts in order, each with its return's registers:
    (vector, call regs, return regs, module, offset)."""
    out = []
    with gzip.open(rd / 'trace/events.csv.gz', 'rt', newline='') as f:
        for r in csv.DictReader(f):
            if r['kind'] not in ('svc', 'svc_ret'):
                continue
            vec, *kv = r['detail'].split()
            regs = {k: int(v, 16) for k, v in (x.split('=') for x in kv)}
            if r['kind'] == 'svc':
                out.append([int(vec, 16), regs, None, r['module'], r['offset']])
            elif out and out[-1][2] is None:
                out[-1][2] = regs
    return out


def show(name, svc):
    vec, call, ret, mod, off = svc
    back = (f' -> AX={ret["ax"]:04X} BX={ret["bx"]:04X} CX={ret["cx"]:04X} DX={ret["dx"]:04X}'
            if ret else '')
    print(f'  {name}: INT {vec:02X}h AX={call["ax"]:04X} BX={call["bx"]:04X} CX={call["cx"]:04X} '
          f'DX={call["dx"]:04X} DS={call["ds"]:04X} at {mod}+{off}{back}')


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--cycles', default='fixed 1800')
    ap.add_argument('--no-control', action='store_true')
    a = ap.parse_args()
    answer = code_wheel.answer(ref_loop.TEMPLATE, a.cycles)
    ok = True
    for name, last, want in [('quit', 'y', True)] + ([] if a.no_control else [('quit-control', 'n', False)]):
        status, rd = run(name, last, a.cycles, answer)
        svcs = services(rd)
        ends = [k for k, c in enumerate(svcs) if c[0] == 0x21 and c[1]['ax'] >> 8 == 0x4C]
        strings = [k for k, c in enumerate(svcs) if c[0] == 0x21 and c[1]['ax'] >> 8 == 0x09]
        print(f'{name}: status {status}, {len(svcs)} services, terminate {len(ends)}  ({rd.relative_to(ROOT)})')
        # The exit's services from the string on (the last ones without a string).
        for c in svcs[strings[-1] - 1 if strings else -6:]:
            show(name, c)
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
