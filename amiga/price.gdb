# Price fixture (make amiga-price, tools/amiga_price.py; open work 2): the driving pass's cost
# on the Amiga. Into the drive (amiga/drive.gdb), ten Up taps (raw 4Ch, 2 fields each, as
# amiga/shake.gdb) to get the car moving, then 20 visits of the driving loop's head T_0794A.
# Then breakpoints at the pass's marks (the head, the calls at 07AFA, 07B09 and 07B45 and their
# return sites 07B03, 07B13 and 07B4F, the wait's entry 07BDD); at each stop the emulated time: the fields since the takeover
# (amiga_frames, counted at each vertical blank) and the beam (VPOSR/VHPOSR at DFF004/DFF006),
# and the lines spent converting and the rows converted so far (amiga_convert_lines and _rows: the present runs in the field
# task, after a vertical blank, not under these marks), printed as TD3_PRICE_AT name frames vposr
# vhposr lines rows, for 6 more visits of the head.
source drive.gdb
set $t = 0
while $t < 10
  monitor key 4c 1
  monitor fields 2
  monitor key 4c 0
  monitor fields 2
  set $t = $t + 1
end
break T_0794A
set $passes = 0
while $passes < 20 && !amiga_guest_ended
  continue
  set $passes = $passes + 1
end
if amiga_guest_ended
  printf "TD3_PRICE_FAIL the program ended after %d passes: %s\n", $passes, amiga_last_log
  quit 1
end
define td3_at
  printf "TD3_PRICE_AT %s %u %04x %04x %u %u\n", $arg0, amiga_frames, *(unsigned short *) 0xdff004, *(unsigned short *) 0xdff006, amiga_convert_lines, amiga_convert_rows
end
break T_07AFA
break T_07B03
break T_07B09
break T_07B13
break T_07B45
break T_07B4F
break T_07BDD
set $wait_break = $bpnum
set $passes = 0
td3_at "T_0794A"
while $passes < 6 && !amiga_guest_ended
  continue
  if (long) $pc == (long) &T_0794A
    set $passes = $passes + 1
    td3_at "T_0794A"
    eval "enable %d", $wait_break
  end
  if (long) $pc == (long) &T_07AFA
    td3_at "T_07AFA"
  end
  if (long) $pc == (long) &T_07B03
    td3_at "T_07B03"
  end
  if (long) $pc == (long) &T_07B09
    td3_at "T_07B09"
  end
  if (long) $pc == (long) &T_07B13
    td3_at "T_07B13"
  end
  if (long) $pc == (long) &T_07B45
    td3_at "T_07B45"
  end
  if (long) $pc == (long) &T_07B4F
    td3_at "T_07B4F"
  end
  if (long) $pc == (long) &T_07BDD
    td3_at "T_07BDD"
    eval "disable %d", $wait_break
  end
end
printf "TD3_PRICE_DONE passes %d, fields %u\n", $passes, amiga_frames
