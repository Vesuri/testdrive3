# Adapted from Ultima Underworld tests/host_run.py at be7b027 (manifest/references.tsv), which copied it from Wing Commander 2's.
# Adapted for Test Drive III: one host reference for all milestones (tools/ref_loop.py --host),
# the keys as scan bytes at the reference's IRQ 1 rows (the game's own INT 09h, RT_IRQ1_GUEST),
# the PIT seed reads from ports.csv; no EMS, overlays, mouse, Sound Blaster, saves, seeds,
# speech, keyboard intercept or Amiga captures; the IRQ0 monitor (tests/irq_monitor.py) with this
# game's rules for the footprint proof's runtime rows.
"""Host lockstep (gate 4): the generated program with the runtime on Unicorn 68020
(build/host/td3.elf, `make host`, the sync build) from the TD3.EXE entry to a milestone of
tools/ref_loop.py (question, right, drive), checked against the newest host reference
(tmp/dos/runs/host-*, `tools/ref_loop.py --host`: hardware interrupts taken only at the
translator's poll points, the services with their registers, the 3DAh reads). The data files
are read from the configured tree (tmp/dos/configured/TD3, copied into memory: it stays
untouched). port_copy_bypass and port_frame_cap are written 0 first, so the original
code-wheel question and pacing run as on the reference.

Inputs replayed from the reference:
- hardware interrupts: each irq row ("VV svc=N hits=H") is posted at the poll point of its
  row after the same number of service events (svc and svc_ret rows) and the same number of
  executions of that poll point since the last one (counted at its `_np` continuation);
  one a guest handler takes, the next of the same (svc, poll point, hits) group only after
  that handler's IRET back to the poll point (rt_irq_back);
- keys: one scan byte into rt_key_ring with each IRQ 1 (input.c rt_keyboard_latch hands it
  to the game's INT 09h through port 60h): the script's keys (run.script `key` lines, made and
  broken with no repeat) and the pass-counted keys (key_down/key_up rows) with the typematic
  repeats the reference's IRQ 1 count between key_down and the next key_down shows;
- 3DAh: every read answers the reference's next retrace.csv value, read after the same
  number of service events, and none past the reference's;
- PIT: the seed mix at 0C850 reads 40h (0C857, 0C85B) and 42h (0C85F, 0C863) once each
  (ports.csv counts 1, in code order, DERIVED): plat_pit_count(ch) answers that byte in both
  halves of the count, and no other PIT read is answered;
- the OPL status (388h): the model's value (plat_dsp_status's argument): the reference's
  reads have no order or time (ports.csv); the answers are counted by value, printed with
  the reference's whole-run counts, and each value must be one the reference read;
- the clock: the BIOS tick count at the entry is the arm row's (bios_ticks): the reference is
  armed at the EXEPACK stub with its tick count pinned and the poll gate holds every interrupt
  to the first poll point (its first irq row, at svc=0), where the port's bda[] has the
  free-running reference's count (an IRQ0 during the stub).
Checked:
- the service log: every software INT the guest raises, in order, with the registers at
  entry and at return, against the reference's svc/svc_ret rows (the first difference stops
  the run); CF and ZF at return where the reference service changed them or they agreed at
  entry, IF and DF always;
- at the milestone (the snapshot's label and visit count): the run's service events, IRQ
  rows, key bytes and the 3DAh reads before the snapshot all used; guest registers and
  segments; guest RAM 10000h-9FFFFh (the environment MCB up) against ram.bin, dead stack
  masked: DEAD_STACK bytes below SS:SP at each service call and hardware interrupt (the
  reference's DOSBox-X INT frames, and its IRQ0 handler on the interrupted stack where ours
  runs on the private stack B000:8000; the footprint's proved stack depth 50h fits) until
  anything writes them; the chained mode 13h frame (A0000h, 64000 bytes) against vram.bin
  and the DAC against dac.bin;
- every machine byte (outside the compared RAM, the frame and the private IRQ stack) that
  generated code read holds the reference's value at the milestone;
- every guest access against the IRQ footprint (tests/irq_monitor.py: the handlers inside it,
  main accesses of it from sync rows, IF clear or services, the bounds, the dead-store span,
  the load and entry bounds), the monitor's plants with the others (irq_monitor.SABOTAGE).
REP slices: the reference's rep.csv must be empty (no REP restarted at a slice end), so no
REP replay image is needed (tests/rep_replay.py).
--sabotage runs the unplanted run, which must pass, then the plants (SABOTAGE), each of which
must fail with its own problem. --elf (another image) is a diagnostic. Exit 0 only on HOST RUN PASS (or, with --sabotage, HOST RUN PLANTS CAUGHT).
"""
from __future__ import annotations

import argparse
import csv
import ctypes
import gzip
import json
import struct
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tests"))
import uc as U  # noqa: E402
import host_play  # noqa: E402
import rep_replay  # noqa: E402
import irq_monitor  # noqa: E402
from translator import emit  # noqa: E402

ELF = ROOT / "build/host/td3.elf"
TREE = ROOT / "tmp/dos/configured/TD3"
RUNS = ROOT / "tmp/dos/runs"
POLLS = ROOT / "build/gen/poll-points.csv"
FOOTPRINT = ROOT / "build/gen/irq-footprint.csv"
STACK_TOP = host_play.STACK_TOP
GUEST_BYTES = host_play.GUEST_BYTES
TOP = host_play.TOP                 # guest linear L at TOP - L (reversed); the state block
                                    # at TOP + 1 (G_DS +1, G_SS +3, G_ES +5)
# tools/ref_loop.py MILESTONES (name, image offset, visits after the previous)
MILESTONES = [("question", 0x00176, 1), ("right", 0x00187, 1), ("drive", 0x0794A, 90)]
COMPARE = [(0x10000, 0xA0000)]      # from the environment MCB (port_config.h RT_ENV_SEG - 1)
FRAME = (0xA0000, 0xB0000)
FRAME_BYTES = 320 * 200
IRQ_SS, IRQ_SP = 0xB000, 0x8000     # port_config.h RT_IRQ_SS, RT_IRQ_SP
IRQ_STACK = (IRQ_SS * 16 + IRQ_SP - 0x200, IRQ_SS * 16 + IRQ_SP)
REGS = ("ax", "cx", "dx", "bx", "sp", "bp", "si", "di")
DEAD_STACK = 0x60
SCAN = dict(host_play.SCAN)
GREY = host_play.GREY
PIT_SITES = {0: (0x0C857, 0x0C85B), 2: (0x0C85F, 0x0C863)}   # the seed mix at 0C850

