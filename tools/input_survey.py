#!/usr/bin/env python3
"""The drawing's inputs over long routes (open work 2f): make input-survey.

The host image (build/host/td3.elf, `make host`) run freely as tools/host_play.py runs it
(IRQ0 by instruction count, the frame cap on), with host-play's route and one of ROUTES'
additions, reading every region of annotations/render-inputs.csv at each visit of the
driving loop's head T_0794A from pass FIRST to the route's last: the passes where its bytes
differ from the head before. `--route NAME` writes tmp/work/input-survey/NAME.json.

`--check` reads every route's file and compares annotations/render-inputs.csv's `survey`
column (`route:changes` pairs, `-` for none): each row's counts must equal the measured
ones on every route, so the class a row takes from the survey is reproducible; a row classed
`unseen` must not change on any route. Prints INPUT SURVEY PASS. `--plant` measures one
row (the first with changes) 100h further on: it must fail.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tools'))
import host_play  # noqa: E402
import uc as U  # noqa: E402

DGROUP = 0x2C120
HEAD = 'T_0794A'
FIRST = 100
# name: (keys added to host-play's route, the last pass): the left hold ends in a crash at
# pass 609 (the crash box with the lives left), after which the loop waits for a key.
ROUTES = {'straight': ('', 4000), 'right': (',T_0794A#380=right+', 4000),
          'left': (',T_0794A#380=left+', 609)}
INPUTS = ROOT / 'annotations/render-inputs.csv'
OUT = ROOT / 'tmp/work/input-survey'


def linear(o: str) -> int:
    return int(o[1:], 16) if o.startswith('L') else DGROUP + int(o, 16)


def rows():
    with open(INPUTS) as f:
        return list(csv.DictReader(f))


def survey(keys: str, route: str, plant: str | None) -> dict:
    extra, last = ROUTES[route]
    regs = [(f'{r["writer"]} {r["offset"]}', linear(r['offset']) + (0x100 if plant == f'{r["writer"]} {r["offset"]}' else 0),
             int(r['size'])) for r in rows()]
    h = host_play.Host(host_play.ELF, host_play.TREE, 40_000)
    S = {'n': 0, 'prev': {}, 'ch': {k: [] for k, _, _ in regs}}

    @U.CODE_CB
    def head(uc, addr, size, user):
        S['n'] += 1
        if S['n'] < FIRST:
            return
        g = h.guest(0, host_play.GUEST_BYTES)
        for k, a, n in regs:
            v = bytes(g[a:a + n])
            if k in S['prev'] and S['prev'][k] != v:
                S['ch'][k].append(S['n'])
            S['prev'][k] = v

    h.e.hook_range(U.HOOK_CODE, head, h.syms[HEAD], h.syms[HEAD])
    h.hooks = getattr(h, 'hooks', []) + [head]
    h.run([tuple(k.split('=', 1)) for k in (keys + extra).split(',') if k], f'{HEAD}#{last}',
          40_000_000_000)
    if not h.reached:
        raise SystemExit(f'INPUT SURVEY FAIL: {route}: {HEAD}#{last} not reached '
                         f'({h.stop_why or "budget spent"})')
    return {'route': route, 'first': FIRST, 'last': last, 'changes': S['ch']}


def check(plant_files: dict | None = None) -> list[str]:
    got = {}
    for route in ROUTES:
        p = OUT / f'{route}.json'
        if plant_files and route in plant_files:
            p = plant_files[route]
        if not p.exists():
            return [f'{p.name} missing: run --route {route}']
        got[route] = json.loads(p.read_text())['changes']
    bad = []
    for r in rows():
        k = f'{r["writer"]} {r["offset"]}'
        want = {}
        if r['survey'] != '-':
            want = {a: int(b) for a, b in (x.split(':') for x in r['survey'].split())}
        for route in ROUTES:
            n = len(got[route].get(k, []))
            if n != want.get(route, 0):
                bad.append(f'{k}: {n} changes on {route}, the list says {want.get(route, 0)}')
        if r['class'] == 'unseen' and want:
            bad.append(f'{k}: classed unseen but changes on {", ".join(want)}')
    return bad


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--keys', required=True, help="host-play's key script")
    ap.add_argument('--route', choices=ROUTES)
    ap.add_argument('--check', action='store_true')
    ap.add_argument('--plant', action='store_true')
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    if a.route:
        plant = None
        if a.plant:
            plant = next(f'{r["writer"]} {r["offset"]}' for r in rows() if r['survey'] != '-')
        m = survey(a.keys, a.route, plant)
        dest = OUT / (f'{a.route}-plant.json' if a.plant else f'{a.route}.json')
        dest.write_text(json.dumps(m))
        print(f'input survey {a.route}: passes {FIRST}-{m["last"]}, '
              f'{sum(1 for v in m["changes"].values() if v)} regions changing')
    if a.check:
        files = None
        if a.plant:
            files = {r: OUT / f'{r}-plant.json' for r in ROUTES if (OUT / f'{r}-plant.json').exists()}
        bad = check(files)
        if bad:
            print('INPUT SURVEY FAIL' + (' (plant)' if a.plant else '') + ':')
            for b in bad[:40]:
                print('  ' + b)
            return 1
        print(f'INPUT SURVEY PASS: {len(rows())} regions over {", ".join(ROUTES)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
