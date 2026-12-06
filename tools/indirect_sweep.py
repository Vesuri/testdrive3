#!/usr/bin/env python3
"""The indirect sites of TD3.EXE and their targets (P2, gate 2: open work item 2).

Runs the translator's own descent (translator/cfg.py, from annotations/ and the image, no
traces), lists every decoded indirect jump and call, and gives each one targets in two ways:

- traced: the targets the trace corpus took from the site (edges.csv of every run under
  tmp/dos/runs, MEASURED);
- derived, for the two table forms this game's code uses (the targets are the table's
  words read from the image, DERIVED):
    mode   the graphics library's per-mode dispatch, `lea r,[T]; add r,[0BCF8h];
           jmp cs:[r]`: a table of 21 words a routine at cs:T, indexed by the video mode
           word DS:0BCF8 (2 x the mode). MODES are the values it takes (MEASURED in the
           snapshots), so the rows hold those entries and the guard stops on any other mode;
    bound  a C switch, `cmp ax,N; jbe/ja ...; add ax,ax; xchg bx,ax; jmp cs:[bx+T]`: the
           compare bounds the index to 0..N, every entry is a target.

--write adds a row for each derived or traced site that has none and updates the targets
of the rows this tool wrote (reason starting "sweep:"); rows written by hand are kept as
they are, and their traced targets are checked. It repeats the descent until no row
changes: new code brings new sites. The report lists the sites left without targets, the
traced targets outside a site's derived ones (a failure: the derivation is wrong) and the
executed instruction starts still not decoded. --plant checks that a derived table that
misses a traced target, and a mode value the snapshots do not show, each fail.
"""
from __future__ import annotations

import argparse
import csv
import glob
import struct
import sys
from collections import Counter
from pathlib import Path

import capstone
from capstone import x86

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / 'tools')]
from translator import cfg, image  # noqa: E402

M = image.M
MOD = 'TD3.EXE'
INDIRECT = ROOT / 'annotations/indirect.csv'
RUNS = ROOT / 'tmp/dos/runs'
DS = 0x2C12                 # the run-time DGROUP paragraph in the snapshots (load segment 105Bh)
MODE_VAR = 0xBCF8
MODE_ENTRIES = 21
MODES = (0x00, 0x26)        # DS:0BCF8 in the snapshots (MEASURED; checked each run)
FIELDS = ('module', 'offset', 'switch_targets', 'traced_targets', 'reason')


class Fail(Exception):
    pass


def image_bytes() -> bytes:
    d = (ROOT / 'tmp/dos/inspect/unpacked/TD3.EXE').read_bytes()
    return d[struct.unpack_from('<H', d, 8)[0] * 16:]


IMG = image_bytes()
MD = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_16)
MD.detail = True


def insn(off: int):
    return next(MD.disasm(IMG[off:off + 8], off))


def word(off: int) -> int:
    return struct.unpack_from('<H', IMG, off)[0]


def edges() -> dict[int, set[int]]:
    """Site -> targets taken, the interrupts taken there (an edge into a handler of
    irq-handlers.csv) left out."""
    handlers = {int(r['offset'], 16) for r in image.rows('irq-handlers.csv') if r['module'] == MOD}
    out: dict[int, set[int]] = {}
    for f in sorted(glob.glob(str(RUNS / '*/trace/edges.csv'))):
        with open(f) as fh:
            for r in csv.DictReader(fh):
                if (r['from_module'] == MOD and r['to_module'] == MOD
                        and int(r['to_offset'], 16) not in handlers):
                    out.setdefault(int(r['from_offset'], 16), set()).add(int(r['to_offset'], 16))
    return out


def snapshot_modes() -> Counter:
    got = Counter()
    for f in glob.glob(str(RUNS / '*/trace/snap-*/ram.bin')):
        ram = Path(f).read_bytes()
        got[struct.unpack_from('<H', ram, DS * 16 + MODE_VAR)[0]] += 1
    return got


