# Upstream

Files copied from the earlier ports and AmigaXDev, at the commits pinned in `manifest/references.tsv`, and
every change made to them here, a row each. Each copied file names its source in its first
line. The vendored translator and runtime are not listed: they come unedited from AmigaXDev
(`translator/VENDOR`, `src/runtime/VENDOR`).

| File | From | Change |
|---|---|---|
| `tools/uc.py` | Comanche `tests/uc.py` at ac74aca | none |
| `tools/pins.py` | Comanche `tools/pins.py` at ac74aca | none |
| `tools/inspect_disks.py` | Comanche `tools/inspect_disks.py` at ac74aca | adapted: EXEPACK and 16-bit code only (the FAT12 reader, the 7zz cross-check, the MZ fields, the two-way unpack check and the census kept) |
| `tools/test_inspect.py` | Comanche `tools/test_inspect.py` at ac74aca | adapted: plants for EXEPACK, the census and FAT12 |
| `tools/td3_model.py` | AmigaXDev `share/x86-translator/testport/tools/tp_model.py` at e7cdb7c | adapted to TD3.EXE: the EXEPACK image, its code segments, the trace corpus, the packed prologue left out of the executed starts |
| `tests/x86_diff.py` | Ultima Underworld `tests/x86_diff.py` at be7b027 | the binding imported from `tools/uc.py` |
| `tests/x86_sabotage.py` | Ultima Underworld `tests/x86_sabotage.py` at be7b027 | the binding's path; the worker count from `$AMIGA_JOBS`; the six 80186 plants checked as rejected by the decoder under the 8086 option instead of run |
| `tests/dosbox_retf.py` | Ultima Underworld `tests/dosbox_retf.py` at be7b027 | this project's debug tree (`TD3_DOSBOX_X_DEBUG_SRC`); the process stopped through `fsuae_kill_recorded` with a recorded PID |
| `tools/build_dosbox_x_debug.sh` | Ultima Underworld `tools/build_dosbox_x_debug.sh` at be7b027 | the base commit from `manifest/dosbox-x.tsv`; a local clone or a fetch instead of a worktree; nice 10 and `$AMIGA_JOBS` |
| `tests/m68k_diff.py` | Ultima Underworld `tests/m68k_diff.py` at be7b027 | the binding imported from `tools/uc.py`; the sync symbol `TD3_SYNC`; the EMS variants and the recheck removed (no EMS); `rt_vdrv_return` (a frame call's publication) returns, and a hook row's service answers EQ (the copy protection bypass off: the original runs) |
| `tests/m68k_blocks.py` | Ultima Underworld `tests/m68k_blocks.py` at be7b027 | the binding imported from `tools/uc.py` |
| `tests/m68k_assembly.py` | Ultima Underworld `tests/m68k_assembly.py` at be7b027 | none |
| `tests/cross_flags_cases.py` | Ultima Underworld `tests/cross_flags_cases.py` at be7b027 | none |
| `tests/m68k_sabotage.py` | Ultima Underworld `tests/m68k_sabotage.py` at be7b027 | the worker count from `$AMIGA_JOBS`; the four EMS plants deferred when the port option is off and the program holds no EMS check, the five 80186 ones when the decoder rejects their opcode under the 8086 option; a text plant matching no line deferred as untargeted; an uncaught program plant rerun on every block it changes at four states, deferred as equivalent only when none mismatches |
| `src/platform/host/host.s` | Ultima Underworld `src/platform/host/host.s` at be7b027 | one stub for each function of this runtime's `platform.h` |
| `src/platform/host/host.c` | Ultima Underworld `src/platform/host/host.c` at be7b027 | no pointer sprites; the empty-program log `TD3_EMPTY` |
| `tests/host_run.py` | Ultima Underworld `tests/host_run.py` at be7b027 | one host reference for all milestones (question, right, drive); keys as scan bytes at the reference's IRQ 1 rows (the game's INT 09h); the PIT seed reads from `ports.csv`; `port_copy_bypass` and `port_frame_cap` written 0; no EMS, overlays, mouse, Sound Blaster DSP, saves, speech or keyboard intercept; plants for this game's inputs; the IRQ monitor (`tests/irq_monitor.py`) at `deliver_guest`, `rt_irq_async_back` and `rt_irq_back` with its mask for `tools/memwatch.c` and its plants, each plant in a process of its own (`--jobs`), `--collect-sync` |
| `tests/rep_replay.py` | Ultima Underworld `tests/rep_replay.py` at be7b027 | only the reader of `trace/rep.csv` (the host references have no REP slices) |
| `tools/memwatch.c` | Ultima Underworld `tests/memwatch.c` at be7b027 | no VGA window watch, dead PUSHF word or read-modify-write rule; a service's accesses passed only for the monitor's bits counted (`svc`, `svc_hits`), not passed |
| `tests/irq_monitor.py` | Ultima Underworld `tests/irq_monitor.py` at be7b027 | this game's handlers (INT 08h 0D236, INT 09h 0CFE6 at a poll point); no EMS frame, IRQ 7, keyboard intercept, nested runtime classes, far tables, stale or save rows, irq-segs.csv; rules for the dead store (irq-dead-stores.csv, dead at 1B8B5 before 1B87F loads DI), irq-bounds.csv at entry, return and the elements a read takes (a sentinel apart from its bound: the sentinel or lo..hi), irq-load-bounds.csv and irq-entry-bounds.csv at every handler execution, the word table's alignment; a stack access below the proved depth named; labels at one address resolved to the code's (the generated source's last); a plant per rule |
| `src/platform/amiga/framework/` (`AmigaHardware`, `Bitmap`, `CopperList`, `Palette24Bit` with `Palette.h`, `Sprite.h`, `Util.h`, `SASCCompat.h`, `compat-include/stdint.h`) | Ultima Underworld `src/platform/amiga/framework/` at be7b027 | none (the provenance line); `Palette.cpp`, `Sprite.cpp` and `Util.cpp` not copied; `README.md` rewritten for this copy |
| `src/platform/amiga/kalms/KalmsC2PRectReversed.s`, `c2p1x1_8_c5_030_2_rev.s` | AmigaXDev `share/kalms-c2p/` at ff03f55 | the provenance line only (the geometry in `src/platform/amiga/DisplayC2P.s`, this port's own) |
| `src/platform/amiga/memory.s` | Ultima Underworld `src/platform/amiga/memory.s` at be7b027 | none |
| `src/platform/amiga/start.c` | Ultima Underworld `src/platform/amiga/start.c` at be7b027 | none |
| `src/platform/amiga/amiga_run.s` | Ultima Underworld `src/platform/amiga/amiga_run.s` at be7b027 | comments only |
| `src/platform/amiga/version.s` | Ultima Underworld `src/platform/amiga/version.s` at be7b027 | the name and date |
| `src/platform/amiga/GCCRuntime.cpp`, `FileDate.h`, `DisplayQueue.h` | Ultima Underworld `src/platform/amiga/` at be7b027 | `UW_` to `TD3_`, names in comments |
| `src/platform/amiga/main.cpp` | Ultima Underworld `src/main.cpp` at be7b027 | `Td3`; moved beside the platform |
| `src/platform/amiga/amiga_platform.h` | Ultima Underworld `src/platform/amiga/amiga_platform.h` at be7b027 | no key script, mouse, joystick script or sound entries |
| `src/platform/amiga/Td3.cpp`, `Td3.h` | Ultima Underworld `src/platform/amiga/Uw.cpp`, `Uw.h` at be7b027 | `Uw` to `Td3`; no pointer sprites (BPLCON4 cleared, sprite DMA off), no sound (Paula, the LED filter, the I/O windows' sound interrupt), `plat_palette` without a frame (this runtime presents after it from its persistent frame) |
| `src/platform/amiga/Input.cpp`, `Input.h` | Ultima Underworld `src/platform/amiga/Input.cpp`, `Input.h` at be7b027 | no mouse (`plat_mouse` stops), key script or proportional stick; port 2's digital joystick as the gameport's stick A at the reference's measured counts (6, 173, 340) and button 1; keys never posted as IRQ 1 (production only) |
| `src/platform/amiga/amiga_platform.c` | Ultima Underworld `src/platform/amiga/amiga_platform.c` at be7b027 | no key script, PC sampler, DSP block timer or Paula speech, music skip, frame bench, tool types or arguments; `rt_irq0_bios_tick` first in the CIA tick (X-Wing `src/platform/amiga/amiga_platform.c` at ed523bf); the timer started at the game's divisor; PIT channel 2 from the beam; stops for the Sound Blaster, joystick tick and effect capture calls; the last log line and the end flag for the smoke; the smoke's plants (`TD3_PLANT_STOP`, `TD3_PLANT_NO_TIMER`) |
| `amiga/Makefile` | Ultima Underworld `amiga/Makefile` at be7b027 | this tree's objects (the runtime with `src/port/` first, the read-ahead from `src/runtime/audio/`, no `snapshot.c`), production only (no sync or replay images), no Paula audit |
| `amiga/run.sh`, `amiga/debug.sh` | Ultima Underworld `amiga/run.sh`, `amiga/debug.sh` at be7b027 | the named preset only (`td3_machine`, a1200-030 by default), the configured tree copied into a fresh dh1, no Workbench or speech modes; `debug.sh` takes the fixture first, runs gdb in batch mode and can leave a file out (`TD3_REMOVE`) |
| `amiga/env.sh` | Ultima Underworld `amiga/env.sh` at be7b027 | the native FS-UAE and `td3_machine` (a named preset always) added to the existing file |
| `amiga/smoke.gdb` | Ultima Underworld `amiga/diag_smoke.gdb` at be7b027 | rewritten: Enter by the harness's `monitor key` on the game's state byte into the drive, then the driving loop's head counted with the rate, asynchronous tick, frame and key checks |
| `tools/gate_launch.py` | Ultima Underworld `tools/gate_launch.py` at be7b027 | none |
| `tests/amiga_smoke.py` | Ultima Underworld `tests/test_amiga_smoke.py` at be7b027 | the drive smoke and three plants (a missing data file, a planted stop, the timer's rate ignored) |
| `src/platform/amiga/Td3.cpp` | Ultima Underworld `src/platform/amiga/Uw.cpp` at be7b027 | the display check's plants (`TD3_PLANT_C2P_ROW`, `TD3_PLANT_PALETTE`, `TD3_PLANT_DROP_ROWS`) |
| `amiga/smoke.gdb` | Ultima Underworld `amiga/diag_smoke.gdb` at be7b027 | the probes read at the top level by the stop's pc (no breakpoint commands), then the display phase (`amiga/display.gdb`) |
| `tests/amiga_smoke.py` | Ultima Underworld `tests/test_amiga_smoke.py` at be7b027 | the display check (the shown buffer's copper list, bitplanes and colours decoded against the guest's frame and rt_dac, TD3_DISPLAY_OK) and its three plants |
| `tests/amiga_smoke.py` | Ultima Underworld `tests/test_amiga_smoke.py` at be7b027 | `--exe`: the good runs on another executable (make package's extracted image) |
| `tools/package_release.py` | Ultima Underworld `tools/package_release.py` at be7b027 | this game's members (Td3, ReadMe, ReadMe.info), its original manifests, `--plant-original` |
| `release/icons/drawer.info.b64`, `release/icons/readme.info.b64` | Ultima Underworld `release/icons/` at be7b027 | none |
| `src/platform/amiga/amiga_platform.c` | Ultima Underworld `src/platform/amiga/amiga_platform.c` at be7b027 | `amiga_console_bytes`, the quit seam: the bytes `plat_console` wrote |
| `src/platform/amiga/Audio.cpp`, `Audio.h` | Ultima Underworld `src/platform/amiga/Audio.cpp`, `Audio.h` at be7b027 | no Sound Blaster speech voice (the shared `fm_paula.c` from `src/runtime/audio/` alone, unmuted); `amiga_audio_fields` and `amiga_audio_audible` for the smoke's sound check; its plant (`TD3_PLANT_SILENT`) |
| `src/platform/amiga/Td3.cpp`, `Td3.h` | Ultima Underworld `src/platform/amiga/Uw.cpp`, `Uw.h` at be7b027 | the sound restored as the donor has it: `Audio` at the construction, takeover, hand-back and vertical blank, the LED filter off while running and restored (restore bits 32, 64), the I/O windows' sound interrupt |
| `src/platform/amiga/amiga_platform.c` | Ultima Underworld `src/platform/amiga/amiga_platform.c` at be7b027 | `plat_service`: the field task's sound (`amiga_audio_service`) |
| `amiga/Makefile` | Ultima Underworld `amiga/Makefile` at be7b027 | `Audio.o` and the shared `fm_paula.c` (without `FM_EFFECT_ASM`: no effect capture), the donor's Paula restart audit at the link |
| `amiga/smoke.gdb`, `tests/amiga_smoke.py` | Ultima Underworld `amiga/diag_smoke.gdb`, `tests/test_amiga_smoke.py` at be7b027 | the sound check (TD3_SMOKE_SOUND: staged, audible and restarted since the drive began) and its plant (`silent`) |
| `src/platform/amiga/amiga_platform.c` | Ultima Underworld `src/platform/amiga/amiga_platform.c` at be7b027 | `plat_vga_status`: bit 3 a 4-line retrace pulse 12 lines after the display, bit 0 through the whole vertical blank (the palette load's wait, MEASURED) |
| `src/platform/amiga/Td3.cpp` | Ultima Underworld `src/platform/amiga/Uw.cpp` at be7b027 | `amiga_unshown_since` and `amiga_unshown_max` for the smoke's frames check; its plant (`TD3_PLANT_WITHDRAW`) |
| `amiga/smoke.gdb`, `tests/amiga_smoke.py` | Ultima Underworld `amiga/diag_smoke.gdb`, `tests/test_amiga_smoke.py` at be7b027 | the frames check (no queued buffer unshown for more than 4 fields since the drive began) and its plant (`withdraw`) |
| `src/platform/amiga/Audio.cpp`, `Audio.h` | Ultima Underworld `src/platform/amiga/Audio.cpp`, `Audio.h` at be7b027 | note timing: a key-on restart (the shared runtime's `rt_opl_keyon_at`) armed for the CIA tick 5 after its key-on's and started from `Audio::tick`, the vertical blank leaving an armed channel alone; its plant (`TD3_PLANT_FIELD_ONSETS`) |
| `src/platform/amiga/amiga_platform.c` | Ultima Underworld `src/platform/amiga/amiga_platform.c` at be7b027 | `cia_tick` calls `amiga_audio_tick` at each tick's entry, before IRQ0 |
| `amiga/smoke.gdb`, `tests/amiga_smoke.py` | Ultima Underworld `amiga/diag_smoke.gdb`, `tests/test_amiga_smoke.py` at be7b027 | the note timing check (TD3_SMOKE_ONSETS: restarts on their tick, at most 1 in 20 late) and its plant (`onsets`) |
| `amiga/smoke.gdb`, `tests/amiga_smoke.py` | Ultima Underworld `amiga/diag_smoke.gdb`, `tests/test_amiga_smoke.py` at be7b027 | the shake check (`amiga/shake.gdb`: the display check at a nonzero CRTC start, VGA memory dumped whole and the shown frame decoded from byte start x 4 on, wrapping at 64 KiB), `--no-shake`, and its plant (`still`) |
| `src/platform/amiga/Td3.cpp` | Ultima Underworld `src/platform/amiga/Uw.cpp` at be7b027 | the shake check's plant (`TD3_PLANT_SHAKE_STILL`) |
| `src/platform/amiga/Td3.cpp` | Ultima Underworld `src/platform/amiga/Uw.cpp` at be7b027 | the collision shake by the copper and `BPLCON1` (`plat_crtc_start`): every plane fetched one 64-bit word earlier (`DDFSTRT` $18, the moduli -8), its pointers and delay set from the start at each present, padding and 9 spare rows of colour 0 around each plane's frame, VGA memory shown past the frame checked 0; the framework `Bitmap` and `showBitmap` no longer used; the plant (`TD3_PLANT_SHAKE_STILL`) now leaves the start unshown |
| `tests/amiga_smoke.py` | Ultima Underworld `tests/test_amiga_smoke.py` at be7b027 | the display check decodes the FMODE 3 fetch from `DDFSTRT`, the moduli and `BPLCON1` over each plane's whole allocation, colour 0 past VGA memory's end |
| `src/platform/host/host.s` | Ultima Underworld `src/platform/host/host.s` at be7b027 | the `plat_crtc_start` stub |
| `tests/amiga_smoke.py` | Ultima Underworld `tests/test_amiga_smoke.py` at be7b027 | the real video in the display check (a one-field profile's screenshot from `amiga/display.gdb`, every pixel in its DAC colour at the origin measured on a1200-030) and its plant (`bplcon4`) |
| `src/platform/amiga/Td3.cpp` | Ultima Underworld `src/platform/amiga/Uw.cpp` at be7b027 | the real video's plant (`TD3_PLANT_BPLCON4`) |
| `amiga/Makefile` | Ultima Underworld `amiga/Makefile` at be7b027 | `PACE_CFLAGS`, the world's pacing, the fixed step by default |
| `tools/package_preinstalled.py` | Ultima Underworld `tools/package_preinstalled.py` at 6df60a9 | the configured TD3 tree checked against its pins, the Amiga program and ReadMe beside it, the DOS README left out (one name with the ReadMe on AmigaDOS); an earlier archive moved to `.replaced/` |
| `tools/package_preinstalled.py` | Ultima Underworld `tools/package_preinstalled.py` at 6df60a9 | `--tag`, a variant's name in the archive's |
| `amiga/Makefile` | Ultima Underworld `amiga/Makefile` at be7b027 | `PACE_CFLAGS` with no least ticks a frame (`TD3_SUBSTEP_TICKS=0`) |
| `amiga/run.sh` | Ultima Underworld `amiga/run.sh` at be7b027 | the previous emulator stopped before the drives are replaced |
| `src/platform/amiga/amiga_platform.c` | Ultima Underworld `src/platform/amiga/amiga_platform.c` at 1ea670d | `cia_tick` and `cia_key` claim IRQ0 (`rt_irq0_running`) before lowering the level and decide the next run back at it: a nested tick took the key `cia_key` had found ("IRQ 1 ... with no keyboard event") |
| `src/platform/amiga/Audio.cpp`, `Audio.h` | Ultima Underworld `src/platform/amiga/Audio.cpp`, `Audio.h` at be7b027 | the shared Paula backend (`paula_out.c`, AmigaXDev b69a0f3) in place of the note timing, the restart window and the staging: `po_init` (delay 0, steps on), `po_start`/`po_stop`, `po_field` with all `FM_KEYS` key-on counts and `rt_opl_keyon_at`, `po_tick` at the CIA tick, `po_vblank`; `plat_paula_dma`, `plat_paula_wait`; the drum kit (`fm_drum_kit`, the generated `td3_drums.h`); the smoke's counters from `po_stats` and `fm_drum_misses`; the drums' plant (`TD3_PLANT_NO_KIT`); the onsets' plant gives no key-on's tick |
| `amiga/Makefile` | Ultima Underworld `amiga/Makefile` at be7b027 | `paula_out.o`; the drum kit's header from the OPL traces (`OPL_TRACES`, the shared `tools/fm-drum-kit`); the restart audit on `plat_paula_wait` (a VHPOSR poll in a loop) and `plat_paula_dma` (a DMACON write) |
| `amiga/smoke.gdb` | Ultima Underworld `amiga/diag_smoke.gdb` at be7b027 | the drums: none rendered at a strike (`amiga_audio_drum_misses`) |
| `tests/amiga_smoke.py` | Ultima Underworld `tests/test_amiga_smoke.py` at be7b027 | the `kit` plant (`TD3_PLANT_NO_KIT`) |
| `src/platform/amiga/amiga_platform.c` | Ultima Underworld `src/platform/amiga/amiga_platform.c` at be7b027 | the CIA tick's audio call is paula_out's tick (comment) |
| `amiga/smoke.gdb` | Ultima Underworld `amiga/diag_smoke.gdb` at be7b027 | the OPL write's delays: the hooks counted (`TD3_SMOKE_OPL_DELAYS`) |
| `tests/amiga_smoke.py` | Ultima Underworld `tests/test_amiga_smoke.py` at be7b027 | the `opl` and `waits` plants (`TD3_PLANT_OPL_DELAY`, `TD3_PLANT_START_WAIT`) |
| `src/platform/amiga/Audio.cpp` | Ultima Underworld `src/platform/amiga/Audio.cpp` at be7b027 | the `opl` plant: the OPL delays' hooks declining |
| `src/platform/amiga/Td3.cpp` | Ultima Underworld `src/platform/amiga/Uw.cpp` at be7b027 | the `waits` plant: the start's retrace waits' hooks declining |
| `amiga/smoke.gdb` | Ultima Underworld `amiga/diag_smoke.gdb` at be7b027 | the frame routine's retrace wait: the hook counted (`TD3_SMOKE_FRAME_WAITS`) |
| `tests/amiga_smoke.py` | Ultima Underworld `tests/test_amiga_smoke.py` at be7b027 | the `frame` plant (`TD3_PLANT_FRAME_WAIT`) |
| `src/platform/amiga/Td3.cpp` | Ultima Underworld `src/platform/amiga/Uw.cpp` at be7b027 | the `frame` plant: the retrace wait's hook declining |
| `tests/amiga_smoke.py` | Ultima Underworld `tests/test_amiga_smoke.py` at be7b027 | the `frameend` plant (`TD3_PLANT_FRAME_END`) with the shake run |
| `amiga/smoke.gdb` | Ultima Underworld `amiga/diag_smoke.gdb` at be7b027 | `$td3_here` cleared before the display phase (amiga/display.gdb checks the shake's current visit first) |
| `tests/amiga_smoke.py` | Ultima Underworld `tests/test_amiga_smoke.py` at be7b027 | the `still` plant expects a pixel's failure, not any display failure |
| `src/platform/amiga/Td3.cpp` | Ultima Underworld `src/platform/amiga/Uw.cpp` at be7b027 | the `sort` plant: the depth sort's native hook declining |
| `amiga/smoke.gdb` | Ultima Underworld `amiga/diag_smoke.gdb` at be7b027 | the depth sort's native runs counted (`TD3_SMOKE_SORTS`) |
| `tests/amiga_smoke.py` | Ultima Underworld `tests/test_amiga_smoke.py` at be7b027 | the `sort` plant (`TD3_PLANT_SORT`) |
| `src/platform/amiga/Td3.cpp` | Ultima Underworld `src/platform/amiga/Uw.cpp` at be7b027 | the `proj` plant: the projection's native hook declining |
| `amiga/smoke.gdb` | Ultima Underworld `amiga/diag_smoke.gdb` at be7b027 | the projection's native runs counted (`TD3_SMOKE_PROJS`) |
| `tests/amiga_smoke.py` | Ultima Underworld `tests/test_amiga_smoke.py` at be7b027 | the `proj` plant (`TD3_PLANT_PROJ`) |
| `src/platform/amiga/Td3.cpp` | Ultima Underworld `src/platform/amiga/Uw.cpp` at be7b027 | the `span` plant: the span fill's native hook declining |
| `amiga/smoke.gdb` | Ultima Underworld `amiga/diag_smoke.gdb` at be7b027 | the span fill's native runs counted (`TD3_SMOKE_SPANS`) |
| `tests/amiga_smoke.py` | Ultima Underworld `tests/test_amiga_smoke.py` at be7b027 | the `span` plant (`TD3_PLANT_SPAN`) |
| `src/platform/amiga/Td3.cpp` | Ultima Underworld `src/platform/amiga/Uw.cpp` at be7b027 | the `pair` plant: the pair search's native hook declining |
| `amiga/smoke.gdb` | Ultima Underworld `amiga/diag_smoke.gdb` at be7b027 | the pair search's native runs counted (`TD3_SMOKE_PAIRS`) |
| `tests/amiga_smoke.py` | Ultima Underworld `tests/test_amiga_smoke.py` at be7b027 | the `pair` plant (`TD3_PLANT_PAIR`) |
| `src/platform/amiga/Td3.cpp` | Ultima Underworld `src/platform/amiga/Uw.cpp` at be7b027 | the present from the runtime's view (RT_PRESENT_PATCH with RT_PRESENT_PATCH_COMPARE), each changed rectangle converted by AmigaXDev's reversed Kalms kernel in place of `c2p1x1_8_c5_bm` and the frame copy |
| `amiga/Makefile` | Ultima Underworld `amiga/Makefile` at be7b027 | `DisplayC2P.o` (the reversed Kalms adapter, its files and NDK include verified against their pins) in place of `c2p1x1_8_c5_bm.o` |
| `tools/install-data/install.c` | Secret Weapons of the Luftwaffe `tools/install-data/install.c` at 05b56c9 | adapted: the seven Amiga Test Drive II sound files by size and SHA-256 from the drawer or its data drawer, in place of the Air Combat Classics disks and `sfx.rsc` |
| `tools/install-data/Makefile` | Secret Weapons of the Luftwaffe `tools/install-data/Makefile` at 05b56c9 | adapted: `Td3InstallTD2`, no blast or setjmp |
| `tools/install-data/test_install.py` | Secret Weapons of the Luftwaffe `tools/install-data/test_install.py` at 05b56c9 | rewritten: the Test Drive II cases (both layouts, a DOS copy, a missing and a changed file, an existing destination) |
| `tools/install-data/io.h`, `io_amiga.c`, `io_unix.c`, `sha256.c`, `sha256.h`, `start.s`, `COPYING.LIB` | AmigaXDev `share/install-data` at 20b9297 | none (`vendored.sha256`) |
| `src/platform/amiga/td2_paula.c`, `td2_paula.h` | Secret Weapons of the Luftwaffe `src/platform/amiga/tfh_paula.c`, `tfh_paula.h` at 05b56c9 | Test Drive II's seven samples (length, rate, signed bytes) for TD3's effects by OPL channel; the engine's period from DS:1298 and the siren's sweep from Test Drive II's own rules; the voice lent while the effect's channel plays it (DS:CAA9) |
| `amiga/run.sh`, `amiga/debug.sh` | Ultima Underworld `amiga/run.sh`, `amiga/debug.sh` at be7b027 | `TD2=1`: the helper copies the Test Drive II files into dh1's `TD2` drawer and the game runs as `Td3 TD2` |
| `src/platform/amiga/Audio.cpp` | Ultima Underworld `src/platform/amiga/Audio.cpp` at be7b027 | the Test Drive II samples' chip blocks and voices lent to them each field (`td2_paula.c`), with the `TD3_PLANT_TD2_SILENT` plant |
| `src/platform/amiga/amiga_platform.c` | Ultima Underworld `src/platform/amiga/amiga_platform.c` at be7b027 | the `TD2` option from the Shell (ReadArgs) or the icon's tooltype, and the Test Drive II files loaded from the `TD2` drawer |
