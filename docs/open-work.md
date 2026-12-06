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
2. P5, the vertical slice on the A1200 model: the gate 5 exit in `docs/phases.md`. P4 has
   passed: `make m68k-diff` (the lowering) and `make host-run` (`tests/host_run.py`, host
   lockstep from Ultima Underworld: the host image with `port_copy_bypass` 0 against the
   newest host reference of `tools/ref_loop.py --host`, its services, hardware interrupts at
   the poll points, keys, 3DAh, PIT and OPL status replayed, stopping at the first
   difference; question, right and drive pass with RAM, frame, DAC and the machine bytes the
   guest read equal, then 11 plants caught). `make host-play` runs the image freely through
   the bypass into the drive.
   The A1200 image (`make amiga`: `src/platform/amiga/` from Ultima Underworld, AGA 256
   colours by c2p at each present, IRQ0 asynchronous from a CIA-B timer at the rate the game
   programs, the game's own INT 09h for the keys, port 2's digital joystick as the gameport's
   stick A, silent: the OPL writes reach the runtime's register file) boots on the shared
   `a1200-030` preset into the drive: `make smoke` (`amiga/smoke.gdb`, `tests/amiga_smoke.py`:
   Enter on the game's state byte into the drive, then 30 visits of T_0794A with the CIA rate,
   the asynchronous ticks, the shown frames and the keys checked; a missing data file, a
   planted stop and the timer's rate ignored are caught); `make amiga-play` opens a window.
   Still open for gate 5: the joystick read on the Amiga (Ctrl-J, the calibration and steering
   from port 2, by the harness's `monitor input`: `amiga/joystick.gdb`,
   `tests/amiga_smoke.py --joystick`, not yet passing: the shared runtime's production
   `rt_keyboard_drain()` at every service INT hands pending keys to the BIOS model although
   the game's own INT 09h is installed, `RT_KEY_DRAIN_GUARD` needing `RT_KEY_INT15`, so the
   Ctrl-J make reaches the game only by chance; reported to AmigaXDev), and the host IRQ0 monitor the asynchronous
   delivery relies on (design "IRQ0 delivery"; `tests/irq_monitor.py` from Ultima Underworld,
   the hook in `tests/host_run.py`), with a rule for each runtime row the proof relies on:
   the dead store's span (a read of DS:CADD-CAE2 bytes the store at 1B8B5 last wrote fails),
   the bounds of `irq-bounds.csv` at handler entry and return, the load bounds of
   `irq-load-bounds.csv` (the script command word at 1B896 in 1..12, command 11's operand at
   1B9CB in 0Ch..52h) at every execution, and the SI entry bounds of `irq-entry-bounds.csv`
   (1B33E even 00h-14h, 1B1C1 00h-15h, owner 2026-12-06) at every entry, the walk that
   measured them covering only the songs these routes played. No sibling port's monitor
   has these rules yet. The frame cap (design "Frame rate") is in the port: an
   `annotations/hle.csv` hook at the driving pass's wait (07BE3) holds it to 29 ticks while
   `port_frame_cap` is 1 (host lockstep clears it); `make frame-cap` checks every capped pass
   at 29 ticks or more on the host image against an uncapped control. Then the playable
   pre-alpha.
   Acceptance: gate 5.
3. After the port is done: separate the simulation from the rendering (design "Frame
   rate"): a fixed-rate simulation step, rendering as fast as the machine allows,
   interpolated between world steps. Planned with its validation once the port plays.