# name: (what, the text its problem must hold, the first milestone it acts by)
SABOTAGE = {
    "read": ("first byte of each guest file read (not the runtime's EXE load) flipped", "", "question"),
    "ax": ("AX of the tenth service result off by one", "service #19 ", "question"),
    "psp": ("one PSP byte (FCB 1, 104B:005D) changed at the guest entry", "ram 1050D", "question"),
    "retrace": ("the first 3DAh read past the 100,000th that starts a vertical retrace (bit 3) answered without it", "", "question"),
    "irq-late": ("the fifth reference IRQ0 posted one poll-point visit late", "", "question"),
    "dac": ("one DAC gun (entry 100, red) changed at the milestone", "DAC:", "question"),
    "frame": ("one frame byte (A0000h+7D00h) changed at the milestone", "frame:", "question"),
    "machine": ("the BIOS data area's CRTC base (0463h, read by the guest) changed at the milestone",
                "machine byte 00463", "question"),
    "opl": ("the OPL status answered with an OPL2's low bits (06h), the runtime's old fixed value", "OPL status", "question"),
    "pit": ("the first PIT read answered with its low bit flipped", "", "right"),
    "key": ("the second Enter's make sent as Space", "", "right"),
    "bypass": ("port_copy_bypass left 1: the code-wheel question skipped", "", "right"),
}
# the IRQ monitor's plants (tests/irq_monitor.py), each caught by its own problem text
for _name, _what in irq_monitor.SABOTAGE.items():
    SABOTAGE[_name] = (_what, irq_monitor.CATCH[_name], irq_monitor.FIRST.get(_name, "question"))


def events(trace: Path):
    return gzip.open(trace / "events.csv.gz", "rt")


def fnv(data: bytes) -> int:
    h = 0xCBF29CE484222325
    for b in data:
        h = ((h ^ b) * 0x100000001B3) & 0xFFFFFFFFFFFFFFFF
    return h


def host_reference() -> Path:
    runs = sorted(p for p in RUNS.glob("host-*") if (p / "trace/summary.txt").is_file())
    if not runs:
        raise SystemExit("no host reference: python3 tools/ref_loop.py --host")
    return runs[-1]