def indirect_sites(u) -> list[int]:
    out = []
    for off in sorted(u.insns):
        i = insn(off)
        if i.mnemonic in ('jmp', 'call', 'ljmp', 'lcall') and i.operands[0].type != x86.X86_OP_IMM:
            out.append(off)
    return out


def before(u, starts: list[int], off: int, n: int) -> list:
    k = starts.index(off)
    return [insn(o) for o in starts[max(0, k - n):k]]


def derive(u, starts: list[int], off: int, modes=MODES):
    """(form, targets, why) for a site of a known table form, else None."""
    i = insn(off)
    seg = u.segment(off) * 16
    if i.mnemonic != 'jmp' or i.operands[0].type != x86.X86_OP_MEM or i.operands[0].mem.segment != x86.X86_REG_CS:
        return None
    m = i.operands[0].mem
    prev = before(u, starts, off, 6)
    if m.disp == 0 and m.index == 0 and len(prev) >= 2:
        r = m.base
        a, b = prev[-2], prev[-1]
        if (a.mnemonic == 'lea' and a.operands[0].reg == r and b.mnemonic == 'add'
                and b.operands[0].type == x86.X86_OP_REG and b.operands[0].reg == r
                and b.operands[1].type == x86.X86_OP_MEM and (b.operands[1].mem.disp & 0xFFFF) == MODE_VAR
                and b.operands[1].mem.base == 0):
            t = a.operands[1].mem.disp & 0xFFFF
            ips = [word(seg + t + v) for v in modes]
            why = (f"sweep: the graphics library's per-mode dispatch, lea {i.reg_name(r)},[{t:X}h]; "
                   f"add {i.reg_name(r)},[0BCF8h]; jmp cs:[{i.reg_name(r)}]: the table cs:{t:04X} "
                   f"({MODE_ENTRIES} words, 2 x the video mode), its entries for DS:0BCF8 = "
                   + ' and '.join(f'{v:02X}h' for v in modes)
                   + f", the values it takes in every snapshot (MEASURED), at cs:{', '.join(f'{p:04X}' for p in ips)} "
                   "(DERIVED); the guard stops on any other mode")
            return 'mode', sorted({seg + p for p in ips}), why
    if m.base == x86.X86_REG_BX and m.index == 0 and m.disp and len(prev) >= 5:
        names = [p.mnemonic for p in prev]
        if names[-2:] == ['add', 'xchg'] and prev[-2].op_str == 'ax, ax' and prev[-1].op_str in ('bx, ax', 'ax, bx'):
            for k in range(len(prev) - 3, -1, -1):
                p = prev[k]
                if p.mnemonic == 'cmp' and p.op_str.startswith('ax, '):
                    n = p.operands[1].imm
                    j = prev[k + 1] if k + 1 < len(prev) else None
                    if j is None or j.mnemonic not in ('jbe', 'ja'):
                        return None
                    ips = [word(seg + (m.disp & 0xFFFF) + 2 * e) for e in range(n + 1)]
                    why = (f"sweep: a C switch, cmp ax,{n:X}h; {j.mnemonic}; add ax,ax; xchg bx,ax; "
                           f"jmp cs:[bx+{m.disp:X}h]: the index bounded to 0..{n:X}h, the table "
                           f"cs:{m.disp:04X}'s {n + 1} words (DERIVED)")
                    return 'bound', sorted({seg + p for p in ips}), why
    return None


def read_rows() -> list[dict]:
    with INDIRECT.open() as f:
        return list(csv.DictReader(f))


