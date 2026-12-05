# Open work

In phase order ([phases](phases.md); shared `docs/playbooks/new-port-playbook.md`). The three
360 KB floppy images are pinned (`make dos-disks`) and inventoried without running them
(`make inspect`); the game is installed and configured by its own INSTALL.EXE and SETUP.EXE
on the shared reference DOSBox-X (`make dos-install`, `tools/dosref_run.py`) and plays in a
window (`make dos-play`) ([source inventory](source-inventory.md)). The owner decisions are in
[design](design.md).

1. Copy protection: the evidence for the bypass (a code wheel; a wrong answer allows two
   minutes of driving; the owner's decision is a complete bypass, design "Copy
   protection"). Traced so far (source inventory, "Copy protection"): the question, the
   comparison, the flag DS:0088 and its 12 direct accesses, and the read watch on four routes
   (no indirect reads, no checksum, including a car change and the course selection).
   Still open: confirm the INFERRED names (lives, totals, legs, opponent) by trace; run the
   read watch on routes through the third car, the play-disk drive selection and a finished
   leg and course (the last needs a route that steers along the road: keys chosen pass by
   pass from snapshots of repeated deterministic runs). The reference route answers right
   (`tools/code_wheel.py` derives the answer each run). The bypass then sets DS:0088 from
   start-up and removes the clear at 055B4, so every reader takes the right-answer path.
   Acceptance for the bypass, in the port: no question shown, and the port matches the
   reference's right-answer run, including drives past two race-clock minutes and a whole
   course.
2. P2, the static and live map: the gate 2 exit in `docs/phases.md`.
   Started: the translator (AmigaXDev 97d0404) and the runtime (fe33197) are vendored
   (`make vendor-check`); the image model `tools/td3_model.py` (the unpacked image, 35 code
   segments from the static descent, the trace corpus), `port/` (8086, no overlays, async
   interrupts, no drivers, no EMS; load segment 105Bh; vectors 00h, 08h, 09h and 24h; the BIOS
   INT 08h at FFEA5h) and the first annotations (`modules.csv`, `entries.csv`,
   `irq-handlers.csv`, `indirect.csv` for the IRQ0 handler's BIOS chain, `irq-ports.csv`) are
   in. `python3 -m translator.gen` descends the whole program (the C run-time exit's indirect
   call at 1920D stops flow, its target 192D6 in `noreturn.csv`) and stops in the IRQ0
   footprint proof inside the sound driver's tick (1AA1:03DA, called by the handler). Its
   hooks and dispatches are followed (`irq-hooks.csv`: the two tick hooks, the five Ad Lib
   device hooks at 9 sites, the constant hook 0C8C8h, the event and command tables with all
   their constant entries as switch targets; `indirect.csv` their targets; `irq-ports.csv`
   the OPL; `irq-bounds.csv` the sound driver's tables DS:C5FC and C6FC, the note-table
   pointers C8CA/C8CC and the script pointers CADD-CAE2; `irq-load-bounds.csv` the script
   command word at 1B896 and command 11's operand at 1B9CB; `irq-dead-stores.csv` the
   command loop's store of the interrupted DI at 1B8B5 into channel 0's slot DS:CADD; source
   inventory "Pacing"). The errors left wait for two translator items AmigaXDev has next:
   reads indexed by the channel bytes DS:CAEF-CAF1 (FFh or a voice number: an "except FFh"
   bound form) at 1B1C2, 1B200, 1B312, 1B35F, 1B367 and 1B37E, and 12 main-code accesses
   (1A553, 1A5F3, 1A9AE) against handler-written spans that wrap the segment (widening at
   the loop heads 1B37E and 1BAC2). `src/port/` is in, every value measured on
   the reference (`make port-check`, `make dos-probe`): the PSP and MCBs as LOADFIX leaves
   them, 113 vectors, the BDA, the SDA, the drive answers, the attribute palette, the PIC
   mask; every runtime module compiles against it, and the runtime's own EXEC
   (`RT_EXEC_EXEPACK`, `tools/exepack_dump.c` on the host) unpacks TD3.EXE into the entry
   snapshot's image and stub copy byte for byte and enters with its registers (the stub's
   18 bytes of interrupt frames below its stack are not reproduced: masked in lockstep). It
   sets `RT_PIT_UNLATCHED` (the seed mix at 0C850 reads 40h and 42h without a latch; the
   platform answers channel 2's frozen 0529h) and one name AmigaXDev is adding,
   `RT_PSP_HANDLER_SEG` (the PSP's INT 23h/24h segment, COMMAND.COM's 0701h, not the parent
   LOADFIX's 0814h: the 4 PSP bytes `make port-check` holds pending).
   Next: those reads bounded and `RT_PSP_HANDLER_SEG` synced; then generation's next
   stops. The host IRQ0 monitor, with the host build, must carry a rule for each runtime
   row the proof relies on: the dead store's span (a read of DS:CADD-CAE2 bytes the store at
   1B8B5 last wrote fails) and the load bounds AmigaXDev is adding (`irq-load-bounds.csv`:
   the script command word at 1B896 in 1..12, command 11's operand at 1B9CB in 0Ch..52h),
   the walk that measured them covering only the songs these routes played.
   Acceptance: the module mechanism, entry points, indirect targets,
   interrupts, ports, video use and driver interface are mapped (the code writes are
   classified, source inventory "Writes to code segments": a data ring, 24 patched
   immediates in executed code, a saved vector; sent to AmigaXDev); static map and traces
   agree, no executed byte is unclassified, and the sync set is frozen with its
   fingerprint.
3. After the port is done: separate the simulation from the rendering (design "Frame
   rate"): a fixed-rate simulation step, rendering as fast as the machine allows,
   interpolated between world steps. Planned with its validation once the port plays.
