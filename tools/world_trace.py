#!/usr/bin/env python3
"""The world's state and its derived values (open work 2e), a measurement for the sub-stepped world.

The host image (build/host/td3.elf) driven to the driving loop's head as tools/substep_probe.py
drives it, then --passes passes with every guest RAM access of the pass recorded but those of
the drawing calls (tools/skip_draw.py's SITES, from each start label to its resume label, and
the frame copy). For each byte the pass writes: whether the pass read it before writing it.
A byte written but never read first in any pass is derived (recomputed from other state every
pass); one read before it is written in some pass is state carried from pass to pass.

Writes --out, a CSV of spans (DGROUP offsets or L-prefixed linear addresses, as the
annotations), each with its class (state or derived), the passes it was written in and
those it was read first in.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tools'))
import host_play as H  # noqa: E402
import skip_draw as SD  # noqa: E402
import substep_probe as S  # noqa: E402
import uc as U  # noqa: E402

DGROUP = S.DGROUP


def name(a):
    return f'{a - DGROUP:04X}' if DGROUP <= a < DGROUP + 0x10000 else f'L{a:05X}'


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--keys', required=True)
    ap.add_argument('--start', type=int, default=400)
    ap.add_argument('--passes', type=int, default=20)
    ap.add_argument('--out', type=Path, required=True)
    a = ap.parse_args()
    keys = [tuple(x.split('=', 1)) for x in a.keys.split(',') if x]
    m = S.Machine(keys, a.start, 40_000)
    h = m.h
    st = dict(on=True)
    starts = {h.syms[f'T_{s}']: h.syms[f'T_{r}'] for s, r, _ in SD.SITES}
    resumes = set(starts.values())
    first: dict[int, str] = {}

    @U.CODE_CB
    def site(uc, addr, size, user):
        if addr in starts:
            st['on'] = False
        elif addr in resumes:
            st['on'] = True

    lo, hi = H.BLOCK, H.BLOCK + H.GUEST_BYTES

    @U.MEM_CB
    def mem(uc, kind, addr, size, value, user):
        if st['on']:
            t = 'W' if kind == 17 else 'R'      # UC_MEM_WRITE 17, UC_MEM_READ 16
            for k in range(size):
                lin = H.TOP - (addr + k)
                if lin not in first:
                    first[lin] = t
        return True

    for s_ in list(starts) + list(resumes):
        h.e.hook_range(U.HOOK_CODE, site, s_, s_)
    h.e.hook_range(U.HOOK_MEM_READ | U.HOOK_MEM_WRITE, mem, lo, hi - 1)
    h.e.flush()     # blocks translated before the hook was added do not call it on reads
    keep = [site, mem]
    written: dict[int, int] = {}
    readfirst: dict[int, int] = {}
    for p in range(a.passes):
        first.clear()
        st['on'] = True
        m.run_pass()
        # which bytes the pass wrote: the first access says only R or W, so a byte read first
        # and then written is found by comparing the head before and after
        for lin, t in first.items():
            if t == 'W':
                written[lin] = written.get(lin, 0) + 1
        snap = dict(first)
        # bytes read first and changed by the pass are state
        readfirst_p = [lin for lin, t in snap.items() if t == 'R']
        S_prev = getattr(m, '_prev', None)
        cur = h.guest(0, H.GUEST_BYTES)
        if S_prev is not None:
            for lin in readfirst_p:
                if S_prev[lin] != cur[lin]:
                    readfirst[lin] = readfirst.get(lin, 0) + 1
        m._prev = cur
        print(f'pass {a.start + p + 1}: {sum(1 for t in snap.values() if t == "W")} bytes written first, '
              f'{len(readfirst)} state bytes so far', flush=True)
    del keep
    # spans: contiguous bytes of one class
    cls = {}
    for lin in set(written) | set(readfirst):
        cls[lin] = 'state' if lin in readfirst else 'derived'
    rows = []
    for lin in sorted(cls):
        if rows and lin == rows[-1][1] + 1 and cls[lin] == rows[-1][2]:
            rows[-1][1] = lin
        else:
            rows.append([lin, lin, cls[lin]])
    with open(a.out, 'w') as f:
        f.write('offset,size,class,written,changed_after_read\n')
        for lo_, hi_, c in rows:
            f.write(f'{name(lo_)},{hi_ - lo_ + 1},{c},{max(written.get(x, 0) for x in range(lo_, hi_ + 1))},'
                    f'{max(readfirst.get(x, 0) for x in range(lo_, hi_ + 1))}\n')
    n = {c: sum(hi_ - lo_ + 1 for lo_, hi_, cc in rows if cc == c) for c in ('state', 'derived')}
    print(f'world trace: {len(rows)} spans, state {n["state"]} bytes, derived {n["derived"]} bytes -> {a.out}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
