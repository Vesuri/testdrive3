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
- The sound driver's tick (1AA1:03DA) saves every register, sets DS to DGROUP and calls two
  hooks, `call [0C8C6h]` (1AA1:0D20) and `call [0C8C4h]` (1AA1:0E59), words the image holds and
  no instruction stores. Five device hooks, DGROUP:C8BA–C8C2, hold 03D9h (a `ret`) in the image
  and are loaded together at 1AA1:02A9 from tables at DS:C8E2 indexed by the sound device; with
  the Ad Lib they are 07E3h, 08C5h, 09A5h, 09C6h and 0888h in every snapshot after the load
  (MEASURED, 919 snapshots). Two dispatches go through DGROUP:C942: the event table DS:C929
  (8 constant entries, the index 0–7 by masking, DERIVED) and the command table DS:CAF0
  (entries 1–12 constant; the command is clamped to 9 above 12 but not below 1, and entry 0
  is a variable, not a code pointer, DERIVED) (`indirect.csv`, `irq-hooks.csv`).
- The tick's command loop (1AA1:0E59) walks the three music channels 2, 1, 0 (DS:CAEF+n, FFh
  idle) and stores each channel's script pointer back to DS:CADD+2n at 1AA1:0EA5. An idle
  channel skips to that store without loading SI or DI, so an idle channel 2 stores the
  interrupted program's DI to DS:CADD (SI 0 from 1AA1:0D20, DERIVED): DS:CADD took 7 values
  in the snapshots, CB18h, C824h, F931h among them, where the image holds 0 (MEASURED).
  Channel 0's pointer is read only while channel 0 plays (1AA1:0E6F, after its byte is not
  FFh) and is set when it starts (1AA1:0E41, after the byte at 1AA1:0E38), and channel 0
  never played in any snapshot (the channels fill from 2), so the value is never read on
  these routes (MEASURED, 919 snapshots; DERIVED from the four accessors 1AB2E, 1B851, 1B87F
  and 1B8B5).
- The channel scripts (DGROUP 91FEh–93FEh on these routes) are command words, each followed
  by its operands: 1, 3, 6 and 8 take 4 bytes, 5, 7 and 11 take 2, and 2, 4 and 10 none; 7
  marks a loop start, 8 loops back to it while its count lasts, 9 ends the script and 12
  jumps to the word that follows it (DERIVED from the handlers). Walked from every live
  pointer and loop mark in the 1,086 snapshots with the game's IRQ0 installed, the commands
  are only 1, 3, 5, 6, 7, 8, 10, 11 and 12, the only jump target is 9394h, and command 11's
  operand, an index into DS:C5EC, is 0Ch, 12h, 1Fh or 52h (MEASURED: the songs these routes
  played). The tables DS:C5FC–C60B (0Eh–2Ah) and DS:C6FC–C70B (0–19h) and the note tables'
  pointers DS:C8CA = C95Eh and DS:C8CC = C946h hold one value each in all of them (MEASURED;
  the pointers are stored once, at 1AA1:02D9 and 02E0, with the device hooks).
- The song itself is an event stream behind the far pointer DS:C7F1, read at 1AA1:041F: a
  status byte (the event type in bits 4-6, a channel in bits 0-3 that DS:C6FC maps to a
  voice), its data (the lengths per type at DS:C939: 2, 3, 2, 1, 2, 1, 1, 1 bytes, status
  included) and, after a status with bit 7 set, a delay of one byte or, with its bit 7, two;
  FCh ends the song (DERIVED from 1AA1:041F-0481 and the event functions). Walked from the
  live pointer in every snapshot with the game's IRQ0, each walk ends at an FCh, with only
  types 0, 1, 2 and 7; the notes are 1Ah-58h, and those of channel 9 (voice 9, the
  percussion path of the device hooks) 24h-2Fh, which index the drum table DS:C9E4 at
  0-0Bh, whose bytes there (06h-0Ah) are constant (MEASURED, 1,088 snapshots: the songs
  these routes played). 1AA1:07F0 indexes that table by the note - 24h without the clamp
  1AA1:0902 applies, so a drum note of 1Dh-22h would read the script-pointer slots DS:CADD
  (DERIVED; none occurs on these routes).
- A fade (DS:C592, started only by 1AA1:004F with a nonzero mode) ends at 1AA1:04B0 by
  stopping every voice through 1AA1:000A, which returns BX = FFFFh. On that tick the song
  step at 1AA1:0413 still runs, so if its event countdown DS:C7EF expires on the same tick
  the event read at 1AA1:0431 indexes DS:C5FC rather than DS:C6FC (DERIVED). No fade ran on
  these routes: DS:C592 was 0 in every snapshot (MEASURED).
- The sound effects (open work 4): every effect is asked for at 0C15:111B with AX (0C15:110E
  its far wrapper taking the number on the stack): 0 stops them all (1AA1:1076, the busy table
  DS:912C set to FFh), N + 80h stops effect N if its channel (DS:912C+N) still plays it (DS:CAA9
  by channel; 1AA1:00F0), N up to 17h starts it from DS:9114+N and the data at the word
  DS:9144+2N (14h becomes 17h with DS:954C set); nothing while DS:009C is not 1 or DS:008F is
  set, nor with DS:9441 set but for 2 and 6 (DERIVED). The driver picks the channel (1AA1:0DBD, in
  AL), stored by 0C15:11D4 (TD3.EXE+0D324) into DS:912C+N. In a drive the engine holds OPL
  channel 5 and the other effects take channel 4; the siren took 5 and moved the engine to 4,
  and the crash took 5 (MEASURED on the host), so a new effect can cut off the one on its
  channel. DS:CAA9 by channel stays set only for the long effects (1, 14h): the short ones end
  within a pass, 0 being idle (MEASURED). Started alone on the host image (one of the game's own
  94h requests turned into N), 0Ch and 16h write the same registers (MEASURED). The map, with
  its evidence:
  - 1, the engine (0E0A:230D, asked for every pass and started again only when stopped;
    INFERRED). Its pitch is written each pass by 0E0A:2313-235E into the driver's word DS:C821
    + 2 x channel (channel DS:912D): (DS:1298, the engine speed, at most 5DCh) x 4 + 1300h, +
    400h unless DS:943C bit 20h, low 7 bits cleared (DERIVED); the channel's OPL frequency
    follows it through the gears, rank correlation 1.000 with the accelerator held (MEASURED).
  - 2, the crash (078C:1BFD; on the reference with the accelerator held from pass 30, the crash
    at pass 98, MEASURED).
  - 4, a jolt (0E0A:4491, with the shake's countdown armed; MEASURED on the host).
  - 0Ah and 0Ch, the hit of a traffic sign (the owner, by ear on the effects' renders,
    2026-12-15), and 0Bh: all three requested at 0E0A:0D73-0E21 every fourth pass by DS:B742,
    0Ah with DS:B68B 1 or by the generator DS:00D4, 0Ch by DS:00D2, and 0Bh also at 0E0A:01BC
    marking DS:943C bit 100h above speed 14h (DERIVED, static; 0Bh unnamed, earlier taken for
    the police).
  - 0Eh, the radar detector's beep (0E0A:0CD5 every 16th pass by DS:B6C5 while DS:B6C4 / 16 is
    set): 0E0A:5F11-6086 walks the objects of kind 11h or 30h (flag 2000h) each pass, DS:B6C4
    the strongest signal by distance (21h within 800h, 11h within C00h, else the table
    DS:6338) (DERIVED; MEASURED on the host).
  - 0Fh, 10h and 11h, tyre screeches (096F:12E5-135D, stopped with 8Fh and 90h; 11h also at
    096F:0893 and 08ED; INFERRED, the owner by ear).
  - 13h, the thud of a collision that is not a crash, a jump's landing or a hill hit hard
    (096F:0608, a height difference against a limit; the owner, by ear on the reference).
  - 14h (17h), the siren of a chasing car (0E0A:6086 while DS:9421, the objects with flag
    4000h in range, is set, 94h when none is; DERIVED, MEASURED on the host; police INFERRED
    from the radar).
  - 6, driving into water (078C:1A14, after a 160-pixel-wide image is drawn; the owner, by ear
    on the effect's render, 2026-12-15); plays Test Drive II's crash (owner, 2026-12-15).
  - Unnamed (FM in either mode, owner 2026-12-14): 0Bh, 3 (0E0A:334E), 7 (0E0A:5E01),
    8 (0E0A:5E2A), 9 (0E0A:4F7C), 0Dh (0E0A:3391), 12h (0E0A:459D); 5, 15h and 16h have no caller anywhere in TD3.EXE (no request of them in the whole
    binary, traced or not; 5 and 16h render close to 0Ch).
- The driving loop's head is 078C:008A: each pass stores the ticks elapsed since the previous
  pass in the byte DGROUP:B6C2, and the loop at 078C:031D does not start the next pass before
  5 ticks have passed (MEASURED, `make pace`, traced with call probes):

  | Cycles | Passes a second | Ticks per pass |
  |---|---:|---|
  | fixed 25000 | 26.89 | 5 on 929 of 1,105, 6–9 on 175, one pause of 239 |
  | fixed 6000 | 15.31 | 8–15 (8 on 252 of 619) |
  | fixed 3000 | 8.76 | 14–33 (15 on 114 of 344) |
  | fixed 2500 | 7.18 | 16–36 (19 on 64 of 280) |
  | fixed 2000 | 5.62 | 22–44 (23 on 109 of 216) |
  | fixed 1800 | 4.87 | 24–50 (25 on 68 of 186) |

  At 5 passes a second the game runs at real time (the race clock, below), so relative to
  real time the game runs 0.97 times at 1,800 cycles, 1.12 at 2,000, 1.44 at 2,500, 1.75 at
  3,000, 3.1 at 6,000 and 5.4 at 25,000 (DERIVED). Below about 6,000 cycles no pass meets the
  cap, so the 5-tick wait never iterates, and the rate follows the scene: on the same route
  a pass takes from 24 to 50 ticks at 1,800 cycles, so the game's speed swings by a factor of
  two between scenes.

  At 25,000 cycles the 5-tick cap binds on most passes, 145.6/5 = 29.1 a second, and the
  heavier scenery later in the drive takes 6–9 ticks; at 6,000 every pass takes longer than
  the cap. The route answers the code wheel right, so the drive is not cut at two race-clock
  minutes (with a wrong answer the first 28 s gave 29.13 and 15.63, all capped at 25,000).
  The runs are deterministic (repeated runs give the same numbers).
- The only executed reader of DGROUP:B6C2 is 0A81:000A, in the routine 096F:0000 (called at image
  offset 156C5, after the race-clock update at 0EA0:00BC): it multiplies (ticks + 17) by the word DGROUP:121E and by 7, scales
  the product through long-arithmetic calls and adds it to, or with DGROUP:124C negative
  subtracts it from, the word DGROUP:1248; DGROUP:1246 then follows DGROUP:1248 by a limited
  step (MEASURED, static and the executed bitmap). The names steering target and steering
  angle are INFERRED. This is the only per-tick term found: a step of (ticks + 17) grows only
  from 22 at 5 ticks to 46 at 29, so it compensates a slow pass only in part (DERIVED).
- The race clock starts only when the car first moves: parked in P from the drive's start it
  stays at 0:00.0 for 1,700 passes with either answer, so a parked wrong-answer drive never
  reaches the two-minute end; once started it runs while the car stands braked (MEASURED,
  fixed 25,000 cycles).
- The race clock advances exactly one count a pass: 0EA0:00D2 increments DGROUP:B6BC, and at
  5 it clears it and increments the seconds (DGROUP:B6BF), at 60 the minutes (DGROUP:B6C0),
  which stop at 59; DGROUP:9441 nonzero holds the clock (MEASURED, static; snapshots on six
  consecutive passes at 25,000 cycles show one count each and the seconds stepping on the
  fifth). So a pass is 0.2 race-clock seconds whatever the ticks, and the clock runs at real
  time at 5 passes a second, a wait of 29 ticks (145.65 / 29 = 5.02 a second) (DERIVED). At
  the cap the clock runs 5.8 times faster than real time, which agrees with the owner's
  observation that the game runs far too fast while the music, on IRQ0, keeps its speed
  (owner, 2026-11-30).
- The car's motion is per pass too. Holding the accelerator from the 30th pass (Chevrolet
  CERV III, the default car, 25,000 cycles) the word DGROUP:1292 went 6, 15, 29, 34, 50, 55,
  68 at 5-pass steps and levelled at 134–138 by pass 100 (MEASURED, a call probe at 09ED8
  that sees it on the stack). Read as miles an hour (INFERRED: the name, from its range), that
  is 0 to 60 in about 32 passes: 6.4 s at 0.2 s a pass, about 1.1 s at the cap. The physics
  steps at the same 0.2 s a pass as the clock (INFERRED from the plausible 0–60 time).
