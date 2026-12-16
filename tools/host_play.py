#!/usr/bin/env python3
"""Run the host image freely on Unicorn 68020 (a development run, not a gate).

build/host/td3.elf (make host) from its ELF entry, its data files read from the configured
tree (tmp/dos/configured/TD3, copied into memory: the tree stays untouched). Unlike
tests/host_run.py there is no reference: IRQ0 is posted every --tick instructions of the
68020 (the sync build takes it at the next poll point), a field (rt_fields) passes every
second tick by default, or at field_hz relative to the PIT clock when a fixture sets it.
3DAh cycles by reads (a field of 256: 32 in vertical retrace, then lines of
8 in horizontal blank and 8 displayed), the PIT count falls by reads,
and the keys of --keys are pressed (scan bytes into rt_key_ring, IRQ1 posted for each) at
the visits of generated instruction labels (`T_00176#1=enter`) or at IRQ0 ticks
(`@3000=enter`). The run ends at
plat_exit, a runtime stop, the label of --until (`T_XXXXX[#N]`: a pass) or the
instruction budget (a failure). Every presented frame is kept; --png writes the last one
(VGA memory from byte 0: the CRTC start the shake moves, plat_crtc_start, is recorded, not
applied).
Exit 0 only at --until.

Helpers after Ultima Underworld's tests/host_run.py (be7b027, manifest/references.tsv):
elf_load, the platform calls and the key ring.
"""
from __future__ import annotations

import argparse
import struct
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import uc as U  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
ELF = ROOT / 'build/host/td3.elf'
TREE = ROOT / 'tmp/dos/configured/TD3'
MEM = 0x01000000
STACK_TOP = 0x00FF0000
BLOCK = 0x00400000                  # src/platform/host/host.c HOST_BLOCK
GUEST_BYTES = 0x110000              # port_config.h RT_GUEST_BYTES
TOP = BLOCK + GUEST_BYTES - 1       # guest linear L at TOP - L
G_IRQ = TOP + 9
DATE = 1991 << 16 | 8 << 8 | 2      # the reference's pinned DOS date (tools/code_wheel.py)
SCAN = {'enter': 0x1C, 'esc': 0x01, 'space': 0x39, 'up': 0x48, 'down': 0x50, 'left': 0x4B,
        'right': 0x4D, **{f'f{k}': 0x3A + k for k in range(1, 11)}, **{str(k): k + 1 for k in range(1, 10)}, '0': 0x0B, '.': 0x34,
        **{c: s for c, s in zip('qwertyuiopasdfghjklzxcvbnm',
                                list(range(0x10, 0x1A)) + list(range(0x1E, 0x27))
                                + list(range(0x2C, 0x33)))}}
GREY = {'up', 'down', 'left', 'right'}


