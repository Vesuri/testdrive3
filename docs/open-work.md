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
   (no indirect reads, no checksum, including a car change and the course selection).
   Still open: confirm the INFERRED names (lives, totals, legs, opponent) by trace; run the
   read watch on routes through the third car, the play-disk drive selection and a finished
   leg and course (the last needs a route that steers along the road: keys chosen pass by
   pass from snapshots of repeated deterministic runs). The reference route answers right
   (`tools/code_wheel.py` derives the answer each run). The bypass then sets DS:0088 from
   start-up and removes the clear at 055B4, so every reader takes the right-answer path.
   Acceptance for the bypass, in the port: no question shown, and the port matches the
   reference's right-answer run, including drives past two race-clock minutes and a whole
   course.
2. P1, the reference loop: the gate 1 exit in `docs/phases.md`.
   Built ahead of the other decisions, at the reference's fixed 1,800 cycles (design "Reference
   machine"): `make ref` runs the right-answer
   route twice from disposable copies, reaches the milestones question, right and the 150th
   driving pass by guest state (DS:0086, DS:0088), requires RAM, VRAM and DAC equal between
   the runs at each, and writes each run's per-pass wait steps (`waits.csv`, a probe at
   07BEB) for the shared pass limiter's replay (AmigaXDev 12f83eb); `make entry` checks the
   entry dump against the image rebuilt from the files and the loader model (all 165,744
   bytes at load segment 105B). `make ref` also checks the last snapshot's scene
   (`tools/scenes.py`, `manifest/scenes.tsv`: the cockpit crop's hash, the sky band and the
   road ahead of the bonnet). Both have planted defects.
   Still open: the route does not drive. Its script's key taps are too short for the game's
   per-pass key read at 1,800 cycles, so the car waits on the start line in Park, speed 0 at
   the 150th pass (source inventory, "Pacing"). Held keys on pass counts (`DOSREF_KEYS`) do
   drive it, but today's trace holds every snapshot until the key list ends, which would
   stop the question and right milestones; AmigaXDev is adding a `/K` snapshot form (counted
   after K released keys). With it, the drive milestone moves to a moving car and the scene
   rows are re-measured on that route (they already hold on a moving frame). Every reference
   run starts with `tools/dosbox_x_check.sh`.
   Acceptance: one command boots the installed game from a disposable
   copy, reaches the first named milestones past the intro (copy protection answered by
   script) by guest state, with scene checks at each route's end, writes reproducible RAM,
   VRAM and DAC captures, and the entry dump agrees with the image rebuilt from the files
   and the loader model.
3. P2, the static and live map: the gate 2 exit in `docs/phases.md`.
   Started: the translator (AmigaXDev 66adfc4) and the runtime (a331ea7) are vendored
   (`make vendor-check`); the image model `tools/td3_model.py` (the unpacked image, 35 code
   segments from the static descent, the trace corpus), `port/` (8086, no overlays, async
   interrupts, no drivers, no EMS; load segment 105Bh; vectors 00h, 08h, 09h and 24h; the BIOS
   INT 08h at FFEA5h) and the first annotations (`modules.csv`, `entries.csv`,
   `irq-handlers.csv`, `indirect.csv` for the IRQ0 handler's BIOS chain, `irq-ports.csv`) are
   in. `python3 -m translator.gen` descends the whole program (the C run-time exit's indirect
   call at 1920D stops flow, its target 192D6 in `noreturn.csv`) and stops in the IRQ0
   footprint proof inside the sound driver's tick (1AA1:03DA, called by the handler). Its
   hooks and dispatches are followed (`irq-hooks.csv`: the two tick hooks, the five Ad Lib
   device hooks at 9 sites, the event and command tables; `indirect.csv` their targets;
   `irq-ports.csv` the OPL), and the one error left is the command loop's store at 1B8B5,
   which writes the interrupted DI to channel 0's pointer DS:CADD whenever channel 2 is idle
   (source inventory, "Pacing": a value never read on these routes): asked of AmigaXDev, with
   lockstep masking DS:CADD. `src/port/` is in, every value measured on
   the reference (`make port-check`, `make dos-probe`): the PSP and MCBs as LOADFIX leaves
   them, 113 vectors, the BDA, the SDA, the drive answers, the attribute palette, the PIC
   mask; every runtime module compiles against it. It already sets three names AmigaXDev
   agreed to add to the runtime: `RT_EXEC_EXEPACK` (the runtime unpacks the EXEPACK root
   and enters with the stub's exit state; the stub's 18 bytes of interrupt frames below its
   stack are masked in lockstep), `RT_PIT_UNLATCHED` (the seed mix at 0C850 reads 40h and 42h
   without a latch; the platform answers channel 2's frozen 0529h) and `RT_PSP_HANDLER_SEG`
   (the PSP's INT 23h/24h segment, COMMAND.COM's 0701h, not the parent LOADFIX's 0814h).
   Next: the proof's answer for the store at 1B8B5 and the three runtime options synced; then
   generation's next stops.
   Acceptance: the module mechanism, entry points, indirect targets,
   interrupts, ports, video use and driver interface are mapped (the code writes are
   classified, source inventory "Writes to code segments": a data ring, 24 patched
   immediates in executed code, a saved vector; sent to AmigaXDev); static map and traces
   agree, no executed byte is unclassified, and the sync set is frozen with its
   fingerprint.
4. After the port is done: separate the simulation from the rendering (design "Frame
   rate"): a fixed-rate simulation step, rendering as fast as the machine allows,
   interpolated between world steps. Planned with its validation once the port plays.
