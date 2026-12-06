# Open work

In phase order ([phases](phases.md); shared `docs/playbooks/new-port-playbook.md`). The three
360 KB floppy images are pinned (`make dos-disks`) and inventoried without running them
(`make inspect`); the game is installed and configured by its own INSTALL.EXE and SETUP.EXE
on the shared reference DOSBox-X (`make dos-install`, `tools/dosref_run.py`) and plays in a
window (`make dos-play`) ([source inventory](source-inventory.md)). The owner decisions are in
[design](design.md).

1. Copy protection: the evidence for the bypass (a code wheel; a wrong answer allows two
   minutes of driving; the owner's decision is a complete bypass, design "Copy
   protection"). Traced so far (source inventory, "Copy protection"): the question, the
   comparison, the flag DS:0088 and its 12 direct accesses, and the read watch on four routes
   (no indirect reads, no checksum, including a car change and the course selection), and
   `make read-watch` checks it on the third car and the play-disk drive selection.
   Still open: confirm the INFERRED names (lives, totals, legs, opponent) by trace; run the
   read watch on a route through a finished leg and course (it needs a route that steers
   along the road: keys chosen pass by pass from snapshots of repeated deterministic runs). The reference route answers right
   (`tools/code_wheel.py` derives the answer each run). The bypass is in the port as two
   `annotations/hle.csv` rows (services in `src/port/port_entry.i`, on while
   `port_copy_bypass` is 1): the question's far call at 00176 skipped with its right-answer
   return (AX = 0, so the game's own code sets DS:0088 at 00182), and the clear at 055B4
   skipped; `make host-play` reaches the drive through it without the question. DS:0088 is
   not set from start-up: the game's own store at 00182 sets it where the reference's
   right-answer run does, so a reader before it (0027B, if it runs first) sees what it sees
   on that run, which is the acceptance.
   Acceptance for the bypass, in the port: no question shown, and the port matches the
   reference's right-answer run, including drives past two race-clock minutes and a whole
   course.
2. P5, the vertical slice on the A1200 model, has passed gate 5 (`docs/phases.md`). P4 has
   passed: `make m68k-diff` (the lowering) and `make host-run` (`tests/host_run.py`, host
   lockstep from Ultima Underworld: the host image with `port_copy_bypass` 0 against the
   newest host reference of `tools/ref_loop.py --host`, its services, hardware interrupts at
   the poll points, keys, 3DAh, PIT and OPL status replayed, stopping at the first
   difference; question, right and drive pass with RAM, frame, DAC and the machine bytes the
   guest read equal, then its plants caught). `make host-play` runs the image freely through
   the bypass into the drive.
   The A1200 image (`make amiga`: `src/platform/amiga/` from Ultima Underworld, AGA 256
   colours by c2p at each present, IRQ0 asynchronous from a CIA-B timer at the rate the game
   programs, the game's own INT 09h for the keys, port 2's digital joystick as the gameport's
   stick A, the OPL re-hosted on Paula each field by the shared `fm_paula.c` through Ultima
   Underworld's `Audio.cpp`, the LED filter off while running) boots on the shared
   `a1200-030` preset into the drive: `make smoke` (`amiga/smoke.gdb`, `tests/amiga_smoke.py`:
   Enter on the game's state byte into the drive, then 30 visits of T_0794A with the CIA rate,
   the asynchronous ticks, the shown frames, the keys and the sound checked (Paula given an
   audible loop in at least 3 of 4 fields since the drive began, every one MEASURED, and
   key-on restarts; muting every OPL channel caught); then the display,
   `amiga/display.gdb`: at a later loop head with the display settled, the shown buffer
   decoded as its copper list fetches it (bitplane pointers, BPLCON0, the moduli, the colours
   through BPLCON3's bank and LOCT) equals the guest's mode 13h frame in all 64000 pixels and
   rt_dac in all 256 colours (TD3_DISPLAY_OK); a missing data file, a planted stop, the
   timer's rate ignored, a c2p row overwritten, a palette entry flipped and the dirty rows
   below 160 dropped are caught; then the joystick,
   `amiga/joystick.gdb`: Ctrl-J at the drive's 11th pass turns joystick steering on and
   calibrates from port 2, the steering bits following the stick, a stick left unread caught;
   the production key drain leaves keys to the game's own INT 09h, `RT_KEY_DRAIN_GUARD`);
   `make amiga-play` opens a window. The host IRQ0 monitor the asynchronous delivery relies on
   (design "IRQ0 delivery") runs in `make host-run`: `tests/irq_monitor.py` from Ultima
   Underworld (`tools/memwatch.c` its mask) with the donor's rules (handler accesses inside
   the footprint, the proved stack depth, main accesses meeting a fixed class from a sync row,
   IF clear or a service, buffer races) and one for each runtime row the proof relies on: the
   dead store (each 1B8B5 inside DS:CADD-CAE2, a read of a byte it wrote last while dead
   fails), the `irq-bounds.csv` bounds at handler entry, return and the elements a read takes
   (the script pointers DS:CADD-CAE2 as 91FEh-93FFh or the idle sentinel 0, the translator
   narrowing the not-equal edge of the handler's `or di,di` at 1B883, so its script reads lie
   at DS:91FE-9404), the word table alignment at 1B87F, the `irq-load-bounds.csv` loads (1B896
   1..0Ch, 1B9CB 0Ch..52h) at every execution and the `irq-entry-bounds.csv` SI bounds (1B33E
   even 00h-14h, 1B1C1 00h-15h, owner 2026-12-06) at every entry, each with a plant. The 25
   main-code accesses the host runs found meeting the footprint (the tick count, the key
   bytes, the sound driver's variables) are `annotations/irq-sync.csv` rows the proof lowers
   as sync. The load, entry and sync rows cover only the routes and songs these runs played:
   another route can still stop the monitor by name. The frame cap (design "Frame rate") is in the port: an
   `annotations/hle.csv` hook at the driving pass's wait (07BE3) holds it to 29 ticks while
   `port_frame_cap` is 1 (host lockstep clears it); `make frame-cap` checks every capped pass
   at 29 ticks or more on the host image against an uncapped control. The pre-alpha archive
   (`make package`, `tools/package_release.py` from Ultima Underworld, `release/ReadMe`,
   `VERSION`): the image without symbols and the ReadMe in a drawer under `build/package/`,
   extracted and compared, a planted original refused, then the extracted image's smoke and
   joystick runs. The exit (`make quit` on the reference, MEASURED; `amiga/quit.gdb` in `make
   smoke`): Esc and Y in the drive, then at the select screen, the exit's string by AH=09h
   (`RT_DOS_WRITE_STRING`), INT 10h AH=03h (`RT_VIDEO_CURSOR_READ`), the C run-time's exit
   procedure at 1A9E6 (the sweep's row for the `lcall [di]` at 1936F), AH=4Ch with code 0,
   the program's result 0 to DOS and the chipset's DMA and interrupt enables as at the
   takeover; an answer of N is caught on its field bound. The ReadMe states 2 MB of Fast RAM (owner,
   design "Memory"). The platform's display queue withdraws the queued frame at each present
   (`DisplayQueue::begin`), so presents that come every field and take about a field would
   never show one and starve the guest (MEASURED once, with the shared runtime at f1dcfa5):
   `make smoke` fails when a queued buffer waits more than 4 fields unshown since the drive
   began (1 on a1200-030), a plant dropping 3 of 4 queued buffers caught. The 3DAh status from the
   beam has bit 3 only in a 4-line retrace pulse after the display and bit 0 through the
   vertical blank: the palette load's wait at 0C15:0ADE (six reads of blank without retrace,
   05h 103,055 times on the reference's drive25k, 0Dh 34) found only horizontal blanks under
   bit 3 for the whole vertical blank, 231 fields for a fade-out, now 19 on a1200-030
   (scratch fixture; the reference's fade not yet timed). Open: the joystick run read left
   00 with JOY1DAT FF00h held for 100 fields in 1 of 5 runs (4 reruns pass; the earlier right
   00 in 2 of 6 likely the same fault, its cause unknown). The collision shake (0E0A:0EA0:
   CRTC starts F0h, 50h, 50h, 0 from 1749:000D, nonzero on every longer reference drive) is
   shown from VGA memory at start x 4 (shared runtime at AmigaXDev 2866778); on a1200-030 the
   reference route's Up taps reach it without a stop (scratch fixture), its pixels under the
   offset not yet compared on the Amiga.
   Gate 5 passed on 2026-12-06: `make smoke` on `a1200-030` builds the image from generated code,
   reaches the drive (TD3_SMOKE_OK at the 30th visit of T_0794A), shows the guest's frame on
   the AGA screen pixel for pixel (TD3_DISPLAY_OK), checks the CIA rate and the asynchronous
   ticks, reads the keys and the joystick (TD3_JOY_OK) and quits to the Shell (TD3_QUIT_OK),
   each plant caught. The sound: 60 drive passes take 608 fields silent and 609 with it on
   a1200-030, both at the frame cap (MEASURED, scratch fixture); how close the re-hosted sound
   is to the reference's OPL is the shared re-hoster's own check (AmigaXDev), not yet heard
   against the reference by the owner. Next, after P5 (`docs/phases.md`): whole-game
   lockstep with the bypass validated against the right-answer run, then the speed work.
3. After the port is done: separate the simulation from the rendering (design "Frame
   rate"): a fixed-rate simulation step, rendering as fast as the machine allows,
   interpolated between world steps. Planned with its validation once the port plays.