def elf_load(path: Path):
    d = path.read_bytes()
    entry, phoff, shoff = struct.unpack_from('>III', d, 0x18)
    phentsize, phnum, shentsize, shnum, _ = struct.unpack_from('>HHHHH', d, 0x2A)
    segs = []
    for k in range(phnum):
        typ, off, vaddr, _, filesz, memsz = struct.unpack_from('>IIIIII', d, phoff + k * phentsize)
        if typ == 1:
            segs.append((vaddr, d[off:off + filesz], memsz))
    secs = [struct.unpack_from('>IIIIIIIIII', d, shoff + k * shentsize) for k in range(shnum)]
    syms = {}
    for s in secs:
        if s[1] != 2:
            continue
        strtab = secs[s[6]]
        for k in range(s[5] // 16):
            name, value, _, _, _, shndx = struct.unpack_from('>IIIBBH', d, s[4] + k * 16)
            if name and shndx:
                a = strtab[4] + name
                syms[d[a:d.index(b'\0', a)].decode()] = value
    return entry, segs, syms


class MemFile:
    def __init__(self, data: bytearray):
        self.data, self.pos = data, 0

    def read(self, n):
        b = bytes(self.data[self.pos:self.pos + n])
        self.pos += len(b)
        return b

    def write(self, b):
        self.data[self.pos:self.pos + len(b)] = b
        self.pos += len(b)
        return len(b)

    def seek(self, off, whence):
        self.pos = max(0, [off, self.pos + off, len(self.data) + off][whence])
        return self.pos


def trigger(spec: str):
    lab, _, n = spec.partition('#')
    return lab, int(n or 1)


class Host:
    def __init__(self, elf: Path, tree: Path, tick: int):
        entry, segs, self.syms = elf_load(elf)
        self.entry, self.tree, self.tick = entry, tree, tick
        e = self.e = U.Engine(U.ARCH_M68K, U.MODE_BIG_ENDIAN, U.CPU_M68K_M68020)
        e.map(0, MEM)
        for vaddr, data, memsz in segs:
            e.write(vaddr, data + bytes(memsz - len(data)))
        self.stubs = {v: k for k, v in self.syms.items() if k.startswith('plat_')}
        self.files, self.next_file, self.written = {}, 5, {}
        self.free = 0x900000
        self.log, self.console = [], b''
        self.exit = None
        self.frame = bytearray(64000)
        self.crtc_start = 0
        self.dac = bytes(768)
        self.presents = 0
        self.vga_reads = self.pit = 0
        self.divisor = 0
        self.key_queue = []
        self.counts = {}
        self.stop_why = None

    def r(self, n):
        return self.e.reg_read(U.M68K[n]) & 0xFFFFFFFF

    def mem(self, a, n):
        return bytes(self.e.read(a, n))

    def cstr(self, a):
        b = self.mem(a, 256)
        return b[:b.index(b'\0')].decode('latin-1')

    def guest(self, lin, n):
        """Guest bytes lin..lin+n-1 in guest order (guest RAM is byte-reversed)."""
        return self.mem(TOP - (lin + n - 1), n)[::-1]

    def path(self, name):
        p = self.tree
        for part in filter(None, name.upper().replace('\\', '/').split('/')):
            m = [q for q in p.iterdir() if q.name.upper() == part] if p.is_dir() else []
            if not m:
                return None
            p = m[0]
        return p

    def platform(self, n):
        sp = self.r('a7')
        a = struct.unpack('>IIII', self.mem(sp + 4, 16))
        res = 0
        if n == 'plat_alloc':
            res, self.free = self.free, self.free + ((a[0] + 15) & ~15)
            if self.free > MEM:
                self.stop_why = 'host: out of memory'
                self.e.stop()
        elif n == 'plat_free':
            pass
        elif n in ('plat_open', 'plat_create', 'plat_file_info', 'plat_delete', 'plat_dir_names',
                   'plat_make_dir'):
            name = self.cstr(a[0]).upper()
            p = self.path(name)
            if n == 'plat_open':
                if name in self.written:
                    f = MemFile(self.written[name])
                elif p and p.is_file():
                    f = MemFile(bytearray(p.read_bytes()))   # a copy: the tree stays as it was
                    if a[1]:
                        self.written[name] = f.data
                else:
                    f = None
                if f:
                    self.files[self.next_file] = f
                    res, self.next_file = self.next_file, self.next_file + 1
                else:
                    res = -1
            elif n == 'plat_create':
                self.written[name] = bytearray()
                self.files[self.next_file] = MemFile(self.written[name])
                res, self.next_file = self.next_file, self.next_file + 1
            elif n == 'plat_file_info':
                if name in self.written:
                    self.e.write(a[1], struct.pack('>IHHB', len(self.written[name]), 0, 0, 0x20))
                elif p and p.is_file():
                    self.e.write(a[1], struct.pack('>IHHB', p.stat().st_size, 0, 0, 0x20))
                elif p and p.is_dir():
                    self.e.write(a[1], struct.pack('>IHHB', 0, 0, 0, 0x10))
                else:
                    res = -1
            else:
                self.stop_why = f'host: {n}({name}) not modelled by this run'
                self.e.stop()
        elif n == 'plat_read':
            data = self.files[a[0]].read(a[2])
            self.e.write(a[1], data)
            res = len(data)
        elif n == 'plat_write':
            f = self.files[a[0]]
            data = self.mem(a[1], a[2])
            res = f.write(data) if f.data is not None else -1
        elif n == 'plat_seek':
            off = a[1] - (1 << 32) if a[1] & 0x80000000 else a[1]
            res = self.files[a[0]].seek(off, a[2])
        elif n == 'plat_close':
            self.files.pop(a[0], None)
        elif n == 'plat_calendar_date':
            res = DATE
        elif n == 'plat_file_stamp':
            pass
        elif n == 'plat_timer_rate':
            self.divisor = a[0]
        elif n == 'plat_pit_count':
            self.pit = (self.pit - 37) & 0xFFFF
            res = self.pit
        elif n == 'plat_vga_status':
            self.vga_reads += 1
            k = self.vga_reads % 256          # a field of 256 reads: 32 in vertical retrace,
            res = 0x09 if k < 32 else (0x01 if k % 16 < 8 else 0x00)   # then lines of 16
        elif n == 'plat_dsp_status':
            res = a[1]
        elif n == 'plat_present':
            self.presents += 1
            frame, rects, k = a[0], a[1], a[2]
            reversed_ = BLOCK <= frame <= TOP
            for i in range(k):
                x0, y0, x1, y1 = struct.unpack('>HHHH', self.mem(rects + 8 * i, 8))
                for y in range(y0, y1):
                    if reversed_:   # RT_PRESENT_PATCH's view: pixel o at view[-1 - o]
                        row = self.mem(frame - (y * 320 + x1), x1 - x0)[::-1]
                    else:
                        row = self.mem(frame + y * 320 + x0, x1 - x0)
                    self.frame[y * 320 + x0:y * 320 + x1] = row
            self.e.write(self.syms['rt_present_due'], b'\1')
        elif n == 'plat_palette':
            self.dac = self.mem(a[0], 768)
        elif n == 'plat_crtc_start':
            self.crtc_start = a[0] & 0xFFFF
        elif n == 'plat_log':
            self.log.append(self.cstr(a[0]))
            print('log:', self.log[-1])
        elif n == 'plat_console':
            self.console += self.mem(a[0], a[1])
        elif n == 'plat_exit':
            self.exit = a[0] - (1 << 32) if a[0] & 0x80000000 else a[0]
            self.e.stop()
        elif n in ('plat_service', 'plat_joystick_tick', 'plat_sfx_captured'):
            pass
        else:
            self.stop_why = f'host: {n} not modelled by this run'
            self.e.stop()
        self.e.reg_write(U.M68K['d0'], res & 0xFFFFFFFF)

    def post(self, vector):
        s = self.syms
        tail = self.mem(s['rt_irq_tail'], 1)[0]
        self.e.write(s['rt_irq_more'] + tail % 32 * 2, b'\0\0')
        self.e.write(s['rt_irq_ring'] + tail % 32, bytes([vector]))
        self.e.write(s['rt_irq_tail'], bytes([(tail + 1) & 0xFF]))
        self.e.write(s['rt_irq_pending'], b'\1')
        self.e.write(G_IRQ, b'\1')

    def press(self, key):
        # 'left' taps (make and break at once); 'left+' holds, 'left-' releases.
        name = key.rstrip('+-')
        make = ([0xE0] if name in GREY else []) + [SCAN[name]]
        brk = ([0xE0] if name in GREY else []) + [SCAN[name] | 0x80]
        self.key_queue += (make if key.endswith('+') else []) + (brk if key.endswith('-') else []) \
            if key != name else make + brk

    def key_fill(self):
        s = self.syms
        while self.key_queue:
            tail = self.mem(s['rt_key_tail'], 1)[0]
            if (tail - self.mem(s['key_head'], 1)[0]) & 0xFF >= 16:
                return
            self.e.write(s['rt_key_ring'] + 2 * (tail % 16), struct.pack('>H', self.key_queue.pop(0)))
            self.e.write(s['rt_key_tail'], bytes([(tail + 1) & 0xFF]))
            self.post(9)

    def run(self, keys, until, budget, *, field_hz: int | None = None):
        timed = sorted((int(t[1:]), k) for t, k in keys if t.startswith('@'))
        steps = [(trigger(t), k) for t, k in keys if not t.startswith('@')]
        goal = trigger(until) if until else None
        labels = {lab for (lab, _), _ in steps} | ({goal[0]} if goal else set())
        missing = [lab for lab in labels if lab not in self.syms]
        if missing:
            raise SystemExit(f'host_play: no label {", ".join(missing)} in the image')
        at = {self.syms[lab]: lab for lab in labels}
        self.reached = False

        @U.CODE_CB
        def code(h, addr, size, user):
            n = self.stubs.get(addr)
            if n:
                self.platform(n)
                return
            lab = at.get(addr)
            if lab is None:
                return
            self.counts[lab] = self.counts.get(lab, 0) + 1
            for (tl, tn), key in steps:
                if tl == lab and tn == self.counts[lab]:
                    self.press(key)
            if goal and lab == goal[0] and self.counts[lab] == goal[1]:
                self.reached = True
                self.e.stop()

        for a in list(self.stubs) + list(at):
            self.e.hook_range(U.HOOK_CODE, code, a, a)
        self.e.reg_write(U.M68K['sr'], 0x2700)
        self.e.reg_write(U.M68K['a7'], STACK_TOP)
        pc, done, ticks = self.entry, 0, 0
        field_phase = 0
        t0 = time.monotonic()
        while done < budget:
            self.e.start(pc, 0xFFFFFFFF, count=self.tick)
            done += self.tick
            if self.exit is not None or self.stop_why or self.reached:
                break
            pc = self.r('pc')
            if self.divisor:
                ticks += 1
                self.post(8)
                if field_hz is None:
                    fields = int(ticks % 2 == 0)
                else:
                    # One host tick represents a programmed PIT interval.
                    fields, field_phase = divmod(field_phase + field_hz * self.divisor, 1193182)
                if fields:
                    f = struct.unpack('>I', self.mem(self.syms['rt_fields'], 4))[0]
                    self.e.write(self.syms['rt_fields'], struct.pack('>I', (f + fields) & 0xFFFFFFFF))
            while timed and timed[0][0] <= ticks:
                self.press(timed.pop(0)[1])
            self.key_fill()
        return {'instructions': done, 'ticks': ticks, 'seconds': time.monotonic() - t0}


def png(frame, dac, out: Path):
    from PIL import Image
    img = Image.frombytes('P', (320, 200), bytes(frame))
    img.putpalette(bytes(min(255, c * 255 // 63) for c in dac))
    img.save(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--elf', type=Path, default=ELF)
    ap.add_argument('--tree', type=Path, default=TREE)
    ap.add_argument('--tick', type=int, default=40_000, help='68020 instructions an IRQ0')
    ap.add_argument('--budget', type=int, default=400_000_000)
    ap.add_argument('--keys', default='', help='T_XXXXX[#N]=key or @TICK=key, ...; key+ holds, key- releases')
    ap.add_argument('--until', default='', help='T_XXXXX[#N]: the pass label')
    ap.add_argument('--png', type=Path)
    a = ap.parse_args()
    keys = [tuple(k.split('=', 1)) for k in a.keys.split(',') if k]
    h = Host(a.elf, a.tree, a.tick)
    stats = h.run(keys, a.until, a.budget)
    if a.png:
        png(h.frame, h.dac, a.png)
    where = h.r('pc')
    print(f'{stats["instructions"]:,} instructions, {stats["ticks"]} ticks, {h.presents} presents, '
          f'{stats["seconds"]:.0f} s; labels {h.counts}; pc {where:06x}')
    if h.console:
        print('console:', h.console.decode('latin-1')[-400:])
    if h.reached:
        print(f'HOST PLAY REACHED {a.until}')
        return 0
    why = h.stop_why or (f'plat_exit({h.exit})' if h.exit is not None else 'budget spent')
    print(f'HOST PLAY STOPPED: {why}')
    return 1


if __name__ == '__main__':
    sys.exit(main())
