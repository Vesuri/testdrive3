#!/usr/bin/env python3
"""Joystick steering on the reference (open work 1, design "Input"): make joy CYCLES='fixed N'.

Three runs of the right-answer route (tools/dos/drive.script, answer from tools/code_wheel.py)
with the shared trace's joystick A (DOSREF_JOYSTICK=1, every 201h access in joystick.csv).
Each run turns joystick steering on in the drive with Ctrl-J (the game's key 14h, set by its
INT 9 Ctrl table; it sets DS:0092 = 1 and enters the calibration at image 01B6C), moves the
stick to its four extremes and back to the centre on visits of the calibration loop's read
(01BAB), presses button 1 to end it, then holds the stick left, right or centred on pass
counts (the pass head 078C:008A, image 0794A) and takes a snapshot 20 passes later.
JOY PASS needs, in every run, the route's DONE, DS:0092 = 1, the calibration's range
(DS:00BC, 00BE, 00C0) and the held position's sample (DS:00C2) as expected, gameport reads
in joystick.csv, and the steering bits of DS:9431 (8 right, 4 left) as the run's position
gives them. The centred stick steers right: the first calibration averages its centre
sample with DS:00C2, still 0 (source inventory "Devices and services"). --plant also checks
that a wrong expected state fails, and runs a route without Ctrl-J (DS:0092 stays 0) and one
without the button press (the calibration never ends), which must each fail.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import code_wheel
import dosref_run

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = ROOT / 'tools/dos/drive.script'
DGROUP = 0x2C12
PASS = 'TD3.EXE+0794A'
CALIB = 'TD3.EXE+01BAB'
SWEEP = ['jx-1000', 'jy-1000', 'jx+1000', 'jy+1000', 'jx+0', 'jy+0']
RANGE = {0xBC: 6, 0xBE: 86, 0xC0: 344}            # MEASURED at fixed 1,800 cycles
HELD = {                                           # stick x, DS:00C2, DS:9431 steering bits
    'left': ('jx-1000', 6, 0x04),
    'right': ('jx+1000', 339, 0x08),
    'centre': ('jx+0', 173, 0x08),
}


class Fail(Exception):
    pass


def keys(held: str, enable=True, button=True):
    k = [f'{PASS}#10=ctrl+j'] if enable else []
    k += [f'{CALIB}#20={s}' for s in SWEEP] if enable else []
    k += [f'{CALIB}#20=jb1', f'{PASS}#1=jb0'] if enable and button else []
    return ','.join(k + [f'{PASS}#20={HELD[held][0]}'])


def run(name: str, cycles: str, answer: str, held: str, **kw):
    route = code_wheel.script(TEMPLATE, answer, ROOT / f'tmp/dos/{name}.script')
    env = dict(code_wheel.TRACE_ENV, DOSREF_JOYSTICK='1', DOSREF_BIOS_TICKS='0',
               DOSREF_KEYS=keys(held, **kw), DOSREF_SNAPSHOTS=f's@{PASS}#20')
    status, rd = dosref_run.run(name, c_from=ROOT / 'tmp/dos/configured',
                                autoexec=code_wheel.AUTOEXEC, script=route, cycles=cycles,
                                time_limit_ms=90_000, cpu_seconds=900, wall_seconds=1800,
                                extra_env=env)
    return status, rd


def check(status: int, rd: Path, held: str, want=None):
    where = rd.relative_to(ROOT)
    if status != 0:
        raise Fail(f'JOY / {held}: run ended with status {status} ({where})')
    snap = rd / 'trace/snap-s/ram.bin'
    if not snap.is_file():
        raise Fail(f'JOY / {held}: NO SNAPSHOT AFTER THE STICK MOVED ({where})')
    ram = snap.read_bytes()
    b = DGROUP * 16

    def word(o):
        return ram[b + o] | ram[b + o + 1] << 8
    _, sample, bits = want or HELD[held]
    if word(0x92) != 1:
        raise Fail(f'JOY / {held}: DS:0092 = {word(0x92)}, JOYSTICK STEERING NOT ON')
    got = {o: word(o) for o in RANGE}
    if got != RANGE:
        raise Fail(f'JOY / {held}: CALIBRATION {got} NOT {RANGE}')
    if word(0xC2) != sample:
        raise Fail(f'JOY / {held}: DS:00C2 = {word(0xC2)}, NOT {sample}')
    if ram[b + 0x9431] & 0x0C != bits:
        raise Fail(f'JOY / {held}: DS:9431 STEERING BITS {ram[b + 0x9431] & 0x0C:02X}, NOT {bits:02X}')
    reads = (rd / 'trace/joystick.csv').read_text().splitlines()[1:]
    if not reads:
        raise Fail(f'JOY / {held}: NO GAMEPORT ACCESS ({where})')
    return len(reads)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--cycles', default='fixed 1800')
    ap.add_argument('--plant', action='store_true', help='also run the planted defects')
    a = ap.parse_args()
    answer = code_wheel.answer(TEMPLATE, a.cycles)
    done = {}
    for held in HELD:
        status, rd = run(f'joy-{held}', a.cycles, answer, held)
        n = check(status, rd, held)
        done[held] = (status, rd)
        print(f'{held}: DS:00C2 {HELD[held][1]}, steering bits {HELD[held][2]:02X}; '
              f'{n} gameport access runs')
    if a.plant:
        status, rd = done['left']
        tries = {
            'a wrong expected state': lambda: check(status, rd, 'left', ('', 6, 0x08)),
            'a route without Ctrl-J': lambda: check(
                *run('joy-plant-off', a.cycles, answer, 'left', enable=False), 'left'),
            'a calibration without the button': lambda: check(
                *run('joy-plant-nobutton', a.cycles, answer, 'left', button=False), 'left'),
        }
        for what, f in tries.items():
            try:
                f()
            except Fail as e:
                print(f'planted {what}: failed as it must ({e})')
            else:
                raise Fail(f'JOY / THE PLANTED DEFECT PASSED: {what}')
    print('JOY PASS -', ', '.join(str(rd.relative_to(ROOT)) for _, rd in done.values()))


if __name__ == '__main__':
    try:
        main()
    except (Fail, code_wheel.Fail) as e:
        sys.exit(f'JOY FAIL: {e}')
