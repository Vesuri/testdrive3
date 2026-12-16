# Adapted from Ultima Underworld amiga/diag_smoke.gdb at be7b027 (manifest/references.tsv).
# Smoke fixture (make smoke, tests/amiga_smoke.py): the production image boots on the
# a1200-030 preset into the drive and runs its driving loop.
#
# Phase 1: into the drive (amiga/drive.gdb), bounded by emulated time.
# Phase 2, at state 5: breakpoints at the driving loop's head T_0794A (TD3.EXE image 0794A,
# 078C:008A), at plat_exit (a runtime stop or the game's exit: the last line logged) and at
# start.c's return. TD3_SMOKE_OK needs the 30th pass with, since the drive began, the CIA
# ticks at the rate the game programmed (1193182 Hz / rt_pit_divisor per 50 Hz field, within
# 3%), IRQ0 run asynchronously from them (amiga_ticks_async), frames shown on the AGA screen
# (amiga_display_count) with no queued buffer unshown for more than 4 fields, the game's own INT 09h run for the keys (rt_irq1_runs) and the OPL
# re-hosted on Paula, audible, with key-on restarts (amiga_audio_*) started on the game's
# timer grid (amiga_audio_onsets). Phase 2
# is bounded by the fs-uae CPU time limit (the Makefile's ulimit -t).
# Phase 3, after TD3_SMOKE_OK: the display dumps (amiga/display.gdb), which
# tests/amiga_smoke.py decodes against the guest's frame and DAC (TD3_DISPLAY_OK).
# Every probe is read at the top level from the stop's pc, against the address each probe's
# breakpoint was placed at (td3_probe: info breakpoints leaves it in $_): breakpoint commands
# on these probes left a later probe in display.gdb never hit (MEASURED 2026-12-06).
# gdb aborts the whole file at the first unknown symbol: keep in step with the source.
source drive.gdb
set $passes = 0
set $ticks0 = amiga_ticks_async
set $cia0 = amiga_ticks
set $runs0 = rt_irq0_runs
set $shown0 = amiga_display_count
set amiga_unshown_max = 0
set $frames0 = amiga_frames
set $snd0 = amiga_audio_fields
set $audible0 = amiga_audio_audible
set $restarts0 = amiga_audio_restarts
set $onsets0 = amiga_audio_onsets
set $late0 = amiga_audio_onsets_late
# td3_probe: the last breakpoint's number and address as $td3_bp and $td3_addr.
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
set $loop_bp = $td3_bp
set $loop_at = $td3_addr
# The program's end at any probe of this file or display.gdb.
define td3_ended
  if (long) $pc == $exit_at
    printf "TD3_SMOKE_EXIT after %d passes: %s\n", $passes, amiga_last_log
    quit 1
  end
  if (long) $pc == $return_at
    printf "TD3_SMOKE_RETURN after %d passes: %s\n", $passes, amiga_last_log
    quit 1
  end
end
while $passes < 30
  continue
  td3_ended
  if (long) $pc != $loop_at
    printf "TD3_SMOKE_FAIL stopped outside the probes after %d passes, pc=0x%x\n", $passes, $pc
    quit 1
  end
  set $passes = $passes + 1
end
set $fields = amiga_frames - $frames0
set $wait = amiga_unshown_max
if amiga_unshown_since && amiga_frames + 1 - amiga_unshown_since > $wait
  set $wait = amiga_frames + 1 - amiga_unshown_since
end
set $cia = amiga_ticks - $cia0
printf "TD3_SMOKE_COUNTS passes=%d fields=%u cia_ticks=%u ticks_async=%u irq0_runs=%u divisor=%u shown=%u wait=%u keys=%u\n", $passes, $fields, $cia, amiga_ticks_async - $ticks0, rt_irq0_runs - $runs0, rt_pit_divisor, amiga_display_count - $shown0, $wait, rt_irq1_runs
# The CIA rate is the game's (PIT input 1193182 Hz / its divisor), PAL fields 50 Hz: within 3%.
set $want = (long long) $fields * 1193182
set $got = (long long) $cia * rt_pit_divisor * 50
set $off = $got > $want ? $got - $want : $want - $got
if !($off * 100 <= $want * 3 && amiga_ticks_async > $ticks0 && amiga_display_count > $shown0 && rt_irq1_runs > 0)
  printf "TD3_SMOKE_FAIL at %d passes: the rate, the asynchronous ticks, the frames or the keys\n", $passes
  quit 1
