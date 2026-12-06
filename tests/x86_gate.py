#!/usr/bin/env python3
"""Gate 3: the x86 semantics differential over every corpus, sharded within $AMIGA_JOBS,
then its sabotage plants: make x86-diff.

tests/x86_diff.py's four corpora (forms: every instruction form the translator decodes in
TD3.EXE; space; boundary; blocks of game code) at their default sizes and seed run in
$AMIGA_JOBS shards, each a process at nice 10 bounded by CPU time. X86 DIFF PASS needs
every shard to finish with no mismatch and no undefined-flag read outside a block case, and
tests/x86_sabotage.py to catch every plant (it exits 1 when one passes unnoticed).
"""
from __future__ import annotations

import os
import resource
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CPU_SECONDS = 3600


def limit():
    resource.setrlimit(resource.RLIMIT_CPU, (CPU_SECONDS, CPU_SECONDS + 5))
    os.nice(10)


def shard(k: int, n: int) -> tuple[int, str]:
    p = subprocess.run([sys.executable, str(ROOT / 'tests/x86_diff.py'), '--shard', f'{k}/{n}'],
                       capture_output=True, text=True, preexec_fn=limit, cwd=ROOT)
    return p.returncode, p.stdout + p.stderr


def main() -> int:
    n = int(os.environ['AMIGA_JOBS'])
    with ThreadPoolExecutor(n) as pool:
        results = list(pool.map(lambda k: shard(k, n), range(n)))
    bad = 0
    for k, (rc, out) in enumerate(results):
        tail = [l for l in out.splitlines() if l.startswith(('cases', 'not compared', 'undefined',
                                                              'forms'))
                or 'mismatches' in l]
        print(f'shard {k}/{n}: status {rc}: ' + '; '.join(tail))
        if rc != 0:
            bad += 1
            print('\n'.join(out.splitlines()[-45:]))
    if bad:
        print(f'X86 DIFF FAIL: {bad} of {n} shards')
        return 1
    p = subprocess.run([sys.executable, str(ROOT / 'tests/x86_sabotage.py')], capture_output=True,
                       text=True, preexec_fn=limit, cwd=ROOT)
    print(p.stdout + p.stderr, end='')
    if p.returncode != 0:
        print('X86 DIFF FAIL: a sabotage plant passed unnoticed')
        return 1
    print('X86 DIFF PASS')
    return 0


if __name__ == '__main__':
    sys.exit(main())