- At fixed 1,800 cycles script taps (`key up`, three every 3 s) never move the car: at the
  150th pass it stands on the start line with the shifter in P, the speed word DGROUP:1292
  at 0, the opponent gone and the race clock running (MEASURED, 10 VGA dumps). Keys held on
  pass-head visits (`DOSREF_KEYS`, 2,000,000 instructions each) drive it: three taps of A and
  then the accelerator give speed 16 at the 60th pass, 68 at the 90th and 128 at the 120th,
  entering a cutting; unsteered, the car leaves the driving loop after the 134th pass
  (MEASURED, `make ref`'s route). Three taps of Z instead give speed 9 with the view ahead
  all sky (colour 116) and the road only in the mirror (MEASURED, one run). Read as A
  shifting up out of Park and Z down or into reverse (INFERRED: the key roles, from the
  series' documentation and these frames).
- The CERV III's automatic D-to-2 shift can peg the tachometer in the original (owner's
  drive, 2026-12-15). Z from D selects gear index 4 (0E0A:0212). Once coupled, the
  engine speed DS:1298 is the road speed DS:1292 multiplied by the gear ratio, 100/10
  in this gear (096F:07CC-07F4, DERIVED). The tachometer uses DS:1298 shifted right by
  five and capped at DS:CC26, which is 28 for this dashboard (096F:1289-12B3). On the
  DOSBox-X reference at 1,800 cycles, shifts with 68, 94, 104 and 117 mph on the first
  coupled pass in 2 gave engine speeds 680, 940, 1,040 and 1,170 and needle positions
  21, 28, 28 and 28 out of 28 (MEASURED). A shift with 81 mph in 2 gave 810 and 25/28.
  On the next pass the automatic shifted back to D at 79 mph, selected gear index 5
  (139/10), and reached 1,098 and 28/28 (MEASURED). Starting each host comparison from
  the same state in D, the whole-pass and fixed-step images reached the same peak engine
  speeds in 2 (550, 830, 950 and 1,130) and the same peak needle positions after the
  shift (17, 28, 28 and 28), within four game ticks of each other (MEASURED). On
  a1200-040 the low-speed shift peaked at 21/28 and the shift with 107 mph in 2 reached
  28/28, the dashboard's 8,000 RPM mark (MEASURED).
- The random-number generator is 0000:0F30, a linear congruential step on the long word
  DGROUP:00D2 (multiplier 41C64E6Dh, increment 3039h), returning the high word masked to 15
  bits (MEASURED, static). The driving loop calls it once a pass at 078C:0295 and once on
  every iteration of the 5-tick wait at 078C:031D, and discards both results, so they only
  advance the generator (MEASURED, static: the locals are never read). The wait for the next
  tick at 01EE:0202, in the introduction's tick-paced animation (145 steps), calls it on each
  iteration too (01EE:01FA); its local is passed to 0000:0F58, which writes 0 to it on entry,
  so that result is discarded as well (MEASURED, static). None of these waits counts its
  iterations: no CPU-speed calibration was found in them (MEASURED, static). At 25,000 cycles the
  right-answer route makes a median 6,817 wait iterations a pass (0 on 187 of 1,105 passes,
  at most 14,449) and exactly one other call a pass; at 6,000 cycles the wait never iterates
  (MEASURED, call probes). Every random choice therefore depends on the machine's speed:
  the code-wheel question at 6,000 cycles differs from the one at 25,000 (MEASURED,
  `tools/code_wheel.py`). A port comparable with the reference has to make the reference's
  number of generator steps in each wait, recorded per wait in the reference run, or the
  comparison has to start from a captured generator state (DERIVED).
- **Work per pass, for pricing the target** (shared playbook §2): snapshots at the pass head
  and at the wait's entry on passes 1,050–1,099 of the right-answer route at fixed 25,000
  cycles, the heaviest stretch of the drive (6–9 ticks a pass in `make pace`), count a
  median 442,786 instructions of work a pass (428,008–513,972) and a median of 8 in the wait
  (MEASURED, the snapshots' instruction counts). These passes are set by the work, not by the
  cap. Their 41–62 ms are 1.0–1.5 million emulated cycles, 2.5 to 3.4 cycles an instruction,
  so DOSBox-X's cycles are not instructions here (the 754,036 Ad Lib status reads and the
  retrace polls are the likely cost, INFERRED); price from instructions. With the shared
  ratios (DERIVED, not yet checked on this game): about 50 cycles of a 68030 an x86
  instruction gives 22 million cycles a pass, about 2.3 passes a second on a 50 MHz 68030;
  9.9 68k instructions an x86 instruction at 1.3–1.5 cycles each gives 5.7–6.6 million cycles
  a pass, about 4 a second on a 25 MHz 68040, 6–7 at 40 MHz (and 7.6–8.8 on a 50 MHz 68060 if
  its cycles an instruction are no worse, INFERRED).
  Real time needs 5 passes a second. The repeat at double the cycles (`make price`: 40 up
  taps on pass counts, then 60 passes measured) counts a median of 411,672 instructions of
  work a pass at fixed 1,800 cycles (316,703–504,673) and 426,864 at 3,600 (328,282–553,553),
  and 8 in the wait at both (MEASURED): the work in instructions does not follow the cycle
  setting. Pass-counted inputs do not make the two drives the same: the passes' elapsed ticks
  differ and feed the simulation, so the runs agree on their first measured pass (331,904
  instructions at both, 1,800 cycles six passes later) and drift after it; a pass-for-pass
  match needs the reference's ticks replayed per pass (the shared pass limiter's replay). At
  3,600 cycles the drive leaves the driving loop after about 190 passes.
- The waits for the next tick at 01EE:0202 and 0C15:094F run during loading and the
  introduction, not while driving (MEASURED).
- A frame limiter or a fixed simulation rate in the port changes behaviour and is an owner
  decision (shared `playbooks/fixed-time-simulation.md`).
- **The driving pass's calls** (`make pass-map`, `tools/pass_map.py`: the host image's free
  run, the bypass and up-arrow taps, passes 150–153; every guest instruction and access
  attributed to its call path, an interrupt's from its handler's entry to the pop of its frame
  after the handler's exit, since the interrupted code resumes inside a translated block before
  its next label: IRQ0's chain to the previous INT 08h every eighth tick (0C15:10E9) leaves
  through the runtime's BIOS tick, which touches only the frame, its target at 0C15:1099, the
  tick count 0040:006C and the vectors, and an IRQ1 delivered then nests in it; the host image
  is in lockstep with the reference to the drive, `make host-run`, but this route is the host's
  own). Guest instructions a pass at the main level,
  pass 152 (IRQ0 adds 18,000–22,000 a pass and writes about 120 bytes):
  | Site | Callee | Instructions | Bytes written | Inside |
  |---|---|---|---|---|
  | 07AFA | 0E0A:75EB | 88,426 | 33,609 | the race clock 0EA0:00BC (from 156B0), the steering 096F:0000 (156C5, 2,183), and 0E0A:33C2 (1576C, 85,583): 0E0A:4C5F (12,379), 0E0A:384B (27,471), 0E0A:351B (40,586), 0E0A:363B (3,408, writes 26,068 bytes of the frame buffer) |
  | 07B09 | 0E0A:76D4 | 166,831 | 16,624 | 0E0A:313D (161,954): 0E0A:397B (118,266) and 0E0A:27EA (10,887); 0E0A:45BF (4,615) |
  | 07B03, 07B13, 07B4F | 078C:0414 | 75–150 each | 16–46 | |
  | 07B28, 07B2C, 07B30, 07B34 | 078C:10B0, 15BC, 16AC, 193A | 14–35 each | 2–13 | 07B30's stores to A000h directly at rows 114–167, the dashboard |
  | 07B45 | 0C15:13D6 | 739 | 25,932 | `frame_copy` (25,898 bytes to VRAM: rows 11–111; 1,578 of them from the call at 0C15:13DB, rows 11–29, columns 168–255) |
  | 07B55, 07BEB | 0000:0F30 | 32; 72,512 | 22 | the generator; at 07BEB in the capped wait (07BE3), so 72,512 is the cap's waiting, not work |

  Work at the main level, the wait left out, is 270,192–272,335 instructions in the four passes (MEASURED).
  The dashboard is drawn on change: the race clock's digits go to A000h directly
  (rows 8–13, from 156B0) in two of the four passes, the dashboard's (rows 114–167, 07B30) in one;
  the view is copied every pass (MEASURED). Bytes read in a later pass than the one that wrote
  them, other than by the call that wrote them (MEASURED, passes 150–153): 544 from 0E0A:351B
  read by 0E0A:313D, 122 from 0E0A:4C5F read under 0E0A:75EB's call at 156CA, 6 written
  under 0E0A:76D4 (by 0E0A:397B and at 15794) read by the steering, and 117 more in 34 smaller edges;
  state a call keeps for itself does not show as an edge. `drive_input` runs under 07B4F's call, from
  0000:0F9B (16 instructions with the joystick off). Which calls only draw is open work 2a
  and 2b.
