# The main select screen's matched workload (the rotating car; tools/menu_profile.py): the
# introduction's Enter, then 100 fields into the select screen (DS:0086 4), the next 450
# profiled by aprof with the presents shown and the rows converted counted over them.
set $state_at = 0x2c1a6
if $_isvoid($noframes)
  set $noframes = 0
end
if $_isvoid($noframe_end)
  set $noframe_end = 0
end
set $i = 0
set $state = 0
set $pressed = 0
while $i < 120 && $state != 4
  monitor fields 50
  set $i = $i + 1
  if amiga_guest_ended
    printf "TD3_MENU_FAIL ended: %s\n", amiga_last_log
    quit 1
  end
  if rt_guest != 0
    set $state = *(unsigned char *)(rt_guest - $state_at)
  end
  if $state == 1 && !$pressed
    monitor key 44 1
    monitor fields 4
    monitor key 44 0
    set $pressed = 1
  end
end
if $state != 4
  printf "TD3_MENU_FAIL no select screen (state %d)\n", $state
  quit 1
end
monitor fields 100
if $noframes
  set var port_frames = 0
end
if $noframe_end
  set var *(unsigned char *)&port_menu_frame = 0
end
set $state = *(unsigned char *)(rt_guest - $state_at)
printf "TD3_SPEED_OFF %x\n", &po_tick
set $s0 = amiga_display_count
set $r0 = amiga_convert_rows
set $l0 = amiga_convert_lines
monitor aprof start
monitor fields 450
monitor aprof stop ../tmp/work/speed.txt
printf "TD3_MENU noframes %d noframe_end %d\n", $noframes, $noframe_end
set $st = *(unsigned char *)(rt_guest - $state_at)
printf "TD3_MENU state %d -> %d, shown %u, rows %u, lines %u in 450 fields\n", $state, $st, amiga_display_count - $s0, amiga_convert_rows - $r0, amiga_convert_lines - $l0
printf "TD3_SPEED_DONE\n"
quit 0
