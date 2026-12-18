#!/usr/bin/env python3
"""The world in fifths of a pass (open work 2e): make substep-probe, a measurement, not a gate.

The host image (build/host/td3.elf) run as tools/host_play.py runs it to the driving loop's head
T_0794A#--start, then pass by pass in two ways from there:

- the control: each pass run once, as the game runs it;
- sub-stepped: at each head the whole machine is kept (the image's writable memory, the
  registers, the harness's own state: ticks, files, keys), and the pass is run --k times from
  it. Before each run the machine is put back to the head's and the continuous fields (FIELDS)
  set to their running values; after it each field's change over that run (signed, modulo its
  width) is taken, and a 1/k of it added to the running value (kept exactly, as a fraction).
  After the k-th run the machine stays as that run left it but for the fields, which take
  their running values rounded: everything else the pass does (counters, timers, loads, random
  decisions, derived values) happens once, from the state of the k-th run, at the fields'
  (k-1)/k values.

This is forward Euler in k steps on the game's own update, with no change to its code: what a
sub-stepped world would give if each step were exactly a 1/k of the pass, but measured, not
built. At every head the fields are compared with the control's, and the other bytes of
guest memory counted (less the frame buffer, VRAM, the stack, the interrupt frames and the
drawing's scratch of annotations/render-scratch.csv).

IRQ0 is posted every --tick instructions counted from each head (a tick's remainder at the head
dropped, in both runs alike), so that a pass can be run again from its head.

--sync-generator gives the sub-stepped run the control's generator state (DGROUP:00D2) at each
head: it steps once a spin of the wait, so it follows how long a pass ran, and without the sync
the random decisions part as well (as they would in a sub-stepped port).

Checks of the probe itself (the exit status): --k 1 --rerun runs each pass, puts the machine
back and runs it again, and must equal the control at every head (the restore complete);
--plant scales one field by 1 and not 1/k, and that field must drift more than 5 passes' worth
of its change in the control.
"""
from __future__ import annotations

import argparse
import csv
import struct
import sys
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tools'))
import host_play as H  # noqa: E402
import uc as U  # noqa: E402

HEAD = 'T_0794A'
DGROUP = 0x2C120
# (DGROUP offset, bytes, modulus, name): the per-pass terms of open work 2e (DERIVED, the
# generated IR): the player's speed and position, heading, target heading, the filter, the
# distance accumulator, and the objects' positions, word arrays of 160 slots 140h apart
# (0E0A:50BA-50E7, the first two masked to 15 and 14 bits).
FIELDS = [
    (0x124A, 4, 1 << 32, 'speed'),
    (0x1246, 2, 1 << 16, 'heading'),
    (0x1248, 2, 1 << 16, 'target heading'),
    (0x125A, 4, 1 << 32, 'x'),
    (0x125E, 4, 1 << 32, 'z'),
    (0x1262, 4, 1 << 32, 'y'),
    (0x128C, 2, 1 << 16, 'filter'),
    (0x12A0, 4, 1 << 32, 'distance'),
] + [(0xA56F + 2 * s, 2, 1 << 15, f'object {s} x') for s in range(160)] \
  + [(0xA6AF + 2 * s, 2, 1 << 14, f'object {s} z') for s in range(160)] \
  + [(0xA7EF + 2 * s, 2, 1 << 16, f'object {s} y') for s in range(160)]
# Counted once a pass (open work 2e): must stay equal, the k-th run's: the race clock
# 0EA0:00BC (B6BC, B6BE), the pass counter BCED, the record ring's offset 16D0.
ONCE = [(0xB6BC, 2, 'race clock'), (0xB6BE, 1, 'race clock frac'), (0xBCED, 1, 'pass counter'),
        (0x16D0, 2, 'record ring')]
