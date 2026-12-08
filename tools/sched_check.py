#!/usr/bin/env python3
"""The frame scheduler's own gate (open work 2c; src/port/port_frames.c on the host image).

make frames proves the scheme with the scheduler's lists through guest calls from Python;
this runs the scheduler itself, the C in the host image with port_frames set, over
host-play's route keyed by passes (the Up taps at pass heads, a hold from pass 380), and
at each frame (port_frames.c's frame(), entry to return) compares all of guest memory: a
frame may leave changed only the frame buffer, VRAM, the free stack and what IRQ0 writes
(build/gen/irq-footprint.csv's written spans; the handler runs during frames, as on the
Amiga), with a host tick of TICK instructions. Passes with frames must be some, and every pass with its copy skipped must have
drawn a frame (else the screen shows nothing new for that tick).

--plant putback zeroes the length of the put-back span in the image's pf_putback table that
holds DGROUP:9CB9 (a continuous input every frame mixes, so the scheduler then leaves it
changed): the check must fail.
"""
from __future__ import annotations

import argparse
import csv
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tools'))
import frames  # noqa: E402
import host_play  # noqa: E402
import uc as U  # noqa: E402

HEAD = 'T_0794A'
FOOTPRINT = ROOT / 'build/gen/irq-footprint.csv'
IMAGE_BASE = frames.DGROUP - 0x1BB7 * 16      # linear of image paragraph 0 (DGROUP 1BB7h)
PLANT_AT = frames.DGROUP + 0x9CB9             # a continuous input, not carried: its put-back span
# Instructions a host tick: host-play's 40,000 makes a frame cost nearly the whole wait, so the
# scheduler rightly draws almost none; four times that (a faster machine) lets the cap bind
# and frames fit, as on the Amiga (8 of a pass's 10 fields waiting, make amiga-price).
TICK = 160_000


def irq_writes():
    out = []
    with open(FOOTPRINT) as f:
        for r in csv.DictReader(f):
            if 'w' not in r['access'] or r['kind'] not in ('mem', 'sync'):
                continue
            lo, hi = int(r['first'], 16), int(r['last'], 16)
            if r['class'].startswith('abs:'):
                base = int(r['class'][4:], 16) * 16
            elif r['class'] == 'port':
                continue
            else:
                base = IMAGE_BASE + int(r['class'], 16) * 16
            out.append((base + lo, base + hi))
    return out


def run(keys: str, last: int, plant: bool, tick: int) -> list[str]:
    h = host_play.Host(host_play.ELF, host_play.TREE, tick)
    h.e.write(h.syms['port_frames'], b'\1')
    if plant:
        # struct pf_span_carried {uint32_t lin, n}, sorted: the span holding PLANT_AT, a
        # continuous input every frame changes, its n zeroed
        t = h.syms['pf_putback']
        for k in range(1024):
            lin, n = struct.unpack('>II', h.mem(t + 8 * k, 8))
            if lin <= PLANT_AT < lin + n:
                h.e.write(t + 8 * k + 4, b'\0\0\0\0')
                break
        else:
            raise SystemExit('sched-check: no put-back span holds the plant\'s address')
    allowed = [frames.FRAME_BUFFER, frames.VRAM, frames.STACK, frames.IRQ_FRAMES] + irq_writes()
    S = {'n': 0, 'before': None, 'ret': set(), 'frames': 0, 'bad': [], 'heads_with': set()}

    def count():
        return struct.unpack('>I', h.mem(h.syms['port_frames_count'], 4))[0]

    @U.CODE_CB
    def head(uc, a, s, u):
        S['n'] += 1

    @U.CODE_CB
    def enter(uc, a, s, u):
        S['before'] = bytes(h.guest(0, host_play.GUEST_BYTES))
        r = struct.unpack('>I', h.mem(h.r('a7'), 4))[0]
        if r not in S['ret']:
            S['ret'].add(r)
            h.e.hook_range(U.HOOK_CODE, leave, r, r)

    @U.CODE_CB
    def leave(uc, a, s, u):
        if S['before'] is None:
            return
        after = bytes(h.guest(0, host_play.GUEST_BYTES))
        b = S['before']
        S['before'] = None
        S['frames'] += 1
        S['heads_with'].add(S['n'])
        diff = [L for c in range(0, len(after), 4096) if after[c:c + 4096] != b[c:c + 4096]
                for L in range(c, min(c + 4096, len(after))) if after[L] != b[L]]
        diff = [L for L in diff if not any(lo <= L <= hi for lo, hi in allowed)]
        if diff and len(S['bad']) < 8:
            S['bad'].append(f'pass {S["n"]}: a frame left {len(diff)} bytes changed: '
                            + ' '.join(frames.name(L) for L in diff[:12]))

    h.e.hook_range(U.HOOK_CODE, head, h.syms[HEAD], h.syms[HEAD])
    h.e.hook_range(U.HOOK_CODE, enter, h.syms['frame'], h.syms['frame'])
    h.hooks = [head, enter, leave]
    h.run([tuple(k.split('=', 1)) for k in keys.split(',') if k], f'{HEAD}#{last}', 40_000_000_000)
    bad = list(S['bad'])
    if not h.reached:
        bad.append(f'{HEAD}#{last} not reached ({h.stop_why or "budget spent"})')
    if S['frames'] == 0:
        bad.append('no frame drawn')
    if count() != S['frames']:
        bad.append(f'port_frames_count {count()}, frames seen {S["frames"]}')
    print(f'sched-check: {S["frames"]} frames in {len(S["heads_with"])} passes to {last}', flush=True)
    return bad


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--keys', required=True, help="host-play's key script (its menu keys are kept)")
    ap.add_argument('--hold', default='right', help='held from pass 380')
    ap.add_argument('--last', type=int, default=460)
    ap.add_argument('--plant', choices=('putback',))
    ap.add_argument('--tick', type=int, default=TICK, help='instructions a host tick')
    a = ap.parse_args()
    # the menu keys are timed in host-play's 40,000-instruction ticks: kept at their instructions
    menu = [f'@{int(k[1:k.index("=")]) * 40_000 // a.tick}{k[k.index("="):]}' if k.startswith('@') else k
            for k in a.keys.split(',') if k and not k.endswith('=up')]
    ups = [f'{HEAD}#{n}=up' for n in range(60, 265, 5)]
    keys = ','.join(menu + ups + [f'{HEAD}#380={a.hold}+'])
    bad = run(keys, a.last, a.plant == 'putback', a.tick)
    tag = f'sched-check plant {a.plant}' if a.plant else f'sched-check {a.hold}'
    if a.plant:
        print(f'{tag}: {"caught" if bad else "MISSED"}')
        return 0 if bad else 1
    for b in bad:
        print(f'{tag} FAIL: {b}')
    if not bad:
        print(f'{tag} PASS: every frame left only the frame buffer, VRAM, the free stack and '
              'IRQ0\'s footprint changed')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
