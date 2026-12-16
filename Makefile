SHELL := /bin/bash
.DEFAULT_GOAL := help
ENV := . amiga/env.sh &&

.PHONY: td2-player help verify-input dos-disks inspect test-inspect dos-install dos-play opl-traces pace price entry ref joy read-watch quit dos-probe port-check vendor-check indirect-sweep frame-calls fkeys gen static-map-check surface-check x86-diff m68k-diff host host-play pass-map render-seam skip-draw input-survey frames sched-check substep-probe predict-probe substep-check world-alone frame-cap menu-spin host-run amiga amiga-pass amiga-25 amiga-fixed smoke amiga-price speed-profile native-check amiga-play package dos-oracle check donor-sound install-helper

help:
	@echo 'make verify-input   verify the staged floppy archive (manifest/originals.sha256)'
	@echo 'make dos-disks      extract the three 360 KB images into tmp/dos/disks and verify them'
	@echo 'make inspect        inventory the disks without running them (tmp/dos/inspect); INSPECT PASS'
	@echo 'make test-inspect   planted defects against the unpack, census and FAT12 checks'
	@echo 'make dos-install    install and configure with INSTALL.EXE and SETUP.EXE, scripted; INSTALL PASS'
	@echo 'make pace           measure the driving loop pacing on the reference (CYCLES=fixed 1800)'
	@echo 'make entry          the memory at the game entry against the image rebuilt from the files'
	@echo 'make ref            the reference loop: two runs, milestones, equal captures (CYCLES=fixed 1800)'
	@echo 'make opl-traces     the reference'"'"'s OPL traces of the songs (the title, the drive route) into tmp/dos/opl/, for the Amiga build'"'"'s drum kit'
	@echo 'make vendor-check   the vendored AmigaXDev translator and runtime are unedited copies of their pins'
	@echo 'make price          instructions of work a driving pass, inputs on pass counts (CYCLES=fixed 1800)'
	@echo 'make joy            joystick steering on the reference: calibration, left, right, centre'
	@echo 'make read-watch     the copy-protection flag reads on the third-car and play-disk routes'
	@echo 'make indirect-sweep the indirect sites, their table and traced targets against annotations/indirect.csv'
	@echo 'make frame-calls    the far calls whose callees store to A000h against annotations/frame-calls.csv'
	@echo 'make fkeys          the F5, F10 and F1 screens of the drive traced on the reference, for make frame-calls'
	@echo 'make donor-sound    the Test Drive II sound files from the staged Amiga archive (manifest/donor-files.sha256)'
	@echo 'make install-helper the installer helper Td3InstallTD2, host-tested against the donor files, and its Amiga build'
	@echo 'make td2-player     the Test Drive II sample player on the host: the engine and three other samples at once, ahead of the music'
	@echo 'make gen            generate build/gen from the image and annotations: the IRQ0 proof, the audit, the coverage'
	@echo 'make static-map-check static and live evidence agree: coverage, indirect sites, code writes, the frozen sync set'
	@echo 'make surface-check  the external surface (docs/external-surface.md) against the trace corpus'
	@echo 'make m68k-diff      gate 4 (lowering): the 68020 code against the original on Unicorn 68020, instructions and the program blocks, then the plants'
	@echo 'make host           the host image for Unicorn 68020: build/host/td3.elf (the runtime, src/port/, the generated program)'
	@echo 'make host-play      a free host run (no reference) through the bypass into the drive; HOST PLAY REACHED'
	@echo 'make frames         frames between ticks on the host image through guest calls: alpha 0 and 1 equal to the ticks, the ticks unchanged; FRAMES PASS, then the plants'
	@echo 'make substep-probe  the world in fifths of a pass against the original (open work 2e), a measurement; its restore check and plant'
	@echo 'make substep-check  the sub-stepped world (port_substep.c) on the host image against the original over the same time: passes, clock, position, heading; then the plant'
	@echo 'make predict-probe  frames predicted by sub-steps from the original pass (open work 2e), a measurement; the authority checked against a control, its plant'
	@echo 'make sched-check    the frame scheduler itself (port_frames.c) on the host image: every frame leaves only the frame buffer, VRAM, the stack and IRQ0 changed; then the plant'
	@echo 'make frame-cap      the frame cap on the host image: every driving pass 29 ticks or more, an uncapped control shorter; FRAME CAP PASS'
	@echo 'make menu-spin      the select screen'"'"'s car turns one unit per PAL or NTSC field at three machine speeds; MENU SPIN PASS'
	@echo 'make two-minutes    the copy-protection bypass on the host image: driving past 2:00 as the right answer does, a cleared flag ending at 2:00; TWO MINUTES PASS'
	@echo 'make host-run       gate 4 (lockstep): the host image against the newest host reference to question, right and drive, then the plants'
	@echo 'make amiga          the Amiga image amiga/out/Td3.exe (production: IRQ0 from a CIA timer, AGA 256 colours, silent, the fixed step: the world a tenth of a pass a run)'
	@echo 'make world-alone    the world run without the drawing in 2 passes of 3, against a control with the drawing effects synced (WORLD ALONE PASS, its plant caught), then measured without them into the crash'
	@echo 'make amiga-25       the Amiga image with the sub-stepped world (open work 2e), build/amiga-25/out/Td3.exe, to try with TD3_EXE=../build/amiga-25/out/Td3.exe amiga/run.sh'
	@echo 'make amiga-fixed    the Amiga image with the fixed step at another FIXED_TICKS=<n> (the least ticks a frame; 0, the default image'"'"'s), build/amiga-fixed-<n>/out/Td3.exe'
	@echo 'make amiga-pass     the Amiga image with the original'"'"'s pacing, a whole pass a frame, build/amiga-pass/out/Td3.exe'
	@echo 'make smoke          gate 5 smoke: headless on a1200-030 into the drive, 30 passes of T_0794A (TD3_SMOKE_OK), the joystick (TD3_JOY_OK), the quit to the Shell (TD3_QUIT_OK), then the plants'
	@echo 'make package        the pre-alpha archive build/package/TestDrive3-<VERSION>.lha: the image without symbols, release/ReadMe, extracted and compared, a planted original refused (never committed: it holds translated game code)'
	@echo 'make amiga-play     play the Amiga image in an FS-UAE window (a1200-030; AMIGA_CPU=68040 or 68060 for another preset)'
	@echo 'make dos-oracle     build the unpatched heavy-debug DOSBox-X, the single-step tie-breaker of make x86-diff'
	@echo 'make x86-diff       gate 3: the IR semantics against Unicorn on the game forms and the synthetic corpora, then the sabotage plants'
	@echo 'make port-check     src/port/ against the reference at the entry, the runtime built on the host against it'
	@echo 'make quit           the quit route on the reference: Esc and Y in the drive, then at the select screen, to the INT 21h terminate (a route answering N must not); prints QUIT PASS'
	@echo 'make dos-probe      DOS and BIOS answers at the launch (AH=1Bh, 36h, AX=1009h) on the reference, by a probe of our own'
	@echo 'make dos-play       play the configured game in a DOSBox-X window (fresh copy; CYCLES=fixed 1800)'
	@echo 'make check          verify the inputs, the shared toolchain and the pinned reference DOSBox-X'

verify-input:
	@shasum -a 256 -c manifest/originals.sha256

dos-disks:
	@tools/dos_disks.sh

inspect: dos-disks
	@$(ENV) nice -n 10 python3 tools/inspect_disks.py

test-inspect: inspect
	@$(ENV) nice -n 10 python3 tools/test_inspect.py

dos-install: inspect
	@$(ENV) python3 tools/dos_install.py

CYCLES ?= fixed 1800
dos-play:
	@test -d tmp/dos/configured || { echo 'no configured tree: run make dos-install'; exit 1; }
	@$(ENV) python3 tools/dosref_run.py play --window --cycles '$(CYCLES)' --c tmp/dos/configured \
		--exec 'c:' --exec 'cd \td3' --exec 'loadfix -a td3'

pace:
	@test -d tmp/dos/configured || { echo 'no configured tree: run make dos-install'; exit 1; }
	@$(ENV) nice -n 10 python3 tools/pace_probe.py --cycles '$(CYCLES)'