SCRATCH = ROOT / 'annotations/render-scratch.csv'
EXCLUDED = [(0x7EDB0, 0x8546F), (0xA0000, 0xAFFFF), (DGROUP + 0xF700, DGROUP + 0xF81D),
            (0xB7F00, 0xB7FFF), (DGROUP + 0xF822, DGROUP + 0xF823)]
REGS = [f'd{k}' for k in range(8)] + [f'a{k}' for k in range(8)] + ['sr', 'pc']


def signed(v, m):
    v %= m
    return v - m if v >= m // 2 else v


class Machine:
    def __init__(self, keys, start, tick, *, section=1):
        self.h = h = H.Host(H.ELF, H.TREE, tick)
        self.tick = tick
        _, segs, _ = H.elf_load(H.ELF)
        data = [(v, v + m) for v, d, m in segs if v > 0x10000]   # .data and .bss
        # guest RAM and the state block after it (RT_STATE_BYTES, src/runtime/runtime.h: the
        # interrupt flag G_IRQ among them), the C stack, and the heap to its end (ranges())
        self.fixed = data + [(H.BLOCK, H.BLOCK + H.GUEST_BYTES + 16), (H.STACK_TOP - 0x20000, H.STACK_TOP)]
        if section != 1:
            # 0000:0225 stores the initial course section in DS:0B06.
            # Select it here so the original loader builds its scenery and object tables.
            @U.CODE_CB
            def select_section(*_):
                h.e.reg_write(U.M68K['d0'], section - 1)

            select = h.syms['T_00225']
            choice = h.e.hook_range(U.HOOK_CODE, select_section, select, select)
        out = h.run(keys, f'{HEAD}#{start}', 20_000_000_000)
        if section != 1:
            h.e.unhook(choice)
        if not h.reached:
            raise SystemExit(f'substep probe: {HEAD}#{start} not reached: {h.stop_why or h.exit}')
        timed = [k for t, k in keys if t.startswith('@') and int(t[1:]) > out['ticks']]
        if timed:
            raise SystemExit(f'substep probe: timed keys still due after the start: {timed[:3]}')
        self.ticks = out['ticks']
        self.head = h.syms[HEAD]
        self.armed = False

        @U.CODE_CB
        def stop(uc, addr, size, user):
            if self.armed:
                self.e_stop_at = True
                h.e.stop()

        self.hk = stop
        h.e.hook_range(U.HOOK_CODE, stop, self.head, self.head)
        if h.r('pc') != self.head:
            raise SystemExit('substep probe: not stopped at the head')

    def ranges(self):
        return self.fixed + [(0x900000, self.h.free)]

    def save(self):
        h = self.h
        return dict(mem=[(a, h.mem(a, b - a)) for a, b in self.ranges()],
                    regs={r: h.r(r) for r in REGS}, ticks=self.ticks,
                    py=dict(pit=h.pit, vga=h.vga_reads, free=h.free, presents=h.presents,
                            crtc_start=h.crtc_start,
                            next_file=h.next_file, keys=list(h.key_queue), counts=dict(h.counts),
                            files={k: (f, f.pos) for k, f in h.files.items()},
                            written={k: bytes(v) for k, v in h.written.items()}))

    def restore(self, s):
        h = self.h
        for a, d in s['mem']:
            h.e.write(a, d)
        for r, v in s['regs'].items():
            h.e.reg_write(U.M68K[r], v)
        self.ticks = s['ticks']
        p = s['py']
        h.pit, h.vga_reads, h.free, h.presents = p['pit'], p['vga'], p['free'], p['presents']
        h.crtc_start = p['crtc_start']
        h.next_file, h.key_queue, h.counts = p['next_file'], list(p['keys']), dict(p['counts'])
        h.files = {}
        for k, (f, pos) in p['files'].items():
            f.pos = pos
            h.files[k] = f
        for k, v in p['written'].items():
            h.written[k][:] = v

    def post_tick(self):
        h = self.h
        self.ticks += 1
        h.post(8)
        if self.ticks % 2 == 0:
            f = struct.unpack('>I', h.mem(h.syms['rt_fields'], 4))[0]
            h.e.write(h.syms['rt_fields'], struct.pack('>I', (f + 1) & 0xFFFFFFFF))

    def run_pass(self, budget=200_000_000, *, instruction_clock=True):
        """Run to the next head. With an external clock its hooks post the ticks."""
        h = self.h
        done = 0
        first = True
        while done < budget:
            self.armed = not first
            self.e_stop_at = False
            pc = h.r('pc')
            count = 1 if first else min(budget - done, self.tick if instruction_clock else budget)
            # the first instruction (the head itself) runs unarmed
            h.e.start(pc, 0xFFFFFFFF, count=count)
            done += count
            if first:
                first = False
                if not instruction_clock:
                    h.key_fill()
                continue
            if self.e_stop_at:
                self.armed = False
                return
            if h.exit is not None or h.stop_why:
                raise SystemExit(f'substep probe: the run ended: {h.stop_why or h.exit}')
            if instruction_clock:
                if h.divisor:
                    self.post_tick()
                h.key_fill()
        raise SystemExit('substep probe: a pass over its budget')

    def get(self, off, n):
        return int.from_bytes(self.h.guest(DGROUP + off, n), 'little')

    def put(self, off, n, v):
        b = (v % (1 << 8 * n)).to_bytes(n, 'little')
        self.h.e.write(H.TOP - (DGROUP + off + n - 1), b[::-1])

    def guest(self):
        return self.h.guest(0, H.GUEST_BYTES)


