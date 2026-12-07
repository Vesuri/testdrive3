# Joystick fixture (tests/amiga_smoke.py --joystick): port 2's digital joystick reaches the
# game as the gameport's stick A (src/platform/amiga/Input.cpp), as make joy drives the
# reference (tools/joy_check.py): in the drive Ctrl-J turns joystick steering on (DS:0092 = 1)
# and starts the calibration, the stick moved all over and a button end it, then the steering
# bits DS:9431 follow the stick (DERIVED from the code at 01E44: bit 2 (4h) left of the
# calibrated range, bit 3 (8h) right; on the reference 06h at full left, 0Ah at full right,
# docs/source-inventory.md "Devices and services"). Inputs by the harness (`monitor key`,
# `monitor input JOY2_*` on the port-2 joystick), all bounded by emulated fields.
# TD3_JOY_OK needs DS:0092 0 before Ctrl-J (at the 11th pass) and 1 after, the game's 201h reads counted
# (rt_joystick_reads), and DS:9431's bits 2-3 4h with the stick left and 8h with it right.
source drive.gdb
set $flag_at = 0x2c1b2
set $steer_at = 0x35551
# The calibration (DERIVED from 01B6C and 01E44): DS:BC the X minimum, BE the centre, C0 the
# maximum, C2 the latest X (two reads summed); right needs C2 > BE + (C0 - BE) / 8, left
# C2 < BE - (BE - BC) / 4. A guest word at DS:o is big-endian at rt_guest - (0x2c120 + o) - 1.
# td3_steer: DS:9431's bits as any of 25 fields saw them (about five passes). drive_input
# (01DE4) clears it at 01DEC and sets its bits at 01E44 only after the gameport read
# (0C15:06D6), a 201h poll that lasts as long as the axis count: one sample at an arbitrary
# field read 00 with the stick right in 4 of 12 runs, the game's X at 340 against a threshold
# of 193 (MEASURED 2026-12-07). Bounded by fields: a stopped loop is not waited for.
define td3_steer
  set $arg0 = 0
  set $f = 0
  while $f < 25
    monitor fields 1
    set $arg0 = $arg0 | *(unsigned char *)(rt_guest - $steer_at)
    set $f = $f + 1
  end
end
define td3_calib
  printf "TD3_JOY calibration %s: X min %u centre %u max %u now %u\n", $arg0, *(unsigned short *)(rt_guest - 0x2c1dd), *(unsigned short *)(rt_guest - 0x2c1df), *(unsigned short *)(rt_guest - 0x2c1e1), *(unsigned short *)(rt_guest - 0x2c1e3)
end
# Ctrl-J at the driving loop's 11th pass (make joy presses it at the 10th): the first passes
# come only after the drive's scene has loaded, well after DS:0086 turns 5.
break T_0794A
ignore $bpnum 10
continue
delete
set $flag0 = *(unsigned char *)(rt_guest - $flag_at)
set $reads0 = rt_joystick_reads
set $keys0 = rt_irq1_runs
monitor key 63 1
monitor fields 4
monitor key 26 1
monitor fields 20
monitor key 26 0
monitor fields 4
monitor key 63 0
monitor fields 100
set $flag1 = *(unsigned char *)(rt_guest - $flag_at)
printf "TD3_JOY ctrl-j: DS:0092 %d -> %d, keys %u, 201h reads %u\n", $flag0, $flag1, rt_irq1_runs - $keys0, rt_joystick_reads - $reads0
monitor input JOY2_LEFT 1
monitor fields 25
monitor input JOY2_LEFT 0
monitor fields 2
monitor input JOY2_RIGHT 1
monitor fields 25
monitor input JOY2_RIGHT 0
monitor fields 2
monitor input JOY2_UP 1
monitor fields 25
monitor input JOY2_UP 0
monitor fields 2
monitor input JOY2_DOWN 1
monitor fields 25
monitor input JOY2_DOWN 0
monitor fields 25
monitor input JOY2_FIRE_BUTTON 1
monitor fields 10
monitor input JOY2_FIRE_BUTTON 0
monitor fields 150
td3_steer $centre
td3_calib "centre"
# A release and the next press two fields apart.
monitor input JOY2_LEFT 1
monitor fields 100
td3_steer $left
set $joy_left = *(unsigned short *)0xdff00c
td3_calib "left"
monitor input JOY2_LEFT 0
monitor fields 2
monitor input JOY2_RIGHT 1
monitor fields 100
td3_steer $right
set $joy_right = *(unsigned short *)0xdff00c
td3_calib "right"
monitor input JOY2_RIGHT 0
set $reads = rt_joystick_reads - $reads0
printf "TD3_JOY steering DS:9431: centre %02x, left %02x, right %02x; 201h reads %u; JOY1DAT left %04x right %04x\n", $centre, $left, $right, $reads, $joy_left, $joy_right
if amiga_guest_ended
  printf "TD3_JOY_FAIL the program ended: %s\n", amiga_last_log
  quit 1
end
if $flag0 == 0 && $flag1 == 1 && $reads > 0 && ($left & 0xc) == 4 && ($right & 0xc) == 8
  printf "TD3_JOY_OK left %02x right %02x reads %u\n", $left, $right, $reads
  quit 0
end
printf "TD3_JOY_FAIL\n"
quit 1
