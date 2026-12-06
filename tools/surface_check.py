#!/usr/bin/env python3
"""TD3.EXE's external surface against the trace corpus (P2, gate 2): make surface-check.

The surface is SURFACE below: every software interrupt the game's own code calls (vector,
AH; INT 10h AH=00h with AL), every hardware interrupt taken in its code, every port it reads
or writes, and its display memory use, each with the runtime module of the vendored
src/runtime/ that serves it and what the game uses it for. Every run under tmp/dos/runs is
aggregated (interrupts.csv, ports.csv, vga.csv of the shared trace, MEASURED); an item the
traces show that SURFACE lacks fails, and so does an item of SURFACE no trace shows unless
it is marked DERIVED. --write regenerates docs/external-surface.md from SURFACE; without it
the document must equal the generated text. --plant checks that an unlisted port, an unlisted
service and a listed item no trace shows each fail. The code writes are checked by
make static-map-check, the files by make read-watch and the source inventory.
"""
from __future__ import annotations

import argparse
import csv
import glob
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RUNS = ROOT / 'tmp/dos/runs'
DOC = ROOT / 'docs/external-surface.md'
MOD = 'TD3.EXE'

# (kind, key) -> (runtime module, use, evidence). Keys: ('int', vector, ah[, al]),
# ('irq', vector), ('port', direction, port), ('vram', direction).
SURFACE = {
    ('int', 0x10, 0x00, 0x03): ('video.c', 'set text mode 3', 'MEASURED'),
    ('int', 0x10, 0x00, 0x13): ('video.c', 'set mode 13h, 320 x 200 x 256 chained (the game)', 'MEASURED'),
    ('int', 0x10, 0x0F): ('video.c', 'read the current mode', 'MEASURED'),
    ('int', 0x10, 0x1A): ('video.c', 'read the display combination', 'MEASURED'),
    ('int', 0x1A, 0x00): ('machine.c', "read the BIOS tick count: the delay routine at 16D31 polls it, ticks from the game's IRQ0 chaining the BIOS every eighth tick", 'MEASURED'),
    ('int', 0x21, 0x19): ('dos.c', 'current drive', 'MEASURED'),
    ('int', 0x21, 0x25): ('dos.c', 'set the vectors 00h, 08h, 09h and 24h', 'MEASURED'),
    ('int', 0x21, 0x30): ('dos.c', 'DOS version', 'MEASURED'),
    ('int', 0x21, 0x35): ('dos.c', 'get the vectors 00h, 08h, 09h and 24h', 'MEASURED'),
    ('int', 0x21, 0x3D): ('dos.c', "open the game's own files (source inventory)", 'MEASURED'),
    ('int', 0x21, 0x3E): ('dos.c', 'close', 'MEASURED'),
    ('int', 0x21, 0x3F): ('dos.c', 'read', 'MEASURED'),
    ('int', 0x21, 0x40): ('dos.c', 'write (PLAYDISK.DAT on a car change)', 'MEASURED'),
    ('int', 0x21, 0x42): ('dos.c', 'seek', 'MEASURED'),
    ('int', 0x21, 0x43): ('dos.c', 'file attributes', 'MEASURED'),
    ('int', 0x21, 0x44): ('dos.c', 'IOCTL 00h on handles 0-5 (the C run-time start-up)', 'MEASURED'),
    ('int', 0x21, 0x47): ('dos.c', 'current directory', 'MEASURED'),
    ('int', 0x21, 0x48): ('dos.c', 'allocate (ten blocks, none refused)', 'MEASURED'),
    ('int', 0x21, 0x49): ('dos.c', 'free', 'MEASURED'),
    ('int', 0x21, 0x4A): ('dos.c', 'resize', 'MEASURED'),
    ('int', 0x21, 0x4C): ('dos.c', 'exit, from the C run-time terminator at 19332 (never run on the routes)', 'DERIVED'),
    ('irq', 0x08): ('machine.c', "IRQ0 at 145.65 Hz, the game's handler 0C15:10E6, delivered asynchronously (design \"IRQ0 delivery\")", 'MEASURED'),
    ('irq', 0x09): ('input.c', "IRQ1, the game's keyboard handler 0C15:0E96 (its scancodes from input.c's keyboard model)", 'MEASURED'),
    ('port', 'in', 0x0040): ('ports.c', 'PIT channel 0 count, unlatched (the seed mix at 0C850)', 'MEASURED'),
    ('port', 'in', 0x0042): ('ports.c', "PIT channel 2 count, never programmed: a frozen 0529h (RT_PIT_UNLATCHED)", 'MEASURED'),
    ('port', 'out', 0x0040): ('ports.c', 'PIT channel 0 divisor (145.65 Hz)', 'MEASURED'),
    ('port', 'out', 0x0043): ('ports.c', 'PIT mode word 36h', 'MEASURED'),
    ('port', 'out', 0x0020): ('ports.c', 'PIC EOI from both handlers', 'MEASURED'),
    ('port', 'in', 0x0060): ('ports.c', 'keyboard data (the INT 9 handler)', 'MEASURED'),
    ('port', 'in', 0x0061): ('ports.c', 'keyboard control, read back for the acknowledge', 'MEASURED'),
    ('port', 'out', 0x0061): ('ports.c', 'keyboard acknowledge, bit 7 (20h, 30h, A0h, B0h; never the speaker bits)', 'MEASURED'),
    ('port', 'in', 0x0201): ('ports.c', 'gameport axes and buttons (0C15:0662, joystick on)', 'MEASURED'),
    ('port', 'out', 0x0201): ('ports.c', 'gameport one-shot trigger', 'MEASURED'),
    ('port', 'in', 0x0388): ('ports.c', 'Ad Lib status (the OPL timers, RT_DEV_OPL_TIMERS)', 'MEASURED'),
    ('port', 'out', 0x0388): ('ports.c', 'Ad Lib register index', 'MEASURED'),
    ('port', 'out', 0x0389): ('ports.c', 'Ad Lib register data (played by audio/fm_paula.c)', 'MEASURED'),
    ('port', 'out', 0x03C8): ('ports.c', 'DAC write index (video.c rt_dac_out)', 'MEASURED'),
    ('port', 'out', 0x03C9): ('ports.c', 'DAC data (video.c rt_dac_out)', 'MEASURED'),
    ('port', 'out', 0x03D4): ('ports.c', 'CRTC index and data as a word, 0Ch/0Dh the display start (17545, after a retrace wait)', 'MEASURED'),
    ('port', 'in', 0x03DA): ('ports.c', 'input status 1, the retrace waits', 'MEASURED'),
    ('vram', 'write'): ('video.c', 'mode 13h VRAM at A000h, chained, the frame copy rep movsw at 0D703 (the drawn-frame model, RT_FRAME_DRAWN)', 'MEASURED'),
    ('vram', 'read'): ('video.c', 'mode 13h VRAM read back by the game', 'MEASURED'),
}


