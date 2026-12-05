# Port plan

The plan: the shared AmigaXDev x86 translator and DOS-port runtime on the real-mode path, no
sibling donor for either, Test Drive 3 the first port built on them from the start (owner,
2026-12-04, [design](design.md)). The target is an AGA Amiga with a 68020 or better, one build for every CPU first; the
scope a playable pre-alpha before whole-game lockstep. The phases and their gates are in
[phases](phases.md); the open items of the current phase in [open work](open-work.md).

- **P1** proves the reference loop and the runtime image on the pinned DOSBox-X at fixed
  1,800 cycles (`make ref`, `make entry`, with `make pace`, `make price` and `make joy` for
  the timing, the cost and the joystick).
- **P2** maps the original statically and live into `port/`, `annotations/*.csv` and
  `disasm/symbols.csv`, once AmigaXDev's translator tree is vendored with its port interface
  and annotation formats.
- **P3–P5** take this game's instruction forms through the shared translator's Unicorn
  differential and 68020 back end to a vertical slice on the `a1200-030` model; the runtime
  modules arrive from AmigaXDev in the order the first host run needs them (EXEC/PSP, the
  INT 21h set and INT 20h, INT 10h, IRQ0 at 145.65 Hz with the BIOS chain and INT 1Ah, the
  game's own INT 9 with 60h/61h and the BIOS keyboard flags, the PIT reads, mode 13h with the
  DAC, 3DAh and the CRTC start, Ad Lib with its status reads, the gameport read with IF set).
- Game values (cycles, cap, wait site, tick variable, gameport window) stay in `src/port/`
  and `port/`; AmigaXDev gets only facts that change a shared module or its options.

This page also keeps what the five earlier DOS→Amiga ports learned, for the tools outside
the translator and runtime (reference runs, inspection, release) and for what to tell
AmigaXDev the shared parts need. Each fact names the project and document it comes from;
re-read the source at the commit pinned in `manifest/references.tsv` before relying on a
number. Facts about those games are theirs until re-derived here. The shared method is
AmigaXDev's `docs/playbooks/new-port-playbook.md` with `reference/dos-reference.md`,
`reference/dos-runtime.md` and `reference/x86-real-mode.md`.

## What the earlier ports have

| Port | State at the pinned commit | Take from it |
|---|---|---|
| Secret Weapons of the Luftwaffe (SWOTL) | Released (1.2). The root of the lineage: 8086 translator, host lockstep, asynchronous IRQ0, EMS, cell-walk self-modifying code, the OPL→Paula re-hoster and its Nuked OPL oracle, WHDLoad and Installer 43 release tooling | the release and WHDLoad tooling, the FM re-hoster, the speed method (`docs/perf-method.md`, `tools/cost_meter.py`) and its measured dead ends |
| Wing Commander 2 (WC2) | Whole game in lockstep, speed work (P7.8) | Borland VROOMM (`docs/vroomm.md`), runtime-loaded drivers, the Sound Blaster DSP/DMA/IRQ 7 model, the INT 15h keyboard intercept, the import discipline (`docs/upstream.md`) |
| X-Wing | Whole game in lockstep, native speed steps (P8) | the run driver and its outputs (`tools/dosbox_x.py`; the emulator itself is now AmigaXDev's shared build, not X-Wing's), install and configure scripts (`tools/dos/*.script`), the milestone table and image proof, the native installer with a FAT12 reader (`tools/install-data/`) |
| Ultima Underworld (UW) | 11 days from setup: gates 1–4, host lockstep to m09, a playable live Amiga image, speed work; built on WC2 `bd4f356` with X-Wing's fixes | the newest real-mode translator: run-time immediates and displacements read from guest RAM (`translator/decode.py`), guarded self-modified regions and an exact cell walk (`translator/smc.py`), `retf` far jumps, vasm sections split at 400,000 lines (`translator/emit.py`); the unchained VGA model (`src/runtime/vga.c`: interleaved planes, write mode 0 per long, dirty 32-pixel groups, inline single-plane stores); presentation at the game's per-frame copy call; AIL `.ADV` drivers (`docs/drivers.md`); `make inspect` with an LHA oracle pair |
| Comanche | 11 days from setup: steps 1–12 and 14, nineteen milestones in lockstep, live on the 68030 model; X-Wing `7d52e3c` imported, then replaced | the 386 path, if the census needs it: a 386/32-bit decoder clean against Capstone, a little-endian guest-RAM contract, GDT segment loads, SS B-bit stacks, the reference's undefined-flag profile (`docs/translator-design.md`); an LZEXE unpack proved against the file's own stub (`tools/unlzexe.py`, `docs/source-inventory.md`); XMS; a gameport model that counts reads; `tools/ledger.py` (results stand until inputs change, runs bounded by measured cost); coverage-chosen milestones (`tools/route_gain.py`) |

