"""The frame cap (docs/design.md "Frame rate"; annotations/hle.csv frame_cap): the host image
(build/host/td3.elf, `make host`) run freely into the drive as tools/host_play.py runs it
(IRQ0 by instruction count, the same keys at the same instruction counts), reading the
game's own record of each driving pass, DGROUP:B6C2 (the ticks since the previous pass, stored at the pass's head; source
inventory, "Pacing"), at every visit of the driving loop's head T_0794A.

Pass: with the cap on (port_frame_cap 1, the image's default) every pass after the first
takes 29 ticks or more, and the control, the same run with port_frame_cap 0, has passes
below 29 (so the run is fast enough for the cap to bind, and the check can fail). Prints
FRAME CAP PASS. --plant writes port_frame_cap 0 in the capped run too: it must fail.
"""
from __future__ import annotations

import argparse
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import host_play  # noqa: E402
import uc as U  # noqa: E402

CAP = 29                    # src/port/port_entry.i PORT_FRAME_CAP_TICKS
PASS_TICKS = 0xB6C2         # DGROUP:B6C2
DGROUP = 0x1BB7             # load-relative paragraph (annotations/irq-*.csv class 1BB7)
LABEL = "T_0794A"           # the driving loop's head, 078C:008A


def run(cap: bool, keys, passes: int, budget: int, tick: int) -> list[int]:
    h = host_play.Host(host_play.ELF, host_play.TREE, tick)
    h.e.write(h.syms["port_frame_cap"], b"\1" if cap else b"\0")
    load = int.from_bytes(h.mem(h.syms["load_segment"], 4), "big") & 0xFFFF
    lin = (load + DGROUP) * 16 + PASS_TICKS
    got: list[int] = []

    @U.CODE_CB
    def head(uc, addr, size, user):
        got.append(h.guest(lin, 1)[0])

    h.e.hook_range(U.HOOK_CODE, head, h.syms[LABEL], h.syms[LABEL])
    h.hooks = getattr(h, "hooks", []) + [head]
    h.run(keys, f"{LABEL}#{passes}", budget)
    if not h.reached:
        why = h.stop_why or (f"plat_exit({h.exit})" if h.exit is not None else "budget spent")
        raise SystemExit(f"frame cap: {LABEL}#{passes} not reached with the cap {'on' if cap else 'off'}: {why}")
    return got


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--keys", required=True, help="tools/host_play.py --keys")
    ap.add_argument("--passes", type=int, default=120)
    ap.add_argument("--budget", type=int, default=3_000_000_000)
    ap.add_argument("--tick", type=int, default=160_000,
                    help="68020 instructions an IRQ0: four times host-play's, so an uncapped pass "
                         "takes well under 29 ticks; the keys' @TICK times are scaled to it")
    ap.add_argument("--plant", action="store_true", help="the capped run with port_frame_cap 0: must fail")
    a = ap.parse_args(argv)
    keys = [tuple(k.split("=", 1)) for k in a.keys.split(",") if k]
    keys = [(f"@{int(t[1:]) * 40_000 // a.tick}", k) if t.startswith("@") else (t, k) for t, k in keys]
    capped = run(not a.plant, keys, a.passes, a.budget, a.tick)[1:]
    free = run(False, keys, a.passes, a.budget, a.tick)[1:]
    print(f"capped: {len(capped)} passes, ticks {sorted(Counter(capped).items())}")
    print(f"control (no cap): {len(free)} passes, ticks {sorted(Counter(free).items())}")
    problems = []
    short = [t for t in capped if t < CAP]
    if short:
        problems.append(f"{len(short)} capped passes below {CAP} ticks (shortest {min(short)})")
    if not any(t < CAP for t in free):
        problems.append(f"the control has no pass below {CAP} ticks: the cap is not shown to bind")
    for p in problems:
        print(p)
    print("FRAME CAP FAIL" if problems else "FRAME CAP PASS")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
