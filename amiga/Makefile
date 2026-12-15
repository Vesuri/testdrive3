# Adapted from Ultima Underworld amiga/Makefile at be7b027 (manifest/references.tsv).
# Test Drive III: the Amiga image (m68k-amiga-elf-gcc), A1200 68020/AGA, production
# (no TD3_SYNC: IRQ0 asynchronous from a CIA-B timer).
#
#   . ./env.sh && make   build out/Td3.exe (the top-level `make amiga` runs this)
#   make clean           remove obj/ and out/
#   ./run.sh             play in an FS-UAE window (A1200, Kickstart 3.1)
#   ./debug.sh [ROM] [fixture.gdb] [exe]   source-level debug via the FS-UAE GDB stub
#
# Code lives under $(REPO)/src and $(REPO)/build/gen; this directory holds only build
# infrastructure. The paths hold spaces: every recipe quotes them.

OUT      = out/Td3
CC       = m68k-amiga-elf-gcc
AS       = m68k-amiga-elf-as
VASM     = vasmm68k_mot
OBJDUMP  = m68k-amiga-elf-objdump
PYTHON   = python3
SDKDIR   = $(abspath $(dir $(shell which $(CC)))../m68k-amiga-elf/sys-include)
SUPPORT  = $(abspath $(dir $(shell which $(CC)))../../support)
REPO      = ..
AMIGA_PYLIB ?= $(HOME)/.local/share/amiga/pylib
AMIGA_SRC = $(REPO)/src/platform/amiga
FRAMEWORK = $(AMIGA_SRC)/framework
RUNTIME   = $(REPO)/src/runtime
PORT      = $(REPO)/src/port
GEN       = $(REPO)/build/gen

CCFLAGS  = -g -MP -MMD -m68020 -msoft-float -O2 -nostdlib \
	-fomit-frame-pointer -fno-tree-loop-distribution \
	-ffunction-sections -fdata-sections -Wall -Wextra -Werror \
	-Wno-volatile-register-var
CPPFLAGS = $(CCFLAGS) -fno-rtti -fno-exceptions -fno-use-cxa-atexit -fcheck-new \
	-std=gnu++17 -fpermissive -Wno-write-strings -Wno-pointer-arith \
	-Wno-ignored-qualifiers -Wno-sign-compare \
	-Wno-parentheses -Wno-unused-parameter \
	-include "$(FRAMEWORK)/SASCCompat.h" \
	-I"$(FRAMEWORK)" -I"$(FRAMEWORK)/compat-include" -I"$(AMIGA_SRC)" -I"$(PORT)" -I"$(RUNTIME)" -I"$(RUNTIME)/audio"
# The runtime's C: the port's tables first (src/runtime/PORT.md), the read-ahead and the FM
# re-hoster in audio/.
RTFLAGS  = -ffreestanding -I"$(PORT)" -I"$(RUNTIME)" -I"$(RUNTIME)/audio"
ASFLAGS  = -mcpu=68020 -g --register-prefix-optional -I"$(SDKDIR)"
VASMFLAGS = -m68020 -Felf -quiet -x -no-opt -nowarn=62 -I"$(SDKDIR)" -Iobj
# A plant in the port's assembly hooks (tests/amiga_smoke.py build_plant), as PLANT_CFLAGS in C.
VASMFLAGS += $(PLANT_VASMFLAGS)
# Generated code: vasm picks branch sizes (translator output, never edited).
VASMGEN  = -m68020 -Felf -quiet -x -nowarn=62
LDFLAGS  = -Wl,--emit-relocs,--gc-sections,-Ttext=0,-Map=$(OUT).map