class Fail(Exception):
    pass


def traced() -> set[tuple]:
    out = set()
    for t in sorted(glob.glob(str(RUNS / '*/trace'))):
        t = Path(t)
        if not (t / 'interrupts.csv').exists():
            continue
        for r in csv.DictReader((t / 'interrupts.csv').open()):
            if r['source_module'] != MOD:
                continue
            v, ax = int(r['vector'], 16), int(r['ax'], 16)
            if r['type'] == '0':
                out.add(('irq', v))
            elif v == 0x10 and ax >> 8 == 0:
                out.add(('int', v, 0, ax & 0xFF))
            else:
                out.add(('int', v, ax >> 8))
        for r in csv.DictReader((t / 'ports.csv').open()):
            if r['source_module'] == MOD:
                out.add(('port', r['direction'], int(r['port'], 16)))
        for r in csv.DictReader((t / 'vga.csv').open()):
            if r['source_module'] == MOD:
                out.add(('vram', r['direction']))
    return out


def check(seen: set[tuple], surface: dict):
    extra = sorted(seen - set(surface), key=str)
    if extra:
        raise Fail('NOT IN THE SURFACE: ' + ', '.join(label(k) for k in extra))
    unseen = sorted((k for k in set(surface) - seen if surface[k][2] != 'DERIVED'), key=str)
    if unseen:
        raise Fail('LISTED BUT NO TRACE SHOWS IT: ' + ', '.join(label(k) for k in unseen))


def label(k: tuple) -> str:
    if k[0] == 'int':
        return f'INT {k[1]:02X}h AH={k[2]:02X}h' + (f' AL={k[3]:02X}h' if len(k) > 3 else '')
    if k[0] == 'irq':
        return f'IRQ{k[1] - 8} (vector {k[1]:02X}h)'
    if k[0] == 'port':
        return f'{k[1]} {k[2]:03X}h'
    return f'VRAM {k[1]}'


def document(n: int) -> str:
    out = ['# External surface', '',
           "TD3.EXE's calls into DOS and the BIOS, its interrupts, ports and display memory, with "
           "the vendored runtime module (`src/runtime/`) that serves each. Generated by "
           "`tools/surface_check.py --write` and checked against the trace corpus by "
           "`make surface-check` (every item MEASURED on the reference routes unless marked "
           "DERIVED). The code writes are classified in the source inventory and checked by "
           "`make static-map-check`; the details and the files opened are in the "
           "[source inventory](source-inventory.md), \"Devices and services\".", '']
    for kind, title in (('int', 'Software interrupts'), ('irq', 'Hardware interrupts'),
                        ('port', 'Ports'), ('vram', 'Display memory')):
        out += [f'## {title}', '', '| Item | Runtime | Use | Evidence |', '|---|---|---|---|']
        for k in sorted((k for k in SURFACE if k[0] == kind), key=lambda k: k[1:]):
            mod, use, ev = SURFACE[k]
            out.append(f'| {label(k)} | `{mod}` | {use} | {ev} |')
        out.append('')
    return '\n'.join(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--write', action='store_true', help='write docs/external-surface.md')
    ap.add_argument('--plant', action='store_true', help='also run the planted defects')
    a = ap.parse_args()
    seen = traced()
    if not seen:
        raise Fail('no traces under tmp/dos/runs')
    check(seen, SURFACE)
    text = document(len(seen))
    if a.write:
        DOC.write_text(text)
    elif not DOC.exists() or DOC.read_text() != text:
        raise Fail('docs/external-surface.md differs from SURFACE (--write)')
    if a.plant:
        some = next(iter(SURFACE))
        plants = {
            'an unlisted port': lambda: check(seen | {('port', 'in', 0x0022)}, SURFACE),
            'an unlisted service': lambda: check(seen | {('int', 0x21, 0x3C)}, SURFACE),
            'a listed item no trace shows': lambda: check(seen - {some}, SURFACE),
        }
        for what, f in plants.items():
            try:
                f()
            except Fail as e:
                print(f'planted {what}: failed as it must ({e})')
            else:
                raise Fail(f'THE PLANTED DEFECT PASSED: {what}')
    print(f'SURFACE PASS - {len(SURFACE)} items, {len(seen)} traced, '
          f'{len(glob.glob(str(RUNS / "*/trace/interrupts.csv")))} traces')


if __name__ == '__main__':
    try:
        main()
    except Fail as e:
        sys.exit(f'SURFACE FAIL: {e}')