- **The driving pass on the Amiga** (`make amiga-price`, `amiga/price.gdb`,
  `tools/amiga_price.py`: `amiga/out/Td3.elf` on the shared `a1200-030` preset, cycle-exact;
  into the drive, ten Up taps, 20 passes, then 6 passes timed at their marks by the emulated
  time, the fields counted at each vertical blank and the beam's line; MEASURED). Fields a
  pass (a field is 1/50 s):

  | Part | Fields, 6 passes | Mean |
  |---|---|---:|
  | 0E0A:75EB (07AFA: the race clock, the steering, 0E0A:33C2) | 0.37–0.41 | 0.38 |
  | 0E0A:76D4 (07B09) | 1.14–1.21 | 1.17 |
  | 07B13 to 07B45 | 0–0.13 | 0.02 |
  | the frame copy's call (07B45: `frame_copy`) | 0.10–0.94 | 0.37 |
  | the rest of the pass's main level | 0 | 0 |
  | the wait (the frame cap, 07BDD) | 7.32–8.39 | 8.05 |
  | the pass | 9.92–10.29 | 10.00 |
  | of it the conversion (c2p, the copper's start, the palette) | 0.01–0.12 | 0.04 |

  Interrupts count where they land, and the present runs in the field task after a vertical
  blank, so its time shows in whichever part it interrupts; `amiga_convert_lines` counts it
  apart. It converted 4–50 rows a pass (`amiga_convert_rows`), 22.5 on average: the c2p takes
  only the rows that changed, and the early drive changes few. The work is about 2 fields a
  pass, so with the cap's wait gone a whole pass would take about 2 fields, some 25 a second
  (DERIVED). A frame that omits the world's calls would take less. A control with only the
  marks around 07B09 gave 1.15–1.23 fields there, so the marks do not change the price. An
  earlier image measured 1.86–1.96 fields there with an unused breakpoint in the platform
  code. The cause of the difference is unresolved.
  The current whole-pass comparison build completed the same timing fixture on `a1200-030`
  with all six passes converting rows and taking 9.93–9.96 fields apiece. The debugger
  records the first visit to the wait in each pass. The swapped-mark plant was caught
  (MEASURED).
- **The drawing's seam** (`make render-seam`, `tools/render_seam.py`: the pass map of passes
  150–157, 400–407 and 1050–1057, the early drive, the car under way and the heaviest stretch,
  and of the same route with the steering held, left at passes 380–395 (mapped over 380–403),
  right from 380 then 460–467, with DGROUP kept at every head; MEASURED). DGROUP is at linear 2C120h on the host image (load
  segment 105Bh), checked by the race clock's count DGROUP:B6BC written under 156B0 in every
  pass; at every head SS is DS and SP F81Eh, and the main level goes no lower than F7D6h. The
  frame buffer is linear 7F570h–8546Fh (95 rows of 256, the frame copy's source). Its writers
  and the calls whose output only they read are the drawing (`annotations/render-calls.csv`):
  under 0E0A:33C2 the projection 0E0A:384B (11472), the scenery's objects 0E0A:351B (11475),
  11490 (1147F), the background 0E0A:363B (11482: 25.5 KB of the frame buffer) and the cars'
  screen entries 12D0C (11485), then 0E0A:76D4, the dashboard's four calls, 078C:12F8 where
  078C:0414 calls it (07D7B, under 07B03, 07B13 and 07B4F: a dashboard element at rows 113–118
  stored to A000h while the steering changes, sharing 08E6C, which reads A000h back, and the
  byte DGROUP:E567 with the dashboard's 078C:15BC) and the frame copy.
  33C2's other calls, 0E0A:4C5F (1146C), 13E0F (1146F) and 13F9D (11488, which writes
  DGROUP:B6C4 for the race clock's next pass), are the world's. The race clock's update draws
  too, its digits straight to A000h on change: a world call kept in the tick. So does a
  message box under the steering (0000:1774 at 0AA70; with right held, at pass 465): it saves
  6384 bytes of A000h at linear 7DC70h, stores the box at rows 113 on, waits on the BIOS ticks
  and restores A000h. Its save area holds the frame buffer's top 1968 bytes when the view is
  tallest (the copy's source then starts at 7EDB0h), which the background overwrites in the
  same pass before the copy reads them. No other world call writes the frame buffer or VRAM.

  The drawing reads 7150 bytes the world wrote, in 67 regions (`annotations/render-inputs.csv`),
  most of them from 0E0A:4C5F: three tables C80h apart at DGROUP 27BE, 343E and 40BE, of which
  the drawing reads a slice that moves with the road (40 words from 2856 early, 72 from 27BE in
  the heaviest stretch); only the second changes, every word by the same step while the car
  moves (+74h a pass at passes 150–155). Then records at stride 140h from A431 to B385, their
  first words cleared as objects leave. Changing every pass: the word DGROUP:124A from the
  steering 096F:0000, and 9457 (a dword, +0Ch to +0Eh a pass) and 9CB9 (+3 or +4) from 156CF;
  in steps: 944C–9456, A1B9, BA88, BA8C, A931 and the records; while the steering is held,
  9445, E55E and 9F39, and E2EA from 078C:0414's other calls; the message box's BA8A; once, at
  pass 389, the world call at 15769 (under 0E0A:75EB: 15134, 15217 and 1528D) writes three
  blocks C80h apart at 24B8, 3138 and 3DB8 and the tables at 9A8B-A2AC, read as the next
  stretch of road (INFERRED); and the generator's byte DGROUP:00D2 (0000:0F30, called at 07B55
  and in the wait), new every pass. 24 regions did not change at any kept head, so their class
  is not yet measured. The drawing's side effects, 10 bytes
  (`annotations/render-effects.csv`): 0E0A:397B's BA39–BA3A and BA4F and BC90–BC92 stored at
  15794, read by the steering in the next pass; BA4F read by the main level; 0E0A:45BF's 957E
  read by 156CF in the next pass; the projection's 663E–663F read by the world call 13F9D
  (11488) in the same pass. No interrupt reads a byte the drawing writes: the sound driver
  reads its song through the event pointer DS:C7F1 (1AA1:041B) and its instruments through
  DS:C91E (1AA1:0934, a block it allocates at 1AA1:0393), and neither reaches the drawing's
  bytes. Taken from ES:DI at the nine read sites over passes 400-699 of host-play's route,
  the driving song's reads stay in linear 922D6h-930F3h (it loops at pass 475 and stays
  there for the 225 passes after), below the drawing's scratch at 95490h-95B17h in the
  same segment 8D47h, and the instrument reads in 4BBBEh-4BBC6h. The drawing's own state, written by drawing calls and read by no world call in these
  windows, is `annotations/render-scratch.csv` (172 regions, 21,782 bytes outside the frame
  buffer and VRAM).
- **The drawing's inputs over long routes** (`make input-survey`, `tools/input_survey.py`;
  MEASURED). Every region of `annotations/render-inputs.csv` read at each pass head from pass
  100, on host-play's route straight to pass 4000, with right held from pass 380 to 4000 and
  with left held from 380 until the car crashes at pass 609 (the crash box with the lives
  left, waiting for a key; BA5C and BA09 change there and nowhere else); each region's
  changes on each route are the list's `survey` column. The stretch load 0E0A:6FCC (called
  at 15769 every pass, its writes under 15134, 15217 and 1528D) replaces its regions in
  steps: on the straight route at passes 425, 719, 1014, 1330 and 1647, far more often with
  the steering held (L4C108, L4C7F2 and L4C86A 194 times to pass 4000 with right held).
  0E0A:4C5F's second table (343E) moves every changing word by one step (+74h, +34h, -34h
  a pass), its first and third (27BE, 40BE) change at the loads and between them word by
  word (the first every pass at 1113-1157 on the straight route, the third at 142-147);
  A437, a word of the record at A431, steps by 1000h and 800h from pass 1114; E50F by 1
  with the steering. 9A39, B383 and BCD7 (from two writers) change on none of the routes.
- **The world in fifths of a pass** (`make substep-probe`, `tools/substep_probe.py`; MEASURED).
  The host image's whole machine (its .data and .bss, guest RAM and the state block, the C
  stack, the heap, the registers and the harness's files, keys and ticks) put back at a pass
  head and the pass run again gives the same heads over 300 passes (IRQ0 counted from each
  head). The pass run 5 times from each head, the speed, heading, target heading, position,
  filter, distance and the objects' positions advanced a fifth of each run's change, the
  rest the fifth run's, against the 5 Hz run from pass 400 (the generator synced): straight,
  equal for 6 passes, then x 2.3 a pass ahead (0.5% of the travel) and the record ring parted
  at pass 623; with right held, x and z 29 and 17 off after a pass, as forward Euler along
  the curve gives ((1 - 1/k)/2: 18 and 11 at k = 2), the heading 1 to 2 passes of steering
  off, and a stretch load in another pass from 465 (the race clock counts that pass's ticks,
  244 more at 00A0). The game's tick count DGROUP:00A0 and the generator 00D2 follow each
  pass's length, so a load that falls in another pass moves the clock as well.
- **The world's state** (`tools/world_trace.py`; MEASURED). Every guest RAM access of a pass
  on the host image but the drawing calls', over passes 401-440 straight and with right held:
  of the bytes the pass writes, about 300 are read before they are written (carried from pass
  to pass) and 8,700-9,600 written first (derived every pass). The carried ones: the heading
  1246 and target 1248, the speed 124A, the position 125A-1265 and its history rings
  1266-127D, 1298, 129A, 12A0, the record ring's offset 16D0, the objects' positions
  (A56F-A92E) and other state arrays (A92F-AE88), the race clock B6BC-B6C0 (0E0A:0A1C, a fifth
  of a second each pass, called from 0E0A:7610), B6C3-B6C6, the history B96F-B97E, the
  ground under the car BA39 and BA4F (the drawing writes them), the stretch loaded BCE8 and
  BCEA, the pass counter BCED; and IRQ0's (9113, C59A, C7EF-C8A6, CABD, CAC9: the sound
  driver), the generator 00D2 and the tick count 00A0. The velocity 124E-1259 is derived
  from the speed and heading every pass, as the camera's inputs and the objects' drawing
  data are from the positions.