end
# The frames: no buffer queued for display waits more than 4 fields unshown since the drive
# began (a present withdraws the queued one; presents that each straddle a vertical blank
# would never show one, Td3.cpp amiga_unshown_since; 1 on a1200-030, MEASURED 2026-12-07).
# Before the sound's checks: the frames' plant drops buffers, and its run's notes came late
# (3 and 4 of 20, beyond the note timing's 1 in 20) in two of three runs (MEASURED 2026-12-14).
if $wait > 4
  printf "TD3_SMOKE_FAIL at %d passes: the frames, a queued buffer unshown for %u fields\n", $passes, $wait
  quit 1
end
# The sound: the drive's engine on the OPL re-hosted on Paula (Audio.cpp, fm_paula.c): Paula
# given a loop at a volume above 0 in at least 3 of 4 staged fields since the drive began
# (every one on a1200-030, MEASURED 2026-12-06), and channels restarted by key-ons.
set $snd = amiga_audio_fields - $snd0
set $audible = amiga_audio_audible - $audible0
printf "TD3_SMOKE_SOUND staged=%u audible=%u restarts=%u\n", $snd, $audible, amiga_audio_restarts - $restarts0
if !($snd * 2 >= $fields && $audible * 4 >= $snd * 3 && amiga_audio_restarts > $restarts0)
  printf "TD3_SMOKE_FAIL at %d passes: the sound\n", $passes
  quit 1
end
# The OPL write's delays (annotations/hle.csv opl_delay_*): one status read, not 6 and 35, the
# hooks counted (port_opl_delays); the music's gates above and below show the card found and
# the OPL written (the plant, the hooks declining, counts none).
# The frame routine's retrace wait skipped (annotations/hle.csv frame_wait, open work 3a): the
# hook counted (port_frame_waits; the plant, the hook declining, counts none); the display
# checks below show the frames still reach the screen.
printf "TD3_SMOKE_FRAME_WAITS %u\n", *(unsigned int *)&port_frame_waits
if *(unsigned int *)&port_frame_waits == 0
  printf "TD3_SMOKE_FAIL at %d passes: the frame routine's retrace wait, no hook run\n", $passes
  quit 1
end
# The depth sort native (annotations/hle.csv depth_sort, open work 3d; its equality with the
# original is tools/native_check.py's): the native runs counted (port_sorts; the plant, the hook
# declining, counts none).
printf "TD3_SMOKE_SORTS %u\n", *(unsigned int *)&port_sorts
if *(unsigned int *)&port_sorts == 0
  printf "TD3_SMOKE_FAIL at %d passes: the depth sort, no native run\n", $passes
  quit 1
end
# The projection native (annotations/hle.csv projection, open work 3e; its equality with the
# original is tools/native_check.py's): the native runs counted (port_projs; the plant counts none).
printf "TD3_SMOKE_PROJS %u\n", *(unsigned int *)&port_projs
if *(unsigned int *)&port_projs == 0
  printf "TD3_SMOKE_FAIL at %d passes: the projection, no native run\n", $passes
  quit 1
end
# The span fill native (annotations/hle.csv span_fill, open work 3c; its equality with the
# original is tools/native_check.py's): the native runs counted (port_spans; the plant counts none).
printf "TD3_SMOKE_SPANS %u\n", *(unsigned int *)&port_spans
if *(unsigned int *)&port_spans == 0
  printf "TD3_SMOKE_FAIL at %d passes: the span fill, no native run\n", $passes
  quit 1
end
# The pair search native (annotations/hle.csv pair_search, open work 3g; its equality with the
# original is tools/native_check.py's): the native runs counted (port_pairs; the plant counts none).
printf "TD3_SMOKE_PAIRS %u\n", *(unsigned int *)&port_pairs
if *(unsigned int *)&port_pairs == 0
  printf "TD3_SMOKE_FAIL at %d passes: the pair search, no native run\n", $passes
  quit 1
