# Open work

In playbook order (shared `docs/playbooks/new-port-playbook.md`). The archive and the three
360 KB floppy images are pinned (`make dos-disks`) and inventoried without running them
(`make inspect`, [source inventory](source-inventory.md)): three EXEPACK executables, all
8086 in the statically reached code. Items 1–2 need no owner decision; item 3 brings the
owner the evidence for theirs. Later phases are added from the donor's `docs/phases.md` in
item 3.

1. The reference emulator and the run driver (shared `reference/dos-reference.md`, "The
   emulator build", "The patch set", "The machine" and "Runs").
   The emulator is AmigaXDev's shared scripted DOSBox-X, `$AMIGA_DOSBOX_X`, at the AmigaXDev
   commit in `manifest/references.tsv`, with its base commit and series digest pinned in
   `manifest/dosbox-x.tsv`; `tools/dosbox_x_check.sh` (in `make check`) checks the installed
   build and the pins before every reference run. Copy no sibling's build script, tree check
   or patches. Settings are the shared `DOSREF_` ones; `DOSREF_TRACE=1` needs `DOSREF_ROOT`
   and `DOSREF_DATE`. Game-specific patches, if any are needed later, go in `tools/patches/`
   with an `ORDER`, built with `"$AMIGA_DOSBOX_X_BUILD" --patches tools/patches
   ~/.local/src/td3-dosbox-x` and checked before each run with `python3 -m
   amigaxdev.dos.dosbox_x verify ~/.local/src/td3-dosbox-x --patches tools/patches`; only
   then is a `make dos-emulator` target needed.
   Remaining: the run code in `tools/` (no shared run driver yet, AmigaXDev open work 1): a
   fresh run directory, C: mounted by a relative path, the mixer kept running
   (`SDL_AUDIODRIVER=dummy`, no `-silent`, no `mixer nosound`), the PID recorded and stopped
   through `fsuae_kill_recorded`, CPU-time limits and emulated-time limits.
   All three executables are EXEPACK: DOSBox-X unpacks it itself by default (the trace arms at
   the unpacked entry and maps the unpacked image); with `dos exepack=none` the stub runs as on
   a PC and the trace arms at the stub (`DOSREF_IMAGE_BYTES=165744` for `TD3.EXE`). Choose one
   in P1 before the first reference and record it in `docs/design.md`.
   Acceptance: `make check` runs the installed-build check and fails on a changed series or
   base pin (done); the run driver's limits and stop end a planted endless run with its
   named exit status.
2. Install and configure the game with its original installer, or copy it as the release
   documents if it has none.
   Script it on emulated time and screen state (shared `reference/dos-reference.md`,
   "Install and configure with the original installer"), from fresh copies of the images.
   The inventory allows one union A: directory (no repeated names, no labels); `INSTALL.EXE`
   copies through `c:\command.com`, so C: needs one; `SETUP.EXE` takes the owner's VGA 256
   and Ad Lib/Sound Blaster choices ([design](design.md)).
   Acceptance: `make dos-install` prints INSTALL PASS only from a positive DONE marker; the
   installed tree equals `manifest/dos-installed.sha256`, and two independent installs are
   identical. A configure step (video, sound and input choices), if any, is pinned in
   `manifest/dos-configured.sha256`. A negative control fails. `make dos-play` opens a
   window on a fresh copy.
3. Feasibility and the owner decisions.
   With the installed game: the frame-limiter probe on the heaviest scene the first minutes
   of driving reach (shared playbook §2, "Price the target"), the game's pacing and any
   CPU-speed calibration, the video modes, sound and input devices, memory, EMS and XMS
   use, and copy protection. Put the approach, donor and commit, CPU, chipset, memory,
   sound, input, copy-protection, IRQ0-delivery and early-release rows to the owner with
   this evidence and the census (source inventory).
   Acceptance: the owner's choices are in `docs/design.md`. Then P0 lands as one commit:
   the donor's translator rules into `AGENTS.md`, its `docs/phases.md` and
   `docs/translator-design.md` copied with each decision marked kept or changed, the
   donor pinned in `manifest/references.tsv`, `docs/upstream.md` started, and
   `docs/port-plan.md` rewritten from draft to the plan.
4. P1, the reference loop: the gate 1 exit in the donor's `docs/phases.md`.
   Acceptance (before the copy): one command boots the installed game from a disposable
   copy, reaches the first named milestones past the intro (copy protection answered by
   script if present) by guest state, with scene checks at each route's end, writes
   reproducible RAM, VRAM and DAC captures, and the entry dump agrees with the image
   rebuilt from the files and the loader model.
5. P2, the static and live map: the gate 2 exit in the donor's `docs/phases.md`.
   Acceptance (before the copy): the module mechanism, entry points, indirect targets,
   interrupts, ports, video use and driver interface are mapped; static map and traces
   agree, no executed byte is unclassified, and the sync set is frozen with its
   fingerprint.
