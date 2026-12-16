# Open work

In phase order ([phases](phases.md); shared `docs/playbooks/new-port-playbook.md`). The three
360 KB floppy images are pinned (`make dos-disks`) and inventoried without running them
(`make inspect`); the game is installed and configured by its own INSTALL.EXE and SETUP.EXE
on the shared reference DOSBox-X (`make dos-install`, `tools/dosref_run.py`) and plays in a
window (`make dos-play`) ([source inventory](source-inventory.md)). The owner decisions are in
[design](design.md).

1. P5, the vertical slice on the A1200 model, has passed gate 5 (`docs/phases.md`). P4 has
   passed: `make m68k-diff` (the lowering) and `make host-run` (`tests/host_run.py`, host
   lockstep from Ultima Underworld: the host image with `port_copy_bypass` 0 against the
   newest host reference of `tools/ref_loop.py --host`, its services, hardware interrupts at
   the poll points, keys, 3DAh, PIT and OPL status replayed, stopping at the first
   difference; question, right and drive pass with RAM, frame, DAC and the machine bytes the
   guest read equal, then its plants caught). `make host-play` runs the image freely through
   the bypass into the drive.
   The A1200 image (`make amiga`: `src/platform/amiga/` from Ultima Underworld, AGA 256
   colours by c2p at each present, IRQ0 asynchronous from a CIA-B timer at the rate the game
   programs, the game's own INT 09h for the keys, port 2's digital joystick as the gameport's
   stick A, the OPL re-hosted on Paula each field by the shared `fm_paula.c` through Ultima
   Underworld's `Audio.cpp`, a key-on's restart started from the CIA tick 5 after its
   key-on's (the shared runtime's `rt_opl_keyon_at`, AmigaXDev 5fb1bb8) so notes keep the
   game's 145.6 Hz grid instead of the field's (beats of 10 or 11 fields, 20 ms of onset
   jitter before, MEASURED), the LED filter off while running) boots on the shared
   `a1200-030` preset into the drive: `make smoke` (`amiga/smoke.gdb`, `tests/amiga_smoke.py`:
   Enter on the game's state byte into the drive, then 30 visits of T_0794A with the CIA rate,
   the asynchronous ticks, the shown frames, the keys and the sound checked (Paula given an
   audible loop in at least 3 of 4 fields since the drive began, every one MEASURED, and
   key-on restarts, at most 1 in 20 of them after their tick: 60 of 60 on it, MEASURED;
   muting every OPL channel caught, restarts at the field again caught); then the display,
   `amiga/display.gdb`: at a later loop head with the display settled, the shown buffer
   decoded as its copper list fetches it (bitplane pointers, BPLCON0, the moduli, the colours
   through BPLCON3's bank and LOCT) equals the guest's mode 13h frame in all 64000 pixels and
   rt_dac in all 256 colours (TD3_DISPLAY_OK); a missing data file, a planted stop, the
   timer's rate ignored, a c2p row overwritten, a palette entry flipped and the dirty rows
   below 160 dropped are caught; then the joystick,
   `amiga/joystick.gdb`: Ctrl-J at the drive's 11th pass turns joystick steering on and
   calibrates from port 2, the steering bits following the stick (as any of 25 fields saw
   them: `drive_input` clears them at 01DEC and sets them at 01E44, so one sample between
   the two read 00 in 4 of 12 runs, MEASURED), a stick left unread caught;
   the production key drain leaves keys to the game's own INT 09h, `RT_KEY_DRAIN_GUARD`);
   `make amiga-play` opens a window. The host IRQ0 monitor the asynchronous delivery relies on
   (design "IRQ0 delivery") runs in `make host-run`: `tests/irq_monitor.py` from Ultima
   Underworld (`tools/memwatch.c` its mask) with the donor's rules (handler accesses inside
   the footprint, the proved stack depth, main accesses meeting a fixed class from a sync row,
   IF clear or a service, buffer races) and one for each runtime row the proof relies on: the
   dead store (each 1B8B5 inside DS:CADD-CAE2, a read of a byte it wrote last while dead
   fails), the `irq-bounds.csv` bounds at handler entry, return and the elements a read takes
   (the script pointers DS:CADD-CAE2 as 91FEh-93FFh or the idle sentinel 0, the translator
   narrowing the not-equal edge of the handler's `or di,di` at 1B883, so its script reads lie
   at DS:91FE-9404), the word table alignment at 1B87F, the `irq-load-bounds.csv` loads (1B896
   1..0Ch, 1B9CB 0Ch..52h) at every execution and the `irq-entry-bounds.csv` SI bounds (1B33E
   even 00h-14h, 1B1C1 00h-15h, owner 2026-12-06) at every entry, each with a plant. The 25
   main-code accesses the host runs found meeting the footprint (the tick count, the key
   bytes, the sound driver's variables) are `annotations/irq-sync.csv` rows the proof lowers
   as sync. The load, entry and sync rows cover only the routes and songs these runs played:
   another route can still stop the monitor by name. The frame cap (design "Frame rate") is in the port: an
   `annotations/hle.csv` hook at the driving pass's wait (07BE3) holds it to 29 ticks while
   `port_frame_cap` is 1 (host lockstep clears it); `make frame-cap` checks every capped pass
   at 29 ticks or more on the host image against an uncapped control. The pre-alpha archive
   (`make package`, `tools/package_release.py` from Ultima Underworld, `release/ReadMe`,
   `VERSION`): the image without symbols and the ReadMe in a drawer under `build/package/`,
   extracted and compared, a planted original refused, then the extracted image's smoke and
   joystick runs. The exit (`make quit` on the reference, MEASURED; `amiga/quit.gdb` in `make
   smoke`): Esc and Y in the drive, then at the select screen, the exit's string by AH=09h
   (`RT_DOS_WRITE_STRING`), INT 10h AH=03h (`RT_VIDEO_CURSOR_READ`), the C run-time's exit
   procedure at 1A9E6 (the sweep's row for the `lcall [di]` at 1936F), AH=4Ch with code 0,
   the program's result 0 to DOS and the chipset's DMA and interrupt enables as at the
   takeover; an answer of N is caught on its field bound. The ReadMe states 2 MB of Fast RAM (owner,
   design "Memory"). The platform's display queue withdraws the queued frame at each present
   (`DisplayQueue::begin`), so presents that come every field and take about a field would
   never show one and starve the guest (MEASURED once, with the shared runtime at f1dcfa5):
   `make smoke` fails when a queued buffer waits more than 4 fields unshown since the drive
   began (1 on a1200-030), a plant dropping 3 of 4 queued buffers caught. The 3DAh status from the
   beam has bit 3 only in a 4-line retrace pulse after the display and bit 0 through the
   vertical blank: the palette load's wait at 0C15:0ADE (six reads of blank without retrace,
   05h 103,055 times on the reference's drive25k, 0Dh 34) found only horizontal blanks under
   bit 3 for the whole vertical blank, 231 fields for a fade-out, now 19 on a1200-030
   (380 ms, scratch fixture) against the reference's 451-461 ms for the same 16 palette
   loads (three fade-outs at fixed 1,800 cycles, probes at 0CCA9 and 0CCD5, MEASURED): a
   load a 50 Hz field or two on the Amiga, two 70 Hz frames on the VGA. The collision shake (0E0A:0EA0) moves the CRTC start
   through 1749:000D (start = y x 80 + x / 4) from a table of (y, x) byte pairs at
   0E0A:0E80, read from the entry DS:9432 - 1 down to entry 0 (DERIVED from the code):
   DS:9432 is armed with 4 (0E0A:0ED7: starts F0h, 50h, 50h, 0, whole rows), 5 (0E0A:3357,
   4499, 45A5: entry 4 adds start 1, 4 pixels left), 10h (0E0A:0E47: entries 15 to 0, up to
   start 282h, 8 rows and 8 pixels, past the 1,536 bytes of VGA memory under the frame, so
   the bottom rows show the frame's top rows) and computed values (096F:0879 and 08D3,
   `bp-12 + 1`, bounds not yet known: a start past the 9 spare rows stops by name). The AGA
   screen shows it by the copper and `BPLCON1` (design "Collision shake"; the shared
   runtime's `RT_CRTC_START_PLATFORM`): every plane fetched one 64-bit word earlier, its
   pointers and delay set from the start at each present, colour 0 past VGA memory's end.
   `make smoke`'s display check decodes the shown buffer's FMODE 3 fetch from its copper list
   and compares the emulator's real video (a one-field profile's screenshot) pixel for pixel,
   unshaken and in the shake run (`amiga/shake.gdb`: the reference route's Up taps until the
   start is nonzero; equal at starts 1 and 50h on a1200-030, MEASURED; plants leaving the
   start unshown and flipping every pen by BPLCON4, which only the real video sees, caught).
   Gate 5 passed on 2026-12-06: `make smoke` on `a1200-030` builds the image from generated code,
   reaches the drive (TD3_SMOKE_OK at the 30th visit of T_0794A), shows the guest's frame on
   the AGA screen pixel for pixel (TD3_DISPLAY_OK), checks the CIA rate and the asynchronous
   ticks, reads the keys and the joystick (TD3_JOY_OK) and quits to the Shell (TD3_QUIT_OK),
   each plant caught. The sound: 60 drive passes take 608 fields silent and 609 with it on
   a1200-030, both at the frame cap (MEASURED, scratch fixture); how close the re-hosted sound
   is to the reference's OPL is the shared re-hoster's own check (AmigaXDev), not yet heard
   against the reference by the owner. Next, after P5 (`docs/phases.md`): whole-game
   lockstep with the bypass validated against the right-answer run, then the speed work.
   The shake costs no conversion and no wait (owner, 2026-12-12: the shake on the Amiga's
   registers only): the start's retrace waits (1749:0085 and 00C0) are skipped by hooks
   (annotations/hle.csv start_wait, start_wait_pel), as the copper takes a start at the next
   vertical blank, and a start write presents at once (`RT_FRAME_CRTC_START`), so the steps of
   the crash's loop of one-tick delays (078C:0120), where nothing else presents, each reach the
   screen; with the waits, frames off the road with the shake stopped for whole windows of 250
   fields (an interrupt over the 4-line retrace pulse missing it), now 100-248 frames in each
   such window against 139-140 on the road before it (a1200-030, MEASURED, scratch fixture). The
   shake check stops a field into those delays (amiga/shake.gdb; the driving loop's head
   does not come during the crash's loop); its plants (the start unshown, the waits run) caught.
   The OPL write (T_1BAC2) reads the status port 6 and 35 times a write as its delays; the
   hooks opl_delay_index and opl_delay_data make each count 1 in the Amiga image (the
   re-hoster takes a write at once): the port reads' functions 34.1% of the time on a1200-fast
   before, 2.3% after (aprof, the same scripted 1500 fields, MEASURED); the smoke counts the
   hooks (TD3_SMOKE_OPL_DELAYS) with a plant.
   The sound is the shared re-hoster and Paula backend (`src/runtime/audio/`, AmigaXDev 194be58;
   `paula_out.c` at delay 1 and steps off, the owner's decisions), with the rhythm-mode drums
   from a kit the build makes from the reference's OPL traces (`make opl-traces`: the title,
   the menus, the drive route; 2133 strikes, 14 sounds, 55,148 bytes). `fm-render` on the
   traces at b69a0f3: the title 1143 restarts before, 1631 after (1622 on time, 0 late, 0
   untimed), loop renders 676 and 3820; the drive route 582 and 1027 (891 on time, 0 late),
   303 and 1150 renders. `make smoke` on `a1200-030`: 20 restarts, 17 on time, 0 late, no
   drum rendered at a strike; the onsets' and the kit's plants caught. The field task's audio
   over 1500 fields at full throttle (beam lines a field; restarts late; frames shown), b3ab791
   against 8b72642 at delay 1: `a1200-030` 2.44 and 2.56, 0 late, 42 frames at both;
   `a1200-fast` 56.0 and 60.8, 47 of 450 and 54 of 494 late, 122 and 123 frames; at delay 0
   `a1200-fast` 56.1 at b3ab791 and 59.2 at 8b72642, 196 of 466 and 224 of 522 late; `a1200-030`
   0 late at both delays (MEASURED). A drum strike the kit lacks (rendered at the strike) comes
   and goes between runs of the same image: 1 in the delay-1 smoke at 55d5c0f, its plants
   included, and in one `a1200-030` measurement run at b3ab791 delay 0, none in the others
   (MEASURED): a strike whose patch writes straddle the field's register copy, an in-between
   state the kit's 8 field phases lack, played with the kit's sound of the same drum (AmigaXDev);
   the smoke allows them and fails on a render at a strike (`fm_drum_renders`, AmigaXDev
   9e626d8: the kit has none of that drum; the kit's plant renders 8). The rhythm-mode drums are on
   (`FM_RHYTHM` 1, AmigaXDev bf41cd6: a build option, default 0; fm-drum-kit refuses 0). At
   bf41cd6 against 9e626d8 (delay 1, matched windows): `a1200-fast` 58.06 and 59.71 lines, 49 of
   483 and 60 of 468 late; `a1200-030` 3.20 and 3.11 against 2.48 and 2.49, 38 restarts each
   (MEASURED, the new image possibly with two tick counters outside the field task; other
   windows unmatched, 34 against 180 restarts; reported to AmigaXDev). AmigaXDev 01dcf2b (a noise patch's loop of several periods, a
   key-on field's level a power mean; the title renders byte-identical there): `a1200-fast` 58.90
   against 58.39 lines, 441 and 481 restarts (MEASURED). The drums were quiet (the owner, the
   same in images on 9e626d8 and now; the drum voice's volume and kit equal in both, MEASURED):
   AmigaXDev renders a rhythm drum at four times its peak through the soft clip (f1ed9a7,
   the owner's choice by ear; afdbe11 and 194be58 the drum code only with FM_RHYTHM), at first doubled (9525cac,
   twice a channel's on the chip; 10.0 dB under the chip before, 4.7 after on the title trace, AmigaXDev), drums only. On
   the `a1200-030` title over 1500 fields the drum voice's mean volume 45.9 against 50.8 (the
   level moved into the sample), the melodic 38.6 at both; `a1200-fast` 61.37 against 57.43
   lines a field, 509 and 501 restarts (MEASURED). The title music's tempo was uneven (the owner): on the
   title (`a1200-030`, 1500 fields) 3166 of 4376 ticks ran at the next CIA tick, not their own,
   because the delay at 16D30 polls INT 1Ah and each poll is a service holding the tick
   (`rt_irq_mask`, 3154 of 3162 posts; production has no poll points), and `paula_out` stamped a
   key-on at the tick its delivery ran in (MEASURED). `po_tick` now takes `rt_irq0_owed()`
   (AmigaXDev 24e7d5e: the deliveries run and posted), so a delivery keeps its own tick's time:
   consecutive key-ons whose beam time between them in ticks differs from their stamps' (a
   measurement build's probe, `-DTD3_TEMPO_PROBE` in Audio.cpp) 68 of 320 against 287 of 320
   with the run count; restarts late since the start 125 against 0 (the owed tick of a long held
   stretch, as in loading, is older than a restart's latency; such a restart starts at its
   window's vertical blank, no later than the run count's, AmigaXDev) (MEASURED). The delay is native
   in the Amiga image (the owner, 2026-12-12; `src/port/port_delay.c`, hle.csv `tick_delay`: a
   wait on the count's word with nothing held, the original's polls in the host image): on the
   title 4326 of 4376 ticks run in their own CIA tick, late 0, off their beat 4 of 261 (6 with
   the run count), 278 delays, each ending at its target (MEASURED); `amiga/delay.gdb` in the
   smoke, its plant caught. With steps on (`-DTD3_PO_STEPS=1`, 8b72642, delay 0) `a1200-030` took 6.60 lines
   against 3.64 at b69a0f3, with 174 restarts against 33 with steps off; 8b72642 at delay 1
   once measured 4.84 with 175 restarts, then 2.56 with 37 (MEASURED): the 1500 fields start
   at a frame count, not at a song's first key-on, so they may cover another part of the music
   (INFERRED, AmigaXDev). Open: the measurement anchored to the first key-on. Open: the 49
   late starts on `a1200-fast` (the field task up to 1,091 lines; the machine already can't
   keep the game time).
2. Separate the simulation from the rendering and draw interpolated frames between world
   steps (design "Frame rate"; shared `playbooks/fixed-time-simulation.md` and
   `simulation-and-presentation.md`): the world at true speed, and frames as fast as the
   machine allows, aiming at 50 a second (a new one every field) on `a1200-030`: an
   aspiration, not a hard target (owner, 2026-12-07). Prioritize smooth motion and presentation
   on machines that can keep up, and the reported crash-to-preview corruption (2g). Slowdown
   on machines that cannot keep up is acceptable (owner, 2026-12-16). The default draws the
   state of each drawn fixed step (2e–f). The work in 2a–c describes the earlier renderer that
   mixes two whole-pass snapshots. In that approach the world step stays the original's: one
   driving pass, 0.2 s of race clock and physics, due every 29 CIA ticks (5.02 a second,
   B6C2 = 29, as the frame cap holds it now), so a tick is the capped port's pass and is
   checked against it; about 10 frames a tick show the world mixed between the last two
   ticks. The pass is mapped (`make pass-map`; source inventory, "The driving pass's calls") and
   priced on `a1200-030` (`make amiga-price`; source inventory, "The driving pass on the
   Amiga"): about 2 fields of work in the pass's 9.94, so whole passes uncapped would run
   about 25 a second and drawn frames alone faster; the other presets and the heaviest
   stretch are left until they decide something (owner, 2026-12-07: no matrix now). `make
   amiga-price` now prices the original's pacing (`make amiga-pass`, the default image is the
   fixed step) and fails there (the same code as 251586f's default image, port_substep 0): a pass with no rows converted
   (rows 106, 6, 0, 5, 5, 11 and 102, 11, 0, 0, 12, 3 over two runs, MEASURED), the passes'
   fields as before (9.93–9.95); when it began is not found (last passed at ecb8634). The
   drawing's calls, inputs and side effects are measured over passes 150–157, 118–129 (the
   red car close ahead), 420–431 (a stretch load), 400–407 and 1050–1057 and with the
   steering held (`make render-seam`; source inventory, "The drawing's seam"): 14,082 input
   bytes and 49 bytes of side effects, which the world alone reads, each
   computed in the rasterization itself, so each comes from the tick's own drawing in its
   place in the pass and a frame between ticks saves and restores them; the drawing left out
   of every other pass leaves the world unchanged once they stand in (`make skip-draw`;
   source inventory, "The drawing left out"). The world reads
   the ticks a pass took (DGROUP:B6C2: the steering at 096F:112A, the race clock at 0E0A:0C3E,
   078C:043A), 29 under the frame cap but more after a long pass (the message box's wait), so
   the scheduler (c) gives the tick its own elapsed ticks. In order:
   a. The drawing's inputs (MEASURED): what the drawing calls read that the world calls
      wrote (memwatch, the host image; the regions in `annotations/render-inputs.csv`, their
      changes over three long routes in its `survey` column, `make input-survey`; source
      inventory, "The drawing's inputs over long routes"; the structures' writers as merged
      spans, scheduler c). Open: 2 of the 61 regions not seen changing on any route (9A39
      and BCD7: the other cars close by, a police stop); the stretch load's regions and
      0E0A:4C5F's first and third
      tables classed discrete, the nearer tick's, until their fields are named (the tables
      change between the stretch loads, word by word, not by the second table's one step,
      and stepping them may show); `tools/host_play.py` holds a key with `key+` and
      releases it with `key-`. The classes: the camera (the player's car on the road, lateral
      offset, heading, pitch), the other cars, the road and scenery position, the
      dashboard's values, the shake. Each continuous (mixed: a position as one fixed-point
      distance along the road through segment crossings and wraps, an angle by the shorter
      arc), discrete (the nearer tick's: gear, clock digits, car images, lights, the CRTC
      start) or derived by the drawing, in its class column.
   b. Frames between ticks (MEASURED on the host image, `make frames`, `tools/frames.py`;
      source inventory, "Frames between ticks"): the view's drawing calls and the frame copy
      run from the harness through AmigaXDev's guest calls (fd494b1; `src/runtime/PORT.md`
      "Guest calls from a port's code"; the 7 rows of `annotations/guest-calls.csv`), each on
      the registers its site had in the nearer tick, its inputs mixed; at alpha 0 and 1 every
      pixel they write equals the ticks' frames and the heads after them equal a control's.
      What a frame needs besides the inputs: the view's own state put back from the nearer
      tick at its start (the scratch but the dashboard's, the side effects and the frame
      buffer, about 46 KB: the objects' projection reads the cars' screen entries the
      drawing before left at linear 4C09Ah, and the view leaves some frame-buffer pixels as
      they were); the dashboard (078C:10B0-193A) and 078C:12F8 left to the ticks, since they
      draw into VRAM only on a change against what they keep, so the screen is their state
      (and the race clock, the world's, already is); after the frames the inputs, the view's
      state and the free stack put back, and the runtime's present state (a present raises a
      poll, which moves the tick). Ticks held across the calls: none of the inputs is in the
      IRQ footprint's reads (`build/gen/irq-footprint.csv`; the sound driver reads its
      instruments at linear 4BB40h-4BE21h and the driving song at 922D6h-930F3h over passes
      400-699, past its loop at 475, below the drawing's lowest input at 4BE4Ch and its
      scratch at 95490h; songs played elsewhere while driving not yet measured), but a held
      tick keeps a sync build in step. Open: the frame copy waits for a retrace by 3DAh in
      every frame (the harness saw reads at every head), a wait the scheduler must not pay
      per frame.
   c. The scheduler (`src/port/port_frames.c`; its hooks in `src/port/port_entry.i`, the 7
      `frame_site_*` rows of `annotations/hle.csv` at the guest calls' sites and the frame
      cap's hook at 07BE3; its tables `build/gen/port_frames.h` from `tools/frame_tables.py`,
      the lists `make frames` reads; on in the Amiga build, off in the host image unless
      `port_frames` is set; its gate `make sched-check`, `tools/sched_check.py`). Now: each
      pass records at every site the registers, the state block and the inputs, and at the
      first the view's carried state; its own frame copy is skipped when a frame should fit
      in the wait (this pass's ticks by DGROUP:00A0 at the copy, plus the last pass's ticks
      before its first site and the last frame's, plus a field, within the cap's 29), and the
      wait then draws frames at alpha = the pass's ticks / 29 while one finishes a field
      before the cap, each ended as the
      game's poll ends a frame (`rt_video_frame`), so frames never lengthen the pass (the
      ticks a pass, B6C2, steer the car): on `a1200-030` 311-314 fields for the smoke's 30 passes,
      309 without the scheduler and 366 when frames could overrun the cap (MEASURED). On the
      host image (`make sched-check`, a host tick of 160,000 instructions so that the cap
      binds as on the Amiga): every frame leaves guest memory but the frame buffer, VRAM, the
      free stack and IRQ0's written footprint as it found it. The lists measured in a few
      windows missed what a scene reaches next (the drawing near the red car at passes
      118-129: wider table slices, 0E0A:4C5F's data at linear 4D170h-4D651h, its effects back
      to 4C5F; a stretch load's layout; tables used further as the scene fills), so the
      structures' writers are listed as spans merged over the windows with gaps up to 100h
      filled, the view's scratch too but never over a listed input or side effect
      (over-including is safe: a byte carried or put back that the view does not need keeps
      its value; every input is written before the view's first call), and the continuous
      regions mixed last. Open: a near car's drawing data are prepared by the world (0E0A:4C5F, structured: mixed word by word they draw garbage),
      so a near car takes the nearer tick's and switches at alpha 1/2 instead of moving; the
      generator's draws in the wait follow the time the wait spins (fewer with frames: another
      random sequence, as on a machine of another speed); the display one tick behind (the
      steering's lag, owner 2026-12-08); about 17 KB of inputs recorded at up to 12 site
      visits a pass (about 400 KB kept for two ticks), 47 KB carried and 33 KB put back a
      frame; the frame copy's wait for a
      retrace by 3DAh in every frame; longer routes for the gate. The plan for the rest:
      between ticks, frames at alpha = (the field
      a frame will be shown in - the tick's) / the tick's fields, clamped to [0, 1]: the
      inputs mixed from tick k-1's toward tick k's written over the guest's and the view's
      state put back from the nearer tick, the view's calls and the copy run (b), the inputs
      and that state put back, then presented. Paced from the last present
      (the next frame starts once the last is queued); the tick runs first when due; a
      frame at alpha 1 forced after 3 ticks without one; interpolation off (each pass
      drawing as now) when frames fall below one a tick over 8 ticks, retried after 64
      ticks, doubling to 1,024. A crash, a police stop, a reset or a scene change takes the
      nearer tick unmixed and starts the history again. Other loops counted in passes
      (the crash, the stop, the finish, the menus) keep the capped pass.
   d. Latency: an input read at tick k shows from the next frame and fully at tick k+1;
      the original's frame comes at the end of a pass that takes the whole 0.2 s on the
      reference machine (24-50 ticks a pass at 1,800 cycles, MEASURED), so no later than
      it. Measured by paired runs from one state with and without a key.
   e. Sub-stepping (design "Frame rate", owner 2026-12-08): the world's update run 5 times a
      pass, each a fifth of it, so frames come from world states 25 a second and are
      interpolated between those. Investigated, nothing built (host image; static reads of
      the generated IR): the world writes about 700 bytes every pass of 8,870 in 485 regions,
      about 15,400 of the pass's 270,000 instructions (MEASURED); the per-pass terms are the
      player's speed 124A:124C (+= 128A, clamped at 0, 096F:1036-10A6), the four 32-bit
      positions 125A-1282 (+= the velocity recomputed from the speed and the heading 1246,
      096F:0364-038E), the steering's (B6C2 + 11h) x 121E x 7, the filter 128C (its error
      halved a pass), the other cars' positions (parallel word arrays 140h apart, A56F/A6AF/
      A7EF, a signed byte added a pass at 0E0A:50BA-50E7, then their proximity and collision
      test at 50EB-5176), the counters and timers counted once a pass (the race clock, the
      record ring at 0AAD:121E, BCED, BC5C, BA5B, the steering's self-centring E2EA), and 17
      world sites reading the generator's state 00D2 without stepping it (DERIVED). So: a
      fifth needs remainders where integer steps do not divide, the counters and random
      decisions gated to one sub-step in five, the collision test on finer steps (it may
      find hits the whole step passes over), the AI block 0E0A:59D3 (6,575 instructions a
      pass) still unread; the same behaviour can only be approximate, checked port against
      port from one generator state with keys by pass (counters equal at every pass, the
      positions within stated tolerances, loads and crashes in the same pass, distance and
      race time over 4,000 passes), with plants for each kind. Probed (`make substep-probe`,
      `tools/substep_probe.py`, a measurement): the game's own pass run 5 times from each
      head of the host image, the continuous fields (speed, heading, target heading, the
      position, the filter, the distance 12A0, the objects' positions) advanced a fifth of
      each run's change and the rest of the state the fifth run's, against the 5 Hz run with
      the generator synced, from pass 400 for 300 passes (MEASURED): straight, the first 6
      passes equal, then x drifting about 2.3 a pass (0.5% of the 445 a pass travelled, 1.5
      passes of travel by pass 690; the speed's error cycling -33, +87, +27 at top speed),
      the counters equal until the record ring parts at pass 623; with right held, x and z
      29 and 17 off after one pass (Euler along the curve: k = 2 gives 18 and 11, the
      (1 - 1/k)/2 of the pass's change in the velocity), the heading 1 to 2 passes of
      steering off, the speed a gear change apart for a few passes, and from pass 465 a
      stretch load in another pass (the race clock counts that pass's longer ticks, 244 more
      at 00A0). So sub-stepping by the game's own update keeps the drive's character but not
      its course: positions drift by passes of travel within a minute or two and the events
      tied to position move with them; k = 2 drifts about as far as k = 5, so the error is the
      scheme's, not the step's. Its restore check (each pass run, put back and run again,
      equal over 300 passes) and plant (x left unscaled: 5,793 against 93 a pass) pass. The
      drift is acceptable (owner, 2026-12-08: what matters is that the game feels like the
      original and does not break, not the course after two minutes). The prediction
      (`make predict-probe`, `tools/predict_probe.py`, a measurement): the original's pass
      kept as the authority, the frames between from 5 sub-steps run from its last head and
      thrown away at the next; over 100 passes from pass 400 (MEASURED) the correction at a
      head is small: straight, x 0.6 on average (0.01 of a sub-step's travel), the speed 1.7
      sub-steps' change; with right held the heading 0.3 of a sub-step's turn (82 at most), x
      and z 0.1 (29 and 17 at most). With right pressed partway through pass 400 on the
      straight, the game turns the car only a pass after it reads the key (the key in pass
      k, the heading from pass k+1, in the authority as in the prediction), so the predicted
      frames turn 1.8 passes after the press and the interpolated ones 2.8, the original's
      own frame at about 2.6: the prediction gains a pass, not more. The authority equals a
      control at every head; the plant (the machine not put back) is caught. Built: the
      sub-stepped world (`src/port/port_substep.c`, the `substep_*` hooks of
      `annotations/hle.csv`, `annotations/substep-state.csv`, `tools/world_trace.py`; on only
      in `make amiga-25`'s image, to try with `TD3_EXE=../build/amiga-25/out/Td3.exe
      amiga/run.sh`). Each run of the driving loop advances the world by f = its ticks
      (B6C2) / 29, the cap's wait held to 6 ticks: the drawn motion takes f of its step at the
      source (the position at 096F:0386, the target heading at 11EB/11F5 with its step read for
      29 ticks at 112A, the heading at 127B/1285, the objects' steps at 0E0A:50BA, remainders
      carried); the rest carried from pass to pass (168 bytes found read before written over
      40 passes straight and with right held, less IRQ0's footprint: the speed, the engine,
      the objects' other state, the counters, the race clock, called once a pass at
      0E0A:7610) is put back at the loop's head unless the runs since the last whole pass
      make up 29 ticks, and the rest is derived every run (the velocity, the camera, the
      objects' drawing data), so each frame shows its own run; the stretch loaded (BCE8,
      BCEA) is kept as written (put back, the next run loaded it again). `make
      substep-check` (`tools/substep_check.py`): over 2,900 game ticks from pass 400 the
      host's 134 (straight) and 172 (right held) runs keep the original's passes (+99 and +92
      against +100 and +92), clock (19.8 and 18.4 s against 20.0 and 19.2), position (311 and
      635 off, under three passes of travel) and heading (325 off with right held, about a
      pass of turn) (MEASURED); the plant (the clock out of the table: +26.8 s) is caught. On
      `a1200-030` the image drives through the smoke's route, 30 runs in 111 fields, 13.5
      frames a second (MEASURED, the early drive). The cap's wait is `make amiga-25
      SUBSTEP_TICKS=<n>` (6 by default; others in `build/amiga-25-<n>`): over 180 runs of the
      same route, 6 ticks gives 16.6 runs a second, uneven (2 to 5 fields a run: 45, 90, 40,
      4), 10 ticks 14.6 (3 or 4 fields: 101, 75, 3) and 12 ticks 12.1, nearly even (4 fields
      158, 5 fields 21) (MEASURED); a run takes about 3.4 fields of work, so a cap below that
      only makes the runs uneven. The owner's drive (2026-12-09): 10 ticks is the best so
      far. Open: a wait on fields instead of ticks (4 fields exactly is 11.65 ticks); the
      faster frame (towards 2 fields a run); state the traces did not reach (other routes,
      the crash, the police, the finish, the menus' loops); steering input read each run (the
      target's step is taken f, but the game turns a pass after it reads the key).
   f. Fixed-step fidelity beyond the tested routes. The fixed step is the default, with
      the game's world run in tenths of a pass and the drawing left out while steps are
      owed ([source inventory](source-inventory.md), "The fixed step"). Left:
      - Sample terrain for a whole pass that goes by without a draw. The steering now
        holds the material for a whole pass and passes both held-turn routes within their
        existing tolerances ([source inventory](source-inventory.md), "The fixed step").
        On a long run without a draw it still takes the latest surface the game found.
        The background resets BA39 and BA4F at 0E0A:367A–367E. The road's triangle traversal
        selects the surface and vertex indices at 397B, then 76F4 calls 6320 to compute
        BC90 and BC91. A probe that omitted rasterization and the unrelated object
        passes reproduced these fields on 160 passes each of the held-right route and
        the climb (MEASURED). Even with that work omitted and only the heading projected
        by 384B, refreshing the surface on undrawn pass boundaries reduced the drawn
        steps from 168 to 153 across 2,900 host ticks, with the pass's surface held in
        both runs (MEASURED). The bounds and sparse-heading probe reproduced the
        full renderer's terrain values on 265 wholly undrawn passes across four
        routes. A sparse contact probe also matched the contact records, sound and
        polygon, point and gameplay changes on those poses. Omitting a qualifying
        record dropped the held-left contact effects. The follow-up preserves the
        original projection and sort on rebuilds, and compacts the terrain traversal
        in the original order. Both changes passed on 265 matched poses and their
        omission plants were caught. On `a1200-030` the complete in-game probe
        added 6.64 ms on an ordinary sample and 29.31 ms when the fixture forced a
        rebuild on the same pose. The scripted straight and held-left drive never
        went a whole pass without drawing on that preset. On `a1200-fast` the
        probe reached 28 samples and eight rebuilds over the same scripted inputs.
        Compact traversal and a native sort saved up to 11.81 ms in matched forced
        rebuilds on `a1200-030` and 42.79 ms at a natural missed-draw rebuild on
        `a1200-fast`. The latter still adds 86.42 ms against using the cached
        terrain. The display check passed after a natural rebuild. The race clock
        advanced 7.0 seconds in 9.0 emulated seconds in both the rebuild and cached
        runs. A depth-only projection and a direct key writer passed the same host
        routes and reduced the matched natural rebuild from 91.95 to 87.67 ms on
        `a1200-fast`. The race clock again advanced 7.0 seconds in 9.0 emulated
        seconds in both rebuild arms and the cached control. The rebuild still
        adds 69.25 ms against cached terrain ([source inventory](source-inventory.md),
        "The fixed step"). Further work on the missed-draw query is deferred. Combining the
        bounds and key scans and replacing the companion pointer initialization are candidates
        for the next measurement when this path is revisited.
      - Keep the nearby polygon records available to the world readers if their writes
        are deferred. The record indexes and the first polygon's vertex also feed the
        world ([source inventory](source-inventory.md), "The fixed step"). Restricting
        the entire 0E0A:4C5F call to drawn steps and steps completing a pass stalled the
        start under held throttle and capped the speed at 227,760 against 284,010
        (MEASURED). A probe skipping only polygon writes reached seven builds on
        undrawn steps of the climb, with no change in its reads or pixels. Exercise
        the world readers at 5D3D and 5E98 on a natural route and price that narrower
        deferral before changing the update. The 285 DOS trace coverage maps have
        zero visits to either reader. A route reaching object types 0Fh or 10h
        would exercise their setup at 73FD and 73EC.
      - Reproduce the owner's idle shake and joystick wheel jumps, and check state
        carried on a jump, police stop or finish. The random generator DS:00D2
        advances in the cap wait and follows its timing, which differs with the
        draw schedule.
   The gates, each with a plant: ticks unchanged (host lockstep with n frames drawn a tick
   at fixed alphas 0, 1/n, ..., RAM equal at every pass head; plant: a mixed input not put
   back); the inputs complete (on every tick of the route the frame at alpha 0 is tick
   k-1's own frame pixel for pixel and at alpha 1 tick k's; plant: one input left out of
   the mix); frames write only the frame buffer, VRAM and the declared drawing scratch
   (memwatch; plant: a world write left in a frame); true speed on the Amiga (in 120 s of
   emulated time 602 ticks, plus or minus 1, and the race clock at 2:00, frames dropped
   before ticks; `make two-minutes` on the frames build); smooth (while moving, the
   camera's distance along the road grows every frame, no step back at a tick or a
   segment crossing); the frame rate (frames shown a second on each preset over one
   route, against 50 on `a1200-030`, reported, not a pass condition; the display check at a frame between ticks); the owner's drive.
   On the default fixed step with extra emulated CPU headroom, some PAL fields still
   repeated the previous frame even when the draw rate reached about 50 a second.
   Trace when the buffers are queued relative to vertical blank and check camera motion
   across bends and segment boundaries ([source inventory](source-inventory.md), "The fixed step").
   g. The main select screen after a game that ended in a crash (the owner's drive,
      2026-12-15): the preview shows a corrupted image of the broken windshield instead of
      the rotating car. Not yet reproduced. Check the original on the reference (a game ended
      in a crash, then the select screen) against the fixed step on the host: the crash's
      windshield drawing state (or the frame sites' flags) carried out of the driving loop
      into the preview's 3D drawing, as with the preview without the car fixed in 2f. A route
      into a crash that ends the game, the preview's frame compared; plant: that state left set.

   h. Other objects out of place (the owner's drives, 2026-12-15): at least one car flying
      and a train's locomotive off its tracks. Not yet reproduced; it may be the original's own.
      Suspect first the fixed step: the other objects' heights or track positions stepped a
      tenth of a pass, or kept once a pass, as annotations/substep-state.csv has them. Check a
      route past traffic and the train against the original on the host (make substep-check's
      way: the objects' positions and heights over the same game time, within a pass's
      change), and the original alone on the reference for the same sight; plant: one of those
      objects' fields left out of the carried state.

3. The speed work, biggest win first: towards the drawing and the present within a field on
   `a1200-030`, each change under item 2's gates. The basis (MEASURED, 2026-12-12): two aprof
   profiles of the owner's drive, 500 fields each, `a1200-030` with `--uae_mmu_model=0` (aprof
   refuses an MMU model); the first on the road: 79 frames drawn (0E0A:76D4, TD3.EXE 15774) in
   500 fields, 7.9 a second; the world's 503 steps (TD3.EXE 1568B) about 22% of the time
   without the calls made only on drawn steps, the rest about 76% on the drawn frames, 4.8
   fields a frame; the second with a crash (the crash's 40 one-tick delays at 078C:0124, the
   original's pause, 19%). Shares below are of all the time in the first; savings are
   INFERRED. Each step is measured before and after on a matched workload, `make speed-profile`
   (tools/speed_profile.py, amiga/speed.gdb: fixed keys, the throttle held, 450 fields of driving
   profiled on `a1200-030` with the MMU off), on both images, not the owner's drives; the same
   image draws 72 and 75 frames in two runs (MEASURED), so each side is run twice. A native routine goes through the replacement table with its oracle,
   in native 68k code (the rules), with a smoke check and its plant.
   Done: the frame routine's retrace wait (0C15:17CB polling 3DAh bit 3 once a drawn frame, 7.0%)
   skipped (hle.csv frame_wait): on the scripted drive 72 frames drawn in 450 fields against
   66, 58,286 status reads gone (MEASURED, aprof, a1200-030 without the MMU).
   Done: the present once a frame: each drawn step's head (port_substep.c) and each tick delay
   (port_delay.c) end a frame for the runtime (rt_video_frame), so the dashboard's redraws and
   the world's writes are presented with the next frame, not converted on their own; on the
   scripted drive 81 frames in both runs against 72 and 75, presents 151 to 82 (MEASURED).
   The shake check holds the presents to the frames (`frameend` plant) and waits for the
   crash's loop.
   Done: the depth sort (0E0A:7A05, hle.csv depth_sort) native in 68k: on the scripted drive 86
   frames in both runs against 81 (MEASURED); `make native-check` (tools/native_check.py) runs
   every call on the host drive the original's way, then the native's from the same state, and
   needs them equal in the registers and guest RAM (814 calls, both exits; its plant caught).
   Done: the fixed step's bookkeeping: the objects' hook (12,177 calls on the scripted drive) in
   68k in port_entry.i, without save_regs and the C dispatch (divs as part() divides, the
   remainders in port_rem_obj), and the once-a-pass spans found once and copied a move each
   (save_once, put_back_once); their own time from 4.2% to under 2.9% and 91 frames in both runs
   against 86 (MEASURED, `make speed-profile`, which now lists own shares).
   Done: the projection (0E0A:384B, hle.csv projection) native in 68k: its own time 6.9% to
   2.9% and 94 and 97 frames against 91 (MEASURED); `make native-check` 466 calls equal, its
   plant caught.
   Done: the span fill (0E0A:40D3, hle.csv span_fill) native in 68k: 103 frames in both runs
   against 94 for the same image with it off (the `span` plant's build; MEASURED, `make
   speed-profile`); a call now 0.68 of the original's time. Its cycles: 29% the call's entry
   (the checks, the screen's edges read from the code, cold in the 68030's cache), 49% the rows'
   clipping, pointers and pattern, 11% the stores (calls are short: 3.8 rows of about 26 bytes),
   10% the parts and exit (MEASURED, aprof by instruction). The screen's edges are immediates the
   game writes into its own code (2000h wide in the drive's view). The OR fill's calls (694 of
   131,391 on the host drive) are declined before any store and run the original. `make
   native-check` 131,391 calls equal, its plant caught; one path, a part ending above the top
   (0E0A:41A8), never ran on the drive. A C version was slower than the translation (85 frames:
   610 instructions a call against the original's 440, and the hook's register save).
   The shake check arms a soft crash (the countdown DS:9432 below 2 at its loop's first delay)
   with 10h, the crash's own value: which crash kind a drive meets moves with where the ticks
   fall (8 crashes of countdown 0 in a row in a third of the runs, MEASURED); its presents bound
   is a fiftieth and 40.
   Done: the near pair search inside the collision pass (0E0A:5A2D, hle.csv pair_search) native
   in 68k: the pass from 3.90% of the time to 1.98% (the native 1.01% over 9,758 calls) and 104
   and 105 frames against 103 and 103 for the image before it (MEASURED, `make speed-profile`);
   `make native-check` 471 calls of the pass equal, its plant caught. The range sits inside the
   pass's loop, so with the native off the hook is entered at each step of the original's loop
   (191,700 entries; the `pair` plant's build draws 96 and 97 frames, more than its 0.8% share
   of the time would explain, cause not traced: no claim rests on it).
   g. The world's own costs left (MEASURED on the scripted drive after the pair search):
      0E0A:4F9A (TD3.EXE 1303A) 2.6% own, 10.5% with its calls, once a step: the objects'
      update, long and branchy over a dozen tables, its time spread through it. 0E0A:7552
      (TD3.EXE 155F2, the point rotation) 2.7% own over 59,947 calls: a 68k native was tried
      and left out (equal to the original in 71,297 calls of `make native-check`): its own time
      2.28% against the original's 2.68%, plus 0.71% for the hook's entry and the original's
      POP DX, RET, so 104 and 105 frames against 105 and 102 (MEASURED); its cycles spread over
      about 45 instructions, the four multiplies 13%, the rest the same loads, branches and
      stack store the translation already makes one to one. Neither is a native candidate
      until the translation's own costs (i) are lower.
   h. The sound, about 7%: `fm_field` 3.1%, `channel_levels` 1.1%, the music driver 2.4% and its
      OPL writes 1%: measurements to AmigaXDev (shared code).
   Done: the present from the view (AmigaXDev 46c76ef: RT_PRESENT_PATCH with
   RT_PRESENT_PATCH_COMPARE and RT_CRTC_START_PLATFORM), the marked groups compared with a
   shadow in guest order (no byte swap, no frame copy) and the changed ones converted from guest
   memory by AmigaXDev's Kalms kernel for a reversed source (src/platform/amiga/DisplayC2P.s):
   presenting and converting 13.35% and 12.91% of the time against 14.68% and 14.57%
   (`present` 4.67% and 4.57% against 5.22%, the conversion 8.22% and 7.99% against 9.03% and
   8.95%), 106 and 104 frames against 106 and 105, no gain in frames on this drive (MEASURED).
   Without the compare the conversion grew to 11.01% over 12,784 rectangles (TD3 rewrites the
   dashboard's rows with the same pixels every frame). host_play's view decode equals guest
   VRAM in all 103,054 presented rows and its frame equals VGA memory at the end; the smoke's
   display checks pass with the DAC step 46c76ef added to the patch present. The compare's cost
   is its reads of unchanged groups: narrower marks from the stores would help more (port side).
   i. The translation's own overhead in the drawing, about 9%: the object loop's own
      instructions (0E0A:313D and 0E0A:397B, TD3.EXE 111DD and 11A1B) 7.6%, `rt_vram_mark` 1.3%:
      to AmigaXDev with the profile. Done there: translator 693dde0's BP constant reads (after
      `mov bp,imm16` the compares at 0E0A:39B4-39CB take the immediate, 32 fewer 68k
      instructions); 397B's own time 6.75% and 6.76% against 6.87% and 6.80%, 107 and 109
      frames against 105 and 108, within the runs' spread (MEASURED). Left there: `sub reg,bp`
      after `mov bp,[mem]` (39DA) and SI/DI arithmetic on address registers.
   If a-e deliver, a drawn frame costs about 3.3 fields: about 11-12 frames a second on the same
   drive (INFERRED).

4. The sound effects from Amiga Test Drive II (design "Sound", owner 2026-12-12), with TD3's FM
   effects kept as a choice. The donor is the owner's Amiga release, its archives pinned in
   `manifest/donor-sound.sha256` (the WHDLoad installs of the Test Drive II project there).
   No code comparison helps (MEASURED): DOS Test Drive II (Distinctive Software; CGA, EGA and
   Tandy only, no Ad Lib) shares with `TD3.EXE` only the Microsoft C runtime (TD3 image
   19100-1AA00), 37 12-byte runs with TD3's sound segment 1AA1; DOS 4D Sports Driving's Ad Lib
   driver `AD15.DRV` 1 of 2,753 8-byte runs. So TD3's effects map to the donor's by what they are
   (the map: source inventory, "The sound effects"):
   The helper `Td3InstallTD2` copies the seven files into the game's `TD2` drawer, and the
   option `TD2` (Shell argument or tooltype) plays them through `td2_paula.c` in place of those
   effects' FM channels (`make smoke`'s TD2 run and its plant). Left:
   a. `release/Install` for Installer 43 as Secret Weapons of the Luftwaffe's: the game's
      drawer, the installed DOS game's files, the sound choice (the game's Ad Lib effects or
      Test Drive II's), the Amiga Test Drive II drawer asked for by name with the DOS version
      refused by the helper, the icon with the `TD2` tooltype; the package members; a gate
      running the real Installer under FS-UAE with scripted answers and its plants.
   b. Tuning by ear: the engine's pitch, Test Drive II's period 2398600 / revs with the revs
      9 x DS:1298 as TD3's tachometer reads it (MEASURED on the host: 125, 222, 305, 500 and 772
      read 1,000, 2,000, 3,000, 4,000 and 7,000 RPM). Every sample plays at full volume, the engine on voice 3 whenever a
      channel plays it and the others on voices 2-0, the music making room (owner, 2026-12-14).
      0Ah and 0Ch, a traffic sign's hit, play shortcrash and 6, driving into water, crash (owner,
      2026-12-15); 0Bh and the unnamed
      effects stay FM.
