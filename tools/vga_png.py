#!/usr/bin/env python3
"""Render a script `vga` dump (shared DOSBox-X script patch) of chained mode 13h as a PNG.

The dump is one text header line, 768 six-bit DAC bytes, then VRAM. DOSBox-X stores chained
mode-13h byte a at vram[((a & ~3) << 2) | (a & 3)] (shared reference/dos-reference.md).
Usage: vga_png.py DUMP.vga [OUT.png]; prints the header and the number of colours used.
"""
import sys
from pathlib import Path

from PIL import Image


def render(path: Path):
    data = path.read_bytes()
    nl = data.index(b'\n')
    header = data[:nl].decode()
    if ' mode=13 ' not in header + ' ':
        raise SystemExit(f'vga_png: not mode 13h: {header}')
    dac = data[nl + 1:nl + 1 + 768]
    vram = data[nl + 1 + 768:]
    start = int(header.split('crtc_start=')[1].split()[0], 16) * 4
    pix = bytes(vram[(((start + a) & ~3) << 2) | ((start + a) & 3)] for a in range(320 * 200))
    img = Image.frombytes('P', (320, 200), pix)
    img.putpalette(bytes(min(255, v * 255 // 63) for v in dac))
    return header, img, len(set(pix))


def main():
    src = Path(sys.argv[1])
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else src.with_suffix('.png')
    header, img, colours = render(src)
    img.resize((640, 400), Image.NEAREST).save(out)
    print(f'{out}: {header}, {colours} colours')


if __name__ == '__main__':
    main()
