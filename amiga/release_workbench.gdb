# Adapted from Comanche amiga/workbench.gdb at 52b582b (manifest/references.tsv).
# Start the installed project icon and require the Workbench message before
# exercising the existing driving and Test Drive II sample checks.
tbreak amiga_guest_open
continue
if amiga_wb_startup == 0 || amiga_wb_startup->sm_NumArgs < 2
  printf "TD3_WORKBENCH_FAIL no Workbench project argument\n"
  quit 1
end
printf "TD3_WORKBENCH_PROJECT\n"
source td2.gdb
