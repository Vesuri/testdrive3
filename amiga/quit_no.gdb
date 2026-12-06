# The quit fixture's plant (tests/amiga_smoke.py): N at the select screen's prompt, so the
# game stays and amiga/quit.gdb must fail on its field bound.
set $quit_last = 0x36
source quit.gdb
