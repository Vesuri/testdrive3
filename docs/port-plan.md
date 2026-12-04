# Port plan (draft)

The approach is decided: the shared AmigaXDev x86 translator and DOS-port runtime, with no
sibling donor for either (owner, 2026-12-04, [design](design.md)); the target is open. The
sibling rows below now guide tools outside the translator and runtime and what to tell
AmigaXDev the shared parts need. This page collects what the five earlier DOS→Amiga ports learned,
so the plan made after open work items 1–4 starts from their end state and not from their
first attempts. Each fact names the project and document it comes from; re-read the source
at the commit pinned in `manifest/references.tsv` before relying on a number. Facts about
those games are theirs until re-derived here. The shared method is AmigaXDev's
`docs/playbooks/new-port-playbook.md` with `reference/dos-reference.md`,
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
copying a sibling whole at one commit (WC2 before them did the same). The pattern
(shared playbook §6, "Starting from a sibling port"): copy as-is at one pinned commit, one
mechanical rename commit (here `TD3_`), empty the annotation tables to their headers, drop
the donor's game-specific modules, banner copied docs "rules apply, facts are the donor's
until re-derived", and log each later change in `docs/upstream.md`. Check every sibling's
newer commits before building any surface: UW and Comanche each found fixes that way.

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
probe of open work 1 decides.

## Settle these about this game first

Answer them from the files and the reference, with evidence classes, before copying
anything. The inventory (`make inspect`, [source inventory](source-inventory.md)) has
answered media, packer and the static census, and `make dos-install` the installer and
configuration; open work 1–2 answers the rest.

- **Media.** The disks are 360 KB 5.25" images, not the 1.44 MB the siblings' FAT12 readers
  were tested on: check the readers' geometry assumptions (40 tracks, 9 sectors, 2 sectors
  per cluster, 112 root entries).
- **CPU mode.** The census over code reached by recursive descent and the trace (shared
  `reference/x86-real-mode.md`, "The CPU mode decides the contract"). A 1990 game is most
  likely 8086/80186 real mode (INFERRED); a runtime may still probe for a 386 and take an
  optional path (UW's did, without executing 386 forms).
- **Packer.** Whether the executables are packed (LZEXE, PKLITE, EXEPACK, Accolade's own):
  `python3 -m amigaxdev.dos.mz_info`. A packed file is trusted only after an independent
  unpack matches the reference's entry image (Comanche's method); the reference always runs
  the packed original.
- **Installer and configuration.** Whether there is an installer or a documented copy to
  hard disk, and which program writes the configuration (video, sound, input). Pin the
  configuration separately; a game can be silent or default to an unwanted device without
  it (Comanche's setup defaulted to MT-32).
- **Video.** The modes the release offers (EGA, VGA 16-colour, VGA 256, Tandy) and the one
  the port takes, chained or unchained, page flips, 3DAh spins. SWOTL's EGA model and UW's
  unchained VGA model are both available.
- **Overlays and modules.** Overlays, runtime-loaded drivers or data-driven code
  (shared `reference/dos-runtime.md`, "Overlays and loaded modules"). Map drivers by ports
  and callers, never by name.
- **Memory.** Conventional, EMS and XMS use; for a 1990 game possibly conventional only.
- **Sound.** PC speaker, AdLib, Tandy, Sound Blaster, MT-32. AdLib fits SWOTL's re-hoster;
  PC-speaker and Tandy (SN76489) tones fit the shared "re-host synthesised sound chips"
  rule (shared `reference/amiga-hardware.md`, "Paula audio"); MT-32 is covered by no port.
- **Input.** Keyboard, joystick through 201h (Comanche counts reads, speed-independent),
  mouse. A driving game's analogue steering may want the proportional joystick (shared
  `reference/amiga-hardware.md`, "Input").
- **Copy protection.** Manual-lookup questions were common in 1990 Accolade titles
  (INFERRED). Answer from the key script under the pinned clock with a wrong-answer control;
  a bypass is an owner decision with its own oracle (shared `reference/dos-reference.md`,
  "Determinism").
- **Timing.** How the game paces itself (PIT reprogramming, BIOS ticks, 3DAh, delay loops
  calibrated at start-up). A calibration loop measures the CPU and changes behaviour with
  the cycle setting: find it before fixing the cycles.
- **Shortcuts for reference routes.** Debug switches in the argument parser; recorded
  replays, if the game has them, as seed files.
- **Cost.** A filled-polygon 3D road and scenery renderer. Measure before the owner sets the
  CPU (shared playbook §2, "Price the target").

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
