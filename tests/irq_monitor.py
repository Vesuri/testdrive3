# Adapted from Ultima Underworld tests/irq_monitor.py at be7b027 (manifest/references.tsv), which copied it from Wing Commander 2's.
"""IRQ footprint monitor for tests/host_run.py: the host-run half of the asynchronous IRQ0
delivery's justification (design "IRQ0 delivery"; the other half is translator/irq.py's
generation-time proof, build/gen/irq-footprint.csv). Copied from Secret Weapons of the
Luftwaffe through Wing Commander 2 and Ultima Underworld and adapted to this game's handlers
(annotations/irq-handlers.csv: INT 08h at TD3.EXE+0D236, which calls the sound driver's tick
at 1ADD5, and INT 09h at TD3.EXE+0CFE6).

Checks every guest memory access of a host run against the footprint:
- inside a delivered handler (deliver_guest from rt_irq_async, IRQ0 on the private stack
  RT_IRQ_SS:RT_IRQ_SP below its frame, or from rt_irq, the game's own INT 09h on the
  interrupted stack, as the reference takes it), every access, generated or runtime, lies in
  the footprint for its kind: a fixed class (four hex digits: a load-relative link paragraph;
  `abs:XXXX` an absolute paragraph), a runtime class (`[C:a-b]`: the segments the words at
  C:a..b hold, as the handler entered or as it stored them since), or the handler's stack
  from the frame down by the proved depth (K; below it: its own problem);
- irq-bounds.csv: every bounded variable holds its bound at each handler entry and return
  (but a byte a dead store wrote last, below) and whenever a handler reads it (the proof
  assumed them there; its `bounded ... store (I3 checks)` rows: the stores that may meet
  them, checked at the return after them); a `word table ... load at an element` site
  reads at an element of the table (the alignment the proof assumed);
- irq-dead-stores.csv (the footprint's `dead` rows): every execution of a listed store lies
  in its span, and no read, handler or main, of a span byte the dead store wrote last. The
  store is dead (interrupted state, the proof's taint) on the executions DEAD_LOOP names: the
  tick's command loop at 1B869 reaches 1B8B5 for an idle channel before any 1B87F, the
  loop's only load of DI, has run since the loop's entry; later executions in the same loop
  store a pointer 1B87F loaded and are no dead stores (each one's bytes then lose the mark);
- irq-load-bounds.csv (the footprint's `load bound` rows): each handler execution of a listed
  load (counted at its label) loads a value in the bound, one checked load an execution;
- irq-entry-bounds.csv (the footprint's `entry` rows): at each handler execution of a listed
  instruction (its label) the register holds a value in the bound, on its step;
- in main code, an access that meets a fixed class of the footprint (a read of a
  handler-written byte, a write of a handler-accessed byte) comes from a sync instruction
  whose row covers the address, runs with guest IF clear, or from a runtime service
  (recorded: the services that must mask the tick); any other generated or runtime access
  fails;
- runtime-class buffers (the music data the handler reads through a pointer): a generated
  main write of a byte between the handler's first and last read of that byte fails
  (buffer_races); a write after the last read, or one that leaves the byte's value as it was,
  is no race.
Left out from Ultima Underworld's (no rows here): the EMS page frame, the Sound Blaster's IRQ 7,
the keyboard intercept (INT 15h AH=4Fh), nested runtime classes, far pointer tables, stale
private-stack reads, irq-segs.csv words and the saved interrupted stack (`save` rows).
The footprint's port, if and exit rows are not memory accesses: not checked here.
Records the sync sites hit, IF-clear accesses, services, buffers and the rule counts in
tmp/test/irq-monitor-<run>.json.
"""
from __future__ import annotations