end
printf "TD3_SMOKE_OPL_DELAYS %u\n", *(unsigned int *)&port_opl_delays
if *(unsigned int *)&port_opl_delays == 0
  printf "TD3_SMOKE_FAIL at %d passes: the OPL delays, no hook run\n", $passes
  quit 1
end
# The drums: the rhythm-mode drum sounds the route strikes from the kit rendered at start
# (Audio.cpp fm_drum_kit, from the reference's OPL traces, make opl-traces), none rendered at
# a strike (fm_drum_renders: the kit has none of that drum, a song missing from the traces;
# the kit's plant, no kit loaded, renders 8). A strike not in the kit with the kit's sound of
# the same drum (fm_drum_misses less the renders) is allowed: a strike whose patch writes
# straddle the field's register copy is an in-between state the kit's 8 field phases may lack
# (AmigaXDev, MEASURED on the three traces: 14 sounds at 8 phases, 27 at 512, not levelling
# off), and they come and go between runs.
printf "TD3_SMOKE_DRUMS misses=%u renders=%u\n", amiga_audio_drum_misses, amiga_audio_drum_renders
if amiga_audio_drum_renders > 0
  printf "TD3_SMOKE_FAIL at %d passes: the drums, %u rendered at a strike\n", $passes, amiga_audio_drum_renders
  quit 1
end
# The note timing: key-on restarts started at their key-on's tick plus the backend's delay
# (paula_out.c through Audio.cpp, rt_opl_keyon_at), not at the field: some on their time
# (po_stats.timed), at most 1 in 20 late.
set $onsets = amiga_audio_onsets - $onsets0
set $late = amiga_audio_onsets_late - $late0
printf "TD3_SMOKE_ONSETS on_tick=%u late=%u\n", $onsets, $late
if !($onsets > 0 && $late * 20 <= $onsets)
  printf "TD3_SMOKE_FAIL at %d passes: the note timing\n", $passes
  quit 1
end
# The sprites: sprite DMA off (the OS turns it on in the I/O windows, which run before
# here; the emulated boot's do not, so an image built with Td3.cpp's TD3_SMOKE_OS_DISPLAY stands
# in, its windows counted; endIO takes it back) and all eight SPRxPT of both lists on the blank sprite.
set $spr_dma = *(unsigned short *)0xdff002 & 0x20
set $spr_bad = 0
set $b = 0
while $b < 2
  set $c = Td3::application->display->copper[$b]
  set $n = 0
  while $n < 8
    set $hi = 0x10000
    set $lo = 0x10000
    set $i = 0
    while $i < 64
      if ($c[$i] >> 16) == 0x120 + 4 * $n
        set $hi = $c[$i] & 0xffff
      end
      if ($c[$i] >> 16) == 0x122 + 4 * $n
        set $lo = $c[$i] & 0xffff
      end
      set $i = $i + 1
    end
    if ($hi << 16 | $lo) != (unsigned int)amiga_null_sprite || $hi == 0x10000
      set $spr_bad = $spr_bad + 1
    end
    set $n = $n + 1
  end
  set $b = $b + 1
end
set $spr_words = amiga_null_sprite[0] | amiga_null_sprite[1] | amiga_null_sprite[2] | amiga_null_sprite[3]
printf "TD3_SMOKE_SPRITES dma=%u off_blank=%u blank_words=%08x io_fields=%u os_windows=%u\n", $spr_dma, $spr_bad, $spr_words, amiga_io_frames, amiga_smoke_os_windows
if $spr_dma || $spr_bad || $spr_words || amiga_null_sprite == 0 || (amiga_smoke_os_build && amiga_smoke_os_windows == 0)
  printf "TD3_SMOKE_FAIL at %d passes: the sprites\n", $passes
  quit 1
end
printf "TD3_SMOKE_OK passes=%d fields=%u ticks=%u divisor=%u\n", $passes, $fields, $cia, rt_pit_divisor
# Then the display phase: the shown buffer dumped against the guest's frame and DAC.
set $want_shake = 0
set $td3_here = 0
source display.gdb
