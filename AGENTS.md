# Test Drive 3

Amiga port of Test Drive III: The Passion, from the owner's three-floppy DOS release.
Current state: the owner's archive and its three 360 KB floppy images are pinned and
extracted (`make dos-disks`) and inventoried without running anything (`make inspect`:
three EXEPACK executables, independently unpacked, 8086-only in the statically reached
code; `docs/source-inventory.md`), and installed and configured by its own installer on the
shared reference DOSBox-X (`make dos-install`; `make dos-play` opens a window). The driving loop's pacing is
traced (`make pace`) and priced in instructions a pass (`make price`), and the reference loop (`make ref`), the entry check (`make entry`)
the joystick check (`make joy`), the copy-protection read watch (`make read-watch`) and generation (`make gen`: the IRQ0 proof, the audit, every executed instruction translated) pass; `src/port/` is measured on the reference (`make port-check`, `make dos-probe`). The approach is the shared AmigaXDev x86 translator and DOS-port
runtime (real-mode path): P1 has passed its gate (the reference loop, the scene checks and
the entry proof), P2 its gate (`make static-map-check`, `make surface-check`), P3 its gate (`make x86-diff`) and P4 its gate (`make m68k-diff`, the lowering; `make host-run`, host lockstep to the drive) and P5 its gate (`make smoke`), now after P5 (`docs/phases.md`: the A1200 image, `make amiga`, boots into the drive on the a1200-030 preset with keyboard and joystick, `make smoke`; the host IRQ0 monitor runs in `make host-run`; the frame cap, `make frame-cap`; the host image, `make host`, also runs freely into the drive, `make host-play`, its driving pass mapped call by call, `make pass-map`, its drawing's seam measured, `make render-seam`, the drawing left out of alternate passes, `make skip-draw`, its inputs over long routes, `make input-survey`, frames between ticks through guest calls, `make frames`, the frame scheduler that draws them on the Amiga, `make sched-check`, the world in fifths of a pass measured against the original, `make substep-probe`, and frames predicted from it, `make predict-probe`, the sub-stepped world itself on the host against the original, `make substep-check`, and in an Amiga image to try, `make amiga-25`, the world run without the drawing, `make world-alone`, and stepped a tenth of a pass, the fixed step, now the default image's pacing (owner, 2026-12-09; the original's pass a frame is `make amiga-pass`), `make amiga-fixed` at another frame's least ticks, and the pass priced on the Amiga, `make amiga-price`; the main select screen's car turned and its box blinked by time, `make menu-spin`; both with the copy protection bypassed; the pre-alpha archive, `make package`, under `build/` only); the owner decisions are in `docs/design.md` (AGA, a 68020 minimum, one build first, asynchronous IRQ0; the minimum memory is set after the build). Read `docs/open-work.md` first.

## Rules

- Commit directly to `main`, one verified coherent change per commit. Author and
  committer: Vesa Halttunen <vesuri@jormas.com>. Unsigned (`commit.gpgsign` and
  `tag.gpgsign` false, repository-local), `core.hooksPath=/dev/null`, no Co-Authored-By
  or other trailers. Never change global Git settings.
- Never commit original or byte-derived material: the archive, floppy images, installed
  files, executables, drivers, unpacked data, disassembly and listings, generated code or
  tables, captures, traces, saves or emulator state. They live in ignored `tmp/`, `ref/`
  and `build/`. Check `git status --ignored` before adding new files (game data files
  may have extensions `.gitignore` does not yet guard). Commit names and hashes only.
- The original DOS execution under the pinned reference emulator is the ground truth.
  Preserve the original's decisions; implement the services it calls. Unknown calls,
  control flow, code writes, ports, device accesses and interrupts are named loud stops,
  never guessed successes. A fallback or a no-op is not evidence that a path is safe.
- Third-party descriptions of the game's formats or engine (fan documentation,
  reimplementations) are hints only: anything taken from them is INFERRED until the
  original's code or the reference confirms it, and no third-party code is copied.
- Correctness needs tests against the original and positive completion signals. A
  timeout or an unreached probe is not a pass; a negative observation needs a control.
  Plant defects in every new gate and see it fail. A smoke check of a playing image needs
  a positive pass condition, not only a loud stop.
- No performance claims without matched-workload measurements.
- Run tests and long jobs at `nice -n 10` and within `$AMIGA_JOBS` (half the logical CPUs,
  from the shared `env.sh`), never one job per core: other projects share the machine.
  Bound runs by CPU time or emulated time; wall-clock limits only catch a stuck run.
- Never kill emulators or debuggers by process name (`pkill dosbox-x`, `pkill fs-uae`,
  `pkill gdb`); other projects run them. Kill only this project's recorded PIDs through
  the shared `FSUAE_COMMON` helper. DOSBox-X ignores SIGTERM. Never edit a running shell
  launcher. Launch FS-UAE only through the shared named presets, never a bare `--cpu`.
- No personal paths or paths into other projects in tracked files. Name other projects
  by name. `~/.local` and `~/.local/share/amiga` are the allowed conventions. The repo
  path contains spaces: quote every path in recipes and scripts. Trees that cannot
  live under a path with a space (DOSBox-X's autoconf build) go under `~/.local/src/`,
  linked from ignored `tools/vendor/`. Mount the reference's C: by a relative path: an
  absolute host path reaches guest RAM.
- Pin every input by SHA-256 or commit in `manifest/` and verify it before use.
  Leave the originals untouched. A differing output moves to `.replaced/`, never deleted.
- Before building any tool, emulator patch, runtime service or platform piece, check
  Secret Weapons of the Luftwaffe, Wing Commander 2, X-Wing, Ultima Underworld and
  Comanche for it (`docs/port-plan.md`, "What the earlier ports have"). Copy and adapt at a
  commit pinned in `manifest/references.tsv`, with a one-line provenance header in each
  copied file. Once the import starts, keep a row per change to an imported file in
  `docs/upstream.md`.
- Shell scripts must work with macOS `/bin/bash` 3.2.
- `docs/open-work.md` is the only work queue. Remove completed items in their commit.
  Docs describe the current state; history belongs in Git.
- Names live in `disasm/symbols.csv` once analysis begins. Addresses use the original's
  own numbering, `(module, offset)` relative to the module's load image, never Amiga or
  emulator load addresses. Label evidence MEASURED, DERIVED or INFERRED.
- Owner decisions live in `docs/design.md` and change only with owner authorization. Ask
  at genuine decision points; proceed on documented defaults otherwise.

## Translator and runtime

The phase gates are in `docs/phases.md`; a phase starts only when the one before has passed.
These rules come from AmigaXDev's shared playbook (§7, "Rules for any generator or
translator" and "x86 translated or recovered") and name both failure modes, emulation and
hand-porting.

- `translator/` is a vendored, unedited copy of AmigaXDev `share/x86-translator` and
  `src/runtime/` of `share/dos-runtime`, each with a `VENDOR` file (tree digest, AmigaXDev
  commit, a SHA-256 a file). Never copy either from a sibling port and never edit them here:
  fixes are made in AmigaXDev and synced. `python3 -m amigaxdev.x86tr verify .` and
  `python3 -m amigaxdev.dosrt verify .` run in the generation check.
- This game's translator facts live only in the `port/` package (model, options, generation
  inputs, hooks) and `annotations/*.csv`; its runtime values in `src/port/` (`port_config.h`,
  the port's data tables, hooks); the image model in `tools/td3_model.py`. Send AmigaXDev
  only facts that would change a shared module or its options, and report a shared doc or
  tool that is wrong or missing instead of working around it.
- Guest routines exist only as translator output, with the generator and annotation hash
  header, regenerated byte for byte and never edited. A wrong result is fixed in the IR
  semantics, the lowering or the annotations, then regenerated.
- Hand-written code is the runtime only (DOS and BIOS services, device models, interrupt
  delivery, display, audio, input), named by surface item, never by guest address.
- A native replacement of a guest routine is an entry in an explicit table (guest range,
  reason, oracle), empty by default; callers of a replaced leaf stay generated.
- A native routine is native 68k code. One that replicates 8086-isms is a transliteration, not a
  native routine: a few 16-bit registers or memory temporaries standing in for the 68k's
  registers, register-pair or segment:offset arithmetic, working data in the guest's byte order,
  flags computed for no reader, string loops copied step by step. Hold the working set in data
  and address registers, at its natural width and in native byte order, and convert only at the
  guest-RAM boundary. The same applies to a routine recovered by hand into C or assembly.
- "It did not get faster, and we do not know why" is not a result. Profile a native routine
  against the code it replaces on the same workload, name where the cycles go, then fix it or
  record the measured cause.
- No generated-C CPU emulation: guest registers in native registers, flags virtual, direct
  guest edges as direct native branches, full x86 state only at demonstrated boundaries.
- Generation fails rather than emitting a plausible stub: an unknown call, an annotation that
  is not an instruction start, an unresolvable target. Coverage is reported against the
  reference trace and fails on executed but unclassified bytes.
- IRQ0 is delivered asynchronously (design "IRQ0 delivery"), justified by a generation-time
  proof that the handler's footprint is disjoint from the code it interrupts and by a host-run
  monitor; sync points belong in the test harness only.
- Replace device-bound routines at seams with explicit register, flag and memory contracts,
  not device ports one by one. A spin-wait on a port is a device-model gap; a wait on RAM a
  hook candidate.
- No milestone of a phase counts unless its pixels come from generated code. No captured
  frames, invented behaviour or speculative names in shipped code.

## Validation scope

- Run only the checks relevant to the changed code and its affected callers, consumers
  and shared contracts. State the selected checks and why before running them.
- Keep every selected check, oracle and tolerance. Scope by dependencies, never by
  whether a test passes. Green results for unchanged inputs stand.
- Docs-only changes: consistency and diff checks.

## Project docs

| Document | Read when |
|---|---|
| `README.md` | setting up a checkout: the inputs to supply and the commands |
| `docs/open-work.md` | before starting any work |
| `docs/phases.md` | before starting or closing a phase: the gates and their exits |
| `docs/design.md` | choosing an approach, donor or target; the owner decisions |
| `docs/port-plan.md` | before planning a phase: the plan, what the earlier DOS ports have and the choices they made late that this port makes first |
| `docs/source-inventory.md` | anything about the supplied archive, disks and their contents |

## Shared guidance

Shared guidance starts at `~/.local/share/amiga/docs/index.md`: read the rows that match
the task. It routes to the playbooks, references and shared tools (`docs/environment.md`,
"Shared tools"); this project follows `docs/playbooks/new-port-playbook.md` there. The
environment comes from AmigaXDev's `make setup`, and `amiga/env.sh` sources
`~/.local/share/amiga/env.sh`. Generic lessons go into AmigaXDev's docs (edit them there and
run `make share`); this repository keeps what is specific to this game.
