#!/usr/bin/env python3
"""Frames between ticks on the host image (open work 2c): make frames.

The host image (build/host/td3.elf, `make host`) run as tools/host_play.py runs it (IRQ0 by
instruction count, the frame cap on, host-play's keys), stopping at every visit of the driving
loop's head T_0794A from --start on. Each pass is a tick: the original's pass, its drawing
included (the drawing's side effects come from it in place, open work 2). At each site of
annotations/guest-calls.csv (the view's drawing calls and the frame copy; the dashboard and
078C:12F8 draw into VRAM on change and stay the ticks') the harness records the guest
registers, the state block and every region of annotations/render-inputs.csv, and at a pass's
first site the view's own state (`carried`). At the head after tick k it draws --frames
frames between ticks k-1 and k at alphas 0, 1/n, ..., 1 through the sites' gc_ entries (the
drawing as generated code, ticks held): the view's state put back from the nearer tick, then
the nearer tick's sites with its registers, each site's inputs written mixed from tick k-1's
toward tick k's (`continuous` rows word by word by the shorter signed difference, every other
row the nearer tick's). After the frames the inputs, the view's state and the free stack are
put back, and the runtime's present state (PRESENT_STATE: a present raises a poll, so it
moves the tick's instructions) with them.

FRAMES PASS needs, at every head of the window:
- the inputs complete: every VRAM pixel the frame at alpha 0 wrote equals tick k-1's frame (VRAM
  as it stood at the head after it), and at alpha 1 tick k's;
- frames leave only the frame buffer and VRAM changed: guest RAM after the put-back equals
  RAM before the frames elsewhere, and no runtime variable but PRESENT_STATE changed;
- ticks unchanged: guest RAM at every head equals a control run's without frames (stopped and
  its translation cache flushed at the same heads), outside the frame buffer and VRAM.
--plant mix leaves one continuous row out of the mix (its live value stands): the inputs
check must fail. --plant putback leaves it as a frame at alpha 0 had it: the write check must fail.
--png DIR writes the frames of the window's first frame head as PNGs.
"""
from __future__ import annotations

import argparse
import bisect
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tools'))
import host_play  # noqa: E402
import uc as U  # noqa: E402

HEAD = 'T_0794A'
DGROUP = 0x2C120
TOP = host_play.TOP
CALLS = ROOT / 'annotations/guest-calls.csv'
INPUTS = ROOT / 'annotations/render-inputs.csv'
EFFECTS = ROOT / 'annotations/render-effects.csv'
SCRATCH = ROOT / 'annotations/render-scratch.csv'
FRAME_BUFFER = (0x7EDB0, 0x8546F)
VRAM = (0xA0000, 0xAFFFF)
STACK = (DGROUP + 0xF700, DGROUP + 0xF81D)   # below the head's SP F81E (tools/skip_draw.py)
IRQ_FRAMES = (0xB7F00, 0xB7FFF)
REGS = [f'd{k}' for k in range(8)] + [f'a{k}' for k in range(6)]
PLANT_ROW = '9457'
RT_LO = 0x10000                             # the image's text base (make host: -Ttext)
PRESENT_STATE = {'rects', 'publish_field', 'rt_present_due', 'rt_vram_rows',
                 'rt_vram_flight_top', 'rt_vram_flight_bottom'}
# The view's drawing calls (render-calls.csv paths) that guest-calls.csv runs in a frame; the
# dashboard and 078C:12F8 draw into VRAM on change and stay the ticks'.
VIEW_PATHS = ('07AFA/1576C/11472', '07AFA/1576C/11475', '07AFA/1576C/1147F',
              '07AFA/1576C/11482', '07AFA/1576C/11485', '07B09', '07B45')


def linear(o: str) -> int:
    return int(o[1:], 16) if o.startswith('L') else DGROUP + int(o, 16)


def name(a: int) -> str:
    return f'{a - DGROUP:04X}' if DGROUP <= a < DGROUP + 0x10000 else f'L{a:05X}'


def table(path):
    with open(path) as f:
        return list(csv.DictReader(f))


def inputs():
    """[(linear, size, continuous)], one per region (rows from several writers merged), the
    discrete first and the continuous last: a frame writes them in this order, so where a
    discrete span (a stretch load's) overlaps a continuous region, the mixed value stands."""
    out = {}
    for r in table(INPUTS):
        k = (linear(r['offset']), int(r['size']))
        out[k] = out.get(k, False) or r['class'] == 'continuous'
    return [(a, n, c) for (a, n), c in sorted(out.items(), key=lambda kv: (kv[1], kv[0]))]


def ranges(path):
    return [(linear(r['offset']), linear(r['offset']) + int(r['size']) - 1) for r in table(path)]


