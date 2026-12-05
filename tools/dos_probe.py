#!/usr/bin/env python3
"""The launch's DOS and BIOS answers on the reference, for src/port/ (make dos-probe).

The game never calls INT 21h AH=1Bh or AH=36h (MEASURED on the reference route), but the
runtime answers AH=1Bh from RT_DRIVE_* and writes drive C:'s media byte at RT_MEDIA_SEG:OFF
at start. This measures them: a probe program of our own (PROBE.COM, assembled here, no
original material) runs from C:\\TD3 of a disposable copy of the configured tree on the
pinned DOSBox-X, calls AH=1Bh and AH=36h (DL=0, the current drive) and writes the
registers to PROBE.OUT, then the attribute controller's palette and overscan at the launch
(INT 10h AX=1009h, the port's attr_palette; the game never asks for them, but the runtime
answers from them). PROBE PASS needs the file, AH=36h's AX not FFFFh, and the two calls'
sector size and cluster sizes to agree. --plant also checks that a missing file and
a probe that asks drive Z: (DL=26, the shell's drive) each fail.
"""
from __future__ import annotations

import argparse
import shutil
import struct
import sys
from pathlib import Path

import dosref_run

ROOT = Path(__file__).resolve().parent.parent


class Fail(Exception):
    pass


def probe_com(drive: int = 0) -> bytes:
    """AH=1Bh, AH=36h DL=drive, INT 10h AX=1009h; 41 bytes to PROBE.OUT; exit 0. Origin 100h."""
    buf, name = 0x100 + 0xC0, 0x100 + 0xF0
    w = lambda v: struct.pack('<H', v)
    code = b''.join([
        b'\xb4\x1b\xcd\x21',                        # mov ah,1Bh; int 21h
        b'\x2e\xa2' + w(buf),                       # mov cs:[buf],al     sectors a cluster
        b'\x2e\x89\x0e' + w(buf + 2),               # mov cs:[buf+2],cx   bytes a sector
        b'\x2e\x89\x16' + w(buf + 4),               # mov cs:[buf+4],dx   clusters
        b'\x2e\x89\x1e' + w(buf + 6),               # mov cs:[buf+6],bx   media byte offset
        b'\x2e\x8c\x1e' + w(buf + 8),               # mov cs:[buf+8],ds   media byte segment
        b'\x8a\x07',                                # mov al,[bx]
        b'\x2e\xa2' + w(buf + 10),                  # mov cs:[buf+10],al  media byte
        b'\x0e\x1f',                                # push cs; pop ds
        b'\xb4\x36\xb2' + bytes([drive]),           # mov ah,36h; mov dl,drive
        b'\xcd\x21',                                # int 21h
        b'\xa3' + w(buf + 12),                      # mov [buf+12],ax     sectors a cluster
        b'\x89\x1e' + w(buf + 14),                  # mov [buf+14],bx     free clusters
        b'\x89\x0e' + w(buf + 16),                  # mov [buf+16],cx     bytes a sector
        b'\x89\x16' + w(buf + 18),                  # mov [buf+18],dx     clusters
        b'\xb8\x09\x10\x0e\x07\xba' + w(buf + 24),   # mov ax,1009h; push cs; pop es; mov dx,buf+24
        b'\xcd\x10',                                # int 10h             17 palette bytes
        b'\xb4\x3c\x31\xc9\xba' + w(name),          # mov ah,3Ch; xor cx,cx; mov dx,name
        b'\xcd\x21\x89\xc3',                        # int 21h; mov bx,ax
        b'\xb4\x40\xb9\x29\x00\xba' + w(buf),       # mov ah,40h; mov cx,41; mov dx,buf
        b'\xcd\x21\xb4\x3e\xcd\x21',                # int 21h; mov ah,3Eh; int 21h
        b'\xb8\x00\x4c\xcd\x21',                    # mov ax,4C00h; int 21h
    ])
    assert len(code) <= 0xC0
    image = bytearray(0x100)
    image[:len(code)] = code
    image[0xF0:0xFA] = b'PROBE.OUT\0'
    return bytes(image)


def run(name: str, drive: int = 0):
    src = ROOT / f'tmp/dos/{name}-tree'        # a disposable copy of our own, remade each run
    if src.exists():
        shutil.rmtree(src)
    dosref_run.copy_tree(ROOT / 'tmp/dos/configured', src)
    (src / 'TD3/PROBE.COM').write_bytes(probe_com(drive))
    status, rd = dosref_run.run(name, c_from=src, autoexec=['c:', 'cd \\td3', 'probe'],
                                time_limit_ms=20_000, cpu_seconds=120, wall_seconds=600)
    return status, rd


def check(rd: Path, drop=False):
    out = rd / 'c/TD3/PROBE.OUT'
    if drop or not out.is_file():
        raise Fail(f'PROBE / NO PROBE.OUT ({rd.relative_to(ROOT)})')
    b = out.read_bytes()
    if len(b) != 41:
        raise Fail(f'PROBE / PROBE.OUT HAS {len(b)} BYTES, NOT 41')
    spc, bps, clusters, moff, mseg = b[0], *struct.unpack_from('<4H', b, 2)
    media = b[10]
    ax, free, bps36, clusters36 = struct.unpack_from('<4H', b, 12)
    if ax == 0xFFFF:
        raise Fail('PROBE / AH=36h ANSWERED AN INVALID DRIVE')
    if (ax, bps36) != (spc, bps):
        raise Fail(f'PROBE / AH=1Bh {spc} SECTORS OF {bps} BYTES, AH=36h {ax} OF {bps36}')
    return dict(RT_DRIVE_CLUSTER_SECTORS=spc, RT_DRIVE_SECTOR_BYTES=bps, RT_DRIVE_CLUSTERS=clusters,
                RT_MEDIA_SEG=mseg, RT_MEDIA_OFF=moff, RT_MEDIA_BYTE=media,
                RT_DRIVE_FREE_CLUSTERS=free, clusters36=clusters36, attr_palette=b[24:41])


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--plant', action='store_true', help='also run the planted defects')
    a = ap.parse_args()
    status, rd = run('probe')
    if status not in (0, 2):        # 2: no route script, so no DONE; PROBE.OUT is the pass signal
        raise Fail(f'PROBE / run ended with status {status}')
    for k, v in check(rd).items():
        print(f'{k} ' + (v.hex(' ') if isinstance(v, bytes) else f'0x{v:04x}'))
    if a.plant:
        tries = {'a missing PROBE.OUT': lambda: check(rd, drop=True),
                 'a probe of drive Z:': lambda: check(run('probe-plant-z', drive=26)[1])}
        for what, f in tries.items():
            try:
                f()
            except Fail as e:
                print(f'planted {what}: failed as it must ({e})')
            else:
                raise Fail(f'PROBE / THE PLANTED DEFECT PASSED: {what}')
    print('PROBE PASS -', rd.relative_to(ROOT))


if __name__ == '__main__':
    try:
        main()
    except Fail as e:
        sys.exit(f'PROBE FAIL: {e}')