class Reference:
    """The host reference run: services, interrupts, keys and snapshots in events.csv.gz,
    the 3DAh runs, the PIT reads, the milestone snapshots."""

    def __init__(self, run: Path):
        self.run, self.trace = run, run / "trace"
        self.services: list[tuple[str, dict]] = []
        self.irqs: list[tuple[int, str, int, int]] = []    # (svc events, label, hits, vector)
        self.snaps: dict[str, tuple[int, int]] = {}         # name -> (svc events, irqs) before it
        downs, n = [], 0                                    # key_down: [name, held, after, up]
        pre = 0                                             # IRQ 1 before the first key_down
        with events(self.trace) as f:
            for r in csv.DictReader(f):
                kind = r["kind"]
                if kind in ("svc", "svc_ret"):
                    vec, *kv = r["detail"].split()
                    regs = {k: int(v, 16) for k, v in (x.split("=") for x in kv)}
                    regs["vector"] = int(vec, 16)
                    regs["site"] = (r["module"], int(r["offset"], 16))
                    self.services.append((kind, regs))
                    n += 1
                elif kind == "irq":
                    vec, svc, hits = r["detail"].split()[:3]
                    if int(svc[4:]) != n or r["module"] == "-":
                        raise SystemExit(f"reference irq row not at a poll point after {n} services: {r}")
                    self.irqs.append((n, emit.label(r["module"], int(r["offset"], 16)),
                                      int(hits[5:]), int(vec, 16)))
                    if int(vec, 16) == 9:
                        if not downs:
                            pre += 1
                        else:
                            downs[-1][2 if downs[-1][3] else 1] += 1
                elif kind == "key_down":
                    downs.append([r["detail"].split()[0], 0, 0, False])
                elif kind == "key_up":
                    downs[-1][3] = True
                elif kind == "arm":
                    arm = dict(kv.split("=") for kv in r["detail"].split())
                    self.bios_ticks = int(arm["bios_ticks"], 16)
                elif kind == "snapshot":
                    self.snaps[r["detail"]] = (n, len(self.irqs))
        self.keys = self.key_bytes(pre, downs)
        summary = dict(kv.split("=", 1) for kv in (self.trace / "summary.txt").read_text().split())
        self.polls = int(summary.get("polls", "0"), 16)
        self.retrace = []
        with (self.trace / "retrace.csv").open() as f:
            for r in csv.DictReader(f):
                self.retrace.append((int(r["service"]), int(r["value"]), int(r["repeat"])))
        self.pit, self.opl = self.port_reads()
        self.rep = rep_replay.read(self.trace)

    def key_bytes(self, pre: int, downs: list) -> list[int]:
        """The scan bytes of the reference's IRQ 1s, in order: the script's keys (each one
        make and one break), then each pass-counted key's makes, typematic repeats and breaks
        (its IRQ 1s up to the next key_down; the last key's may be cut by the trace's end)."""
        script = []
        for line in (self.run / "run.script").read_text().splitlines():
            if line.startswith("key "):
                script += line.split()[1:]
        out = []
        for k in script:
            make = ([0xE0] if k in GREY else []) + [SCAN[k]]
            out += make + [b | 0x80 if b != 0xE0 else b for b in make]
        if len(out) != pre:
            raise SystemExit(f"reference: {pre} IRQ 1s before the first key_down, the script's "
                             f"keys {script} make {len(out)} scan bytes")
        for i, (k, held, after, up) in enumerate(downs):
            make = ([0xE0] if k in GREY else []) + [SCAN[k]]
            brk = [b | 0x80 if b != 0xE0 else b for b in make]
            total = held + after
            last = i == len(downs) - 1
            if up and not last or up and total >= 2 * len(make):
                reps, rest = divmod(total - 2 * len(make), len(make))
                if reps < 0 or rest or after > len(brk) + len(make) - 1:
                    raise SystemExit(f"reference key {i} {k}: {held} IRQ 1s held, {after} after: "
                                     f"not makes, repeats and breaks")
                out += make + make * reps + brk
            else:                       # cut by the trace's end: makes and repeats only
                out += (make * (total // len(make) + 1))[:total]
        return out

    def port_reads(self):
        pit = {0: [], 2: []}
        opl = {}
        with (self.trace / "ports.csv").open() as f:
            for r in csv.DictReader(f):
                if r["direction"] != "in":
                    continue
                port, value, count = int(r["port"], 16), int(r["value"], 16), int(r["count"])
                if port in (0x40, 0x41, 0x42):
                    if r["source_module"] != "TD3.EXE" or count != 1 or port == 0x41:
                        raise SystemExit(f"reference PIT read not the seed mix's: {r}")
                    pit[port - 0x40].append((int(r["source_offset"], 16), value))
                elif port == 0x388:
                    opl[value] = opl.get(value, 0) + count
        for ch, sites in PIT_SITES.items():
            pit[ch].sort()
            if tuple(s for s, _ in pit[ch]) != sites:
                raise SystemExit(f"reference PIT channel {ch} reads at {pit[ch]}, not {sites}")
            pit[ch] = [v for _, v in pit[ch]]
        return pit, opl


class Watch(ctypes.Structure):
    """tools/memwatch.c struct watch."""
    _fields_ = [("top", ctypes.c_uint64), ("size", ctypes.c_uint64),
                ("mon", ctypes.c_void_p), ("machine", ctypes.c_void_p), ("dead", ctypes.c_void_p),
                ("read_cb", ctypes.c_void_p), ("write_cb", ctypes.c_void_p),
                ("all", ctypes.c_int64), ("rbits", ctypes.c_int64), ("wbits", ctypes.c_int64),
                ("seen", ctypes.c_int64 * 2), ("passed", ctypes.c_int64 * 2),
                ("svc", ctypes.c_int64), ("svc_hits", ctypes.c_int64 * 2)]


def watch_lib():
    import os
    import subprocess
    src, lib = ROOT / "tools/memwatch.c", ROOT / "build/host/memwatch.dylib"
    if not lib.exists() or lib.stat().st_mtime < src.stat().st_mtime:
        lib.parent.mkdir(parents=True, exist_ok=True)
        tmp = lib.with_suffix(f".{os.getpid()}")
        subprocess.run(["cc", "-O2", "-Wall", "-Werror", "-shared", "-fPIC", "-o", str(tmp), str(src)],
                       check=True)
        tmp.replace(lib)
    return ctypes.CDLL(str(lib))


def hook_native(e, kind: int, fn: int, user: int, begin: int, end: int) -> None:
    hh = ctypes.c_size_t()
    U.check(U.uc.uc_hook_add(e.h, ctypes.byref(hh), kind, ctypes.c_void_p(fn), ctypes.c_void_p(user),
                             ctypes.c_uint64(begin), ctypes.c_uint64(end)), "uc_hook_add")


def machine_ranges() -> list[tuple[int, int]]:
    """Guest memory outside COMPARE, the frame and the private IRQ stack."""
    out, at = [], 0
    for lo, hi in sorted(COMPARE + [FRAME, IRQ_STACK]):
        out.append((at, lo))
        at = hi
    return [(lo, hi) for lo, hi in out + [(at, GUEST_BYTES)] if lo < hi]


def stack_depth() -> int:
    """The handlers' proved stack depth below the frame (the footprint's stack row)."""
    for r in csv.DictReader(FOOTPRINT.open()):
        if r["kind"] == "stack":
            return -int(r["first"], 16)
    raise SystemExit(f"{FOOTPRINT}: no stack row")


def relocated(g: dict) -> tuple[dict, list[str]]:
    """A service inside IRQ0's handler: ours runs on the private stack IRQ_SS:IRQ_SP, the
    reference on the interrupted SS:SP; SP (and BP while it points into the private stack)
    stand for their offsets below IRQ_SP applied to the interrupted SP."""
    if "irq" not in g:
        return g, []
    if g["ss"] != IRQ_SS:
        return g, [f"ss={g['ss']:04x} in IRQ0's handler, not the private stack {IRQ_SS:04x}"]
    ss, sp = g["irq"]
    r = dict(g, ss=ss, sp=(g["sp"] - IRQ_SP + sp) & 0xFFFF)
    if g["sp"] <= g["bp"] <= IRQ_SP:
        r["bp"] = (g["bp"] - IRQ_SP + sp) & 0xFFFF
    return r, []


class ServiceCheck:
    """One service event at a time against the reference's. CF/ZF: services read no flags,
    so the state block may hold dead ones at entry; at return they are checked where the
    reference service changed them or where they agreed at entry."""

    KEYS = REGS + ("es", "ss", "ds", "vector")

    def __init__(self):
        self.entry: list = []

    def add(self, k: int, got, want) -> str | None:
        (gk, g), (wk, w) = got, want
        g, diff = relocated(g)
        for n in self.KEYS:
            if g[n] != w[n]:
                diff.append(f"{n}={g[n]:04x}/{w[n]:04x}")
        flags = w["flags"]
        if gk == "svc":
            self.entry.append((g, w))
        else:
            ge, we = self.entry.pop() if self.entry else (g, w)
        for n, bit in (("cf", 0x1), ("zf", 0x40), ("if", 0x200), ("df", 0x400)):
            ref = int(bool(flags & bit))
            if n in ("cf", "zf"):
                if gk == "svc":
                    continue
                if int(bool(we["flags"] & bit)) == ref and ge[n] != ref:
                    continue
            if g[n] != ref:
                diff.append(f"{n}={g[n]}/{ref}")
        if gk != wk or diff:
            return f"service #{k} {wk} int {w['vector']:02x} ax={w['ax']:04x} at " \
                   f"{w['site'][0]}+{w['site'][1]:05X}: {' '.join(diff) or gk}"
        return None


class Host(host_play.Host):
    def __init__(self, ref: Reference, sabotage: str | None = None, elf: Path = ELF):
        super().__init__(elf, TREE, 0)
        self.ref, self.sabotage = ref, sabotage
        e, s = self.e, self.syms
        e.write(s["port_copy_bypass"], b"\1" if sabotage == "bypass" else b"\0")
        e.write(s["port_frame_cap"], b"\0")     # make frame-cap checks the cap itself
        e.write(s["rt_present_due"], b"\1")     # a vertical blank is always due
        self.services: list[tuple[str, dict]] = []
        self.check = ServiceCheck()
        self.bad: str | None = None             # the first problem: stops the run
        self.stalled: str | None = None
        self.halted = False
        self.retrace_i = self.retrace_used = 0
        self.planted = False
        self.pit_used = {0: 0, 2: 0}
        self.opl_answers: dict[int, int] = {}
        self.keys = list(ref.keys)
        if sabotage == "key":
            self.keys[2] = SCAN["space"]
        self.keys_sent = 0

        @U.CODE_CB
        def stub(h, addr, size, user):
            n = self.stubs.get(addr)
            if n:
                self.platform(n)

        e.hook_range(U.HOOK_CODE, stub, s["host_stubs"], s["host_stubs_end"])
        self.hooks = [stub]

        # a service: rt_int's entry (d6 = vector), its return when the glue's rts goes
        # back to the address after the generated jsr rt_int
        self.pending: list[int] = []
        self.pending_vec: list[int] = []
        self.in_service = False
        self.irq_stack: list[tuple[int, int]] = []

        @U.CODE_CB
        def int_entry(h, addr, size, user):
            d6 = self.r("d6")
            regs = self.guest_regs(d6 & 0xFF)
            if self.irq_stack:
                regs["irq"] = self.irq_stack[-1]
            self.log_service(("svc", regs))
            self.in_service = True
            self.watch.svc = 1
            top = regs["ss"] * 16 + regs["sp"]
            self.masked.update(range(top - DEAD_STACK, top))
            self.pending.append(self.u32(self.r("a7")))
            self.pending_vec.append(d6 & 0xFF)

        @U.CODE_CB
        def ret_hit(h, addr, size, user):
            if self.pending and self.u32(self.r("a7")) == self.pending[-1]:
                self.pending.pop()
                if self.sabotage == "ax" and len(self.services) == 19:
                    self.e.reg_write(U.M68K["d0"], (self.r("d0") + 1) & 0xFFFF)
                regs = self.guest_regs(self.pending_vec.pop())
                if self.irq_stack:
                    regs["irq"] = self.irq_stack[-1]
                self.log_service(("svc_ret", regs))
                self.in_service = bool(self.pending)
                self.watch.svc = int(self.in_service)

        e.hook_range(U.HOOK_CODE, int_entry, s["rt_int"], s["rt_int"])
        for n in ("rt_exit", "rt_exit_guest"):
            e.hook_range(U.HOOK_CODE, ret_hit, s[n], s[n])
        self.hooks += [int_entry, ret_hit]

        # IRQ0's guest handler runs on the private stack (rt_irq_async): the interrupted
        # SS:SP for relocated()
        @U.CODE_CB
        def irq_async(h, addr, size, user):
            g = self.guest_regs(0)
            self.irq_stack.append((g["ss"], g["sp"]))

        @U.CODE_CB
        def irq_async_back(h, addr, size, user):
            self.irq_stack.pop()

        e.hook_range(U.HOOK_CODE, irq_async, s["rt_irq_async"], s["rt_irq_async"])
        e.hook_range(U.HOOK_CODE, irq_async_back, s["rt_irq_async_back"], s["rt_irq_async_back"])
        self.hooks += [irq_async, irq_async_back]

        # a hardware interrupt: the reference's frame and handlers use the interrupted
        # stack down to the footprint's depth below the frame; ours (IRQ0) run on the
        # private stack, or (BIOS) in C
        irq_dead = max(DEAD_STACK, stack_depth() + 6)

        @U.CODE_CB
        def irq_entry(h, addr, size, user):
            g = self.guest_regs(0)
            top = g["ss"] * 16 + g["sp"]
            self.masked.update(range(top - irq_dead, top))

        e.hook_range(U.HOOK_CODE, irq_entry, s["rt_irq"], s["rt_irq"])
        self.hooks.append(irq_entry)

        # the memory watch (tools/memwatch.c) from the guest entry on
        self.machine = bytearray(GUEST_BYTES)
        for lo, hi in machine_ranges():
            self.machine[lo:hi] = b"\1" * (hi - lo)
        self.dead = bytearray(GUEST_BYTES)
        self.masked = DeadMask(self.dead)
        self.machine_reads: dict[int, tuple[int, int]] = {}
        t = [v for k, v in s.items() if k.startswith("T_")]
        self.code = (min(t), s["load_segment"])

        # every guest access against the IRQ0 footprint (tests/irq_monitor.py): a delivery at
        # deliver_guest, its return at rt_irq_async_back (IRQ0) or rt_irq_back (INT 09h)
        self.irq = irq_monitor.Monitor(self, GUEST_BYTES, sabotage=sabotage)

        @U.CODE_CB
        def irq_deliver(h, addr, size, user):
            self.irq.deliver()

        @U.CODE_CB
        def irq_back(h, addr, size, user):
            self.irq.returned()

        e.hook_range(U.HOOK_CODE, irq_deliver, s["deliver_guest"], s["deliver_guest"])
        for n in ("rt_irq_async_back", "rt_irq_back"):
            e.hook_range(U.HOOK_CODE, irq_back, s[n], s[n])
        self.hooks += [irq_deliver, irq_back]
        self.lib = watch_lib()
        w = self.watch = Watch()
        self.bufs = [(ctypes.c_char * len(b)).from_buffer(b) for b in (self.machine, self.dead)]
        w.top, w.size = TOP, GUEST_BYTES
        w.machine, w.dead = (ctypes.addressof(b) for b in self.bufs)
        w.rbits, w.wbits = irq_monitor.WRITTEN, irq_monitor.ACCESSED | irq_monitor.BUFFER
        machine = self.machine
        dead = self.dead

        @U.MEM_CB
        def read(h, kind, addr, size, value, user):
            lin = TOP - addr - size + 1
            self.irq.read(lin, size)
            if not self.in_service and self.code[0] <= self.r("pc") < self.code[1]:
                for b in range(lin, lin + size):
                    if machine[b] and b not in self.machine_reads:
                        self.machine_reads[b] = (self.r("pc"), len(self.services))
            return True

        @U.MEM_CB
        def write(h, kind, addr, size, value, user):
            lin = TOP - addr - size + 1
            self.irq.write(lin, size, value & ((1 << 8 * size) - 1))
            if dead[lin] or dead[lin + size - 1] or size == 4 and (dead[lin + 1] or dead[lin + 2]):
                self.masked.difference_update(range(lin, lin + size))
            return True

        self.watching = False

        @U.CODE_CB
        def guest_start(h, addr, size, user):
            if self.watching:
                return
            self.watching = True
            if self.sabotage == "psp":
                a = TOP - (0x104B0 + 0x5D)
                self.e.write(a, bytes([self.mem(a, 1)[0] ^ 0x20]))
            # the host reference's clock at the entry: armed at the EXEPACK stub with the
            # BIOS tick count pinned (arm row bios_ticks) and every interrupt held by the
            # poll gate to the first poll point (the irq row at svc=0), so the entry's
            # count is the arm's, where the port's bda[] has the free-running reference's
            # (an IRQ0 during the stub)
            self.e.write(TOP - 0x46F, struct.pack("<I", self.ref.bios_ticks)[::-1])
            w.read_cb = ctypes.cast(read, ctypes.c_void_p).value
            w.write_cb = ctypes.cast(write, ctypes.c_void_p).value
            p = ctypes.addressof(w)
            hook_native(self.e, U.HOOK_MEM_WRITE, ctypes.cast(self.lib.watch_write, ctypes.c_void_p).value,
                        p, TOP - GUEST_BYTES + 1, TOP)
            hook_native(self.e, U.HOOK_MEM_READ, ctypes.cast(self.lib.watch_read, ctypes.c_void_p).value,
                        p, TOP - GUEST_BYTES + 1, TOP)

        e.hook_range(U.HOOK_CODE, guest_start, s["rt_run_guest"], s["rt_run_guest"])
        self.hooks += [read, write, guest_start]

    # -- helpers ------------------------------------------------------------------------
    def watch_mask(self, mask: bytearray) -> None:
        """The IRQ monitor's mask (its layout), read by memwatch.c."""
        self.watch_mon = (ctypes.c_char * len(mask)).from_buffer(mask)
        self.watch.mon = ctypes.addressof(self.watch_mon)

    def watch_handler(self, inside: bool) -> None:
        """A delivered handler runs (every access to Python) or returned."""
        self.watch.all = int(inside)

    def u32(self, a: int) -> int:
        return struct.unpack(">I", self.mem(a, 4))[0]

    def state(self, off: int, n: int) -> int:
        return int.from_bytes(self.mem(TOP + off, n), "big")

    def gmem(self, a: int, n: int) -> bytes:
        return self.guest(a, n)

    def guest_regs(self, vector: int) -> dict:
        regs = {n: self.r(r) & 0xFFFF for n, r in zip(REGS, ("d0", "d1", "d2", "d3", "d4", "d5", "a4", "a5"))}
        regs["sp"] ^= 0x7FFF    # mirrored (translator lower.py MIRROR)
        regs["bp"] ^= 0x7FFF
        regs.update(es=self.state(5, 2), ss=self.state(3, 2), ds=self.state(1, 2))
        ccr = self.state(16, 1)
        regs["cf"], regs["zf"] = ccr & 1, ccr >> 2 & 1
        regs["df"], regs["if"] = int(self.state(12, 1) != 0), int(self.state(11, 1) != 0)
        regs["vector"] = vector
        return regs

    def where(self, pc: int | None = None) -> str:
        pc = self.r("pc") if pc is None else pc
        if not hasattr(self, "sym_sorted"):
            self.sym_sorted = sorted((a, n) for n, a in self.syms.items() if not n.startswith("."))
        best = None
        for a, n in self.sym_sorted:
            if a > pc:
                break
            best = (a, n)
        return f"{best[1]}+{pc - best[0]:x}" if best else f"{pc:x}"

    def stop_early(self, why: str) -> None:
        if self.bad is None:
            self.bad = why
        self.halted = True
        self.e.stop()

    def log_service(self, item) -> None:
        self.services.append(item)
        k = len(self.services) - 1
        if self.bad:
            return
        want = self.ref.services
        if k >= len(want):
            self.stop_early(f"service event #{k} past the reference's {len(want)}")
            return
        bad = self.check.add(k, item, want[k])
        if bad:
            self.stop_early(bad)

    # -- platform -----------------------------------------------------------------------
    def platform(self, n: str) -> None:
        sp = self.r("a7")
        a = struct.unpack(">IIII", self.mem(sp + 4, 16))
        if n == "plat_vga_status":
            res = self.vga_status()
        elif n == "plat_pit_count":
            res = self.pit_count(a[0])
        elif n == "plat_dsp_status":
            if a[0] != 0x388:
                self.stop_early(f"status read of port {a[0]:X}h: no such device in this port")
            res = a[1] | 0x06 if self.sabotage == "opl" else a[1]
            self.opl_answers[res] = self.opl_answers.get(res, 0) + 1
        elif n == "plat_read":
            data = self.files[a[0]].read(a[2])
            if self.sabotage == "read" and data and self.watching:   # the guest's reads
                data = bytes([data[0] ^ 0xFF]) + data[1:]
            self.e.write(a[1], data)
            res = len(data)
        elif n == "plat_present":
            self.presents += 1
            self.e.write(self.syms["rt_present_due"], b"\1")
            res = 0
        elif n == "plat_palette":
            res = 0
        elif n == "plat_timer_rate":
            self.divisor = a[0]
            res = 0
        elif n in ("plat_log", "plat_exit"):
            super().platform(n)
            if n == "plat_exit":
                self.halted = True
            return
        else:
            super().platform(n)
            if self.stop_why:
                self.stop_early(self.stop_why)
            return
        self.e.reg_write(U.M68K["d0"], res & 0xFFFFFFFF)

    def vga_status(self) -> int:
        """The reference's next 3DAh value, read after the same number of service events."""
        n = len(self.services)
        rt = self.ref.retrace
        while self.retrace_i < len(rt) and self.retrace_used == rt[self.retrace_i][2]:
            self.retrace_i, self.retrace_used = self.retrace_i + 1, 0
        if self.retrace_i == len(rt):
            self.stop_early(f"VGA status read after the reference's last (service events {n})")
            return 0
        svc, value, _ = rt[self.retrace_i]
        if svc != n:
            self.stop_early(f"VGA status read #{self.retrace_reads()} at service event {n}, "
                            f"the reference's at {svc}")
        self.retrace_used += 1
        if self.sabotage == "retrace" and not self.planted and self.retrace_used == 1 \
                and value & 8 and self.retrace_reads() > 100000:
            self.planted = True
            value &= ~8
        return value

    def retrace_reads(self) -> int:
        return sum(r[2] for r in self.ref.retrace[:self.retrace_i]) + self.retrace_used

    def pit_count(self, ch: int) -> int:
        reads = self.ref.pit.get(ch, [])
        k = self.pit_used.get(ch, 0)
        if k >= len(reads):
            self.stop_early(f"PIT channel {ch} read #{k}: the reference read it {len(reads)} times")
            return 0
        self.pit_used[ch] = k + 1
        v = reads[k]
        if self.sabotage == "pit" and ch == 0 and k == 0:
            v ^= 1
        return v * 0x101

    # -- interrupts and keys ------------------------------------------------------------
    def post(self, vector: int) -> None:
        if vector == 9:
            if self.keys_sent >= len(self.keys):
                self.stop_early(f"reference IRQ 1 #{self.keys_sent} with no scan byte")
                return
            s = self.syms
            tail = self.mem(s["rt_key_tail"], 1)[0]
            if (tail - self.mem(s["key_head"], 1)[0]) & 0xFF >= 16:
                self.stop_early("key ring full at an IRQ 1")
                return
            self.e.write(s["rt_key_ring"] + 2 * (tail % 16), struct.pack(">H", self.keys[self.keys_sent]))
            self.e.write(s["rt_key_tail"], bytes([(tail + 1) & 0xFF]))
            self.keys_sent += 1
        super().post(vector)

    def run(self, steps: list[tuple[str, int]], stall: int) -> None:
        """Run to the last step (label, visits after the previous step), replaying the
        reference's hardware interrupts."""
        irqs = list(self.ref.irqs)
        if self.sabotage == "irq-late":
            k = [i for i, r in enumerate(irqs) if r[3] == 8][4]
            irqs[k] = irqs[k][:2] + (irqs[k][2] + 1,) + irqs[k][3:]
        self.irqs = irqs
        self.step, self.hits, self.stopped_at = 0, 0, None
        self.irq_i, self.visit_n, self.visits, self.groups = 0, None, {}, {}
        s = self.syms
        at = {lab: {s[lab]} for lab in {lab for lab, _ in steps} | {r[1] for r in irqs}}
        canon = {a: lab for lab, addrs in at.items() for a in addrs}

        @U.CODE_CB
        def hit(h, addr, size, user):
            if self.step == len(steps):
                return
            lab, n = steps[self.step]
            if addr not in at[lab]:
                return
            self.hits += 1
            if self.hits < n:
                return
            self.step, self.hits = self.step + 1, 0
            if self.step == len(steps):
                self.stopped_at = lab
                self.halted = True
                self.e.stop()

        def fail(e):
            self.stop_early(f"interrupt replay: {e!r}")

        @U.CODE_CB
        def poll(h, addr, size, user):
            try:
                replay(addr)
            except Exception as e:  # ctypes drops exceptions raised in hooks
                fail(e)

        def interval():
            n = len(self.services)
            if n != self.visit_n:  # executions of each poll point since the service event
                self.visit_n, self.visits = n, {}
            return n

        def replay(addr):
            if self.irq_i == len(self.irqs):
                return
            n = interval()
            here = canon[addr]
            svc, lab, hits, _ = self.irqs[self.irq_i]
            if n > svc:
                self.stop_early(f"reference irq #{self.irq_i} at {lab} svc={svc} hits={hits} "
                                f"not reached (service events {n})")
                return
            if n != svc or here != lab or self.visits.get(here, 0) != hits:
                return
            post_group(self.r("a7"))

        def post_group(a7):
            """Post the next interrupt of the reference's (svc, label, hits) group; for the
            BIOS's handlers (instant) the whole group. One the guest handles: the reference
            took the next of its group only after the IRET back to the same poll point."""
            key = self.irqs[self.irq_i][:3]
            while self.irq_i < len(self.irqs) and self.irqs[self.irq_i][:3] == key:
                vector = self.irqs[self.irq_i][3]
                guest = self.guest_vector(vector)
                self.post(vector)
                self.irq_i += 1
                if guest:
                    self.groups[a7 - 12] = key  # a7 at rt_irq_back: jsr rt_irq, movem d6-d7
                    return

        @U.CODE_CB
        def back(h, addr, size, user):
            try:
                stack = self.r("a7")
                key = self.groups.pop(stack, None)
                if key and self.irq_i < len(self.irqs):
                    n = interval()
                    if self.irqs[self.irq_i][:3] == (n, key[1], self.visits.get(key[1], 0)):
                        post_group(stack + 12)
            except Exception as e:
                fail(e)

        continuations = {}
        for lab in {r[1] for r in irqs}:
            if lab + "_np" not in s:
                raise SystemExit(f"no poll continuation {lab}_np in the image: a reference "
                                 f"irq row at a label that is no poll point")
            continuations[s[lab + "_np"]] = lab

        @U.CODE_CB
        def executed(h, addr, size, user):
            interval()
            here = continuations[addr]
            self.visits[here] = self.visits.get(here, 0) + 1

        for a in continuations:
            self.e.hook_range(U.HOOK_CODE, executed, a, a)
        for a in {a for lab, _ in steps for a in at[lab]}:
            self.e.hook_range(U.HOOK_CODE, hit, a, a)
        for a in {a for r in irqs for a in at[r[1]]}:
            self.e.hook_range(U.HOOK_CODE, poll, a, a)
        self.e.hook_range(U.HOOK_CODE, back, s["rt_irq_back"], s["rt_irq_back"])
        self.hooks += [hit, poll, back, executed]
        self.e.reg_write(U.M68K["sr"], 0x2700)
        self.e.reg_write(U.M68K["a7"], STACK_TOP)

        done = threading.Event()

        def watchdog():     # a stall: no service event and no replayed interrupt
            last, since = None, time.monotonic()
            while not done.wait(1.0):
                now = (len(self.services), self.irq_i)
                if now != last:
                    last, since = now, time.monotonic()
                elif time.monotonic() - since > stall:
                    self.stalled = f"stalled: no service event or replayed interrupt for {stall} s " \
                                   f"(service events {now[0]}, interrupts replayed {now[1]})"
                    self.e.stop()
                    return

        guard = threading.Thread(target=watchdog, daemon=True)
        guard.start()
        try:
            self.err = self.e.start(self.entry, 0xFFFFFFFF)
        finally:
            done.set()
            guard.join()
        if self.stalled:
            self.stalled += f" at {self.where()}"

    def guest_vector(self, vector: int) -> bool:
        """machine.c guest_vector: the IVT entry points into the program's memory."""
        off, seg = struct.unpack("<HH", self.guest(vector * 4, 4))
        psp = int.from_bytes(self.mem(self.syms["load_segment"], 4), "big") - 0x10
        top = int.from_bytes(self.guest(psp * 16 + 2, 2), "little")
        return psp * 16 <= seg * 16 + off < top * 16


class DeadMask(set):
    """The masked dead-stack bytes, mirrored into a byte per guest byte that memwatch.c reads."""

    def __init__(self, arr: bytearray):
        super().__init__()
        self.arr = arr

    def update(self, *spans):
        for span in spans:
            span = [a for a in span if 0 <= a < len(self.arr)]
            super().update(span)
            for a in span:
                self.arr[a] = 1

    def difference_update(self, *spans):
        for span in spans:
            span = list(span)
            super().difference_update(span)
            for a in span:
                if 0 <= a < len(self.arr):
                    self.arr[a] = 0


def locate(rows, a: int) -> str:
    for first, last, mod, off in rows:
        if first * 16 <= a < (last + 1) * 16:
            return f"{mod}+{a - first * 16 + off:05X}"
    return "-"


def compare_ram(ram: bytes, ref: bytes, snap: Path, masked: set[int]) -> list[str]:
    rows = [(int(r["first_para"], 16), int(r["last_para"], 16), r["module"], int(r["module_offset"], 16))
            for r in csv.DictReader((snap / "residency.csv").open())]
    bad, total = [], 0
    for lo, hi in COMPARE:
        k = lo
        while k < hi:
            if ram[k] == ref[k] or k in masked:
                k += 1
                continue
            j = k     # a run of differing unmasked bytes (one equal byte bridged)
            while j < hi and j not in masked and (ram[j] != ref[j] or j + 1 < hi and ram[j + 1] != ref[j + 1]
                                                  and j + 1 not in masked):
                j += 1
            total += j - k
            if len(bad) < 40:
                bad.append(f"ram {k:05X}..{j:05X} ({locate(rows, k)}): ours {ram[k:min(j, k + 12)].hex()} "
                           f"ref {ref[k:min(j, k + 12)].hex()}")
            k = j
    if total:
        bad.append(f"{total} bytes differ")
    return bad


def compare_frame(frame: bytes, dac: bytes, snap: Path) -> list[str]:
    vram = (snap / "vram.bin").read_bytes()
    want = bytes(vram[((a & ~3) << 2) | (a & 3)] for a in range(FRAME_BYTES))
    out = []
    diff = [a for a in range(FRAME_BYTES) if frame[a] != want[a]]
    if diff:
        a = diff[0]
        out.append(f"frame: {len(diff)} bytes differ, first A0000h+{a:04X} (x={a % 320} y={a // 320}): "
                   f"ours {frame[a]:02x} reference {want[a]:02x}")
    ref_dac = (snap / "dac.bin").read_bytes()
    diff = [k for k in range(768) if dac[k] != ref_dac[k]]
    if diff:
        k = diff[0]
        out.append(f"DAC: {len(diff)} components differ, first entry {k // 3} gun {k % 3}: ours {dac[k]:02x} "
                   f"reference {ref_dac[k]:02x}")
    return out


def check(milestone: str, sabotage: str | None = None, stall: int = 120,
          elf: Path = ELF, collect_sync: bool = False) -> list[str]:
    run = host_reference()
    print(f"host reference: {run.relative_to(ROOT)}")
    ref = Reference(run)
    problems = []
    if ref.polls != fnv(POLLS.read_bytes()):
        problems.append("reference recorded with other poll points: rerun tools/ref_loop.py --host")
    if ref.rep:
        problems.append(f"reference rep.csv has {len(ref.rep)} REP slices: the REP replay image "
                        f"(tests/rep_replay.py) is not adapted for this port")
    if (ref.trace / "dsp-status.csv").read_text().strip().count("\n"):
        problems.append("reference dsp-status.csv has rows: their replay is not adapted for this port")
    if problems:
        return problems
    k = [m for m, *_ in MILESTONES].index(milestone)
    steps = [(emit.label("TD3.EXE", off), n) for _, off, n in MILESTONES[:k + 1]]
    if milestone not in ref.snaps:
        return [f"reference has no snapshot {milestone}"]
    n_svc, n_irq = ref.snaps[milestone]
    if elf != ELF:
        print(f"host image: {elf}")
    h = Host(ref, sabotage, elf)
    if collect_sync:    # a diagnostic: the irq-sync.csv rows the run's main accesses need
        h.irq.collect = True
        problems.append("diagnostic only: --collect-sync")
    t0, c0 = time.monotonic(), time.process_time()
    h.run(steps, stall)
    print(f"host run: {time.monotonic() - t0:.0f} s wall, {time.process_time() - c0:.0f} s CPU")
    w = h.watch
    print(f"memory watch: {w.seen[0]} reads, {w.seen[1]} writes; {w.passed[0]} and {w.passed[1]} "
          f"passed to the Python hooks; services' {w.svc_hits[0]} reads and {w.svc_hits[1]} writes "
          f"of the IRQ footprint counted")
    label = steps[-1][0]
    if h.err:
        problems.append(f"unicorn error {U.uc.uc_strerror(h.err).decode()} at {h.where()}")
    if h.stalled:
        problems.append(h.stalled)
    if h.bad:
        problems.append(f"stopped: {h.bad} (at {h.where()})")
    if h.stop_why:
        problems.append(h.stop_why)
    problems += h.irq.finish(ROOT / "tmp/test" / f"irq-monitor-{milestone}{'-' + sabotage if sabotage else ''}.json")
    print(f"services: {len(h.services)} run, {n_svc} in the reference before {milestone}")
    print(f"hardware interrupts: {h.irq_i} replayed, {n_irq} in the reference before {milestone}")
    print(f"key bytes: {h.keys_sent} sent, {len(h.keys)} in the reference")
    print(f"VGA status reads: {h.retrace_reads()}; PIT reads {h.pit_used}")
    print(f"OPL status answers (model value: reads) {sorted(h.opl_answers.items())}; the reference's "
          f"whole run (value: reads) {sorted(ref.opl.items())}")
    print(f"frame presents: {h.presents}")
    stray = sorted(set(h.opl_answers) - set(ref.opl))
    if stray:
        problems.append(f"OPL status answered {' '.join(f'{v:02x}' for v in stray)}h, values the reference "
                        f"never read ({' '.join(f'{v:02x}' for v in sorted(ref.opl))}h)")
    if h.stopped_at != label:
        problems.append(f"milestone label {label} not reached (exit {h.exit}, at {h.where()}"
                        f"{', log: ' + h.log[-1] if h.log else ''})")
        return problems
    if len(h.services) != n_svc:
        problems.append(f"service count {len(h.services)} at the milestone, the reference's {n_svc}")
    if h.irq_i != n_irq:
        problems.append(f"{h.irq_i} hardware interrupts replayed at the milestone, the reference took {n_irq}")
    keys_due = sum(1 for r in ref.irqs[:n_irq] if r[3] == 9)
    if h.keys_sent != keys_due:
        problems.append(f"{h.keys_sent} key bytes sent at the milestone, the reference's {keys_due}")
    due = sum(r[2] for r in ref.retrace if r[0] < n_svc)
    if h.retrace_reads() < due:
        problems.append(f"VGA status: {due - h.retrace_reads()} reference reads before the milestone not made")
    # the reference's PIT reads have no time (ports.csv): none or all of a channel's by a
    # milestone, and all by the last
    for ch, reads in ref.pit.items():
        if h.pit_used[ch] not in (0, len(reads)) or milestone == MILESTONES[-1][0] and h.pit_used[ch] != len(reads):
            problems.append(f"PIT channel {ch}: {h.pit_used[ch]} reads, the reference's {len(reads)}")
    snap = ref.trace / f"snap-{milestone}"
    ref_regs = dict(kv.split("=") for kv in (snap / "regs.txt").read_text().split())
    g = h.guest_regs(0)
    for n in REGS + ("es", "ss", "ds"):
        if g[n] != int(ref_regs[n], 16):
            problems.append(f"register {n} {g[n]:04x} reference {ref_regs[n]}")
    ram = h.guest(0, 0x100000)
    if sabotage == "frame":
        ram = ram[:0xA7D00] + bytes([ram[0xA7D00] ^ 1]) + ram[0xA7D01:]
    if sabotage == "machine":
        ram = ram[:0x463] + bytes([ram[0x463] ^ 1]) + ram[0x464:]
    refram = (snap / "ram.bin").read_bytes()
    dead = sum(ram[a] != refram[a] for a in h.masked if a < len(refram))
    print(f"dead stack: {len(h.masked)} bytes masked, {dead} of them differ")
    problems += compare_ram(ram, refram, snap, h.masked)
    dac = h.mem(h.syms["rt_dac"], 768)
    if sabotage == "dac":
        dac = dac[:300] + bytes([dac[300] ^ 1]) + dac[301:]
    problems += compare_frame(ram[FRAME[0]:FRAME[0] + FRAME_BYTES], dac, snap)
    reads = sorted(a for a in h.machine_reads if ram[a] != refram[a])
    print(f"machine bytes read by the guest: {len(h.machine_reads)} "
          f"({' '.join(f'{a:05X}' for a in sorted(h.machine_reads)[:12])}), {len(reads)} differ")
    for a in reads[:20]:
        pc, n = h.machine_reads[a]
        problems.append(f"machine byte {a:05X} read by the guest: ours {ram[a]:02x} reference {refram[a]:02x}, "
                        f"first at {h.where(pc)} after service {n}")
    return problems


def plant_runs(a, names: list[str]) -> dict[str, list[str]]:
    """Each plant's problems, from a process of its own (--one-plant), a.jobs at once."""
    import subprocess
    import tempfile
    cmd = [sys.executable, str(Path(__file__).resolve()), "--milestone", a.milestone,
           "--stall", str(a.stall), "--elf", str(a.elf)] + (["--collect-sync"] if a.collect_sync else [])
    out, running, todo = {}, {}, list(names)
    while todo or running:
        while todo and len(running) < max(1, a.jobs):
            name = todo.pop(0)
            log = tempfile.TemporaryFile("w+")
            running[name] = (subprocess.Popen(cmd + ["--one-plant", name], stdout=log,
                                              stderr=subprocess.STDOUT, text=True), log)
        for name, (proc, log) in list(running.items()):
            if proc.poll() is None:
                continue
            log.seek(0)
            text = log.read()
            log.close()
            del running[name]
            got = [line for line in text.splitlines() if line.startswith("PLANT-PROBLEMS ")]
            out[name] = json.loads(got[-1][15:]) if got else \
                [f"plant process exit {proc.returncode}: {text.strip().splitlines()[-1:] or '-'}"]
        if running:
            time.sleep(0.5)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--milestone", default="question", choices=[m for m, *_ in MILESTONES])
    ap.add_argument("--stall", type=int, default=120,
                    help="seconds without a service event or replayed interrupt before failing")
    ap.add_argument("--sabotage", action="store_true", help="each plant (SABOTAGE) must fail")
    ap.add_argument("--plants", help="with --sabotage: only these (comma-separated)")
    ap.add_argument("--elf", type=Path, default=ELF, help="another host image (a diagnostic build)")
    ap.add_argument("--jobs", type=int, default=1, help="with --sabotage: plants run at once "
                    "(each its own process; at most $AMIGA_JOBS)")
    ap.add_argument("--one-plant", help=argparse.SUPPRESS)     # a plant's child process
    ap.add_argument("--collect-sync", action="store_true",
                    help="list the irq-sync.csv rows the main accesses meeting the footprint need "
                         "(a diagnostic: never passes)")
    a = ap.parse_args(argv)
    order = [m for m, *_ in MILESTONES]
    if a.one_plant:     # a plant in its own process (its own CPU limit): the problems as JSON
        problems = check(a.milestone, a.one_plant, stall=a.stall, elf=a.elf, collect_sync=a.collect_sync)
        print("PLANT-PROBLEMS " + json.dumps(problems), flush=True)
        return 0
    if a.sabotage:
        # the plants mean something only against a clean run (--collect-sync: a diagnostic,
        # the rows it lists left aside)
        diag = "diagnostic only: --collect-sync"
        base = [p for p in check(a.milestone, stall=a.stall, elf=a.elf, collect_sync=a.collect_sync)
                if p != diag]
        if base:
            print(f"sabotage: the unplanted run fails ({base[0]}): the plants would prove nothing")
            return 1
        missed = []
        names = a.plants.split(",") if a.plants else list(SABOTAGE)
        run = []
        for name in names:
            first = SABOTAGE[name][2]
            if order.index(a.milestone) < order.index(first):
                print(f"sabotage {name:9} left out at {a.milestone} (acts by {first})")
            else:
                run.append(name)
        results = plant_runs(a, run)
        for name in run:
            what, catch, first = SABOTAGE[name]
            problems = [p for p in results[name] if p != diag]
            hit = [p for p in problems if catch in p]
            print(f"sabotage {name:9} ({what}): {len(problems)} problems, first: "
                  f"{hit[0] if hit else problems[0] if problems else '-'}", flush=True)
            if not hit:
                missed.append(name)
        if a.collect_sync:
            print(f"{'not caught: ' + ', '.join(missed) if missed else 'plants caught'} "
                  f"({diag}: no pass)")
            return 1
        print("not caught: " + ", ".join(missed) if missed else f"HOST RUN PLANTS CAUGHT {a.milestone}")
        return 1 if missed else 0
    problems = check(a.milestone, stall=a.stall, elf=a.elf, collect_sync=a.collect_sync)
    for p in problems:
        print(p)
    print(f"HOST RUN PASS {a.milestone}" if not problems else f"HOST RUN FAIL {a.milestone}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
