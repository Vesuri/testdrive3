#!/usr/bin/env python3
"""The drawing's seam in the driving pass (open work 2a and 2b): make render-seam.

Reads pass maps (tools/pass_map.py --dgroup, the host image's free run: every guest access
attributed to its call path, DGROUP kept at every pass head) and the drawing calls declared in
annotations/render-calls.csv (call paths as the pass map names them: the site's image offset
under each caller; every other call of the pass is the world's). It reports the drawing's
inputs, the bytes a drawing call reads that a world call wrote, and its side effects, the
bytes a drawing call writes that a world call reads later, as DGROUP offsets (linear
otherwise), each with its writer, its reader and how many of the kept heads it changed on.

The stack is left out: DGROUP below the SP at the pass head down to the main level's lowest SP
less 100h for an interrupt's frames (transient; SS equal to DS is checked at every head), and the interrupt delivery's
frame at linear B7FFAh-B7FFFh, read only by the interrupts.

RENDER SEAM PASS needs, in every map: DGROUP where the race clock's count DGROUP:B6BC
(0EA0:00D2, one count a pass) is written under 07AFA/156B0 in every pass; SS equal to DS at
every head; the frame buffer (the large ranges the frame copy 07B45 reads outside VRAM) and
VRAM written by drawing calls only, a tick draw (role tick: a world call that draws to VRAM
itself) also writing VRAM, and the frame buffer only where the pass's drawing overwrites it
before the copy (scratch); every byte of an input or a side effect inside a
region listed for its writer (and reader) in annotations/render-inputs.csv or
annotations/render-effects.csv, and every listed region seen in some window (passes 150-157,
118-129 (the red car close ahead, its drawing's own regions), 420-431 (a stretch load at 425),
400-407 and 1050-1057: the early drive, the car under way and the heaviest stretch; 380-403
with left held at passes 380-395 (its press and release), 460-467 with right held from pass 380, its message box
in pass 465, and 940-947 with right held, the other cars' records in use). --plant NAME moves one declared drawing call to the world (the projection
0E0A:384B at 11472) or a tick draw to the plain world (the message 0AA70), or leaves the
background 0E0A:363B out of the overwrites (scratch), which these checks must catch.
"""
from __future__ import annotations

import argparse
import collections
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WINDOWS = ('150', 'near-118', 'load-420', '400', '1050', 'left-380', 'right-460',
           'right-940')  # the Makefile's render-seam windows
MAPS = [ROOT / f'tmp/work/pass-map/map-{w}.json' for w in WINDOWS]
CALLS = ROOT / 'annotations/render-calls.csv'
INPUTS = ROOT / 'annotations/render-inputs.csv'
EFFECTS = ROOT / 'annotations/render-effects.csv'
DGROUP = 0x2C120                      # the load segment 105Bh + DGROUP 1BB7h (checked below)
VRAM = (0xA0000, 0xAFFFF)
IRQ_FRAME = (0xB7FFA, 0xB7FFF)
IRQS = ('irq0', 'irq1')
IRQ_DEPTH = 0x100
CLOCK = ('07AFA/156B0', 0xB6BC)
PLANTS = {'projection': '07AFA/1576C/11472', 'message': '07AFA/156C5/0AA70',
          'scratch': '07AFA/1576C/11482'}   # scratch: the background left out of the overwrites
UNCOUNTED = set()                     # drawing calls whose writes do not count as overwrites


def expand(rs):
    s = set()
    for a, b in rs:
        s.update(range(a, b + 1))
    return s


def runs(s):
    r = []
    for x in sorted(s):
        if r and x == r[-1][1] + 1:
            r[-1][1] = x
        else:
            r.append([x, x])
    return r


def name(a):
    return f'{a - DGROUP:04X}' if DGROUP <= a < DGROUP + 0x10000 else f'L{a:05X}'


def fmt(s, most=40):
    out = [name(a) + (f'+{b - a + 1}' if b > a else '') for a, b in runs(s)]
    return ' '.join(out[:most]) + (f' ... ({len(out)} runs)' if len(out) > most else '')


def top(path, depth=3):
    return '/'.join(path.split('/')[:depth])


def load_calls(plant):
    """(frame calls, tick draws): the drawing calls a frame runs, and the world calls that also
    draw (to VRAM, kept in the tick)."""
    with open(CALLS) as f:
        rows = list(csv.DictReader(f))
    frame = [r['path'] for r in rows if r['role'] == 'frame']
    tick = [r['path'] for r in rows if r['role'] == 'tick']
    if plant == 'scratch':
        UNCOUNTED.add(PLANTS[plant])
    elif plant:
        (frame if PLANTS[plant] in frame else tick).remove(PLANTS[plant])
    return tuple(frame), tuple(tick)


def load_list(path):
    """(writer, reader or '', DGROUP offset or Lnnnnn, size) rows."""
    with open(path) as f:
        return [r for r in csv.DictReader(f)]


def addr(text):
    return int(text[1:], 16) if text.startswith('L') else DGROUP + int(text, 16)


def under(p, calls):
    return any(p == d or p.startswith(d + '/') for d in calls)


