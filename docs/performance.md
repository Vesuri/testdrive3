# Amiga performance measurements

## Driving and rendering

`make speed-profile` runs the scripted held-throttle drive for 450 fields on
`a1200-030` with the MMU off so aprof can collect instruction profiles. Run each
image twice on the same inputs. Two runs of one baseline image drew 72 and
75 frames (MEASURED). These counts describe the scripted drive. Timing on faster
presets and the fixed-step draw schedule are in the [source inventory](source-inventory.md#the-fixed-step).

Two 500-field profiles of the owner's drive on the same preset provide the
initial cost breakdown (2026-12-12, MEASURED). The road sample drew 79 frames
and ran 503 world steps. The world outside the draw-only calls accounted for
about 22% of the time, and draw calls took about 76%. Each drawn frame took
4.8 fields. In the crash sample, the original's 40 one-tick delays at
078C:0124 accounted for 19% of the time.

### Steering latency

Within each pair, both runs started from the same straight-running checkpoint
on Coast Hills. One run held Right and the control kept its steering centred.
The DOS pair used the right-answer route from `make ref`, with eight
accelerator taps and Right at the second loop head after the last tap's
release. The Amiga pairs used the fixed-step build at `26f3d52` and the setup from
`amiga/speed.gdb`, with Right injected 125 PAL fields into held throttle. The
cars were moving at different speeds across the setups. The 400 MHz setting
supplies extra emulated CPU headroom.

| Setup | First read of Right | First heading change | First completed road frame with changed pixels |
|---|---:|---:|---:|
| Pinned DOSBox-X, fixed 1,800 cycles | 97 ms | 245 ms | 740 ms, third VGA copy |
| PAL `a1200-040` | Field 2 | Field 2 | Field 11, third shown buffer |
| PAL `a1200-030`, MMU off, 400 MHz | Field 2 | Field 2 | Field 11, tenth shown buffer |

The input probe reads DS:9112 at 0E0A:0710. The heading probe reads DS:1246
after the update at 096F:1289. The road crop is rows 40–99. DOS snapshots
capture it at 078C:028A after the VGA copy. The Amiga probe follows each buffer
from `amiga_display_queued` to `amiga_display_shown` and compares the shown
bitplanes. Before the first changed frame, the road crops matched the
controls pixel for pixel. At the first change, 2,301 pixels differed on DOS,
1,864 on the 040 and 1,236 in the headroom run (MEASURED).

The guest sets camera yaw from the previous target heading, with the low six
bits cleared at 096F:01A4–01AA, then copies it to DS:944E at 0E0A:767E
(DERIVED). On the 040, the second shown buffer was drawn with the car's
heading 69 units into the turn while the camera still faced straight ahead.
On the third, the camera had turned 128 units and the road changed.

### PAL field handoff

The fixed-step drive now publishes the completed road and dashboard before the
guest's clock wait at 078C:0323. In the old loop, one road copy finished at PAL
line 200, but the clock wait held conversion until line 284. The bitmap was
queued on line 3 of the next field, after the vertical blank had found an empty
queue. The next conversion withdrew it. A driving frame now gives a pending
bitmap a chance to reach vertical blank when another present is already due.

The trace matched the completed camera pose to the queue and copper handoff
serials. The runs used the PAL `a1200-030` preset with the MMU off and the
listed emulated CPU clocks. The same input scripts held the throttle on Coast
Hills, with steering inputs in the turn samples (MEASURED).

| Route | PAL fields | Shown before | Shown now | Game ticks and race clock advance now |
|---|---:|---:|---:|---:|
| Straight, 200 MHz | 450 | 430 | 448 | 1,313 ticks, 9.0 s |
| Turn, 200 MHz | 365 | 348 | 362 | 1,065 ticks, 7.2 s |
| Straight, 400 MHz | 450 | 435 | 450 | 1,313 ticks, 9.0 s |
| Turn, 400 MHz | 365 | | 365 | 1,065 ticks, 7.4 s |

On the 400 MHz turn, scenery changed at the displayed fields 318 and 325.
Horizontally the camera advanced 19 units at each boundary and yaw held its
value. Across the route, the largest changes between adjacent displayed
fields were 64 yaw units, 2 pitch units, and 41 and 2 units in the horizontal
coordinates. A PAL field can still repeat when conversion finishes after its
vertical blank, as in the 200 MHz samples.

`make frame-cadence-check` showed 350 of 350 buffers across the turn and
scenery transitions, with 1,021 game ticks and 35 fifths on the race clock.
The plant published at the next loop head and showed 341 buffers over the
same fields and game ticks.

### Rendering and world hooks

These measurements were taken at the corresponding changes. Each row uses its
own matched comparison image (MEASURED).

| Path | Implementation and validation | Profile result |
|---|---|---|
| Retrace wait | The hook at 0C15:17CB skips the frame routine's bit 3 polling at 3DAh. | 72 frames against 66 over 450 fields. The hook removed 58,286 status reads. The poll took 7.0% in the baseline. |
| Frame present | Grouped the dashboard and road pixels into one publication per drawn step. The native tick delay also publishes modal drawing. The shake fixture checks presents against drawn frames and catches the `frameend` plant. | 81 frames in both runs against 72 and 75. Presents fell from 151 to 82. |
| Depth sort | The native sorter at 0E0A:7A05 matched registers and guest RAM for all 814 calls in `make native-check`, including both exits. | 86 frames in both runs against 81. |
| Fixed-step bookkeeping | The native hook divides each object's movement by ten with the signed remainder carried per slot. `save_once` and `put_back_once` resolve the addresses of the restore spans once for the current guest RAM. | The movement hook ran 12,177 times. Bookkeeping fell from 4.2% to under 2.9%, with 91 frames in both runs against 86. |
| Projection | The native projection at 0E0A:384B matched all 466 calls in `make native-check`. | Own time fell from 6.9% to 2.9%. The runs drew 94 and 97 frames against 91. |
| Span fill | The native fill at 0E0A:40D3 reads the live screen-edge immediates. It declines the OR path before any store. `make native-check` matched all 131,391 calls, including the 694 OR calls. | 103 frames in both runs against 94 with the native fill disabled. A call took 0.68 of the original's time. |
| Collision pair search | The native search at 0E0A:5A2D matched all 471 collision-pass calls in `make native-check`. | The collision pass fell from 3.90% to 1.98%. The search itself took 1.01% over 9,758 calls. The runs drew 104 and 105 frames against 103 and 103. |
| Chunky-to-planar present | The platform compares marked pixel groups against its shadow and converts changed groups directly from reversed guest RAM using AmigaXDev's Kalms kernel. The host view matched all 103,054 presented rows and the final VGA frame. The display check compared the DAC and the displayed pixels. | Present plus conversion took 13.35% and 12.91% against 14.68% and 14.57%. The runs drew 106 and 104 frames against 106 and 105. |

The span fill averaged 3.8 rows of about 26 bytes per call. Entry and screen-edge
reads took 29% of the native routine, clipping and row setup 49%, stores 11%,
and the parts and exit 10%. The part ending above the top at 0E0A:41A8 remained
outside the scripted drive's coverage. A C version drew 85 frames and ran 610
instructions per call against the original's 440, plus the hook's register save.

The pair-search hook sits within the original loop. Disabling the native routine
entered the hook 191,700 times and drew 96 and 97 frames. The cause of the full
frame-count drop is untraced. With the present's shadow compare disabled,
conversion took 11.01% across 12,784 rectangles because the dashboard rewrites
unchanged pixels. The compare spends time reading those groups. Narrower dirty
marks at the stores are a candidate for measurement.

### Current hotspots

- **Object updates.** 0E0A:4F9A took about 11% including its calls and 2.6% on
  its own in the two 450-field `a1200-030` controls. The fixed-step movement
  hook at 0E0A:50BA now addresses in-range remainder slots directly and
  retains the modulo for other indices. A numerator between −9 and 9 is
  already its own remainder. The ordinary route went from four divisions
  per object to about 1.3, and the hook went from 7.75 µs to 6.06 µs per
  call across about 12,200 calls in each run (MEASURED). The baseline drew
  103 and 104 frames, and the new image drew 104 and 103. The linked 68020
  hook matched signed quotients, remainders and slot selection in 12,000
  cases. Changing a divisor to 11 failed the check. The four
  `object-motion-check` replays matched the original's sampled positions on
  all axes for the tracked traffic and train slots.
- **Point rotation.** 0E0A:7552 took 2.68% of its own time over 59,947 calls.
  A native probe matched all 71,297 calls in `make native-check`. It took 2.28%
  of its own time plus 0.71% for hook entry and the original `pop dx` and
  `ret`. The runs drew 104 and 105 frames against 105 and 102. The four
  multiplies took 13% of the routine. The translation already emits the loads,
  branches, and stack store one for one. The current translated routine
  still costs about 3.9 µs per call in both images used for the object
  movement comparison (MEASURED).
- **Translation overhead.** The drawing loops at 0E0A:313D and 397B took 7.6%
  of their own time and `rt_vram_mark` took 1.3%. AmigaXDev 693dde0 removed 32
  68k instructions from the compares at 39B4–39CB by using the known BP
  immediate. The share at 397B became 6.75% and 6.76% against 6.87% and 6.80%.
  Frame counts of 107 and 109 against 105 and 108 were within the runs' spread.
  See the [translation experiments](#translation-experiments) for the later profiles.

### Translation experiments

Scratch builds of the fixed-step port ran the same held-throttle
script on `a1200-030` with its MMU off. Each window covered 450 PAL fields
(9 seconds). CPU time below comes from the affected instruction addresses,
normalized to the smaller execution count at each compared site (MEASURED).
The three uncapped baseline runs drew 103, 104 and 104 frames.

| Experiment | CPU work saved per window | Frames drawn |
|---|---:|---:|
| Decode BP once for the three subtractions after 0E0A:39DA | 3.7 ms at about 9,700 visits | 103, 103 |
| Double SI/DI in the address register at 18 shifts whose flags are dead | 46–47 ms at 348,000–356,000 visits | 93, 104 |
| Calculate dirty columns only for single-row VRAM spans, sharing the row offset | 7.1–7.3 ms at about 16,000 marks | 103, 103 |
| Double SI/DI with a six-byte `lea` to keep the linked addresses identical | 1.8 ms at 356,195 visits | 103, 103 |

With a diagnostic minimum of 24 guest ticks between draws, all builds
showed 54–55 buffers while the clock advanced 1,312–1,313 ticks. The local
savings persisted at that cadence. The live samples' end-of-window positions
varied, including between controls, so the table measures the affected
instructions and the draw counts separately. The uncapped candidates drew
at most 104 frames.

The emitted BP and SI/DI sequences matched the original x86 register results
over 256 states per sequence in Unicorn. A wrong subtraction source and a
wrong shift result each failed this comparison.

## Audio

On the scripted drive, `fm_field` accounted for 3.1%, `channel_levels` for
1.1%, and the music driver and its OPL writes for 2.4% and 1%, respectively
(MEASURED). The original delays OPL index and data writes with 6 and 35 status
reads, respectively, at T_1BAC2. The Amiga hooks reduce each delay to one read
because the re-hoster accepts the write immediately. The port reads' functions went from 34.1% to
2.3% on `a1200-fast` over 1,500 matched scripted fields (MEASURED).

The following audio profiles are beam lines per field over 1,500 fields. The
build and probe determine when the window starts, so each comparison uses its
own workload (MEASURED unless marked).

| Comparison | Preset and delay | Result |
|---|---|---|
| b3ab791 and 8b72642 at full throttle | `a1200-030`, delay 1 | 2.44 and 2.56 lines, zero late restarts, 42 drawn frames in each run. |
| b3ab791 and 8b72642 at full throttle | `a1200-fast`, delay 1 | 56.0 and 60.8 lines, 47 of 450 and 54 of 494 restarts late, 122 and 123 draws. |
| b3ab791 and 8b72642 at full throttle | `a1200-fast`, delay 0 | 56.1 and 59.2 lines, 196 of 466 and 224 of 522 restarts late. Both `a1200-030` runs had zero late restarts at delay 0. |
| AmigaXDev bf41cd6 against 9e626d8 with rhythm enabled | `a1200-fast`, delay 1 | 58.06 against 59.71 lines, 49 of 483 against 60 of 468 restarts late. The field task reached 1,091 lines in the first build. |
| The same rhythm comparison | `a1200-030`, delay 1 | 3.20 and 3.11 lines against 2.48 and 2.49, 38 restarts in each matched run. |
| AmigaXDev 01dcf2b's noise-patch level calculation | `a1200-fast` | 58.90 against 58.39 lines, 441 and 481 restarts late. The title samples render byte-identically. |
| Stepped audio at 8b72642 against b69a0f3 | `a1200-030`, delay 0 | 6.60 against 3.64 lines, 174 against 33 restarts. |
| Stepped audio at 8b72642 | `a1200-030`, delay 1 | An initial 4.84 lines and 175 restarts, then 2.56 lines and 37 restarts. The window starts at a frame count and may cover a different part of the song (INFERRED). |

In an additional `a1200-030` drive sample, 60 passes took 608 fields with the
audio muted and 609 with it playing. Both runs stayed at the frame cap.
