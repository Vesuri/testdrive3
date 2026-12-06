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
2. P4, the 68020 back end on a host 68k core: the gate 4 exit in `docs/phases.md`. P2 and
   P3 have passed (`make static-map-check`, `make surface-check`, `make x86-diff`). The
   lowering half passes: `make m68k-diff` (`tests/m68k_gate.py`, the 68020 differential from
   Ultima Underworld: the boundary corpus, the forms, space and blocks corpora and the
   generated program's blocks in $AMIGA_JOBS shards with no mismatch, then the sabotage
   plants, 98 run and caught, 42 deferred with a checked reason: no EMS, an 80186 opcode the
   8086 decoder rejects, no target in this program, or (one) text equivalent here at four
   states on every block it changes). The host image builds (`make host`:
   `build/host/td3.elf`, the runtime, `src/port/`, the generated program and the host
   platform of `src/platform/host/`) and runs freely on Unicorn 68020 (`make host-play`,
   `tools/host_play.py`, a development run with no reference: IRQ0 by instruction count, 3DAh
   and the PIT modelled) from the start through the select screen, past the bypassed question,
   into the drive to its 200th pass. The frame boundary is `annotations/frame-calls.csv`: the
   156 far calls whose callees store to A000h by the program's own flow, covering the 20
   writers the traces saw (`make frame-calls`, planted).
   Next: host lockstep to the first milestones (question, right, drive). `tests/host_run.py`,
   `tests/irq_monitor.py`, `tests/rep_replay.py` and `tools/memwatch.c` are to be adapted from
   Ultima Underworld (be7b027): the reference's services, hardware interrupts at the poll
   points (`DOSREF_POLLS`), the 3DAh, PIT (40h) and OPL status (388h) reads replayed
   (`DOSREF_RETRACE`, `DOSREF_SB`), the REP slices (`DOSREF_REP_CHUNKS`), the key script by
   pass counts, with `port_copy_bypass` 0 so the original question runs; host references are
   recorded with them by a `--host` mode of `tools/ref_loop.py`.
   The host IRQ0 monitor must carry a rule for each runtime row the proof relies on:
   the dead store's span (a read of DS:CADD-CAE2 bytes the store at 1B8B5 last wrote fails),
   the bounds of `irq-bounds.csv` at handler entry and return, the load bounds of
   `irq-load-bounds.csv` (the script command word at 1B896 in 1..12, command 11's operand at
   1B9CB in 0Ch..52h) at every execution, and the SI entry bounds of `irq-entry-bounds.csv`
   (1B33E even 00h-14h, 1B1C1 00h-15h, owner 2026-12-06) at every entry, the walk that
   measured them covering only the songs these routes played. No sibling port's monitor
   has these rules yet.
   Acceptance: gate 4.
3. After the port is done: separate the simulation from the rendering (design "Frame
   rate"): a fixed-rate simulation step, rendering as fast as the machine allows,
   interpolated between world steps. Planned with its validation once the port plays.
