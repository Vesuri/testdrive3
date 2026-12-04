# Port design

## Owner decisions

Only the owner changes this table. "Open" rows are decided by the owner. Where a row has a
proposal, it is a default to put to the owner, not a decision.

| Decision | Status |
|---|---|
| Port Test Drive 3 to the Amiga | Requested (owner, 2026-11-30) |
| Installation source | The three-floppy (360 KB) DOS release in `003367_test_drive_3.7z` (owner, 2026-11-30); [source inventory](source-inventory.md) |
| Earlier work to build on | The learnings of Secret Weapons of the Luftwaffe, Wing Commander 2, X-Wing, Ultima Underworld, Comanche and AmigaXDev are taken into account (owner, 2026-11-30); [port plan](port-plan.md) |
| Current scope | A playable pre-alpha release (owner, 2026-12-04; "Early release"); [open work](open-work.md) lists the steps in order |
| Base version | TEST DRIVE III Version 2.0, `TD3.EXE` dated 1991-08-02, the only version on the disks (owner, 2026-12-04; [source inventory](source-inventory.md)) |
| Reference configuration | `SETUP.EXE`: VGA/MCGA 320×200 256 colours, Ad Lib or Sound Blaster (owner, 2026-11-30). Steering is chosen in the game |
| Approach | The shared AmigaXDev x86 translator and DOS-port runtime, real-mode path (owner, 2026-12-04): Test Drive 3 is the first port on them, "build it correctly from the very beginning". AmigaXDev builds the shared parts (shared `shared-x86-translator.md`, starting from Ultima Underworld's real-mode translator; a runtime plan for DOS services, EMS/XMS, port I/O, PIT/IRQ0, keyboard, joystick, VGA/EGA, OPL and Sound Blaster audio, the generated-code ABI and the lockstep harness); this port carries both as unedited copies checked against an AmigaXDev commit, and its game facts live in its own `port/` package and annotations. No translator or runtime is copied from a sibling port |
| Donor port | None for the translator and runtime: they come from AmigaXDev (owner, 2026-12-04). Sibling ports remain the source for tools outside them (DOS reference runs, inspection), copied with provenance headers |
| Amiga CPU | A 68020 minimum (owner, 2026-12-05), with the 68030 a target (owner, 2026-12-04, "68030 too"), knowing the estimate from shared ratios: about 2.3 passes a second on a 50 MHz 68030, below the 5 of true speed; about 4 on a 25 MHz 68040, 6–7 at 40 MHz ([source inventory](source-inventory.md), "Pacing"). One build for every CPU first; separate 68040 and 68060 builds are decided after the speed work, with measurements (owner, 2026-12-05) |
| Chipset | AGA only (owner, 2026-12-04): a 256-colour 320×200 screen shows the reference's VGA/MCGA picture and palette exactly, so frames compare byte for byte. No OCS/ECS or RTG build |
| Memory | Set after the build (owner, 2026-12-04): the minimum is chosen once the translated code's size is measured. MEASURED on the reference: conventional memory only (no EMS/XMS), the highest segment used 9848h (609 KiB), 543 KiB in 10 live blocks, no failed allocations ([source inventory](source-inventory.md), "Devices and services") |
| Sound | Ad Lib (OPL) only (owner, 2026-12-04: no other devices), the only sound device the reference uses with the Ad Lib/Sound Blaster setting ([source inventory](source-inventory.md), "Devices and services") |
| Input | Keyboard and joystick steering (owner, 2026-12-04); no mouse. The joystick is traced on the reference (`make joy`; [source inventory](source-inventory.md), "Devices and services"): Ctrl-J in the drive turns it on and calibrates, the game counts its 201h reads with interrupts enabled and drops a sample a timer tick lands in |
| Copy protection | Bypassed completely (owner, 2026-12-04): the code-wheel question is either not shown or accepts any answer, and every other check is found and neutralised too, not only the one at the question: whatever reads the check's result later (the two-minute limit and any other consumer), and any further check elsewhere in the code. MEASURED so far: a code-wheel question after the main select screen; a wrong answer allows two minutes of driving ([source inventory](source-inventory.md)). The reference keeps the original's behaviour and answers by script; the bypass is a port-side departure validated against it |
| EXEPACK handling | The packed original (owner, 2026-12-04): the reference runs the untouched `TD3.EXE` with `loadfix -a` (the automatic A20 and LOADFIX retries off) and traces from the stub (`DOSREF_IMAGE_BYTES=165744`); `make entry` checks the memory at the real entry 1913:001C against the independently unpacked image byte for byte, and the port builds from that image. MEASURED: in the shared build the `dos exepack` setting has no effect (its unpacker is compiled only into OSFREE builds), so every stub runs as on a PC and fails when loaded below 64 KiB with A20 on |
| Reference machine | A scripted DOSBox-X 386 normal core at fixed 1,800 cycles (owner, 2026-12-04): 4.87 passes a second on the reference route, 0.97 times real time; the pass rate still follows the scene (24–50 ticks a pass) ([source inventory](source-inventory.md), "Pacing") |
| IRQ0 delivery | Asynchronous (owner, 2026-12-04): the game's own handler (image 0D236, 145.65 Hz, raising the tick count DS:00A0 the driving loop paces on) runs from an Amiga timer interrupt as on a PC, as the shared playbook prefers. Lockstep against the reference has to account for where the game reads state the handler changes |
| Frame rate | Limited in the port (owner, 2026-12-04): the original advances its world a fixed step per driving pass and runs 5.8 times too fast at its own 29.1 Hz cap ([source inventory](source-inventory.md), "Pacing"), so the port caps its pass rate. The rate is set from measurement and put to the owner (the race clock matches real time near 5 passes a second). After the port is done: separate the simulation from the rendering, run the simulation step at a fixed, reasonable rate, render as fast as the machine allows and interpolate between world steps (owner, 2026-12-04; shared `playbooks/fixed-time-simulation.md` and `simulation-and-presentation.md`). Both depart from the original and are validated against it (matched completed steps, equal elapsed time). The cap is 5 passes a second, true speed: the game's own wait at 078C:031D held to 29 ticks, 5.02 a second (owner, 2026-12-04) |
| Early release | A playable pre-alpha before whole-game lockstep (owner, 2026-12-04), once driving works and its scenes match the reference |

## Faithfulness boundary

The original DOS execution is the correctness reference for the port. Preserve game logic,
data interpretation and decisions; port-owned services handle Amiga display, audio, input
and platform integration. Any behaviour-changing departure needs an explicit owner decision
and validation against the original. The faithfulness-seam rule
(`docs/faithfulness-seam.md`) is written once the approach is chosen, before the first
twin or generated routine.