import bisect
import csv
import json
import re
import struct
from collections import Counter, defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
FOOTPRINT = REPO / "build/gen/irq-footprint.csv"
WRITTEN, ACCESSED, READ_OK, WRITE_OK, POINTER, BOUNDED, BUFFER = 1, 2, 4, 8, 16, 32, 64
LIMIT = 20
# Runtime code that runs as an interrupt handler, not main code: the BIOS tick (IRQ0
# while IVT 08h is the BIOS's, machine.c bios_tick), the keyboard latch's IRQ 1
# (input.c rt_keyboard_irq) and the delivery's vector read and far entry (machine.c
# guest_vector, deliver)
INTERRUPT_SIDE = {"bios_tick", "rt_keyboard_irq", "guest_vector", "deliver"}
PRIVATE_STACK = (0xB000, 0x8000 - 6)   # port_config.h RT_IRQ_SS:RT_IRQ_SP, frame pushed
DROP = "mem,1BB7,0x00a0,w"    # TD3.EXE+0D242: the INT 08h handler's tick count DS:00A0, every run
RUN_VECTORS = (0x09,)          # the guest handlers rt_irq delivers on the interrupted stack
# irq-dead-stores.csv's store -> (the loop entry, the loop's load of the stored register):
# the store is dead when it runs after the entry with no load since (annotations
# irq-dead-stores.csv: an idle channel reaches 1B8B5 without loading SI or DI)
DEAD_LOOP = {"TD3.EXE+1B8B5": ("TD3.EXE+1B869", "TD3.EXE+1B87F")}
REG = {"ax": "d0", "cx": "d1", "dx": "d2", "bx": "d3", "si": "a4", "di": "a5"}   # host_run.REGS
# a runtime class: [C:a-b], C a fixed class
LOAD_PLANT = "TD3.EXE+1B9CB"   # the irq-load plant's site: command 11's operand (0Ch loaded on the drive)
RUNTIME = re.compile(r"\[(.+):([0-9A-F]{4})-([0-9A-F]{4})\]")
FIXED = re.compile(r"[0-9A-F]{4}|abs:[0-9A-F]{4}")
LOAD_BOUND = re.compile(r"load bound ([0-9A-F]{4})\.\.([0-9A-F]{4}) \(irq-load-bounds\.csv")
WORD_TABLE = re.compile(r"word table (\S+) load at an element")
SABOTAGE = {
    "irq-footprint": "the footprint without the INT 08h handler's tick-count write row (DS:00A0, 0D242)",
    "irq-sync": "the footprint without its sync rows",
    "irq-stack": "the proved stack depth halved",
    "irq-bounds": "the irq-bounds.csv bounds one lower at their top",
    "irq-gap": "the irq-bounds.csv sentinels apart from their bound refused (only lo..hi held)",
    "irq-dead-span": "the irq-dead-stores.csv span moved up by its length",
    "irq-dead-read": "every execution of the dead store taken as dead (DEAD_LOOP ignored)",
    "irq-load": "the irq-load-bounds.csv bound of command 11's operand (1B9CB) shifted up by one",
    "irq-entry": "the irq-entry-bounds.csv bounds shifted up by one",
    "irq-align": "the word tables' elements taken one byte further on",
    "irq-race": "a generated main write planted into the first buffer byte at its last read's tick",
}
# the first milestone each plant acts by (the music's channels play from the drive on: the
# script loads, the slot reads at 1B87F and their word table alignment)
FIRST = {"irq-dead-read": "drive", "irq-load": "drive", "irq-align": "drive"}
CATCH = {
    "irq-footprint": "outside the footprint", "irq-sync": "not a sync access",
    "irq-stack": "below the proved stack depth", "irq-bounds": "irq-bounds.csv",
    "irq-gap": "irq-bounds.csv",
    "irq-dead-span": "outside its irq-dead-stores.csv span", "irq-dead-read": "the dead store",
    "irq-load": "irq-load-bounds.csv", "irq-entry": "irq-entry-bounds.csv",
    "irq-align": "not at an element", "irq-race": "buffer at",
}


def buffer_races(reads: dict[int, list], writes) -> list[str]:
    """Generated main writes of a buffer byte between the handler's first and last
    read of that byte. reads: linear -> [first tick, last tick, class]; writes:
    (linear, size, who, generated, tick[, changed]): changed, the bytes whose
    value the write changes (absent: all). A write after a byte's last read (a
    reload of bytes already played), or of the value the byte holds, is no race."""
    out = []
    for lin, size, who, generated, tick, *changed in writes:
        for a in range(lin, lin + size):
            r = reads.get(a)
            if generated and r and r[0] <= tick <= r[1] and (not changed or a in changed[0]):
                out.append(f"irq monitor: main write of {a:05X} into {r[2]}'s buffer "
                           f"at {who} (tick {tick}, byte read in ticks {r[0]}-{r[1]})")
                break
    return out


def stack_depth(footprint: Path = FOOTPRINT) -> int:
    """The handlers' proved stack depth below the frame (the footprint's stack row)."""
    for r in csv.DictReader(footprint.open()):
        if r["kind"] == "stack":
            return -int(r["first"], 16)
    raise ValueError(f"{footprint}: no stack row")


def site_key(text: str) -> tuple[str, int]:
    mod, off = text.split("+")
    return mod, int(off, 16)


