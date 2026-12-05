#!/usr/bin/env python3
"""The reference loop (open work 2, P1): make ref CYCLES='fixed N'.

Two runs of the right-answer route (tools/dos/drive.script, the answer derived by
tools/code_wheel.py) from disposable copies of the configured tree, each with snapshots at
named milestones, checked by guest state:
  question  0000:0176  the call of the code-wheel question (image 00176), DS:0086 = 2
  right     0000:0187  after the right-answer store, DS:0086 = 2 and DS:0088 = 1
  drive     078C:008A  the 150th pass of the driving loop (image 0794A), DS:0086 = 5, DS:0088 = 1
and call probes at the pass head and in the driving loop's 5-tick wait (07BEB, one
random-number step an iteration, source inventory "Pacing"), written per pass to
waits.csv in each run directory (pass, steps), for the shared pass limiter's replay.
The clocks the game reads are pinned: the BIOS tick count (0 at arm), the DOS date, and the
host file times (the tree is copied with its times). REF PASS needs both runs to reach DONE
and every milestone with its guest state, the RAM (1 MiB), VRAM and DAC of each milestone
equal between the runs, the same wait steps for every pass, and the scene check
(tools/scenes.py, manifest/scenes.tsv) on each run's last snapshot. --plant also checks
that a flipped capture byte, a changed wait count, a wrong expected state, a black frame, a
road strip painted the pitched view's colour and a flipped cockpit pixel each fail, and
runs a route with a wrong answer, which must not reach the right milestone.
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
DGROUP = 0x2C12                      # DS at run time (load segment 105B + 1BB7)
DRIVE_PASS = 150                     # about 190 passes at the reference's 1,800 cycles
MILESTONES = [                       # (name, image offset, visits after the previous, state)
    ('question', 0x00176, 1, {0x86: 2}),
    ('right', 0x00187, 1, {0x86: 2, 0x88: 1}),
    ('drive', 0x0794A, DRIVE_PASS, {0x86: 5, 0x88: 1}),
]
PROBES = {'pass': 0x0794A, 'step': 0x07BEB}
CAPTURES = ('ram.bin', 'vram.bin', 'dac.bin')


class Fail(Exception):
    pass


def run(name: str, cycles: str, answer: str):
    route = code_wheel.script(TEMPLATE, answer, ROOT / f'tmp/dos/{name}.script')
    snaps = ','.join(f'{m}@TD3.EXE+{off:05X}#{n}' for m, off, n, _ in MILESTONES)
    probes = ','.join(f'TD3.EXE+{off:05X}:0={p}' for p, off in PROBES.items())
    env = dict(code_wheel.TRACE_ENV, DOSREF_SNAPSHOTS=snaps, DOSREF_PROBES=probes,
               DOSREF_BIOS_TICKS='0')
    status, rd = dosref_run.run(name, c_from=ROOT / 'tmp/dos/configured',
                                autoexec=code_wheel.AUTOEXEC, script=route, cycles=cycles,
                                time_limit_ms=90_000, cpu_seconds=900, wall_seconds=1800,
                                extra_env=env)
    return status, rd


def waits(rd: Path):
    """Generator steps in the 5-tick wait, per driving pass (the steps before the next pass)."""
    rows, n, steps = [], 0, None
    for line in (rd / 'trace/probe.csv').read_text().splitlines()[1:]:
        name = line.split(',')[1]
        if name == 'pass':
            if steps is not None:
                rows.append((n, steps))
            n, steps = n + 1, 0
        elif name == 'step' and steps is not None:
            steps += 1
    if steps is not None:
        rows.append((n, steps))
    (rd / 'waits.csv').write_text('pass,steps\n' + ''.join(f'{p},{s}\n' for p, s in rows))
    return rows


def check_state(rd: Path, milestones=MILESTONES):
    for m, _, _, state in milestones:
        snap = rd / f'trace/snap-{m}'
        if not snap.is_dir():
            raise Fail(f'REF / MILESTONE {m} NOT REACHED ({rd.relative_to(ROOT)})')
        ram = (snap / 'ram.bin').read_bytes()
        for off, want in state.items():
            got = ram[DGROUP * 16 + off]
            if got != want:
                raise Fail(f'REF / {m}: DS:{off:04X} = {got}, NOT {want}')


def check_scene(rd: Path, m: str = MILESTONES[-1][0], vram: bytes | None = None):
    snap = rd / f'trace/snap-{m}'
    v = vram if vram is not None else (snap / 'vram.bin').read_bytes()
    problems = scenes.check(MILESTONES[-1][0], v, (snap / 'dac.bin').read_bytes())
    if problems:
        raise Fail(f'REF / {m}: ' + '; '.join(problems))


def paint(vram: bytes, rows, cols, colour: int) -> bytes:
    """VRAM with the frame's pixels in rows x cols set to colour (chained layout)."""
    v = bytearray(vram)
    for y in rows:
        for x in cols:
            a = y * scenes.W + x
            v[((a & ~3) << 2) | (a & 3)] = colour
    return bytes(v)


