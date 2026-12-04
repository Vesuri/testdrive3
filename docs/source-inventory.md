# Source inventory

What the owner supplied, as received. Git ignores every file named here; `manifest/` pins
their SHA-256 and `make verify-input` / `make dos-disks` check them before use.

## The installation source

| Path | Bytes | SHA-256 | What |
|---|---:|---|---|
| `tmp/originals/003367_test_drive_3.7z` | 602,342 | `fe187eabedf92c5631bddea661ec32333ac4439e985d5d9d42ef441c0626bdde` | 7-Zip (LZMA2, solid) holding one folder `003367_test_drive_3/` with three floppy images, dated 2016-10-06 inside the archive |

`make dos-disks` extracts the images, read-only, into `tmp/dos/disks/`:

| Image | Bytes | SHA-256 |
|---|---:|---|
| `disk1.img` | 368,640 | `a8407c4cf4635d2856fec2e06e150741f2be4058433bcccb1a0bee8efdf66f43` |
| `disk2.img` | 368,640 | `46d5dc89d3e88f87de72716f02550d0a959fb71201ef94e7e8ae7796776a3495` |
| `disk3.img` | 368,640 | `47841fec47749a672ca0e236e5861dd3114156eb216229ac539d059b5c7aafcd` |

`make inspect` reads the images directly (`tools/inspect_disks.py`), checks them against
7zz's FAT reader, and reproduces everything below into `tmp/dos/inspect/report.json`;
`manifest/dos-disk-files.sha256` pins every file and `manifest/dos-unpacked.sha256` the
unpacked executables. `make test-inspect` plants defects in the unpack, census and FAT12
checks and requires each to fail.

## The disks

All three are 360 KB 5.25" FAT12: 512-byte sectors, 40 × 2 × 9, two sectors per cluster,
112 root entries, media FDh, 354 data clusters, no subdirectories, no clusters the FAT
marks used that no file owns (MEASURED). None has a volume label or an extended BPB
(MEASURED), so no disk is identified by its label. Disk 1's boot sector is the IBM 3.3 one;
disks 2 and 3 carry the same MS-DOS 3.3 boot sector (MEASURED by hash).

| Disk | Role (from INSTALL.EXE's prompts, INFERRED) | Files |
|---|---|---|
| 1 | BOOT DISK | `TD3.EXE` (124,447, 1991-08-02), `DATAA.DAT` (124,614), `INSTALL.EXE` (5,869), `SETUP.EXE` (5,245), `INSTR.DAT` (1,863), `README` (730) |
| 2 | PROGRAM DISK | `DATAB.DAT` (248,685, 1991-02-06) |
| 3 | MASTER PLAY DISK | `DATAC.DAT`, `PLAYDISK.DAT` (178, begins `MASTER PLAY DISK` and names CCERV, CDIAB, CMYTH), the cars `CCERV`, `CDIAB`, `CMYTH` (`.DAT`, `.LST`, `.POB` each) and the scenery `SCENE01.DAT`/`.LST` |

No file name repeats across the disks and every label is equal (none), so the shared
reference allows one union A: directory for the scripted install (MEASURED). Dates run
from 1990-09-17 to 1991-08-02 (MEASURED).

## The release

`TD3.EXE` holds the string `TEST DRIVE III Version 2.0` (MEASURED); it is dated 1991-08-02,
months after the other files (MEASURED), so this is a revised release rather than the
first (INFERRED). The text is English (MEASURED: the menus and prompts). All three
executables link the Microsoft C run-time library (copyright 1988, MEASURED string; Microsoft C
5.1 is INFERRED from the year).

## Installer and configuration

- `README` documents the procedure: `INSTALL` from the boot disk to the hard disk, `SETUP`
  in the installed directory for graphics and joystick, `TD3` to play (MEASURED).
- `INSTALL.EXE` asks for a drive letter and a directory, then for the PROGRAM and MASTER
  PLAY disks, and copies each with `copy *.*` through `c:\command.com` (MEASURED strings;
  the guest must have `C:\COMMAND.COM` or it prints `COMMAND.COM not found`, INFERRED).
  It has no archive format: the installed files are the disks' files (INFERRED until the
  scripted install, open work).
- `SETUP.EXE` writes `td3.cfg` with a video choice (VGA/MCGA 320×200 256 colours, EGA 320×200
  16, Tandy 320×200 16) and an audio choice (PC single-voice, Tandy 3-voice, CMS, MIDI
  MT-32/LAPC-1, Ad Lib or Sound Blaster) (MEASURED strings). The owner chose VGA 256 and Ad
  Lib/Sound Blaster for the reference install (2026-11-30).
