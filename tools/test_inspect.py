#!/usr/bin/env python3
# Adapted from Comanche tools/test_inspect.py at ac74aca: plants for EXEPACK, the census and FAT12.
"""Planted defects for tools/inspect_disks.py: each must make its check fail.

Unpack plants run on disk 1's TD3.EXE and SETUP.EXE from tmp/dos/inspect (run make inspect
first); census and FAT12 plants on TD3.EXE's unpacked image and disk 1's image. Prints
INSPECT SABOTAGE PASS when every clean control passes and every plant is caught.
"""
import struct
import sys

import inspect_disks as I
import unexepack

SOURCES = [I.OUT / 'disks/disk1/TD3.EXE', I.OUT / 'disks/disk1/SETUP.EXE']
UNPACKED = I.OUT / 'unpacked/TD3.EXE'
DISK = I.DISKS / 'disk1.img'


def unpack_plants():
    real = unexepack.unpack

    def byte(data):
        out, relocs, info, h = real(data)
        out[len(out) // 2] ^= 1
        return out, relocs, info, h

    def prefix_byte(data):
        out, relocs, info, h = real(data)
        out[h['stored_prefix'] // 2] ^= 1
        return out, relocs, info, h

    def drop(data):
        out, relocs, info, h = real(data)
        return out, relocs[1:], info, h

    def extra(data):
        out, relocs, info, h = real(data)
        taken = {seg * 16 + off for off, seg in relocs}
        k = next(k for k in range(len(out) - 2, 0, -2) if k not in taken and k + 1 not in taken
                 and k - 1 not in taken)
        return out, relocs + [(k & 0xf, k >> 4)], info, h

    def short(data):
        out, relocs, info, h = real(data)
        return out[:-1], relocs, info, h

    def long(data):
        out, relocs, info, h = real(data)
        return out + b'\0' * 16, relocs, info, h

    def entry(data):
        out, relocs, info, h = real(data)
        return out, relocs, (info[0] + 1,) + info[1:], h

    def stack(data):
        out, relocs, info, h = real(data)
        return out, relocs, info[:3] + (info[3] + 1,), h

    def prefix(data):
        out, relocs, info, h = real(data)
        h['stored_prefix'] += 16
        return out, relocs, info, h

    return {'one decoded byte flipped': byte, 'one stored-prefix byte flipped': prefix_byte,
            'a relocation dropped': drop, 'a relocation added': extra,
            'the last image byte dropped': short, 'sixteen bytes appended': long,
            'the entry IP off by one': entry, 'the stack segment off by one': stack,
            'the stored prefix claimed 16 bytes longer': prefix}


def census_plants(data):
    h = I.mz(data)
    entry = h['header_paras'] * 16 + h['cs'] * 16 + h['ip']
    out = {}
    b = bytearray(data)
    b[entry:entry + 2] = b'\x66\x90'          # o32 nop: a 386 form at the entry
    out['a 386 operand-size prefix at the entry'] = (bytes(b), None)
    b = bytearray(data)
    b[entry:entry + 3] = b'\xc1\xe0\x04'      # shl ax, 4: an 80186 form at the entry
    out['an 80186 shift by immediate at the entry'] = (bytes(b), None)
    out['the explained overlap no longer explained'] = (data, {})
    return out


def fat_plants(image):
    bps, spc, reserved, nfats, nroot, total, media, spf = struct.unpack_from('<HBHBHHBH', image, 11)
    out = {}
    b = bytearray(image)
    b[reserved * bps + spf * bps + 5] ^= 0xff                 # second FAT copy
    out['the FAT copies differ'] = bytes(b)
    b = bytearray(image)
    struct.pack_into('<H', b, 19, 2880)                       # a 1.44 MB sector count
    out['the boot sector claims 1.44 MB'] = bytes(b)
    b = bytearray(image)
    root = (reserved + nfats * spf) * bps
    size_at = root + 28
    struct.pack_into('<I', b, size_at, struct.unpack_from('<I', b, size_at)[0] + 4096)
    out['a file size longer than its chain'] = bytes(b)
    return out


def caught(what, fn):
    try:
        fn()
    except (I.Fail, unexepack.Error) as e:
        print(f'caught: {what}: {e}')
        return True
    return False


def main():
    missed = []
    real = unexepack.unpack
    for src in SOURCES:
        data = src.read_bytes()
        I.check_unpack('clean ' + src.name, data)
        for name, plant in unpack_plants().items():
            unexepack.unpack = plant
            try:
                if not caught(f'{src.name}: {name}', lambda: I.check_unpack(name, data)):
                    missed.append(f'{src.name}: {name}')
            finally:
                unexepack.unpack = real
    data = UNPACKED.read_bytes()
    I.census('TD3.EXE', data)
    known = dict(I.KNOWN_OVERLAPS)
    for name, (planted, overlaps) in census_plants(data).items():
        if overlaps is not None:
            I.KNOWN_OVERLAPS.clear()
            I.KNOWN_OVERLAPS.update(overlaps)
        try:
            if not caught(name, lambda: I.census('TD3.EXE', planted)):
                missed.append(name)
        finally:
            I.KNOWN_OVERLAPS.clear()
            I.KNOWN_OVERLAPS.update(known)
    image = DISK.read_bytes()
    I.fat12(image)
    for name, planted in fat_plants(image).items():
        if not caught(name, lambda: I.fat12(planted)):
            missed.append(name)
    if missed:
        print('INSPECT SABOTAGE FAIL: not caught: ' + ', '.join(missed), file=sys.stderr)
        sys.exit(1)
    print('INSPECT SABOTAGE PASS')


if __name__ == '__main__':
    main()
