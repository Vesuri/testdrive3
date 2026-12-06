#!/usr/bin/env python3
"""Gate 4, the lowering half: the 68020 code against the original on Unicorn 68020, then
its sabotage plants: make m68k-diff.

tests/m68k_diff.py's four corpora (forms, space, boundary, blocks; the same seeds as
tests/x86_diff.py) and tests/m68k_blocks.py over every executed block of the generated
program run in $AMIGA_JOBS shards each, every process at nice 10 bounded by CPU time; the
boundary shard records its x86 side (tmp/test/x86-side-boundary.pkl), which
tests/m68k_sabotage.py's plants reuse. M68K DIFF PASS needs every shard with no mismatch
and every plant whose target the program holds caught (a plant whose planted text is
unchanged is deferred and named).
"""
from __future__ import annotations

import os
import resource
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CPU_SECONDS = 5400
RECORD = ROOT / 'tmp/test/x86-side-boundary.pkl'


def limit():
    resource.setrlimit(resource.RLIMIT_CPU, (CPU_SECONDS, CPU_SECONDS + 5))
    os.nice(10)


def job(args: list[str]) -> tuple[list[str], int, str]:
    p = subprocess.run([sys.executable, *args], capture_output=True, text=True, preexec_fn=limit,
                       cwd=ROOT)
    return args, p.returncode, p.stdout + p.stderr


def main() -> int:
    n = int(os.environ['AMIGA_JOBS'])
    RECORD.parent.mkdir(parents=True, exist_ok=True)
    jobs = [['tests/m68k_diff.py', '--only', 'boundary', '--shard', '0/1', '--record', str(RECORD)]]
    jobs += [['tests/m68k_diff.py', '--only', 'forms,space,blocks', '--shard', f'{k}/{n}']
             for k in range(n)]
    jobs += [['tests/m68k_blocks.py', '--shard', f'{k}/{n}'] for k in range(n)]
    with ThreadPoolExecutor(n) as pool:
        results = list(pool.map(job, jobs))
    bad = 0
    for args, rc, out in results:
        lines = [l for l in out.splitlines()
                 if l.startswith(('cases', 'shard', 'not compared', 'skipped')) or 'mismatches' in l]
        print(f'{" ".join(args[1:]) or args[0]} [{args[0]}]: status {rc}: ' + '; '.join(lines)[:600])
        if rc != 0:
            bad += 1
            print('\n'.join(out.splitlines()[-40:]))
    if bad:
        print(f'M68K DIFF FAIL: {bad} of {len(jobs)} runs')
        return 1
    _, rc, out = job(['tests/m68k_sabotage.py'])
    print(out, end='')
    if rc != 0:
        print('M68K DIFF FAIL: a sabotage plant passed unnoticed')
        return 1
    print('M68K DIFF PASS')
    return 0


if __name__ == '__main__':
    sys.exit(main())
