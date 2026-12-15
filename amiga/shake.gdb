# Shake fixture (make smoke, tests/amiga_smoke.py): the collision shake on the AGA screen. Into
# the drive (amiga/drive.gdb), then the reference route's Up taps (raw 4Ch: ten taps of two
# driving-loop heads down and two up, then 100 heads; counted at a breakpoint at T_0794A, about a
# head a field) with a breakpoint at the native tick delay (port_tick_delay), so a crash's loop of
# tick delays stops at its first: its shake steps follow, a field into each delay, until a nonzero
# CRTC start (rt_vga_regs.start). A crash's shake depends on its countdown (DS:9432: 16 the long
# table, 4 the short one, F0h, 50h, 50h, 0; 1, no start but 0): a soft crash's loop (the countdown
# below 2 at its first delay) is armed with 16 there, a loop without a start ends at the next
# driving-loop head, and the taps go on to the next crash, at most 8 crashes and 90 steps (sampled
# by fields, the loop was met a round or more late and a short shake missed). Then that visit and the next
# delays a settled display (amiga/display.gdb's conditions) with the start nonzero, at most 200
# visits, and the dumps and the real video (amiga/display.gdb), which tests/amiga_smoke.py
# compares with the frame shown from VGA memory at the start x 4, colour 0 past its end.
source drive.gdb
# rt_vga_regs by its file: once C++ code names the runtime's struct rt_vga_regs (a plant in
# Td3.cpp), gdb takes the bare name for the type and the expression fails.
set $serial0 = Td3::application->display->serial
set $drawn0 = port_substep_frames
define td3_probe
  set $td3_bp = $bpnum
  info breakpoints $bpnum
  set $td3_addr = (long) $_
end
break plat_exit
td3_probe
set $exit_at = $td3_addr
break amiga_start_return
td3_probe
set $return_at = $td3_addr
define td3_ended
  if (long) $pc == $exit_at || (long) $pc == $return_at
    printf "TD3_DISPLAY_FAIL the program ended: %s\n", amiga_last_log
    quit 1
  end
end
break port_tick_delay
td3_probe
set $loop_at = $td3_addr
break T_0794A
td3_probe
set $head_at = $td3_addr
set $head_bp = $td3_bp
# td3_heads N: run N driving-loop heads, or to the first tick delay ($in_loop set)
define td3_heads
  if !$in_loop
    if $arg0 > 1
      ignore $head_bp $arg0 - 1
    end
    continue
    td3_ended
    if (long) $pc == $loop_at
      set $in_loop = 1
    end
  end
end
set $in_loop = 0
set $seen = 0
set $crashes = 0
set $k = 0
while $k < 90 && !$seen && $crashes < 8
  set $t = 0
  while $t < 10
    monitor key 4c 1
    td3_heads 2
    monitor key 4c 0
    td3_heads 2
    set $t = $t + 1
  end
  td3_heads 100
  if $in_loop
    set $crashes = $crashes + 1
    if $crashes == 1
      set $presents = Td3::application->display->serial - $serial0
      set $drawn = port_substep_frames - $drawn0
    end
    # the loop's delays, a field into each, until a nonzero start or a driving-loop head (the
    # loop over: the drive goes on to the next crash). The game shakes by the crash's kind: the
    # crash loop (078C) steps the shake (0E0A:0EA0) at its delays from the countdown DS:9432,
    # armed by kind (10h by 0E0A:0E47; none by others) and shown from 2 (1 and 0 showed no start
    # in 45 visits; 2, 4 and 7 a start at the next delay; MEASURED, 2026-12-12). Which kind a
    # drive meets moves with where the ticks fall: 8 crashes of countdown 0 in a row in a third
    # of the runs, the good image's too (MEASURED). A countdown below 2 is armed here with 10h,
    # the game's own crash value, a harness input as the taps are: the game's code then shakes,
    # in that loop or at the next crash (armed at a first stop of countdown 0: no start in that
    # loop, the next crash's at 191h, countdown 8, the drawn runs' own steps between, MEASURED;
    # armed again after the restart, which sets it to 1).
    set $g = *(unsigned int *)&rt_guest
    set $ds = *(unsigned short *)($g + 1)
    set $v = 0
    set $cd = *(unsigned char *)($g - ($ds * 16 + 0x9432))
    printf "TD3_SHAKE_CRASH %d countdown %d\n", $crashes, $cd
    set $armed = 0
    if $cd < 2
      set *(unsigned char *)($g - ($ds * 16 + 0x9432)) = 0x10
      printf "TD3_SHAKE_ARMED countdown %d -> 16\n", $cd
      set $armed = 1
    end
    set $over = 0
    while $v < 45 && !$seen && !$over
      continue
      td3_ended
      if (long) $pc == $head_at
        set $over = 1
      else
        monitor fields 1
        if 'vga.c'::rt_vga_regs.start != 0
          set $seen = 1
        end
        set $v = $v + 1
      end
    end
    # armed and the loop over without a start: the restart after the crash (078C:084E) sets the
    # countdown to 1, kept since 67517b3 as in the original (before it the restart's run was put
    # back, the armed value with it carried to the next crash); armed again here, at the head
    # after the restart, for the next crash
    if $armed && $over && !$seen
      set $g = *(unsigned int *)&rt_guest
      set $ds = *(unsigned short *)($g + 1)
      set *(unsigned char *)($g - ($ds * 16 + 0x9432)) = 0x10
      printf "TD3_SHAKE_ARMED after the restart -> 16\n"
    end
    set $in_loop = 0
  end
  set $k = $k + 1
