#!/usr/bin/env python3
"""The select screen's car turned by time (annotations/hle.csv menu_spin): make menu-spin.

The host image (build/host/td3.elf) run freely as tools/host_play.py runs it, Enter at the
introduction, then on the main select screen (DS:0086 4) the car's turn DS:A92F and the game's
ticks DS:00A0 read at each of its passes (the world step T_1568B at the loop's head), at three
machine speeds: 160,000, 40,000 and 10,000 host instructions a tick, passes of about 5, 22 and
115 ticks (MEASURED on the host). With port_menu_spin set (the Amiga image's default; the host
image's is 0) the turn over the screen's game time must be 2 for each 29 ticks, within 2, at
every speed: the rotation's speed independent of the frame rate. The selection box's colour (AX at
01EE:173B, annotations/hle.csv menu_blink) must be 0Fh while DS:00A0 / 29 is even and 07h while odd
at every pass. --plant leaves port_menu_spin 0, the original's add of 2 a pass and colour by the
pass count: the fast and slow speeds turn at another rate and the colour follows the passes, so the
check must fail.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import host_play as HP  # noqa: E402
import uc as U  # noqa: E402

DGROUP = 0x2C120
SPEEDS = (160_000, 40_000, 10_000)
WINDOW = 870            # the screen's game ticks measured: 60 units of turn, 30 of the original's passes


def measure(tick: int, spin: int):
    h = HP.Host(HP.ELF, HP.TREE, tick)
    h.e.write(h.syms['port_menu_spin'], bytes([spin]))
    seen = []
    colours = []

    @U.CODE_CB
    def colour(uc, addr, size, user):
        g = h.guest(DGROUP, 0xB000)
        if g[0x86] == 4:
            colours.append((int.from_bytes(g[0xA0:0xA2], 'little'), h.r('d0') & 0xFFFF))

    @U.CODE_CB
    def head(uc, addr, size, user):
        g = h.guest(DGROUP, 0xB000)
        if g[0x86] != 4:
            return
        seen.append((int.from_bytes(g[0xA0:0xA2], 'little'), g[0xA92F]))
        if len(seen) > 3 and (seen[-1][0] - seen[2][0]) & 0xFFFF >= WINDOW:
            h.reached = True
            h.e.stop()

    h.e.hook_range(U.HOOK_CODE, head, h.syms['T_1568B'], h.syms['T_1568B'])
    h.e.hook_range(U.HOOK_CODE, colour, h.syms['T_0361B'], h.syms['T_0361B'])
    h.run([('@15000', 'enter')], '', (15_000 + 4 * WINDOW) * tick)
    if not h.reached:
        raise SystemExit(f'MENU SPIN FAIL: at {tick} instructions a tick the select screen was not measured '
                         f'({len(seen)} passes seen, {h.stop_why or h.exit or "budget"})')
    # From the loop's first pass on (the world step at 01EE:1718, just after the entry, 01EE:1708; the first sample
    # is the step before the loop): the turn counts from the entry (menu_entry), so its first passes take no jump.
    seen = seen[1:]
    ticks = (seen[-1][0] - seen[0][0]) & 0xFFFF
    turn = sum((b[1] - a[1]) & 0xFF for a, b in zip(seen, seen[1:]))
    wrong = sum(1 for t, c in colours if c != (0x0F if (t // 29) % 2 == 0 else 0x07))
    return len(seen) - 1, ticks, turn, len(colours), wrong


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--plant', action='store_true', help='port_menu_spin 0: the original\'s add a pass')
    a = ap.parse_args()
    tag = ' (plant)' if a.plant else ''
    bad = []
    for tick in SPEEDS:
        passes, ticks, turn, boxes, wrong = measure(tick, 0 if a.plant else 1)
        want = 2 * ticks / 29
        print(f'{tick} instructions a tick: {passes} passes over {ticks} ticks ({ticks / max(passes, 1):.1f} a pass), '
              f'the turn {turn} against {want:.1f}; the box\'s colour off the ticks at {wrong} of {boxes} passes')
        if abs(turn - want) > 2:
            bad.append(f'at {tick} instructions a tick the turn {turn} over {ticks} ticks, not {want:.1f}')
        if not boxes or wrong:
            bad.append(f'at {tick} instructions a tick the box\'s colour off the ticks at {wrong} of {boxes} passes')
    if bad:
        print('MENU SPIN FAIL' + tag + ':\n  ' + '\n  '.join(bad))
        return 1
    print('MENU SPIN PASS' + tag)
    return 0


if __name__ == '__main__':
    sys.exit(main())
