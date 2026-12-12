# Shake fixture (make smoke, tests/amiga_smoke.py): the collision shake on the AGA screen. Into
# the drive (amiga/drive.gdb), then the reference route's Up taps (raw 4Ch: ten taps of two
# driving-loop heads down and two up, then 100 heads; counted at a breakpoint at T_0794A, about a
# head a field) with a breakpoint at the native tick delay (port_tick_delay), so a crash's loop of
# tick delays stops at its first: its shake steps follow, a field into each delay, until a nonzero
# CRTC start (rt_vga_regs.start). A crash's shake depends on its countdown (DS:9432: 16 the long
# table, 4 the short one, F0h, 50h, 50h, 0; 1, no start but 0): a loop without one ends at the next
# driving-loop head and the taps go on to the next crash, at most 4 crashes and 60 steps (6 runs:
# the shake at the loop's second delay within 3 crashes, MEASURED 2026-12-12; sampled by fields,
# the loop was met a round or more late and a short shake missed). Then that visit and the next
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
while $k < 60 && !$seen && $crashes < 4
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
    # loop over: the drive goes on to the next crash)
    set $v = 0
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
# driver returns present nothing of their own; at most the frames drawn plus a tenth and 8
# (the crash's first shake steps present at once; 1704 for 1770 frames, MEASURED). The plant, no
# frame end, presents at every driver return (2065 for 1707).
printf "TD3_SHAKE_PRESENTS presents=%u frames=%u\n", $presents, $drawn
if !($drawn > 0 && $presents * 10 <= $drawn * 11 + 80)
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
