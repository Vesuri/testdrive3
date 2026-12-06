"""The copy-protection bypass past two race-clock minutes (docs/design.md "Copy protection";
docs/open-work.md item 1's acceptance, narrowed by the owner on 2026-12-07 to this check).

The original (MEASURED 2026-12-07 on the reference at fixed 25,000 cycles, this route): the race
clock starts only when the car moves (parked, it stays at 0:00.0 for 1,700 passes with either
answer); once started it runs while the car stands. With a wrong answer the drive ends at the
2:00 check in the driving loop (07BBD: DS:0088 clear and the minutes DGROUP:B6C0 at 2) after
pass 630 (its last loop head at 1:59.4); with the right answer it goes on (2,577 passes before
the run's end), the clock at 2:53.4 at pass 900. The lives records DS:E7BC hold 1 after the
wrong answer and 5 after the right one.

The port: the host image (build/host/td3.elf, `make host`) run freely as tools/host_play.py
runs it, with the bypass on (port_copy_bypass 1, the image's default: no question), the main
select screen's Enters, then on driving-loop passes three taps of A out of Park, six of the
accelerator and twenty of the brake, so the car moves, starts the clock and stops (the
reference holds each key about a pass, the host taps it; the clock counts passes, so both give
the same clock). Pass: the loop head T_0794A reached for the 900th time with the clock at the
original's 2:53.4, DS:0086 = 5 (the drive) and DS:0088 = 1. Prints TWO MINUTES PASS. --plant
clears DS:0088 at the 50th pass (as a wrong answer leaves it) and must end the drive as the
original's wrong answer does, after pass 630 at 1:59.4: TWO MINUTES PLANT CAUGHT.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import host_play  # noqa: E402
import uc as U  # noqa: E402

DGROUP = 0x1BB7             # load-relative paragraph (annotations/irq-*.csv class 1BB7)
STATE, FLAG = 0x0086, 0x0088
CLOCK = 0xB6BC              # DGROUP:B6BC passes (0-4), B6BF seconds, B6C0 minutes
LABEL = "T_0794A"           # the driving loop's head, 078C:008A
PASSES = 900
CLOCK_AT_PASSES = (2, 53, 4)    # the reference's right answer at pass 900 (MEASURED)
WRONG_END = (630, (1, 59, 4))   # the reference's wrong answer: its last pass and clock (MEASURED)
ROUTE = (["@15000=enter", "@16500=enter", f"{LABEL}#30=a", f"{LABEL}#33=a", f"{LABEL}#36=a"]
         + [f"{LABEL}#{37 + k}=up" for k in range(6)]
         + [f"{LABEL}#{45 + 2 * k}=down" for k in range(20)])


def run(plant: bool, budget: int):
    h = host_play.Host(host_play.ELF, host_play.TREE, 40_000)
    load = int.from_bytes(h.mem(h.syms["load_segment"], 4), "big") & 0xFFFF
    ds = (load + DGROUP) * 16
    seen = {"passes": 0, "clock": (0, 0, 0)}

    @U.CODE_CB
    def head(uc, addr, size, user):
        seen["passes"] += 1
        c = h.guest(ds + CLOCK, 5)
        seen["clock"] = (c[4], c[3], c[0])
        if plant and seen["passes"] == 50:
            h.e.write(host_play.TOP - (ds + FLAG), b"\0")

    h.e.hook_range(U.HOOK_CODE, head, h.syms[LABEL], h.syms[LABEL])
    h.hooks = getattr(h, "hooks", []) + [head]
    keys = [tuple(k.split("=", 1)) for k in ROUTE]
    h.run(keys, f"{LABEL}#{PASSES}", budget)
    state, flag = h.guest(ds + STATE, 1)[0], h.guest(ds + FLAG, 1)[0]
    m, s, p = seen["clock"]
    print(f"{'plant' if plant else 'bypass'}: {seen['passes']} passes, clock {m}:{s:02d}.{p} at the last, "
          f"DS:0086 {state}, DS:0088 {flag}, {'reached' if h.reached else 'not reached'} {LABEL}#{PASSES}")
    return h.reached, seen["clock"], state, flag, seen["passes"]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--budget", type=int, default=2_000_000_000)
    ap.add_argument("--plant", action="store_true", help="DS:0088 cleared at pass 50: must end as a wrong answer")
    a = ap.parse_args(argv)
    reached, clock, state, flag, passes = run(a.plant, a.budget)
    shown = "%d:%02d.%d" % clock
    if a.plant:
        caught = not reached and (passes, clock) == WRONG_END
        print("TWO MINUTES PLANT CAUGHT" if caught else
              f"TWO MINUTES PLANT NOT CAUGHT: pass {passes} at {shown}, not the original's {WRONG_END}")
        return 0 if caught else 1
    problems = []
    if not reached:
        problems.append(f"the drive ended at pass {passes}, clock {shown}")
    elif clock != CLOCK_AT_PASSES:
        problems.append(f"the clock {shown} at pass {PASSES}, not the original's %d:%02d.%d" % CLOCK_AT_PASSES)
    elif state != 5 or flag != 1:
        problems.append(f"DS:0086 {state} and DS:0088 {flag} at pass {PASSES}, not 5 and 1")
    for p in problems:
        print(p)
    print("TWO MINUTES FAIL" if problems else "TWO MINUTES PASS")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
