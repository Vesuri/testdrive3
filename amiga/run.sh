#!/usr/bin/env bash
# Adapted from Ultima Underworld amiga/run.sh at be7b027 (manifest/references.tsv).
# Play the Amiga image in an FS-UAE window on a shared named machine (amiga/env.sh
# td3_machine: a1200-030 unless AMIGA_CPU or AMIGA_SETUP names another).
#   ./run.sh
# Run a different binary with $TD3_EXE; extra fs-uae args via $EXTRA_ARGS (they win).
# The game's files: the configured tree (tmp/dos/configured/TD3, make dos-install), copied
# into the run's dh1 (never committed). Port 2 is the joystick: JOY1 names an FS-UAE device
# (a host gamepad); default none, so FS-UAE's keyboard joystick does not take the cursor keys
# the game steers with.
set -euo pipefail
cd "$(dirname "$0")"
. ./env.sh
. "$FSUAE_COMMON"

EXE="${TD3_EXE:-out/Td3.exe}"
TREE=../tmp/dos/configured/TD3
[ -f "$EXE" ] || { echo "not found: $EXE  (build first: make amiga)"; exit 1; }
[ -f "$TREE/TD3.EXE" ] || { echo "no configured tree: run make dos-install"; exit 1; }

# KS 3.1 sets the AGA bits in GfxBase only after SetPatch.
[ -f "$SETPATCH" ] || { echo "SetPatch not found: $SETPATCH"; exit 1; }
# Stop this directory's previous emulator before its drives are replaced: one still running
# would read Td3 while it is copied ("bad loadfile hunk").
fsuae_prepare
RUN="$FSUAE_RUN"; DH0="$RUN/dh0"; DH1="$RUN/dh1"
mkdir -p "$DH0/c" "$DH0/s" "$RUN/state"
rm -rf "$DH1"; mkdir -p "$DH1"
# The `cd` form is load-bearing for the GDB harnesses; keep both scripts alike.
printf 'C:SetPatch QUIET\ncd dh1:\nTd3%s\n' "${TD2:+ TD2}" > "$DH0/s/startup-sequence"
cp -f "$SETPATCH" "$DH0/c/SetPatch"
cp -f "$EXE" "$DH1/Td3"
cp -R "$TREE/." "$DH1/" && chmod -R u+w "$DH1"
# TD2=1: the Test Drive II sound effects (open work 4), copied into the drawer TD2 by the
# installer's helper from the donor (make install-helper), and Td3 started with TD2.
if [ -n "${TD2:-}" ]; then
  ../build/install-data/Td3InstallTD2 ../tmp/donor/td2-amiga/TestDrive2 "$DH1/TD2" >/dev/null \
    || { echo "no Test Drive II sound files: run make install-helper"; exit 1; }
fi
# A resumed .uss saved by a halted GDB session makes any build look frozen.
rm -f "$RUN"/state/*.uss

td3_machine
JOY1="${JOY1:-none}"
fsuae_options
fsuae_exec \
  --hard_drive_0="$DH0" --hard_drive_1="$DH1" \
  --joystick_port_0=nothing \
  --window_width=720 --window_height=568 --state_dir="$RUN/state"
