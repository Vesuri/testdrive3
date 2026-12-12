# Tick delay fixture (tests/amiga_smoke.py): the introduction left to run, no key pressed, for
# 600 fields (bounded by emulated time): its waits are the tick delay (16D3:0000), native here
# (src/port/port_delay.c, annotations/hle.csv tick_delay). TD3_DELAY_OK needs the game still in
# the introduction (DS:0086 1, drive.gdb's state byte), delays run natively
# (port_tick_delay_calls) and each ending at the first BIOS tick count at or past its target
# (the ticks since equal to its argument or one more: port_tick_delay_bad 0; the delay's
# plant, ending at once, counts every one).
monitor fields 600
set $state = 0
if rt_guest != 0
  set $state = *(unsigned char *)(rt_guest - 0x2c1a6)
end
if amiga_guest_ended
  printf "TD3_DELAY_FAIL the program ended: %s\n", amiga_last_log
  quit 1
end
if $state != 1 || port_tick_delay_calls == 0 || port_tick_delay_bad > 0
  printf "TD3_DELAY_FAIL the tick delay: state %d, %u calls, %u not ending at their target\n", $state, port_tick_delay_calls, port_tick_delay_bad
  quit 1
end
printf "TD3_DELAY_OK %u calls, every one ending at its target, state %d\n", port_tick_delay_calls, $state
quit 0