Both of the latest ports reached a live Amiga image in under a week of working days by
copying a sibling whole at one commit. This port does not: the translator and runtime come
vendored from AmigaXDev, and only tools outside them are copied from a sibling, with a
provenance header and a row in `docs/upstream.md` for each later change. Check every
sibling's newer commits before building any surface: UW and Comanche each found fixes that
way.

## Choices the donors made late, made here first

| Choice | Why (source) |
|---|---|
| Census first, donor second. The register and memory contract follows the CPU mode: byte-reversed guest RAM with biased segment bases for real mode (SWOTL lineage); little-endian guest RAM at a6+linear for flat 32-bit code | Comanche's donor decoder raised on every 0Fh and 66h/67h form; its 386 path was written new and X-Wing's back end deleted (Comanche `docs/port-plan.md`, `docs/upstream.md`) |
| The reference Sound Blaster working before any long reference: never `-silent`, and no `mixer nosound=true` either when the game plays digitized sound | UW's imported run script used both; digitized sound never completed, and every reference up to S7 was re-recorded (UW `docs/drivers.md`, `docs/upstream.md`) |
| The sync set and poll-point rules fixed before long references, with a `polls=` fingerprint | Comanche re-froze its sync set twice in step 13 and re-recorded every reference each time (Comanche `docs/static-map.md`); SWOTL and WC2 likewise |
| A poll point with IF clear asks nothing; STI, POPF and IRET re-arm the pending flag; a poll point keeps only its own live flags | a CLI delay loop froze Comanche's live image on the 68030 model (Comanche `docs/translator-design.md`) |
| FS-UAE only through the shared named presets (`a1200-030` and the like) | a bare `--cpu` booted the A600 ROM with no data cache and not cycle-exact, in both UW and Comanche |
| CPU-time run bounds; wall clock only for a stuck run | wall-clock bounds failed good checks under machine load (Comanche `docs/design.md`) |
| The reference's C: mounted by a relative path | an absolute mount path left a path-dependent byte in guest RAM, so pins depended on the checkout (Comanche `docs/feasibility.md`) |
| Scene checks (player alive, pose) at every route's last snapshot | UW's player died on a long route; three milestones were dropped (UW `docs/open-work.md`) |
| A smoke check with a positive pass condition for a playing image | UW's smoke check waited 18 minutes on a healthy image (UW `docs/open-work.md`) |
| Read the display geometry from the CRTC, not the mode number | Comanche's screen was 320×240 (mode 12h timing, CRTC 09h), and its Amiga display showed 200 rows until step 14 |
| EMS layout measured on this game before adopting a donor's | X-Wing's EMS layout does not fit UW's non-consecutive frame pages (UW `docs/open-work.md`) |
| Asynchronous IRQ0 from a CIA-B timer programmed from the PIT divisor, or poll-point delivery: an owner choice made with the handler's footprint in hand | shared `reference/dos-runtime.md`; Comanche's owner chose poll points in every build |
| Host-lockstep memory hooks in C; validation scoped by dependency; a deterministic cost meter before the first speed step | SWOTL and WC2 (shared playbook §7, §11, §12) |
| Keys on the Nth visit of a guest poll site, held long enough under sound (UW needed 100–300 polls with the Sound Blaster playing); never `autotype` | shared `reference/dos-reference.md`, "Input"; UW `docs/source-inventory.md` |