class Monitor:
    def __init__(self, host, size: int, footprint: Path = FOOTPRINT, sabotage: str | None = None):
        """sabotage (host_run SABOTAGE, the monitor must then fail): SABOTAGE above."""
        from translator import emit, irq
        self.h = host
        self.size = size
        self.sabotage = sabotage
        self.mem, self.runtime_rows, self.sync = [], [], defaultdict(list)
        self.depth = None
        self.dropped = None
        self.dead_spans = {}       # (class, lo, hi) -> [stores, readers]
        self.load_sites = {}       # site -> (lo, hi)
        self.entry_sites = {}      # site -> [(register, lo, hi, step)]
        self.table_sites = {}      # site -> class (word table loads)
        for r in csv.DictReader(footprint.open()):
            kind = r["kind"]
            if kind == "mem":
                row = (r["class"], int(r["first"], 16), int(r["last"], 16), r["access"])
                if sabotage == "irq-footprint" and DROP == f"mem,{r['class']},{r['first']},{r['access']}":
                    self.dropped = row
                    continue
                if RUNTIME.fullmatch(r["class"]):
                    self.runtime_rows.append(row)
                else:
                    self.mem.append(row)
            elif kind == "stack":
                self.depth = -int(r["first"], 16)
                if sabotage == "irq-stack":
                    self.depth //= 2
            elif kind == "sync" and r["class"] != "port" and sabotage != "irq-sync":
                self.sync[site_key(r["where"])].append(
                    (r["class"], int(r["first"], 16), int(r["last"], 16)))
            elif kind == "dead":
                lo, hi = int(r["first"], 16), int(r["last"], 16)
                if sabotage == "irq-dead-span":
                    lo, hi = hi + 1, 2 * hi - lo + 1
                got = self.dead_spans.setdefault((r["class"], lo, hi), [set(), set()])
                got[0 if r["access"] == "w" else 1] |= set(r["where"].split())
            elif kind == "entry":
                lo, hi, step = int(r["first"], 16), int(r["last"], 16), int(r["access"], 16)
                if sabotage == "irq-entry":
                    lo, hi = lo + 1, hi + 1
                for where in r["where"].split():
                    self.entry_sites.setdefault(where, []).append((r["class"], lo, hi, step))
            elif kind == "runtime":
                m = LOAD_BOUND.match(r["class"])
                if m:
                    lo, hi = int(m.group(1), 16), int(m.group(2), 16)
                    for where in r["where"].split():
                        self.load_sites[where] = (lo + 1, hi + 1) if sabotage == "irq-load" and \
                            where == LOAD_PLANT else (lo, hi)
                m = WORD_TABLE.match(r["class"])
                if m:
                    for where in r["where"].split():
                        self.table_sites[where] = m.group(1)
        if self.depth is None:
            raise ValueError(f"{footprint}: no stack row")
        if sabotage == "irq-footprint" and self.dropped is None:
            raise ValueError(f"{footprint}: no row {DROP} to drop")
        # every listed load and entry bound is a footprint row (the proof used them)
        listed = {f"{m}+{o:05X}" for m, o in irq.load_bounds()}
        if listed - set(self.load_sites):
            raise ValueError(f"{footprint}: no load bound row for {sorted(listed - set(self.load_sites))}")
        listed = {f"{m}+{o:05X}" for m, o in irq.entry_bounds()}
        if listed != set(self.entry_sites):
            raise ValueError(f"{footprint}: entry rows {sorted(self.entry_sites)}, irq-entry-bounds.csv {sorted(listed)}")
        for store in {s for stores, _ in self.dead_spans.values() for s in stores}:
            if store not in DEAD_LOOP:
                raise ValueError(f"{footprint}: dead store {store} has no DEAD_LOOP entry")
        # a sentinel apart from lo..hi (irq-bounds.csv `except`): the row's hull here, and
        # self.gaps (class, first, width) -> (sentinel, lo, hi): a value holds the bound only
        # as the sentinel or inside lo..hi
        self.gaps: dict = {}
        self.bounds = [(cls, first, last, w, lo, hi - (sabotage == "irq-bounds" and hi > lo))
                       for (cls, first, w), (lo, hi, last) in irq.bounds(self.gaps).items()]
        self.gaps = {k: (None if sabotage == "irq-gap" else x, lo, hi - (sabotage == "irq-bounds" and hi > lo))
                     for k, (x, lo, hi) in self.gaps.items()}
        self.word_tables = defaultdict(list)    # class -> [(first, last)]
        for cls, first, last, w, *_ in self.bounds:
            if w == 16 and last > first:
                self.word_tables[cls].append((first, last))
        tags = {t: m for m, t in emit.TAG.items()}
        pat = re.compile(r"^(%s)_([0-9A-F]{5})(_bp)?$" % "|".join(tags))
        # generated code outside the main sections (cold paths: `T_1B33E_kx0`)
        self.cold = re.compile(r"^(%s)_([0-9A-F]{5})_\w+$" % "|".join(tags))
        self.tags = tags
        # labels at one address (a jump that lowers to nothing, then its target): the code
        # there is the last one's in the generated source (build/gen/<module>.s)
        order = {}
        for mod in emit.TAG:
            src = REPO / "build/gen" / f"{mod}.s"
            for k, line in enumerate(src.read_text().splitlines() if src.exists() else ()):
                m = pat.match(line.split(":", 1)[0]) if line[:1] != "\t" and ":" in line else None
                if m:
                    order[(tags[m.group(1)], int(m.group(2), 16))] = k
        at = {}
        for n, a in host.syms.items():
            m = pat.match(n)
            if m:
                node = (tags[m.group(1)], int(m.group(2), 16))
                if a not in at or order.get(node, -1) > order.get(at[a], -1):
                    at[a] = node
        labels = sorted(at.items())
        self.label_at = [a for a, _ in labels]
        self.label_node = [n for _, n in labels]
        named = sorted((a, n) for n, a in host.syms.items())
        self.sym_at = [a for a, _ in named]
        self.sym_name = [n for _, n in named]
        self.backs = {host.syms[n] for n in ("rt_irq_async_back", "rt_irq_interrupt_back") if n in host.syms}
        self.poll_back = host.syms["rt_irq_back"]   # rt_irq's other guest handlers
        self.loadseg = None
        self.mask = None
        self.intervals = {"r": ([], []), "w": ([], [])}   # runtime classes: starts, (end, class)
        self.entry_segs: dict = {}
        self.in_handler = False
        self.k = (0, -1)
        self.stack_window = (0, -1)
        self.tick = 0
        self.entries = Counter()
        self.found = Counter()
        self.masked = Counter()
        self.services = Counter()
        self.runtime_reads = Counter()
        self.buffer_reads: dict[int, list] = {}  # linear -> [first tick, last tick, class]
        self.buffer_span = (1, 0)
        self.buffer_writes: list[tuple[int, int, str, bool, int, set]] = []
        self.bound_checks = Counter()           # entry, return, read
        self.load_runs, self.load_checks = Counter(), Counter()
        self.load_values = defaultdict(Counter)     # site -> value -> loads
        self.entry_checks = Counter()
        self.table_checks = 0
        self.dead_stores = Counter()            # store -> dead executions
        self.live_stores = Counter()            # store -> executions after the loop's load
        self.dead_reads = 0                     # reads of a dead span's bytes
        self.dead_bytes: dict[int, str] = {}    # linear -> the dead store that wrote it last
        self.loop_loaded: dict[str, bool] = {}  # store -> its loop's load ran since the entry
        self.pending_load = None                # (site, lo, hi): a listed load's label ran
        self.collect = False       # host_run --collect-sync
        self.needed: dict = defaultdict(set)
        self.pending_place = False
        self.seg_cache: dict = {}
        self.place_key = None
        self.problems: list[str] = []
        self.failed: set[str] = set()
        self.hooks = []
        self.install()

    # -- code hooks at the listed sites -------------------------------------------------
    def labels(self, site: str) -> list[int]:
        from translator import emit
        lab = emit.label(*site_key(site))
        got = [self.h.syms[n] for n in (lab, lab + "_bp") if n in self.h.syms]
        if not got:
            raise ValueError(f"irq monitor: no label {lab} in the image for {site}")
        return got

    def install(self):
        import uc as U
        e = self.h.e

        def hook(site, fn):
            cb = U.CODE_CB(lambda h, addr, size, user: fn(site))
            for a in self.labels(site):
                e.hook_range(U.HOOK_CODE, cb, a, a)
            self.hooks.append(cb)

        for site in self.load_sites:
            hook(site, self.load_label)
        for site in self.entry_sites:
            hook(site, self.entry_label)
        for store, (entry, load) in DEAD_LOOP.items():
            hook(entry, lambda s, store=store: self.loop_entry(store))
            hook(load, lambda s, store=store: self.loop_load(store))

    def load_label(self, site: str):
        if not self.in_handler:
            return
        if self.pending_load is not None:
            self.fail(f"irq-load-bounds.csv load at {self.pending_load[0]} ran without its load "
                      f"(tick {self.tick})")
        self.load_runs[site] += 1
        self.pending_load = (site,) + self.load_sites[site]

    def entry_label(self, site: str):
        if not self.in_handler:
            return
        for reg, lo, hi, step in self.entry_sites[site]:
            v = self.h.r(REG[reg]) & 0xFFFF
            self.entry_checks[site] += 1
            if not lo <= v <= hi or (v - lo) % step:
                self.fail(f"irq-entry-bounds.csv: {reg.upper()} = {v:04X} at {site}, outside "
                          f"{lo:04X}..{hi:04X} step {step} (tick {self.tick})")

    def loop_entry(self, store: str):
        if self.in_handler:
            self.loop_loaded[store] = False

    def loop_load(self, store: str):
        if self.in_handler:
            self.loop_loaded[store] = True

    # -- layout --------------------------------------------------------------
    def para(self, cls: str):
        """A fixed class's paragraph (None: a runtime class)."""
        if re.fullmatch(r"[0-9A-F]{4}", cls):
            return int(cls, 16) + self.loadseg
        if cls.startswith("abs:"):
            return int(cls[4:], 16)
        return None

    def layout(self):
        """The fixed classes' mask, the runtime classes' pointer words, the bounded
        variables and the dead spans (static: every fixed class is at a fixed paragraph)."""
        self.loadseg = self.h.u32(self.h.syms["load_segment"]) & 0xFFFF
        mask = bytearray(self.size)
        for cls, lo, hi, access in self.mem:
            p = self.para(cls)
            bits = (WRITTEN | ACCESSED | WRITE_OK) if access == "w" else (ACCESSED | READ_OK)
            for a in range(p * 16 + lo, min(p * 16 + hi + 1, len(mask))):
                mask[a] |= bits
        self.pointer_words = []
        for cls in sorted({c for c, *_ in self.runtime_rows}, key=len):
            c, a, b = RUNTIME.fullmatch(cls).groups()
            if not FIXED.fullmatch(c):
                raise ValueError(f"irq monitor: nested runtime class {cls} (not adapted for this port)")
            lin = self.para(c) * 16 + int(a, 16)
            end = self.para(c) * 16 + int(b, 16)
            self.pointer_words.append((cls, lin, end))
            for x in range(lin, end + 1):
                mask[x] |= POINTER
        self.bounded = []
        self.bounded_at = {}
        for cls, first, last, w, lo, hi in self.bounds:
            p = self.para(cls)
            a, b = p * 16 + first, p * 16 + last + w // 8 - 1
            self.bounded.append((cls, first, w, lo, hi, p * 16, a, b))
            for x in range(a, b + 1):
                mask[x] |= BOUNDED
                self.bounded_at[x] = len(self.bounded) - 1
        self.spans = []      # (lin lo, lin hi, class, lo, stores, readers)
        for (cls, lo, hi), (stores, readers) in self.dead_spans.items():
            p = self.para(cls) * 16
            self.spans.append((p + lo, p + hi, cls, p, stores, readers))
            for x in range(p + lo, p + hi + 1):
                mask[x] |= WRITTEN | ACCESSED   # memwatch.c: main reads and writes of it
        self.tables = {cls: [(self.para(cls) * 16 + f, self.para(cls) * 16 + l, f)
                             for f, l in rows] for cls, rows in self.word_tables.items()}
        self.mask = mask
        if hasattr(self.h, "watch_mask"):
            self.h.watch_mask(mask)     # memwatch.c

    def segments(self) -> dict[str, set[int]]:
        """Runtime class -> the segment values its words hold now."""
        out = {}
        for cls, lin, end in self.pointer_words:
            raw = self.h.gmem(lin, end - lin + 1)
            got = self.seg_cache.get(cls)
            if got is None or got[0] != raw:    # the words rarely change: one set per value
                got = self.seg_cache[cls] = (raw, frozenset(int.from_bytes(raw[k:k + 2], "little")
                                                            for k in range(len(raw) - 1)))
            out[cls] = got[1]
        return out

    def place(self):
        """The runtime classes' intervals from the entry's and the current words."""
        now = self.segments()
        key = tuple(self.entry_segs.values()) + tuple(now.values())
        if key == self.place_key:
            return
        self.place_key = key
        spans = {"r": [], "w": []}
        for cls, lo, hi, access in self.runtime_rows:
            for v in self.entry_segs.get(cls, set()) | now.get(cls, set()):
                spans[access].append((v * 16 + lo, v * 16 + hi, cls))
        for access in ("r", "w"):
            got = sorted(spans[access])
            merged = []
            for a, b, cls in got:
                if merged and a <= merged[-1][1] + 1:
                    if b > merged[-1][1]:
                        merged[-1] = (merged[-1][0], b, merged[-1][2])
                else:
                    merged.append((a, b, cls))
            self.intervals[access] = ([a for a, _, _ in merged], [(b, c) for _, b, c in merged])

    def runtime_class(self, a: int, access: str):
        starts, ends = self.intervals[access]
        k = bisect.bisect_right(starts, a) - 1
        return ends[k][1] if k >= 0 and a <= ends[k][0] else None

    def check_bounds(self, when: str, only=None, read=None):
        """The bounded variables' values: at handler entry and return every element but one
        holding a byte a dead store wrote last (no bound holds it: the dead rule fails any
        read of it); at a handler read (`only` the rows, `read` its bytes) the elements it
        reads (the value the proof bounded: a table's other elements are not loaded)."""
        kind = when.split()[0]
        for k in range(len(self.bounded)) if only is None else only:
            cls, first, w, lo, hi, base, a, b = self.bounded[k]
            raw = self.h.gmem(a, b - a + 1)
            for j in range(0, len(raw), w // 8):
                if read is None and any(a + j + x in self.dead_bytes for x in range(w // 8)):
                    continue
                if read is not None and not (read[0] < a + j + w // 8 and a + j < read[1]):
                    continue
                v = int.from_bytes(raw[j:j + w // 8], "little")
                self.bound_checks[kind] += 1
                if lo < 0 and v == (1 << w) - 1:    # an except sentinel FFh (FFFFh): -1
                    v = -1
                gap = self.gaps.get((cls, first, w))
                if gap is not None:
                    x, glo, ghi = gap
                    if v != x and not glo <= v <= ghi:
                        self.fail(f"irq-bounds.csv {cls}:{a - base + j:04X} holds {v:#x} at handler "
                                  f"{when}, neither its sentinel {x if x is None else hex(x)} nor in "
                                  f"{glo:#x}..{ghi:#x} (tick {self.tick})")
                elif not lo <= v <= hi:
                    self.fail(f"irq-bounds.csv {cls}:{a - base + j:04X} holds {v:#x} at handler "
                              f"{when}, outside {lo:#x}..{hi:#x} (tick {self.tick})")

    # -- sites -----------------------------------------------------------------
    def node(self, pc: int):
        if not self.h.code[0] <= pc < self.h.code[1]:
            m = self.cold.match(self.symbol(pc))
            return (self.tags[m.group(1)], int(m.group(2), 16)) if m else None
        k = bisect.bisect_right(self.label_at, pc) - 1
        return self.label_node[k] if k >= 0 else None

    def generated(self, pc: int) -> bool:
        """Generated code: the main sections, or a cold path labelled by its instruction."""
        return self.h.code[0] <= pc < self.h.code[1] or bool(self.cold.match(self.symbol(pc)))

    def symbol(self, pc: int) -> str:
        k = bisect.bisect_right(self.sym_at, pc) - 1
        return self.sym_name[k] if k >= 0 else f"{pc:x}"

    @staticmethod
    def site(n) -> str:
        return f"{n[0]}+{n[1]:05X}" if n else "-"

    def where(self) -> str:
        pc = self.h.r("pc")
        return self.site(self.node(pc)) if self.generated(pc) else self.symbol(pc)

    def fail(self, text: str):
        """Each distinct problem once (a site in a loop repeats it; a main access per
        site and class, its first address shown), LIMIT of them."""
        text = f"irq monitor: {text}"
        key = re.sub(r" \(tick \d+[^)]*\)", "", text)
        key = re.sub(r"of [0-9A-F]{5} \(([^:)]*)(:[0-9A-F]{4})?\)", r"(\1)", key)
        key = re.sub(r"= [0-9A-F]{4} at|of 0x[0-9a-f]+|holds 0x[0-9a-f]+", "", key)
        if key not in self.failed and len(self.problems) < LIMIT:
            self.failed.add(key)
            self.problems.append(text)
            if self.sabotage in CATCH and CATCH[self.sabotage] in text and hasattr(self.h, "stop_early"):
                self.h.stop_early(text)     # a monitor plant caught: the rest of the run proves nothing

    # -- events from host_run -------------------------------------------------
    def deliver(self) -> bool:
        """deliver_guest reached: a handler delivery when it returns to rt_irq_async_back
        (IRQ0) or rt_irq_back with IVT 09h's handler (the game's own INT 09h)."""
        back = self.h.u32(self.h.r("a7"))
        cs, ip = (int.from_bytes(self.h.mem(self.h.syms[n], 2), "big")
                  for n in ("rt_deliver_cs", "rt_deliver_ip"))
        run = back == self.poll_back and any(self.h.gmem(v * 4, 4) == struct.pack("<HH", ip, cs)
                                             for v in RUN_VECTORS)
        if back not in self.backs and not run:
            return False
        if self.mask is None:
            self.layout()
        if self.in_handler:
            self.fail(f"handler {cs:04X}:{ip:04X} entered inside a handler (tick {self.tick})")
        g = self.h.guest_regs(8)
        if not run and (g["ss"], g["sp"]) != PRIVATE_STACK:
            self.fail(f"handler entered on {g['ss']:04X}:{g['sp']:04X}, not the private stack "
                      f"(tick {self.tick})")
        top = g["ss"] * 16 + g["sp"]
        self.k = (top - self.depth, top + 5)
        self.stack_window = (top - 0x400, top + 5)
        self.entries[f"{cs:04X}:{ip:04X}"] += 1
        self.entry_segs = self.segments()
        self.place()
        self.in_handler = True
        self.pending_load = None
        self.loop_loaded = {}
        self.check_bounds("entry")
        if hasattr(self.h, "watch_handler"):
            self.h.watch_handler(True)     # memwatch.c: every access
        return True

    def returned(self):
        if self.in_handler:
            if self.pending_load is not None:
                self.fail(f"irq-load-bounds.csv load at {self.pending_load[0]} ran without its load "
                          f"(tick {self.tick})")
                self.pending_load = None
            self.check_bounds("return")
            self.in_handler = False
            if hasattr(self.h, "watch_handler"):
                self.h.watch_handler(False)
            self.tick += 1

    def read(self, lin: int, size: int):
        m = self.mask
        if m is None:
            return
        if self.in_handler:
            return self.handler_access(False, lin, size)
        if m[lin] & WRITTEN or m[lin + size - 1] & WRITTEN or size == 4 and (m[lin + 1] | m[lin + 2]) & WRITTEN:
            if self.dead_bytes:
                self.dead_read(lin, size)
            self.main_access(False, lin, size)

    def write(self, lin: int, size: int, value: int | None = None):
        """value: the stored bytes, guest byte k at bits 8k (None: unknown)."""
        m = self.mask
        if m is None:
            return
        if self.in_handler:
            return self.handler_access(True, lin, size)
        if self.dead_bytes:
            for a in range(lin, lin + size):
                self.dead_bytes.pop(a, None)
        if m[lin] & ACCESSED or m[lin + size - 1] & ACCESSED or \
                size == 4 and (m[lin + 1] | m[lin + 2]) & ACCESSED or \
                self.buffer_span[0] <= lin + size - 1 and lin <= self.buffer_span[1]:
            self.main_access(True, lin, size, value)

    def dead_read(self, lin: int, size: int):
        """No read of a byte a dead store wrote last (handler or main)."""
        for a in range(lin, lin + size):
            store = self.dead_bytes.get(a)
            if store is not None:
                self.fail(f"read of {a:05X} at {self.where()}, which the dead store at {store} wrote "
                          f"last (irq-dead-stores.csv; tick {self.tick})")
                return

    def dead_access(self, write: bool, lin: int, size: int, at: str):
        """A handler access meeting a dead span: a listed store stays in its span and marks
        its bytes when it is dead (DEAD_LOOP); any other write unmarks them; a read of a
        marked byte fails."""
        for lo, hi, cls, base, stores, readers in self.spans:
            if at in stores and write:
                if not (lo <= lin and lin + size - 1 <= hi):
                    self.fail(f"dead store at {at} to {cls}:{lin - base:04X}..{lin + size - 1 - base:04X}, "
                              f"outside its irq-dead-stores.csv span {cls}:{lo - base:04X}..{hi - base:04X} "
                              f"(tick {self.tick})")
                    continue
                dead = self.sabotage == "irq-dead-read" or not self.loop_loaded.get(at, False)
                (self.dead_stores if dead else self.live_stores)[at] += 1
                for a in range(lin, lin + size):
                    if dead:
                        self.dead_bytes[a] = at
                    else:
                        self.dead_bytes.pop(a, None)
                return
            if lin + size - 1 < lo or hi < lin:
                continue
            if write:
                for a in range(lin, lin + size):
                    self.dead_bytes.pop(a, None)
            else:
                self.dead_reads += 1
                self.dead_read(lin, size)
        if write:
            for a in range(lin, lin + size):
                self.dead_bytes.pop(a, None)

    def handler_access(self, write: bool, lin: int, size: int):
        if self.pending_place:      # a pointer word stored since (hooks run before the store)
            self.place()
            self.pending_place = False
        need = WRITE_OK if write else READ_OK
        kind = "w" if write else "r"
        pc = self.h.r("pc")
        at = self.site(self.node(pc)) if self.generated(pc) else None
        self.dead_access(write, lin, size, at)
        if not write:
            got = {self.bounded_at[a] for a in range(lin, lin + size) if self.mask[a] & BOUNDED}
            if got:
                self.check_bounds(f"read at {at or self.symbol(pc)}", sorted(got), (lin, lin + size))
            if self.pending_load is not None and at == self.pending_load[0]:
                _, lo, hi = self.pending_load
                self.pending_load = None
                v = int.from_bytes(self.h.gmem(lin, size), "little")
                self.load_checks[at] += 1
                self.load_values[at][v] += 1
                if not lo <= v <= hi:
                    self.fail(f"irq-load-bounds.csv: load at {at} of {v:#x} ({size} bytes), outside "
                              f"{lo:#x}..{hi:#x} (tick {self.tick})")
            cls = self.table_sites.get(at)
            if cls is not None:
                for t0, t1, first in self.tables.get(cls, ()):
                    if t0 <= lin <= t1:
                        self.table_checks += 1
                        if (lin - t0 - (self.sabotage == "irq-align")) % 2:
                            self.fail(f"word table load at {at} of {cls}:{lin - t0 + first:04X}: "
                                      f"not at an element of {cls}:{first:04X}-{t1 - t0 + first:04X} "
                                      f"(tick {self.tick})")
        stored_pointer = False
        for a in range(lin, lin + size):
            bits = self.mask[a]
            if write and bits & POINTER:
                stored_pointer = True
            if self.k[0] <= a <= self.k[1] or bits & need:
                continue
            cls = self.runtime_class(a, kind)
            if cls is not None:
                if not write:
                    self.runtime_reads[cls] += 1
                    r = self.buffer_reads.setdefault(a, [self.tick, self.tick, cls])
                    r[1] = self.tick
                    self.mask[a] |= BUFFER      # memwatch.c passes main writes of it
                    lo, hi = self.buffer_span
                    self.buffer_span = (a, a) if lo > hi else (min(lo, a), max(hi, a))
                continue
            if self.stack_window[0] <= a < self.k[0]:
                self.fail(f"handler stack {'write' if write else 'read'} of {a:05X} below the proved "
                          f"stack depth {self.depth:#x} at {self.where()} (tick {self.tick})")
                return
            self.fail(f"handler {'write' if write else 'read'} of {a:05X} outside the footprint "
                      f"at {self.where()} (tick {self.tick})")
            return
        if stored_pointer:
            self.pending_place = True

    def main_access(self, write: bool, lin: int, size: int, value: int | None = None):
        bits = 0
        for a in range(lin, lin + size):
            bits |= self.mask[a]
        hit = bits & (ACCESSED if write else WRITTEN)
        buffer = write and self.buffer_span[0] <= lin + size - 1 and lin <= self.buffer_span[1] and \
            any(a in self.buffer_reads for a in range(lin, lin + size))
        if not hit and not buffer:
            return
        pc = self.h.r("pc")
        generated = self.generated(pc)
        if self.h.in_service:
            who = f"service {self.h.pending_vec[-1]:02X}h" if self.h.pending_vec else "service"
        elif generated:
            who = self.site(self.node(pc))
        else:
            who = self.symbol(pc)
        if buffer:
            # the hook runs before the store: guest memory holds the old bytes
            old = self.h.gmem(lin, size)
            changed = set(range(lin, lin + size)) if value is None else \
                {lin + k for k in range(size) if old[k] != value >> 8 * k & 0xFF}
            self.buffer_writes.append((lin, size, who, generated and not self.h.in_service,
                                       self.tick, changed))
        if not hit:
            return
        if self.h.in_service or (not generated and who.split(".")[0] in INTERRUPT_SIDE):
            self.services[f"{who} {self.cls_of(lin)}"] += 1
        elif not generated:
            self.fail(f"runtime {'write' if write else 'read'} of {lin:05X} meets the footprint "
                      f"at {who}")
        elif self.h.state(11, 1) == 0:
            self.masked[who] += 1
        elif self.covered(self.node(pc), lin, size):
            self.found[who] += 1
        else:
            if self.collect:    # host_run --collect-sync: the rows irq-sync.csv would need
                self.needed[(who, self.cls_of(lin).split(":")[0], "w" if write else "r")].update(
                    self.offsets(lin, size))
                return
            self.fail(f"main {'write' if write else 'read'} of {lin:05X} ({self.cls_of(lin)}) meets "
                      f"the footprint at {who}, not a sync access for it")

    def offsets(self, lin: int, size: int) -> set[int]:
        for cls, lo, hi, _ in self.mem:
            p = self.para(cls)
            if p * 16 + lo <= lin <= p * 16 + hi:
                return {lin - p * 16 + k for k in range(size)}
        return {lin + k for k in range(size)}

    def cls_of(self, lin: int) -> str:
        for cls, lo, hi, _ in self.mem:
            p = self.para(cls)
            if p * 16 + lo <= lin <= p * 16 + hi:
                return f"{cls}:{lin - p * 16:04X}"
        return f"{lin:05X}"

    def covered(self, node, lin: int, size: int) -> bool:
        for cls, lo, hi in self.sync.get(node, ()):
            p = self.para(cls)
            if p is not None and p * 16 + lo <= lin and lin + size - 1 <= p * 16 + hi:
                return True
        return False

    # -- result ----------------------------------------------------------------
    def finish(self, out: Path | None = None) -> list[str]:
        if self.sabotage == "irq-race":     # a generated main write inside a byte's read ticks
            a = min(self.buffer_reads, default=None)
            if a is not None:
                self.buffer_writes.append((a, 1, "planted", True, self.buffer_reads[a][1], {a}))
        for site, n in self.load_runs.items():
            if self.load_checks[site] != n:
                self.fail(f"irq-load-bounds.csv load at {site}: {n} handler executions, "
                          f"{self.load_checks[site]} loads checked")
        races = buffer_races(self.buffer_reads, self.buffer_writes)
        if self.collect:
            for text in races:
                m = re.search(r"into (\S+)'s buffer at (\S+) ", text)
                self.needed[(m.group(2), m.group(1), "w")].update({0, 0xFFFF})
            races = []
        problems = list(self.problems) + races
        if not self.entries:
            problems.append("irq monitor: no handler delivery (nothing checked)")
        record = dict(ticks=self.tick, handler_entries=dict(self.entries),
                      dropped_row=self.dropped and list(self.dropped),
                      bound_checks=dict(self.bound_checks), table_checks=self.table_checks,
                      load_runs=dict(self.load_runs), load_checks=dict(self.load_checks),
                      load_values={s: {f"{v:04X}": n for v, n in sorted(c.items())}
                                   for s, c in sorted(self.load_values.items())},
                      entry_checks=dict(self.entry_checks),
                      dead_stores=dict(self.dead_stores), live_stores=dict(self.live_stores),
                      dead_span_reads=self.dead_reads,
                      sync_sites=dict(sorted(self.found.items())),
                      if_clear=dict(sorted(self.masked.items())),
                      services=dict(sorted(self.services.items())),
                      runtime_class_reads=dict(sorted(self.runtime_reads.items())),
                      buffer_bytes=len(self.buffer_reads),
                      service_buffer_writes=sorted({w[2] for w in self.buffer_writes if not w[3]}))
        if self.collect:
            record["sync_needed"] = [[who, cls, kind, min(offs), max(offs)]
                                     for (who, cls, kind), offs in sorted(self.needed.items())]
            for who, cls, kind, lo, hi in record["sync_needed"]:
                print(f"irq monitor: sync needed: {who} {cls} 0x{lo:04x}-0x{hi:04x} {kind}")
        if out is not None:
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(json.dumps(record, indent=1) + "\n")
        bc = self.bound_checks
        w = getattr(self.h, "watch", None)
        svc = f" (and services' {w.svc_hits[0]} reads, {w.svc_hits[1]} writes counted by memwatch.c)" \
            if hasattr(w, "svc_hits") else ""
        if svc:
            record["service_hits_memwatch"] = [w.svc_hits[0], w.svc_hits[1]]
            if out is not None:
                out.write_text(json.dumps(record, indent=1) + "\n")
        print(f"irq monitor: {self.tick} handler runs ({', '.join(f'{k} {v}' for k, v in sorted(self.entries.items()))}), "
              f"{len(self.found)} sync sites hit, {sum(self.masked.values())} IF-clear and "
              f"{sum(self.services.values())} interrupt-side and service accesses"
              f"{svc}, {len(self.buffer_reads)} buffer bytes")
        print(f"irq monitor: bound checks {bc['entry']} at entry, {bc['return']} at return, "
              f"{bc['read']} at reads; {self.table_checks} word table loads aligned")
        print(f"irq monitor: load bounds {' '.join(f'{s[-5:]} {self.load_checks[s]}/{n}' for s, n in sorted(self.load_runs.items())) or 'none run'} "
              f"(checked/executions); entry bounds {' '.join(f'{s[-5:]} {n}' for s, n in sorted(self.entry_checks.items())) or 'none run'}")
        print(f"irq monitor: dead span {sum(self.dead_stores.values())} dead and "
              f"{sum(self.live_stores.values())} live stores, {self.dead_reads} span reads, "
              f"{len(self.dead_bytes)} bytes dead at the end; {len(problems)} problems")
        return problems
