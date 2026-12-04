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
in joystick.csv, the steering bits of DS:9431 (8 right, 4 left) as the run's position gives
them, and every sample's fate to follow the game's rule: a tick between its save of the tick
count (0C7BF) and its compare (0C80F) drops it, by probes ordered against the IRQ0 handler.
joystick.csv's `irq` column (AmigaXDev bcd9da8) must agree inside the read; the ticks at the
window's two edges, which the column cannot place on either side (the write row's gap holds
the save, a split-off button read's gap holds the compare), are counted. The centred stick
steers right: the first calibration averages its centre sample with DS:00C2, still 0 (source
inventory "Devices and services"). --plant also checks that a wrong expected state and a
moved tick each fail, and runs a route without Ctrl-J (DS:0092 stays 0) and one without the
button press (the calibration never ends), which must each fail.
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
PROBES = {'read': 0x0C7B2, 'save': 0x0C7BF, 'out': 0x0C7C3, 'cmp': 0x0C80F, 'stored': 0x0C815,
          'irq0': 0x0D236}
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
               DOSREF_KEYS=keys(held, **kw), DOSREF_SNAPSHOTS=f's@{PASS}#20',
               DOSREF_PROBES=','.join(f'TD3.EXE+{o:05X}:0={n}' for n, o in PROBES.items()))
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


def drops(rd: Path, held: str, move=False):
    """Each read call's kept sample against the IRQ0s around it.

    The probes order every IRQ0 against the game's save of the tick count (0C7BF), its write
    (0C7C3) and its compare (0C80F): a tick between the save and the compare drops the
    sample. joystick.csv's `irq` column names the ticks taken before each run of accesses; a
    tick on a row inside the read is in the window, while one on the write row (the gap since
    the previous call) or on a button read split off the read's last run (the gap holds the
    compare) can fall on either side of the window's edge.
    """
    calls, cur = [], None
    for line in (rd / 'trace/probe.csv').read_text().splitlines()[1:]:
        name = line.split(',')[1]
        if name == 'read':
            cur = dict(state=None, early=False, inside=False, kept=False)
            calls.append(cur)
        elif cur is None:
            continue
        elif name in ('save', 'out', 'cmp'):
            cur['state'] = {'save': 'saved', 'out': 'reading', 'cmp': None}[name]
        elif name == 'irq0' and cur['state'] == 'saved':
            cur['early'] = True
        elif name == 'irq0' and cur['state'] == 'reading':
            cur['inside'] = True
        elif name == 'stored':
            cur['kept'] = True
    rows = []
    for line in (rd / 'trace/joystick.csv').read_text().splitlines()[1:]:
        f = line.split(',')
        tick = any(v.split('x')[0] == '08' for v in f[5].split(';'))
        if f[1] == '1':
            rows.append(dict(write=tick, runs=[]))
        elif rows:
            rows[-1]['runs'].append((int(f[3]), int(f[4]), tick))
    if move:
        k = next(i for i, c in enumerate(calls) if not (c['early'] or c['inside']))
        calls[k]['inside'] = True
    if len(calls) != len(rows):
        raise Fail(f'JOY / {held}: {len(calls)} READ CALLS PROBED, {len(rows)} IN joystick.csv')
    edge = dict(start=0, end_dropped=0, end_kept=0)
    for k, (c, r) in enumerate(zip(calls, rows)):
        where = f'JOY / {held}: READ CALL {k + 1}'
        if c['kept'] == (c['early'] or c['inside']):
            raise Fail(f'{where} {"KEPT" if c["kept"] else "DROPPED"} ITS SAMPLE '
                       f'{"WITH" if c["kept"] else "WITHOUT"} AN IRQ0 BETWEEN THE SAVE AND THE COMPARE')
        runs = r['runs']
        split = len(runs) > 1 and runs[-1][1] == 1 and runs[-1][0] == runs[-2][0] and runs[-1][2]
        mid = any(tk for _, _, tk in (runs[:-1] if split else runs))
        if c['early'] and not r['write']:
            raise Fail(f'{where}: AN IRQ0 AFTER THE SAVE, NONE ON THE WRITE ROW')
        if mid and not c['inside']:
            raise Fail(f'{where}: joystick.csv HAS AN IRQ0 IN THE READ, THE PROBES DO NOT')
        if c['inside'] and not (mid or split):
            raise Fail(f'{where}: AN IRQ0 IN THE READ THAT joystick.csv DOES NOT SHOW')
        edge['start'] += c['early']
        if split and not mid:
            edge['end_dropped' if c['inside'] else 'end_kept'] += 1
    return len(calls), sum(not c['kept'] for c in calls), edge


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
        calls, dropped, edge = drops(rd, held)
        done[held] = (status, rd)
        print(f'{held}: DS:00C2 {HELD[held][1]}, steering bits {HELD[held][2]:02X}; '
              f'{n} gameport access runs; {dropped} of {calls} samples dropped by an IRQ0 in the '
              f'window; at its edges, on the write row {edge["start"]} (dropped), on a split button '
              f'read {edge["end_dropped"]} dropped and {edge["end_kept"]} kept')
    if a.plant:
        status, rd = done['left']
        tries = {
            'a wrong expected state': lambda: check(status, rd, 'left', ('', 6, 0x08)),
            'a moved tick': lambda: drops(rd, 'left', move=True),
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
