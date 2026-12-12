# The scripted drive for the speed work (make speed-profile, tools/speed_profile.py; open work 3):
# into the drive (drive.gdb), the gearbox prompt answered as the host route does ('a' three
# times), the throttle held; 100 fields on, the next 450 profiled by aprof (the crash comes at
# about 600 fields of throttle on a1200-030, MEASURED 2026-12-12: the window is driving only;
# the world runs at true speed, so the window is the same drive on every image). Run on
# a1200-030 with the MMU off (aprof refuses an MMU model). The profile goes to
# ../tmp/work/speed.txt (from amiga/, gdb's directory); the delays' count before and after
# shows no crash fell in the window.
source drive.gdb
monitor fields 100
monitor key 20 1
monitor fields 4
monitor key 20 0
monitor fields 15
monitor key 20 1
monitor fields 4
monitor key 20 0
monitor fields 15
monitor key 20 1
monitor fields 4
monitor key 20 0
monitor fields 20
monitor key 4c 1
monitor fields 100
printf "TD3_SPEED_OFF %x\n", &po_tick
printf "TD3_SPEED_BEFORE delays %u\n", *(unsigned int *)&port_tick_delay_calls
monitor aprof start
monitor fields 450
monitor aprof stop ../tmp/work/speed.txt
printf "TD3_SPEED_AFTER delays %u\n", *(unsigned int *)&port_tick_delay_calls
printf "TD3_SPEED_DONE\n"
quit 0
