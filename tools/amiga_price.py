#!/usr/bin/env python3
"""Price the driving pass on the Amiga (open work 2): make amiga-price.

build/amiga-pass/out/Td3.elf (the original's pacing, a whole pass a frame: make amiga-pass; the
default image's fixed step leaves the drawing out of most runs) on the shared a1200-030 preset through amiga/price.gdb: into the drive, the
car moving, 20 passes, then 6 passes with the emulated time at every mark (the fields since
the takeover and the beam's line, a field being 313 PAL lines; breakpoints stop the
emulation, not its time). For each whole pass it prints the fields from the head 078C:008A to
the call at 07AFA, in 0E0A:75EB (07AFA-07B03), 0E0A:76D4 (07B09-07B13), the frame copy's call
0C15:13D6 (07B45-07B4F), to the wait at 07BDD (its first hit; 07BDD is also the wait's loop)
and in the wait (the frame cap's), and the fields of the Amiga's conversion in the pass
(amiga_convert_lines, the beam lines spent in Td3::finishDisplayUpdate: the c2p of the rows
marked, the copper's start and the palette). The present runs in the field task after a
vertical blank, so its time also shows in whichever part it interrupted.
Interrupts are counted where they land.

PRICE PASS needs 5 or more whole passes, each with every mark once and in order, and the conversion
run in each. --plant also reads the log with the 07B09 and 07B45 marks swapped, which the order
check must catch.
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FIXTURE = ROOT / 'amiga/price.gdb'
LOG = ROOT / 'tmp/work/amiga-price.gdb.log'
LINES = 313
ORDER = ['T_0794A', 'T_07AFA', 'T_07B03', 'T_07B09', 'T_07B13', 'T_07B45', 'T_07B4F', 'T_07BDD']
PARTS = [('head to 07AFA', 'T_0794A', 'T_07AFA'), ('0E0A:75EB (07AFA)', 'T_07AFA', 'T_07B03'),
         ('07B03 to 07B09', 'T_07B03', 'T_07B09'), ('0E0A:76D4 (07B09)', 'T_07B09', 'T_07B13'),
         ('07B13 to 07B45', 'T_07B13', 'T_07B45'), ('frame copy call (07B45)', 'T_07B45', 'T_07B4F'),
         ('07B4F to the wait', 'T_07B4F', 'T_07BDD'), ('the wait', 'T_07BDD', 'T_0794A')]


def launch() -> str:
    env = dict(os.environ, TD3_ELF=str(ROOT / 'build/amiga-pass/out/Td3.elf'), WINDOW='none')
    r = subprocess.run(['/bin/bash', '-c', '. amiga/env.sh && python3 tools/gate_launch.py '
                        f'amiga/debug.sh "{FIXTURE}" ../build/amiga-pass/out/Td3.exe'],
                       cwd=ROOT, env=env, text=True, capture_output=True)
    out = r.stdout + r.stderr
    LOG.write_text(out)
    return out


def events(out: str, swap: bool = False) -> list[tuple[str, float, int, int]]:
    ev = []
    for m in re.finditer(r'^TD3_PRICE_AT (\S+) (\d+) ([0-9a-f]{4}) ([0-9a-f]{4}) (\d+) (\d+)$', out, re.M):
        line = (int(m[3], 16) & 1) << 8 | int(m[4], 16) >> 8
        name = m[1]
        if swap:
            name = {'T_07B09': 'T_07B45', 'T_07B45': 'T_07B09'}.get(name, name)
        if name == 'T_07BDD' and ev and ev[-1][0] == name:
            continue  # the wait's entry is also its loop: its first hit starts the wait
        ev.append((name, int(m[2]) + line / LINES, int(m[5]), int(m[6])))
    return ev


def price(ev) -> tuple[list[list[float]], list[float], list[int], list[str]]:
    heads = [i for i, e in enumerate(ev) if e[0] == 'T_0794A']
    rows, convs, crows, bad = [], [], [], []
    for k in range(len(heads) - 1):
        seq = ev[heads[k]:heads[k + 1] + 1]
        names = [e[0] for e in seq]
        if names != ORDER + ['T_0794A']:
            bad.append(f'pass {k}: marks {names}')
            continue
        at = {e[0]: e[1] for e in seq[:-1]}
        end = seq[-1][1]
        rows.append([(end if b == 'T_0794A' else at[b]) - at[a] for _, a, b in PARTS])
        conv = (seq[-1][2] - seq[0][2]) / LINES
        if conv <= 0:
            bad.append(f'pass {k}: no conversion counted')
        convs.append(conv)
        crows.append(seq[-1][3] - seq[0][3])
    if len(rows) < 5:
        bad.append(f'{len(rows)} whole passes')
    return rows, convs, crows, bad


def table(rows, convs, crows) -> list[str]:
    n = len(rows)
    out = [f'{"fields":26}' + ''.join(f'{f"pass {k}":>8}' for k in range(n)) + f'{"mean":>8}']
    for j, (name, _, _) in enumerate(PARTS):
        v = [r[j] for r in rows]
        out.append(f'{name:26}' + ''.join(f'{x:8.2f}' for x in v) + f'{sum(v) / n:8.2f}')
    tot = [sum(r) for r in rows]
    out.append(f'{"the pass":26}' + ''.join(f'{x:8.2f}' for x in tot) + f'{sum(tot) / n:8.2f}')
    out.append(f'{"  of it the conversion":26}' + ''.join(f'{x:8.2f}' for x in convs) + f'{sum(convs) / n:8.2f}')
    out.append(f'{"  rows converted":26}' + ''.join(f'{x:8d}' for x in crows) + f'{sum(crows) / n:8.1f}')
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--plant', action='store_true')
    ap.add_argument('--log', type=Path, help='read a saved fixture log instead of running')
    a = ap.parse_args()
    out = a.log.read_text() if a.log else launch()
    if 'TD3_PRICE_DONE' not in out:
        print(out[-3000:])
        print('PRICE FAIL: the fixture did not finish')
        return 1
    rows, convs, crows, bad = price(events(out))
    if rows:
        print('\n'.join(table(rows, convs, crows)))
    if a.plant:
        *_, pbad = price(events(out, swap=True))
        print('price plant (07B09 and 07B45 swapped): ' + ('caught' if pbad else 'NOT CAUGHT'))
        if not pbad:
            bad.append('the plant was not caught')
    if bad:
        print('PRICE FAIL:\n  ' + '\n  '.join(bad))
        return 1
    print('PRICE PASS (a1200-030)')
    return 0


if __name__ == '__main__':
    sys.exit(main())
