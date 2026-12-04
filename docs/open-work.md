# Open work

In playbook order (shared `docs/playbooks/new-port-playbook.md`). The three 360 KB floppy
images are pinned (`make dos-disks`) and inventoried without running them (`make inspect`):
three EXEPACK executables, 8086 in the statically reached code. The game is installed and
configured by its own INSTALL.EXE and SETUP.EXE on the shared reference DOSBox-X
(`make dos-install`, `tools/dosref_run.py`) and plays in a window (`make dos-play`)
([source inventory](source-inventory.md)). Item 1 brings the owner the evidence for their
decisions. Later phases are added from AmigaXDev's phase gates in P0.

1. Feasibility and the owner decisions.
   With the installed game: the doubled-cycles repeat of the pricing probe (source inventory
   "Pacing": a median 442,786 instructions of work a pass on the heaviest stretch, set by the
   work), with the route's keys triggered on pass counts; the joystick and the other
   sound devices if the owner wants them (the census, source inventory "Devices and
   services", covers keyboard and Ad Lib: no EMS, XMS, mouse or CPU-speed calibration); and
   copy protection (a code wheel; a wrong answer allows two minutes of driving;
   the owner's decision is a complete bypass, design "Copy protection"). For the bypass (source inventory, "Copy protection": the question,
   the comparison, the flag DS:0088 and its 12 direct accesses are traced): confirm the INFERRED
   names (lives, totals, legs, opponent) by trace; run the read watch (no indirect reads and
   no checksum on four routes, including a car change and the course selection) on a route
   that finishes a leg and a course. The reference route answers right
   (`tools/code_wheel.py` derives the answer each run). The bypass then sets DS:0088 from start-up and removes the clear at 055B4, so
   every reader takes the right-answer path. Acceptance for the bypass, later: no question
   shown, and the port matches the reference's right-answer run, including drives past two
   race-clock minutes and a whole course.
   Pacing is traced (`make pace`, source inventory "Pacing"): the 29.1 Hz cap binds at
   25,000 cycles; the race clock and the car's motion step 0.2 s a pass, so real time is
   5 passes a second, a 29-tick wait; the only per-tick term is the (ticks + 17) steering
   step; the waits advance the random-number generator once an iteration. Put the cap's
   rate to the owner (decided: the port limits it, design "Frame rate"). Sent to AmigaXDev
   for the pass-limiter hook (fe61254): the rate, the wait point 078C:031D and the
   generator steps in the wait. Put the approach, donor and commit, CPU, chipset, memory,
   sound, input, copy-protection, IRQ0-delivery and early-release rows to the owner with
   this evidence and the census (source inventory). The approach is set: the shared
   AmigaXDev translator and runtime ([design](design.md)); send AmigaXDev the device and
   interface facts as they are measured (ports, video registers, sound, PIT, input, EMS/XMS,
   DOS and BIOS calls, code writes), since they set what the shared runtime covers first.
   Acceptance: the owner's choices are in `docs/design.md`. Then P0 lands as one commit:
   the shared translator's rules and phase gates into `AGENTS.md` and `docs/phases.md` from
   AmigaXDev, `docs/port-plan.md` rewritten from draft to the plan.
2. P1, the reference loop: the gate 1 exit in `docs/phases.md`.
   Built ahead of the decisions, at fixed 25,000 cycles: `make ref` runs the right-answer
   route twice from disposable copies, reaches the milestones question, right and the 300th
   driving pass by guest state (DS:0086, DS:0088), requires RAM, VRAM and DAC equal between
   the runs at each, and writes each run's per-pass wait steps (`waits.csv`, a probe at
   07BEB) for the shared pass limiter's replay (AmigaXDev 12f83eb); `make entry` checks the
   entry dump against the image rebuilt from the files and the loader model (all 165,744
   bytes at load segment 105B). Both have planted defects.
   Still open: the EXEPACK row in [design](design.md) (the stubs run as on a PC in this
   build; trace from the stub with `DOSREF_IMAGE_BYTES=165744`, or another choice the owner
   makes), the fixed cycle count (no CPU-speed calibration was found, source inventory
   "Devices and services"; the cycle count sets the generator's steps and the question),
   the machine's memory (the game uses conventional memory only), scene checks (stable
   crops) at each route's end, and the gate 1 text from AmigaXDev in P0. Every reference
   run starts with `tools/dosbox_x_check.sh`.
   Acceptance (before the copy): one command boots the installed game from a disposable
   copy, reaches the first named milestones past the intro (copy protection answered by
   script) by guest state, with scene checks at each route's end, writes reproducible RAM,
   VRAM and DAC captures, and the entry dump agrees with the image rebuilt from the files
   and the loader model.
3. P2, the static and live map: the gate 2 exit in `docs/phases.md`.
   Acceptance (before the copy): the module mechanism, entry points, indirect targets,
   interrupts, ports, video use and driver interface are mapped (classify the cs:[bx+di]
   word stores from 0AAD:1215–0AAD:1285 into 0FFFh-masked rings in executed paragraphs as
   data or code, and send the answer to AmigaXDev for the shared translator's code-write
   handling); static map and traces
   agree, no executed byte is unclassified, and the sync set is frozen with its
   fingerprint.
4. After the port is done: separate the simulation from the rendering (design "Frame
   rate"): a fixed-rate simulation step, rendering as fast as the machine allows,
   interpolated between world steps. Planned with its validation once the port plays.