entry:
	@test -d tmp/dos/configured || { echo 'no configured tree: run make dos-install'; exit 1; }
	@$(ENV) nice -n 10 python3 tools/entry_check.py --plant

# The reference's OPL traces of the game's songs (tools/opl_traces.py): the title left alone
# for 120 s, Enter early into the menus, and the reference loop's route, DOSREF_OPL=1, into tmp/dos/opl/ for the Amiga
# build's drum kit (amiga/Makefile td3_drums.h; never committed).
opl-traces:
	@$(ENV) ulimit -t 3600; nice -n 10 python3 tools/opl_traces.py

ref:
	@test -d tmp/dos/configured || { echo 'no configured tree: run make dos-install'; exit 1; }
	@$(ENV) nice -n 10 python3 tools/ref_loop.py --plant --cycles '$(CYCLES)'

vendor-check:
	@$(ENV) python3 -m amigaxdev.x86tr verify .
	@$(ENV) python3 -m amigaxdev.dosrt verify .

price:
	@test -d tmp/dos/configured || { echo 'no configured tree: run make dos-install'; exit 1; }
	@$(ENV) nice -n 10 python3 tools/price_probe.py --plant --cycles '$(CYCLES)'

joy:
	@test -d tmp/dos/configured || { echo 'no configured tree: run make dos-install'; exit 1; }
	@$(ENV) nice -n 10 python3 tools/joy_check.py --plant --cycles '$(CYCLES)'

read-watch:
	@test -d tmp/dos/configured || { echo 'no configured tree: run make dos-install'; exit 1; }
	@$(ENV) nice -n 10 python3 tools/read_watch.py --plant

indirect-sweep:
	@test -d tmp/dos/configured || { echo 'no configured tree: run make dos-install'; exit 1; }
	@$(ENV) nice -n 10 python3 tools/indirect_sweep.py --plant

fkeys:
	@test -d tmp/dos/configured || { echo 'no configured tree: run make dos-install'; exit 1; }
	@$(ENV) nice -n 10 python3 tools/fkeys_route.py --cycles '$(CYCLES)'

donor-sound:
	@tools/donor_sound.sh

install-helper: donor-sound
	@$(ENV) $(MAKE) -s -C tools/install-data test amiga

frame-calls:
	@test -d tmp/dos/configured || { echo 'no configured tree: run make dos-install'; exit 1; }
	@$(ENV) nice -n 10 python3 tools/frame_calls.py --plant

gen: vendor-check
	@test -d tmp/dos/configured || { echo 'no configured tree: run make dos-install'; exit 1; }
	@$(ENV) ulimit -t 1800 && nice -n 10 python3 -m translator.gen

static-map-check: gen
	@$(ENV) nice -n 10 python3 tools/static_map_check.py --plant

surface-check:
	@$(ENV) nice -n 10 python3 tools/surface_check.py --plant

m68k-diff: gen
	@$(ENV) python3 tests/m68k_gate.py

dos-oracle:
	@tools/build_dosbox_x_debug.sh

x86-diff:
	@$(ENV) python3 tests/x86_gate.py

# The quit route on the reference (tools/quit_check.py): the INT 21h functions of the exit,
# the terminate after the last Y, a control answering N which must not terminate.
quit:
	@$(ENV) python3 tools/quit_check.py --cycles '$(CYCLES)'

dos-probe:
	@test -d tmp/dos/configured || { echo 'no configured tree: run make dos-install'; exit 1; }
	@$(ENV) nice -n 10 python3 tools/dos_probe.py --plant

port-check:
	@test -d tmp/dos/configured || { echo 'no configured tree: run make dos-install'; exit 1; }
	@$(ENV) nice -n 10 python3 tools/port_check.py --plant

check: verify-input
	@$(ENV) m68k-amiga-elf-gcc --version | head -1
	@$(ENV) python3 -c 'import amigaxdev.dos.mz_info' && echo 'amigaxdev: ok'
	@tools/dosbox_x_check.sh
	@command -v 7zz >/dev/null && echo '7zz: ok'

# The host image: the generated program and the runtime for Unicorn 68020 (tests/host_run.py),
# a sync build (TD3_SYNC: interrupts at the poll points). After Ultima Underworld's Makefile.
CROSS    = $(HOME)/.local/opt/bin/m68k-amiga-elf-
VASM     = $(HOME)/.local/vasmm68k_mot
VASMELF  = $(VASM) -quiet -m68020 -Felf -x -nowarn=62
RT_CFLAGS = -m68020 -O2 -ffreestanding -nostdlib -fomit-frame-pointer \
	-fno-tree-loop-distribute-patterns -Wall -Wextra -Werror -Isrc/port -Isrc/runtime -DTD3_SYNC \
	-ffunction-sections -fdata-sections
