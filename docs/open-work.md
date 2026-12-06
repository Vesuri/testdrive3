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
   (`tools/code_wheel.py` derives the answer each run). The bypass then sets DS:0088 from
   start-up and removes the clear at 055B4, so every reader takes the right-answer path.
   Acceptance for the bypass, in the port: no question shown, and the port matches the
   reference's right-answer run, including drives past two race-clock minutes and a whole
   course.
2. P4, the 68020 back end on a host 68k core: the gate 4 exit in `docs/phases.md`. P3 has
   passed: `make x86-diff` runs `tests/x86_diff.py` (from Ultima Underworld) over the game's
   732 instruction forms, the synthetic space and boundary corpora and blocks of game code in
   $AMIGA_JOBS shards, about 145,000 cases with no mismatch; Unicorn's RETF without the 16-bit
   SP wrap is settled by the unpatched heavy-debug DOSBox-X single step (`make dos-oracle`,
   `tests/dosbox_retf.py`); its sabotage plants are each caught, and the six on 80186 forms are
   checked as rejected by the decoder under the 8086 option instead. P2 is mapped and checked
   by `make gen`, `make static-map-check` and `make surface-check`; the sync set is frozen in
   `manifest/sync-set.tsv`.
   Next: the 68020 lowering against the IR on Unicorn 68020 (`tests/m68k_diff.py`, the
   instruction corpora, and `tests/m68k_blocks.py`, the generated program's blocks, from
   Ultima Underworld; the forms corpus has passed, 4,980 cases), with their sabotage plants;
   then the host build (the runtime, `src/port/` and the generated program for Unicorn
   68020, a host platform) and host references recorded with interrupts only at the poll
   points (`DOSREF_POLLS`), in lockstep to the first milestones (question, right, drive).
   The host IRQ0 monitor must carry a rule for each runtime row the proof relies on:
   the dead store's span (a read of DS:CADD-CAE2 bytes the store at 1B8B5 last wrote fails),
   the bounds of `irq-bounds.csv` at handler entry and return, the load bounds of
   `irq-load-bounds.csv` (the script command word at 1B896 in 1..12, command 11's operand at
   1B9CB in 0Ch..52h) at every execution, and the SI entry bounds of `irq-entry-bounds.csv`
   (1B33E even 00h-14h, 1B1C1 00h-15h, owner 2026-12-06) at every entry, the walk that
   measured them covering only the songs these routes played.
   Acceptance: gate 4.
3. After the port is done: separate the simulation from the rendering (design "Frame
   rate"): a fixed-rate simulation step, rendering as fast as the machine allows,
   interpolated between world steps. Planned with its validation once the port plays.
