#!/usr/bin/env python3
"""The frame calls (annotations/frame-calls.csv): the far calls whose callee stores to A000h.

The port publishes a frame at the outermost return of a frame call (docs/design.md, the
drawn-frame model; port_config.h RT_FRAME_DRAWN): the translator brackets each row's call
with rt_vdrv_depth and rt_vdrv_return, and the runtime stops on a store to A000h outside
every bracket (rt_vram_stray). The writers are the instructions the reference traces saw
store to A000h (trace/vga.csv, TD3.EXE rows). A far call's callee body is what the
translator's own control flow (translator/emit.py Program.succ: the direct targets, the
resolved tables of annotations/indirect.csv) reaches from its targets without leaving
through a return or entering another far call's callee (its own row, nested in this one); a
near call is followed into its callee and on at its return address. Static flow covers the
calls the reference routes never took.

Checks: every traced writer lies in the body of at least one row's callee; every row is a
far call (the translator's own check) whose callee body holds a writer; the file is what the
derivation gives (--write rewrites it). --plant also checks that dropping the rows of one writer, a row at an
instruction that is no far call, and a row whose callee draws nothing each fail.
"""
from __future__ import annotations

import argparse
import csv
import glob
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from translator import emit, image  # noqa: E402

MOD = 'TD3.EXE'
RUNS = ROOT / 'tmp/dos/runs'
OUT = ROOT / 'annotations/frame-calls.csv'
FIELDS = ('module', 'offset', 'reason')
RETURNS = {'ret', 'retf', 'iret'}


class Fail(Exception):
    pass


def traced():
    """Writers to A000h (trace/vga.csv, every run) and the program's flow: offset -> the
    offsets control reaches next (a far call's: its callees; a near call's: its callee and
    its return site; a return's: none)."""
    writers = set()
    for f in sorted(glob.glob(str(RUNS / '*/trace/vga.csv'))):
        for r in csv.DictReader(open(f)):
            if r['direction'] == 'write' and r['source_module'] == MOD:
                writers.add(int(r['source_offset'], 16))
    if not writers:
        raise Fail('FRAME CALLS / NO TRACED WRITERS (make ref)')
    p = emit.Program()
    edges = {}
    for (m, o), ss in p.succ.items():
        if m != MOD:
            continue
        i = p.units[MOD].insns[o]
        nxt = {x[1] for x in ss if isinstance(x, tuple) and x[0] == MOD}
        if i.op == 'call':
            nxt.add(o + i.size)
        edges[o] = nxt
    return writers, edges, p.units[MOD]


def body(u, entry: int, edges) -> set[int]:
    seen, todo = set(), [entry]
    while todo:
        o = todo.pop()
        if o in seen or o not in u.insns:
            continue
        seen.add(o)
        i = u.insns[o]
        if i.op in RETURNS:
            continue
        if i.op == 'callf':
            todo.append(o + i.size)            # the nested callee is its own row
            continue
        todo.extend(edges.get(o, ()))          # a near call: its callee and return site
    return seen


def derive(u, writers, edges) -> list[dict]:
    rows = []
    for o in sorted(u.insns):
        i = u.insns[o]
        if i.op != 'callf':
            continue
        targets = {t for t in edges.get(o, ()) if t != o + i.size}
        drawn = set()
        for t in targets:
            drawn |= body(u, t, edges) & writers
        if drawn:
            rows.append({'module': MOD, 'offset': f'{o:05X}',
                         'reason': 'callee stores to A000h at ' + ' '.join(f'{w:05X}' for w in sorted(drawn))})
    return rows


def check(u, rows, writers, edges) -> list[str]:
    problems, covered = [], set()
    for r in rows:
        o = int(r['offset'], 16)
        i = u.insns.get(o)
        if r['module'] != MOD or i is None or i.op != 'callf':
            problems.append(f'FRAME CALLS / {r["module"]}+{r["offset"]} IS NO FAR CALL')
            continue
        drawn = set()
        for t in edges.get(o, ()):
            if t != o + i.size:
                drawn |= body(u, t, edges) & writers
        if not drawn:
            problems.append(f'FRAME CALLS / {MOD}+{o:05X}: ITS CALLEE STORES NOTHING TO A000h')
        covered |= drawn
    for w in sorted(writers - covered):
        problems.append(f'FRAME CALLS / THE WRITER {MOD}+{w:05X} IS IN NO FRAME CALL\'S CALLEE')
    return problems


def read_rows() -> list[dict]:
    if not OUT.exists():
        return []
    return [dict(r) for r in csv.DictReader(OUT.open())]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--write', action='store_true')
    ap.add_argument('--plant', action='store_true')
    a = ap.parse_args()
    try:
        writers, edges, u = traced()
        want = derive(u, writers, edges)
        if a.write:
            with OUT.open('w', newline='') as f:
                w = csv.DictWriter(f, FIELDS, lineterminator='\n')
                w.writeheader()
                w.writerows(want)
        got = read_rows()
        problems = check(u, got, writers, edges)
        if got != want:
            problems.append(f'FRAME CALLS / {OUT.relative_to(ROOT)} IS NOT THE DERIVATION (--write)')
        if a.plant:
            nofar = next(o for o in sorted(u.insns) if u.insns[o].op != 'callf')
            quiet = next((o for o in sorted(u.insns) if u.insns[o].op == 'callf'
                          and f'{o:05X}' not in {r['offset'] for r in want}
                          and any(t != o + u.insns[o].size for t in edges.get(o, ()))), None)
            first = min(writers)
            plants = {'dropped rows': [r for r in want if f'{first:05X}' not in r['reason'].split()],
                      'no far call': want + [{'module': MOD, 'offset': f'{nofar:05X}', 'reason': ''}]}
            if quiet is not None:
                plants['callee draws nothing'] = want + [{'module': MOD, 'offset': f'{quiet:05X}', 'reason': ''}]
            for name, rows in plants.items():
                caught = check(u, rows, writers, edges)
                print(f'plant {name}: {"caught: " + caught[0] if caught else "MISSED"}')
                if not caught:
                    problems.append(f'FRAME CALLS / PLANT {name.upper()} MISSED')
            if quiet is None:
                problems.append('FRAME CALLS / NO QUIET FAR CALL TO PLANT')
    except Fail as e:
        print(e)
        return 1
    for p in problems:
        print(p)
    if problems:
        print('FRAME CALLS FAIL')
        return 1
    print(f'FRAME CALLS PASS: {len(want)} rows cover the {len(writers)} traced writers')
    return 0


if __name__ == '__main__':
    sys.exit(main())
