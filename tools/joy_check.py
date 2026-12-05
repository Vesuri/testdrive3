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
joystick.csv's `irq` and `irq_at` columns (AmigaXDev d65d3eb) must predict exactly the same
drops: a tick on a row inside the read, or on the write row or a split-off button read with
`irq_at` from the write (0C7C3) to the compare (0C80F). The centred stick
steers right: the first calibration averages its centre sample with DS:00C2, still 0 (source
inventory "Devices and services"). Each snapshot's scene is checked too (tools/scenes.py,
rows joy-POSITION in manifest/scenes.tsv: the cockpit with the wheel as held, the sky band,
the road ahead). --plant also checks that a wrong expected state, the left frame against the
right scene and a moved tick each fail, and so does joystick.csv read without its `irq` column, and runs a route without Ctrl-J (DS:0092 stays 0) and one without the
button press (the calibration never ends), which must each fail.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import code_wheel
import dosref_run
import scenes

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = ROOT / 'tools/dos/drive.script'
DGROUP = 0x2C12
PASS = 'TD3.EXE+0794A'
CALIB = 'TD3.EXE+01BAB'
PROBES = {'read': 0x0C7B2, 'save': 0x0C7BF, 'cmp': 0x0C80F, 'stored': 0x0C815,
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


WINDOW = (0x0C7C3, 0x0C80F)        # a tick taken before one of these counts: after the save, by the compare


def scene(rd: Path, held: str, rows_of: str | None = None):
    """The snapshot's scene (manifest/scenes.tsv, rows joy-POSITION): the wheel as held."""
    snap = rd / 'trace/snap-s'
    problems = scenes.check(f'joy-{rows_of or held}', (snap / 'vram.bin').read_bytes(),
                            (snap / 'dac.bin').read_bytes())
    if problems:
        raise Fail(f'JOY / {held}: ' + '; '.join(problems))


def drops(rd: Path, held: str, move=False, blind=False):
    """Each read call's kept sample: the probes' order against the joystick.csv prediction.

    The probes order every IRQ0 against the game's save of the tick count (0C7BF), its write
    (0C7C3) and its compare (0C80F): a tick between the save and the compare drops the
    sample. joystick.csv's `irq` column names the ticks taken before each run of accesses and
    `irq_at` the instruction the last of them was taken before (AmigaXDev d65d3eb): a tick on
    a row inside the read is in the window; on the write row (the gap since the previous call)
    or on a button read split off the last run, it is in the window if `irq_at` is.
    """
    calls, cur = [], None
    for line in (rd / 'trace/probe.csv').read_text().splitlines()[1:]:
        name = line.split(',')[1]
        if name == 'read':
            cur = dict(state=None, window=False, kept=False)
            calls.append(cur)
        elif cur is None:
            continue
        elif name in ('save', 'cmp'):
            cur['state'] = 'open' if name == 'save' else None
        elif name == 'irq0' and cur['state'] == 'open':
            cur['window'] = True
        elif name == 'stored':
            cur['kept'] = True
    rows = []
    for line in (rd / 'trace/joystick.csv').read_text().splitlines()[1:]:
        f = line.split(',')
        vectors = [v.split('x')[0] for v in f[5].split(';')] if f[5] else []
        at = int(f[6].split('+')[1], 16) if f[6].startswith('TD3.EXE+') else None
        row = dict(value=int(f[3]), repeat=int(f[4]), tick='08' in vectors and not blind,
                   last08=bool(vectors) and vectors[-1] == '08', at=at)
        if f[1] == '1':
            rows.append(dict(write=row, runs=[]))
        elif rows:
            rows[-1]['runs'].append(row)
    if move:
        k = next(i for i, c in enumerate(calls) if not c['window'])
        calls[k]['window'] = True
    if len(calls) != len(rows):
        raise Fail(f'JOY / {held}: {len(calls)} READ CALLS PROBED, {len(rows)} IN joystick.csv')

    def edge(row, where):
        if not row['tick']:
            return False
        if row['at'] is None:
            raise Fail(f'{where}: AN IRQ0 AT AN EDGE THAT irq_at DOES NOT PLACE')
        inside = WINDOW[0] <= row['at'] <= WINDOW[1]
        if inside and not row['last08']:
            # irq_at places only the last interrupt; an IRQ0 before it may be in the window too
            raise Fail(f'{where}: ANOTHER INTERRUPT AFTER THE IRQ0 IN THE WINDOW: UNPLACED')
        return inside        # outside: every listed IRQ0 came before the last interrupt
    edges = 0
    for k, (c, r) in enumerate(zip(calls, rows)):
        where = f'JOY / {held}: READ CALL {k + 1}'
        if c['kept'] == c['window']:
            raise Fail(f'{where} {"KEPT" if c["kept"] else "DROPPED"} ITS SAMPLE '
                       f'{"WITH" if c["kept"] else "WITHOUT"} AN IRQ0 BETWEEN THE SAVE AND THE COMPARE')
        runs = r['runs']
        split = (len(runs) > 1 and runs[-1]['repeat'] == 1 and runs[-1]['value'] == runs[-2]['value']
                 and runs[-1]['tick'])
        inside = any(x['tick'] for x in (runs[:-1] if split else runs))
        at_edge = edge(r['write'], where) or (split and edge(runs[-1], where))
        if (inside or at_edge) != c['window']:
            raise Fail(f'{where}: joystick.csv {"PUTS" if not c["window"] else "DOES NOT PUT"} '
                       f'AN IRQ0 IN THE WINDOW, THE PROBES {"DO NOT" if not c["window"] else "DO"}')
        edges += at_edge and not inside
    return len(calls), sum(not c['kept'] for c in calls), edges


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
        scene(rd, held)
        calls, dropped, edges = drops(rd, held)
        done[held] = (status, rd)
        print(f'{held}: DS:00C2 {HELD[held][1]}, steering bits {HELD[held][2]:02X}; '
              f'{n} gameport access runs; {dropped} of {calls} samples dropped, each predicted by '
              f'joystick.csv ({edges} by irq_at at the window edges); the scene holds')
    if a.plant:
        status, rd = done['left']
        tries = {
            'a wrong expected state': lambda: check(status, rd, 'left', ('', 6, 0x08)),
            'the left frame against the right scene': lambda: scene(rd, 'left', 'right'),
            'a moved tick': lambda: drops(rd, 'left', move=True),
            'joystick.csv read without its irq column': lambda: drops(rd, 'left', blind=True),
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
