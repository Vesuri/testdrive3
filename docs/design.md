# Port design

## Owner decisions

Only the owner changes this table. "Open" rows are decided by the owner. Where a row has a
proposal, it is a default to put to the owner, not a decision.

| Decision | Status |
|---|---|
| Port Test Drive 3 to the Amiga | Requested (owner, 2026-11-30) |
| Installation source | The three-floppy (360 KB) DOS release in `003367_test_drive_3.7z` (owner, 2026-11-30); [source inventory](source-inventory.md) |
| Earlier work to build on | The learnings of Secret Weapons of the Luftwaffe, Wing Commander 2, X-Wing, Ultima Underworld, Comanche and AmigaXDev are taken into account (owner, 2026-11-30); [port plan](port-plan.md) |
| Current scope | Project setup only, no analysis (owner, 2026-11-30). The next scope is the owner's to set; [open work](open-work.md) lists the next steps in order |
| Base version | Open. The disks hold `TEST DRIVE III Version 2.0`, `TD3.EXE` dated 1991-08-02 ([source inventory](source-inventory.md)); the owner confirms it as the base |
| Reference configuration | `SETUP.EXE`: VGA/MCGA 320×200 256 colours, Ad Lib or Sound Blaster (owner, 2026-11-30). Steering is chosen in the game |
| Approach | Open. Proposal: translate the DOS program offline to 68020 assembly, copying the newest translator lineage that fits the census ([source inventory](source-inventory.md): 8086 in the statically reached code) at a pinned commit, as every earlier DOS port did. A 16-bit real-mode program with at most 80186/286 forms takes the real-mode lineage; 386 forms or an extender take Comanche's 386 front end, back end and runtime and go back to the owner |
| Donor port | Open; follows the approach. Proposal for real mode: Ultima Underworld at a pinned commit (Wing Commander 2's translator with X-Wing's fixes, the unchained VGA model, run-time immediates and self-modified-region guards), X-Wing for the DOS reference tooling, Secret Weapons of the Luftwaffe for the FM re-hoster and the release tooling; check each sibling's newer commits before pinning |
| Amiga CPU | Open; set after the feasibility probe (open work 1). Ultima Underworld and Comanche chose a 68030 minimum; Secret Weapons of the Luftwaffe missed its 68020 bar |
| Chipset | Open; follows the video mode the port takes. The release offers VGA/MCGA 256 colours, EGA 16 and Tandy 16, all 320×200 |
| Memory | Open; sized from measurements of the original's conventional, EMS and XMS use |
| Sound | Open. The release supports PC speaker, Tandy 3-voice, CMS, MT-32/LAPC-1 and Ad Lib/Sound Blaster |
| Input | Open. The release offers keyboard only, digital and analogue joystick steering; no mouse calls in the reached code |
| Copy protection | Open; not yet known whether the release has any (manual-lookup questions were common in 1990) |
| EXEPACK handling | Open; chosen in P1 before the first reference (open work 2). MEASURED: in the shared build the `dos exepack` setting has no effect (its unpacker is compiled only into OSFREE builds), so every stub runs as on a PC and fails when loaded below 64 KiB with A20 on. The install and play runs use `loadfix -a` with the automatic A20 and LOADFIX retries off; a trace would arm at the stub (`DOSREF_IMAGE_BYTES=165744` for `TD3.EXE`) |
| Reference machine | Open; a scripted DOSBox-X 386 normal core at fixed cycles set once, chosen in P1 (shared `reference/dos-reference.md`) |
| IRQ0 delivery | Open. The shared playbook prefers asynchronous delivery; Comanche's owner chose poll points in every build with asynchronous delivery priced later. Put both to the owner with the census and the handler's footprint |
| Early release | Open. Ultima Underworld's owner took a playable pre-alpha before whole-game lockstep; ask at P0 whether the same holds here |

## Faithfulness boundary

The original DOS execution is the correctness reference for the port. Preserve game logic,
data interpretation and decisions; port-owned services handle Amiga display, audio, input
and platform integration. Any behaviour-changing departure needs an explicit owner decision
and validation against the original. The faithfulness-seam rule
(`docs/faithfulness-seam.md`) is written once the approach is chosen, before the first
twin or generated routine.