## Measured so far elsewhere

Per game and per scene; DERIVED here at best until re-measured on this game.

| Port | Reference frame | Amiga result |
|---|---|---|
| UW | 54.9 ms of work at 12,000 cycles, CPU-bound (MEASURED) | 38–39 3D frames per 520 fields on a cycle-exact 68030 at first, 77–80 after dirty-group presents and inline single-plane stores (MEASURED, UW `docs/design.md`, `docs/open-work.md`) |
| Comanche | 26.8–30.6 ms at 30,000 cycles, CPU-bound (MEASURED) | 1.8–2.9 s a flight frame on the 68030 model, 70–76% of it in the VGA model, before the speed steps (MEASURED, Comanche `docs/feasibility.md`) |
| SWOTL | 240 ms goal on a 14 MHz 286 | 290–300 ms a frame on a 68020 |

A 1990 game written for 8–12 MHz PCs is plausibly lighter than these (INFERRED); the
price probe (`make price`) measures.

## Settled about this game

From the files and the reference, with the evidence in the [source
inventory](source-inventory.md) and the decisions in [design](design.md).

| Question | Answer |
|---|---|
| Media | Three 360 KB 5.25" floppy images, pinned and read (`make dos-disks`) |
| CPU mode | 8086 in all statically reached code, no CPU probe (MEASURED); the 30 unresolved indirect transfers are covered by the P2 map |
| Packer | EXEPACK, unpacked independently and proved against the reference's entry image (`make entry`); the reference runs the packed original (design "EXEPACK handling") |
| Installer and configuration | INSTALL.EXE copies, SETUP.EXE writes `td3.cfg` (VGA/MCGA 256, Ad Lib or Sound Blaster); scripted (`make dos-install`) |
| Video | Mode 13h, chained; frames drawn to a buffer in conventional memory and copied by `rep movsw`; the CRTC start written after a retrace wait; AGA only (design "Chipset") |
| Overlays and modules | A single MZ, no overlay data, no EXEC (no INT 21h AH=4Bh): the sound and video code is inside `TD3.EXE` |
| Memory | Conventional only, no EMS or XMS; the highest block ends at 9848h; the Amiga minimum is set after the build (design "Memory") |
| Sound | Ad Lib (OPL) only: no Sound Blaster DSP, no PC-speaker bits (design "Sound") |
| Input | The game's own INT 9 and the joystick through 201h, read with interrupts enabled and dropped when a tick lands in the read (`make joy`); Ctrl-J turns it on in the drive (design "Input") |
| Copy protection | A code-wheel question; bypassed in the port, kept and answered by script on the reference (design "Copy protection") |
| Timing | The game's own IRQ0 at 145.65 Hz, a per-pass world step and a 5-tick wait; capped at 5 passes a second in the port (design "Frame rate"); no CPU-speed calibration |
| Cost | A median of about 410,000–440,000 instructions of work a pass, set by the work (`make price`); estimates of 2.3 passes a second on a 50 MHz 68030 and about 4 on a 25 MHz 68040, before any speed work (DERIVED from shared ratios, source inventory "Pacing") |

## In the shared docs

The generic lessons behind this plan are in AmigaXDev's shared docs
(`~/.local/share/amiga/docs/`), at the commit in `manifest/references.tsv`:

- the reference loop, its DOSBox-X build, patches, installer scripts, input, clocks and
  milestones: `reference/dos-reference.md`;
- services, EMS and XMS, overlays, drivers and interrupt delivery: `reference/dos-runtime.md`;
- the CPU-mode census, real-mode semantics, MZ and Unicorn's quirks: `reference/x86-real-mode.md`;
- the feasibility estimate before the owner sets the CPU: `playbooks/new-port-playbook.md`,
  "Price the target";
- copying from a sibling port: the same playbook, "Starting from a sibling port";
- which checks a change needs: `reference/validation-harness.md`, "Gate a change by what it
  can affect".
