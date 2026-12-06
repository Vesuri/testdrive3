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
| `tests/host_run.py` | Ultima Underworld `tests/host_run.py` at be7b027 | one host reference for all milestones (question, right, drive); keys as scan bytes at the reference's IRQ 1 rows (the game's INT 09h); the PIT seed reads from `ports.csv`; `port_copy_bypass` written 0; no EMS, overlays, mouse, Sound Blaster DSP, saves, speech or keyboard intercept; the IRQ0 monitor left as a hook (none yet); plants for this game's inputs |
| `tests/rep_replay.py` | Ultima Underworld `tests/rep_replay.py` at be7b027 | only the reader of `trace/rep.csv` (the host references have no REP slices) |
| `tools/memwatch.c` | Ultima Underworld `tests/memwatch.c` at be7b027 | no IRQ monitor mask, VGA window watch or read-modify-write rule |