- `TD3.EXE` itself offers keyboard only, joystick steering digital and joystick steering
  analog, with a joystick calibration prompt, and asks for 556K free (VGA, Tandy) or 526K
  (EGA) (MEASURED strings).

## The installed and configured tree

`make dos-install` (`tools/dos_install.py`) runs `INSTALL.EXE` and `SETUP.EXE` on the shared
reference DOSBox-X from a union A: of the disks' files and an empty C: holding only
DOSBox-X's `COMMAND.COM` (MEASURED):

- `INSTALL.EXE` proposes drive C, directory `\TD3`; with every disk's files on A: it asks for
  no disk and copies 19 files to `C:\TD3`: every disk file but itself, byte-identical to the
  disks (MEASURED; `manifest/dos-installed.sha256`). Two independent installs are identical.
- `SETUP.EXE` asks video (A–C) then audio (A–E) and confirms; A and E (the owner's choice)
  write a 6-byte `TD3.CFG`, `00 00 04 00 00 00`, and change nothing else (MEASURED;
  `manifest/dos-configured.sha256`). The bytes read as video index 0 and audio index 4 in
  menu order (INFERRED).
- The EXEPACK stubs run as on a PC in this build and print `Packed file is corrupt` when
  loaded below 64 KiB with A20 on (MEASURED: the install without `loadfix` is the negative
  control). `loadfix -a` fills the low 64 KiB only; a full `loadfix` (64K) leaves 544K free
  and `TD3.EXE` then stops with its `Not enough RAM` message (MEASURED). The DOSBox-X machine
  gives 608K free conventional memory, DOS high, 80K UMB, 15 MB EMS and XMS (MEASURED, `mem`).
- With A: lacking disk 3's files the installer waits for the MASTER PLAY DISK (MEASURED: the
  second negative control).
- `TD3.EXE` is in mode 13h by 1.5 s and shows its title screen at 9.5 s of emulated time at
  fixed 25,000 cycles (MEASURED, headless, VGA dump); `make dos-play` opens it in a window on
  a fresh copy.

## Data files

`DATAA.DAT`, `DATAB.DAT` and `DATAC.DAT` hold no names; the member names (`*.LZ` images,
`*COLR.BIN` palettes and others) appear in `TD3.EXE`, so the executable indexes its own
containers (INFERRED). The `.LZ` suffix suggests a compressor of the game's own (INFERRED).
Both are P2 work; the installer copies the containers whole. `TD3.EXE` also names
`A:dataX.dat` and `A:PLAYDISK.DAT`, so it reads drive A: when run from floppy (INFERRED).

## The executables

All three are MZ files packed with Microsoft EXEPACK: no relocations in the MZ header,
entry at the stub's paragraph:0010h, the 16-byte EXEPACK header (signature `RB` at offset
14, no skip field) and the stub's `Packed file is corrupt` message (MEASURED).
`tools/unexepack.py` is an independent decoder written from the format; the inspector runs
each packed file's own stub under Unicorn to its far jump and requires the same image byte
for byte (relocations undone), the same relocation set, the same entry and stack registers,
no interrupt raised, and that the stub's output instructions wrote exactly the decoded span
(MEASURED). The reference always runs the packed originals.

| File | Packed load module | Unpacked image | Relocations | Entry | Stack |
|---|---:|---:|---:|---|---|
| `TD3.EXE` | 123,935 | 165,744 | 1,381 | 1913:001C | 2A5B:0E0E |
| `SETUP.EXE` | 4,733 | 4,512 | 4 | 0000:0728 | 0156:0800 |
| `INSTALL.EXE` | 5,357 | 5,264 | 4 | 0000:0A94 | 015E:0800 |

The rebuilt files' minimum allocation keeps the packed file's total memory request
(DERIVED). No overlay data follows any load module (MEASURED). A separately loaded driver
or overlay is not visible in the files: the sound and video code appears to be inside
`TD3.EXE` (INFERRED, below).

## The CPU-mode census

A recursive descent from each unpacked entry point (`make inspect`), following direct
transfers and far transfers whose segment field is a relocated word:

| File | Instructions reached | Bytes reached / image | Forms above 8086 | Unresolved indirect transfers |
|---|---:|---:|---|---|
| `TD3.EXE` | 33,918 | 87,237 / 165,744 | none | 19 jmp, 6 call, 5 far call |
| `SETUP.EXE` | 1,331 | 3,004 / 4,512 | none | 1 jmp, 3 call, 4 far call |
| `INSTALL.EXE` | 1,770 | 3,952 / 5,264 | none | 2 jmp, 3 call, 4 far call |