def excluded():
    out = list(EXCLUDED)
    with open(SCRATCH) as f:
        for r in csv.DictReader(f):
            o = r['offset']
            a = int(o[1:], 16) if o.startswith('L') else DGROUP + int(o, 16)
            out.append((a, a + int(r['size']) - 1))
    for off, n, _, _ in FIELDS:
        out.append((DGROUP + off, DGROUP + off + n - 1))
    return out


def substep(m: Machine, k: int, plant: str | None, rerun: bool = False):
    s = m.save()
    run = {f[0]: Fraction(m.get(f[0], f[1])) for f in FIELDS}
    if rerun:
        m.run_pass()     # thrown away: the restore must undo a whole pass
    def write(off, n, mod, v):
        # the field's bits only: those above its modulus stay as the run left them
        cur = m.get(off, n)
        m.put(off, n, cur - cur % mod + round(v) % mod)

    for i in range(k):
        m.restore(s)
        for off, n, mod, _ in FIELDS:
            write(off, n, mod, run[off])
        before = {f[0]: m.get(f[0], f[1]) for f in FIELDS}
        m.run_pass()
        for off, n, mod, name in FIELDS:
            d = signed(m.get(off, n) - before[off], mod)
            run[off] += d if name == plant else Fraction(d, k)
    for off, n, mod, _ in FIELDS:
        write(off, n, mod, run[off])


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--keys', required=True, help="host-play's key script")
    ap.add_argument('--start', type=int, default=400)
    ap.add_argument('--passes', type=int, default=60)
    ap.add_argument('--k', type=int, default=5)
    ap.add_argument('--tick', type=int, default=40_000)
    ap.add_argument('--plant', help='a field (by name) scaled by 1, not 1/k')
    ap.add_argument('--rerun', action='store_true',
                    help='run each pass once more first and throw it away (the restore check)')
    ap.add_argument('--sync-generator', action='store_true',
                    help="the control's generator state DGROUP:00D2 given to the sub-stepped run "
                         "at each head (it steps once a wait spin, so it follows the pass's length)")
    ap.add_argument('--dump-at', type=int, help='print the differing DGROUP bytes at this head')
    ap.add_argument('--show', default='speed,heading,target heading,x,z,y,filter,distance')
    a = ap.parse_args()
    keys = [tuple(x.split('=', 1)) for x in a.keys.split(',') if x]
    ctl, sub = Machine(keys, a.start, a.tick), Machine(keys, a.start, a.tick)
    ex = excluded()
    mask = bytearray(H.GUEST_BYTES)
    for lo, hi in ex:
        mask[lo:hi + 1] = b'\1' * (hi + 1 - lo)
    show = [f for f in FIELDS if f[3] in a.show.split(',')]
    print('pass ' + ' '.join(f'{f[3]:>14s}' for f in show) + '  objects-off  other-bytes  once')
    once_bad = []
    worst = {f[3]: 0 for f in FIELDS}
    first_other = None
    scale = {f[3]: 0 for f in FIELDS}
    for p in range(1, a.passes + 1):
        if a.sync_generator:
            sub.put(0xD2, 4, ctl.get(0xD2, 4))
        before = {f[0]: ctl.get(f[0], f[1]) for f in FIELDS}
        ctl.run_pass()
        for off, n, mod, name in FIELDS:
            scale[name] += abs(signed(ctl.get(off, n) - before[off], mod))
        substep(sub, a.k, a.plant, a.rerun)
        diffs = []
        for off, n, mod, name in FIELDS:
            d = signed(sub.get(off, n) - ctl.get(off, n), mod)
            worst[name] = max(worst[name], abs(d))
            diffs.append((name, d))
        dd = dict(diffs)
        objs = sum(1 for name, d in diffs if name.startswith('object') and d)
        g1, g2 = ctl.guest(), sub.guest()
        other = [x for x in range(H.GUEST_BYTES) if g1[x] != g2[x] and not mask[x]] if g1 != g2 else []
        if other and first_other is None:
            first_other = (a.start + p, other[:8])
        if a.dump_at == a.start + p:
            print('differing at', a.dump_at, ' '.join(
                f'{x - DGROUP:04X}:{g1[x]:02x}/{g2[x]:02x}' for x in range(DGROUP, DGROUP + 0x10000)
                if g1[x] != g2[x] and not mask[x]))
            print('B6C2 ticks a pass', ctl.get(0xB6C2, 2), sub.get(0xB6C2, 2))
        once = [name for off, n, name in ONCE if ctl.get(off, n) != sub.get(off, n)]
        if once:
            once_bad.append(a.start + p)
        print(f'{a.start + p:4d} ' + ' '.join(f'{dd[f[3]]:14d}' for f in show)
              + f'  {objs:11d}  {len(other):11d}  {",".join(once) or "equal"}', flush=True)
    print('worst |sub - control|: ' + ', '.join(f'{f[3]} {worst[f[3]]}' for f in show)
          + f', objects {max(worst[f[3]] for f in FIELDS if f[3].startswith("object"))}')
    print("control's mean |change| a pass: " + ', '.join(f'{f[3]} {scale[f[3]] / a.passes:.0f}' for f in show))
    if first_other:
        print(f'other bytes first differ at head {first_other[0]}: '
              + ' '.join(f'{x - DGROUP:04X}' if DGROUP <= x < DGROUP + 0x10000 else f'L{x:05X}'
                         for x in first_other[1]))
    print(f'once-a-pass counters: ' + (f'differ at {len(once_bad)} heads, first {once_bad[0]}'
                                       if once_bad else f'equal at all {a.passes} heads'))
    exact = all(v == 0 for v in worst.values()) and first_other is None
    print(f'SUBSTEP PROBE k={a.k}' + (f' plant {a.plant}' if a.plant else '')
          + (': equal to the control' if exact else ': differs from the control'))
    if a.rerun and a.k == 1:
        print('substep probe restore check: ' + ('PASS' if exact else 'FAIL'))
        return 0 if exact else 1
    if a.plant:
        caught = worst[a.plant] > 5 * scale[a.plant] / a.passes
        print(f'substep probe plant {a.plant}: ' + ('caught' if caught else 'not caught')
              + f' (worst {worst[a.plant]} against {scale[a.plant] / a.passes:.0f} a pass)')
        return 0 if caught else 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
