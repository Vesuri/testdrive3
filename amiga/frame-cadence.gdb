# make frame-cadence-check. Sample camera state at frame completion, then track
# the conversion serial to the actual copper handoff. Turn on Coast Hills and
# continue across the scenery boundary with the race clock running.
source drive-throttle.gdb
set $d = Td3::application->display
set $ds = rt_guest - 0x2c120
set $fields0 = amiga_frames
set $shown0 = amiga_display_count
set $late0 = amiga_display_deferred
set $delays0 = port_tick_delay_calls
set $tick = (unsigned short *)($ds - 0xa1)
set $ticks0 = *$tick
set $x0 = *(unsigned short *)($ds - 0x9458)
define read_clock
  set $clock = *(unsigned char *)($ds - 0xb6c0) * 300 + *(unsigned char *)($ds - 0xb6bf) * 5 + *(unsigned char *)($ds - 0xb6bc)
end
read_clock
set $clock0 = $clock
set $frame = 0
set $queued = 0
set $shown = 0
set $segments = 0
set $yaw_travel = 0
set $pitch_travel = 0
set $bad_pose = 0

break *&rt_video_frame
commands
  silent
  set $frame = $frame + 1
  set $yaw = *(unsigned short *)($ds - 0x944f)
  set $pitch = *(short *)($ds - 0x944d)
  set $x = *(unsigned short *)($ds - 0x9458)
  set $z = *(unsigned short *)($ds - 0x945a)
  set $segment = *(unsigned int *)($ds - 0xbceb)
  continue
end
break *&amiga_display_queued
commands
  silent
  if $frame
    set $serial = $d->queuedSerial
    set $queued = $frame
    set $qyaw = $yaw
    set $qpitch = $pitch
    set $qx = $x
    set $qz = $z
    set $qsegment = $segment
  end
  continue
end
break *&amiga_display_shown
commands
  silent
  if $queued
    if $shown
      set $turn = (short)($qyaw - $syaw)
      set $rise = $qpitch - $spitch
      set $dx = (short)($qx - $sx)
      set $dz = (short)($qz - $sz)
      if $d->queuedSerial != $serial || $queued <= $shown || $turn > 128 || $turn < -128 || $rise > 4 || $rise < -4 || $dx > 64 || $dx < -64 || $dz > 64 || $dz < -64
        set $bad_pose = $bad_pose + 1
      end
      set $yaw_travel = $yaw_travel + ($turn < 0 ? -$turn : $turn)
      set $pitch_travel = $pitch_travel + ($rise < 0 ? -$rise : $rise)
      set $segments = $segments + ($ssegment != $qsegment)
    end
    set $syaw = $qyaw
    set $spitch = $qpitch
    set $sx = $qx
    set $sz = $qz
    set $ssegment = $qsegment
    set $shown = $queued
  end
  continue
end
break Td3::verticalBlank
commands
  silent
  set $field = amiga_frames - $fields0
  if $field == 220
    monitor key 4e 1
  end
  if $field == 241
    monitor key 4e 0
  end
  if $field == 260
    monitor key 4f 1
  end
  if $field == 285
    monitor key 4f 0
  end
  if $field >= 350
    read_clock
    set $pictures = amiga_display_count - $shown0
    set $fifths = $clock - $clock0
    set $ticks = (unsigned short)(*$tick - $ticks0)
    printf "TD3_CADENCE fields=%u shown=%u ticks=%u fifths=%u segments=%u yaw=%u pitch=%u\n", $field, $pictures, $ticks, $fifths, $segments, $yaw_travel, $pitch_travel
    if amiga_guest_ended || port_tick_delay_calls != $delays0 || *(unsigned char *)($ds - 0x86) != 5 || $ticks < 1018 || $ticks > 1023 || $fifths < 34 || $fifths > 36
      printf "TD3_CADENCE_FAIL the uninterrupted drive or its race clock\n"
      quit 1
    end
    if $pictures != $field || amiga_display_deferred != $late0
      printf "TD3_CADENCE_FAIL a repeated PAL field\n"
      quit 1
    end
    if $bad_pose || !$segments || $yaw_travel < 512 || !$pitch_travel || $sx <= $x0
      printf "TD3_CADENCE_FAIL the displayed camera or scenery boundary\n"
      quit 1
    end
    printf "TD3_CADENCE_OK\n"
    quit 0
  end
  continue
end
break plat_exit
commands
  silent
  printf "TD3_CADENCE_FAIL the drive exited before the field window ended\n"
  quit 1
end
continue
quit 1
