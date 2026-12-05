#!/usr/bin/env python3
# Adapted from Comanche tools/inspect_disks.py at ac74aca: FAT12 reader, 7zz cross-check, MZ
# fields, the two-way unpack check and the census, here for EXEPACK and 16-bit code only.
"""Inventory the owner's three 360 KB floppy images without running them (`make inspect`).

Reads tmp/dos/disks/disk1-3.img directly (FAT12, geometry from each boot sector) and
cross-checks every disk against 7zz's FAT reader. Reads every MZ header; unpacks every
EXEPACK executable twice (tools/unexepack.py, and the packed program's own stub run under
Unicorn to its far jump) and requires both to agree. Then runs a recursive-descent opcode
census over each unpacked image from its entry point.

Everything is written to tmp/dos/inspect (kept with the previous tree moved to .replaced/).
The per-disk file hashes and the unpacked images are checked against manifest/dos-*.sha256;
--pin writes those manifests instead. Prints INSPECT PASS only when every check holds.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import re
import shutil
import struct
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path

import capstone

from pins import ROOT, hashes, keep, manifest_text, pins, sha256
import unexepack

DISKS = ROOT / 'tmp/dos/disks'
OUT = ROOT / 'tmp/dos/inspect'
IMAGES = ['disk1.img', 'disk2.img', 'disk3.img']
MANIFESTS = {
    'disk': ROOT / 'manifest/dos-disk-files.sha256',
    'unpacked': ROOT / 'manifest/dos-unpacked.sha256',
}
LOAD_SEG = 0x1000          # where the Unicorn run loads a program (PSP at 0FF0h)
# Overlapping decodes the census may report, each explained; any other fails the run.
KNOWN_OVERLAPS = {
    ('TD3.EXE', 0x19211): 'the padding byte after 1913:00DC push cs / call [0C390h], the C '
                          "runtime's exit, which does not return; 1913:00E2 is a real far-call target",
}
# The CPU generations the census may find in code it reaches (the inventory's finding).
EXPECT_GENERATIONS = {'8086'}
GEOMETRY = {'bytes_per_sector': 512, 'sectors': 720, 'sectors_per_track': 9, 'heads': 2,
            'sectors_per_cluster': 2, 'root_entries': 112, 'media': 0xfd}   # 360 KB 5.25"


class Fail(Exception):
    pass


# ---------------------------------------------------------------- FAT12

def dos_datetime(date, time):
    if not date:
        return '-'
    return '%04d-%02d-%02d %02d:%02d:%02d' % (1980 + (date >> 9), (date >> 5) & 15, date & 31,
                                              time >> 11, (time >> 5) & 63, (time & 31) * 2)


def fat12(image: bytes):
    """Boot-sector fields, the volume label and the root directory's files."""
    bps, spc, reserved, nfats, nroot, total, media, spf, spt, heads = struct.unpack_from(
        '<HBHBHHBHHH', image, 11)
    geometry = {'bytes_per_sector': bps, 'sectors': total, 'sectors_per_track': spt,
                'heads': heads, 'sectors_per_cluster': spc, 'root_entries': nroot, 'media': media}
    if geometry != GEOMETRY or image[510:512] != b'\x55\xaa' or total * bps != len(image):
        raise Fail(f'FAT12 / NOT A 360 KB FAT IMAGE: {geometry}')
    fat_off = reserved * bps
    fat = image[fat_off:fat_off + spf * bps]
    if any(image[fat_off + k * spf * bps:fat_off + (k + 1) * spf * bps] != fat for k in range(nfats)):
        raise Fail('FAT12 / FAT COPIES DIFFER')
    root_off = fat_off + nfats * spf * bps
    data_off = root_off + nroot * 32
    clusters = (total - data_off // bps) // spc
    if clusters >= 4085:
        raise Fail('FAT12 / CLUSTER COUNT IS NOT FAT12')

    def entry(n):
        v = fat[n * 3 // 2] | fat[n * 3 // 2 + 1] << 8
        return v >> 4 if n & 1 else v & 0xfff

    boot = {'oem': image[3:11].decode('ascii', 'replace').rstrip(), 'media': '%02X' % media,
            'sectors': total, 'sectors_per_track': spt, 'heads': heads, 'fats': nfats,
            'sectors_per_fat': spf, 'clusters': clusters,
            'extended_bpb': image[38] == 0x29,
            'bpb_label': image[43:54].decode('ascii', 'replace').rstrip() if image[38] == 0x29 else None,
            'serial': '%08X' % struct.unpack_from('<I', image, 39)[0] if image[38] == 0x29 else None,
            'boot_sha256': hashlib.sha256(image[:512]).hexdigest()}
    label, files, used = None, [], set()
    for k in range(nroot):
        e = image[root_off + 32 * k:root_off + 32 * (k + 1)]
        if e[0] == 0:
            break
        if e[0] == 0xe5 or e[11] == 0x0f:
            continue
        name = e[0:8].decode('ascii').rstrip()
        ext = e[8:11].decode('ascii').rstrip()
        attr = e[11]
        time, date, first, size = struct.unpack_from('<HHHI', e, 22)
        if attr & 0x08:
            label = (name + ext).rstrip()
            continue
        if attr & 0x10:
            raise Fail('FAT12 / SUBDIRECTORY NOT HANDLED: ' + name)
        chain, n = [], first
        while size and 2 <= n < 0xff8:
            if n in used or n - 2 >= clusters:
                raise Fail('FAT12 / CROSS-LINKED OR BAD CHAIN: ' + name)
            used.add(n)
            chain.append(n)
            n = entry(n)
        data = b''.join(image[data_off + (c - 2) * spc * bps:data_off + (c - 1) * spc * bps] for c in chain)
        if len(data) < size or len(data) - size >= spc * bps:
            raise Fail('FAT12 / CHAIN LENGTH DOES NOT MATCH SIZE: ' + name)
        files.append({'name': name + ('.' + ext if ext else ''), 'size': size, 'attr': '%02X' % attr,
                      'date': dos_datetime(date, time), 'data': data[:size]})
    # Clusters the FAT marks used that no file owns (hidden data).
    orphans = [n for n in range(2, clusters + 2) if entry(n) and n not in used]
    boot['orphan_clusters'] = len(orphans)
    return boot, label, files


# ---------------------------------------------------------------- MZ and EXEPACK

def mz(data: bytes):
    if data[:2] not in (b'MZ', b'ZM'):
        return None
    f = struct.unpack_from('<13H', data, 2)
    keys = ['last_page', 'pages', 'relocs', 'header_paras', 'min_alloc', 'max_alloc', 'ss', 'sp',
            'checksum', 'ip', 'cs', 'reloc_table', 'overlay']
    h = dict(zip(keys, f))
    size = h['pages'] * 512 - ((512 - h['last_page']) if h['last_page'] else 0)
    h['load_module'] = size - h['header_paras'] * 16
    h['file_bytes'] = len(data)
    h['trailing'] = len(data) - size
    h['packer'] = 'EXEPACK' if unexepack.header(data) else None
    return h


def run_stub(data: bytes):
    """Run an EXEPACK program's own stub under Unicorn until it reaches the unpacked entry.

    Returns memory, the entry and stack registers, which bytes the stub wrote, and the
    software interrupts it raised (none is expected)."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import uc as U
    h = mz(data)
    x = unexepack.header(data)
    hdr = h['header_paras'] * 16
    module = data[hdr:hdr + h['load_module']]
    base = LOAD_SEG * 16
    e = U.Engine(U.ARCH_X86, U.MODE_16)
    e.map(0, 0x110000)
    e.write(base, module)
    psp = LOAD_SEG - 0x10
    e.write(psp * 16, b'\xcd\x20' + struct.pack('<H', 0xa000))
    target = base + x['real_cs'] * 16 + x['real_ip']
    import array
    import ctypes as C
    # The last writing instruction (numbered by its CS:IP) of every byte; 0 = never written.
    written = array.array('H', bytes(2 * 0x110000))
    events = {'ints': [], 'reached': False}
    cs_now, ip_now, writers = C.c_uint64(), C.c_uint64(), {}

    @U.CODE_CB
    def reached(hh, addr, size, user):
        events['reached'] = True
        U.uc.uc_emu_stop(hh)

    @U.INTR_CB
    def intr(hh, no, user):
        events['ints'].append(no)
        U.uc.uc_emu_stop(hh)

    @U.MEM_CB
    def write(hh, kind, addr, size, value, user):
        U.uc.uc_reg_read(hh, U.X86['cs'], C.byref(cs_now))
        U.uc.uc_reg_read(hh, U.X86['ip'], C.byref(ip_now))
        k = writers.setdefault((cs_now.value, ip_now.value), len(writers) + 1)
        for a in range(addr, addr + size):
            written[a] = k
        return True

    e.hook_range(U.HOOK_CODE, reached, target, target)
    e.hook(U.HOOK_INTR, intr)
    e.hook(U.HOOK_MEM_WRITE, write)
    for r, v in (('cs', LOAD_SEG + h['cs']), ('ss', LOAD_SEG + h['ss']), ('sp', h['sp']),
                 ('ds', psp), ('es', psp), ('ax', 0), ('bx', 0), ('cx', 0), ('dx', 0),
                 ('si', 0), ('di', 0), ('bp', 0)):
        e.reg_write(U.X86[r], v)
    e.reg_write(U.X86['ip'], h['ip'])
    err = e.start(base + h['cs'] * 16 + h['ip'], 0xFFFFFFFFFFFF, timeout_us=60_000_000)
    if not events['reached']:
        raise Fail(f'UNPACK / STUB DID NOT REACH THE ENTRY (err {err}, ints {events["ints"]})')
    regs = {r: e.reg_read(U.X86[r]) & 0xffff for r in ('cs', 'ip', 'ss', 'sp')}
    return e.read(0, 0x110000), regs, written, events['ints']


def check_unpack(name: str, data: bytes):
    """Both unpacks of one EXEPACK file; returns the rebuilt executable and a summary."""
    out, relocs, info, h = unexepack.unpack(data)
    rebuilt = unexepack.build(out, relocs, info, h)
    mem, regs, written, ints = run_stub(data)
    base = LOAD_SEG * 16
    image = bytearray(mem[base:base + len(out)])
    for off, seg in relocs:
        a = seg * 16 + off
        if a + 2 > len(image):
            raise Fail(f'UNPACK / {name}: RELOCATION {seg:04X}:{off:04X} OUTSIDE THE IMAGE')
        struct.pack_into('<H', image, a, (struct.unpack_from('<H', image, a)[0] - LOAD_SEG) & 0xffff)
    reloc_bytes = {seg * 16 + off + j for off, seg in relocs for j in (0, 1)}
    if bytes(image) != bytes(out):
        first = next(k for k in range(len(out)) if image[k] != out[k])
        raise Fail(f'UNPACK / {name}: IMAGES DIFFER FROM OFFSET {first:05X}h')
    if len(set(relocs)) != len(relocs):
        raise Fail(f'UNPACK / {name}: A RELOCATION REPEATS')
    # The stub wrote every byte above the stored prefix; below it the loaded bytes stand.
    unwritten = [k for k in range(len(out)) if written[base + k] == 0]
    if unwritten and max(unwritten) >= h['stored_prefix']:
        raise Fail(f'UNPACK / {name}: {sum(k >= h["stored_prefix"] for k in unwritten)} '
                   'DECODED BYTES NOT WRITTEN BY THE STUB')
    # The instructions that last wrote the decoded bytes are the stub's output (and
    # relocation) instructions; none of them may have written the byte after the image.
    output = set(written[base + h['stored_prefix']:base + len(out)]) - {0}
    if written[base + len(out)] in output:
        end = next(k for k in range(base + len(out), len(written)) if written[k] not in output) - base
        raise Fail(f'UNPACK / {name}: THE STUB WROTE {end} BYTES, THE IMAGE HAS {len(out)}')
    if any(written[base + k] in output for k in range(h['stored_prefix']) if k not in reloc_bytes):
        raise Fail(f'UNPACK / {name}: THE STUB DECODED BELOW THE STORED PREFIX AT {h["stored_prefix"]:X}h')
    want = {'cs': (LOAD_SEG + info[1]) & 0xffff, 'ip': info[0],
            'ss': (LOAD_SEG + info[3]) & 0xffff, 'sp': info[2]}
    if regs != want:
        raise Fail(f'UNPACK / {name}: ENTRY REGISTERS {regs} != {want}')
    if ints:
        raise Fail(f'UNPACK / {name}: THE STUB RAISED INTERRUPTS {ints}')
    return rebuilt, {'image_bytes': len(out), 'relocs': len(relocs),
                     'entry': '%04X:%04X' % (info[1], info[0]),
                     'stack': '%04X:%04X' % (info[3], info[2]),
                     'exepack_header_bytes': h['header_bytes'],
                     'packed_bytes': h['stub'], 'stored_prefix': h['stored_prefix'],
                     'stub_left_unwritten': len(unwritten)}


# ---------------------------------------------------------------- census

X87 = set(range(0xd8, 0xe0))


def classify(insn):
    """Which CPU generation a 16-bit instruction needs, from its encoding."""
    b = bytes(insn.bytes)
    k = 0
    prefixes = set()
    while k < len(b) and b[k] in (0x26, 0x2e, 0x36, 0x3e, 0x64, 0x65, 0x66, 0x67, 0xf0, 0xf2, 0xf3):
        prefixes.add(b[k])
        k += 1
    op = b[k] if k < len(b) else None
    if op in X87 or op == 0x9b:
        return 'x87'
    if prefixes & {0x64, 0x65, 0x66, 0x67}:
        return '386'
    if op == 0x0f:
        return '286' if b[k + 1] in (0x00, 0x01, 0x02, 0x03, 0x05, 0x06) else '386'
    if op in (0x60, 0x61, 0x62, 0x68, 0x69, 0x6a, 0x6b, 0x6c, 0x6d, 0x6e, 0x6f, 0xc0, 0xc1, 0xc8, 0xc9):
        return '186'
    if op == 0x63:
        return '286'
    return '8086'


class Census:
    """Recursive descent over 16-bit code from seeds of (segment paragraph, IP); a far
    transfer is followed only when its segment field is a relocated word."""

    def __init__(self, image: bytes, relocs):
        self.image = image
        self.reloc_at = {seg * 16 + off for off, seg in relocs}
        self.md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_16)
        self.md.detail = True
        self.insns = {}                    # image offset -> (segment, insn)
        self.owner = {}                    # image byte -> insn start
        self.conflicts = []
        self.unresolved = collections.Counter()
        self.bad = []

    def run(self, seeds):
        work = list(seeds)
        while work:
            seg, ip = work.pop()
            while True:
                off = seg * 16 + ip
                if off in self.insns:
                    break
                if not 0 <= off < len(self.image):
                    self.unresolved['target outside the image'] += 1
                    break
                insn = next(self.md.disasm(self.image[off:off + 16], ip, 1), None)
                if insn is None:
                    self.bad.append(off)
                    break
                clash = [a for a in range(off, off + insn.size) if a in self.owner and self.owner[a] != off]
                if clash:
                    self.conflicts.append((off, self.owner[clash[0]]))
                    break
                for a in range(off, off + insn.size):
                    self.owner[a] = off
                self.insns[off] = (seg, insn)
                nxt = self.flow(seg, ip, off, insn, work)
                if nxt is None:
                    break
                ip = nxt

    def flow(self, seg, ip, off, insn, work):
        """Queue the targets; return the fall-through IP or None."""
        groups = set(insn.groups)
        name = insn.mnemonic
        ops = insn.operands
        end = (ip + insn.size) & 0xffff
        if name in ('ljmp', 'lcall'):
            if len(ops) == 2 and ops[0].type == capstone.x86.X86_OP_IMM:
                if off + insn.size - 2 in self.reloc_at:
                    work.append((ops[0].imm & 0xffff, ops[1].imm & 0xffff))
                else:
                    self.unresolved[f'far {name} with an unrelocated segment'] += 1
            else:
                self.unresolved[f'indirect far {name}'] += 1
            return end if name == 'lcall' else None
        if capstone.CS_GRP_JUMP in groups or capstone.CS_GRP_CALL in groups:
            if ops and ops[0].type == capstone.x86.X86_OP_IMM:
                work.append((seg, ops[0].imm & 0xffff))
            else:
                self.unresolved[f'indirect {name}'] += 1
            return None if name == 'jmp' else end
        if capstone.CS_GRP_RET in groups or capstone.CS_GRP_IRET in groups:
            return None
        if name == 'int' and ops and ops[0].imm == 0x20 or name == 'hlt':
            return end
        return end

    def report(self):
        insns = [i for _, i in self.insns.values()]
        gen = collections.Counter(classify(i) for i in insns)
        above = collections.Counter(f'{classify(i)} {i.mnemonic}' for i in insns
                                    if classify(i) != '8086')
        ints = collections.Counter('%02Xh' % (i.operands[0].imm & 0xff) for i in insns
                                   if i.mnemonic == 'int' and i.operands)
        ports = collections.Counter()
        for i in insns:
            if i.mnemonic in ('in', 'out', 'insb', 'insw', 'outsb', 'outsw'):
                imm = [o.imm for o in i.operands if o.type == capstone.x86.X86_OP_IMM]
                ports['%s %02Xh' % (i.mnemonic, imm[0]) if imm else f'{i.mnemonic} dx'] += 1
        # Instructions that a CPU probe uses: FLAGS bits 12-15 masks around PUSHF/POPF.
        probe = sorted('%05X %s %s' % (off, i.mnemonic, i.op_str) for off, (_, i) in self.insns.items()
                       if any(o.type == capstone.x86.X86_OP_IMM and o.imm & 0xffff in (0xf000, 0x0fff, 0x7000, 0x8fff)
                              for o in i.operands) and i.mnemonic in ('and', 'or', 'test', 'mov', 'cmp'))
        segs = collections.Counter('%04Xh' % s for s, _ in self.insns.values())
        return {'instructions': len(insns), 'bytes': sum(i.size for i in insns),
                'image_bytes': len(self.image),
                'generation': dict(sorted(gen.items())),
                'above_8086': dict(above.most_common()),
                'popf': sum(i.mnemonic == 'popf' for i in insns),
                'flags_mask_candidates': probe,
                'interrupts': dict(sorted(ints.items())),
                'ports': dict(sorted(ports.items())),
                'code_segments': dict(sorted(segs.items())),
                'unresolved': dict(self.unresolved.most_common()),
                'decode_failures': len(self.bad), 'overlaps': len(self.conflicts),
                'overlap_at': sorted({min(a, b) for a, b in self.conflicts})}


def census(name: str, rebuilt: bytes):
    """The census of one executable, checked against the expected generations and overlaps."""
    h = mz(rebuilt)
    hdr = h['header_paras'] * 16
    image = rebuilt[hdr:hdr + h['load_module']]
    relocs = [struct.unpack_from('<HH', rebuilt, h['reloc_table'] + 4 * k) for k in range(h['relocs'])]
    c = Census(image, relocs)
    c.run([(h['cs'], h['ip'])])
    r = c.report()
    if r['decode_failures']:
        raise Fail(f'CENSUS / {name}: {r["decode_failures"]} DECODE FAILURES')
    unknown = [a for a in r['overlap_at'] if (name, a) not in KNOWN_OVERLAPS]
    if unknown:
        raise Fail(f'CENSUS / {name}: UNEXPLAINED OVERLAPPING DECODES AT ' +
                   ', '.join('%05Xh' % a for a in unknown))
    if set(r['generation']) - EXPECT_GENERATIONS:
        raise Fail(f'CENSUS / {name}: FORMS ABOVE {sorted(EXPECT_GENERATIONS)}: {r["above_8086"]}')
    r['overlaps_explained'] = {'%05Xh' % a: KNOWN_OVERLAPS[(name, a)] for a in r['overlap_at']}
    del r['overlap_at']
    return r


# ---------------------------------------------------------------- release strings

RELEASE = re.compile(rb'[ -~]*(?:[Cc]opyright|Accolade|[Vv]ersion|\b19[89]\d\b|Run-Time)[ -~]*')


def release_strings(data: bytes):
    return sorted({m.group(0).decode('ascii').strip() for m in RELEASE.finditer(data)
                   if len(m.group(0).strip()) >= 8})


# ---------------------------------------------------------------- main

def run_tool(args, cwd):
    p = subprocess.run(args, cwd=cwd, capture_output=True, text=True)
    if p.returncode:
        raise Fail(f'{args[0]} FAILED: {p.stderr.strip() or p.stdout.strip()}')
    return p.stdout


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--pin', action='store_true', help='write manifest/dos-*.sha256 instead of checking')
    args = ap.parse_args()
    expect = pins(ROOT / 'manifest/dos-disks.sha256')
    for img in IMAGES:
        if sha256(DISKS / img) != expect[img]:
            raise Fail('DISKS / SHA-256 MISMATCH; run make dos-disks')
    (ROOT / 'tmp').mkdir(exist_ok=True)
    scratch = Path(tempfile.mkdtemp(prefix='inspect-', dir=ROOT / 'tmp'))
    try:
        new = scratch / 'inspect'
        report = {'disks': {}, 'mz': {}, 'unpack': {}, 'census': {}, 'release': {}}
        found = {}
        for img in IMAGES:
            disk = img[:-4]
            boot, label, files = fat12((DISKS / img).read_bytes())
            d = new / 'disks' / disk
            d.mkdir(parents=True)
            for f in files:
                (d / f['name']).write_bytes(f['data'])
                found.setdefault(f['name'], []).append(disk)
            report['disks'][disk] = {'boot': boot, 'label': label,
                                     'files': [{k: f[k] for k in ('name', 'size', 'date', 'attr')}
                                               for f in files]}
            other = scratch / ('7z-' + disk)
            run_tool(['7zz', 'x', '-y', f'-o{other}', str(DISKS / img)], scratch)
            if hashes(other) != hashes(d):
                raise Fail(f'FAT12 / {disk}: 7ZZ EXTRACTS DIFFERENT FILES')
        repeats = {n: v for n, v in found.items() if len(v) > 1}
        report['repeated_names'] = repeats
        labels = {d['label'] for d in report['disks'].values()}
        report['union_a_allowed'] = not repeats and len(labels) == 1
        unp = new / 'unpacked'
        unp.mkdir()
        for p in sorted((new / 'disks').rglob('*')):
            if not p.is_file():
                continue
            where = f'{p.parent.name}/{p.name}'
            data = p.read_bytes()
            h = mz(data)
            if not h:
                continue
            report['mz'][where] = h
            report['release'][where] = release_strings(data)
            if h['packer'] == 'EXEPACK':
                rebuilt, summary = check_unpack(where, data)
                (unp / p.name).write_bytes(rebuilt)
                report['unpack'][where] = summary
                report['mz'][where + ' (unpacked)'] = mz(rebuilt)
                report['release'][where + ' (unpacked)'] = release_strings(rebuilt)
                report['census'][p.name] = census(p.name, rebuilt)
            elif h['packer'] or h['relocs'] == 0 and h['ip'] == 0x10:
                raise Fail(f'UNPACK / {where}: A PACKER NOT HANDLED')
            else:
                report['census'][p.name] = census(p.name, data)
        (new / 'report.json').write_text(json.dumps(report, indent=1, default=str) + '\n')

        got = {'disk': hashes(new / 'disks'), 'unpacked': hashes(unp)}
        for key, path in MANIFESTS.items():
            if args.pin:
                path.write_text(manifest_text(got[key]))
            elif not path.exists() or pins(path) != got[key]:
                have = pins(path) if path.exists() else {}
                diff = sorted(k for k in have.keys() | got[key].keys() if have.get(k) != got[key].get(k))
                raise Fail(f'INSPECT / {path.name} MISMATCH: ' + ', '.join(diff[:10]))
        keep(new, OUT)
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    summarize(report)
    print('INSPECT PINNED' if args.pin else 'INSPECT PASS', '- details in', (OUT / 'report.json').relative_to(ROOT))


def summarize(r):
    for disk, d in r['disks'].items():
        b = d['boot']
        print(f"{disk}: label {d['label']!r} OEM {b['oem']!r} media {b['media']} "
              f"{b['sectors']} sectors, orphan clusters {b['orphan_clusters']}, {len(d['files'])} files: "
              + ', '.join(f"{f['name']} {f['size']} {f['date']}" for f in d['files']))
    print(f"repeated names: {r['repeated_names'] or 'none'}; one union A: directory allowed: {r['union_a_allowed']}")
    for where, u in r['unpack'].items():
        print(f"unpack {where}: both unpacks agree: image {u['image_bytes']} bytes, {u['relocs']} relocations, "
              f"entry {u['entry']}, stack {u['stack']}")
    for name, c in r['census'].items():
        print(f"census {name}: {c['instructions']} instructions, {c['bytes']} of {c['image_bytes']} bytes; "
              f"generation {c['generation']}; decode failures {c['decode_failures']}, overlaps {c['overlaps']} "
              f"(explained: {c['overlaps_explained'] or 'none'})")
        print(f"  above 8086: {c['above_8086'] or 'none'}; popf {c['popf']}; "
              f"flags masks {c['flags_mask_candidates'] or 'none'}")
        print(f"  interrupts {c['interrupts']}; ports {c['ports']}")
        print(f"  unresolved {c['unresolved']}")


if __name__ == '__main__':
    try:
        main()
    except (Fail, unexepack.Error) as e:
        print('INSPECT FAIL:', e, file=sys.stderr)
        sys.exit(1)