def write_rows(rows: list[dict]):
    rows.sort(key=lambda r: (r['module'], int(r['offset'], 16)))
    with INDIRECT.open('w', newline='') as f:
        w = csv.DictWriter(f, FIELDS, lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


def fmt(ts) -> str:
    return ' '.join(f'{MOD}+{t:05X}' for t in sorted(ts))


def targets_of(r: dict) -> set[int]:
    return {int(t.split('+')[1], 16) for c in ('switch_targets', 'traced_targets')
            for t in r[c].split() if t.startswith(MOD + '+')}


def check_site(off: int, derived, traced: set[int]):
    if derived and traced - set(derived[1]):
        raise Fail(f'{MOD}+{off:05X}: traced {fmt(traced - set(derived[1]))} outside the derived '
                   f'{derived[0]} table')


def check_modes(modes: Counter):
    if not modes or set(modes) - set(MODES):
        raise Fail(f'DS:0BCF8 in the snapshots: {dict(modes)}, not within {MODES}')


def sweep(write: bool, ev, modes=MODES):
    for rnd in range(1, 50):
        u = cfg.build()[MOD]
        starts = sorted(u.insns)
        rows = read_rows()
        by = {int(r['offset'], 16): r for r in rows if r['module'] == MOD}
        changed = 0
        report = []
        for off in indirect_sites(u):
            d = derive(u, starts, off, modes)
            tr = ev.get(off, set())
            check_site(off, d, tr)
            r = by.get(off)
            if r is not None and not r['reason'].startswith('sweep:'):
                missing = tr - targets_of(r)
                if missing:
                    report.append(f'{off:05X} hand row: traced {fmt(missing)} not in the row')
                continue
            if d is None and not tr:
                report.append(f'{off:05X} {insn(off).mnemonic} {insn(off).op_str}: no row, the dispatcher resolves it at run time '
                              '(a dispatcher exit)')
                continue
            new = dict(module=MOD, offset=f'{off:05X}',
                       switch_targets=fmt(d[1]) if d else '', traced_targets=fmt(tr),
                       reason=d[2] if d else
                       f'sweep: {insn(off).mnemonic} {insn(off).op_str}: the traced targets only (MEASURED)')
            if r != new:
                changed += 1
                if r is None:
                    rows.append(new)
                else:
                    r.update(new)
        if write and changed:
            write_rows(rows)
        print(f'round {rnd}: {len(starts)} starts, {len(indirect_sites(u))} indirect sites, '
              f'{changed} rows {"written" if write else "to write"}')
        if not write or not changed:
            return u, report
    raise Fail('no fixed point in 50 rounds')


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--write', action='store_true', help='write annotations/indirect.csv')
    ap.add_argument('--plant', action='store_true', help='also run the planted defects')
    a = ap.parse_args()
    modes = snapshot_modes()
    check_modes(modes)
    print(f'DS:0BCF8 in {sum(modes.values())} snapshots: '
          + ', '.join(f'{v:02X}h x{n}' for v, n in sorted(modes.items())))
    ev = edges()
    u, report = sweep(a.write, ev)
    executed = M.executed(M.runs()).get(MOD, set())
    left = sorted(o for o in executed if o not in u.insns)
    for line in report:
        print(line)
    print(f'{len(left)} executed instruction starts not decoded'
          + (': ' + ' '.join(f'{o:05X}' for o in left[:40]) if left else ''))
    if a.plant:
        starts = sorted(u.insns)
        site = next(o for o in indirect_sites(u) if (d := derive(u, starts, o)) and d[0] == 'mode'
                    and ev.get(o))
        plants = {
            'a derived table missing a traced target': lambda: check_site(
                site, derive(u, starts, site), ev[site] | {0x00001}),
            'a mode the snapshots do not show': lambda: check_modes(modes + Counter({0x02: 1})),
        }
        for what, f in plants.items():
            try:
                f()
            except Fail as e:
                print(f'planted {what}: failed as it must ({e})')
            else:
                raise Fail(f'THE PLANTED DEFECT PASSED: {what}')


if __name__ == '__main__':
    try:
        main()
    except Fail as e:
        sys.exit(f'INDIRECT SWEEP FAIL: {e}')
