#!/usr/bin/env python3
"""The select screen's car turned by time (annotations/hle.csv menu_spin): make menu-spin.

Enter at the introduction in the freely running host image. From the select screen's entry to
the start of each car draw, compare the car's cumulative turn (DS:A92F) with elapsed display
fields at three machine speeds on both PAL and NTSC. The turn must match within two units to
allow for sampling on the other side of a field boundary from the hook. After the world step,
the car's rendered yaw (DS:A930) must still equal its target. The box's colour (AX at
01EE:173B) must be 0Fh while DS:00A0 / 29 is even and 07h while odd. The plant leaves the guest's
original two units per pass and blink by pass count enabled. The yaw plant makes the rendered
yaw trail the target before the world step. Both controls must fail.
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
WINDOW = 870            # game ticks, about six seconds and more than one full turn at 50 Hz


def measure(tick: int, field_hz: int, spin: int, yaw_plant: bool):
    h = HP.Host(HP.ELF, HP.TREE, tick)
    h.e.write(h.syms['port_menu_spin'], bytes([spin]))
    field_addr = h.syms['rt_fields']
    seen = []
    yaws = []
    colours = []

    def sample(g):
        ticks = int.from_bytes(g[0xA0:0xA2], 'little')
        field = int.from_bytes(h.mem(field_addr, 4), 'big')
        return ticks, field, g[0xA92F]

    @U.CODE_CB
    def entry(uc, addr, size, user):
        seen.append(sample(h.guest(DGROUP, 0xB000)))

    @U.CODE_CB
    def draw(uc, addr, size, user):
        g = h.guest(DGROUP, 0xB000)
        if seen and g[0x86] == 4:
            seen.append(sample(g))
            if yaw_plant:
                # The game's world step advances this yaw by eight if it trails by four.
                h.e.write(HP.TOP - (DGROUP + 0xA930), bytes([(g[0xA92F] - 4) & 0xFF]))

    @U.CODE_CB
    def render(uc, addr, size, user):
        g = h.guest(DGROUP, 0xB000)
        if seen and g[0x86] == 4:
            yaws.append((g[0xA92F], g[0xA930]))

    @U.CODE_CB
    def colour(uc, addr, size, user):
        g = h.guest(DGROUP, 0xB000)
        if not seen or g[0x86] != 4:
            return
        ticks = int.from_bytes(g[0xA0:0xA2], 'little')
        colours.append((ticks, h.r('d0') & 0xFFFF))
        if (ticks - seen[0][0]) & 0xFFFF >= WINDOW:
            h.reached = True
            h.e.stop()

    for label, hook in (('T_035E8', entry), ('T_035F8', draw), ('T_15774', render), ('T_0361B', colour)):
        addr = h.syms[label]
        h.e.hook_range(U.HOOK_CODE, hook, addr, addr)
    h.run([('@15000', 'enter')], '', (15_000 + 4 * WINDOW) * tick, field_hz=field_hz)
    if not h.reached or len(colours) < 3 or len(seen) != len(colours) + 1 or len(yaws) != len(colours):
        raise SystemExit(f'MENU SPIN FAIL: at {field_hz} Hz and {tick} instructions a tick the select screen '
                         f'was not measured ({len(colours)} passes, {h.stop_why or h.exit or "budget"})')
    first_field = seen[0][1]
    turn = max_error = 0
    for (_, _, previous_angle), (_, field, angle) in zip(seen, seen[1:]):
        turn += (angle - previous_angle) & 0xFF
        max_error = max(max_error, abs(turn - (field - first_field)))
    wrong = sum(1 for t, c in colours if c != (0x0F if (t // 29) % 2 == 0 else 0x07))
    wrong_yaw = sum(1 for target, rendered in yaws if rendered != target)
    return seen[-1][1] - first_field, turn, max_error, len(colours), wrong, wrong_yaw


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    plant = ap.add_mutually_exclusive_group()
    plant.add_argument('--plant', action='store_true', help='port_menu_spin 0: the original\'s add a pass')
    plant.add_argument('--yaw-plant', action='store_true', help='let the original turn overshoot the preview target')
    a = ap.parse_args()
    tag = ' (yaw plant)' if a.yaw_plant else ' (plant)' if a.plant else ''
    bad = []
    cases = [(50, SPEEDS[-1])] if a.yaw_plant else [(hz, tick) for hz in (50, 60) for tick in SPEEDS]
    for field_hz, tick in cases:
        fields, turn, max_error, boxes, wrong, wrong_yaw = measure(tick, field_hz, int(not a.plant), a.yaw_plant)
        case = f'{field_hz} Hz, {tick} instructions a tick'
        print(f'{case}: {turn} angle units in {fields} fields over {boxes} passes, '
              f'max error {max_error}; yaw off target at {wrong_yaw} passes; box colour off the ticks at {wrong} passes')
        if fields <= 256:
            bad.append(f'{case}: only {fields} fields measured')
        if max_error > 2:
            bad.append(f'{case}: rotation error {max_error} exceeds 2 units')
        if wrong_yaw:
            bad.append(f'{case}: rendered yaw differs from target at {wrong_yaw} of {boxes} passes')
        if wrong:
            bad.append(f'{case}: box colour off the ticks at {wrong} of {boxes} passes')
    if bad:
        print('MENU SPIN FAIL' + tag + ':\n  ' + '\n  '.join(bad))
        return 1
    print('MENU SPIN PASS' + tag)
    return 0


if __name__ == '__main__':
    sys.exit(main())
