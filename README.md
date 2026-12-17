# Test Drive 3

An Amiga port of Test Drive III: The Passion (Accolade, 1990), from the DOS release. The
owner's floppy images are pinned, extracted and inventoried without running them, and the
game is installed and configured by its own installer under the shared reference DOSBox-X.

## Inputs

AmigaXDev's `make setup` supplies the shared tools (`~/.local/share/amiga/env.sh`),
including 7zz and the scripted reference DOSBox-X (`$AMIGA_DOSBOX_X`). Supply the original yourself, read-only, at the path below.
Git ignores it; `manifest/originals.sha256` pins its SHA-256.

| Path | What |
|---|---|
| `tmp/originals/003367_test_drive_3.7z` | the DOS release on three 360 KB floppy images, 602,342 bytes, SHA-256 `fe187eab…0626bdde` |
| `tmp/donor/TestDrive2_v1.5_0588.lha` | optional, for the Test Drive II sound effects: the Amiga Test Drive II WHDLoad install (`manifest/donor-sound.sha256`, its sound files `manifest/donor-files.sha256`) |

## Commands

```sh
make verify-input   # the archive against manifest/originals.sha256
make dos-disks      # disk1-3.img into tmp/dos/disks, checked; prints DISKS PASS
make inspect        # the disks' files, headers, unpacked executables and census; INSPECT PASS
make test-inspect   # planted defects against the inspect checks; INSPECT SABOTAGE PASS
make dos-install    # INSTALL.EXE and SETUP.EXE, scripted, twice; prints INSTALL PASS
make dos-play       # the configured game in a DOSBox-X window, on a fresh copy
make pace           # the driving loop's pacing, traced (CYCLES='fixed N'); prints PACE PASS
make entry          # the memory at the game's entry against the rebuilt image, with planted defects; prints ENTRY PASS
make ref            # the reference loop: two runs to named milestones, equal captures, wait steps, the last scene; prints REF PASS
make vendor-check   # the vendored AmigaXDev translator and runtime against their VENDOR pins
make price          # instructions of work a driving pass, inputs on pass counts, with planted defects; prints PRICE PASS
make joy            # joystick steering on the reference: calibration, stick left, right, centre, with planted defects; prints JOY PASS
make read-watch     # the copy-protection flag reads on the third-car and play-disk routes, with planted defects; prints READ WATCH PASS
make quit           # the quit route on the reference: the exit's INT 21h functions to the terminate, a control answering N; prints QUIT PASS
make dos-probe      # the launch's INT 21h AH=1Bh/36h and INT 10h AX=1009h answers on the reference, by a probe of our own, with planted defects; prints PROBE PASS
make port-check     # src/port/ against the reference at the entry, every runtime module built on the host against it and linted, with planted defects; prints PORT PASS
make opl-traces     # the reference's OPL traces of the songs into tmp/dos/opl/ (the Amiga build's drum kit)
make amiga          # the Amiga image amiga/out/Td3.exe from the generated program, the runtime and src/platform/amiga/, with the fixed step (the world a tenth of a pass a run)
make amiga-pass     # the Amiga image with the original's pacing, a whole pass a frame, build/amiga-pass/out/Td3.exe
make smoke          # gate 5's smoke: headless on the a1200-030 preset into the drive, the screen against the guest's frame, with planted defects; prints AMIGA SMOKE PASS
make amiga-play     # the Amiga image in an FS-UAE window (a1200-030)
TD2=1 amiga/run.sh  # the Amiga image with the Test Drive II sound effects (after make donor-sound and make install-helper)
make donor-sound    # the Test Drive II sound files from the staged Amiga archive into tmp/donor/td2-amiga; prints DONOR SOUND PASS
make td2-player     # the Test Drive II sample player on the host: the engine with three other samples at once, with a plant; prints TD2 PLAYER PASS
make install-helper # the installer helper Td3InstallTD2 tested on the host (Amiga and DOS Test Drive II, refusals), and its Amiga build; prints INSTALL TD2 TEST PASS
make release-archive # the alpha Installer 43 archive build/package/TestDrive3-<VERSION>.lha, audited after extraction
make package         # also run the extracted installer, launch its Workbench icon and boot-test the packaged executable
make check          # the inputs, the m68k toolchain, amigaxdev, dosbox-x and 7zz
```

See the [source inventory](docs/source-inventory.md), [design](docs/design.md),
[port plan](docs/port-plan.md), [open work](docs/open-work.md) and the
[agent rules](AGENTS.md).
