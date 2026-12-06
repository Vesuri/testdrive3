# Into the drive (sourced by amiga/smoke.gdb and amiga/joystick.gdb; after Ultima Underworld
# amiga/diag_smoke.gdb at be7b027, manifest/references.tsv), bounded by emulated time: at most
# 120 x 50 fields, about ten times what the drive takes on the a1200-030 preset (650 fields,
# MEASURED 2026-12-06). Every 50 fields the game's state byte DS:0086 is read (the top-level
# state machine, DERIVED: 1 the introduction, 4 the main select screen, 5 the drive; DGROUP
# 2C12h at run time, MEASURED, tools/ref_loop.py; guest linear L at rt_guest - L,
# src/runtime/runtime.h), and while it is 1 or 4 Enter is pressed (the harness's
# `monitor key`: raw 44h, held 4 fields) at most every 150 fields: the introduction's Enter,
# then the select screen's, which leaves for the drive (the code-wheel question bypassed,
# src/port/port_entry.i). The program ending first, or no drive, fails. Leaves $i (the
# 50-field steps taken) and $state (5).
set $state_at = 0x2c1a6
set $i = 0
set $last_press = -100
set $state = 0
while $i < 120 && $state != 5
  monitor fields 50
  set $i = $i + 1
  if amiga_guest_ended
    printf "TD3_SMOKE_ENDED before the drive: %s\n", amiga_last_log
    quit 1
  end
  if rt_guest != 0
    set $state = *(unsigned char *)(rt_guest - $state_at)
  end
  if ($state == 1 || $state == 4) && $i - $last_press >= 3
    printf "TD3_SMOKE_KEY enter at %d fields, state %d\n", $i * 50, $state
    monitor key 44 1
    monitor fields 4
    monitor key 44 0
    set $last_press = $i
  end
end
if $state != 5
  printf "TD3_SMOKE_FAIL no drive after %d fields (state %d, last log: %s)\n", $i * 50, $state, amiga_last_log
  quit 1
end
printf "TD3_SMOKE_DRIVE at %d fields: ticks %u (async %u), keys %u, shown %u\n", $i * 50, amiga_ticks, amiga_ticks_async, rt_irq1_runs, amiga_display_count
