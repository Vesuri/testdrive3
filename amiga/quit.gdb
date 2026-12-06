# Quit fixture (tests/amiga_smoke.py --quit): the game leaves to the system as on the
# reference (make quit, tools/quit_check.py, docs/source-inventory.md "The exit"): in the
# drive Esc and Y (the prompt for the main select screen), at the select screen (DS:0086 = 4)
# Esc and Y again; then the exit's string by INT 21h AH=09h (amiga_console_bytes, counted in
# plat_console), the terminate AH=4Ch AL=00h (the runtime's last log line TD3_EXIT 00000000,
# then plat_exit; gdb breakpoints there were missed in some runs), the program's result to DOS
# (amiga_start_return 0) and the chipset back as the system had it at the takeover (DMACONR
# and INTENAR read on entry to Td3::takeOver, before it changes them). Breakpoints at the
# routine's entry address (break *), where the stack holds the argument. Bounded by emulated time: a plat_service breakpoint (each field) after
# 3000 fields from the last key fails the run. Keys by the harness's `monitor key` (raw
# Esc 45h, Y 15h; $quit_last the last answer, N 36h in amiga/quit_no.gdb, the plant).
break Td3::takeOver
continue
delete
set $dma0 = *(unsigned short *)0xdff002 & 0x03ff
set $int0 = *(unsigned short *)0xdff01c & 0x7fff
source drive.gdb
if $_isvoid($quit_last)
  set $quit_last = 0x15
end
break T_0794A
ignore $bpnum 10
continue
delete
printf "TD3_QUIT esc in the drive at pass 11, state %d\n", *(unsigned char *)(rt_guest - $state_at)
monitor key 45 1
monitor fields 4
monitor key 45 0
monitor fields 100
monitor key 15 1
monitor fields 4
monitor key 15 0
set $i = 0
set $state = 5
while $i < 40 && $state != 4
  monitor fields 50
  set $i = $i + 1
  set $state = *(unsigned char *)(rt_guest - $state_at)
end
if $state != 4
  printf "TD3_QUIT_FAIL no select screen after Esc and Y in the drive (state %d)\n", $state
  quit 1
end
printf "TD3_QUIT select screen after %d fields\n", $i * 50
# The state byte turns 4 before the select screen has loaded and takes keys (on the host
# route Esc came about 25 s after the first Y): 600 fields, then Esc and 150 to its prompt.
monitor fields 600
# The console count before the second Esc: the exit's string can come within the Y's own
# 4 fields, so a baseline taken after the key would hide it.
set $console0 = amiga_console_bytes
monitor key 45 1
monitor fields 4
monitor key 45 0
monitor fields 150
eval "monitor key %x 1", $quit_last
monitor fields 4
eval "monitor key %x 0", $quit_last
set $result = -1
break *amiga_start_return
break *plat_service
set $bp_bound = $bpnum
ignore $bp_bound 3000
set $done = 0
while !$done
  continue
  if $pc == amiga_start_return
    set $result = *(int *)($sp + 4)
    set $done = 1
  end
  if $pc == plat_service
    printf "TD3_QUIT_FAIL still running 3000 fields after the last key: console %u bytes, last log: %s\n", amiga_console_bytes - $console0, amiga_last_log
    quit 1
  end
end
delete
monitor fields 50
set $dma1 = *(unsigned short *)0xdff002 & 0x03ff
set $int1 = *(unsigned short *)0xdff01c & 0x7fff
set $console = amiga_console_bytes - $console0
printf "TD3_QUIT console %u bytes, result %d, DMACON %04x -> %04x, INTENA %04x -> %04x, last log: %s\n", $console, $result, $dma0, $dma1, $int0, $int1, amiga_last_log
# The log line byte for byte (this gdb has no $_streq): "TD3_EXIT 00000000" and its NUL.
set $want = "TD3_EXIT 00000000"
set $logged = 1
set $k = 0
while $k < sizeof($want)
  if amiga_last_log[$k] != $want[$k]
    set $logged = 0
  end
  set $k = $k + 1
end
if $console > 0 && $result == 0 && $dma1 == $dma0 && $int1 == $int0 && $logged
  printf "TD3_QUIT_OK console=%u result=%d exit=0\n", $console, $result
  quit 0
end
printf "TD3_QUIT_FAIL the exit's string, the terminate, the result or the chipset\n"
quit 1