- Every reached instruction is 8086 (MEASURED for the statically reached code): no 80186
  forms, no 286 system instructions, no 66h/67h prefixes, no FS/GS, no x87. The code behind
  the 30 unresolved indirect transfers in `TD3.EXE` is not yet covered, so the whole-program
  answer needs the trace (P1, P2); for now the program is 16-bit real mode (INFERRED from
  this and from the 1990 Microsoft C toolchain), the real-mode lineage's case.
- The single `popf` sits in an MPU-401 routine (ports 330h/331h), not a CPU probe; no
  reached `pushf`/`popf` pair tests FLAGS bits 12–15 (MEASURED). No CPU-type probe was found.
- One overlapping decode is explained: the padding byte after `push cs / call [0C390h]` at
  1913:00DC, the run-time's exit, which does not return (DERIVED). The inspector fails on any
  other overlap or on any form above 8086; planted 80186 and 386 forms fail it.
- `TD3.EXE` calls INT 10h, 1Ah, 20h and 21h and no INT 16h or 33h (MEASURED, reached code):
  no BIOS keyboard and no mouse driver calls, so the keyboard is likely read through its own
  IRQ1 handler (INFERRED). It programs the PIT (out 43h, 40h; reads 40h and 42h) and port 61h
  (MEASURED): timer reprogramming and the speaker. Two INT 1Ah AH=0 reads form a BIOS-tick
  wait (DERIVED). 127 `in`/`out dx` sites reach the VGA, sound and joystick ports (to be
  mapped in P2).

## Pacing

- `TD3.EXE` installs its own IRQ0 handler (0C15:10E6, via INT 21h AX=2508h at 0C15:10B2) and
  sets PIT channel 0 to divisor 2000h, 145.6 Hz; it restores divisor 0 on exit (0C15:10CD)
  (MEASURED, static). Each tick calls the sound code (1AA1:03DA), increments the word at
  DGROUP:00A0 and chains to the BIOS handler every eighth tick, keeping 18.2 Hz there
  (MEASURED, static). The handler runs at 145.65 Hz on the reference (MEASURED, `make pace`).
- The driving loop's head is 078C:008A: each pass stores the ticks elapsed since the previous
  pass in the byte DGROUP:B6C2, and the loop at 078C:031D does not start the next pass before
  5 ticks have passed (MEASURED, `make pace`, traced with call probes):

  | Cycles | Passes a second | Ticks per pass |
  |---|---:|---|
  | fixed 25000 | 29.13 | 5 on all 822 |
  | fixed 6000 | 15.63 | 8–15 (8 on 269 of 633) |

  At 25,000 cycles the 5-tick cap binds and the game runs at its ceiling, 145.6/5 = 29.1
  passes a second; at 6,000 a pass takes longer than the cap. Both runs are deterministic
  (the 6,000-cycle numbers repeat exactly).
- The only executed reader of DGROUP:B6C2 is 0A81:000A, which multiplies (ticks + 17) by the
  word DGROUP:121E and by 7 before a chain of long-arithmetic calls (MEASURED: the executed
  bitmap; what the product drives is not yet known). A step of (ticks + 17) grows only from
  22 at 5 ticks to 46 at 29, so it compensates a slow frame only in part (DERIVED).
- The race clock on the dashboard advances about 0.2 game seconds per pass at both speeds:
  5.79 game seconds per emulated second at 29.13 passes (0.199 a pass) and 3.04 at 15.63
  (0.195 a pass), read from the script's screen dumps to the clock's 1-second resolution
  (MEASURED). On a machine at the cap the clock runs 5.8 times faster than real time; it
  would match real time at about 5 passes a second, a rate a 1990 PC may have drawn
  (INFERRED). This agrees with the owner's observation that the game runs far too fast at
  any usable cycle setting while the music, on IRQ0, keeps its speed (owner, 2026-11-30).
- Waits for the next tick at 01EE:0202 and 0C15:094F run during loading and the
  introduction, not while driving (MEASURED).
- A frame limiter or a fixed simulation rate in the port changes behaviour and is an owner
  decision (shared `playbooks/fixed-time-simulation.md`).

## Copy protection

After the main select screen the game asks for a code-wheel answer ("Use the Pacific --
Yosemite wheel, Jaguar Top Speed, and enter the correct answer"). A wrong answer gives
"Wrong. You may play for 2 minutes." and starts the drive (MEASURED, `make pace` route);
`tools/dos/drive.script` enters a wrong answer. Where the check lives, and what ends the drive
after two minutes, is not yet traced.

## Not yet known

What the (ticks + 17) step drives, whether anything calibrates to CPU speed, its memory and EMS/XMS use, the copy protection's code, the
`.DAT` container and `.LZ` formats, and the code behind the unresolved indirect transfers.
