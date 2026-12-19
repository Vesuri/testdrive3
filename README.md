# Test Drive III: The Passion — Amiga

An unofficial Amiga port of Accolade's 1990 DOS driving game **Test Drive III:
The Passion**. Pick a car and race the clock on the Pacific–Yosemite course.

The port runs the original game logic translated from x86 to 68020 code. Its
320 × 200, 256-colour VGA graphics run on AGA, and Paula recreates the Ad Lib
music and effects.

**Current release: 0.2 (19.12.2026), an alpha.**
[Download TestDrive3-0.2.lha](https://github.com/Vesuri/testdrive3/releases/download/0.2/TestDrive3-0.2.lha)

## What's new in 0.2 (19.12.2026)

- Driving looks smoother when the Amiga can keep up.
- Fixed flying traffic and trains straying off their tracks on later sections.
- Windshield wipers keep a steady pace as the frame rate changes.
- Smoother camera rotation and zoom in F5 chase view and F10 instant replay,
  and smoother replay playback. Fixed distorted wheels and cars and
  flickering scenery in both views.
- The dashboard stays intact when you return from instant replay.

## What to expect from 0.2

- **Tested on emulated A1200s with a 68030 and 68040.** The title, car selection,
  driving, keyboard and digital joystick, crashes, the return to car selection
  after game over, and quitting have been checked. The full course and finish
  sequence still need playtesting.
- **Speed depends on the machine and scene.** Busy scenes can draw fewer frames,
  and the race can slow down when the CPU cannot keep up. Performance on real
  Amigas is still unmeasured.
- **Sound.** The original music and effects play through Paula. The installer
  can substitute engine and other sound effects from your Amiga copy of
  **Test Drive II**.
- **Copy protection.** The game skips the code-wheel question.
- **Reporting a stop.** If the game stops, include your machine or emulator
  setup, what you were doing, and any `TD3` message from the Shell.
  [Report an issue](https://github.com/Vesuri/testdrive3/issues)

## Requirements and installation

- An AGA Amiga with Kickstart 3.0 or newer and a 68020 or better. Run SetPatch
  at boot. A faster CPU is recommended for driving.
- **2 MB Chip RAM**, **2 MB free Fast RAM**, and about **4 MB of disk space**
  during installation.
- **Commodore Installer 43** or newer.
- Your own three-floppy DOS release of **Test Drive III: The Passion** with
  `TD3.EXE` Version 2.0. The release archive contains the Amiga program and
  installer. Supply the DOS files separately.

1. On a PC or in DOSBox, install the DOS game and run `SETUP`. Select
   **VGA/MCGA (256 colours)** and **Ad Lib/Sound Blaster**, then save.
2. Extract `TestDrive3-0.2.lha`, open **TestDrive3 Install** and double-click
   **Install**. Choose a destination and point Installer at the configured DOS
   drawer containing `TD3.EXE` and `TD3.CFG`.
3. Choose **Original Ad Lib** or **Amiga Test Drive II** effects. For Test Drive II,
   select your installed Amiga Test Drive II drawer with `data/sfx` and
   `data/cars`.
4. Double-click **TestDrive3** in the installed drawer to start from Workbench.
   From a Shell, change to its `data` drawer and run `Td3`. Use `Td3 TD2` or
   the Workbench icon's `TD2` tooltype to select the installed samples.

See the [release ReadMe](release/ReadMe) for installation and sound details.

## Controls

Use the arrow keys to drive. For a digital joystick in port 2, press **Ctrl-J**
while driving and follow the calibration prompt. To quit, press **Esc** and
answer **Y** in the drive to return to car selection. Press **Esc** and answer
**Y** there to return to Workbench or the Shell.

## Building

The build uses the AmigaXDev toolchain with `m68k-amiga-elf-gcc`, vasm, and
`elf2hunk`. Stage the DOS archive at
`tmp/originals/003367_test_drive_3.7z`. Package tests that exercise the optional
sound effects also use `tmp/donor/TestDrive2_v1.5_0588.lha`.

```sh
make dos-install      # install and configure the reference DOS game
make gen              # generate the translated program
make amiga            # build amiga/out/Td3.exe
make release-archive  # build and audit the LHa archive in dist
make package          # also run the installer, Workbench, and smoke checks
make preinstalled     # your own installed copy in dist (never share it: it holds the game)
make help             # all targets
```

For development details, see the [source inventory](docs/source-inventory.md),
[port design](docs/design.md), and [open work](docs/open-work.md).

## Credits

Amiga port by Vesa Halttunen (Vesuri). Test Drive III and its original assets
belong to their respective copyright holders.
