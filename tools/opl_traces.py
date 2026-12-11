#!/usr/bin/env python3
"""The reference's OPL traces of the game's songs (make opl-traces), for the drum kit.

The shared re-hoster renders the rhythm-mode drums from a table the build makes from OPL traces
of the game's songs (src/runtime/PORT.md, tools/fm-drum-kit; amiga/Makefile td3_drums.h). Two
runs of the pinned reference (tools/dosref_run.py, DOSREF_OPL=1: every OPL register write with
its emulated time, "ms,reg,value") on the configured install:

- title: the title screen left alone for 120 s at the drive's fixed cycles, so a run repeats (its
  song plays throughout, with rhythm mode);
- menu: Enter a second into the title and again on the next screen, then 30 s on the
  select screens (the songs cut and started there, as make smoke's route does);
- drive: the reference loop's route (tools/ref_loop.py: the introduction, the select screens,
  the code-wheel answer, the drive with the throttle), its music and the engine.

Each is copied to tmp/dos/opl/NAME.csv (an earlier differing trace moves to .replaced/). They
are made from the game's music: under tmp/ only, never committed. A trace with no writes, or
one that does not reach its span, fails.
"""
from __future__ import annotations

import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import code_wheel  # noqa: E402
import dosref_run  # noqa: E402
import ref_loop  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'tmp/dos/opl'
TITLE_MS = 120_000


def scripted(name: str, body: str, ms: int) -> Path:
    script = ROOT / f'tmp/dos/{name}-opl.script'
    script.write_text(f'delay 1500\nmode 13\n{body}done\n')
    env = dict(code_wheel.TRACE_ENV, DOSREF_OPL='1', DOSREF_BIOS_TICKS='0')
    status, rd = dosref_run.run(f'{name}-opl', c_from=ROOT / 'tmp/dos/configured',
                                autoexec=code_wheel.AUTOEXEC, script=script, cycles='fixed 1800',
                                time_limit_ms=ms + 10_000, cpu_seconds=900, wall_seconds=1800,
                                extra_env=env)
    if status:
        raise SystemExit(f'OPL TRACES FAIL: the {name} run ended {status} ({rd})')
    return rd / 'trace/opl.csv'


def title() -> Path:
    return scripted('title', f'delay {TITLE_MS}\n', TITLE_MS)


MENU_MS = 35_000


def menu() -> Path:
    return scripted('menu', 'delay 1000\nkey enter\ndelay 3000\nkey enter\ndelay 30000\n', MENU_MS)


def drive() -> Path:
    cycles = 'fixed 1800'
    answer = code_wheel.answer(ref_loop.TEMPLATE, cycles)
    status, rd = ref_loop.run('opl-drive', cycles, answer, {'DOSREF_OPL': '1'})
    if status:
        raise SystemExit(f'OPL TRACES FAIL: the drive run ended {status} ({rd})')
    return rd / 'trace/opl.csv'


def keep(name: str, src: Path, span_ms: int):
    rows = src.read_text().splitlines()[1:] if src.is_file() else []
    if not rows or float(rows[-1].split(',')[0]) < span_ms:
        raise SystemExit(f'OPL TRACES FAIL: {name}: {len(rows)} writes, the last at '
                         f'{rows[-1].split(",")[0] if rows else "-"} ms, short of {span_ms} ms ({src})')
    OUT.mkdir(parents=True, exist_ok=True)
    dst = OUT / f'{name}.csv'
    if dst.exists() and dst.read_bytes() != src.read_bytes():
        old = ROOT / '.replaced' / f'opl-{name}-{int(dst.stat().st_mtime)}.csv'
        old.parent.mkdir(exist_ok=True)
        shutil.move(str(dst), str(old))
    shutil.copyfile(src, dst)
    print(f'{dst.relative_to(ROOT)}: {len(rows)} writes over {float(rows[-1].split(",")[0]) / 1000:.1f} s')


def main() -> int:
    t0 = time.monotonic()
    keep('title', title(), TITLE_MS - 1000)
    keep('menu', menu(), 20_000)
    keep('drive', drive(), 30_000)
    print(f'OPL TRACES PASS ({time.monotonic() - t0:.0f} s)')
    return 0


if __name__ == '__main__':
    sys.exit(main())
