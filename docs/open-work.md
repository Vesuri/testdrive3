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
   (no indirect reads, no checksum, including a car change and the course selection), and
   `make read-watch` checks it on the third car and the play-disk drive selection.
   Still open: confirm the INFERRED names (lives, totals, legs, opponent) by trace; run the
   read watch on a route through a finished leg and course (it needs a route that steers
   along the road: keys chosen pass by pass from snapshots of repeated deterministic runs). The reference route answers right
   (`tools/code_wheel.py` derives the answer each run). The bypass then sets DS:0088 from
   start-up and removes the clear at 055B4, so every reader takes the right-answer path.
   Acceptance for the bypass, in the port: no question shown, and the port matches the
   reference's right-answer run, including drives past two race-clock minutes and a whole
   course.
2. P2, the static and live map: the gate 2 exit in `docs/phases.md`.
   Started: the translator (AmigaXDev d1f4f98) and the runtime (b70dc6e) are vendored
   (`make vendor-check`); the image model `tools/td3_model.py` (the unpacked image, 35 code
   segments from the static descent, the trace corpus), `port/` (8086, no overlays, async
   interrupts, no drivers, no EMS; load segment 105Bh; vectors 00h, 08h, 09h and 24h; the BIOS
   INT 08h at FFEA5h) and the first annotations (`modules.csv`, `entries.csv`,
   `irq-handlers.csv`, `indirect.csv` for the IRQ0 handler's BIOS chain, `irq-ports.csv`) are
   in. `make gen` (`python3 -m translator.gen`) passes: it descends the whole program (the C run-time exit's indirect
   call at 1920D stops flow, its target 192D6 in `noreturn.csv`), every one of the 26,041 executed
   instruction starts translated (`make indirect-sweep`: the 16 graphics-library per-mode tables and 2
   C switches derived, the set-mode routine's and the key dispatch's tables by hand; the packed file's
   EXEPACK prologue, which the runtime's EXEC replaces, left out by the model), the audit at
   `tests/audit.csv` (9 dispatcher exits, 38 guards, the flag events of two whole-FLAGS readers), and the IRQ0
   footprint proof of the sound driver's tick (1AA1:03DA, called by the handler). Its
   hooks and dispatches are followed (`irq-hooks.csv`: the two tick hooks, the five Ad Lib
   device hooks at 9 sites, the constant hook 0C8C8h, the event and command tables with all
   their constant entries as switch targets; `indirect.csv` their targets; `irq-ports.csv`
   the OPL; `irq-bounds.csv` the sound driver's tables DS:C5FC and C6FC, the note-table
   pointers C8CA/C8CC and the script pointers CADD-CAE2; `irq-load-bounds.csv` the script
   command word at 1B896 and command 11's operand at 1B9CB; `irq-dead-stores.csv` the
   command loop's store of the interrupted DI at 1B8B5 into channel 0's slot DS:CADD; source
   inventory "Pacing"; its readers include the drum-table read 1B200, so a stale
   read there fails in the host monitor; `irq-entry-bounds.csv` SI at 1B33E and 1B1C1). Without the entry bounds the proof stops at 6 reads of the dead-store span through SI at 1B1C2, 1B35F, 1B367 and 1B37E (DS:C98D+SI and C98E+SI, a byte pair per voice; planted: SI 0000-FFFF at 1B33E brings them back, and a site inside an instruction, 1B1C3, stops the build). Where the driver sets SI itself it is twice a voice of at most 0Ah (1B421, 1B20F, 1B728, 1B826, 1B917, 1B9D3; DERIVED), never past C9A2; six hook sites (1AA44, 1AB3E, 1ADD1, 1AEF7, 1AF45, 1AFC3) pass their caller's SI (1AA44, also listed before, sets SI from a BX of at most 0Fh). Measured with a read watch on DS:C78D-D38C on the third-car and play-disk routes, the four reads land only on C98D-C9A2 (MEASURED: SI even at 1B33E, 1B35F and 1B367 reading only C98D+even and C98E+even; odd at 1B1C1 too, 1B1C2 reading C98E, C990, C992 and C998, since 1B215/1B21E and 1B26D/1B271 call it again after `inc si`). One path reaches them with SI from FE00h (DERIVED, never observed): the fade-end stop at 1AA1A returns BX=FFFF, 1AE23 processes an event in the same tick without testing [C7F6], 1AE3F keeps BH=FFh and 1AE61 passes SI to the hooks. The owner's decision (design "IRQ0 delivery"): an entry bound on SI at 1B33E (even, 00h-14h) and 1B1C1 (00h-15h) with a host monitor rule, in, each cutting the FE00h path (a runtime row each). The load bounds of 1B200 (the drum-table byte, 06h-0Ah) and 1B9F8 (command 12's channel byte) are in, and with them 1B312 no longer reads the span (dropped from the dead store's readers). `src/port/` is in, every value measured on
   the reference (`make port-check`, `make dos-probe`): the PSP and MCBs as LOADFIX leaves
   them, 113 vectors, the BDA, the SDA, the drive answers, the attribute palette, the PIC
   mask; every runtime module compiles against it, and the runtime's own EXEC
   (`RT_EXEC_EXEPACK`, `tools/exepack_dump.c` on the host) unpacks TD3.EXE into the entry
   snapshot's image and stub copy byte for byte and enters with its registers (the stub's
   18 bytes of interrupt frames below its stack are not reproduced: masked in lockstep). Its
   PSP matches too, with `RT_PSP_HANDLER_SEG` (INT 23h/24h at COMMAND.COM's 0701h, not the
   parent LOADFIX's 0814h), and it sets `RT_PIT_UNLATCHED` (the seed mix at 0C850 reads 40h
   and 42h without a latch; the platform answers channel 2's frozen 0529h).
   Next: the rest of gate 2 (the static map check, the code writes' per-path checks, `disasm/symbols.csv` and `docs/external-surface.md`, the sync set frozen). The host IRQ0 monitor, with the
   host build, must carry a rule for each runtime row the proof relies on: the dead store's
   span (a read of DS:CADD-CAE2 bytes the store at 1B8B5 last wrote fails), the bounds of
   `irq-bounds.csv` at handler entry and return, and the load bounds of
   `irq-load-bounds.csv` (the script command word at 1B896 in 1..12, command 11's operand
   at 1B9CB in 0Ch..52h) at every execution, the SI entry bounds at 1B33E (even, 00h-14h) and 1B1C1 (00h-15h) at every entry, the walk that measured them covering only the
   songs these routes played.
   Acceptance: the module mechanism, entry points, indirect targets,
   interrupts, ports, video use and driver interface are mapped (the code writes are
   classified, source inventory "Writes to code segments": a data ring, 24 patched
   immediates in executed code, a saved vector; sent to AmigaXDev); static map and traces
   agree, no executed byte is unclassified, and the sync set is frozen with its
   fingerprint.
3. After the port is done: separate the simulation from the rendering (design "Frame
   rate"): a fixed-rate simulation step, rendering as fast as the machine allows,
   interpolated between world steps. Planned with its validation once the port plays.
