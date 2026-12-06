#!/usr/bin/env python3
"""Static and live evidence agree on TD3.EXE's executable surface (P2, gate 2):
make static-map-check.

Inputs: the translator's descent (translator/cfg.py: the image and annotations/, no traces),
build/gen from `make gen`, and the trace corpus of every run under tmp/dos/runs (executed
starts, edges, code writes). Checks:

  coverage   every executed instruction start (the model's, the packed EXEPACK prologue left
             out) is a decoded start;
  indirect   every decoded indirect jump or call either has an indirect.csv row, whose
             targets include every target the traces took from it (a guard stops on any
             other), or has none and is one of the audit's dispatcher exits; every row is a
             decoded indirect site; the sites the traces never ran are listed;
  writes     every trace write into the code segments (image below DGROUP, 1BB70h) is one
             of the three classified kinds (source inventory "Writes to code segments"): the
             record ring 0ACDD-0BCDC by one of its writers, the saved INT 08h vector
             0D1E9-0D1EC by 0D1F5 or 0D1FA, or the operand of a self-modifying.csv row by
             that row's writer; no other write lands on a decoded instruction's bytes; the
             EXEPACK stub's copy (module -, 38DAE) unpacking the image is the loader;
  sync set   build/gen/poll-points.csv and irq-hold.csv equal the fingerprint frozen in
             manifest/sync-set.tsv (--freeze writes it; each change re-records every long
             reference, shared reference/dos-reference.md "The sync set keeps loop heads").

STATIC MAP PASS needs all four. --plant checks that an executed start not decoded, a traced
target outside its row, a row at no indirect site, a ring write by an unknown writer, a code
write in no classified kind, an instruction decoded inside the ring and a changed poll point
each fail.
"""
from __future__ import annotations

import argparse
import csv
import glob
import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / 'tools')]
from translator import cfg, image  # noqa: E402
import indirect_sweep as S  # noqa: E402

M = image.M
MOD = 'TD3.EXE'
RUNS = ROOT / 'tmp/dos/runs'
GEN = ROOT / 'build/gen'
SYNC = ROOT / 'manifest/sync-set.tsv'
SYNC_FILES = ('poll-points.csv', 'irq-hold.csv')
CODE_END = M.CODE_END
STUB = ('-', 0x38DAE)
RING = (0x0ACDD, 0x0BCDC)
# The ring's writers (source inventory): the clear 0AAD:120D's store, the separator and the
# five words of 0AAD:1215-1285, the routine 0AAD:1542's stores (MEASURED, every trace), and
# the separator store through ES = 0AAD at 12C19 (DERIVED, not run on the routes).
RING_WRITERS = {0x0BCE5, 0x0BD05, 0x0BD15, 0x0BD25, 0x0BD35, 0x0BD45, 0x0BD55,
                0x0C03F, 0x0C050, 0x0C061, 0x0C072, 0x0C083, 0x0C094, 0x0C0A5, 0x0C0B6,
                0x0C0C7, 0x12C19}
VECTOR = (0x0D1E9, 0x0D1EC)
VECTOR_WRITERS = {0x0D1F5, 0x0D1FA}
# The dispatcher exits of tests/audit.csv: the indirect sites without a row.
DISPATCHED = {0x19249, 0x1925F, 0x1933D, 0x1936F, 0x19A13, 0x19C29}


class Fail(Exception):
    pass


def operand_rows() -> list[tuple[int, int, set[int]]]:
    out = []
    for r in image.rows('self-modifying.csv'):
        if r['module'] == MOD and r['kind'] == 'operand':
            ws = {int(w.lstrip('+'), 16) for w in r['writers'].replace('/', ' ').split()}
            out.append((int(r['first'], 16), int(r['last'], 16), ws))
    return out


