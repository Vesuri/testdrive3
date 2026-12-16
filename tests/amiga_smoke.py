#!/usr/bin/env python3
"""The Amiga image boots on the shared a1200-030 preset into the drive (make smoke).

Adapted from Ultima Underworld tests/test_amiga_smoke.py at be7b027 (manifest/references.tsv).

The good run: amiga/out/Td3.elf through amiga/debug.sh with amiga/smoke.gdb (each run in its
own emulator directory and debugger port, tools/gate_launch.py; headless, WINDOW=none). Pass:
a TD3_SMOKE_OK line: the 30th visit of the driving loop's head T_0794A with IRQ0 run
asynchronously, frames shown with none queued and unshown for more than 4 fields, the game's INT 09h run and the OPL re-hosted on Paula, audible
with key-on restarts, since the drive began (the fixture's header), then TD3_DISPLAY_OK: at a later visit of the loop's head with the display settled (no
guest store marked since the last present, no buffer queued and not yet shown, no DAC write
unseen; amiga/display.gdb), the shown buffer is decoded as the hardware fetches it, from its
copper list: the bitplane pointers (within the buffer's planes, 8-byte aligned), BPLCON0's
eight planes, FMODE 3's fetch from DDFSTRT, BPL1MOD/BPL2MOD for the line advance, BPLCON1's
delay per plane and the colour registers through BPLCON3's bank and LOCT. Every one of the
64000 pixels must equal the guest's mode 13h frame (VGA memory at linear A0000h from byte
CRTC start x 4 on, colour 0 past its end: design "Collision shake") and every one of the 256
colours rt_dac's 6-bit values widened to 8 by repeating the top bits (Td3.cpp buildPalette);
then the emulator's real video (a one-field profile's screenshot) must show every pixel in
its DAC colour; else the first differing pixel or colour is named (TD3_DISPLAY_FAIL). Then the plants, each of which must end without TD3_SMOKE_OK and with the line that
names its failure:

- missing: SCENE01.DAT left out of the run's copy of the game tree: the drive cannot load;
- stop: an image built with TD3_PLANT_STOP (the third file open stops loudly, rt_stop): the
  planted text in the line that ends the run;
- timer: an image built with TD3_PLANT_NO_TIMER (plat_timer_rate ignores the game's rate, so
  IRQ0 stays at the BIOS's 18.2 Hz): the run must not pass;
- c2p: an image built with TD3_PLANT_C2P_ROW (row 120's pixels 40-47 overwritten in every
  plane after each conversion): TD3_DISPLAY_FAIL;
- palette: an image built with TD3_PLANT_PALETTE (colour 7's red bit 2 flipped in the copper
  palette): TD3_DISPLAY_FAIL;
- rows: an image built with TD3_PLANT_DROP_ROWS (each present's rectangles clipped above row
  160, so rows 160-199 are never converted): TD3_DISPLAY_FAIL;
- silent: an image built with TD3_PLANT_SILENT (every OPL channel muted in the re-hoster, so
  Paula gets no audible voice): TD3_SMOKE_FAIL naming the sound;
- withdraw: an image built with TD3_PLANT_WITHDRAW (the queued buffer dropped unshown at 3 of
  4 vertical blanks): TD3_SMOKE_FAIL naming the frames;
- onsets: an image built with TD3_PLANT_FIELD_ONSETS (no key-on's tick given to the Paula
  backend, so every restart untimed, at the vertical blank): TD3_SMOKE_FAIL naming the note timing;
- kit: an image built with TD3_PLANT_NO_KIT (the drum kit not loaded, so every rhythm-mode drum
  sound rendered at its strike): TD3_SMOKE_FAIL naming the drums;
- opl: an image built with TD3_PLANT_OPL_DELAY (the OPL write's delay hooks decline, so its 6
  and 35 status reads run): TD3_SMOKE_FAIL naming the OPL delays;
- frame: an image built with TD3_PLANT_FRAME_WAIT (the frame routine's retrace wait's hook
  declines, so its 3DAh polls run): TD3_SMOKE_FAIL naming the frame routine's retrace wait;
- sort: an image built with TD3_PLANT_SORT (the depth sort's native hook declines, so the
  original's sort runs): TD3_SMOKE_FAIL naming the depth sort;
- proj: an image built with TD3_PLANT_PROJ (the projection's native hook declines):
  TD3_SMOKE_FAIL naming the projection;
- span: an image built with TD3_PLANT_SPAN (the span fill's native hook declines):
  TD3_SMOKE_FAIL naming the span fill;
- pair: an image built with TD3_PLANT_PAIR (the pair search's native hook declines):
  TD3_SMOKE_FAIL naming the pair search;
- frameend: an image built with TD3_PLANT_FRAME_END (the fixed step tells the runtime no frame
  end, so every driver return presents): TD3_DISPLAY_FAIL naming the presents (the shake run);
- delay: an image built with TD3_PLANT_DELAY (the native tick delay ends at once, port_delay.c):
  TD3_DELAY_FAIL from amiga/delay.gdb;
(The good runs also include the Workbench stand-in, an image built with TD3_SMOKE_OS_DISPLAY:
each I/O window turns sprite DMA on and sets the other beam timing; it must pass the smoke
with its windows counted.)
- spritedma and spriteptr: images built with TD3_PLANT_SPRITE_DMA (endIO leaves the sprite DMA
  the OS turns on in the I/O windows; built with TD3_SMOKE_OS_DISPLAY, which turns it on in each, as
  Workbench does and the emulated boot does not) and TD3_PLANT_SPRITE_PTR (the lists load no sprite
  pointers): TD3_SMOKE_FAIL naming the sprites;
- beamcon0: an image built with TD3_PLANT_BEAMCON0 (the copper list leaves BEAMCON0 as found;
  TD3_SMOKE_OS_DISPLAY sets the other timing, NTSC on PAL, in each I/O window): TD3_SMOKE_FAIL
  naming the rate (the fields come at NTSC's 60 a second);
- bplcon4: an image built with TD3_PLANT_BPLCON4 (BPLCON4's XOR mask 01h: every shown pen
  flipped in bit 0, which the copper decoding does not model): TD3_DISPLAY_FAIL from the real
  video.

Then the joystick (amiga/joystick.gdb; --no-joystick leaves it out): at the drive's 11th pass
Ctrl-J, the calibration with port 2's stick moved all over and its button, then the game's
steering bits with the stick left and right (TD3_JOY_OK), and its plant:

- stick: an image built with TD3_PLANT_NO_STICK (port 2 unread, the axes centred): no
  TD3_JOY_OK.

Then the tick delay (amiga/delay.gdb): the introduction left 600 fields without a key, delays
run natively and each ending at its target (TD3_DELAY_OK), with the delay plant above.

The file IRQ0 check (amiga/file_irq.gdb) presses Enter on ACCOLADE PRESENTS, adds a
controlled wait to the first eligible DATAB.DAT read under Exec, and checks that IRQ0 runs during
the wait and that the game reaches the main select loop (TD3_FILE_IRQ_OK). Its plant
holds IRQ0 for the wait as before and must fail the tick count after reaching the menu.

Then the quit (amiga/quit.gdb; --no-quit leaves it out): Esc and Y in the drive, Esc and Y at
the select screen, then the exit's string (amiga_console_bytes), the runtime's TD3_EXIT
00000000 as the last log line, the result 0 to DOS and the chipset's DMA and interrupt enables
as at the takeover (TD3_QUIT_OK), and its
plant:

- answer: N at the select screen's prompt (amiga/quit_no.gdb): the game stays, so the
  fixture's field bound ends the run with TD3_QUIT_FAIL.

Then the shake (amiga/shake.gdb; --no-shake leaves it out): the reference route's Up taps
into a crash's loop with a shake (TD3_SHAKE, the CRTC start nonzero), then the display check at a
settled display with the start still nonzero: every pixel equal to VGA memory from byte
start x 4 on, colour 0 past its end, in the decoding and the real video (TD3_DISPLAY_OK),
and its plant:

- still: an image built with TD3_PLANT_SHAKE_STILL (plat_crtc_start leaves the start unshown,
  so the screen keeps the unshaken picture): TD3_DISPLAY_FAIL naming a pixel.
- waits: an image built with TD3_PLANT_START_WAIT (the display start's retrace-wait hooks
  decline, annotations/hle.csv start_wait): TD3_DISPLAY_FAIL naming the retrace waits.

Then the Test Drive II sound (amiga/td2.gdb, TD2=1: the installer's helper copies the samples
from the donor, make install-helper, and Td3 starts with TD2; --no-td2 leaves it out): into the
drive and the accelerator held 800 fields, at least two sample starts and a voice lent in most
fields (TD3_TD2_OK), and its plant:

- td2: an image built with TD3_PLANT_TD2_SILENT (every start's effect taken as none): no
  sample starts, TD3_TD2_FAIL.

Plants are built in build/amiga-plant-NAME from amiga/Makefile (PLANT_CFLAGS). Each run is
bounded by the emulated fields of the fixture's first phase and by the fs-uae CPU time limit
the Makefile sets (ulimit -t). Exit 0 only when the good run passes and every plant is caught.
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
FIXTURE = REPO / "amiga/smoke.gdb"
JOYSTICK = REPO / "amiga/joystick.gdb"
QUIT = REPO / "amiga/quit.gdb"
DELAY = REPO / "amiga/delay.gdb"
SHAKE = REPO / "amiga/shake.gdb"
TD2 = REPO / "amiga/td2.gdb"
FILE_IRQ = REPO / "amiga/file_irq.gdb"
TOKENS = {JOYSTICK: ("TD3_JOY_OK ",), QUIT: ("TD3_QUIT_OK ",), DELAY: ("TD3_DELAY_OK ",), SHAKE: ("TD3_SHAKE ", "TD3_DISPLAY_OK "), TD2: ("TD3_TD2_OK ",), FILE_IRQ: ("TD3_FILE_IRQ_OK ",)}
PLANTS = {
    "missing": {"remove": "SCENE01.DAT"},
    "stop": {"cflags": "-DTD3_PLANT_STOP", "expect": "TD3_PLANT_STOP"},
    "timer": {"cflags": "-DTD3_PLANT_NO_TIMER", "expect": "TD3_SMOKE_FAIL"},
    "c2p": {"cflags": "-DTD3_PLANT_C2P_ROW", "expect": "TD3_DISPLAY_FAIL"},
    "palette": {"cflags": "-DTD3_PLANT_PALETTE", "expect": "TD3_DISPLAY_FAIL"},
    "rows": {"cflags": "-DTD3_PLANT_DROP_ROWS", "expect": "TD3_DISPLAY_FAIL"},
    "silent": {"cflags": "-DTD3_PLANT_SILENT", "expect": "passes: the sound"},
    "onsets": {"cflags": "-DTD3_PLANT_FIELD_ONSETS", "expect": "passes: the note timing"},
    "kit": {"cflags": "-DTD3_PLANT_NO_KIT", "expect": "passes: the drums"},
    "delay": {"cflags": "-DTD3_PLANT_DELAY", "fixture": DELAY, "expect": "TD3_DELAY_FAIL"},
    "file-irq-hold": {"cflags": "-DTD3_SMOKE_FILE_IRQ -DTD3_PLANT_FILE_IRQ_HOLD",
                      "fixture": FILE_IRQ, "expect": "TD3_FILE_IRQ_FAIL during the file wait"},
    "opl": {"cflags": "-DTD3_PLANT_OPL_DELAY", "expect": "passes: the OPL delays"},
    "frame": {"cflags": "-DTD3_PLANT_FRAME_WAIT", "expect": "the frame routine's retrace wait"},
    "sort": {"cflags": "-DTD3_PLANT_SORT", "expect": "passes: the depth sort"},
    "proj": {"cflags": "-DTD3_PLANT_PROJ", "expect": "passes: the projection"},
    "span": {"cflags": "-DTD3_PLANT_SPAN", "expect": "passes: the span fill"},
    "pair": {"cflags": "-DTD3_PLANT_PAIR", "expect": "passes: the pair search"},
    "beamcon0": {"cflags": "-DTD3_PLANT_BEAMCON0 -DTD3_SMOKE_OS_DISPLAY", "expect": "passes: the rate"},
    "spritedma": {"cflags": "-DTD3_PLANT_SPRITE_DMA -DTD3_SMOKE_OS_DISPLAY", "expect": "passes: the sprites"},
    "spriteptr": {"cflags": "-DTD3_PLANT_SPRITE_PTR", "expect": "passes: the sprites"},
    "frameend": {"cflags": "-DTD3_PLANT_FRAME_END", "fixture": SHAKE, "expect": "the presents, more than one a frame"},
    "withdraw": {"cflags": "-DTD3_PLANT_WITHDRAW", "expect": "passes: the frames"},
    "stick": {"cflags": "-DTD3_PLANT_NO_STICK", "fixture": JOYSTICK, "expect": "TD3_JOY_FAIL"},
    "still": {"cflags": "-DTD3_PLANT_SHAKE_STILL", "fixture": SHAKE, "expect": "TD3_DISPLAY_FAIL pixel"},
    "waits": {"cflags": "-DTD3_PLANT_START_WAIT", "fixture": SHAKE, "expect": "retrace waits ran"},
    "bplcon4": {"cflags": "-DTD3_PLANT_BPLCON4", "expect": "TD3_DISPLAY_FAIL"},
    "answer": {"fixture": REPO / "amiga/quit_no.gdb", "expect": "TD3_QUIT_FAIL"},
    "td2": {"cflags": "-DTD3_PLANT_TD2_SILENT", "fixture": TD2, "expect": "TD3_TD2_FAIL"},
}


def sh(cmd: str, **env) -> subprocess.CompletedProcess:
    return subprocess.run(["/bin/bash", "-c", f". amiga/env.sh && {cmd}"], cwd=REPO, text=True,
                          capture_output=True, env={**os.environ, **env})


DUMPS = REPO / "tmp/work/amiga-display"   # amiga/display.gdb's ../tmp/work/amiga-display
# The real video's screenshot (a one-field monitor profile, the shared amigaxdev.barto):
# 754 x 576 on the a1200-030 preset, the 320 x 200 window from (74, 60), each pixel 2 x 2
# (MEASURED 2026-12-07 on an unshaken frame, every pixel equal there).
VIDEO_SIZE, VIDEO_ORIGIN = (754, 576), (74, 60)


def smoke(elf: Path, exe: Path, fixture: Path = FIXTURE, **env) -> str:
    if fixture in (FIXTURE, SHAKE):
        shutil.rmtree(DUMPS, ignore_errors=True)
        DUMPS.mkdir(parents=True)
    r = sh(f'nice -n 10 python3 tools/gate_launch.py amiga/debug.sh "{fixture}" "{exe}"',
           TD3_ELF=str(elf), WINDOW="none", **env)
    out = r.stdout + r.stderr
    if fixture in (FIXTURE, SHAKE) and any(l.startswith("TD3_DISPLAY_DUMP ") for l in out.splitlines()):
        out += "\n" + display(out, fixture == SHAKE) + "\n"
    return out


def copper_display(words: list[int]) -> tuple[dict[int, int], list[int | None], dict[int, int]]:
    """The copper list's moves up to its end, as the chip set takes them: the registers'
    last values, the 256 colours (24-bit; BPLCON3 bits 15-13 the bank, bit 9 LOCT: a write
    with LOCT clear sets the high nibbles and copies them to the low, with LOCT set the low
    nibbles only) and the bitplane pointers."""
    regs: dict[int, int] = {}
    colours: list[int | None] = [None] * 256
    for k in range(0, len(words) - 1, 2):
        w1, w2 = words[k], words[k + 1]
        if w1 == 0xFFFF and w2 == 0xFFFE:
            break
        if w1 & 1:
            continue   # a wait or a skip: the palette and pointers are set before the window
        reg = w1 & 0x1FE
        regs[reg] = w2
        if 0x180 <= reg <= 0x1BE:
            con3 = regs.get(0x106, 0)
            i = (con3 >> 13) * 32 + (reg - 0x180) // 2
            r, g, b = (w2 >> 8) & 15, (w2 >> 4) & 15, w2 & 15
            if con3 & 0x200:
                c = colours[i] or 0
                colours[i] = (c & 0xF0F0F0) | (r << 16) | (g << 8) | b
            else:
                colours[i] = (r * 17 << 16) | (g * 17 << 8) | b * 17
    pointers = {p: (regs.get(0xE0 + 4 * p, 0) << 16) | regs.get(0xE2 + 4 * p, 0) for p in range(8)}
    return regs, colours, pointers


def display(out: str, shaken: bool = False) -> str:
    """TD3_DISPLAY_OK, or TD3_DISPLAY_FAIL naming the first differing pixel or colour. The
    shown frame is VGA memory from byte start x 4 on (the CRTC start in chained mode 13h),
    colour 0 past its end where the VGA wraps (design "Collision shake", owner 2026-12-07);
    shaken (amiga/shake.gdb) needs the start nonzero. The screen is decoded as the chip set
    fetches it with FMODE 3: from each plane's pointer a line of 64-bit words from DDFSTRT
    (40 bytes from $38, a word more for each $20 earlier), the pointer then advanced by the
    plane's modulo, and pixel x the fetched bit x + 64 x (the words more) - the plane's
    BPLCON1 delay."""
    m = re.search(r"^TD3_DISPLAY_DUMP buffer=(\d+) serial=(\d+) mode=(\w+) bpr=(\d+) rows=(\d+) "
                  r"plane=(\d+) frame=(\d+) planes=([\w,]+)", out, re.M)
    if not m:
        return "TD3_DISPLAY_FAIL no dump"
    if int(m[3], 16) != 0x13:
        return f"TD3_DISPLAY_FAIL the guest's video mode is {m[3]}h, not 13h"
    bpr, rows, plane, frame = int(m[4]), int(m[5]), int(m[6]), int(m[7])
    base = [int(p, 16) - frame for p in m[8].split(",")]   # each dump's address
    s = re.search(r"^TD3_DISPLAY_DUMP .* start=(\w+)$", out, re.M)
    if not s:
        return "TD3_DISPLAY_FAIL no CRTC start in the dump line"
    start4 = int(s[1], 16) * 4
    if shaken and not start4:
        return "TD3_DISPLAY_FAIL the CRTC start is 0: no shake to compare"
    vram = (DUMPS / "guest.bin").read_bytes()[::-1]     # reversed: linear A0000h + o at -o
    dac = (DUMPS / "dac.bin").read_bytes()
    cop = (DUMPS / "copper.bin").read_bytes()
    planes = [(DUMPS / f"plane{p}.bin").read_bytes() for p in range(8)]
    if len(vram) != 65536 or len(dac) != 768 or len(cop) != 2400 or plane < frame + bpr * rows or any(len(p) != plane for p in planes):
        return "TD3_DISPLAY_FAIL a dump has the wrong size"
    guest = bytes(vram[start4 + o] if start4 + o < 65536 else 0 for o in range(64000))   # the shown frame
    words = [int.from_bytes(cop[k:k + 2], "big") for k in range(0, len(cop), 2)]
    regs, colours, pointers = copper_display(words)
    con0 = regs.get(0x100, 0)
    if (con0 >> 12 & 7) | (con0 >> 1 & 8) != 8:
        return f"TD3_DISPLAY_FAIL BPLCON0 {con0:04x}h shows not eight planes"
    if regs.get(0x1FC, 0) & 3 != 3 or regs.get(0x094) != 0xB0:
        return f"TD3_DISPLAY_FAIL FMODE {regs.get(0x1FC, 0):x}h, DDFSTOP {regs.get(0x094, 0):x}h: not the 320-pixel FMODE 3 fetch"
    ddfstrt = regs.get(0x092, 0)
    if ddfstrt > 0x38 or (0x38 - ddfstrt) % 0x20:
        return f"TD3_DISPLAY_FAIL DDFSTRT {ddfstrt:x}h is not $38 less whole 64-bit words"
    more = (0x38 - ddfstrt) // 0x20
    con1 = regs.get(0x102, 0)
    if con1 & 0x3300:     # AGA: PF1H1-0 bits 8-9, PF2H1-0 bits 12-13 (35 ns)
        return f"TD3_DISPLAY_FAIL BPLCON1 {con1:04x}h has sub-pixel delay bits"
    # PF1H5-2 bits 0-3 and PF1H7-6 bits 10-11 (odd planes), PF2H5-2 bits 4-7 and PF2H7-6
    # bits 14-15 (even), in lores pixels (the AGA Guide, BPLCON1).
    delay = [(con1 & 15 | (con1 >> 10 & 3) << 4) if p % 2 == 0 else (con1 >> 4 & 15 | (con1 >> 14 & 3) << 4)
             for p in range(8)]
    line = [40 + 8 * more + ((regs.get(0x108 if p % 2 == 0 else 0x10A, 0) ^ 0x8000) - 0x8000) for p in range(8)]
    start = [pointers[p] - base[p] for p in range(8)]
    for p in range(8):
        if pointers[p] % 8 or start[p] < 0 or delay[p] > 64 * more or \
                start[p] + 199 * line[p] + 40 + 8 * more > len(planes[p]):
            return (f"TD3_DISPLAY_FAIL plane {p}'s fetch (BPL{p + 1}PT {pointers[p]:x}, line {line[p]}, "
                    f"delay {delay[p]}) reads outside its buffer at {base[p]:x} or unaligned")
    for y in range(200):
        for x in range(320):
            v = 0
            for p in range(8):
                f = x + 64 * more - delay[p]
                v |= (planes[p][start[p] + y * line[p] + f // 8] >> (7 - f % 8) & 1) << p
            want = guest[y * 320 + x]
            if v != want:
                return f"TD3_DISPLAY_FAIL pixel x={x} y={y}: the screen shows {v:02x}h, the guest {want:02x}h"
    for i in range(256):
        want = 0
        for c in range(3):
            d = dac[i * 3 + c] & 0x3F
            want = want << 8 | (d << 2 | d >> 4)
        if colours[i] is None:
            return f"TD3_DISPLAY_FAIL colour {i} is not set by the copper list"
        if colours[i] != want:
            return (f"TD3_DISPLAY_FAIL colour {i}: the copper list sets {colours[i]:06x}, the DAC "
                    f"{dac[i * 3]:02x} {dac[i * 3 + 1]:02x} {dac[i * 3 + 2]:02x} gives {want:06x}")
    video = real_video(out, guest, dac)
    if video:
        return video
    used = len(set(guest))
    if used < 16:   # a blank frame on a blank screen would match: the drive's frame has many
        return f"TD3_DISPLAY_FAIL the guest's frame has only {used} distinct pixel values"
    return f"TD3_DISPLAY_OK buffer={m[1]} serial={m[2]} start={start4 // 4:x} delay={delay[0]} pixels=64000 colours=256 video=64000 distinct={used}"


def real_video(out: str, guest: bytes, dac: bytes) -> str:
    """'' if every pixel of the emulator's real video (amiga/display.gdb's screenshot) shows
    the guest's frame in its DAC colour (6-bit guns as g << 2 | g >> 4), else the failure."""
    m = re.search(r"^TD3_DISPLAY_VIDEO shown (\d+) -> (\d+)$", out, re.M)
    if not m or not (DUMPS / "video.bin").exists():
        return "TD3_DISPLAY_FAIL no real video captured"
    if m[1] != m[2]:
        return f"TD3_DISPLAY_FAIL a buffer was handed off during the video capture ({m[1]} -> {m[2]})"
    import io
    sys.path.insert(0, str(Path.home() / ".local/share/amiga/pylib"))
    from amigaxdev import barto
    from PIL import Image
    shot = barto.last_screenshot(DUMPS / "video.bin")
    if not shot:
        return "TD3_DISPLAY_FAIL the video capture has no screenshot"
    picture = Image.open(io.BytesIO(shot[1])).convert("RGB")
    if picture.size != VIDEO_SIZE:
        return f"TD3_DISPLAY_FAIL the screenshot is {picture.size}, not {VIDEO_SIZE}"
    px = picture.load()
    rgb = [tuple(g << 2 | g >> 4 for g in dac[3 * k:3 * k + 3]) for k in range(256)]
    ox, oy = VIDEO_ORIGIN
    bad = [a for a in range(64000)
           if any(px[ox + 2 * (a % 320) + i, oy + 2 * (a // 320) + j] != rgb[guest[a]] for i in (0, 1) for j in (0, 1))]
    if bad:
        a = bad[0]
        return (f"TD3_DISPLAY_FAIL the real video: {len(bad)} of 64000 pixels differ, first x={a % 320} "
                f"y={a // 320}: shown {px[ox + 2 * (a % 320), oy + 2 * (a // 320)]}, the guest's {rgb[guest[a]]}")
    return ""


def lines(out: str) -> list[str]:
    return [l for l in out.splitlines()
            if l.startswith(("TD3_SMOKE", "TD3_SHAKE", "TD3_JOY", "TD3_PLANT", "TD3_DISPLAY", "TD3_QUIT", "TD3_DELAY", "TD3_TD2", "TD3_FILE_IRQ", "Gate emulator"))]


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
    ap.add_argument("--plants", default="missing,stop,timer,c2p,palette,rows,silent,withdraw,onsets,kit,delay,opl,frame,sort,proj,span,pair,spritedma,spriteptr,beamcon0,bplcon4,file-irq-hold", help="the plants to run ('' none)")
    ap.add_argument("--no-joystick", action="store_true", help="leave out the joystick run and its plant")
    ap.add_argument("--no-quit", action="store_true", help="leave out the quit run and its plant")
    ap.add_argument("--no-shake", action="store_true", help="leave out the shake run and its plant")
    ap.add_argument("--no-td2", action="store_true", help="leave out the Test Drive II sound run and its plant")
    ap.add_argument("--no-good", action="store_true", help="the plants only")
    ap.add_argument("--exe", type=Path, default=REPO / "amiga/out/Td3.exe",
                    help="the good runs' executable (make package: the image without symbols; "
                         "amiga/out/Td3.elf names its symbols)")
    a = ap.parse_args()
    ok = True
    if not a.no_good:
        runs = [(FIXTURE, ("TD3_SMOKE_OK ", "TD3_DISPLAY_OK "))] + (
            [(JOYSTICK, TOKENS[JOYSTICK])] if not a.no_joystick else []) + (
            [(QUIT, TOKENS[QUIT])] if not a.no_quit else []) + [(DELAY, TOKENS[DELAY])] + (
            [(SHAKE, TOKENS[SHAKE])] if not a.no_shake else []) + (
            [(TD2, TOKENS[TD2])] if not a.no_td2 else [])
        for fixture, tokens in runs:
            out = smoke(REPO / "amiga/out/Td3.elf", a.exe.resolve(), fixture, **({"TD2": "1"} if fixture == TD2 else {}))
            for l in lines(out):
                print(f"good {fixture.stem}:", l)
            passed = all(any(l.startswith(t) for l in out.splitlines()) for t in tokens)
            print(f"good {fixture.stem} run:", " ".join(t.strip() for t in tokens) if passed else "FAIL")
            if not passed:
                print(out[-3000:])
            ok &= passed
        # The Workbench stand-in changes sprite DMA and beam timing during I/O.
        # The file IRQ0 build adds a deterministic wait to an eligible menu read.
        probes = [
            ("osdisplay", "-DTD3_SMOKE_OS_DISPLAY", FIXTURE, ("TD3_SMOKE_OK ", "TD3_DISPLAY_OK ")),
            ("file-irq", "-DTD3_SMOKE_FILE_IRQ", FILE_IRQ, TOKENS[FILE_IRQ]),
        ]
        for name, flags, fixture, tokens in probes:
            built = build_plant(name, flags)
            out = smoke(*built, fixture) if built else ""
            for l in lines(out):
                print(f"good {name}:", l)
            passed = all(any(l.startswith(t) for l in out.splitlines()) for t in tokens)
            print(f"good {name} run:", " ".join(t.strip() for t in tokens) if passed else "FAIL")
            if not passed:
                print(out[-3000:])
            ok &= passed
    plants = [p for p in a.plants.split(",") if p] + (["stick"] if not a.no_joystick else []) + (
        ["answer"] if not a.no_quit else []) + (["still", "waits", "frameend"] if not a.no_shake else []) + (
        ["td2"] if not a.no_td2 else [])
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
        if plant.get("fixture") == TD2:
            env["TD2"] = "1"
        out = smoke(elf, exe, plant.get("fixture", FIXTURE), **env)
        for l in lines(out):
            print(f"plant {name}:", l)
        fixture = plant.get("fixture", FIXTURE)
        tokens = (TOKENS[QUIT] if fixture.name == "quit_no.gdb" else
                  TOKENS.get(fixture, ("TD3_SMOKE_OK", "TD3_DISPLAY_OK")))
        passed = all(any(l.startswith(t) for l in out.splitlines()) for t in tokens)
        named = plant.get("expect", "TD3_SMOKE_") in "\n".join(
            l for l in out.splitlines() if l.startswith(("TD3_SMOKE_", "TD3_SHAKE", "TD3_JOY", "TD3_DISPLAY_", "TD3_QUIT", "TD3_DELAY", "TD3_TD2", "TD3_FILE_IRQ")))
        caught = not passed and named
        print(f"plant {name}:", "caught" if caught else "MISSED")
        ok &= caught
    print("AMIGA SMOKE PASS" if ok else "AMIGA SMOKE FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
