#!/usr/bin/env python3
"""An independent Microsoft EXEPACK decoder: unpack() and build() for tools/inspect_disks.py.

Written for this project from the format, not from the stub: the packed program's own stub,
run under Unicorn (inspect_disks.run_stub), is the oracle every result is checked against.

The format (INFERRED here, MEASURED once the stub agrees): the MZ entry is CS:IP = stub
paragraph:0010h. At the stub's CS:0 lies a header of 16-bit words, real IP, real CS, (unused),
EXEPACK block size (header + stub + message + relocation table), real SP, real SS, the unpacked
length in paragraphs, an optional skip length, then the signature 'RB'. The packed image is
everything before the stub paragraph. It is decoded backwards from its end, after skipping
the FFh padding: each command is a byte (B0h fill, B2h copy; bit 0 set on the last command)
and a word count read below it; a fill takes one byte below that, a copy that many bytes. The
output ends at the unpacked length; below the last command the stored bytes stay at their
own offsets, so the last command must end where they do.
After the stub's 'Packed file is corrupt' message come 16 relocation groups, group k for
segment k*1000h, each a word count then that many offset words.
"""
from __future__ import annotations

import struct

SIGNATURE = b'RB'
MESSAGE = b'Packed file is corrupt'


class Error(Exception):
    pass


def header(data: bytes):
    """The MZ fields used here and the EXEPACK header, or None when the file is not EXEPACK."""
    if data[:2] != b'MZ':
        return None
    last, pages, nrel, hdr_paras, min_alloc, max_alloc, ss, sp, _, ip, cs, rel_at, _ = \
        struct.unpack_from('<13H', data, 2)
    size = pages * 512 - ((512 - last) if last else 0)
    hdr = hdr_paras * 16
    module = data[hdr:size]
    stub = cs * 16
    if ip != 0x10 or stub + 18 > len(module):
        return None
    if module[stub + 14:stub + 16] == SIGNATURE:
        words, skip, form = struct.unpack_from('<7H', module, stub), 1, 16
    elif module[stub + 16:stub + 18] == SIGNATURE:
        words = struct.unpack_from('<8H', module, stub)
        skip, form = words[7], 18
    else:
        return None
    real_ip, real_cs, _, block, real_sp, real_ss, dest_paras = words[:7]
    return {'module': module, 'stub': stub, 'relocs_in_mz': nrel, 'min_alloc': min_alloc,
            'max_alloc': max_alloc, 'real_ip': real_ip, 'real_cs': real_cs, 'real_sp': real_sp,
            'real_ss': real_ss, 'block': block, 'dest_paras': dest_paras, 'skip': skip,
            'header_bytes': form}


def relocations(h):
    """The 16 relocation groups after the stub's message, as (offset, segment) pairs."""
    module, stub = h['module'], h['stub']
    block = module[stub:stub + h['block']]
    at = block.find(MESSAGE)
    if at < 0 or block.find(MESSAGE, at + 1) >= 0:
        raise Error('EXEPACK / THE ERROR MESSAGE IS NOT FOUND EXACTLY ONCE IN THE STUB')
    k = at + len(MESSAGE)
    out = []
    for group in range(16):
        if k + 2 > len(block):
            raise Error('EXEPACK / RELOCATION TABLE RUNS PAST THE BLOCK')
        (n,) = struct.unpack_from('<H', block, k)
        k += 2
        for j in range(n):
            (off,) = struct.unpack_from('<H', block, k + 2 * j)
            out.append((off, group * 0x1000))
        k += 2 * n
    if k != len(block):
        raise Error(f'EXEPACK / RELOCATION TABLE ENDS AT {k:X}h, THE BLOCK AT {len(block):X}h')
    return out


def decode(packed: bytes, dest_len: int):
    """Decode backwards; returns the image and where the last command stopped writing."""
    if dest_len < len(packed):
        raise Error('EXEPACK / UNPACKED LENGTH SHORTER THAN THE PACKED DATA')
    out = bytearray(dest_len)
    src = len(packed)
    while src and packed[src - 1] == 0xff:
        src -= 1
    dst = dest_len
    while True:
        if src < 3:
            raise Error('EXEPACK / COMMANDS RUN PAST THE START OF THE DATA')
        cmd = packed[src - 1]
        (count,) = struct.unpack_from('<H', packed, src - 3)
        src -= 3
        if dst < count:
            raise Error('EXEPACK / OUTPUT RUNS PAST THE START OF THE IMAGE')
        if cmd & 0xfe == 0xb0:
            if src < 1:
                raise Error('EXEPACK / FILL BYTE MISSING')
            out[dst - count:dst] = bytes([packed[src - 1]]) * count
            src -= 1
        elif cmd & 0xfe == 0xb2:
            if src < count:
                raise Error('EXEPACK / COPY RUNS PAST THE START OF THE DATA')
            out[dst - count:dst] = packed[src - count:src]
            src -= count
        else:
            raise Error(f'EXEPACK / UNKNOWN COMMAND {cmd:02X}h AT {src + 2:X}h')
        dst -= count
        if cmd & 1:
            break
    # Below the last command the image is the packed data as stored, at the same offsets.
    if dst != src:
        raise Error(f'EXEPACK / THE LAST COMMAND ENDS AT {dst:X}h, THE STORED PREFIX AT {src:X}h')
    out[:src] = packed[:src]
    return out, dst


def unpack(data: bytes):
    """Returns (image, relocations, (ip, cs, sp, ss), header)."""
    h = header(data)
    if h is None:
        raise Error('EXEPACK / NOT AN EXEPACK FILE')
    if h['relocs_in_mz']:
        raise Error('EXEPACK / THE PACKED MZ HEADER HAS RELOCATIONS')
    if h['skip'] != 1:
        raise Error(f'EXEPACK / SKIP LENGTH {h["skip"]} NOT HANDLED')
    out, stopped = decode(h['module'][:h['stub']], h['dest_paras'] * 16)
    h['stored_prefix'] = stopped
    return out, relocations(h), (h['real_ip'], h['real_cs'], h['real_sp'], h['real_ss']), h


def build(image: bytes, relocs, info, h) -> bytes:
    """An MZ file of the unpacked image. Minimum allocation keeps the packed file's total
    memory request (packed paragraphs + its minimum) where that exceeds the image (DERIVED)."""
    ip, cs, sp, ss = info
    hdr_paras = (0x1c + 4 * len(relocs) + 15) // 16
    hdr_paras = max(hdr_paras, 2)
    packed_paras = (len(h['module']) + 15) // 16
    image_paras = (len(image) + 15) // 16
    min_alloc = max(0, packed_paras + h['min_alloc'] - image_paras)
    total = hdr_paras * 16 + len(image)
    head = bytearray(hdr_paras * 16)
    struct.pack_into('<2s13H', head, 0, b'MZ', total % 512, (total + 511) // 512, len(relocs),
                     hdr_paras, min_alloc, h['max_alloc'], ss, sp, 0, ip, cs, 0x1c, 0)
    for k, (off, seg) in enumerate(relocs):
        struct.pack_into('<HH', head, 0x1c + 4 * k, off, seg)
    return bytes(head) + bytes(image)