RUNTIME_C = $(filter-out src/runtime/snapshot.c,$(wildcard src/runtime/*.c))
HOST_OBJ = build/host/host_s.o build/host/host.o build/host/rt_entry.o \
	$(patsubst src/runtime/%.c,build/host/%.o,$(RUNTIME_C)) build/host/port_frames.o build/host/port_substep.o build/host/port_delay.o build/host/program.o

# The frame scheduler's tables (tools/frame_tables.py, open work 2c): from the annotations the
# host gate make frames reads too.
build/gen/port_frames.h: tools/frame_tables.py tools/frames.py annotations/guest-calls.csv \
		annotations/render-inputs.csv annotations/render-scratch.csv annotations/render-effects.csv
	@python3 tools/frame_tables.py $@
build/host/port_frames.o: src/port/port_frames.c build/gen/port_frames.h src/runtime/runtime.h Makefile
	@mkdir -p $(dir $@)
	$(CROSS)gcc $(RT_CFLAGS) -Ibuild/gen -c -o $@ $<

# The sub-stepped world's table (tools/substep_tables.py, open work 2e).
build/gen/port_substep.h: tools/substep_tables.py annotations/substep-state.csv
	@python3 tools/substep_tables.py $@
build/host/port_substep.o: src/port/port_substep.c build/gen/port_substep.h src/runtime/runtime.h Makefile
	@mkdir -p $(dir $@)
	$(CROSS)gcc $(RT_CFLAGS) -Ibuild/gen -c -o $@ $<

# The tick delay native (annotations/hle.csv tick_delay; off in the host image).
build/host/port_delay.o: src/port/port_delay.c src/runtime/runtime.h Makefile
	@mkdir -p $(dir $@)
	$(CROSS)gcc $(RT_CFLAGS) -c -o $@ $<

build/host/program.o: build/gen/program.s $(wildcard build/gen/*.s)
	@mkdir -p $(dir $@)
	cd build/gen && $(VASMELF) -DTD3_SYNC=1 -o ../host/program.o program.s
build/host/rt_entry.o: src/runtime/rt_entry.s src/port/port_entry.i Makefile
	@mkdir -p $(dir $@)
	$(VASMELF) -DTD3_SYNC=1 -Isrc/port -Isrc/runtime -Ibuild/gen -o $@ $<
build/host/host_s.o: src/platform/host/host.s
	@mkdir -p $(dir $@)
	$(VASMELF) -o $@ $<
build/host/host.o: src/platform/host/host.c src/runtime/runtime.h src/runtime/platform.h src/port/port_config.h Makefile
	@mkdir -p $(dir $@)
	$(CROSS)gcc $(RT_CFLAGS) -c -o $@ $<
build/host/%.o: src/runtime/%.c src/runtime/runtime.h src/runtime/platform.h src/port/port_config.h src/port/port_data.c Makefile
	@mkdir -p $(dir $@)
	$(CROSS)gcc $(RT_CFLAGS) -c -o $@ $<
build/host/td3.elf: $(HOST_OBJ)
	$(CROSS)ld -Ttext=0x10000 -e _start -Map=$(@:.elf=.map) -o $@ $(HOST_OBJ)

host: build/host/td3.elf

# A development run, not a gate: the start, the select screen's two Enters (the code-wheel
# question bypassed), out of Park and the accelerator, to the 200th driving pass.
HOST_PLAY_KEYS := @15000=enter,@16500=enter,@19000=a,@19300=a,@19600=a$(shell for t in $$(seq 20000 150 26000); do printf ',@%s=up' $$t; done)
host-play: host
	@mkdir -p tmp/work
	@$(ENV) ulimit -t 1500; nice -n 10 python3 tools/host_play.py --budget 3000000000 \
		--keys '$(HOST_PLAY_KEYS)' --until 'T_0794A#200' --png tmp/work/host-play.png

# The driving pass's map (tools/pass_map.py, open work 2a): host-play's free run to pass 150,
# then 4 passes with every guest instruction and access attributed to its call path; then each
# plant (the SP read unmirrored, an interrupt ended at its exit label before its frame's pop,
# the BIOS tick count left out of what an exit may touch, the blocks unflushed) must fail.
pass-map: host
	@$(ENV) ulimit -t 1500; nice -n 10 python3 tools/pass_map.py --keys '$(HOST_PLAY_KEYS)' && \
	ok=0; pids=; for p in sp exit bda noflush; do \
		nice -n 10 python3 tools/pass_map.py --keys '$(HOST_PLAY_KEYS)' --quiet --plant $$p \
			> tmp/work/pass-map-plant-$$p.log 2>&1 & pids="$$pids $$!"; \
	done; for q in $$pids; do wait $$q && ok=1; done; \
	for p in sp exit bda noflush; do grep -q 'PASS MAP FAIL' tmp/work/pass-map-plant-$$p.log \
		&& echo "pass map plant $$p: caught" || { echo "pass map plant $$p: not caught"; ok=1; }; done; \
	test $$ok -eq 0

# The frame cap (tools/frame_cap.py, annotations/hle.csv frame_cap): host-play's free run into
# the drive with the cap and without it; every capped pass takes 29 ticks or more (DGROUP:B6C2),
# the uncapped control has shorter ones; then the plant (the cap off in the capped run) must fail.
frame-cap: host
	@$(ENV) ulimit -t 3000; nice -n 10 python3 tools/frame_cap.py --keys '$(HOST_PLAY_KEYS)' && \
	if nice -n 10 python3 tools/frame_cap.py --keys '$(HOST_PLAY_KEYS)' --plant > tmp/work/frame-cap-plant.log; \
	then echo 'frame cap plant: not caught'; exit 1; else echo 'frame cap plant: caught'; fi

# The select screen's car turned by time (tools/menu_spin.py, annotations/hle.csv menu_spin): on
# the host image at three machine speeds the turn is one unit per PAL or NTSC field and the
# rendered yaw equals its target. The original's add and a lagging yaw must each fail.
menu-spin: host
	@$(ENV) ulimit -t 3000; nice -n 10 python3 tools/menu_spin.py && \
	if nice -n 10 python3 tools/menu_spin.py --plant > tmp/work/menu-spin-plant.log; \
	then echo 'menu spin plant: not caught'; exit 1; fi && \
	grep -q '^MENU SPIN FAIL (plant)' tmp/work/menu-spin-plant.log && \
	grep -q 'rotation error .* exceeds 2 units' tmp/work/menu-spin-plant.log && echo 'menu spin plant: caught' && \
	if nice -n 10 python3 tools/menu_spin.py --yaw-plant > tmp/work/menu-yaw-plant.log; \
	then echo 'menu yaw plant: not caught'; exit 1; fi && \
	grep -q '^MENU SPIN FAIL (yaw plant)' tmp/work/menu-yaw-plant.log && \
	grep -q 'rendered yaw differs from target' tmp/work/menu-yaw-plant.log && echo 'menu yaw plant: caught'

# The copy-protection bypass past two race-clock minutes (tools/two_minutes.py): the host image
# through the bypass, the car moved and braked, to the 900th driving pass with the clock at the
# original's 2:53.4; then the plant (DS:0088 cleared as a wrong answer leaves it) must end the
# drive where the original's wrong answer does (pass 630). Both at once, bounded by CPU time.
two-minutes: host
	@$(ENV) ulimit -t 1800; nice -n 10 python3 tools/two_minutes.py --plant > tmp/work/two-minutes-plant.log & \
	plant=$$!; nice -n 10 python3 tools/two_minutes.py; good=$$?; wait $$plant; caught=$$?; \
	grep -v '^log:' tmp/work/two-minutes-plant.log; test $$good -eq 0 && test $$caught -eq 0

# Host lockstep (tests/host_run.py) against the newest host reference (python3 tools/ref_loop.py
# --host) with the IRQ footprint monitor (tests/irq_monitor.py): each milestone from the start,
# then the plants (the question's, those that act only by the right answer, then the monitor's
# that need the drive's music), each plant a process of its own, $AMIGA_JOBS at once. Each
# process is bounded by CPU time.
host-run: host
	@$(ENV) ulimit -t 1800; for m in question right drive; do \
		nice -n 10 python3 tests/host_run.py --milestone $$m || exit 1; done; \
	nice -n 10 python3 tests/host_run.py --milestone question --sabotage --jobs "$$AMIGA_JOBS" && \
	nice -n 10 python3 tests/host_run.py --milestone right --sabotage --plants pit,key,bypass --jobs "$$AMIGA_JOBS" && \
	nice -n 10 python3 tests/host_run.py --milestone drive --sabotage --plants irq-dead-read,irq-load,irq-align --jobs "$$AMIGA_JOBS"

# The Amiga image (P5, docs/phases.md): the generated program (production: no TD3_SYNC), the
# runtime and src/platform/amiga/, built by amiga/Makefile (after Ultima Underworld's), with the
# fixed step (amiga/Makefile's PACE_CFLAGS; owner, 2026-12-09).
amiga: build/gen/port_frames.h build/gen/port_substep.h
	@test -f build/gen/program.s || { echo 'no generated program: run make gen'; exit 1; }
	@$(ENV) nice -n 10 $(MAKE) -s -C amiga -j"$$AMIGA_JOBS"

# The original's pacing, a whole pass a frame (port_substep 0), for the pass's price and to
# compare: build/amiga-pass/out/Td3.exe.
amiga-pass: build/gen/port_frames.h build/gen/port_substep.h
	@test -f build/gen/program.s || { echo 'no generated program: run make gen'; exit 1; }
	@mkdir -p build/amiga-pass; test -e build/amiga-pass/Makefile || ln -s ../../amiga/Makefile build/amiga-pass/Makefile
	@$(ENV) nice -n 10 $(MAKE) -s -C build/amiga-pass -j"$$AMIGA_JOBS" REPO=../.. PACE_CFLAGS=

# The sub-stepped world to try (open work 2e): the Amiga image built with TD3_SUBSTEP in its own
# directory, build/amiga-25/out/Td3.exe; play it with TD3_EXE=../build/amiga-25/out/Td3.exe
# amiga/run.sh. SUBSTEP_TICKS sets the frame cap's wait (6 ticks, 24.3 runs a second at most;
# 12 is 12.1, 10 is 14.6); another value builds into build/amiga-25-<ticks>.
SUBSTEP_TICKS ?= 6
SUBSTEP_DIR = build/amiga-25$(if $(filter 6,$(SUBSTEP_TICKS)),,-$(SUBSTEP_TICKS))
amiga-25: build/gen/port_frames.h build/gen/port_substep.h
	@test -f build/gen/program.s || { echo 'no generated program: run make gen'; exit 1; }
	@mkdir -p "$(SUBSTEP_DIR)"; test -e "$(SUBSTEP_DIR)/Makefile" || ln -s ../../amiga/Makefile "$(SUBSTEP_DIR)/Makefile"
	@$(ENV) nice -n 10 $(MAKE) -s -C "$(SUBSTEP_DIR)" -j"$$AMIGA_JOBS" REPO=../.. PACE_CFLAGS="-DTD3_SUBSTEP -DTD3_SUBSTEP_TICKS=$(SUBSTEP_TICKS)"

# The fixed step to try (open work 2f): the world a tenth of a pass a run, as many runs a frame
# as the game time owes, the drawing left out of all but the last; FIXED_TICKS the frame's
# least ticks (0 by default, as the default image), build/amiga-fixed-<ticks>/out/Td3.exe.
FIXED_TICKS ?= 0
FIXED_DIR = build/amiga-fixed-$(FIXED_TICKS)
amiga-fixed: build/gen/port_frames.h build/gen/port_substep.h
	@test -f build/gen/program.s || { echo 'no generated program: run make gen'; exit 1; }
	@mkdir -p "$(FIXED_DIR)"; test -e "$(FIXED_DIR)/Makefile" || ln -s ../../amiga/Makefile "$(FIXED_DIR)/Makefile"
	@$(ENV) nice -n 10 $(MAKE) -s -C "$(FIXED_DIR)" -j"$$AMIGA_JOBS" REPO=../.. PACE_CFLAGS="-DTD3_SUBSTEP_FIXED -DTD3_SUBSTEP_TICKS=$(FIXED_TICKS)"

# Gate 5's smoke (tests/amiga_smoke.py, amiga/smoke.gdb): headless on the shared a1200-030
# preset through the introduction and the select screen into the drive, the driving loop's
# head T_0794A visited 30 times with IRQ0 asynchronous, frames shown and keys taken
# (TD3_SMOKE_OK), then the plants (a missing data file, a planted stop, the timer's rate
# ignored), each of which must fail. Each fs-uae is bounded by CPU time.
smoke: amiga install-helper
	@$(ENV) ulimit -t 1800; nice -n 10 python3 tests/amiga_smoke.py

# The drawing's seam (tools/render_seam.py, open work 2a and 2b): the pass map of passes 150-157,
# 400-407 and 1050-1057 with DGROUP kept at every head, and of host-play's route with the
# steering held (left at passes 380-395, mapped over 380-403; right from 380, then 460-467: its message
# box), then the drawing calls of annotations/render-calls.csv: the screen written by drawing
# calls only (and the tick's own draws), every input and side effect inside a listed region
# (annotations/render-inputs.csv, render-effects.csv); the plants (the projection 0E0A:384B
# moved to the world, the message box 0AA70 not a tick draw, the background's overwrites not
# counted) must be caught.
SEAM_WINDOWS := 150:150 near-118:118:long load-420:420:long 400:400 1050:1050 left-380:380:left right-460:460:right right-940:940:right
SEAM_KEYS_left := ,T_0794A\#380=left+,T_0794A\#396=left-
SEAM_KEYS_right := ,T_0794A\#380=right+
render-seam: host
	@$(ENV) ulimit -t 1500; ok=0; pids=; for s in $(SEAM_WINDOWS); do w=$${s%%:*}; r=$${s#*:}; \
		case $$r in *:left) k='$(SEAM_KEYS_left)'; n=24;; *:right) k='$(SEAM_KEYS_right)'; n=8;; *:long) k=; n=12;; *) k=; n=8;; esac; \
		nice -n 10 python3 tools/pass_map.py --keys '$(HOST_PLAY_KEYS)'"$$k" --quiet --dgroup 0x2c120 \
			--start $${r%%:*} --passes $$n --out "tmp/work/pass-map/map-$$w.json" > "tmp/work/pass-map-$$w.log" 2>&1 & \
		pids="$$pids $$!"; done; for q in $$pids; do wait $$q || ok=1; done; \
	for s in $(SEAM_WINDOWS); do tail -n 1 "tmp/work/pass-map-$${s%%:*}.log"; done; test $$ok -eq 0 && \
	nice -n 10 python3 tools/render_seam.py && \
	for p in projection message scratch; do \
	  nice -n 10 python3 tools/render_seam.py --quiet --plant $$p > "tmp/work/render-seam-plant-$$p.log" 2>&1; \
	  grep -q 'RENDER SEAM FAIL' "tmp/work/render-seam-plant-$$p.log" && echo "render seam plant $$p: caught" \
	  || { echo "render seam plant $$p: not caught"; exit 1; }; done

# The drawing's inputs over long routes (tools/input_survey.py, open work 2a): host-play's route
# straight to pass 4000, with right held from pass 380 to 4000 and with left held from 380 to the
# crash at 609, every region of annotations/render-inputs.csv read at each pass head; its survey
# column must give each region's changes on every route; the plant (a region read 100h on) must fail.
input-survey: host
	@$(ENV) ulimit -t 3000; ok=0; pids=; for r in straight right left; do \
		nice -n 10 python3 tools/input_survey.py --keys '$(HOST_PLAY_KEYS)' --route $$r \
			> "tmp/work/input-survey-$$r.log" 2>&1 & pids="$$pids $$!"; done; \
	nice -n 10 python3 tools/input_survey.py --keys '$(HOST_PLAY_KEYS)' --route left --plant \
		> tmp/work/input-survey-plant.log 2>&1 & plant=$$!; \
	for q in $$pids; do wait $$q || ok=1; done; wait $$plant || ok=1; \
	for r in straight right left; do tail -n 1 "tmp/work/input-survey-$$r.log"; done; test $$ok -eq 0 && \
	nice -n 10 python3 tools/input_survey.py --keys '$(HOST_PLAY_KEYS)' --check && \
	if nice -n 10 python3 tools/input_survey.py --keys '$(HOST_PLAY_KEYS)' --check --plant \
		>> tmp/work/input-survey-plant.log; then echo 'input survey plant: not caught'; exit 1; \
	else echo 'input survey plant: caught'; fi

# The frame scheduler itself, src/port/port_frames.c in the host image with port_frames set,
# over host-play's route with the Up taps at pass heads and right held from pass 380 to 460, at
# four times host-play's instructions a tick (a faster machine: the cap binds and frames fit,
# as on the Amiga): every frame (its entry to its return) leaves all of guest memory but the
# frame buffer, VRAM, the free stack and IRQ0's written footprint as it found it; the plant
# (a put-back span's length zeroed in the image's table) must fail it.
sched-check: host
	@$(ENV) ulimit -t 3000; ok=0; \
	nice -n 10 python3 tools/sched_check.py --keys '$(HOST_PLAY_KEYS)' > tmp/work/sched-check.log 2>&1 & good=$$!; \
	nice -n 10 python3 tools/sched_check.py --keys '$(HOST_PLAY_KEYS)' --plant putback \
		> tmp/work/sched-check-plant.log 2>&1 & plant=$$!; \
	wait $$good || ok=1; wait $$plant || ok=1; \
	cat tmp/work/sched-check.log tmp/work/sched-check-plant.log; test $$ok -eq 0

# The sub-stepped world (src/port/port_substep.c, open work 2e) on the host image against the
# original over 2,900 of the game's ticks from pass 400, straight and with right held: the pass
# counter within 1, the race clock within 1 s, the position within three passes of travel, the heading
# within two passes of turn; the plant (the race clock out of the once-a-pass table) must fail.
# The fixed step (--mode fixed, open work 2f) the same, straight with its plant and with either
# turn held, using the position and heading limits for each route. Both modes are checked
# over the climb from pass 1008 (--climb): the pitch's change between frames within the
# original's largest in a pass; the plant (the pitch's and vertical speed's hooks untaken) must fail.
# Every run checks the trip (the odometer, in the dashboard's calls) within three passes of the
# original's; the plant (the dashboard every run, --plant dash) must fail. The race left with Esc
# and Y (--preview): the main select screen's car preview reaches the 3D drawing's frame sites
# outside the loop, none left out; the plant (the flag left set as the loop is left) must fail.
# From the drive's start, the car standing (--start-race, at 160,000 instructions a tick, runs as
# short as a1200-030's): the fixed step's clock, gear and position as the original's; the plant
# (the key taken every run, so runs put back lose it) must fail. The fixed step's climb bounds
# every step (a frame on the host can span more than a pass).
SUBSTEP_QUIT := $(HOST_PLAY_KEYS),@28000=esc,@28700=y
# The throttle held from the start, straight (the speed past 16 bits at about tick 20,400; with
# the steering at speed the position parts, the open gap of open work 2f): the start check's
# window ends at about 22,340, before the pass at about 22,800 that waits past the harness's
# budget; its plant (the speed's span 2 bytes) must fail. The fixed step with no floor
# (--floor 0) at 640,000 instructions a tick (a fast machine's runs, shorter than a step's 2.9
# ticks), straight: passes, clock and position as the original's; its plant (the drawn run not
# waiting for its step to be owed) must fail. And from the same start on a slower machine
# (--slow 30000: frames of about 50 ticks, longer than a pass, the world alone still within the
# game time), straight: passes, clock and position as the original's at 40,000; its plant (a
# frame's time past a pass not caught up, the old bound) must fail on the position. The climb
# on the same slower machine: the pitch's range and its travel over the frames as the
# original's (the slope taken again from the pitch at each step); its plant (the slope as the
# last drawn run found it) must fail (at 15,000 instructions a tick: the undrawn step is cheap
# enough that at 30,000 frames came too often to show it). Off the road with right held: the scenery's
# tables (0E0A:6FCC) built only in drawn runs and the world as the run building them every
# step; its plant (built every step) must fail on the count. The check of the objects near
# the car (0E0A:5EFD) once a pass, straight and with right held, the world as the run checking
# every step; its plant must fail on the count. Into a crash with the throttle held from pass
# 400 (--crash, open work 2g): its pause answered with Enter, the car after the restart stands,
# as the original's; its plant (the restart's run put back as any step's) must fail on the speed
# put back. The fixed step's climb also compares the speed lost over the full pass's rise.
# The shake and animation probes compare the guest countdowns against a whole pass a frame.
# Their plants return to the sub-step or draw cadence, respectively.
# With right held the terrain check observes material at the physics and scene calls.
# The fixed step also checks held left and crosses the original skid threshold.
SUBSTEP_HOLD := @15000=enter,@16500=enter,@19000=a,@19300=a,@19600=a,@20000=up+
substep-check: host
	@$(ENV) ulimit -t 6000; ok=0; pids=; \
	nice -n 10 python3 tools/substep_check.py --keys '$(HOST_PLAY_KEYS)' \
		> tmp/work/substep-check-straight.log 2>&1 & pids="$$pids $$!"; \
	nice -n 10 python3 tools/substep_check.py --keys '$(SUBSTEP_RIGHT)' \
		> tmp/work/substep-check-right.log 2>&1 & pids="$$pids $$!"; \
	nice -n 10 python3 tools/substep_check.py --keys '$(HOST_PLAY_KEYS)' --plant clock \
		> tmp/work/substep-check-plant.log 2>&1 & plant=$$!; \
	nice -n 10 python3 tools/substep_check.py --keys '$(HOST_PLAY_KEYS)' --mode fixed \
		> tmp/work/substep-check-fixed.log 2>&1 & pids="$$pids $$!"; \
	nice -n 10 python3 tools/substep_check.py --keys '$(HOST_PLAY_KEYS)' --mode fixed --plant clock \
		> tmp/work/substep-check-fixed-plant.log 2>&1 & fplant=$$!; \
	nice -n 10 python3 tools/substep_check.py --keys '$(SUBSTEP_RIGHT)' --mode fixed \
		> tmp/work/substep-check-fixed-right.log 2>&1 & pids="$$pids $$!"; \
	nice -n 10 python3 tools/substep_check.py --keys '$(HOST_PLAY_KEYS)' --climb \
		> tmp/work/substep-check-climb.log 2>&1 & pids="$$pids $$!"; \
	nice -n 10 python3 tools/substep_check.py --keys '$(HOST_PLAY_KEYS)' --climb --mode fixed \
		> tmp/work/substep-check-fixed-climb.log 2>&1 & pids="$$pids $$!"; \
	nice -n 10 python3 tools/substep_check.py --keys '$(HOST_PLAY_KEYS)' --climb --mode fixed --plant pitch \
		> tmp/work/substep-check-climb-plant.log 2>&1 & cplant=$$!; \
	for q in $$pids; do wait $$q || ok=1; done; wait $$plant && ok=1; wait $$fplant && ok=1; wait $$cplant && ok=1; \
	nice -n 10 python3 tools/substep_check.py --keys '$(SUBSTEP_RIGHT)' --contact \
		> tmp/work/substep-check-contact.log 2>&1 & contact=$$!; \
	nice -n 10 python3 tools/substep_check.py --keys '$(SUBSTEP_RIGHT)' --contact --plant contact \
		> tmp/work/substep-check-contact-plant.log 2>&1 & contact_plant=$$!; \
	nice -n 10 python3 tools/substep_check.py --keys '$(SUBSTEP_LEFT)' --mode fixed --plant steering \
		> tmp/work/substep-check-fixed-left-plant.log 2>&1 & left_plant=$$!; \
	nice -n 10 python3 tools/substep_check.py --keys '$(HOST_PLAY_KEYS)' --climb --mode fixed --plant grade \
		> tmp/work/substep-check-grade-plant.log 2>&1 & grade_plant=$$!; \
	nice -n 10 python3 tools/substep_check.py --keys '$(HOST_PLAY_KEYS)' --mode fixed --plant dash \
		> tmp/work/substep-check-dash-plant.log 2>&1 & dplant=$$!; \
	nice -n 10 python3 tools/substep_check.py --keys '$(SUBSTEP_QUIT)' --preview \
		> tmp/work/substep-check-preview.log 2>&1 & preview=$$!; \
	nice -n 10 python3 tools/substep_check.py --keys '$(SUBSTEP_QUIT)' --preview --plant omit \
		> tmp/work/substep-check-preview-plant.log 2>&1 & pplant=$$!; \
	nice -n 10 python3 tools/substep_check.py --keys '$(HOST_PLAY_KEYS)' --start-race --tick 160000 --ticks 6000 \
		> tmp/work/substep-check-start.log 2>&1 & start=$$!; \
	nice -n 10 python3 tools/substep_check.py --keys '$(HOST_PLAY_KEYS)' --start-race --tick 160000 --ticks 6000 --plant keys \
		> tmp/work/substep-check-start-plant.log 2>&1 & splant=$$!; \
	wait $$preview || ok=1; wait $$start || ok=1; wait $$dplant && ok=1; wait $$pplant && ok=1; wait $$splant && ok=1; wait $$grade_plant && ok=1; \
	wait $$contact || ok=1; wait $$contact_plant && ok=1; wait $$left_plant && ok=1; \
	nice -n 10 python3 tools/substep_check.py --keys '$(SUBSTEP_HOLD)' --start-race --tick 160000 --ticks 7000 \
		> tmp/work/substep-check-hold.log 2>&1 & hold=$$!; \
	nice -n 10 python3 tools/substep_check.py --keys '$(SUBSTEP_HOLD)' --start-race --tick 160000 --ticks 7000 --plant speed \
		> tmp/work/substep-check-speed-plant.log 2>&1 & vplant=$$!; \
	nice -n 10 python3 tools/substep_check.py --keys '$(HOST_PLAY_KEYS)' --mode fixed --floor 0 --tick 640000 \
		> tmp/work/substep-check-floor.log 2>&1 & floor=$$!; \
	nice -n 10 python3 tools/substep_check.py --keys '$(HOST_PLAY_KEYS)' --mode fixed --floor 0 --tick 640000 --plant level \
		> tmp/work/substep-check-level-plant.log 2>&1 & lplant=$$!; \
	nice -n 10 python3 tools/substep_check.py --keys '$(HOST_PLAY_KEYS)' --mode fixed --floor 0 --slow 30000 \
		> tmp/work/substep-check-slow.log 2>&1 & slow=$$!; \
	nice -n 10 python3 tools/substep_check.py --keys '$(HOST_PLAY_KEYS)' --mode fixed --floor 0 --slow 30000 --plant long \
		> tmp/work/substep-check-long-plant.log 2>&1 & gplant=$$!; \
	nice -n 10 python3 tools/substep_check.py --keys '$(HOST_PLAY_KEYS)' --climb --mode fixed --slow 15000 \
		> tmp/work/substep-check-slow-climb.log 2>&1 & sclimb=$$!; \
	nice -n 10 python3 tools/substep_check.py --keys '$(HOST_PLAY_KEYS)' --climb --mode fixed --slow 15000 --plant slope \
		> tmp/work/substep-check-slope-plant.log 2>&1 & oplant=$$!; \
	wait $$hold || ok=1; wait $$vplant && ok=1; wait $$floor || ok=1; wait $$lplant && ok=1; wait $$slow || ok=1; wait $$gplant && ok=1; \
	wait $$sclimb || ok=1; wait $$oplant && ok=1; \
	nice -n 10 python3 tools/substep_check.py --keys '$(SUBSTEP_RIGHT)' --scenery --start 370 --ticks 2400 \
		> tmp/work/substep-check-scenery.log 2>&1 & scen=$$!; \
	nice -n 10 python3 tools/substep_check.py --keys '$(SUBSTEP_RIGHT)' --scenery --start 370 --ticks 2400 --plant scenery \
		> tmp/work/substep-check-scenery-plant.log 2>&1 & eplant=$$!; \
	nice -n 10 python3 tools/substep_check.py --keys '$(HOST_PLAY_KEYS)' --near \
		> tmp/work/substep-check-near.log 2>&1 & recs=$$!; \
	nice -n 10 python3 tools/substep_check.py --keys '$(SUBSTEP_RIGHT)' --near --start 370 --ticks 2400 \
		> tmp/work/substep-check-near-right.log 2>&1 & recr=$$!; \
	nice -n 10 python3 tools/substep_check.py --keys '$(HOST_PLAY_KEYS)' --near --plant near \
		> tmp/work/substep-check-near-plant.log 2>&1 & rplant=$$!; \
	nice -n 10 python3 tools/substep_check.py --keys '$(HOST_PLAY_KEYS)' --radar --start 1008 --ticks 1020 \
		> tmp/work/substep-check-radar.log 2>&1 & radar=$$!; \
	nice -n 10 python3 tools/substep_check.py --keys '$(HOST_PLAY_KEYS)' --radar --start 1008 --ticks 1020 --plant radar \
		> tmp/work/substep-check-radar-plant.log 2>&1 & radar_plant=$$!; \
	nice -n 10 python3 tools/substep_check.py --keys '$(HOST_PLAY_KEYS)' --start 1008 --slope-target \
		> tmp/work/substep-check-slope-target.log 2>&1 & slope_target=$$!; \
	nice -n 10 python3 tools/substep_check.py --keys '$(HOST_PLAY_KEYS)' --start 1008 --slope-target --plant slope-target \
		> tmp/work/substep-check-slope-target-plant.log 2>&1 & slope_target_plant=$$!; \
	wait $$scen || ok=1; wait $$eplant && ok=1; wait $$recs || ok=1; wait $$recr || ok=1; wait $$rplant && ok=1; \
	wait $$radar || ok=1; wait $$radar_plant && ok=1; \
	wait $$slope_target || ok=1; wait $$slope_target_plant && ok=1; \
	nice -n 10 python3 tools/substep_check.py --keys '$(HOST_PLAY_KEYS)' --crash --ticks 600 \
		> tmp/work/substep-check-crash.log 2>&1 & crash=$$!; \
	nice -n 10 python3 tools/substep_check.py --keys '$(HOST_PLAY_KEYS)' --crash --ticks 600 --plant restart \
		> tmp/work/substep-check-crash-plant.log 2>&1 & aplant=$$!; \
	nice -n 10 python3 tools/substep_check.py --keys '$(HOST_PLAY_KEYS)' --shake \
		> tmp/work/substep-check-shake.log 2>&1 & shake=$$!; \
	nice -n 10 python3 tools/substep_check.py --keys '$(HOST_PLAY_KEYS)' --shake --plant shake \
		> tmp/work/substep-check-shake-plant.log 2>&1 & shake_plant=$$!; \
	nice -n 10 python3 tools/substep_check.py --keys '$(HOST_PLAY_KEYS)' --animation \
		> tmp/work/substep-check-animation.log 2>&1 & anim=$$!; \
	nice -n 10 python3 tools/substep_check.py --keys '$(HOST_PLAY_KEYS)' --animation --plant animation \
		> tmp/work/substep-check-animation-plant.log 2>&1 & anim_plant=$$!; \
	nice -n 10 python3 tools/substep_check.py --keys '$(SUBSTEP_LEFT)' --mode fixed \
		> tmp/work/substep-check-fixed-left.log 2>&1 & left=$$!; \
	nice -n 10 python3 tools/substep_check.py --keys '$(SUBSTEP_LEFT)' --skid \
		> tmp/work/substep-check-skid.log 2>&1 & skid=$$!; \
	nice -n 10 python3 tools/substep_check.py --keys '$(SUBSTEP_LEFT)' --skid --plant steering \
		> tmp/work/substep-check-skid-plant.log 2>&1 & skid_plant=$$!; \
	wait $$crash || ok=1; wait $$aplant && ok=1; wait $$shake || ok=1; wait $$shake_plant && ok=1; \
	wait $$anim || ok=1; wait $$anim_plant && ok=1; \
	wait $$left || ok=1; wait $$skid || ok=1; wait $$skid_plant && ok=1; \
	for r in straight right plant fixed fixed-plant climb fixed-climb climb-plant grade-plant dash-plant preview preview-plant start start-plant hold speed-plant floor level-plant slow long-plant slow-climb slope-plant scenery scenery-plant near near-right near-plant crash crash-plant shake shake-plant animation animation-plant; do grep -v '^log:' "tmp/work/substep-check-$$r.log" | tail -n 4; done; \
	for r in fixed-right contact contact-plant fixed-left fixed-left-plant skid skid-plant radar radar-plant slope-target slope-target-plant; do grep -v '^log:' "tmp/work/substep-check-$$r.log" | tail -n 4; done; \
	grep -q '^SUBSTEP CHECK FAIL (slope target) (plant slope-target): the pitch target was shortened' tmp/work/substep-check-slope-target-plant.log \
		&& echo 'substep check slope target plant: caught' || { echo 'substep check slope target plant: not caught'; ok=1; }; \
	grep -q '^SUBSTEP CHECK FAIL (radar) (plant radar): the radar signal differs from the full projection' tmp/work/substep-check-radar-plant.log \
		&& echo 'substep check radar plant: caught' || { echo 'substep check radar plant: not caught'; ok=1; }; \
	grep -q '^SUBSTEP CHECK FAIL (fixed step) (plant steering)' tmp/work/substep-check-fixed-left-plant.log \
		&& grep -q '^  the heading .* off' tmp/work/substep-check-fixed-left-plant.log \
		&& echo 'substep check left steering plant: caught' || { echo 'substep check left steering plant: not caught'; ok=1; }; \
	grep -q '^SUBSTEP CHECK FAIL (skid, plant steering): the fixed step did not keep the original skid and turn limit' tmp/work/substep-check-skid-plant.log \
		&& echo 'substep check skid plant: caught' || { echo 'substep check skid plant: not caught'; ok=1; }; \
	grep -q '^SUBSTEP CHECK FAIL (contact) (plant contact): physics took a different material within the pass' tmp/work/substep-check-contact-plant.log \
		&& echo 'substep check contact plant: caught' || { echo 'substep check contact plant: not caught'; ok=1; }; \
	grep -q 'SUBSTEP CHECK FAIL' tmp/work/substep-check-plant.log && echo 'substep check plant: caught' \
		|| { echo 'substep check plant: not caught'; ok=1; }; \
	grep -q 'SUBSTEP CHECK FAIL' tmp/work/substep-check-fixed-plant.log && echo 'substep check fixed plant: caught' \
		|| { echo 'substep check fixed plant: not caught'; ok=1; }; \
	grep -q 'SUBSTEP CHECK FAIL' tmp/work/substep-check-climb-plant.log && echo 'substep check pitch plant: caught' \
		|| { echo 'substep check pitch plant: not caught'; ok=1; }; \
	grep -q "^SUBSTEP CHECK FAIL.*the climb speed.*differs" tmp/work/substep-check-grade-plant.log && echo 'substep check grade plant: caught' \
		|| { echo 'substep check grade plant: not caught'; ok=1; }; \
	grep -q 'SUBSTEP CHECK FAIL' tmp/work/substep-check-dash-plant.log && echo 'substep check dash plant: caught' \
		|| { echo 'substep check dash plant: not caught'; ok=1; }; \
	grep -q 'SUBSTEP CHECK FAIL' tmp/work/substep-check-preview-plant.log && echo 'substep check omit plant: caught' \
		|| { echo 'substep check omit plant: not caught'; ok=1; }; \
	grep -q 'SUBSTEP CHECK FAIL' tmp/work/substep-check-start-plant.log && echo 'substep check keys plant: caught' \
		|| { echo 'substep check keys plant: not caught'; ok=1; }; \
	grep -q 'SUBSTEP CHECK FAIL' tmp/work/substep-check-speed-plant.log && grep -q "^  the speed's top" tmp/work/substep-check-speed-plant.log \
		&& echo 'substep check speed plant: caught' || { echo 'substep check speed plant: not caught'; ok=1; }; \
	grep -q 'SUBSTEP CHECK FAIL' tmp/work/substep-check-level-plant.log && grep -q '^  the race clock' tmp/work/substep-check-level-plant.log \
		&& echo 'substep check level plant: caught' || { echo 'substep check level plant: not caught'; ok=1; }; \
	grep -q 'SUBSTEP CHECK FAIL' tmp/work/substep-check-long-plant.log && grep -q '^  the position' tmp/work/substep-check-long-plant.log \
		&& echo 'substep check long plant: caught' || { echo 'substep check long plant: not caught'; ok=1; }; \
	grep -q 'SUBSTEP CHECK FAIL' tmp/work/substep-check-slope-plant.log && grep -q "the pitch travels\|past the original's" tmp/work/substep-check-slope-plant.log \
		&& echo 'substep check slope plant: caught' || { echo 'substep check slope plant: not caught'; ok=1; }; \
	grep -q 'SUBSTEP CHECK FAIL' tmp/work/substep-check-scenery-plant.log && grep -q "scenery's tables built" tmp/work/substep-check-scenery-plant.log \
		&& echo 'substep check scenery plant: caught' || { echo 'substep check scenery plant: not caught'; ok=1; }; \
	grep -q 'SUBSTEP CHECK FAIL' tmp/work/substep-check-near-plant.log && grep -q 'the check run' tmp/work/substep-check-near-plant.log \
		&& echo 'substep check near plant: caught' || { echo 'substep check near plant: not caught'; ok=1; }; \
	grep -q "SUBSTEP CHECK FAIL.*fixed step's car moved" tmp/work/substep-check-crash-plant.log \
		&& echo 'substep check restart plant: caught' || { echo 'substep check restart plant: not caught'; ok=1; }; \
	grep -q '^SUBSTEP CHECK FAIL.*the fixed step changed the shake countdown or pacing' tmp/work/substep-check-shake-plant.log \
		&& echo 'substep check shake plant: caught' || { echo 'substep check shake plant: not caught'; ok=1; }; \
	grep -q '^SUBSTEP CHECK FAIL.*the animation counters differ' tmp/work/substep-check-animation-plant.log \
		&& echo 'substep check animation plant: caught' || { echo 'substep check animation plant: not caught'; ok=1; }; test $$ok -eq 0

# The world in fifths of a pass (tools/substep_probe.py, open work 2e), a measurement and not a
# gate: from pass 400 of host-play's route, straight and with right held (from 380), 300 passes
# each run 5 times from the head with the continuous fields advanced a fifth of each run's
# change, against the control, the generator synced; its own checks (the exit status): each
# pass run, put back and run again equal to the control (the restore), and a field left
# unscaled (x) caught.
SUBSTEP_RIGHT := $(HOST_PLAY_KEYS)$(SEAM_KEYS_right)
SUBSTEP_LEFT := $(HOST_PLAY_KEYS),T_0794A\#380=left+
substep-probe: host
	@$(ENV) ulimit -t 20000; ok=0; pids=; \
	nice -n 10 python3 tools/substep_probe.py --keys '$(HOST_PLAY_KEYS)' --start 400 --passes 300 \
		--sync-generator > tmp/work/substep-straight.log 2>&1 & pids="$$pids $$!"; \
	nice -n 10 python3 tools/substep_probe.py --keys '$(SUBSTEP_RIGHT)' --start 400 --passes 300 \
		--sync-generator > tmp/work/substep-right.log 2>&1 & pids="$$pids $$!"; \
	nice -n 10 python3 tools/substep_probe.py --keys '$(HOST_PLAY_KEYS)' --start 400 --passes 20 \
		--k 1 --rerun > tmp/work/substep-restore.log 2>&1 & pids="$$pids $$!"; \
	nice -n 10 python3 tools/substep_probe.py --keys '$(SUBSTEP_RIGHT)' --start 400 --passes 20 \
		--sync-generator --plant x > tmp/work/substep-plant.log 2>&1 & pids="$$pids $$!"; \
	for q in $$pids; do wait $$q || ok=1; done; \
	for r in straight right restore plant; do grep -v '^log:' "tmp/work/substep-$$r.log" | tail -n 4; done; \
	test $$ok -eq 0

# Frames predicted from the original's pass (tools/predict_probe.py, open work 2e), a
# measurement: from pass 400, straight and with right held, 100 passes, the correction at each
# head of a 5-sub-step prediction against the authority, and right pressed partway through pass
# 400 on the straight (when the frames turn, predicted and interpolated); the authority equal to
# a control at every head (the exit status), the plant (the machine not put back) caught.
predict-probe: host
	@$(ENV) ulimit -t 20000; ok=0; pids=; \
	nice -n 10 python3 tools/predict_probe.py --keys '$(HOST_PLAY_KEYS)' --start 400 --passes 100 \
		> tmp/work/predict-straight.log 2>&1 & pids="$$pids $$!"; \
	nice -n 10 python3 tools/predict_probe.py --keys '$(SUBSTEP_RIGHT)' --start 400 --passes 100 \
		> tmp/work/predict-right.log 2>&1 & pids="$$pids $$!"; \
	nice -n 10 python3 tools/predict_probe.py --keys '$(HOST_PLAY_KEYS)' --start 395 --passes 10 \
		--press 400 --press-at 3 > tmp/work/predict-press.log 2>&1 & pids="$$pids $$!"; \
	nice -n 10 python3 tools/predict_probe.py --keys '$(HOST_PLAY_KEYS)' --start 400 --passes 5 \
		--plant > tmp/work/predict-plant.log 2>&1 & plant=$$!; \
	for q in $$pids; do wait $$q || ok=1; done; wait $$plant && ok=1; \
	for r in straight right; do grep -v '^log:' "tmp/work/predict-$$r.log" | tail -n 7; done; \
	grep -v '^log:' tmp/work/predict-press.log | tail -n 4; \
	grep -q 'PREDICT PROBE FAIL' tmp/work/predict-plant.log && echo 'predict probe plant: caught' \
		|| { echo 'predict probe plant: not caught'; ok=1; }; test $$ok -eq 0

# Frames between ticks (tools/frames.py, open work 2c): at every head of host-play's route over
# passes 150-160, 118-128 (the red car close ahead) and with right held over 424-434, 5 frames between the last two ticks drawn
# through annotations/guest-calls.csv's entries, each against a control without frames: alpha 0
# and 1 equal to the ticks' frames where they wrote, nothing but the frame buffer and VRAM left
# changed, the heads equal; the plants (an input left out of the mix, one not put back) must fail.
frames: host
	@$(ENV) ulimit -t 3000; ok=0; pids=; \
	nice -n 10 python3 tools/frames.py --keys '$(HOST_PLAY_KEYS)' --start 150 --passes 10 \
		> tmp/work/frames-straight.log 2>&1 & pids="$$pids $$!"; \
	nice -n 10 python3 tools/frames.py --keys '$(HOST_PLAY_KEYS)$(SEAM_KEYS_right)' --start 424 --passes 10 \
		> tmp/work/frames-right.log 2>&1 & pids="$$pids $$!"; \
	nice -n 10 python3 tools/frames.py --keys '$(HOST_PLAY_KEYS)' --start 118 --passes 10 \
		> tmp/work/frames-near.log 2>&1 & pids="$$pids $$!"; \
	for p in mix putback; do nice -n 10 python3 tools/frames.py --keys '$(HOST_PLAY_KEYS)' --start 150 \
		--passes 4 --plant $$p > "tmp/work/frames-plant-$$p.log" 2>&1 & pids="$$pids $$!"; done; \
	for q in $$pids; do wait $$q; done; \
	for r in straight right near; do tail -n 1 "tmp/work/frames-$$r.log"; \
		grep -q '^FRAMES PASS' "tmp/work/frames-$$r.log" || ok=1; done; \
	for p in mix putback; do if grep -q '^FRAMES FAIL' "tmp/work/frames-plant-$$p.log"; then \
		echo "frames plant $$p: caught"; else echo "frames plant $$p: not caught"; ok=1; fi; done; \
	test $$ok -eq 0

# The drawing left out of every other pass (tools/skip_draw.py, open work 2b): host-play's route
# with left held (passes 381-420) and with right held (425-464), each against a control, guest RAM
# equal at every head but for the frame buffer, VRAM, the stack and the drawing's own state
# (annotations/render-scratch.csv), the side effects of annotations/render-effects.csv standing in
# for the calls stepped over; the plant (the span from 6610 holding the projection's 663E left
# out of the effects) must be caught.
skip-draw: host
	@$(ENV) ulimit -t 3000; ok=0; pids=; \
	nice -n 10 python3 tools/skip_draw.py --keys '$(HOST_PLAY_KEYS)$(SEAM_KEYS_left)' --start 380 --passes 40 \
		> tmp/work/skip-draw-left.log 2>&1 & pids="$$pids $$!"; \
	nice -n 10 python3 tools/skip_draw.py --keys '$(HOST_PLAY_KEYS)$(SEAM_KEYS_right)' --start 424 --passes 40 \
		> tmp/work/skip-draw-right.log 2>&1 & pids="$$pids $$!"; \
	nice -n 10 python3 tools/skip_draw.py --keys '$(HOST_PLAY_KEYS)$(SEAM_KEYS_left)' --start 380 --passes 40 \
		--plant 6610 > tmp/work/skip-draw-plant.log 2>&1 & plant=$$!; \
	for q in $$pids; do wait $$q || ok=1; done; wait $$plant && ok=1; \
	tail -n 3 tmp/work/skip-draw-left.log tmp/work/skip-draw-right.log; \
	grep -q 'SKIP DRAW FAIL' tmp/work/skip-draw-plant.log && echo 'skip draw plant 6610: caught' \
		|| { echo 'skip draw plant 6610: not caught'; ok=1; }; test $$ok -eq 0

# The world run without the drawing (tools/world_alone.py, open work 2e): the drawing left out of
# 2 passes in 3, with left held (passes 381-420) and right held (425-464), every head equal to a
# control's with the drawing's effects on the world (annotations/render-effects.csv) synced; the
# plant (the span from 6610 unsynced) must be caught; then measured without the sync, left held
# into the crash (381-605), the player's state against the control's.
world-alone: host
	@$(ENV) ulimit -t 3000; ok=0; pids=; \
	nice -n 10 python3 tools/world_alone.py --keys '$(HOST_PLAY_KEYS)$(SEAM_KEYS_left)' --start 380 --passes 40 \
		--sync-effects > tmp/work/world-alone-left.log 2>&1 & pids="$$pids $$!"; \
	nice -n 10 python3 tools/world_alone.py --keys '$(HOST_PLAY_KEYS)$(SEAM_KEYS_right)' --start 424 --passes 40 \
		--sync-effects > tmp/work/world-alone-right.log 2>&1 & pids="$$pids $$!"; \
	nice -n 10 python3 tools/world_alone.py --keys '$(HOST_PLAY_KEYS)$(SEAM_KEYS_right)' --start 424 --passes 40 \
		--sync-effects --plant 6610 > tmp/work/world-alone-plant.log 2>&1 & plant=$$!; \
	nice -n 10 python3 tools/world_alone.py --keys '$(HOST_PLAY_KEYS),T_0794A#380=left+' --start 380 --passes 225 \
		> tmp/work/world-alone-crash.log 2>&1 & pids="$$pids $$!"; \
	for q in $$pids; do wait $$q || ok=1; done; wait $$plant && ok=1; \
	tail -n 1 tmp/work/world-alone-left.log tmp/work/world-alone-right.log tmp/work/world-alone-crash.log; \
	grep -q 'WORLD ALONE FAIL' tmp/work/world-alone-plant.log && echo 'world alone plant 6610: caught' \
		|| { echo 'world alone plant 6610: not caught'; ok=1; }; test $$ok -eq 0

# The driving pass priced on the Amiga (tools/amiga_price.py, amiga/price.gdb, open work 2): 6
# passes of the drive on a1200-030 timed at their marks by the emulated time (fields and the
# beam), the pass's parts and the conversion in fields; the plant (two marks swapped) must be caught.
amiga-price: amiga-pass
	@$(ENV) ulimit -t 1800; nice -n 10 python3 tools/amiga_price.py --plant

# The speed work's matched workload (tools/speed_profile.py, amiga/speed.gdb, open work 3): the
# scripted drive on a1200-030 without the MMU, 450 fields profiled by aprof; the frames drawn,
# the world's steps and the routines' inclusive shares. An instrument, not a gate.
speed-profile: amiga
	@$(ENV) ulimit -t 1800; nice -n 10 python3 tools/speed_profile.py

# A native replacement against the original call by call (tools/native_check.py; open work 3): on
# the host drive (host-play's keys, steering left and right) every call of the hle.csv row's range
# runs the original, then the native path from the same state, equal in the guest registers and
# guest RAM; then its plant (the native path's own defect) must part. Bounded by CPU time.
td2-player:
	@mkdir -p build/td2-player
	@for v in good plant; do \
	  f=; [ $$v = plant ] && f=-DTD3_PLANT_TD2_ONE_VOICE; \
	  cc -std=c99 -O1 -Wall -Werror $$f -I src/platform/amiga -I src/runtime/audio -I src/port -I src/runtime \
	    -o build/td2-player/$$v tests/td2_player.c src/platform/amiga/td2_paula.c || exit 1; done
	@build/td2-player/good
	@if build/td2-player/plant >/dev/null; then echo "TD2 PLAYER PLANT MISSED (one voice for the other effects)"; exit 1; fi
	@echo "td2-player plant caught (one voice for the other effects)"

native-check: host
	@$(ENV) ulimit -t 1800; for s in depth_sort projection span_fill pair_search; do \
		nice -n 10 python3 tools/native_check.py --service $$s --keys '$(HOST_PLAY_KEYS)$(NATIVE_KEYS)' || exit 1; \
		nice -n 10 python3 tools/native_check.py --service $$s --keys '$(HOST_PLAY_KEYS)$(NATIVE_KEYS)' --plant || exit 1; done
NATIVE_KEYS := ,T_0794A\#150=left+,T_0794A\#175=left-,T_0794A\#200=right+,T_0794A\#225=right-

# The pre-alpha archive for owners of the DOS game (tools/package_release.py, release/ReadMe):
# the image with its symbols left out (elf2hunk -s: the same sections as amiga/out/Td3.exe),
# then extracted by LHa and compared member for member; a member equal to an original (the
# configured TD3.CFG, planted) must be refused; then the extracted image's own smoke and
# joystick runs (make smoke's good runs; its plants stand for the same code with symbols).
# It holds translated game code: build/ only.
PKG_LHA = build/package/TestDrive3-$(shell cat VERSION).lha
package: amiga
	@rm -f build/package/Td3.exe "$(PKG_LHA)" build/package/plant/*.lha
	@rm -rf build/package/x
	@mkdir -p build/package/x build/package/plant
	@$(ENV) elf2hunk amiga/out/Td3.elf build/package/Td3.exe -s >/dev/null
	@$(ENV) python3 tools/package_release.py build/package/Td3.exe build/package
	@$(ENV) cd build/package/x && "$$LHA" xq "../$(notdir $(PKG_LHA))"
	@cmp build/package/Td3.exe build/package/x/TestDrive3/Td3
	@cmp release/ReadMe build/package/x/TestDrive3/ReadMe
	@test -f build/package/x/TestDrive3.info && test -f build/package/x/TestDrive3/ReadMe.info
	@$(ENV) if python3 tools/package_release.py --plant-original build/package/Td3.exe build/package/plant >/dev/null 2>&1; \
		then echo 'PACKAGE FAIL: the planted original was packaged'; exit 1; fi
	@test ! -e build/package/plant/$(notdir $(PKG_LHA))
	@echo 'plant original: refused'
	@$(ENV) ulimit -t 900; nice -n 10 python3 tests/amiga_smoke.py --exe build/package/x/TestDrive3/Td3 --plants ''
	@shasum -a 256 "$(PKG_LHA)"
	@echo 'PACKAGE PASS'

# Play the Amiga image in an FS-UAE window at normal priority (interactive play).
amiga-play: amiga
	@$(ENV) amiga/run.sh
