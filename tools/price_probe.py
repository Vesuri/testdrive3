#!/usr/bin/env python3
"""Work per driving pass, for pricing the target (design "Amiga CPU"): make price CYCLES='fixed N'.

The right-answer route (tools/dos/drive.script up to the code-wheel answer, from
tools/code_wheel.py) with the drive's inputs on pass counts, so the drive does not depend on
the cycle setting through emulated milliseconds: TAPS up-arrow taps, one every EVERY visits of
the pass head 078C:008A (image 0794A). Once the keys are done, snapshots at the pass head and
at the entry of the 5-tick wait (078C:031D, image 07BDD) for PASSES passes give each pass's
instructions of work (head to wait) and of waiting (wait to the next head), from the
snapshots' instruction counts. PRICE PASS needs every snapshot, the right-answer path
(DS:0088 = 1) and the drive (DS:0086 = 5) at the first and the last, and the last one's
scene (tools/scenes.py, rows price) with the car moving. --plant also checks that a missing
snapshot, a wrong expected state and the road painted over each fail.
"""
from __future__ import annotations

import argparse
import re
import statistics
import sys
from pathlib import Path

import code_wheel
import dosref_run
import scenes

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = ROOT / 'tools/dos/drive.script'
DGROUP = 0x2C12
HEAD, WAIT = 'TD3.EXE+0794A', 'TD3.EXE+07BDD'
TAPS, EVERY, PASSES = 40, 3, 60
STATE = {0x86: 5, 0x88: 1}


class Fail(Exception):
    pass


def run(cycles: str):
    answer = code_wheel.answer(TEMPLATE, cycles)
    route = code_wheel.script(TEMPLATE, answer, ROOT / 'tmp/dos/price.script', stop_after_answer=True)
    lines = route.read_text().splitlines()
    route.write_text('\n'.join(lines[:-2] + ['delay 200000', 'done']) + '\n')
    snaps = []
    for k in range(PASSES):
        snaps += [f'h{k}@{HEAD}#1', f'w{k}@{WAIT}#1']
    snaps.append(f'h{PASSES}@{HEAD}#1')
    env = dict(code_wheel.TRACE_ENV, DOSREF_BIOS_TICKS='0',
               DOSREF_KEYS=','.join(f'{HEAD}#{EVERY}=up' for _ in range(TAPS)),
               DOSREF_SNAPSHOTS=','.join(snaps), DOSREF_EXIT_AFTER=f'h{PASSES}')
    _, rd = dosref_run.run('price-' + cycles.replace(' ', ''), c_from=ROOT / 'tmp/dos/configured',
                           autoexec=code_wheel.AUTOEXEC, script=route, cycles=cycles,
                           time_limit_ms=200_000, cpu_seconds=1500, wall_seconds=3000,
                           extra_env=env)
    return rd


def measure(rd: Path, drop=None, state=STATE):
    snap = rd / 'trace'
    where = rd.relative_to(ROOT)

    def icount(name):
        if name == drop or not (snap / f'snap-{name}').is_dir():
            raise Fail(f'PRICE / SNAPSHOT {name} NOT TAKEN ({where})')
        return int(re.search(r'icount=(\d+)', (snap / f'snap-{name}/regs.txt').read_text()).group(1))
    work = [icount(f'w{k}') - icount(f'h{k}') for k in range(PASSES)]
    wait = [icount(f'h{k + 1}') - icount(f'w{k}') for k in range(PASSES)]
    for name in ('h0', f'h{PASSES}'):
        ram = (snap / f'snap-{name}/ram.bin').read_bytes()
        for off, want in state.items():
            if ram[DGROUP * 16 + off] != want:
                raise Fail(f'PRICE / {name}: DS:{off:04X} = {ram[DGROUP * 16 + off]}, NOT {want}')
    return work, wait


def scene(rd: Path, vram: bytes | None = None):
    """The last snapshot's scene (manifest/scenes.tsv, rows price: the cockpit, the road ahead;
    a hill hides the sky band there) and the car moving (DGROUP:1292 above 0)."""
    snap = rd / f'trace/snap-h{PASSES}'
    v = vram if vram is not None else (snap / 'vram.bin').read_bytes()
    problems = scenes.check('price', v, (snap / 'dac.bin').read_bytes())
    if problems:
        raise Fail(f'PRICE / h{PASSES}: ' + '; '.join(problems))
    ram = (snap / 'ram.bin').read_bytes()
    speed = int.from_bytes(ram[DGROUP * 16 + 0x1292:DGROUP * 16 + 0x1294], 'little')
    if not 0 < speed < 0x8000:
        raise Fail(f'PRICE / h{PASSES}: THE CAR IS NOT MOVING (DS:1292 = {speed})')
    return speed


def painted_road(rd: Path) -> bytes:
    v = bytearray((rd / f'trace/snap-h{PASSES}/vram.bin').read_bytes())
    for y in range(92, 102):
        for x in range(130, 190):
            a = y * scenes.W + x
            v[((a & ~3) << 2) | (a & 3)] = 116
    return bytes(v)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--cycles', default='fixed 1800')
    ap.add_argument('--plant', action='store_true', help='also run the planted defects')
    a = ap.parse_args()
    rd = run(a.cycles)
    work, wait = measure(rd)
    speed = scene(rd)
    print(f'cycles {a.cycles}: {PASSES} passes after {TAPS} taps; instructions of work a pass '
          f'median {statistics.median(work):.0f} ({min(work)}-{max(work)}), '
          f'of waiting median {statistics.median(wait):.0f} ({min(wait)}-{max(wait)}); '
          f'the last scene holds, the car moving (speed {speed})')
    if a.plant:
        for what, f in {'a missing snapshot': lambda: measure(rd, drop=f'w{PASSES // 2}'),
                        'a wrong expected state': lambda: measure(rd, state={0x86: 4}),
                        'the road painted 116': lambda: scene(rd, painted_road(rd))}.items():
            try:
                f()
            except Fail as e:
                print(f'planted {what}: failed as it must ({e})')
            else:
                raise Fail(f'PRICE / THE PLANTED DEFECT PASSED: {what}')
    print('PRICE PASS -', rd.relative_to(ROOT))


if __name__ == '__main__':
    try:
        main()
    except (Fail, code_wheel.Fail) as e:
        sys.exit(f'PRICE FAIL: {e}')