- **The drawing left out** (`make skip-draw`, `tools/skip_draw.py`; MEASURED). The host image
  run twice from the start, the control and a run that steps over every drawing call in
  every other pass (each site a call without arguments, or `push cs` and a near call: the PC
  moved to the next instruction, SP checked at every resume in the control), guest RAM
  compared at every pass head. What differs without the drawing: its own state (the
  scratch); the generator, which steps once a wait iteration and so follows the pass's
  speed, and its discarded result at the loop's [bp-2] (F822: 078C:029A and 0330), which the
  harness syncs or leaves out; the key byte DS:9111 when keys come by IRQ0 tick, as the
  route's accelerator taps do, since a pass that does less work meets a given tick at
  another point (the gate's windows press their keys by pass); and the 10 side-effect
  bytes, which carry everything else: the background starts a search (0E0A:367A clears BA39
  and 367E sets BA4F to FFh), 0E0A:397B keeps the highest unsigned value in BA39 and the type in BA4F while it
  draws (0E0A:3C61-3C76), 0E0A:76D4 compares it again (7705), and the steering reads it in
  the next pass (BA4F against 10h, 12h and 14h at 096F:00C0-00D4; BC91 in its products at
  096F:0568-05BF), so the world's physics takes what the drawing finds under the car. With
  the control's values of those bytes written where each skipped call would return, every
  head is equal over passes 381–420 (left pressed and released) and 425–464 (right held);
  in the passes drawn, the drawing hands the world the same bytes whatever state the
  skipped passes left. Without the sync of 663E (in the span from 6610) the heads part (the plant); without BA4F's the
  drive does not reach its last pass. The world also reads the ticks a pass took,
  DGROUP:B6C2 (the steering's step at 096F:112A as (B6C2 + 11h) times DS:121E, the race
  clock at 0E0A:0C3E as B6C2 / 10, 078C:043A past 40), held at 29 by the frame cap: after the
  message box's pass, which waits on the BIOS ticks and so runs long, the pass with and
  without the drawing takes different ticks (11 and 247 in the byte at pass 466) and the
  runs part by time, which the check reports as such.
- **The world alone** (`make world-alone`, `tools/world_alone.py`; MEASURED). As `make
  skip-draw`, with the drawing left out of all but one pass in every N (3, or 10) and the keys
  queued at once at the head (queued at the next IRQ0 tick, a key reaches the input poll
  0E0A:070B of a pass without the drawing before the tick and of a drawn pass after it: B6B8
  a pass later with left released at 396). With the effects synced every head equals the
  control's (left 381-420, right 425-464; the plant, 6610 unsynced, parts at 426). Unsynced:
  straight (401-460, and 401-625 with 9 in 10 left out) and with left pressed at 380 and
  released at 396 (381-440) the player's speed, heading and
  position equal the control's at every head, only the effects themselves differing (the
  span from 6610 first); with left held into the crash (381-605) the surface under the car
  changes at pass 422 (BA4F 10h alone, 0Fh in the control; BC90 000000h against 00FFFFh), the
  speed is 960 ahead at 423 and the runs part (at 605 the speed +1858, the heading -1368); with
  right held (381-460, 9 in 10 left out) BA4F at 403 and BA39 at 409, the error growing each
  pass left out. The world's calls, the pass less the drawing's (annotations/render-calls.csv)
  and the cap's wait, are 12,700-19,600 guest instructions a pass in the pass maps (DERIVED).

### The fixed step

The default Amiga image advances the world by a tenth of the original driving pass per
loop. It accumulates game time in tenths of an IRQ0 tick and takes 29 of those per step.
It leaves the drawing out while another step is owed and publishes a drawn step
before the guest waits for the clock at 078C:0323. The frame floor defaults to zero.
It catches up a slow frame for up to 146 game ticks and treats longer waits as modal.
The original pacing is available with `make amiga-pass`. The scaled motion and
the state saved until a pass completes are in `src/port/port_substep.c` and
`annotations/substep-state.csv`.
The dashboard, steering wheel, discrete key dispatch and nearby-object check keep their
once-a-pass cadence. The scenery tables are built in drawn steps.

On `a1200-030` the race clock advanced by 45 fifths of a second over a 450-field
uninterrupted drive (9 seconds PAL and 1,313 game ticks, MEASURED).

