# Open work

See [phases](phases.md) for the gate criteria and [design](design.md) for owner
decisions.

## 1. Post-P5 validation and audio timing

- Extend lockstep beyond the existing driving milestones using the DOS
  reference's right-answer run.
- Anchor the title-music timing measurement to the first key-on. Investigate
  late Paula restarts on `a1200-fast`, where the audio field task reached
  1,091 beam lines. [Audio measurements](performance.md#audio)

## 2. Fixed-step driving

Compare handling and event timing with DOS over the same elapsed game time
using `make substep-check`. Aim for a fresh frame every PAL field with enough
CPU headroom. [Frame rate decision](design.md)

- **2d. Steering latency.** Measure paired runs from the same state. Record
  when the guest reads the key, the car starts turning, and the turn first
  appears on screen. The reference draws after a pass lasting 24–50 game
  ticks at 1,800 cycles (MEASURED).
- **2e. Repeated PAL fields.** Trace the queue and vertical-blank handoff
  under extra CPU headroom. Check camera motion across bends and segment
  boundaries against displayed frames and the race clock.
  [Fixed-step measurements](source-inventory.md#the-fixed-step)
- **2f. Fidelity beyond the tested routes.**
  - **Deferred.** Sample terrain for a pass that finishes without a draw.
    When revisiting the experimental query, measure combining the bounds and
    key scans and replacing the companion-pointer initialization.
    [Terrain measurements](source-inventory.md#the-fixed-step)
  - Exercise the world readers at 0E0A:5D3D and 5E98 on a natural route with
    object types 0Fh or 10h. Then measure deferring only the polygon writes at
    7401, preserving the records the world reads.
    [Nearby polygon records](source-inventory.md#the-fixed-step)
  - Reproduce the idle shake and joystick wheel jumps the owner reported.
    Check state across a jump, police stop, and finish. DS:00D2 advances in
    the cap wait, so its sequence follows the draw schedule.

## 3. Performance on the 68030

Reduce the cost of drawing and presenting a frame on `a1200-030`. Use
`make speed-profile` on matched workloads and apply item 2's fidelity gates.
[Performance measurements](performance.md)

- **3g. World routines.** Revisit the object update at 0E0A:4F9A and the
  point rotation at 0E0A:7552 after reducing the translation overhead in 3i.
- **3h. Audio cost.** Share the audio profile with AmigaXDev for work on
  `fm_field`, channel levels, and the music driver's OPL writes.
- **3i. Translation overhead.** Work with AmigaXDev on the drawing loops at
  0E0A:313D and 397B and the cost of `rt_vram_mark`. Remaining opportunities
  include `sub reg,bp` after `mov bp,[mem]` at 39DA and SI/DI arithmetic on
  address registers.

## 4. Amiga Test Drive II sound effects

- **4b. Engine sound.** Continue tuning the sampled engine pitch by ear.
  [Current sample mapping](source-inventory.md#amiga-test-drive-ii-samples)