def carried():
    """The view's own state, put back from the nearer tick at each frame's start: the
    scratch of render-scratch.csv but the dashboard's (drawn into VRAM on change, so what it
    keeps must follow the screen, and frames leave it to the ticks), the side effects, and
    the frame buffer (the view leaves some of its pixels as the drawing before left them,
    and the copy takes them all: MEASURED, one pixel at row 38 at head 151 without it)."""
    view = tuple(f'{p}' for p in VIEW_PATHS)
    out = [(linear(r['offset']), linear(r['offset']) + int(r['size']) - 1) for r in table(SCRATCH)
           if r['writer'].startswith(view)]
    return out + ranges(EFFECTS) + [FRAME_BUFFER]


def mix(a: bytes, b: bytes, alpha: float, continuous: bool) -> bytes:
    if not continuous:
        return a if alpha < 0.5 else b
    out = bytearray()
    for k in range(0, len(a) - 1, 2):
        x, y = int.from_bytes(a[k:k + 2], 'little'), int.from_bytes(b[k:k + 2], 'little')
        d = (y - x + 0x8000) % 0x10000 - 0x8000
        out += ((x + round(alpha * d)) & 0xFFFF).to_bytes(2, 'little')
    if len(a) & 1:  # an odd last byte: the nearer tick's
        out += (a if alpha < 0.5 else b)[-1:]
    return bytes(out)


