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
2. P3, x86 semantics differential-tested: the gate 3 exit in `docs/phases.md`. P2 has passed:
   the image model `tools/td3_model.py`, `port/` and `annotations/` map the program;
   `make gen` translates every one of the 26,041 executed instruction starts (the audit at
   `tests/audit.csv`, the IRQ0 footprint proof with the sound driver's bounds, hooks and
   dead store); `make static-map-check` holds the coverage, the indirect sites
   (`make indirect-sweep`), the code writes of every trace by kind and writer, and the sync
   set frozen in `manifest/sync-set.tsv` (1,170 poll points, 8 hold sites: a change
   re-records every long reference); `make surface-check` the external surface
   (`docs/external-surface.md`); names in `disasm/symbols.csv`. `src/port/` is measured on the
   reference (`make port-check`, `make dos-probe`), and the runtime's own EXEC unpacks TD3.EXE
   byte for byte (`RT_EXEC_EXEPACK`).
   Next: the differential of the shared translator's IR semantics against Unicorn on this
   game's forms, the synthetic space and boundary corpora and straight-line blocks of game
   code, flags compared where defined, with the reference's undefined-flag profile, and its
   sabotage plants (Ultima Underworld's `tests/x86_diff.py`, adapted at a pinned commit with
   the binding `tools/uc.py`).
   For P4: the host IRQ0 monitor must carry a rule for each runtime row the proof relies on:
   the dead store's span (a read of DS:CADD-CAE2 bytes the store at 1B8B5 last wrote fails),
   the bounds of `irq-bounds.csv` at handler entry and return, the load bounds of
   `irq-load-bounds.csv` (the script command word at 1B896 in 1..12, command 11's operand at
   1B9CB in 0Ch..52h) at every execution, and the SI entry bounds of `irq-entry-bounds.csv`
   (1B33E even 00h-14h, 1B1C1 00h-15h, owner 2026-12-06) at every entry, the walk that
   measured them covering only the songs these routes played.
   Acceptance: gate 3.
3. After the port is done: separate the simulation from the rendering (design "Frame
   rate"): a fixed-rate simulation step, rendering as fast as the machine allows,
   interpolated between world steps. Planned with its validation once the port plays.