# snapshot.c is the host lockstep's resume only (src/runtime/PORT.md RT_RESUME).
RUNTIME_C = $(filter-out $(RUNTIME)/snapshot.c,$(wildcard $(RUNTIME)/*.c))

# start.o first: DOS enters the first hunk at offset 0, and the link check below
# holds _start there.
OBJECTS = obj/start.o obj/main.o obj/Td3.o obj/Input.o obj/Audio.o obj/GCCRuntime.o \
	obj/framework_amiga_hardware.o obj/framework_bitmap.o \
	obj/framework_copper_list.o obj/framework_palette24.o \
	obj/gcc8_c_support.o obj/gcc8_a_support.o obj/memory.o obj/version.o \
	obj/amiga_platform.o obj/file_buffer.o obj/fm_paula.o obj/paula_out.o obj/td2_paula.o obj/amiga_run.o obj/DisplayC2P.o obj/rt_entry.o \
	$(patsubst $(RUNTIME)/%.c,obj/rt_%.o,$(RUNTIME_C)) obj/port_frames.o obj/port_substep.o obj/port_delay.o obj/program.o

# The world's pacing (docs/design.md, "Frame rate"): the fixed step, a tenth of a pass a run with
# no least ticks a frame (a frame drawn as soon as the last is done), by default (owner,
# 2026-12-09 and 2026-12-10); make amiga-pass, amiga-25 and amiga-fixed set their own.
PACE_CFLAGS ?= -DTD3_SUBSTEP_FIXED -DTD3_SUBSTEP_TICKS=0
CCFLAGS += $(PACE_CFLAGS)

# A plant (tests/amiga_smoke.py): extra C defines for a planted image, built in its own
# directory (build/amiga-plant-*).
CCFLAGS += $(PLANT_CFLAGS)

.DEFAULT_GOAL := all
.PHONY: all clean verify-runtime
# Never leave a truncated executable that looks up to date after elf2hunk fails.
.DELETE_ON_ERROR:

all: $(OUT).exe

obj out:
	mkdir -p $@

verify-runtime: obj/gcc8_c_support.o
	PYTHONPATH='$(AMIGA_PYLIB)' $(PYTHON) -m amigaxdev.dos.verify_amiga_runtime $(OBJDUMP) $<

obj/start.o: $(AMIGA_SRC)/start.c | obj
	$(CC) $(CCFLAGS) -ffreestanding -c -o $@ "$<"

obj/main.o: $(AMIGA_SRC)/main.cpp | obj
	$(CC) $(CPPFLAGS) -c -o $@ "$<"

obj/Td3.o: $(AMIGA_SRC)/Td3.cpp | obj
	$(CC) $(CPPFLAGS) -c -o $@ "$<"

# The rhythm-mode drum kit (src/runtime/PORT.md): rendered at start from a table the shared
# tools/fm-drum-kit makes from the reference's OPL traces of the game's songs (make
# opl-traces); generated from the game's music, never committed.
OPL_TRACES ?= $(REPO)/tmp/dos/opl/title.csv $(REPO)/tmp/dos/opl/menu.csv $(REPO)/tmp/dos/opl/drive.csv
$(GEN)/td3_drums.h: $(OPL_TRACES) $(RUNTIME)/tools/fm-drum-kit $(RUNTIME)/tools/fm_drum_kit.c $(RUNTIME)/audio/fm_paula.c $(PORT)/port_config.h
	@for t in $(OPL_TRACES); do test -f "$$t" || { echo "no OPL trace $$t: run make opl-traces"; exit 1; }; done
	bash "$(RUNTIME)/tools/fm-drum-kit" -c "$(PORT)" -n td3_drums -o "$@" $(OPL_TRACES)

obj/Audio.o: $(AMIGA_SRC)/Audio.cpp $(GEN)/td3_drums.h | obj
	$(CC) $(CPPFLAGS) -DTD3_DRUM_KIT -I"$(GEN)" -c -o $@ "$<"

obj/Input.o: $(AMIGA_SRC)/Input.cpp | obj
	$(CC) $(CPPFLAGS) -c -o $@ "$<"

obj/GCCRuntime.o: $(AMIGA_SRC)/GCCRuntime.cpp | obj
	$(CC) $(CPPFLAGS) -c -o $@ "$<"

obj/framework_amiga_hardware.o: $(FRAMEWORK)/AmigaHardware.cpp | obj
	$(CC) $(CPPFLAGS) -c -o $@ "$<"

obj/framework_bitmap.o: $(FRAMEWORK)/Bitmap.cpp | obj
	$(CC) $(CPPFLAGS) -c -o $@ "$<"

obj/framework_copper_list.o: $(FRAMEWORK)/CopperList.cpp | obj
	$(CC) $(CPPFLAGS) -c -o $@ "$<"

obj/framework_palette24.o: $(FRAMEWORK)/Palette24Bit.cpp | obj
	$(CC) $(CPPFLAGS) -c -o $@ "$<"

obj/gcc8_c_support.o: $(SUPPORT)/gcc8_c_support.c Makefile | obj
	# Runtime implementations must not be folded into calls to themselves.
	# Its _start loses main's result and the Workbench message: start.c's runs.
	$(CC) $(CCFLAGS) -fno-builtin -Dmemcpy=td3_support_memcpy -Dmemset=td3_support_memset \
		-D_start=td3_unused_shared_start -c -o $@ "$<"

obj/gcc8_a_support.o: $(SUPPORT)/gcc8_a_support.s | obj
	$(AS) $(ASFLAGS) -o $@ "$<"

obj/memory.o: $(AMIGA_SRC)/memory.s | obj
	$(VASM) $(VASMFLAGS) -o $@ "$<"

obj/amiga_platform.o: $(AMIGA_SRC)/amiga_platform.c | obj
	$(CC) $(CCFLAGS) $(RTFLAGS) -I"$(AMIGA_SRC)" -c -o $@ "$<"

obj/file_buffer.o: $(RUNTIME)/audio/file_buffer.c | obj
	$(CC) $(CCFLAGS) $(RTFLAGS) -c -o $@ "$<"

# No effect capture (port_config.h RT_OPL_CAPTURE 0): fm_effect's loop stays C, unlinked.
obj/fm_paula.o: $(RUNTIME)/audio/fm_paula.c | obj
	$(CC) $(CCFLAGS) $(RTFLAGS) -c -o $@ "$<"

obj/paula_out.o: $(RUNTIME)/audio/paula_out.c | obj
	$(CC) $(CCFLAGS) $(RTFLAGS) -c -o $@ "$<"

# The Test Drive II sample player (open work 4).
obj/td2_paula.o: $(AMIGA_SRC)/td2_paula.c $(AMIGA_SRC)/td2_paula.h | obj
	$(CC) $(CCFLAGS) $(RTFLAGS) -c -o $@ "$<"

obj/amiga_run.o: $(AMIGA_SRC)/amiga_run.s | obj
	$(VASM) $(VASMFLAGS) -o $@ "$<"

# AmigaXDev's Kalms adapter for the reversed view (src/platform/amiga/kalms), its files and
# the NDK include it takes pinned (manifest/kalms-c2p.sha256, kalms-ndk.sha256).
obj/DisplayC2P.o: $(AMIGA_SRC)/DisplayC2P.s $(AMIGA_SRC)/kalms/KalmsC2PRectReversed.s $(AMIGA_SRC)/kalms/c2p1x1_8_c5_030_2_rev.s $(REPO)/manifest/kalms-c2p.sha256 $(REPO)/manifest/kalms-ndk.sha256 | obj
	@cd "$(SDKDIR)" && shasum -a 256 -c "$(abspath $(REPO)/manifest/kalms-ndk.sha256)" >/dev/null
	@cd "$(REPO)" && shasum -a 256 -c manifest/kalms-c2p.sha256 >/dev/null
	$(VASM) $(VASMFLAGS) -I"$(AMIGA_SRC)/kalms" -o $@ "$<"

obj/rt_%.o: $(RUNTIME)/%.c | obj
	$(CC) $(CCFLAGS) $(RTFLAGS) -c -o $@ "$<"

# The frame scheduler (open work 2c): its tables are tools/frame_tables.py's (make gen's
# directory; the top-level `make amiga` writes them first).
obj/port_frames.o: $(PORT)/port_frames.c $(GEN)/port_frames.h | obj
	$(CC) $(CCFLAGS) $(RTFLAGS) -I"$(GEN)" -c -o $@ "$<"

# The world's pacing: PACE_CFLAGS (the fixed step by default, TD3_SUBSTEP for make amiga-25).
obj/port_substep.o: $(PORT)/port_substep.c $(GEN)/port_substep.h | obj
	$(CC) $(CCFLAGS) $(RTFLAGS) -I"$(GEN)" -c -o $@ "$<"

# The tick delay native (annotations/hle.csv tick_delay).
obj/port_delay.o: $(PORT)/port_delay.c | obj
	$(CC) $(CCFLAGS) $(RTFLAGS) -c -o $@ "$<"

obj/rt_entry.o: $(RUNTIME)/rt_entry.s $(PORT)/port_entry.i | obj
	$(VASM) $(VASMFLAGS) -I"$(PORT)" -I"$(RUNTIME)" -I"$(GEN)" -o $@ "$<"

obj/program.o: $(GEN)/program.s $(wildcard $(GEN)/*.s) | obj
	$(VASM) $(VASMGEN) -I"$(GEN)" -o $@ "$<"

obj/version.o: $(AMIGA_SRC)/version.s | obj
	$(AS) $(ASFLAGS) -o $@ "$<"

$(OUT).elf: $(OBJECTS) | out verify-runtime
	$(CC) $(CCFLAGS) $(LDFLAGS) $(OBJECTS) -o $@
	@test "$$($(OBJDUMP) -t $@ | awk '$$NF == "_start" && $$4 == ".text" { print $$1 }')" = 00000000 || \
		{ echo "_start is not at the hunk start" >&2; rm -f $@; exit 1; }
	@# A restart's DMA-off window (paula_out.c, between its two plat_paula_dma calls) polls
	@# VHPOSR in plat_paula_wait (a non-volatile poll compiled to nothing: Ultima Underworld
	@# measured 0.91 on a 68040), and plat_paula_dma writes DMACON.
	@$(OBJDUMP) -d -C --no-show-raw-insn $@ | awk '/<plat_paula_wait>:/ { f = 1; next } \
		f && /^$$/ { exit } f && /dff006/ { w++ } f && /^ *[0-9a-f]+:\tb[a-z]+/ { b++ } \
		END { exit !(w >= 1 && b >= 1) }' || \
		{ echo "plat_paula_wait: no VHPOSR poll in a loop" >&2; rm -f $@; exit 1; }
	@$(OBJDUMP) -d -C --no-show-raw-insn $@ | awk '/<plat_paula_dma>:/ { f = 1; next } \
		f && /^$$/ { exit } f && /dff096/ { d++ } END { exit !d }' || \
		{ echo "plat_paula_dma: no DMACON write" >&2; rm -f $@; exit 1; }

$(OUT).exe: $(OUT).elf
	elf2hunk $< $@

clean:
	$(RM) -r obj out

-include obj/*.d
