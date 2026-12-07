# Shake fixture (make smoke, tests/amiga_smoke.py): the collision shake on the AGA screen. Into
# the drive (amiga/drive.gdb), then the reference route's Up taps (raw 4Ch, ten taps of 2
# fields each, then 100 fields) until the CRTC start goes nonzero (rt_vga_regs.start, sampled
# every 4 fields; the game's shake, 0E0A:0EA0, reached at the 29th to 32nd step on a1200-030,
# MEASURED 2026-12-06 and 07), at most 60 steps. Then at visits of the driving loop's head a settled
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
break T_0794A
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
