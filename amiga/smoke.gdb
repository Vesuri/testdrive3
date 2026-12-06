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
# (amiga_display_count) and the game's own INT 09h run for the keys (rt_irq1_runs). Phase 2
# is bounded by the fs-uae CPU time limit (the Makefile's ulimit -t).
# gdb aborts the whole file at the first unknown symbol: keep in step with the source.
source drive.gdb
set $passes = 0
set $ticks0 = amiga_ticks_async
set $cia0 = amiga_ticks
set $runs0 = rt_irq0_runs
set $shown0 = amiga_display_count
set $frames0 = amiga_frames
break plat_exit
commands
  silent
  printf "TD3_SMOKE_EXIT after %d passes: %s\n", $passes, amiga_last_log
  quit 1
end
break amiga_start_return
commands
  silent
  printf "TD3_SMOKE_RETURN after %d passes: %s\n", $passes, amiga_last_log
  quit 1
end
break T_0794A
commands
  silent
  set $passes = $passes + 1
  if $passes >= 30
    set $fields = amiga_frames - $frames0
    set $cia = amiga_ticks - $cia0
    printf "TD3_SMOKE_COUNTS passes=%d fields=%u cia_ticks=%u ticks_async=%u irq0_runs=%u divisor=%u shown=%u keys=%u\n", $passes, $fields, $cia, amiga_ticks_async - $ticks0, rt_irq0_runs - $runs0, rt_pit_divisor, amiga_display_count - $shown0, rt_irq1_runs
    # The CIA rate is the game's (PIT input 1193182 Hz / its divisor), PAL fields 50 Hz: within 3%.
    set $want = (long long) $fields * 1193182
    set $got = (long long) $cia * rt_pit_divisor * 50
    set $off = $got > $want ? $got - $want : $want - $got
    if $off * 100 <= $want * 3 && amiga_ticks_async > $ticks0 && amiga_display_count > $shown0 && rt_irq1_runs > 0
      printf "TD3_SMOKE_OK passes=%d fields=%u ticks=%u divisor=%u\n", $passes, $fields, $cia, rt_pit_divisor
      quit 0
    end
    printf "TD3_SMOKE_FAIL at %d passes: the rate, the asynchronous ticks, the frames or the keys\n", $passes
    quit 1
  end
  continue
end
continue
printf "TD3_SMOKE_FAIL stopped outside the probes after %d passes, pc=0x%x\n", $passes, $pc
quit 1