def check_same(a: Path, b: Path, wa, wb, flip=None):
    for m, *_ in MILESTONES:
        for c in CAPTURES:
            x = (a / f'trace/snap-{m}/{c}').read_bytes()
            y = (b / f'trace/snap-{m}/{c}').read_bytes()
            if flip == (m, c):
                y = bytes([y[0] ^ 1]) + y[1:]
            if x != y:
                k = next(i for i in range(min(len(x), len(y))) if x[i] != y[i])
                raise Fail(f'REF / {m} {c} DIFFERS BETWEEN THE RUNS FROM BYTE {k:X}')
    if wa != wb:
        k = next((i for i in range(min(len(wa), len(wb))) if wa[i] != wb[i]), min(len(wa), len(wb)))
        raise Fail(f'REF / THE WAIT STEPS DIFFER BETWEEN THE RUNS FROM PASS {k + 1}')


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--cycles', default='fixed 1800')
    ap.add_argument('--plant', action='store_true', help='also run the planted defects')
    a = ap.parse_args()
    answer = code_wheel.answer(TEMPLATE, a.cycles)
    runs = []
    for k in (1, 2):
        status, rd = run(f'ref{k}', a.cycles, answer)
        if status != 0:
            raise Fail(f'REF / run {k} ended with status {status} ({rd.relative_to(ROOT)})')
        check_state(rd)
        check_scene(rd)
        runs.append((rd, waits(rd)))
    (ra, wa), (rb, wb) = runs
    if len(wa) < DRIVE_PASS:
        raise Fail(f'REF / ONLY {len(wa)} DRIVING PASSES')
    check_same(ra, rb, wa, wb)
    total = sum(s for _, s in wa)
    print(f'cycles {a.cycles}: milestones {", ".join(m for m, *_ in MILESTONES)} reached in both '
          f'runs with their guest state; RAM, VRAM and DAC equal at each; {len(wa)} passes, '
          f'{total} wait steps, equal per pass; the {MILESTONES[-1][0]} scene holds in both')
    if a.plant:
        plants = {
            'a flipped VRAM byte': lambda: check_same(ra, rb, wa, wb, flip=('drive', 'vram.bin')),
            'a changed wait count': lambda: check_same(ra, rb, wa, [(1, wb[0][1] + 1)] + wb[1:]),
            'a wrong expected state': lambda: check_state(
                ra, [('drive', 0, 0, {0x86: 4})]),
            'a black frame (the question snapshot)': lambda: check_scene(ra, 'question'),
            'the road painted 116 (the pitched view)': lambda: check_scene(ra, vram=paint(
                (ra / 'trace/snap-drive/vram.bin').read_bytes(), range(92, 102), range(130, 190), 116)),
            'a flipped cockpit pixel': lambda: check_scene(ra, vram=paint(
                (ra / 'trace/snap-drive/vram.bin').read_bytes(), [180], [10], 0xff)),
        }
        for what, f in plants.items():
            try:
                f()
            except Fail as e:
                print(f'planted {what}: failed as it must ({e})')
            else:
                raise Fail(f'REF / THE PLANTED DEFECT PASSED: {what}')
        wrong = '0000' if answer != '0000' else '1111'
        status, rd = run('ref-wrong', a.cycles, wrong)
        try:
            check_state(rd)
        except Fail as e:
            print(f'planted a wrong answer: failed as it must ({e})')
        else:
            raise Fail('REF / THE WRONG-ANSWER ROUTE REACHED THE RIGHT MILESTONE')
    print('REF PASS -', ra.relative_to(ROOT), rb.relative_to(ROOT))


if __name__ == '__main__':
    try:
        main()
    except (Fail, code_wheel.Fail) as e:
        sys.exit(f'REF FAIL: {e}')
