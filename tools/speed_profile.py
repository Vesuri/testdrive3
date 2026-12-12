#!/usr/bin/env python3
"""The speed work's matched workload (open work 3; make speed-profile): amiga/speed.gdb's
scripted drive on a1200-030 with the MMU off, 450 fields profiled by aprof, then the frames
drawn (the drawing 0E0A:76D4, T_15774, a call a drawn frame), the world's steps (T_1568B) and
the routines' inclusive shares (each call tree node counted at its outermost instance of the
symbol), then their own (self) shares. An instrument, not a gate: it fails only when the run
does not complete or a crash (the crash's tick delays) falls in the window.

  tools/speed_profile.py [--exe DIR] [--name NAME] [--top N]
  tools/speed_profile.py --profile FILE --off HEX [--exe DIR] [--top N]

DIR holds Td3.exe and Td3.elf (default amiga/out); the profile is kept as
tmp/work/speed-NAME.txt (default speed.txt), and the run prints its relocation (TD3_SPEED_OFF,
po_tick's address) for a later --profile reading of it."""
import argparse
import collections
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

from amigaxdev.aprof import parse_profile

REPO = Path(__file__).resolve().parent.parent
FIELDS = 450


def symbols(elf):
    out = subprocess.run(['m68k-amiga-elf-objdump', '-t', str(elf)], capture_output=True, text=True,
                         check=True).stdout
    syms = {}
    for line in out.splitlines():
        f = line.split()
        if len(f) >= 5 and ('.text' in f[-3] or f[-3] == 'code') and re.fullmatch('[0-9a-f]{8}', f[0]):
            syms.setdefault(int(f[0], 16), f[-1])
    return syms


def inclusive(profile, elf, off):
    header, _pcs, nodes = parse_profile(profile.read_text())
    syms = symbols(elf)
    delta = off - {n: a for a, n in syms.items()}['po_tick']
    name_at = {a + delta: n for a, n in syms.items()}
    children = collections.defaultdict(list)
    for n, v in nodes.items():
        if n:
            children[v[0]].append(n)
    incl = {}
    order = [0]
    for n in order:
        order.extend(children[n])
    for n in reversed(order):
        incl[n] = nodes[n][3] + sum(incl[c] for c in children[n])
    agg, calls, own = collections.Counter(), collections.Counter(), collections.Counter()
    stack = [(0, frozenset())]
    while stack:
        n, above = stack.pop()
        name = name_at.get(nodes[n][1], '?%x' % nodes[n][1]) if n else 'ROOT'
        if n:
            calls[name] += nodes[n][4]
            own[name] += nodes[n][3]
            if name not in above:
                agg[name] += incl[n]
        for c in children[n]:
            stack.append((c, above | {name}))
    return header['units'], agg, calls, own


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--exe', type=Path, default=REPO / 'amiga/out')
    ap.add_argument('--name', default='')
    ap.add_argument('--top', type=int, default=30)
    ap.add_argument('--profile', type=Path, help='a saved profile, read without a run')
    ap.add_argument('--off', help="with --profile, its run's TD3_SPEED_OFF")
    a = ap.parse_args()
    exe, elf = (a.exe / 'Td3.exe').resolve(), (a.exe / 'Td3.elf').resolve()
    if a.profile:
        report(a.profile, elf, int(a.off, 16), a.top)
        return 0
    out = REPO / 'tmp/work/speed.txt'
    out.parent.mkdir(parents=True, exist_ok=True)
    out.unlink(missing_ok=True)
    env = dict(os.environ, TD3_ELF=str(elf), FSUAE=os.environ['FSUAE_APROF'], WINDOW='none',
               AMIGA_SETUP='a1200-030', EXTRA_ARGS='--uae_mmu_model=0')
    run = subprocess.run([sys.executable, str(REPO / 'tools/gate_launch.py'), './debug.sh', 'speed.gdb', str(exe)],
                         cwd=REPO / 'amiga', env=env, capture_output=True, text=True)
    log = run.stdout + run.stderr
    m = re.search(r'TD3_SPEED_OFF ([0-9a-f]+)', log)
    before = re.search(r'TD3_SPEED_BEFORE delays (\d+)', log)
    after = re.search(r'TD3_SPEED_AFTER delays (\d+)', log)
    if not (m and before and after and 'TD3_SPEED_DONE' in log and out.exists()):
        print(log[-3000:])
        print('SPEED PROFILE FAIL: the run did not complete')
        return 1
    if before.group(1) != after.group(1):
        print(f'SPEED PROFILE FAIL: a crash in the window (tick delays {before.group(1)} -> {after.group(1)})')
        return 1
    if a.name:
        shutil.copy(out, REPO / f'tmp/work/speed-{a.name}.txt')
    print(f'TD3_SPEED_OFF {m.group(1)}')
    report(out, elf, int(m.group(1), 16), a.top)
    return 0


def report(profile, elf, off, top):
    total, agg, calls, own = inclusive(profile, elf, off)
    drawn, steps = calls['T_15774'], calls['T_1568B']
    print(f'TD3_SPEED frames {drawn} in {FIELDS} fields ({drawn * 50 / FIELDS:.2f} a second), '
          f'world steps {steps}, units {total}')
    for name, u in agg.most_common(top):
        print(f'{100 * u / total:6.2f}%  {calls[name]:8d} calls  {name}')
    print('self:')
    for name, u in own.most_common(top):
        print(f'{100 * u / total:6.2f}%  {calls[name]:8d} calls  {name}')


if __name__ == '__main__':
    sys.exit(main())
