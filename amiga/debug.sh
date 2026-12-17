#!/usr/bin/env bash
# Adapted from Ultima Underworld amiga/debug.sh at be7b027 (manifest/references.tsv).
# Source-level debug of the Amiga image via FS-UAE's GDB stub, on a shared named machine
# (amiga/env.sh td3_machine: a1200-030 unless AMIGA_CPU or AMIGA_SETUP names another).
#   ./debug.sh [fixture.gdb] [executable]
# Without a fixture: interactive gdb; `continue` runs the program. With one: gdb runs it
# and exits with its status (amiga/smoke.gdb). TD3_ELF names the symbols' ELF (default
# out/Td3.elf, matching the executable). TD3_REMOVE: a file of the game tree left out of the
# run's copy (the smoke's missing-file plant). The stub serves memory reads but drops
# writes: inject inputs with the harness's `monitor key`.
# TD3_WORKBENCH names a drawer made by Installer, launched from its project icon.
set -uo pipefail
cd "$(dirname "$0")"
. ./env.sh
. "$FSUAE_COMMON"

GDB="${GDB:-m68k-amiga-elf-gdb}"
ELF="${TD3_ELF:-out/Td3.elf}"
EXE="${2:-out/Td3.exe}"
TREE=../tmp/dos/configured/TD3
[ -z "${TD3_WORKBENCH:-}" ] || TREE="$TD3_WORKBENCH/data"
[ -f "$ELF" ] && [ -f "$EXE" ] || { echo "build first: make amiga"; exit 1; }
[ -f "$TREE/TD3.EXE" ] || { echo "no configured tree: run make dos-install"; exit 1; }

# KS 3.1 sets the AGA bits in GfxBase only after SetPatch.
[ -f "$SETPATCH" ] || { echo "SetPatch not found: $SETPATCH"; exit 1; }
RUN="$FSUAE_RUN"; DH0="$RUN/dh0"; DH1="$RUN/dh1"; GDBHOME="$RUN/gdbhome"
mkdir -p "$DH0/c" "$DH0/s" "$RUN/state" "$GDBHOME"
rm -rf "$DH1"; mkdir -p "$DH1"
cp -f "$SETPATCH" "$DH0/c/SetPatch"
BOOT=()
TRIGGER=Td3
if [ -n "${TD3_WORKBENCH:-}" ]; then
  # Comanche debug.sh at 52b582b (manifest/references.tsv): Workbench starts
  # the installed project icon through WBStartup and names its process data/Td3.
  WB="$DH0/WBStartup"
  mkdir -p "$WB/data"
  cp -f "$TD3_WORKBENCH/TestDrive3.info" "$WB/" || exit 1
  cp -R "$TREE/." "$WB/data/" || exit 1
  BOOT=(--floppy_drive_0="$WORKBENCH_ADF" --hard_drive_0_priority=10)
  TRIGGER=data/Td3
  printf '%s\n' 'DH0:c/SetPatch QUIET' 'DF0:C/Assign C: DF0:C' 'Assign LIBS: DF0:Libs' \
    'MakeDir RAM:ENV' 'Assign ENV: RAM:ENV' 'LoadWB' 'EndCLI >NIL:' > "$DH0/s/startup-sequence"
else
  # The default Shell run uses a writable copy of the configured DOS files.
  printf 'C:SetPatch QUIET\ncd dh1:\nTd3%s\n' "${TD2:+ TD2}" > "$DH0/s/startup-sequence"
  cp -f "$EXE" "$DH1/Td3" || exit 1
  cp -R "$TREE/." "$DH1/" && chmod -R u+w "$DH1"
  if [ -n "${TD2:-}" ]; then
    ../build/install-data/Td3InstallTD2 ../tmp/donor/td2-amiga/TestDrive2 "$DH1/TD2" >/dev/null \
      || { echo "no Test Drive II sound files: run make install-helper"; exit 1; }
  fi
  if [ -n "${TD3_REMOVE:-}" ]; then
    rm -f "$DH1/$TD3_REMOVE" && echo "TD3_PLANT removed $TD3_REMOVE"
  fi
fi
rm -f "$RUN"/state/*.uss

fsuae_claim_port || exit 1
# Quiet debug run (no sound, window behind the others or none): fsuae_options in $FSUAE_COMMON.
td3_machine || exit 1
DEBUG=1 JOY0=none JOY1="${JOY1:-none}"
fsuae_options
FSUAE_LOG="$RUN/fsuae-dbg.log" fsuae_launch \
  --hard_drive_0="$DH0" --hard_drive_1="$DH1" ${BOOT[@]+"${BOOT[@]}"} \
  --window_width=720 --window_height=568 \
  --remote_debugger_trigger="$TRIGGER" --state_dir="$RUN/state"

for i in $(seq 1 60); do
  kill -0 "$FSUAE_PID" 2>/dev/null || { echo "FS-UAE exited early; see $RUN/fsuae-dbg.log"; exit 1; }
  lsof -nP -iTCP:"$DEBUG_PORT" -sTCP:LISTEN >/dev/null 2>&1 && break
  sleep 1
done

PREAMBLE="$RUN/connect.gdb"
printf 'set pagination off\nset confirm off\nset remotetimeout 90\ntarget remote 127.0.0.1:%s\n' \
  "$DEBUG_PORT" > "$PREAMBLE"

if [ -n "${1:-}" ]; then
  [ -f "$1" ] || { echo "fixture not found: $1"; fsuae_stop; exit 1; }
  env HOME="$GDBHOME" XDG_CACHE_HOME="$GDBHOME" \
    "$GDB" -q -batch -l 10 -x "$PREAMBLE" -x "$1" "$ELF"
  STATUS=$?
  fsuae_stop
  exit $STATUS
fi
exec env HOME="$GDBHOME" XDG_CACHE_HOME="$GDBHOME" \
  "$GDB" -q -l 10 -x "$PREAMBLE" "$ELF"