end
if !$seen
  printf "TD3_SHAKE_FAIL no shake in a crash's loop in %d steps, %d crashes (ended %d, last log: %s)\n", $k, $crashes, amiga_guest_ended, amiga_last_log
  quit 1
end
delete $head_bp
# The frames presented once each (open work 3b), over the drive up to the first crash (the dashboard
# drawn as the car moves): the fixed step ends a drawn run's frame at the loop's head
# (port_substep.c, rt_video_frame, port_substep_frames), so the dashboard's and the wheel's
# driver returns present nothing of their own; at most the frames drawn plus a fiftieth and 40
# (the crash's first shake steps present at once; at most 1509 for 1498 frames in nine runs and
# 2058 for 2036 in a run with another plant, MEASURED). The plant, no frame end, presents at every
# driver return: its excess shrinks as frames get cheaper (2164 for 1851, 2474 for 2156, 2436 for
# 2209, 2706 for 2542 with the span fill native).
printf "TD3_SHAKE_PRESENTS presents=%u frames=%u\n", $presents, $drawn
if !($drawn > 0 && $presents * 50 <= $drawn * 51 + 2000)
  printf "TD3_DISPLAY_FAIL the presents, more than one a frame\n"
  quit 1
end
printf "TD3_SHAKE start %x at crash %d, delay %d of its loop\n", 'vga.c'::rt_vga_regs.start, $crashes, $v + 1
# The display start written without its retrace waits (annotations/hle.csv start_wait: the copper
# takes the start at the next vertical blank; the waits stalled the frames for whole fields):
# the hooks counted (port_start_waits; the plant, the hooks declining, counts none).
printf "TD3_SHAKE_WAITS skipped %u\n", *(unsigned int *)&port_start_waits
if *(unsigned int *)&port_start_waits == 0
  printf "TD3_DISPLAY_FAIL the display start's retrace waits ran (none skipped)\n"
  quit 1
end
# The probe: the native tick delay's entry (port_tick_delay), then one field (display.gdb with
# $want_shake, every visit: a shake step follows each delay). The shake is the crash's: 40 rounds of a one-tick delay
# and a shake step (078C:0120-014D), no world step and no driving-loop head among them; the
# start written presents at once (RT_FRAME_CRTC_START), so at a delay's entry its frame is
# queued; a delay after a shake step starts just after a tick and lasts about 2.7 fields, so
# one field on the frame is shown and the capture's field passes inside the wait. At the
# delay's return the next step's frame was handed off during the capture (MEASURED 2026-12-12).
set $want_shake = 1
set $td3_here = 1
source display.gdb
