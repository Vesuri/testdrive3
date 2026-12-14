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
   aspiration, not a hard target (owner, 2026-12-07). The world step stays the original's: one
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
   f. The fixed step (the owner's question, 2026-12-09): the world alone stepped a tenth of a
      pass, as many steps a frame as fields the last frame took, and the frame drawn once. In
      order: (1) the world without the drawing, (2) the generated world's calls run N times a
      frame at f = 1/10 through the substep hooks, the keys read each step, (3) native code
      only where a profile shows the cost. (1), measured on the host (`make world-alone`,
      `tools/world_alone.py`; source inventory, "The world alone"): the world's calls cost
      12,700-19,600 guest instructions a pass of the 121,000-465,000 at the main level
      (pass maps of 150, 400, 1050, 118 near the red car, 420 a stretch load, 380 left and
      460 right; 63,000 in a stretch load's pass, 427,000 in the message box's, which waits;
      DERIVED from `make pass-map`'s counts), 5-8%. The drawing left out of 2 passes in 3
      leaves every head equal with its effects synced (left, right; the plant caught); left
      unsynced, as between frames, the player's state stays equal straight (60 passes, and
      225 with 9 in 10 left out) and with left pressed and released (60), but where the
      surface under the car changes (BA4F 0Fh to 10h, BC90, from the background's search
      0E0A:367A and 397B) the world takes the last drawn value: with left held the speed
      runs 960 ahead the next pass (2 in 3 left out) and the runs part from pass 423; with 9
      in 10 left out the error grows each pass to the next drawn one (MEASURED). So the world
      runs alone, and what lies under the car comes up to a frame late (INFERRED: a frame is
      up to a third of a pass at 10 ticks). Open: the surface search taken out of the
      background (a world call finding what 397B finds, or the lag accepted after a drive);
      the projection's span from 6610, read by 0E0A:13F9D in the same pass, unsynced it
      differs at every head but reached nothing measured; the message box's pass (its wait
      on the BIOS ticks) parts the runs by time, as in `make skip-draw`.
      (2), the fixed step (`src/port/port_substep.c`, port_substep 2; the default image since the
      owner's decision of 2026-12-09, `make amiga`, `amiga/out/Td3.exe`; `make amiga-fixed
      FIXED_TICKS=<n>` another frame's least ticks, 0 by default as the image's): each run of
      the loop a tenth of a pass (the substep hooks at f = 1/10, the once-a-pass changes kept
      every tenth step, or after a run of 146 ticks (1 s) or more, whose time is not owed: kept
      every step, the message box's trigger came back and every run waited 248 ticks), the
      game time owed in tenths of a tick, the drawing left out (the frame_site hooks skip
      their calls) while another step is owed, the drawn run waiting for the frame's ticks
      since its first step, the cap below 5 ending the original's wait. On `a1200-030` over
      800 runs of the smoke's route: 50.3 steps a second; FIXED_TICKS 10, 14.3 frames a
      second (3 fields 116, 4 fields 108, 5 fields 2; 3 or 4 steps a frame), 6, 16.5 (2 to 5
      fields) (MEASURED). `make substep-check` (`--mode fixed`) on the host: straight, passes
      +100 and the clock +20.0 s as the original's, the position 132 off (a pass's travel
      445); the plant caught; with right held passes +92 and the clock 18.4 s as the
      sub-stepped world's, but the position 1343 off and the heading 948 off, over the
      check's three passes (811) and two passes of turn (669) (MEASURED). The probe at 10
      sub-steps a pass, every one drawn (`make substep-probe`'s tool, --k 10, the generator
      synced) parts by 170 in position and 523 in heading over those 92 passes, k = 2 by 235
      and 561, so the finer step alone does not make the fixed step's drift; what lies under
      the car taken a frame late does (INFERRED: the probe syncs the generator, the check does
      not). The owner's drive (2026-12-09): the pitch flipped every frame. The pitch DS:9445
      gains its rate DS:9443 each pass (096F:0760: the slope under the car from BC91, or 3 a
      pass nose down in the air) and the filter 128C on the ground, and the vertical speed
      DS:1256 gravity (096F:04EF) and the road's push (071E), all carried from pass to pass but
      not in the traces' flat routes, so each step added a whole pass's change: now taken f
      (the substep_pitch_rate, pitch_filter, fall and spring hooks). `make substep-check`
      (`--climb`) over the climb from pass 1008 (the original's pitch 0 to 15, at most 7 a pass):
      at most 7 between frames in both modes; the plant (those hooks untaken) 162, caught
      (MEASURED). The owner's second drive (2026-12-09, a recording): the odometer about ten
      times too fast, a lurch to full speed at a shift, the opponent lost, the car shaking at
      idle and its nose bobbing on the level, the main select screen's car preview without the
      car after the race was left. The dashboard's four calls (078C:0267-0277: the gauges' and
      the shifter's steps a call, the trip DS:1182 gaining |DS:124A| a call at 078C:1964) are no
      frame site, so they ran every step: now only in the run that completes a pass
      (substep_dash), as the original's once a pass; they draw straight to the screen, which
      keeps the last; the trip within 0.04 tenths of the original's (4.31 against 4.35 over
      2,900 ticks), its plant (every run) 43.17, caught; with it the position 351 off instead of
      132, so the dashboard's calls reach the drive (MEASURED). The frame sites' flag stayed set
      when the race was left mid-run and the preview (the same 3D drawing, sites 11472-11485)
      was left out: now its own flag (port_substep_omit), cleared by the run's frame copy;
      `make substep-check --preview`: 1,435 sites reached outside the loop, none left out; the
      old flag emulated, 700, caught, and its picture the owner's (MEASURED). The traces over the
      start and idle (passes 113-362), straight (441-740) and right held (381-630) found 54 more
      spans carried from pass to pass (the objects' state AA72-AAC2 and AD05-AD47, the
      opponents' counters, the shift B68A-B68B, the race's start B6BB, the pass counter's high
      byte BCEE; annotations/substep-state.csv), counted every step until now; kept once a pass,
      the race never started: the key (DS:9111, taken by 0000:0F58 and dispatched by
      0E0A:0092) was taken by runs put back and lost, so the key's poll now comes only in the run
      that completes a pass (substep_keys), as the original's once a pass. `make substep-check
      --start-race` at 160,000 host instructions a tick (runs of 6 ticks, as short as
      a1200-030's): from the car standing over 6,000 ticks the clock 14.8 s against 14.6, the
      gear as the original's, the position 282 off (a pass 120); the plant (the key every run)
      846, caught; over 12,000 ticks the passes equal and the position within 2 of 1,466 (its
      high word) (MEASURED). The fixed step's climb is now bounded a step (at most 1 against the
      original's 7 a pass; the plant 18), as a host frame spans 22-35 ticks, more than a pass
      (one of 30 ticks changed the pitch 8, reported). The owner's third drive (2026-12-09, a
      recording): the speed 50 to 100 MPH and the engine to its top in a frame, and the
      steering wheel's mark jumping while steering. The speed DS:124A is a dword (096F:103E-10A6
      adc/sbb its high word, 078C:0471 tests both) but its once-a-pass span was 2 bytes, as
      the traces saw only bytes that changed: past 16 bits every step added the low word's
      carry. With the throttle held from the start on the host, the original's speed crosses
      16 bits smoothly (62,594, 67,636, 74,706 a pass), the old fixed step's goes 65,230,
      136,416, 190,630, 319,742 in three passes, the gear 5 to 7 (MEASURED). Every span is now
      widened to the code's access widths (the generated IR's direct accesses: the speed 4,
      the engine words DS:1298 and 129A, 1244, A1A9, A431-A434, the history B96F-B97E), and the
      steering input's carried state DS:B6B8-B6BA (the steering's step, 1 to 3 while held; the
      last call's keys) added. `make substep-check` adds the throttle held from the start
      (SUBSTEP_HOLD, --start-race over 7,000 ticks): the speed's top equal to the original's
      (284,010), the clock 21.8 s against 21.6, the position 1,731 off (a pass 1,688), the gear
      as the original's; its plant (the speed's span 2 bytes) 319,780, the run stalled at tick
      22,620 (a stall in the window now fails the check), caught; steered both ways at speed
      the top 197,196 against 187,416 (at most 8,488 a pass) (MEASURED). The start check's gear is now the gear,
      DS:B68B (it read DS:1292, a speed magnitude from 096F:02C1-02FF). The wheel's drawing
      (078C:12F8, the image and the mark straight to the screen at DS:E2EA, after each of the
      pass's three input calls) now comes with the dashboard, once a pass (substep_wheel), as
      E2EA is put back at the other steps. Not reproduced on the host: with the keys the mark
      moves along the rim without a reversal in the original and in the old fixed step alike
      (504 frames), and drawing it every step travels as the original's (96), so no check
      covers it; the recording's mark hops between the centre and one place left, as the
      joystick's path sets E2EA from the axis outright (0E0A:09CB) (INFERRED: the joystick, its
      timed gameport read now made every step, and the host has no gameport). With the steering
      at speed the position parts from the original's (13,872 off, a pass 886: the known gap
      with the steering, below). `make substep-check` fails on the sub-stepped run with right
      held (port_substep 1, make amiga-25's): passes +83 against the original's +92, the clock
      16.6 s against 19.2, at 8bc404d as now and with this change's spans, hooks and B6B8 all
      undone in the image (MEASURED); the cause not yet found (not B6C2, not in the table).
      Straight it now fails too (129 runs, passes +98 against +100), at 53eb23a as with the
      near check's change (MEASURED); not yet looked into.
      The frame's floor (port_substep_ticks) can be 0, the frame drawn as soon as the last is
      done and its steps as many as its time owes (the owner's question, 2026-12-10): a drawn
      run past what is owed (debt below 0, a frame shorter than its step's 2.9 ticks) now also
      waits until its step is owed, else a fast machine runs the world ahead. `make
      substep-check` --floor 0, straight: at 640,000 instructions a tick (runs shorter than a
      step) 1,000 runs, all drawn, passes +100, clock +20.0 s and the position 0 off as the
      original's; at 160,000 999 runs, 722 drawn, the position 45 off; at 40,000 983, 123 drawn,
      passes +99, 749 off (a pass 445); its plant (that wait left out) passes +149 and the
      clock +81.0 s, caught (MEASURED). The floor 0 is the default image's (the owner, 2026-12-10,
      after driving it; FIXED_TICKS 10 was before). A slow machine's frame is caught up in full up
      to 1 s (port_substep_long; it was a pass, 29 ticks, so on `a1200-fast` the car hardly moved,
      the owner's report), and at most 1 s of steps run undrawn in a row: `make substep-check`
      --slow 30000 (frames of about 50 ticks), straight: 992 runs, 58 drawn, passes +100, clock
      +20.0 s, the position 351 off as the original's at 40,000; its plant (the old bound) passes
      +95 and the position 40,248 off, caught; at --slow 15,000 the world alone is slower than the
      game time (518 runs, 6 drawn, passes +52) and no bound keeps the pace (MEASURED). Not yet
      measured: the rate on `a1200-030`. On `a1200-fast` (the owner's drive, 2026-12-10: the nose
      up in some frames while driving) the world alone is slower than the game time: a drawn
      run every 51 steps (the undrawn bound), about 2.7 fields a step against the 1 owed, and
      the pitch at the drawn runs over a flat start 4, 17, -37, 74, -7, 37, -40, 60, the horizon
      rows 31 to 104 (MEASURED, a GDB fixture at the loop's head). The cause: the slope under the
      car (BC91, the pitch's rate on the ground) is the background's search (0E0A:64E0-64FE, in
      the drawing) of the road's pitch less the pitch DS:9445, at most 24 either way, set once a
      drawn run; the steps between kept adding it past the road's pitch. Now the drawn run's aim
      (BC91 plus the pitch) is kept and the difference taken again from the pitch at each pass's
      first step, given to its ten (port_substep.c slope_step; taken every step it closed a tenth
      of the gap a step, not the original's pass, and hid the pitch plant): on `a1200-fast` the pitch 1 to 8 and the horizon rows 53 to 59
      over the same drive; `make substep-check` --climb --slow 30000: the pitch 0 to 15 and its
      travel over the frames 15 as the original's over its passes, its plant (the slope as found)
      23, caught (MEASURED). Keeping the drawing's calls every step instead (the projection and
      the background) sent the pitch nose down (-15 a frame, the car as in the air) and each
      step cost a frame's time (MEASURED): not the way. The aim itself is still the last drawn
      run's. Open: the speed up a hill: the original from 55 to 46 (DS:124A's bits 8-23) over
      the climb from pass 1008, the fixed step 55 throughout, at every rate (40,000, 160,000 and
      640,000 instructions a tick; MEASURED), so the slope's pull on the speed comes from another
      of the drawing's values, not yet found. On `a1200-fast` with the throttle held
      (`monitor key 4c 1`) the runtime stopped once in two drives after about 9 s: "IRQ 1 for the
      program's INT 09h handler with no keyboard event": cia_key lowered the level before claiming
      IRQ0 (rt_irq0_running), so a nested CIA tick delivered the key it had found; now claimed
      first, as Ultima Underworld's 1ea670d (two 30 s drives without it, MEASURED; a race, not
      gated). Off the road (the owner's drive on `a1200-fast`, 2026-12-10: the drawing slowed to a
      crawl, the world went on) the scenery's tables (0E0A:6FCC, called at 0E0A:76C9 before the
      drawing's 0E0A:33C2, read by the projection, the objects, the cars and the road) cost 42,000
      instructions a pass against too few to show on the road (MEASURED: make pass-map, pass 421
      with right held), and they were built every step; now only in a run that draws
      (substep_scenery, port_substep_omit): the undrawn step 12,672 instructions off the road
      against 12,506 on it (the fixed step's steps mapped, pass 421); `make substep-check`
      --scenery: 135 builds in 823 runs (135 drawn), the world 41 off and the heading 54 off the
      same run building them every step (a pass 352), its plant caught (MEASURED); so a little of
      the tables reaches the world (INFERRED: through 13F9D or 0E0A:4C5F). The screen's shake
      (0E0A:0EA0 from 0E0A:75FE, the CRTC start on the AGA copper) is in the drawing: counted
      down once a drawn run, not once a pass (44 in 126 drawn runs against the original's 33 in
      83 passes, MEASURED), so its pace follows the frame rate. Open. The undrawn step's largest part,
      9,600 of 12,600 instructions, is 0E0A:4C5F (called at 0E0A:33CC: the object and car
      records near the car, A431-A488, B331-B396, BA8C-BA8F, read by the drawing, the check
      0E0A:5EFD and the next pass's 156CA). Built only in runs that draw or complete a pass, the
      undrawn step fell from 0.25 ticks to 0.03 straight and 0.58 to 0.09 with right held (at
      40,000 instructions a tick), but from the race's start with the throttle held
      (`substep-check`'s hold) the fixed run went over a pass's budget at tick 22,568, the clock
      15.8 s against 21.6 s and the speed's top 227,760 against 284,010 (MEASURED): something
      reads the records between drawn runs (INFERRED: the opponent beside the car at the start);
      not found, so they are built every step. Open. The check 0E0A:5EFD runs once a pass, in
      the run completing it, as in the original (substep_near): run every step, its count
      followed the drawing, and off the road the world was 41 off and the heading 54 off the same
      fixed step building the scenery every step (bee49db); now 0 and 0. `make substep-check
      --near`: the check run 99 times in 992 runs (100 completing a pass), the undrawn step 0.20
      ticks against 0.25 straight and 0.63 against 0.67 with right held, the world within 135 and
      0 straight, 23 and 24 with right held of the run checking every step; its plant caught
      (MEASURED). Open: the fixed step with right held against the
      original (reported, not gated): 769 off and heading 526 at bee49db, now 1,320 and 1,062; that
      comparison has moved with changes away from the steering before (1,343, 818, 769), the
      route amplifying small differences off the road; not yet understood. Open, the same for
      `substep-check`'s gated --scenery and --near with right held: each compares two runs of one
      image, and those part by when the ticks fall (posted every 40,000 instructions): with 3a's
      port files and the rest at 3d both fail (heading 97 and 512 off), 3d passes both (28 and
      28), and open work 3f, the same values from fewer instructions, fails both (550 and 496)
      (MEASURED, 2026-12-12); their pass or failure follows the instruction counts, not the
      change. A check of the off-road world that holds the steps' drawn and undrawn pattern equal
      between its two runs is the fix. Open: the owner's drive again (the
      opponent and the shaking are not reproduced on the host, only their causes' kind; the
      wheel's mark with the joystick); the 3D drawing's own counters a drawn frame (BC82-BC83, a blink, and
      BC85, 0E0A:4C7D-4C99) run at the frame rate, not the pass rate; the generator DS:00D2
      (the cap's wait advances it by the time, as in the original) left out of the table; the
      surface search in the world step; state carried only on routes not traced (a jump, the
      crash, the police, the finish).
   g. The car after a crash (the owner's question, 2026-12-12: should it go on at its speed, or
      is that the fixed step?): not yet compared with the original; no substep-check route
      holds a crash, and the shake check's taps go on through it. One state into a crash on
      the host image, run twice: the original's pacing (port_substep 0) and the fixed step,
      the keys released at the crash; the passes, the position and the heading over the next
      few seconds against each other, as `make substep-check` compares them (a crash route
      there, with a plant). If the original's car stops and the fixed step's goes on, the
      step's state is wrong; if both go on, that is the game.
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
   driver `AD15.DRV` 1 of 2,753 8-byte runs. So TD3's effects map to the donor's by what they are:
   a. TD3's effect events from its own translated driver (segment 1AA1: tick 1AA1:03DA, device
      hooks DS:C8BA-C8C2, event table DS:C929, command table DS:CAF0): which event is the engine,
      the skid, the crash, the horn, the police, and the engine's pitch input (RPM or speed),
      each MEASURED on the reference drive. The seam (DERIVED from the code): every effect is
      asked for at 0C15:111B with AX (0C15:110E its far wrapper taking the number on the stack):
      0 stops them all (1AA1:1076, the busy table DS:912C set to FFh), N + 80h stops effect N if
      its channel (DS:912C+N) still plays it (DS:CAA9 by channel; 1AA1:00F0), N up to 17h starts
      it from DS:9114+N and the data at the word DS:9144+2N (14h becomes 17h with DS:954C set);
      nothing while DS:009C is not 1 or DS:008F is set, nor with DS:9441 set but for 2 and 6.
      Callers by number: 2 078C:1BFD, 3 0E0A:334E, 4 0E0A:4491, 6 078C:1A14, 7 0E0A:5E01,
      8 0E0A:5E2A, 9 0E0A:4F7C, 0Ah 0E0A:0D9C, 0Bh 0E0A:01C2, 0DB2 and 0E1E, 0Ch 0E0A:0E08,
      0Dh 0E0A:3391, 0Eh 0E0A:0CD5, 0Fh, 10h, 8Fh and 90h 096F:12E5-135D, 11h 096F:0893, 08ED
      and 12F4 (the rough-ground bumps that arm the shake), 12h 0E0A:459D, 13h 096F:0608, a
      computed one with 80h added at 0E0A:6086, and the stops (0) at eight sites.
      Measured so far, on the reference (call probes at the driver start 0C15:11C8, its stops
      0C15:1187 and 1128, and every request site): 0 stops all at the drive's start, 1 starts
      there and is asked for every pass after (0E0A:230D; started again only when stopped:
      the engine, INFERRED), 94h every pass while DS:9421 is 0 (0E0A:6086), and 2 at a crash
      (078C:1BFD; the accelerator held from pass 30, the crash at pass 98). On the host image
      (the translation that host-run holds in lockstep with the reference), over a straight
      drive, left and right holds and a held accelerator: 0Eh every 16th pass while DS:B6C4 /
      16 is not 0 (0E0A:0CD5, the counter DS:B6C5; a beeper by its period, INFERRED), 14h every
      pass while DS:9421 is set, 13h about every ten passes at speed (096F:0608), 10h, 0Fh and
      11h with their stops 8Fh and 90h from the road-surface code (096F:12E5-135D), 4 at a jolt
      (0E0A:4491, with the shake's countdown armed). From the code (DERIVED): 0E0A:5F11-6086
      walks the objects of kind 11h or 30h (flag 2000h) each pass; DS:B6C4 takes the strongest
      of their signals by distance (21h within 800h, 11h within C00h, else from the table
      DS:6338), and DS:9421 counts those with flag 4000h within range, so 0Eh is the radar
      detector's beep (its rate from DS:B6C4) and 14h the siren of a chasing car, stopped
      (94h) when none is near (police INFERRED from the radar). The engine's pitch: after
      asking for 1, 0E0A:2313-235E writes the engine channel's pitch word itself (the driver's
      DS:C821 + 2 x channel, channel DS:912D): (DS:1298, at most 5DCh) x 4 + 1300h, + 400h
      unless DS:943C bit 20h, low 7 bits cleared; DS:1298 is the engine speed. MEASURED on the
      host with the accelerator held: the channel's OPL frequency follows the driver's DS:C82B
      (rank correlation 1.000), rising through each gear and falling at each change. 13h is
      the thud of a collision that is not a crash (a jump's landing, a hill hit hard; the
      owner, by ear on the reference; 096F:0608 compares a height difference against a
      limit). Each effect from 2 to 17h started on the host (one of the game's own 94h
      requests turned into N) plays on OPL channel 5 (MEASURED), so a new effect cuts off the
      one playing; 0Ch and 16h write the same registers. 0Ah, 0Bh and 0Ch belong to the
      police (INFERRED, the owner by ear and the code: 0E0A:0D73-0E21 asks for them every
      fourth pass while the countdown DS:B68B runs, and 0E0A:01BC marks DS:943C bit 100h with
      0Bh above speed 14h). 0Fh, 10h and 11h are tyre screeches (INFERRED, the owner by ear;
      started and stopped with 8Fh and 90h by the tyres' code at 096F:12E5-135D). Still to name: 3, 6-9, 0Dh and 12h, and DS:943C bit 20h.
   b. The donor's samples and playback rules from the Amiga Test Drive II files (the engine's
      Paula period follows the RPM, found at `duel` 0D156 in that project's notes): the sample
      for each event, loops, volumes, the period curve; extracted at build time into `build/`.
   c. A Paula effect mode in the re-hoster's effect slots as Secret Weapons of the Luftwaffe
      does (AmigaXDev for any shared change), the FM effects as the other mode; a smoke gate
      with a plant (an effect event that plays nothing).