def measure(m, draw, tick):
    is_draw = lambda p: under(p, draw)
    bad = []
    passes = m['passes']
    heads = m['heads']
    if len(heads) != len(passes):
        bad.append(f'{len(heads)} heads kept for {len(passes)} passes')
    for k, h in enumerate(heads):
        if not h['ss_is_ds']:
            bad.append(f'pass {k}: SS is not DS at the head')
    for k, p in enumerate(passes):
        if DGROUP + CLOCK[1] not in expand(p.get(CLOCK[0], {}).get('w', [])):
            bad.append(f'pass {k}: the race clock DGROUP:{CLOCK[1]:04X} not written under '
                       f'{CLOCK[0]} (DGROUP not at linear {DGROUP:05X}h?)')
    # The frames below the head's SP: down to the main level's lowest SP and an interrupt's
    # frames under it (IRQ_DEPTH).
    sp = min(h['sp'] for h in heads)
    low = min(h.get('sp_min', h['sp']) for h in heads) - IRQ_DEPTH
    stack = set(range(DGROUP + low, DGROUP + sp))
    stack |= set(range(IRQ_FRAME[0], IRQ_FRAME[1] + 1))
    # The frame buffer: the frame copy's large reads outside VRAM.
    fb = set()
    for p in passes:
        for a, b in p['07B45']['r']:
            if b - a >= 1000 and not (VRAM[0] <= a <= VRAM[1]):
                fb.update(range(a, b + 1))
    if not fb:
        bad.append('no frame buffer: the frame copy read no large range')
    screen = fb | set(range(VRAM[0], VRAM[1] + 1))
    for k, p in enumerate(passes):
        drawn = set()
        for q, v in p.items():
            if is_draw(q) and not q.startswith('07B45') and not under(q, UNCOUNTED):
                drawn |= expand(v['w'])
        for q, v in p.items():
            if is_draw(q) or q in IRQS:
                continue
            own = expand(v['w'])
            if under(q, tick):
                own -= set(range(VRAM[0], VRAM[1] + 1))
                own -= fb & drawn
            for c, cv in p.items():
                if c.startswith(q + '/' if q else '') and c != q and c.count('/') == (q.count('/') + 1 if q else 0):
                    own -= expand(cv['w'])
            hit = own & screen
            if hit:
                bad.append(f'pass {k}: world call {q or "(main)"} writes the screen: {fmt(hit, 6)}')
    ins, outs, gaps = collections.defaultdict(set), collections.defaultdict(set), collections.defaultdict(set)
    for a, b, gap, rs in m['edges']:
        s = expand(rs) - stack
        if not s:
            continue
        if is_draw(b) and not is_draw(a):
            ins[top(a)] |= s
            gaps[top(a)].add(gap)
        if is_draw(a) and not is_draw(b):
            outs[(top(a), top(b))] |= s
            gaps[(top(a), top(b))].add(gap)
    changed = collections.Counter()
    dg = [bytes.fromhex(h['dgroup']) for h in heads if 'dgroup' in h]
    for x, y in zip(dg, dg[1:]):
        for i in range(0x10000):
            if x[i] != y[i]:
                changed[DGROUP + i] += 1
    return bad, ins, outs, gaps, changed, len(dg)


def listed(rows, key):
    """{key: [(row, set of its bytes)]}"""
    out = collections.defaultdict(list)
    for r in rows:
        a = addr(r['offset'])
        out[key(r)].append((r, set(range(a, a + int(r['size'])))))
    return out


def check(found, want, what, file):
    """Every byte found inside a listed region of its key; every listed region seen."""
    bad = []
    for k, s in found.items():
        extra = s - set().union(*[b for _, b in want.get(k, [])])
        if extra:
            bad.append(f'{what} {k} outside {file.name}: {fmt(extra, 8)}')
    for k, rows in want.items():
        for r, b in rows:
            if not b & found.get(k, set()):
                bad.append(f'listed {what} {k} {r["offset"]}+{r["size"]} not seen in any window')
    return bad


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('maps', nargs='*', type=Path, default=MAPS)
    ap.add_argument('--plant', choices=PLANTS)
    ap.add_argument('--quiet', action='store_true')
    a = ap.parse_args()
    draw, tick = load_calls(a.plant)
    want_in = listed(load_list(INPUTS), lambda r: r['writer'])
    want_out = listed(load_list(EFFECTS), lambda r: (r['writer'], r['reader']))
    found_in, found_out = collections.defaultdict(set), collections.defaultdict(set)
    bad = []
    for path in a.maps:
        m = json.loads(path.read_text())
        b, ins, outs, gaps, changed, kept = measure(m, draw, tick)
        bad += [f'{path.name}: {x}' for x in b]
        if not a.quiet:
            print(f'== {path.name}: passes {m["start"]}-{m["start"] + len(m["passes"]) - 1}, '
                  f'{kept} heads kept')
            for w, s in sorted(ins.items(), key=lambda kv: -len(kv[1])):
                ch = sum(1 for x in s if changed[x])
                g = ','.join(map(str, sorted(gaps[w])))
                print(f'  input  {w:24} gap {g:5}: {len(s):4} bytes, {ch:4} changing: {fmt(s)}')
            for k, s in sorted(outs.items(), key=lambda kv: -len(kv[1])):
                g = ','.join(map(str, sorted(gaps[k])))
                print(f'  effect {k[0]:24} -> {k[1] or "(main)":14} gap {g:5}: {len(s):3} bytes: {fmt(s)}')
        for w, s in ins.items():
            found_in[w] |= s
        for k, s in outs.items():
            found_out[k] |= s
    bad += check(found_in, want_in, 'input from', INPUTS)
    bad += check(found_out, want_out, 'side effect', EFFECTS)
    if bad:
        print('RENDER SEAM FAIL' + (f' (plant {a.plant})' if a.plant else '') + ':\n  ' + '\n  '.join(bad[:16]))
        return 1
    print(f'RENDER SEAM PASS: {len(draw)} drawing calls ({len(tick)} drawing in the tick), {sum(map(len, found_in.values()))} input '
          f'bytes, {sum(map(len, found_out.values()))} side-effect bytes')
    return 0


if __name__ == '__main__':
    sys.exit(main())