class Run:
    def __init__(self, keys, start, end, nframes, draw, plant=None, png=None):
        self.h = h = host_play.Host(host_play.ELF, host_play.TREE, 40_000)
        self.start, self.end, self.nframes, self.draw = start, end, nframes, draw
        self.plant, self.png = plant, png
        self.regions = inputs()
        self.effects = ranges(EFFECTS)
        self.carried = carried()
        self.written = set()
        self.calls = {r['offset'].upper(): r['name'] for r in table(CALLS)}
        self.n = 0
        self.pending = None
        self.resumed = False
        self.inframe = False
        self.rec = {}            # pass -> [(site, regs, state, snapshot)]
        self.carry = {}          # pass -> the carried bytes at its first site
        self.vram = {}           # head -> VRAM bytes as it stood there
        self.heads = {}          # head -> guest RAM
        self.bad = []
        self.drawn = 0
        self.dev_reads = 0
        sites = {h.syms[f'T_{s}']: s for s in self.calls}

        @U.CODE_CB
        def head(uc, addr, size, user):
            if self.inframe:
                return
            if self.resumed:            # the head's hook again as the run resumes there
                self.resumed = False
                return
            self.n += 1
            if self.start <= self.n <= self.end:
                m = self.n
                self.vram[m] = h.guest(VRAM[0], 64000)
                self.heads[m] = h.guest(0, host_play.GUEST_BYTES)
                self.pending = m
                h.e.stop()

        @U.CODE_CB
        def site(uc, addr, size, user):
            if self.inframe or self.n < self.start - 2:
                return
            g = h.guest(0, host_play.GUEST_BYTES)
            if self.n not in self.carry:
                self.carry[self.n] = [g[lo:hi + 1] for lo, hi in self.carried]
            snap = [g[a:a + n] for a, n, _ in self.regions]
            regs = {r: h.r(r) for r in REGS}
            state = h.mem(h.r('a6') + 1, 16)
            self.rec.setdefault(self.n, []).append((sites[addr], regs, state, snap))

        @U.MEM_CB
        def vram(uc, kind, addr, size, value, user):
            if self.inframe:
                self.written.update(TOP - addr - k - VRAM[0] for k in range(size))
            return True

        h.e.hook_range(U.HOOK_CODE, head, h.syms[HEAD], h.syms[HEAD])
        h.e.hook_range(U.HOOK_MEM_WRITE, vram, TOP - (VRAM[0] + 63999), TOP - VRAM[0])
        for a in sites:
            h.e.hook_range(U.HOOK_CODE, site, a, a)
        h.hooks = getattr(h, 'hooks', []) + [head, site, vram]
        self.keys = keys

    def go(self, budget=3_000_000_000):
        h = self.h
        stats = h.run(self.keys, f'{HEAD}#{self.start - 3}', budget)
        if not h.reached:
            raise SystemExit(f'frames: {HEAD}#{self.start - 3} not reached: {h.stop_why}')
        ticks = stats['ticks']
        timed = sorted((int(t[1:]), k) for t, k in self.keys if t.startswith('@') and int(t[1:]) > ticks)
        pc = h.r('pc')
        while self.n <= self.end:
            h.e.start(pc, 0xFFFFFFFF, count=h.tick)
            if h.exit is not None or h.stop_why:
                raise SystemExit(f'frames: stopped at pass {self.n}: {h.stop_why or h.exit}')
            pc = h.r('pc')
            if self.pending:
                # Stopped at the head (its slice cut short, as in the control): the frames,
                # then the translation cache flushed in both runs, so the blocks and so where
                # each later stop lands are the same with and without frames (a start without
                # a count, the frames', drops Unicorn's count hook: blocks translated then
                # would stay uncounted).
                m, self.pending = self.pending, None
                for k in [k for k in self.rec if k < m - 2]:
                    del self.rec[k], self.carry[k]
                if self.draw and m - 2 in self.rec and m - 1 in self.rec and m - 1 in self.vram:
                    self.frames(m)
                    pc = h.r('pc')
                h.e.flush()
                self.resumed = True
                continue
            if h.divisor:
                ticks += 1
                h.post(8)
                if ticks % 2 == 0:
                    f = int.from_bytes(h.mem(h.syms['rt_fields'], 4), 'big')
                    h.e.write(h.syms['rt_fields'], ((f + 1) & 0xFFFFFFFF).to_bytes(4, 'big'))
            while timed and timed[0][0] <= ticks:
                h.press(timed.pop(0)[1])
            h.key_fill()

    def put(self, a, data):
        self.h.e.write(TOP - (a + len(data) - 1), bytes(data[::-1]))

    def call(self, site, regs, state):
        h = self.h
        for r, v in regs.items():
            h.e.reg_write(U.M68K[r], v)
        a6 = h.r('a6')
        h.e.write(a6 + 1, state)
        h.e.write(host_play.G_IRQ, b'\0')          # ticks held across the frame
        ret = h.syms[HEAD]
        sp = h.r('a7') - 4
        h.e.write(sp, ret.to_bytes(4, 'big'))
        h.e.reg_write(U.M68K['a7'], sp)
        h.e.start(h.syms[f'gc_{self.calls[site]}'], ret)
        if h.r('pc') != ret or h.stop_why or h.exit is not None:
            raise SystemExit(f'frames: gc_{self.calls[site]} did not return '
                             f'(pc {h.r("pc"):06x}, {h.stop_why})')

    def frames(self, m):
        """Frames between ticks m-2 and m-1 at the head m, then the put-back."""
        h = self.h
        before = h.guest(0, host_play.GUEST_BYTES)
        saved = {r: h.r(r) for r in REGS + ['a6', 'a7', 'pc', 'sr']}
        state = h.mem(saved['a6'] + 1, 16)
        girq = h.mem(host_play.G_IRQ, 1)
        dev = (h.vga_reads, h.pit)
        rt = h.mem(RT_LO, host_play.BLOCK - RT_LO)
        A, B = self.rec[m - 2], self.rec[m - 1]
        self.inframe = True
        for j in range(self.nframes + 1):
            alpha = j / self.nframes
            near, other = (A, B) if alpha < 0.5 else (B, A)
            seen = {}
            for (lo, hi), x in zip(self.carried, self.carry[m - 2 if near is A else m - 1]):
                self.put(lo, x)
            self.written.clear()
            for site, regs, st, snap in near:
                k = seen[site] = seen.get(site, -1) + 1
                o = [x for x in other if x[0] == site]
                osnap = o[k][3] if k < len(o) else snap
                for (a, n, c), x, y in zip(self.regions, snap, osnap):
                    if self.plant == 'mix' and name(a) == PLANT_ROW:
                        continue
                    xa, xb = (x, y) if near is A else (y, x)
                    self.put(a, mix(xa, xb, alpha, c))
                self.call(site, regs, st)
            self.inframe = False
            frame = h.guest(VRAM[0], 64000)
            self.inframe = True
            self.drawn += 1
            if not self.written:
                self.bad.append(f'head {m}: the frame at alpha {alpha:.2f} wrote no VRAM')
            # alpha 0 is tick m-2's frame (VRAM at head m-1); alpha 1 tick m-1's (head m)
            want = {0: self.vram.get(m - 1), self.nframes: self.vram[m]}.get(j)
            if want is not None:
                px = [(i % 320, i // 320) for i in sorted(self.written) if i < 64000 and frame[i] != want[i]]
                if px:
                    ys = sorted({y for _, y in px})
                    self.bad.append(f'head {m}: the frame at alpha {alpha:.2f} differs from tick '
                                    f'{m - 2 if j == 0 else m - 1}\'s in {len(px)} of the '
                                    f'{len(self.written)} pixels it wrote (rows {ys[0]}-{ys[-1]})')
            if self.png and m == self.start + 2:
                self.png.mkdir(parents=True, exist_ok=True)
                host_play.png(frame, h.dac, self.png / f'head{m}-{j:02d}.png')
        self.inframe = False
        for (a, n, c) in self.regions:
            if self.plant == 'putback' and name(a) == PLANT_ROW:
                # left as a frame at alpha 0 had it (the last frame's, alpha 1, is the
                # live value): tick k-1's at its first site
                self.put(a, A[0][3][self.regions.index((a, n, c))])
                continue
            self.put(a, before[a:a + n])
        for lo, hi in self.effects + self.carried + [STACK]:
            self.put(lo, before[lo:hi + 1])
        after = h.guest(0, host_play.GUEST_BYTES)
        diff = [L for c in range(0, len(after), 4096) if after[c:c + 4096] != before[c:c + 4096]
                for L in range(c, min(c + 4096, len(after))) if after[L] != before[L]]
        diff = [L for L in diff if not any(lo <= L <= hi for lo, hi in self.allowed())]
        if diff:
            self.bad.append(f'head {m}: the frames left {len(diff)} bytes changed: '
                            + ' '.join(name(L) for L in diff[:16]))
        for r, v in saved.items():
            h.e.reg_write(U.M68K[r], v)
        h.e.write(saved['a6'] + 1, state)
        h.e.write(host_play.G_IRQ, girq)
        if (h.vga_reads, h.pit) != dev:
            self.dev_reads += 1
        h.vga_reads, h.pit = dev
        # The runtime's own state: the frames' present (rt_present_due raises a poll, so
        # it moves the tick's instructions) is put back; anything else changed fails.
        now = h.mem(RT_LO, host_play.BLOCK - RT_LO)
        sp = saved['a7']
        changed = {self.symbol(RT_LO + i) for c in range(0, len(rt), 4096) if rt[c:c + 4096] != now[c:c + 4096]
                   for i in range(c, min(c + 4096, len(rt))) if rt[i] != now[i]
                   and not sp - 0x10000 <= RT_LO + i < sp}
        if changed - PRESENT_STATE:
            self.bad.append(f'head {m}: the frames changed the runtime\'s {sorted(changed - PRESENT_STATE)}')
        h.e.write(RT_LO, rt)

    def symbol(self, a):
        if not hasattr(self, '_syms'):
            self._syms = sorted((v, k) for k, v in self.h.syms.items()
                                if not k.startswith(('T_', 'gc_')) and v < host_play.BLOCK)
            self._addrs = [v for v, _ in self._syms]
        return self._syms[bisect.bisect_right(self._addrs, a) - 1][1]

    def allowed(self):
        if not hasattr(self, '_allowed'):
            self._allowed = [FRAME_BUFFER, VRAM, STACK, IRQ_FRAMES]
        return self._allowed


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--keys', required=True, help="host-play's key script")
    ap.add_argument('--start', type=int, default=150)
    ap.add_argument('--passes', type=int, default=12)
    ap.add_argument('--frames', type=int, default=4, help='frames a tick (alphas 0..1 in n steps)')
    ap.add_argument('--plant', choices=('mix', 'putback'))
    ap.add_argument('--png', type=Path)
    ap.add_argument('--no-control', action='store_true')
    a = ap.parse_args()
    keys = [tuple(k.split('=', 1)) for k in a.keys.split(',') if k]
    end = a.start + a.passes
    run = Run(keys, a.start, end, a.frames, True, a.plant, a.png)
    run.go()
    bad = run.bad
    if not a.no_control and not a.plant:
        ctl = Run(keys, a.start, end, a.frames, False)
        ctl.go()
        allowed = run.allowed()
        for m in sorted(set(run.heads) & set(ctl.heads)):
            x, y = run.heads[m], ctl.heads[m]
            if x == y:
                continue
            diff = [L for c in range(0, len(x), 4096) if x[c:c + 4096] != y[c:c + 4096]
                    for L in range(c, min(c + 4096, len(x))) if x[L] != y[L]]
            diff = [L for L in diff if not any(lo <= L <= hi for lo, hi in allowed)]
            if diff:
                bad.append(f'head {m}: {len(diff)} bytes differ from the control: '
                           + ' '.join(name(L) for L in diff[:16]))
    print(f'frames reading 3DAh or the PIT at {run.dev_reads} heads')
    if not run.drawn:
        bad.append('no frame drawn')
    if bad:
        print('FRAMES FAIL' + (f' (plant {a.plant})' if a.plant else '') + ':\n  '
              + '\n  '.join(bad[:20]))
        return 1
    print(f'FRAMES PASS: heads {a.start + 2}-{end}, {run.drawn} frames drawn ({a.frames + 1} a '
          f'tick): the pixels they wrote at alpha 0 and 1 equal to the ticks\' frames, nothing '
          f'but the frame buffer and VRAM left changed, the heads equal to the control\'s')
    return 0


if __name__ == '__main__':
    sys.exit(main())
