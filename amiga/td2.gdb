# Test Drive II sound fixture (tests/amiga_smoke.py, run with TD2=1: amiga/debug.sh copies the
# samples with the installer's helper and starts Td3 with TD2; open work 4). Into the drive
# (amiga/drive.gdb), then the accelerator held (raw 4Ch) for 800 fields, bounded by emulated
# time. TD3_TD2_OK needs at least two sample starts (the engine at the drive's start and
# another effect: a screech, a thud or the crash) and the engine's sample on its voice in most
# of those fields. The other samples playing with the engine, ahead of the music, are make
# td2-player's: on this route the crash stops the engine. The plant (TD3_PLANT_TD2_SILENT: no effect started or playing
# seen) plays nothing.
source drive.gdb
set $fields0 = amiga_audio_td2_fields
set $engine0 = amiga_audio_td2_engine
set $both0 = amiga_audio_td2_both
monitor key 4c 1
monitor fields 800
monitor key 4c 0
if amiga_guest_ended
  printf "TD3_TD2_FAIL the program ended: %s\n", amiga_last_log
  quit 1
end
set $lent = amiga_audio_td2_fields - $fields0
set $engine = amiga_audio_td2_engine - $engine0
set $both = amiga_audio_td2_both - $both0
if amiga_audio_td2_starts < 2 || $engine < 600
  printf "TD3_TD2_FAIL the Test Drive II samples: %u starts, a voice lent in %u of 800 fields, the engine in %u, the engine and another in %u\n", amiga_audio_td2_starts, $lent, $engine, $both
  quit 1
end
printf "TD3_TD2_OK %u sample starts, a voice lent in %u of 800 fields, the engine in %u, the engine and another in %u\n", amiga_audio_td2_starts, $lent, $engine, $both
quit 0
