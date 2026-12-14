# Test Drive II sound fixture (tests/amiga_smoke.py, run with TD2=1: amiga/debug.sh copies the
# samples with the installer's helper and starts Td3 with TD2; open work 4). Into the drive
# (amiga/drive.gdb), then the accelerator held (raw 4Ch) for 800 fields, bounded by emulated
# time. TD3_TD2_OK needs the samples loaded (amiga_audio_td2_ready's player on: some field
# lent a voice), at least two sample starts (the engine at the drive's start and another
# effect: a screech, a thud or the crash) and a voice lent in most of those fields (the
# engine's loop held while it plays). The plant (TD3_PLANT_TD2_SILENT: every start's effect
# taken as none) starts nothing.
source drive.gdb
set $fields0 = amiga_audio_td2_fields
monitor key 4c 1
monitor fields 800
monitor key 4c 0
if amiga_guest_ended
  printf "TD3_TD2_FAIL the program ended: %s\n", amiga_last_log
  quit 1
end
set $lent = amiga_audio_td2_fields - $fields0
if amiga_audio_td2_starts < 2 || $lent < 400
  printf "TD3_TD2_FAIL the Test Drive II samples: %u starts, a voice lent in %u of 800 fields\n", amiga_audio_td2_starts, $lent
  quit 1
end
printf "TD3_TD2_OK %u sample starts, a voice lent in %u of 800 fields\n", amiga_audio_td2_starts, $lent
quit 0