The [PAL field handoff measurements](performance.md#pal-field-handoff) relate
draw completion and the race clock to the camera pose the copper shows.

- **Windshield wipers.** W toggles DS:BC2F at 0E0A:02BC. A DOSBox-X cockpit
  trace at 1,800 cycles saw DS:BC30 advance through 1, 2, 3, 4, 83h, 82h,
  81h, and 0 on successive passes. Switching off mid-sweep let the blades
  return to park (MEASURED). In the fixed step, the original update at
  0E0A:495B and the drop clearing at 4986 run on the first step of each
  pass, even when the road draw is skipped. Every drawn cockpit frame
  uses the current blade pose. At 29 game ticks per pass, a full sweep
  takes about 1.6 seconds (DERIVED). `make wiper-check` compares the
  sequence and blade coordinates with the original whole-pass renderer.
  It matched all 12 passes with 34 blade draws and eight sweeps on
  undrawn steps. The per-draw plant failed at step two (MEASURED).
  On the accelerated `a1200-030` PAL preset, the cockpit rendered once
  on each of 140 fields. Consecutive blade poses were 29 game ticks apart,
  and the blades parked after W was pressed mid-sweep (MEASURED).

- **External cameras and instant replay.** The F5 and F10 viewpoint controls
  advance at their original once-per-pass rate. External draws interpolate
  the orbit angle, distance, pitch and height, taking the shortest arc for
  the heading. The driving loop records one pose per whole pass through
  0AAD:121E, and F10 consumes the records at the same cadence. The draw
  uses the two adjacent decoded positions and mesh orientations, then
  restores the latest decoded values before input is read. F9 holds the
  playback cursor while the viewpoint controls remain active. The DOS
  route reached 17 reads, with none between the two F9 toggles (MEASURED).
  The projection uses fractional yaw and zoom with the full sine table
  from 0E0A:0EF1. The close-orbit check measured 0.63 projection units
  of lateral error over 76 F5 draws, down from 9.69 with the original
  orbit rounding (MEASURED). At 0E0A:6E03, scenery selection and object
  culling use the same orbit offset as projection, with projection
  retaining the two low bits of each coordinate. The guest doubles the
  sine product twice before converting to projection units. Omitting one
  doubling halved the projection distance and pulled the camera close to
  replay traffic (DERIVED). At maximum zoom the corrected F5 radius is
  within 0.91 projection units of the requested 3,968 (MEASURED).
  The distance test at 0E0A:5217 selects a low-detail mesh whose wheel
  faces appear edge-on in the side view. F5 and F10 keep the detailed
  player mesh while it fits the original point and polygon limits. The
  tested player mesh has 112 polygons and its far mesh has 20 (MEASURED).
  In an F10 fixture with the opponent passing between the player and
  camera, its longest red spans measure 30–53 pixels across 49 draws,
  against 29–52 in the whole-pass control. The half-radius plant reaches
  116 pixels (MEASURED).
  The mesh routine at 0E0A:7552 interprets
  pitch as a signed shift count. The replay blends the decoded slope
  and uses the nearest representable shift. Blending the counts directly
  between opposite signs could make intermediate slopes steeper than both
  endpoints (DERIVED and caught by the `make view-check` plant).
  The same check matches 22 decoded records to the whole-pass build,
  exercises 105 intermediate positions and verifies orbit and zoom with
  replay paused (MEASURED). Muted `a1200-040` runs checked the camera
  origin in 32 F5 draws and 31 F10 draws. A separate roadside replay
  showed the detailed wheels, the red car and the trees together (MEASURED).

- **Close-view wheels and scenery sprites.** At 0E0A:2867, the main-view
  sprite column is the projected angle divided by 32. The DOS shift and
  byte swap place any fractional bits in the high byte of the column.
  The interpolated yaw can supply those bits, so the next stage clips a
  sprite that belongs inside the view. The port shifts by five at the
  pixel conversion. Restoring the old conversion makes the moon vanish
  in 19 of 25 sampled F5 draws and misplaces 233 sprite columns
  (`make view-check`, MEASURED).
  The wheel rasteriser at 0E0A:65AC derives an angular radius and uses the
  wheel's facing angle to foreshorten it. Its parabolic span calculation
  truncates the curvature to whole units per scanline squared, visibly
  narrowing close wheels. The pinned DOSBox-X reference shows the narrow
  outlines during an F5 orbit at minimum zoom (MEASURED). The fixed-step
  external views use ellipse spans for player wheels with projected
  diameters of at least 24 rows.
  The guest renderer supplies the wheel centre, radius, facing, colour
  and polygon order. `make view-check` compares the rendered spans
  with an ellipse to within two pixels in F5 and F10. The original spans
  deviate by up to 22 pixels on the F5 route (MEASURED). An `a1200-040`
  capture showed the side profile over eight consecutive draws. The
  crescent stayed visible for seven draws and the nearest roadside tree
  for four after each entered the viewport (MEASURED).

- **Return to the cockpit.** F10 completion can clear DS:9441 inside the
  scene update, before the next driving head reloads the cockpit at
  078C:04C2. DS:EA24 still holds the old view until the reload. Fixed-step
  drawing suppresses the partial frame and holds the dashboard draw
  until its backing graphics are ready, then draws the road and
  instruments together on the first resumed frame. `make view-check`
  compares instrument and shifter pixels in that frame with the
  whole-pass game. The plant leaving the dashboard on its ordinary
  cadence matched only 10.6% of the shifter region. An `a1200-040` run
  showed the rebuilt cockpit after playing 42 replay records (MEASURED).
  The completion dialog's clear at 0E0A:04AB uses the selected graphics
  page. On the fixed-step `a1200-040` route, 1759:02E3 wrote gray into
  the dashboard backing page during that clear. The turned-wheel copy
  at 078C:149B then copied the gray over the cockpit. The fixed step
  selects visible page zero with the original driver at 16E8:0003 before
  the dialog clear. `make view-check` exercises that page selection and
  compares the first left-steered cockpit frame with the whole-pass
  image. In the `a1200-040` reproduction the two affected areas matched
  the whole-pass control pixel for pixel over six resumed frames. Both
  areas also matched the left-steered cockpit after replay in the pinned
  DOSBox-X reference (MEASURED).

- **Preview after game over.** At the last-life branch (0E0A:0489), the game
  sets DS:008A to 3. This bypasses the driving loop's frame copy at 078C:0285,
  which normally clears fixed-step draw suppression. The drive exit at
  078C:03BE also clears it, before the menu calls the shared 3D renderer.
  The DOS reference shows the car rotating on return from the last-life
  crash (MEASURED). `make game-over-check` sets draw suppression at the last-life
  branch and compares the blue body of the returning car with the opening menu
  at the same angles. The four frames overlap by 96–98%. The plant carries draw
  suppression into the preview and shows no car body in any of the four frames
  (MEASURED).

- **Climb speed.** DS:CE5A–CE5D stores the starting height at 096F:01C0–01C3. The drag at
  096F:0D04 subtracts it from the current height. The fixed step keeps the first height
  through the pass that commits the speed change. Refreshing the height every step made
  the drag see only a tenth of the rise (DERIVED). The host speed fell from 14,316 to
  12,046 over the original climb and to 12,420 with the fixed step (MEASURED, DS:124A).
  The climb checks the closing speed and pitch, with the per-step store as its plant
  (`make substep-check`).
- **Slope target.** 0E0A:64E5 subtracts the current pitch DS:9445 from the road's
  target before limiting the correction DS:BC91 to 24 units in either direction.
  The fixed step keeps that target from the driving loop's draw and recalculates
  the correction at the start of each pass. With a target of 0 and a starting pitch
  of −64, reconstructing the target from the clipped correction gave −40. At
  pitch −46 on the second undrawn pass, that gave a correction of 6 where the
  original target calls for 24. The slope-target fixture matched both original
  corrections of 24 and caught the plant giving 24 then 6 (MEASURED).
- **Screen shake.** From the driving loop's 078C:023A call, the guest update at 0E0A:75FE
  runs on the first step of each pass. The port carries the resulting DS:9432 countdown
  across restores of the pass's state. The guest still selects its own CRTC start.
  The shake fixture arms a four-pass shake, compares the countdown, CRTC starts and
  tick spacing, and catches the per-step countdown plant. Both runs wrote F0h, 50h, 50h
  and 0, and the fixed step was within nine game ticks of each original write (MEASURED).
- **Car animation.** The original's instructions at 0E0A:4C6C and 4C76–4C99 advance
  DS:BC75, BC82, BC83 and BC85 on the first step, even if that step skips drawing.
  Later draws in the pass use the same counter values. The preview shares the drawing
  routine and retains its own update cadence. The animation fixture compares the four
  bytes on each step with the original pass sequence, checks which steps call the renderer,
  and plants a return to the draw clock. It matched over 12 passes with 34 draws and eight
  passes starting undrawn (MEASURED). Fourteen consecutive passes of the DOS D-to-2
  route show BC75 and BC85 each advancing by one and the blink switching from phase 2
  to 3 with its nine-pass reload (MEASURED).
- **Steering and skids.** The target heading DS:1248 takes a tenth of the turn at
  096F:11EB/11F5. With grip, 127B/1285 bring the heading DS:1246 directly to that
  target. Dividing the gap again made it lag (DERIVED). The grip calculation at
  11F9 sees the full intended gap from the first steering update of the pass, and
  125F retains that update's skid decision (DS:129D). In a skid the heading takes
  a tenth of the guest's turn limit at each step. In the fixture the original
  turned −1,516 units and the fixed step turned −1,499, skidding on all ten steps
  across draws and skipped draws. The plant that scales the gap again reached
  zero skidding steps (MEASURED, `make substep-check`).
- **Road material.** The steering call at 0E0A:7625 reads one material (BA4F)
  throughout a fixed-step pass. The first physics call takes the latest computed
  material. Later calls temporarily see that value, and the scene gets its latest
  value back after each call. Replaying the original surface inputs first isolated
  the drift. Varying the inputs separately then isolated BA4F (MEASURED). In the
  2,900-tick held-turn checks (`make substep-check`), left ends 221 position units
  and 214 heading units from the original, within limits of 1,116 and 925. Right
  ends 118 and 64 units away, within limits of 811 and 669. Each pair completes
  the same number of passes and advances the race clock by the same amount (100
  passes and 20.0 seconds for left, 92 and 19.2 for right, MEASURED). The right route
  has eight steps where physics sees the pass's material and the scene sees its
  changed value afterward. The contact plant lets physics see the changed value
  and is caught at that call (MEASURED).
- **Terrain query on an undrawn pass.** The search at 0E0A:397B tests the projected
  headings of a polygon's vertices before interpolating the height at 6215.
  The background resets BA39 and BA4F at 367A–367E. The road search selects the
  surface and vertex indices, and 76F4 calls 6320 to compute BC90 and BC91.
  A host probe skipped rasterization and unrelated object passes and reproduced
  these fields on 160 passes each of the held-right and climb routes. Sampling
  on undrawn pass boundaries with heading-only projection reduced drawn steps
  from 168 to 153 over 2,900 host ticks with the surface held in both runs
  (MEASURED). A later probe rejected faces whose horizontal bounds excluded the camera and kept
  the original traversal order. Across 640 poses on straight, climb, held-left and
  held-right routes, the bounds left 2,687 candidate point projections from 290,332
  original projections. The terrain outputs matched. The plant discarding candidates
  inside the bounds changed the surface on all twelve poses tested per route
  (MEASURED).
  Projecting headings just for those candidates reduced the generated work from
  402,318–565,273 m68k instructions to 172,277–241,523 per four matched poses per
  route, from the projection site through the terrain calculation. These counts
  cover the generated path. The probe computes the bounds and headings in Python.
  Replay through the full renderer at the same pose confirmed the terrain values
  in 265 wholly undrawn passes. The held-left route also reached two writes to the
  shake countdown at 4499 that the reduced path missed (MEASURED).
- **Roadside contact on an undrawn pass.** 0E0A:33F0 scans polygon depth keys up
  to DS:9477. The contact materials are 01h, 02h and 18h–1Bh. Flags 60h use the
  maximum of the two point distances for the key (DERIVED). The host probe bounds
  the distances of the contact materials, retains records whose arithmetic may
  wrap, and gives the original 33F0 only the records within its cutoff. Across
  265 wholly undrawn passes on straight, climb, held-right and held-left routes,
  the bounds rejected 11,931 of 11,933 contact-material records and the probe
  computed four exact point distances. The terrain values, contact records in
  order, sound requests, and changes to polygon, point and gameplay data matched
  the full renderer. The unplanted held-left run reached one qualifying record
  using sound 4 and changing ten bytes. Dropping the qualifying record missed
  both its contact writes and sound request at two matched poses on the planted
  run (MEASURED). The routes rebuilt the list 24 times and had no qualifying
  equal-key pair. A four-record fixture with keys 40, 10, 30, 10 gave original
  indices 1, 3, 2, 0 through the ordinary sort at 7A05, and 3, 1, 2, 0 through
  the rebuild sort at 7917 (MEASURED). Preserve 7917's ordering on rebuilds when
  equal-depth contacts can affect gameplay. The counts are host work counts.
- **Preserving rebuilds and compacting the terrain traversal.** A follow-up
  runs the original projection and sort on list rebuilds, then borrows a
  shorter list for the road traversal from 0E0A:315C through 31E3. The retained
  polygons keep their order and the probe restores the keys, pointers and
  count when the traversal returns. Over 265 matched wholly undrawn passes it
  preserved all 14 rebuilds reached, matched the terrain and contact results
  as well as the gameplay fields at 7781, and removed 113,475 polygon visits
  (MEASURED). The rebuild-omission plant changed the depth keys, record order
  and reset fields. The terrain-candidate omission plant changed the road
  material from 10h to FFh. Over 20 straight and 38 held-left samples without
  a list rebuild, the generated work from the projection site through
  the terrain calculation fell from 2,010,835 to 1,127,717 instructions on the
  straight route and from 3,388,936 to 2,014,674 on held-left (MEASURED on the
  host, excluding the probe's selection and compaction).
  A native bounds loop that records each point's sides of the camera axes once
  matched the candidates of the per-polygon loop on all four routes. In a
  standalone `a1200-030` aprof fixture with the MMU off, two runs of 128 calls
  per loop on identical inputs gave 3.401 ms per call checking the axes per
  polygon and 2.061–2.063 ms checking each point once on the straight input
  (490 polygons, 463 points). The climb input (529 polygons, 541 points) took
  3.548 ms and 2.200–2.203 ms respectively. Both loops returned the same
  candidate on each input (MEASURED).
- **In-game terrain query cost.** A compiled fixed-step fixture compared the
  query with the full generated renderer on 265 wholly undrawn host passes.
  Terrain and contact effects matched through 0E0A:7781, including the raw
  pitch targets, 20 list rebuilds and a held-left contact with a sound request.
  Dropping a terrain candidate changed the road material and lost the pitch
  sample. Dropping a contact candidate lost its point and polygon writes,
  sound and shake at two matched poses (MEASURED). The contact scan rejects
  records whose vertices all have lower bounds above the cutoff when every
  point is within the non-wrapping range of the key arithmetic. The remaining
  keys use the original arithmetic. On `a1200-030` with the MMU off, the cost from the
  scenery call through the road call's return was 2.751 ms for the cached
  control, 9.388 ms with the query and 10.931 ms with the query's early contact
  rejection disabled. All 176 contact records were rejected early. Forcing a
  rebuild at the same pose took 32.059 ms with the original projection, sort
  and full terrain traversal. Each arm ran twice on the same 570 polygons and
  635 points, with the captured data-group bytes identical at entry (MEASURED).
  In a separate matched A1200 replay, the full renderer and the query agreed
  on all 19 checked terrain, pitch and contact fields at the road call's return.
  The timed sample was requested explicitly on an undrawn tenth step. On two
  unforced runs per arm the 68030 drove 750 fields through straight and held-left
  driving without missing a whole pass's draw, so the query was never requested
  there. On `a1200-fast` (14 MHz 68020), the same scripted inputs over 750 fields
  reached 28 queries, including eight rebuilds. That run drew seven frames and
  the cached control drew nine. Both elapsed 2,188 game ticks and the routes
  diverged once the query ran (MEASURED). The query is in the experimental image.
- **Reducing the cost of a list rebuild.** The native sort probe packs each
  key and companion pointer into one longword. It follows 0E0A:7917's first-key
  partition order for ties and preserves 7A05's early stop on partitions of up
  to 21 entries. Its keys and pointers matched the original on an in-game list
  and 66 synthetic lists, including equal keys, monotonic lists and the 1,600
  entry limit. Suppressing companion writes was caught (MEASURED). Taking the
  reduced terrain list through traversal after the rebuild preserves the
  original sorted lists for contact and restores them afterward. The combined
  changes matched the full renderer on 265 host passes, including every one
  of the 20 rebuilds. On `a1200-030` with the MMU off, two runs per arm from
  identical entry bytes took 31.45 ms through a forced rebuild with 570
  polygons, 23.29 ms with the compact traversal, and 21.42 ms with both the
  compact traversal and native sort. The cached control took 2.93 ms. A
  follow-up comparing native word keys directly instead of shifting packed
  longwords took 20.74 ms for the combined path, 32.56 ms for the original
  and 2.76 ms for the cached control on its own matched pose with 570 polygons
  (two runs per arm). Omitting a terrain candidate on a rebuild was caught.
  At a natural missed-draw rebuild on `a1200-fast` before that word-key change,
  the scenery pass put 615 records in the sort. The original took 147.85 ms,
  both changes took 105.06 ms, and the cached control took 18.64 ms. Both
  target fixtures matched the original
  rebuild's keys, companion pointers and 19 terrain and contact fields
  (MEASURED). The existing display check after a natural rebuild on
  `a1200-fast` matched all 64,000 pixels and 256 colours with the real video.
  The rebuild run and cached control each advanced the race clock by 35 fifths
  over 450 fields (7.0 seconds in 9.0 seconds of emulated time, MEASURED).
- **Preparing depths and keys on a missed-draw rebuild.** The experimental
  68k projection writes the original DS:6338 distances using the original
  angle and divisor tables. The bounds scan projects headings only for
  candidate polygons. At 0E0A:3538 the key writer uses the original eight
  forms, including the wrapped intermediate sums and guest offsets. The
  full renderer agreed with the fixture on 265 samples across four host
  routes, including all 20 rebuilds, their point depths, sorted keys, record
  order, reset state, raw pitch and terrain and contact effects. The
  synthetic check matched 8,036 keys across the eight forms and a separate
  guest-offset wrap case. Corrupting one depth or one key was caught in the
  rebuild comparison (MEASURED).
  A C version that reused planar projections in the bounds pass took
  21.366 ms with its depth loop against 20.604 ms for the control on its
  matched `a1200-030` pose. Its C key loop alone took 20.603 ms. The follow-up
  68k depth loop and direct key dispatch took 19.667 ms and 19.881 ms
  individually, and 19.158 ms together, against 20.382 ms for the control
  with native sort and compact traversal on the later matched pose. The
  cached control took 2.701 ms. Each arm ran twice on identical entry bytes
  with 570 polygons and 635 points (MEASURED).
  At a natural missed-draw rebuild on the 14 MHz `a1200-fast`, the scenery
  pass left 615 records and 649 points. The control with native sort and
  compact traversal took 91.953 ms through the road call. The new depth and
  key paths took 87.675 ms and the cached control took 18.430 ms. The two
  deterministic runs per arm started on identical guest bytes. Both rebuild
  arms produced the same depths, keys, companion pointers and 19 terrain and
  contact fields (MEASURED). In the new path the bounds scan took 11.305 ms,
  the key writer 11.190 ms and the 1,600 companion pointers at 0E0A:34F8
  3.928 ms of profiled instruction time. The old and new rebuild arms and the
  cached control advanced the race clock by 35 fifths over the 450 fields
  following the sample. The display check on the new path matched all
  64,000 pixels and 256 colours with the real video. The query remains in
  the experimental image.
- **Scenery and nearby objects.** The host checks run with the same IRQ0 and draw schedule
  on both sides. They compare world state and count calls to the scenery tables and the
  nearby-object check. Posting IRQ0 every N translated instructions in these comparisons
  made the test results depend on the cost of the code being changed.
- **Radar distance.** The original computes the point distances at 0E0A:384B and
  reads DS:6338+SI at 5FC4, where it uses the distance in its radar and pursuit
  decisions. In the fixed step that read can run on an undrawn step. With the last
  draw's distances, the straight-route signal DS:B6C4 was 72 at a point where the
  current pose gave 77 (MEASURED). The hook uses the original angle and depth
  tables to calculate the current distance of just the requested point in AX,
  without writing the projection arrays. The radar case in `make substep-check`
  compares the read and the signal with the original projection at the same pose
  and with the same draw and tick schedule. The straight route matched on three
  drawn and seven undrawn reads, and the climb on three drawn and nine undrawn
  reads. The plant using the last draw's distance changed both the read and the
  signal (MEASURED).
- **Nearby polygon records.** 0E0A:4C5F calls both the object motion update at 4F9A and
  the code that builds the shared point and polygon arrays. 7386 sets the object's
  polygon start and count at DS:B1EF and B32F before writing the polygon records at
  7401. B32F is also read by the collision pair search at 5A4E. The world reads the
  first polygon's vertex at 5D3D and 5E98 to index the point arrays (DERIVED). In an
  original-mode host fixture using an existing object record from the climb, changing
  the vertex read at 5D3D from 344 to 345 shifted both stores at 5D52 and 5D66 by one
  point (MEASURED). A separate matched-tick fixed-step probe skipped only the polygon
  writes at 7401 on undrawn steps. It skipped seven builds on the climb and matched
  the position, speed, object tables, polygon reads and all 96 drawn frames over 350
  steps. It reached no such writes in 660 steps straight and 1,010 steps with right
  held (MEASURED). Those windows did not reach either world reader. The 285 DOS
  reference coverage maps include 258 runs reaching the polygon writer at 7401
  and zero reaching the readers or the type 0Fh and 10h registrations at 73FD and
  73EC (MEASURED). Skipping the writes on an arbitrary undrawn step can leave the
  index pointing at an older record. Restricting the entire 4C5F call to drawn
  steps and steps completing a pass stalled the start under held throttle and
  capped the speed at 227,760 against 284,010 (MEASURED).

- **Traffic and train motion** (`make object-motion-check`). The original's route
  controller at 0E0A:5365 uses the object's x, z and y at 56CE, 56FB and 5853
  to compute the displacement to its next waypoint. The fixed step reruns that
  calculation with carried route state. Reading the already advanced coordinates
  changed the velocities within a pass (DERIVED). The fixed step saves the three
  position tables at 4F9A on the first step and uses them at those three reads.
  Motion at 50BA and the mesh's origin at 51A2 still use the live positions.
  At the ends of 120 passes from the straight and climb checkpoints, the gate
  compares three traffic slots and the three train slots against the host's
  original cadence at the same race time. Each coordinate may differ by at most
  its largest original change in a pass. All six vehicles match at every sampled
  boundary on both routes, each with 327 drawn steps out of 1,200 (MEASURED).
  Omitting the last train car's saved x coordinate in the plant reproduces
  the 20-unit height error seen before the fix. Its largest original height
  change in a pass was 12 (MEASURED).
  Coast Hills and Valley Farms use different object slots from Scenic Coast.
  The old rollback covered only the bytes seen changing on the Scenic Coast
  traces. On Coast Hills, slot 29's waypoint countdown fell by 640 in ten
  fixed steps while the whole-pass build subtracted 64 (MEASURED). In the
  matched 24-second host runs the largest drift was 1,296 x units and 518
  height units for Coast Hills slot 31, and 223 x, 235 z and 113 height units
  for Valley Farms slot 45 (MEASURED). The rollback now preserves the flags,
  headings, velocities, tile indices and countdowns for every non-player slot.
  All twelve train vehicles match at each sampled pass boundary on the
  same runs and in later windows spanning 2:44.4–3:08.4 on Coast Hills and
  3:32–3:56 on Valley Farms (MEASURED). The later-section gate selects the
  original section at 0000:0225 before the game's loader runs and plants the
  missing rollback for the last Valley Farms train car.
- **DOS reference sightings.** Natural DOSBox-X snapshots show the oncoming
  traffic in slot 4 varying in height from 1508 to 2696, with the white car
  visible in the cockpit view around the pass sampled as h35 on the 1,800-cycle
  route. On the 25,000-cycle route the train's locomotive in slot 39 climbs
  from 2172 to a peak of 2564 between the snapshots h1050 and h1100 while its
  z stays at 1543 (MEASURED). At the selected snapshots the white car's model
  origin was 337 and the locomotive's was 319, using the recorded heights
  divided by eight (0E0A:51B0–51BA, DERIVED). A one-pass DOS replay with the
  camera placed at each recorded x/z reported local terrain heights of 336
  and 322 respectively in DS:BA39 (MEASURED). Foreground polygons obscure the
  rails in the relocated train views. A pinned recording of Amiga 0.1 on
  the owner's A1200 with a 68040 at 40 MHz shows the Coast Hills blue car at
  07:05 and the Valley Farms flatcar at 12:10–12:12
  ([recording hash](../manifest/recordings.sha256)). Starting those sections
  in DOS with only the initial section selector changed places their trains
  in slots 29–34 and 40–45 (MEASURED). Starting the player at x 29214, z 12620
  facing north in a separate Valley Farms fixture shows the gates, trees and
  lamp from the approach at race time 3:18. The crossing is in tile (28, 12),
  with tile coordinates counted from the world origin (DERIVED). In a replay
  of 1,085 original object updates (217 seconds at five passes per second),
  the original renderer shows the Valley Farms flatcar in slot 44 on the rails
  from x 28270, z 14275, heading northwest. Disabling slot 44 removes that
  flatcar from the view (MEASURED). The owner's playtest of the corrected
  Amiga build confirmed that the flying cars and off-track trains were fixed.

## Copy protection

Traced with differential runs (typed answer without and with Enter; right and wrong answers
with the same keys) and RAM snapshots; addresses are `TD3.EXE` image offsets with the
segment:offset form where it helps (MEASURED unless marked).

- **The question.** The routine at 01EE:1EC2 (03DA2) is called once from the top-level state
  machine at 00176. It returns 0 at once when the flag DS:0088 is set. It picks one of two
  wheels, at random through 0:0F30 unless DS:0089 holds a wheel to ask again
  (DS:0089 − 1), draws the question and reads up to four characters into DS:EA26.
- **The comparison** (01EE:2454–2496): for k = 1..4, the nibble swap of FFh minus character
  k must equal the table byte at DS:8DB9 + si + k, si chosen with the question; a mismatch
  ends the loop and counts an error. The table therefore gives every answer:
  character = FFh − nibble-swap(byte). The answer derived this way for the reference route's
  question (fixed 25,000 cycles, `tools/dos/drive.script`'s timing) shows "Right." (MEASURED;
  the answer itself is byte-derived and not committed).
- **What the answer leaves behind.**
  - A right answer shows "Right." (DS:1DAE), clears DS:0089 and returns 0, and the caller sets DS:0088 = 1.
  - A wrong answer shows "Wrong. You may play for 2 minutes." (DS:1DB7), sets DS:0089 to the wheel + 1, returns 1 and leaves DS:0088 at 0.
- **Every direct access to DS:0088** (a scan of the image for the address as a direct
  memory operand, cross-checked against all traces' executed bytes; indirect accesses
  would not show):

  | Site | Access | Effect (DERIVED from the code) |
  |---|---|---|
  | 0000D | write 0 | start-up |
  | 00182 | write 1 | right answer |
  | 055B4 | write 0 | leaving the course selection (01EE:3636) with a different course in DS:0AFE (it calls 01EE:2736 first): the question is asked again for the new course |
  | 03DA9 | read | the question routine returns at once when set |
  | 07BBD | read | in the driving loop, before the 5-tick wait: unset and DS:B6C0 = 2 (two race-clock minutes, 5.8 times faster than real time at the cap) ends the drive (message 1Fh through 0:1774, DS:008A = 3). MEASURED (fixed 25,000 cycles, three taps of A, six of the accelerator, then the brake on pass counts): a wrong answer's drive ends after pass 630, its last loop head at 1:59.4; the right answer's goes on, 2:53.4 at pass 900 |
  | 0027B | read | four 1Bh-byte records at DS:E7BC get 5 when set and 1 when not (MEASURED in the drive: 5 after the right answer, 1 after a wrong one): lives (INFERRED from the right-answer run's "This is your last life...") |
  | 00621, 00673 | read | after a drive: when set (and DS:0B06 ≠ DS:0B07) the state's music through 01EE:1D22; when unset, the 24-bit total at DS:09D6/09D8 is cleared, so nothing carries over (INFERRED) |
  | 00206 | read | leaving the main select screen to drive: unset goes to state 2 (the question), set to state 5 (the drive) (MEASURED: on the second drive of a route it is read again and the question routine does not run) |
  | 00758, 00799 | read | after a drive: set goes on to the next leg (DS:09C1 counts legs against DS:0B04) or starts again at leg 1; unset returns to the main select screen (state 4) (INFERRED) |
  | 086F6, 088AC, 0969D | read | with DS:0B05 set and DS:09C0 clear, the opponent car (DS:CE4C/CE52 chosen from DS:0B02 and DS:0AFA) runs only when set (INFERRED) |

  The top-level state machine (DS:0086 at 00150): 1 the introduction, 2 the question, 4 the
  main select screen, 5 the drive, 6 back to 4 (DERIVED).

- **Read watch** (shared `DOSREF_READ_WATCH` on DS:0088–0089, `DOSREF_CODE_READS`; a
  right-answer and a wrong-answer route, each through the menu, the question and over two
  minutes of driving or to game over, at fixed 25,000 cycles): every read of DS:0088 and
  DS:0089 comes from a site in the table above or from the EXEPACK stub moving the image
  (MEASURED); 0969D and 00758 did not run on these routes. No reader of executed code bytes
  reads more than 8 distinct words outside the EXEPACK stub's read of its own 32-byte
  header: the reads are variables kept in code segments (the saved IRQ0 vector at
  0C15:1099 and others), not a checksum (MEASURED for these routes). No route opened
  `TD3.EXE` as a file.
  Two more right-answer routes (`DOSREF_READ_WATCH` and `DOSREF_CODE_READS` again, fixed
  25,000 cycles): a drive, Esc and Y back to the main select screen, the car changed to the
  Lamborghini Diablo, a second drive; and a drive, back to the menu, through the course
  selection (01EE:3636 ran) keeping the course, a second drive. Every read of DS:0088–0089
  comes from the same sites as before, the question is asked once per route, and the
  clear at 055B4 did not run (MEASURED). The only code read not seen before is one word
  (image 17EB4) of a jump table at code-segment offset 02AEh, indexed by DS:BCF8, read by
  `jmp cs:[bx]` at image 17C08: a dispatch, not a checksum (MEASURED; its targets belong to the P2 map).
  `make read-watch` (`tools/read_watch.py`, the same watch at fixed 25,000 cycles) runs two
  more right-answer routes and checks them: a drive, Esc and Y, the car changed to the third
  (the Pininfarina Mythos), a second drive; and a drive, Esc and Y, the play-disk drive
  selection (D: offered after C:, then C: again), its catalogue (every car's `.LST` opened),
  a second drive. Every read of DS:0088–0089 again comes from the sites above, the question
  runs once, no code reader reads more than 8 distinct targets but the stub's header read
  (1D83A), and `TD3.EXE` is never opened (MEASURED). DS:0AFA is the car index (0 the CERV,
  2 the Mythos at the second departure; MEASURED).
- **One course on the installed play disk:** the course selection offers only Pacific –
  Yosemite, and up and down do not change it (MEASURED, screen dumps), so the clear at 055B4
  cannot run with this data.
- **`PLAYDISK.DAT` is a catalogue, not a key-disk check:** a play disk's name (`MASTER PLAY
  DISK`), car slots (CCERV, CDIAB, CMYTH, the rest `?????`), course slots (SCENE01, the rest
  empty) and a few counts (MEASURED, the installed file). DS:0AFE indexes the course table at
  DS:0A30 (`SCENETT`, Tom's Test Track, then the play disk's courses), which 01EE:3636 selects
  (DERIVED).
- **Not yet excluded:** checks on paths these routes did not reach (a finished leg or course),
  and the INFERRED names above. A right-answer and a wrong-answer run diverge from the first
  frame of the drive (different traffic), so an executed-code diff alone cannot separate the
  gated code from ordinary divergence; the read watch can.
- The game wrote no file on the right- and wrong-answer routes; it tries `SCENE01.HI`, which
  does not exist yet. A car change rewrites `PLAYDISK.DAT` (opened read-write after the
  selection): the byte at 0A6h becomes the car index and the file grows by one byte, 179
  bytes for 178 (MEASURED, the run's tree against the configured one, and the trace's write
  events: a zero-length write that truncates, then all 179 bytes). `make read-watch` checks
  that the car change writes only `PLAYDISK.DAT` and the play-disk route writes nothing.

## Writes to code segments

Every write into `TD3.EXE`'s image after the EXEPACK stub, from the shared trace's
`code-writes.csv` on the reference loop's route and the car-change route, classified against
all 54 executed-byte bitmaps (MEASURED unless marked). Three kinds:

- **A record ring, data.** 0AAD:020D–0AAD:120C (image 0ACDD–0BCDC), 4 KiB in code segment
  0AAD, cleared as 800h words by 0AAD:120D and written through `cs:[bx+di]` with di = 020Dh and
  bx masked to 0FFFh: by 0AAD:1215–1285 (an FFFFh separator, then the words DS:9CA9, 9F29,
  A1A9, 9447 and 9445, each decremented when it equals FFFFh) and by the routine at 0AAD:1542
  (image 0C012). The index DS:16D0 starts at 0 and only steps by 2 (masked 0FFFh, or 07FFh at
  image 12C19, which writes a separator through ES = 0AAD), so it stays even and
  the highest word written is 0AAD:120B–120C (DERIVED, static). No byte of the ring executed
  in any trace, and every ring write lands inside it. The last ring paragraph (image 0BCD0)
  also holds code from 0AAD:120D (image 0BCDD), which is never written. 0AAD:14B7 (image
  0BF87) reads the player pose and the recorded objects back during F10 instant
  replay (MEASURED on the F10 route).
- **Patched immediates, code.** 0E0A:4004–409F (image 120A4–1213F) writes the 16-bit
  immediates of 24 instructions, 21 of them executed on the routes (`cmp ax, imm16` 11, `cmp
  cx, imm16` 8, `mov cx, imm16` 4, `add ax, imm16` 1), each by one store, at the code offsets
  of the 24-word table DS:BA98–BAC7 (the patcher indexes it from BX = BA98h by 00h–2Eh), all
  in segment 0E0A (image 10B33–124E6; `annotations/self-modifying.csv`), from
  DS:BA49 (+20h, +8020h, −20h) and a width (halved into DS:BA4B, and divided by 16). On the
  reference route the file's 2800h, A800h, 27E0h, A7E0h and 140h become 2000h, A000h, 1FE0h,
  9FE0h and 100h with DS:BA49 = 1FE0h, so the patched code differs from the file. The patcher
  runs again at each set-up, 5–6 times a site on the car-change route.
  These are view-window bounds and widths in the drawing code (INFERRED from the values).
- **A saved vector, data.** 0C15:10A5 and 0C15:10AA (image 0D1F5, 0D1FA) store the old INT 08h
  vector at 0C15:1099–109C (image 0D1E9–0D1EC), never executed bytes between executed code.

Handling, by the shared DOS reference's rules (AmigaXDev 2419791): writes to bytes that never
execute are data, so the ring and the saved vector stay plain data; the 24 patched immediates
are a static site set (the DS:BA98 table) and become live operands read from their code
addresses through the shared translator's self-modifying-code option, re-patched or not.

## Devices and services

The right-answer car-change route (two drives, about 1,000 passes) with the shared
`DOSREF_SERVICES` log and the port, interrupt and VGA aggregates, and a shorter right-answer
route to the first drive for the service registers, at fixed 25,000 cycles (MEASURED unless
marked). Image offsets of `TD3.EXE`.

- **DOS (INT 21h)**: AH 19h, 25h and 35h (vectors 00h, 08h, 09h and 24h), 30h, 3Dh, 3Eh, 3Fh,
  40h (2 calls), 42h, 43h, 44h (IOCTL 00h on handles 0–5), 47h, 48h, 49h, 4Ah. Files opened:
  only the game's own (`DATAA/B/C.DAT`, `INSTR.DAT`, `PLAYDISK.DAT`, `TD3.CFG`, the cars'
  `.DAT`/`.POB`/`.LST`, `SCENE01.DAT/.LST`, the absent `SCENE01.HI`).
- **The exit** (`make quit`, `tools/quit_check.py`: the right-answer route into the drive,
  Esc and Y, then Esc and Y at the select screen, fixed 1,800 cycles; MEASURED): after the
  last Y the game frees two blocks (AH=49h at 0AB0D and 170BB), sets text mode (INT 10h
  AX=0003h at 18E77), prints a `$`-terminated string with AH=09h (DS:DX 272B:002B, from 16D12:
  a terminal clear-screen sequence, DOS homing the cursor by INT 10h AH=02h), reads the
  cursor with INT 10h AH=03h at 16D1B (AL the `$` AH=09h left, page 0; CX=0607h, DX=0000h
  returned), restores INT 09h (AH=25h at 0CFDE) and INT 00h (19349), and ends with AH=4Ch
  AL=00h (19332). The control route, N at the second prompt, makes no terminate. These
  routes alone call AH=09h, INT 10h AH=03h and AH=4Ch.
- **BIOS**: INT 10h AX=0003h and 0013h, AH=0Fh and AX=1A00h (display combination), and INT
  1Ah AH=00h. The INT 1Ah calls are a delay routine at 16D30 that polls the BIOS tick count
  until a given number of 18.2 Hz ticks has passed (317 calls, 66.9 million polls on the long
  route): the runtime's INT 1Ah time has to come from the BIOS ticks the game's IRQ0 handler
  chains every eighth tick (DERIVED). No INT 16h, INT 15h, INT 33h (no mouse), INT 67h or
  INT 2Fh.
- **The launch** (`make port-check`, fixed 1,800 cycles, the BIOS ticks pinned): the
  reference starts the game as `loadfix -a td3`, so its parent PSP is LOADFIX's at 0814h
  (saved SS:SP 0814:01E8) while the PSP's INT 23h/24h stay COMMAND.COM's (0701:0128,
  0701:0110); the MCB chain runs DOS, COMMAND.COM (0700h, 079Bh), LOADFIX's environment and
  PSP (07C9h, 0813h), its reserved block (0854h, 7ABh paragraphs), then the game's
  environment at 1000h (49h paragraphs) and its PSP at 104Bh to the top 9FFFh. At the real
  entry the EXEPACK stub leaves its own C0Fh bytes at 38D2:0000 (two header words
  relocated) and 18 bytes of interrupt frames below its stack at 3999Eh–399AFh; the rest
  above the image is zero.
- **Memory**: conventional only. Ten INT 21h AH=48h allocations, none refused, and AH=4Ah
  resizes; the highest block ends at segment 9848h, about 544 KiB from the PSP at 104Bh,
  which agrees with the installer's 556K free (MEASURED, the service returns). The reference
  offers 15 MB of EMS and XMS (`mem`); the game neither calls INT 67h or INT 2Fh nor opens
  `EMMXXXX0` (MEASURED: the service log records every software interrupt from the game's
  code and every file open).
- **Ports**: PIT 40h–43h (one mode word 36h on channel 0; 40h and 42h read 8 times each,
  never latched: the routine at 0C850 reads 40h twice and 42h twice with interrupts off and
  adds the bytes to its argument, a seed mix, so channel 0's live count, low byte then high;
  channel 2, never programmed and its gate off, reads 29h and 05h every time, a frozen
  0529h), PIC 20h (EOI; the mask at 21h is never written, F8h as the BIOS reads it), keyboard 60h and 61h (the game's own INT 9 handler; 61h is written only with
  20h, 30h, A0h and B0h, bit 7 the keyboard acknowledge, never the speaker bits 0–1), Ad Lib
  388h/389h (status reads 754,036, 18,144 register writes), VGA DAC 3C8h/3C9h, CRTC 3D4h
  index 0Ch/0Dh (display start, 14 writes at 17545 after a retrace wait), input status 3DAh
  (8.1 million polls). No Sound Blaster DSP port (22xh): with the Ad Lib or Sound Blaster
  setting the game uses the OPL only on these routes; no joystick port (201h) on these
  routes, which leave the in-game options unchanged and drive with the arrow keys (the
  joystick below).
- **Joystick** (`make joy`: the right-answer route at fixed 1,800 cycles with the shared
  trace's joystick A, MEASURED unless marked). Steering is chosen in the drive by key, not
  by SETUP: the game's INT 9 handler translates scancodes through three tables at 0C15:0CC0
  (Ctrl held, DS:9109), 0D30 and 0DA0 (Shift) into DS:9111, and its key routine at 00F78
  takes 14h (Ctrl-J) as joystick on (DS:0092 = 1, then the calibration at 01B6C, the
  "Move joystick all over" prompt) and 15h (Ctrl-K) as off (DS:0092 = 0). The calibration
  takes two samples for the centre (DS:00BE, 00C8), then loops on the read at 01BAB, which
  keeps the axes' minimum and maximum (DS:00BC/00C0, 00C6/00CA), until a button. The one
  gameport routine, 0C15:0662 (image 0C7B2), writes 201h once and counts its reads until
  each axis bit drops, 8 a read, then shifts right by 3 (the count of reads); it
  runs with interrupts enabled (FLAGS 7202h at its first `in`) and keeps the new sample
  (DS:00C2 x, DS:00CC y) only if the tick count DS:00A0, saved at 0C7BF just before the
  write, is unchanged at the compare at 0C80F, so a tick in that window drops it: 131 of 659
  samples on one route, in both repeats, and 62–85 of 590 on each `make joy` run. The trace's
  `irq` column gives the read index of every tick inside the read, and `irq_at` the
  instruction a tick at either edge was taken before (AmigaXDev d65d3eb): on the write row
  (the gap since the previous call holds the save) or on a button read split off the last
  run (the gap holds the compare and the store), the tick is in the window when `irq_at` is
  from the write at 0C7C3 to the compare. joystick.csv so predicts every drop, 1–3 a run at
  the edges, checked against probes ordered with the IRQ0 handler. 0C15:06D6
  wraps it, clamps each axis to 4 × the centre and returns the buttons (port bits 4–5,
  inverted). In the drive the input routine at 01DE4 reads it once a pass while DS:0092 is
  set; 01E44 widens the range and sets DS:9431 bit 3 (8h) right of centre + (max − centre)/8
  and bit 2 (4h) left of centre − (centre − min)/4 (DERIVED from the code). Counts on the
  reference: 6 at full left or up, 173 centred, 339–340 at full right or down. The first
  calibration averages its first sample with DS:00C2, still 0, so the centre is 86, half the
  centred count, and a centred stick then steers right (DS:9431 = 0Ah, as at full right;
  06h at full left): the original's behaviour, kept by the port.
- **Video**: mode 13h, chained. Frames are drawn in a buffer in conventional memory (segment
  in DS:9086) and copied to VRAM row by row by `rep movsw` at 0D703 (31.9 million words on
  the long route, about one 320 × 200 frame a pass) (MEASURED, the VGA aggregate; the buffer
  layout is DERIVED from the code).

### Amiga display and input

The AGA display check decodes the shown buffer using its copper list, bitplane
pointers, moduli and BPLCON3 palette bank and LOCT bits. It compares all 64,000
pixels and 256 colours against the guest frame and DAC. A one-field emulator
profile also checks the video itself. If a driving frame closes with a present
due and a completed bitmap pending, the next vertical blank gets a chance to
show that bitmap before conversion reuses it. Other presents can coalesce.
The smoke check allows a queued buffer to wait up to four fields since
the drive began. The measured `a1200-030` run waited one field. Dropping three of
four queued buffers was caught.

The beam model for 3DAh sets bit 3 during the four-line retrace pulse and bit 0
through vertical blank. The palette wait at 0C15:0ADE looks for six blank reads
without retrace. On the pinned DOS fade route those status reads include
103,055 of 05h and 34 of 0Dh. Sixteen palette loads took 19 PAL fields
(380 ms) in the Amiga fixture and 451–461 ms in three DOS fades at 1,800 cycles
(MEASURED from probes at 0CCA9 and 0CCD5).

The collision shake's CRTC start takes byte-pair offsets from 0E0A:0E80,
starting at DS:9432 minus one. A countdown of 4 gives F0h, 50h, 50h and 0.
The table also gives start 1 for a four-pixel offset and reaches 282h for an
eight-row, eight-pixel offset (DERIVED). The hooks at 1749:0085 and 00C0 skip
the start register's retrace waits. Each write queues a present that applies
the copper and BPLCON1 scroll at vertical blank. The shake fixture stops in
the crash's one-tick delays and checks the actual display at a nonzero start.
It seeds the guest's countdown value 10h when a soft crash leaves it below two.
Display comparisons at starts 1 and 50h matched on `a1200-030` (MEASURED).

The game's own INT 09h handles the keyboard. Port 2's digital joystick maps to
gameport stick A. The Amiga joystick check sends Ctrl-J at the eleventh driving
pass, calibrates, then checks the steering bits in a 25-field window. The
input routine clears those bits at 01DEC before setting them at 01E44. In four
of twelve runs one field sampled the intermediate zero (MEASURED).

### Amiga audio timing

The shared `fm_paula.c` re-hoster drives Paula through `Audio.cpp`. A key-on's
restart is scheduled five CIA ticks after its `rt_opl_keyon_at` stamp. This
keeps onset scheduling on the game's 145.6 Hz grid. The smoke check measures
whether restarts land on that grid, with a plant that falls back to field
timing. See [audio performance](performance.md#audio) for the timing costs.

In a 1,500-field title sample on `a1200-030`, 3,166 of 4,376 ticks ran on the
next CIA tick. INT 1Ah polling at 16D30 held delivery, with 3,154 of 3,162
posts attributable to `rt_irq_mask` (MEASURED). `po_tick` uses `rt_irq0_owed()`
to keep the scheduled time of the delivery. The count of consecutive key-on
intervals that disagreed with their stamps fell from 287 of 320 to 68 of 320,
while 125 restarts became late during longer holds. The native tick delay
waits on the count without the service hold. In its title sample 4,326 of
4,376 ticks ran on their scheduled CIA tick. All 278 waits ended at their
target, and four of 261 intervals differed from their stamps (MEASURED).

The rhythm kit comes from the DOS title, menu and drive OPL traces
(`make opl-traces`). It covers 2,133 strikes with 14 sounds in 55,148 bytes
(MEASURED). Field-level register copies can catch a patch partway through its
writes. In that case the backend plays the kit's sound for the same drum.
The smoke check permits such substitutions and catches a render at strike
time through `fm_drum_renders`.

### Amiga Test Drive II samples

`Td3InstallTD2` verifies and copies seven files from the pinned Amiga donor
into the installed game's `TD2` drawer. The `TD2` Shell argument or tooltype
selects the samples for the mapped effects. Unnamed effects use FM. The
engine takes Paula voice 3 while its effect plays, and the other samples use
voices 2–0 at full volume. Effects 0Ah and 0Ch play `shortcrash`, and effect 6
plays `crash`. The original effect numbers and evidence are under “The sound
effects” in [Pacing](#pacing).

The engine uses nine times DS:1298 as RPM (MEASURED against the tachometer).
The original Test Drive II period formula is 2,398,600 divided by RPM. The
Amiga port halves that period to raise the pitch by an octave and slides
between successive speeds field by field. `make td2-player` checks the
sample player, and `make smoke` checks the samples and its mute plant.

### Rhythm timing after ACCOLADE PRESENTS

MEASURED on the pinned DOSBox-X reference at fixed 1,800 cycles and on PAL `a1200-030`.
On DOS, one Enter at TD3.EXE 02043 (01EE:0163, the wait after the logo fade-in) reaches the
main select loop at 01EE:1708. The OPL trace shows the menu song's first hi-hat and bass drum
rising edges on BDh 0.30 ms apart. Its first two drum groups are 163.13 ms apart. The beat
then uses intervals of 24 or 25 ticks at the programmed PIT rate. On the Amiga, one Enter
at the visible ACCOLADE PRESENTS logo reaches the main select screen. Diagnostic images
record CIA tick time, deliveries run and owed, the drum key-on stamp copied by the field
task, and the beam position at the DMACON enable of a rhythm voice (channel `FM_DRUMS` in
`paula_out.c`). The audio backend's field count includes the VBlanks served by Exec
inside I/O windows.

With the service hold in force across native file I/O, the number of owed deliveries
above those run reaches 12 in one run and 10 in another. In the latter,
the hold spans a series of short windows of 0.5–1.7 ms each, with the count of delivered
ticks unchanged between them. The last title drum group and first menu drum restart play
13.74 ms apart in the first run and 68.50 ms apart in the second. The owed-tick scheduler
keeps the clock for pending restarts, but the guest's key-on writes reach it in bursts
around the song change. The longer timed run records zero late restarts, including both
starts at the transition. The first interval within the menu song is 157.64 ms in the
first Amiga run and 164.54 ms in the second, against 163.13 ms in DOS.

From the third menu drum group, all 23 measured Paula intervals in the longer run match
the OPL intervals within 0.84 ms and their guest stamp differences within 0.34 ms. A
second run with the individual BDh writes traced matches 15 intervals within 0.78 ms.
With `TD3_PLANT_FIELD_ONSETS` clearing the key-on stamps before the Paula queue, 18 of the
same 23 intervals miss the reference by more than one PIT tick (about 6.87 ms), with a
34.52 ms maximum error. Seventeen miss the guest stamp differences by more than one tick.
All Amiga runs use dummy audio. These are measured start times at the hardware interface.

The Amiga platform now allows the proved gameplay IRQ0 handler during native opens,
reads, seeks and closes. It keeps the DOS service hold for keyboard delivery and the
copies to guest memory. An entire multi-chunk read keeps the hold if its destination
could overlap the handler's footprint, including its two current sound data segments.
In the guarded build, at most two ticks queue up through the same skip on `a1200-030`,
and the first 17 intervals within the menu song match the DOS OPL trace within 1.41 ms
(MEASURED). `make smoke` also exercises a controlled wait in an eligible `DATAB.DAT` read
under Exec, with `amiga/file_irq.gdb` checking that the ticks ran during that wait and
that the game reached the main select loop. The handler ran on 26 of 26 CIA ticks in
the guarded build, and on 0 of 24 when the plant restored the hold (MEASURED).

## Not yet known

The `.DAT` container and `.LZ` formats, the code behind the unresolved indirect transfers,
and what a finished leg or course reads.
