# Phases

The x86 phase gates of AmigaXDev's shared `docs/playbooks/new-port-playbook.md` (§7, "x86
translated or recovered", and "Rules for any generator or translator"), at the commit in
`manifest/references.tsv`, for this port. Gates are hard: a phase starts only when the one
before it has passed its exit, and no milestone of a later phase counts unless its guest code
is translator output. The translator and the runtime are AmigaXDev's shared
`share/x86-translator` and `share/dos-runtime`, vendored unedited ([design](design.md),
"Approach"); a gate that needs a change to them waits for AmigaXDev's fix and a sync.
`docs/open-work.md` holds the open items of the current phase.

## P1. The reference loop and the proved runtime image

Exit (gate 1):

- One command boots the installed game from a disposable copy of the configured tree on the
  pinned DOSBox-X (`tools/dosbox_x_check.sh` first), reaches named milestones past the
  introduction by guest state, with the copy protection answered by script, and writes RAM,
  VRAM and DAC captures that are equal between two runs (`make ref`).
- Every route's last snapshot has a scene check (stable crops of the frame, the car on the
  road): a route that reaches its milestone in a wrong scene fails.
- The runtime image is proved by two independent captures: the reference's memory at the
  entry equals the image rebuilt from the file by an independent unpacker and the loader
  model (`make entry`).
- Every gate has planted defects that fail it.

## P2. The static and live map

Exit (gate 2):

- The module mechanism, entry points, indirect targets, interrupts, ports, video use and
  device-bound routines are mapped, seeded from the recursive-descent sweep and the traces
  (`annotations/*.csv`, `disasm/symbols.csv`); the external surface is listed
  (`docs/external-surface.md`).
- Static and live evidence agree on the executable surface (a `make static-map-check`): no
  executed byte is unclassified, every referenced address is decoded or counted in the
  reported residue, and every indirect site the traces never ran keeps a guard that stops on
  an unknown target.
- Every code write is classified mechanically (source inventory "Writes to code segments":
  a data ring, 24 patched immediates read live under the shared translator's option, a saved
  vector), with a byte-level trace check per path.
- The IRQ0 handler's memory, port and interrupt-flag footprint is computed at generation time
  and shown disjoint from the code it interrupts (asynchronous delivery, design "IRQ0
  delivery").
- The sync set is frozen with its fingerprint before any long reference is recorded.

## P3. x86 semantics, differential-tested

Exit (gate 3): the shared translator's IR semantics for every instruction form this game
executes pass the differential test against Unicorn, flags included where consumed, with the
reference's undefined-flag profile; generation reports coverage against the reference trace
(executed guest instructions translated, interpreted, replaced or untranslated) and fails on
executed but unclassified bytes.

## P4. The 68020 back end on a host 68k core

Exit (gate 4): block lowering under the shared memory and register contract (byte-reversed
guest RAM with biased segment bases, SP/BP mirrored, virtual flags) is green against the IR
on a host 68k core, and the host build runs game code in lockstep with the reference to the
first milestones, stopping at the first difference.

## P5. The vertical slice on the A1200 model

Exit (gate 5): an image built from generated code boots on the shared `a1200-030` FS-UAE
preset, reaches the drive and shows its frames on an AGA 256-colour screen, with the timer
delivered asynchronously, the keyboard and joystick read, and a smoke check with a positive
pass condition (a probe at a named state). Only then is the port completed or optimised.

## After P5

- The playable pre-alpha (design "Early release"): once driving works and its scenes match the
  reference, before whole-game lockstep.
- The copy-protection bypass validated against the original's two-minute limit (design "Copy
  protection", `make two-minutes`: passed); whole-game lockstep against the reference's
  right-answer run.
- The frame cap at 5 passes a second, then the separation of simulation and rendering (design
  "Frame rate").
- Speed work with a deterministic cost meter, then the WHDLoad release.
