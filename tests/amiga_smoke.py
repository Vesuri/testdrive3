#!/usr/bin/env python3
"""The Amiga image boots on the shared a1200-030 preset into the drive (make smoke).

Adapted from Ultima Underworld tests/test_amiga_smoke.py at be7b027 (manifest/references.tsv).

The good run: amiga/out/Td3.elf through amiga/debug.sh with amiga/smoke.gdb (each run in its
own emulator directory and debugger port, tools/gate_launch.py; headless, WINDOW=none). Pass:
a TD3_SMOKE_OK line: the 30th visit of the driving loop's head T_0794A with IRQ0 run
asynchronously, frames shown and the game's INT 09h run since the drive began (the fixture's
header). Then the plants, each of which must end without TD3_SMOKE_OK and with the line that
names its failure:

- missing: SCENE01.DAT left out of the run's copy of the game tree: the drive cannot load;
- stop: an image built with TD3_PLANT_STOP (the third file open stops loudly, rt_stop): the
  planted text in the line that ends the run;
- timer: an image built with TD3_PLANT_NO_TIMER (plat_timer_rate ignores the game's rate, so
  IRQ0 stays at the BIOS's 18.2 Hz): the run must not pass.

With --joystick, then the joystick (amiga/joystick.gdb): in the drive Ctrl-J, the calibration
with port 2's stick moved all over and its button, then the game's steering bits with the
stick left and right (TD3_JOY_OK), and its plant (not yet in make smoke: the runtime's
production keyboard drain hands keys to the BIOS model at any service INT, so Ctrl-J often
never reaches the game's own INT 09h; docs/open-work.md):

- stick: an image built with TD3_PLANT_NO_STICK (port 2 unread, the axes centred): no
  TD3_JOY_OK.

Plants are built in build/amiga-plant-NAME from amiga/Makefile (PLANT_CFLAGS). Each run is
bounded by the emulated fields of the fixture's first phase and by the fs-uae CPU time limit
the Makefile sets (ulimit -t). Exit 0 only when the good run passes and every plant is caught.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
FIXTURE = REPO / "amiga/smoke.gdb"
JOYSTICK = REPO / "amiga/joystick.gdb"
PLANTS = {
    "missing": {"remove": "SCENE01.DAT"},
    "stop": {"cflags": "-DTD3_PLANT_STOP", "expect": "TD3_PLANT_STOP"},
    "timer": {"cflags": "-DTD3_PLANT_NO_TIMER", "expect": "TD3_SMOKE_FAIL"},
    "stick": {"cflags": "-DTD3_PLANT_NO_STICK", "fixture": JOYSTICK, "expect": "TD3_JOY_FAIL"},
}


def sh(cmd: str, **env) -> subprocess.CompletedProcess:
    return subprocess.run(["/bin/bash", "-c", f". amiga/env.sh && {cmd}"], cwd=REPO, text=True,
                          capture_output=True, env={**os.environ, **env})


def smoke(elf: Path, exe: Path, fixture: Path = FIXTURE, **env) -> str:
    r = sh(f'nice -n 10 python3 tools/gate_launch.py amiga/debug.sh "{fixture}" "{exe}"',
           TD3_ELF=str(elf), WINDOW="none", **env)
    return r.stdout + r.stderr


def lines(out: str) -> list[str]:
    return [l for l in out.splitlines() if l.startswith(("TD3_SMOKE", "TD3_JOY", "TD3_PLANT", "Gate emulator"))]


def build_plant(name: str, cflags: str) -> tuple[Path, Path] | None:
    d = REPO / f"build/amiga-plant-{name}"
    d.mkdir(parents=True, exist_ok=True)
    mk = d / "Makefile"
    if not mk.exists():
        mk.symlink_to(REPO / "amiga/Makefile")
    jobs = os.environ.get("AMIGA_JOBS", "2")
    r = sh(f'nice -n 10 make -s -j{jobs} -C "{d}" REPO=../.. PLANT_CFLAGS="{cflags}"')
    if r.returncode:
        print(r.stdout[-2000:], r.stderr[-2000:])
        return None
    return d / "out/Td3.elf", d / "out/Td3.exe"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--plants", default="missing,stop,timer", help="the plants to run ('' none)")
    ap.add_argument("--joystick", action="store_true", help="the joystick run and its plant too")
    ap.add_argument("--no-good", action="store_true", help="the plants only")
    a = ap.parse_args()
    ok = True
    if not a.no_good:
        runs = [(FIXTURE, "TD3_SMOKE_OK ")] + ([(JOYSTICK, "TD3_JOY_OK ")] if a.joystick else [])
        for fixture, token in runs:
            out = smoke(REPO / "amiga/out/Td3.elf", REPO / "amiga/out/Td3.exe", fixture)
            for l in lines(out):
                print(f"good {fixture.stem}:", l)
            passed = any(l.startswith(token) for l in out.splitlines())
            print(f"good {fixture.stem} run:", token.strip() if passed else "FAIL")
            if not passed:
                print(out[-3000:])
            ok &= passed
    plants = [p for p in a.plants.split(",") if p] + (["stick"] if a.joystick else [])
    for name in plants:
        plant = PLANTS[name]
        elf, exe = REPO / "amiga/out/Td3.elf", REPO / "amiga/out/Td3.exe"
        if "cflags" in plant:
            built = build_plant(name, plant["cflags"])
            if not built:
                print(f"plant {name}: BUILD FAILED")
                ok = False
                continue
            elf, exe = built
        env = {"TD3_REMOVE": plant["remove"]} if "remove" in plant else {}
        out = smoke(elf, exe, plant.get("fixture", FIXTURE), **env)
        for l in lines(out):
            print(f"plant {name}:", l)
        passed = any(l.startswith(("TD3_SMOKE_OK", "TD3_JOY_OK")) for l in out.splitlines())
        named = plant.get("expect", "TD3_SMOKE_") in "\n".join(
            l for l in out.splitlines() if l.startswith(("TD3_SMOKE_", "TD3_JOY")))
        caught = not passed and named
        print(f"plant {name}:", "caught" if caught else "MISSED")
        ok &= caught
    print("AMIGA SMOKE PASS" if ok else "AMIGA SMOKE FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