def code_writes() -> list[tuple[str, int, int, int]]:
    """(writer module, writer offset, target offset, width) of every trace's code writes."""
    out = set()
    for f in sorted(glob.glob(str(RUNS / '*/trace/code-writes.csv'))):
        with open(f) as fh:
            for r in csv.DictReader(fh):
                if r['target_module'] == MOD:
                    out.add((r['writer_module'], int(r['writer_offset'], 16),
                             int(r['target_offset'], 16), int(r['width'])))
    return sorted(out)


def check_coverage(u, executed: set[int]):
    left = sorted(o for o in executed if o not in u.insns)
    if left:
        raise Fail(f'COVERAGE: {len(left)} executed starts not decoded: '
                   + ' '.join(f'{o:05X}' for o in left[:20]))


def check_indirect(u, rows: list[dict], ev: dict[int, set[int]]) -> list[int]:
    sites = set(S.indirect_sites(u))
    by = {int(r['offset'], 16): r for r in rows if r['module'] == MOD}
    stale = sorted(set(by) - sites)
    if stale:
        raise Fail('INDIRECT: rows at no decoded indirect site: ' + ' '.join(f'{o:05X}' for o in stale))
    for off in sorted(sites):
        tr = ev.get(off, set())
        if off in by:
            missing = tr - S.targets_of(by[off])
            if missing:
                raise Fail(f'INDIRECT: {MOD}+{off:05X}: traced {S.fmt(missing)} not in its row')
        elif off not in DISPATCHED:
            raise Fail(f'INDIRECT: {MOD}+{off:05X} has no row and is no audited dispatcher exit')
        elif tr:
            raise Fail(f'INDIRECT: {MOD}+{off:05X}: traced {S.fmt(tr)} without a row')
    return sorted(o for o in sites if not ev.get(o))


def insn_bytes(u) -> dict[int, int]:
    """Byte -> the decoded instruction start that holds it."""
    out = {}
    for off, i in u.insns.items():
        for b in range(off, off + i.size):
            out[b] = off
    return out


def check_writes(writes, held: dict[int, int], operands) -> dict[str, int]:
    counts = {'loader': 0, 'ring': 0, 'vector': 0, 'operand': 0}
    for wm, wo, t, width in writes:
        span = range(t, t + width)
        if (wm, wo) == STUB:
            counts['loader'] += 1
            continue
        if t >= CODE_END:
            continue
        if wm != MOD:
            raise Fail(f'WRITES: {wm}+{wo:05X} writes code at {t:05X}')
        if RING[0] <= t and t + width - 1 <= RING[1]:
            if wo not in RING_WRITERS:
                raise Fail(f'WRITES: the ring at {t:05X} written by {wo:05X}, no ring writer')
            kind = 'ring'
        elif VECTOR[0] <= t and t + width - 1 <= VECTOR[1]:
            if wo not in VECTOR_WRITERS:
                raise Fail(f'WRITES: the saved vector at {t:05X} written by {wo:05X}')
            kind = 'vector'
        else:
            row = next((r for r in operands if r[0] <= t and t + width - 1 <= r[1]), None)
            if row is None:
                raise Fail(f'WRITES: {wo:05X} writes {t:05X}+{width}, in no classified kind')
            if wo not in row[2]:
                raise Fail(f'WRITES: the operand {row[0]:05X} written by {wo:05X}, not its writer')
            kind = 'operand'
        if kind != 'operand' and any(b in held for b in span):
            raise Fail(f'WRITES: {wo:05X} writes {t:05X}, a byte of the instruction at '
                       f'{held[next(b for b in span if b in held)]:05X}')
        counts[kind] += 1
    return counts


def fingerprint() -> list[tuple[str, int, str]]:
    out = []
    for name in SYNC_FILES:
        data = (GEN / name).read_bytes()
        out.append((name, data.count(b'\n') - 1, hashlib.sha256(data).hexdigest()))
    return out


