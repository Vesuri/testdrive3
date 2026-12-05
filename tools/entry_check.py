#!/usr/bin/env python3
"""The game's memory at its entry against the image rebuilt from the files (P1, docs/phases.md gate 1).

A traced run of the configured game (`loadfix -a td3`, the packed original) takes a snapshot on
the first visit of TD3.EXE's real entry 1913:001C (image 1914C), which the EXEPACK stub jumps to
after unpacking. The loader model: tools/unexepack.py's image, independently decoded from the
installed TD3.EXE, placed at the load segment the trace reports (`arm` event, load_seg), with
every relocation word incremented by the load segment. ENTRY PASS needs the snapshot at the
entry, CS:IP and SS:SP equal to the unpacked entry and stack plus the load segment, and RAM
over the whole image equal to the model byte for byte. --plant runs the comparison with a
defect in the model (a relocation left out, the load segment off by one paragraph, one image
byte flipped) and must fail each.
"""
from __future__ import annotations

import argparse
import gzip
import re
import sys
from pathlib import Path

import code_wheel
import dosref_run
import unexepack

ROOT = Path(__file__).resolve().parent.parent
EXE = ROOT / 'tmp/dos/configured/TD3/TD3.EXE'


class Fail(Exception):
    pass


def model(data: bytes, load_seg: int, plant=None):
    image, relocs, (ip, cs, sp, ss), _ = unexepack.unpack(data)
    img = bytearray(image)
    if plant == 'relocation':
        relocs = relocs[1:]
    if plant == 'load segment':
        load_seg += 1
    for off, seg in relocs:
        a = seg * 16 + off
        img[a:a + 2] = ((img[a] | img[a + 1] << 8) + load_seg & 0xffff).to_bytes(2, 'little')
    if plant == 'byte':
        img[len(img) // 2] ^= 0xff
    return bytes(img), (ip, cs + load_seg, sp, ss + load_seg)


def compare(snap: Path, load_seg: int, plant=None):
    want, (ip, cs, sp, ss) = model(EXE.read_bytes(), load_seg, plant)
    regs = dict(re.findall(r'(\w+)=([0-9a-fA-F]+)', (snap / 'regs.txt').read_text()))
    got = {r: int(regs[r], 16) for r in ('ip', 'cs', 'sp', 'ss')}
    if got != dict(ip=ip, cs=cs, sp=sp, ss=ss):
        raise Fail(f'ENTRY / REGISTERS {got} NOT THE UNPACKED ENTRY '
                   f'{dict(ip=ip, cs=cs, sp=sp, ss=ss)}')
    ram = (snap / 'ram.bin').read_bytes()
    base = load_seg * 16
    have = ram[base:base + len(want)]
    if have != want:
        diff = [k for k in range(len(want)) if have[k] != want[k]]
        raise Fail(f'ENTRY / {len(diff)} IMAGE BYTES DIFFER, FIRST AT IMAGE {diff[0]:05X}')
    return len(want)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--plant', action='store_true', help='also run the planted defects')
    a = ap.parse_args()
    image, _, (ip, cs, _, _), _ = unexepack.unpack(EXE.read_bytes())
    entry = cs * 16 + ip
    env = dict(code_wheel.TRACE_ENV, DOSREF_SNAPSHOTS=f'entry@TD3.EXE+{entry:05X}',
               DOSREF_EXIT_AFTER='entry')
    status, rd = dosref_run.run('entry', c_from=ROOT / 'tmp/dos/configured',
                                autoexec=code_wheel.AUTOEXEC, time_limit_ms=20_000,
                                cpu_seconds=300, wall_seconds=900, extra_env=env)
    where = rd.relative_to(ROOT)
    snap = rd / 'trace/snap-entry'
    if not snap.is_dir():
        raise Fail(f'ENTRY / NO SNAPSHOT AT THE ENTRY (status {status}, {where})')
    with gzip.open(rd / 'trace/events.csv.gz', 'rt') as f:
        arm = next((l for l in f if ',arm,' in l), '')
    m = re.search(r'load_seg=0x([0-9a-f]+)', arm)
    if not m:
        raise Fail(f'ENTRY / NO LOAD SEGMENT IN THE TRACE ({where})')
    load_seg = int(m.group(1), 16)
    n = compare(snap, load_seg)
    print(f'entry {cs:04X}:{ip:04X} (image {entry:05X}), load segment {load_seg:04X}: '
          f'{n} image bytes equal the model')
    if a.plant:
        for plant in ('relocation', 'load segment', 'byte'):
            try:
                compare(snap, load_seg, plant)
            except Fail as e:
                print(f'planted {plant}: failed as it must ({e})')
            else:
                raise Fail(f'ENTRY / THE PLANTED DEFECT PASSED: {plant}')
    print('ENTRY PASS -', where)


if __name__ == '__main__':
    try:
        main()
    except (Fail, unexepack.Error) as e:
        sys.exit(f'ENTRY FAIL: {e}')
