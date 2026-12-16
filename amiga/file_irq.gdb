# Enter on ACCOLADE PRESENTS, then check IRQ0 ran during the controlled DATAB.DAT wait
# (TD3_SMOKE_FILE_IRQ, amiga_platform.c) and the menu preview reached its draw loop.
monitor fields 190
set $field = 190
set $logo = 0
while $field < 550 && !$logo && !amiga_guest_ended
  monitor fields 5
  set $field = $field + 5
  if rt_guest && *(unsigned char *)(rt_guest - 0x2c1a6) == 1 && port_tick_delay_calls >= 17
    set $logo = 1
  end
end
if !$logo
  printf "TD3_FILE_IRQ_FAIL no logo, log %s\n", amiga_last_log
  quit 1
end
monitor key 44 1
monitor fields 4
monitor key 44 0
set $field = 0
while $field < 500 && *(unsigned int *)&port_menu_last_field == 0 && !amiga_guest_ended
  monitor fields 10
  set $field = $field + 10
end
if amiga_guest_ended || *(unsigned int *)&port_menu_last_field == 0 || *(unsigned char *)(rt_guest - 0x2c1a6) != 4
  printf "TD3_FILE_IRQ_FAIL no select screen, log %s\n", amiga_last_log
  quit 1
end
set $ticks = amiga_file_wait_ticks
set $runs = amiga_file_wait_irq0
if $ticks < 16
  printf "TD3_FILE_IRQ_FAIL the wait ran for only %u CIA ticks\n", $ticks
  quit 1
end
if $runs + 2 < $ticks || $runs > $ticks
  printf "TD3_FILE_IRQ_FAIL during the file wait IRQ0 ran %u of %u CIA ticks\n", $runs, $ticks
  quit 1
end
printf "TD3_FILE_IRQ_OK during the file wait IRQ0 ran %u of %u CIA ticks\n", $runs, $ticks
quit 0