def check_sync(got, frozen):
    if got != frozen:
        raise Fail('SYNC SET: build/gen differs from manifest/sync-set.tsv: '
                   + '; '.join(f'{n} {c} rows {h[:12]}' for n, c, h in got)
                   + ' (a deliberate change: --freeze, and re-record every long reference)')


def read_frozen():
    if not SYNC.exists():
        raise Fail('SYNC SET: no manifest/sync-set.tsv (--freeze)')
    with SYNC.open() as f:
        return [(r['file'], int(r['rows']), r['sha256']) for r in csv.DictReader(f, delimiter='\t')]


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--freeze', action='store_true', help='write manifest/sync-set.tsv from build/gen')
    ap.add_argument('--plant', action='store_true', help='also run the planted defects')
    a = ap.parse_args()
    for name in SYNC_FILES:
        if not (GEN / name).exists():
            raise Fail(f'no build/gen/{name}: run make gen')
    if a.freeze:
        with SYNC.open('w') as f:
            f.write('file\trows\tsha256\n')
            for n, c, h in fingerprint():
                f.write(f'{n}\t{c}\t{h}\n')
        print(f'froze {SYNC.relative_to(ROOT)}')
    u = cfg.build()[MOD]
    executed = M.executed(M.runs()).get(MOD, set())
    check_coverage(u, executed)
    rows = S.read_rows()
    ev = S.edges()
    untraced = check_indirect(u, rows, ev)
    writes = code_writes()
    held = insn_bytes(u)
    operands = operand_rows()
    counts = check_writes(writes, held, operands)
    got, frozen = fingerprint(), read_frozen()
    check_sync(got, frozen)
    print(f'coverage: {len(executed)} executed starts, all decoded ({len(u.insns)} decoded)')
    print(f'indirect: {len(S.indirect_sites(u))} sites, {len(rows)} rows; no traced target in TD3.EXE: '
          + ' '.join(f'{o:05X}' for o in untraced))
    print('writes: ' + ', '.join(f'{k} {n}' for k, n in counts.items())
          + f' distinct (writer, target) rows from {len(M.runs())} traces')
    print('sync set: ' + ', '.join(f'{n} {c} rows' for n, c, _ in got) + ' as frozen')
    if a.plant:
        site = next(o for o in S.indirect_sites(u) if ev.get(o) and any(
            int(r['offset'], 16) == o for r in rows))
        ring_w = next(w for w in writes if w[0] == MOD and RING[0] <= w[2] <= RING[1])
        insn_at = next(o for o in sorted(u.insns) if o not in range(RING[0], RING[1] + 1)
                       and not any(r[0] <= o <= r[1] for r in operands))
        plants = {
            'an executed start not decoded': lambda: check_coverage(u, executed | {0x1BB6F}),
            'a traced target outside its row': lambda: check_indirect(
                u, rows, {**ev, site: ev[site] | {0x00001}}),
            'a row at no indirect site': lambda: check_indirect(
                u, rows + [dict(rows[0], offset='00000')], ev),
            'a ring write by an unknown writer': lambda: check_writes(
                writes + [(MOD, 0x01234, ring_w[2], 2)], held, operands),
            'a code write in no classified kind': lambda: check_writes(
                writes + [(MOD, 0x120A4, insn_at, 1)], held, operands),
            'an instruction decoded inside the ring': lambda: check_writes(
                writes, {**held, ring_w[2]: ring_w[2]}, operands),
            'a changed poll point': lambda: check_sync(
                [(got[0][0], got[0][1] + 1, got[0][2])] + got[1:], frozen),
        }
        for what, f in plants.items():
            try:
                f()
            except Fail as e:
                print(f'planted {what}: failed as it must ({e})')
            else:
                raise Fail(f'THE PLANTED DEFECT PASSED: {what}')
    print('STATIC MAP PASS')


if __name__ == '__main__':
    try:
        main()
    except (Fail, S.Fail) as e:
        sys.exit(f'STATIC MAP FAIL: {e}')
