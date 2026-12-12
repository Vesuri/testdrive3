# Shake fixture (make smoke, tests/amiga_smoke.py): the collision shake on the AGA screen. Into
# the drive (amiga/drive.gdb), then the reference route's Up taps (raw 4Ch, ten taps of 2
# fields each, then 100 fields) until the CRTC start goes nonzero (rt_vga_regs.start, sampled
# every 4 fields; the game's shake, 0E0A:0EA0, reached at the 29th to 32nd step on a1200-030,
# MEASURED 2026-12-06 and 07), at most 60 steps. Then a field into the crash loop's tick delays a settled
# display (amiga/display.gdb's conditions) with the start still nonzero, at most 200 visits,
# and the dumps and the real video (amiga/display.gdb), which tests/amiga_smoke.py compares
# with the frame shown from VGA memory at the start x 4, colour 0 past its end.
source drive.gdb
# rt_vga_regs by its file: once C++ code names the runtime's struct rt_vga_regs (a plant in
# Td3.cpp), gdb takes the bare name for the type and the expression fails.
set $k = 0
set $seen = 0
while $k < 60 && !amiga_guest_ended && !$seen
  set $t = 0
  while $t < 10
    monitor key 4c 1
    monitor fields 2
    monitor key 4c 0
    monitor fields 2
    set $t = $t + 1
  end
  set $s = 0
  while $s < 25 && !$seen
    monitor fields 4
    if 'vga.c'::rt_vga_regs.start != 0
      set $seen = 1
    end
    set $s = $s + 1
  end
  set $k = $k + 1
end
if !$seen
  printf "TD3_SHAKE_FAIL no nonzero CRTC start in %d steps (ended %d, last log: %s)\n", $k, amiga_guest_ended, amiga_last_log
  quit 1
end
printf "TD3_SHAKE start %x at step %d\n", 'vga.c'::rt_vga_regs.start, $k
# The display start written without its retrace waits (annotations/hle.csv start_wait: the copper
# takes the start at the next vertical blank; the waits stalled the frames for whole fields):
# the hooks counted (port_start_waits; the plant, the hooks declining, counts none).
printf "TD3_SHAKE_WAITS skipped %u\n", *(unsigned int *)&port_start_waits
if *(unsigned int *)&port_start_waits == 0
  printf "TD3_DISPLAY_FAIL the display start's retrace waits ran (none skipped)\n"
  quit 1
end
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
# The probe: the native tick delay's entry (port_tick_delay), then one field (display.gdb with
# $want_shake, every visit: the start already seen nonzero, a shake step came after a delay). The shake is the crash's: 40 rounds of a one-tick delay
# and a shake step (078C:0120-014D), no world step and no driving-loop head among them; the
# start written presents at once (RT_FRAME_CRTC_START), so at a delay's entry its frame is
# queued; a delay after a shake step starts just after a tick and lasts about 2.7 fields, so
# one field on the frame is shown and the capture's field passes inside the wait. At the
# delay's return the next step's frame was handed off during the capture (MEASURED 2026-12-12).
break port_tick_delay
td3_probe
set $loop_at = $td3_addr
define td3_ended
  if (long) $pc == $exit_at || (long) $pc == $return_at
    printf "TD3_DISPLAY_FAIL the program ended: %s\n", amiga_last_log
    quit 1
  end
end
set $want_shake = 1
source display.gdb
