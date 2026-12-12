# The display phase of amiga/smoke.gdb (make smoke; tests/amiga_smoke.py decodes the dumps):
# the AGA screen shows the guest's frames. At a later visit of the driving loop's head
# T_0794A (the main thread outside the driver and the display path; a probe in
# amiga_display_queued or _shown was never hit once the drive had run 30 passes, MEASURED
# 2026-12-06: INFERRED, the stub stops only in the debugged process, not in the field task
# or the VBI where the platform presents and flips) whose display is settled: no guest store marked since the last
# present (rt_vram_top >= rt_vram_bottom), no buffer queued and not yet shown
# (queue.pending < 0, so queue.shown holds the last queued buffer, the one the VBI put on
# the screen) and no DAC write unseen (rt_dac equal to the platform's copy, display->dac);
# with $want_shake (amiga/shake.gdb) the CRTC start nonzero as well (and with $td3_here, the visit the
# caller stopped at and stepped a field into checked first); and the start the
# shared runtime last presented (video.c presented_start) the guest's. Then these are dumped
# into ../tmp/work/amiga-display/ (from amiga/, gdb's directory): VGA memory (linear A0000h,
# all 64 KiB, the shown frame from byte start x 4 on, wrapping; guest memory reversed,
# linear L at rt_guest - L, src/runtime/runtime.h), rt_dac, the shown buffer's eight
# bitplanes and its copper list, then the real video (below). Bounded by 200 visits (about 40 s of emulated time at the capped 5 a second).
# gdb aborts the whole file at the first unknown symbol: keep in step with the source.
set $d = Td3::application->display
set $visits = 0
set $settled = 0
set $unsettled = 0
while $visits < 200 && !$settled
  if $td3_here
    set $td3_here = 0
  else
    continue
    td3_ended
    if (long) $pc != $loop_at
      printf "TD3_DISPLAY_FAIL stopped outside the probes after %d visits, pc=0x%x\n", $visits, $pc
      quit 1
    end
    if $want_shake
      monitor fields 1
    end
  end
  set $visits = $visits + 1
  if rt_vram_top >= rt_vram_bottom && $d->queue.pending < 0 && (!$want_shake || 'vga.c'::rt_vga_regs.start != 0) && 'vga.c'::rt_vga_regs.start == 'video.c'::presented_start
    set $k = 0
    while $k < 192 && ((unsigned int *) rt_dac)[$k] == ((unsigned int *) $d->dac)[$k]
      set $k = $k + 1
    end
    if $k == 192
      set $settled = 1
    end
  end
  if !$settled
    set $unsettled = $unsettled + 1
  end
end
if !$settled
  printf "TD3_DISPLAY_FAIL no settled display in %d visits of the probe\n", $visits
  quit 1
end
set $b = $d->queue.shown
# dump takes its start and end as single words: no spaces in them.
set $g0 = rt_guest - 0xa0000 - 65535
set $g1 = rt_guest - 0xa0000 + 1
dump binary memory ../tmp/work/amiga-display/guest.bin $g0 $g1
set $dac0 = (unsigned char *) &rt_dac
set $dac1 = $dac0 + 768
dump binary memory ../tmp/work/amiga-display/dac.bin $dac0 $dac1
set $c0 = $d->copper[$b]
set $c1 = $c0 + 600
dump binary memory ../tmp/work/amiga-display/copper.bin $c0 $c1
set $bpr = $d->bm[$b].BytesPerRow
set $rows = $d->bm[$b].Rows
# Each plane's whole allocation (src/platform/amiga/Td3.cpp: the padding the scroll's fetch
# reads before and after the frame, and the spare rows under it): $plane bytes from $frame
# before the plane's frame.
set $plane = $d->bm[$b].Planes[1] - $d->bm[$b].Planes[0]
set $frame = $d->bm[$b].Planes[0] - $d->screen[$b]
set $p0 = $d->bm[$b].Planes[0] - $frame
set $p1 = $p0 + $plane
dump binary memory ../tmp/work/amiga-display/plane0.bin $p0 $p1
set $p0 = $d->bm[$b].Planes[1] - $frame
set $p1 = $p0 + $plane
dump binary memory ../tmp/work/amiga-display/plane1.bin $p0 $p1
set $p0 = $d->bm[$b].Planes[2] - $frame
set $p1 = $p0 + $plane
dump binary memory ../tmp/work/amiga-display/plane2.bin $p0 $p1
set $p0 = $d->bm[$b].Planes[3] - $frame
set $p1 = $p0 + $plane
dump binary memory ../tmp/work/amiga-display/plane3.bin $p0 $p1
set $p0 = $d->bm[$b].Planes[4] - $frame
set $p1 = $p0 + $plane
dump binary memory ../tmp/work/amiga-display/plane4.bin $p0 $p1
set $p0 = $d->bm[$b].Planes[5] - $frame
set $p1 = $p0 + $plane
dump binary memory ../tmp/work/amiga-display/plane5.bin $p0 $p1
set $p0 = $d->bm[$b].Planes[6] - $frame
set $p1 = $p0 + $plane
dump binary memory ../tmp/work/amiga-display/plane6.bin $p0 $p1
set $p0 = $d->bm[$b].Planes[7] - $frame
set $p1 = $p0 + $plane
dump binary memory ../tmp/work/amiga-display/plane7.bin $p0 $p1
printf "TD3_DISPLAY_DUMP buffer=%d serial=%u mode=%x bpr=%u rows=%u plane=%u frame=%u planes=%x,%x,%x,%x,%x,%x,%x,%x visits=%d unsettled=%d shown=%u start=%x\n", $b, $d->queuedSerial, *(unsigned char *)(rt_guest - 0x449), $bpr, $rows, $plane, $frame, $d->bm[$b].Planes[0], $d->bm[$b].Planes[1], $d->bm[$b].Planes[2], $d->bm[$b].Planes[3], $d->bm[$b].Planes[4], $d->bm[$b].Planes[5], $d->bm[$b].Planes[6], $d->bm[$b].Planes[7], $visits, $unsettled, amiga_display_count, 'vga.c'::rt_vga_regs.start
# The emulator's real video: a one-field profile's screenshot is the field before the traced
# one, the shown buffer at this stop (shared docs/reference/headless-fsuae.md); no buffer may
# be handed off meanwhile. The stub takes the file quoted: a relative path, no spaces.
set $video_shown = amiga_display_count
monitor profile 1 "" "../tmp/work/amiga-display/video.bin"
printf "TD3_DISPLAY_VIDEO shown %u -> %u\n", $video_shown, amiga_display_count
quit 0
