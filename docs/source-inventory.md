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

Each image is 368,640 bytes, the size of a raw 360 KB 5.25" floppy (40 × 2 × 9 × 512), and
`file(1)` reads a DOS 3.3 boot sector with media descriptor FDh and FAT12 on each (MEASURED
by size and `file` only). The 1.44 MB images of the earlier DOS ports were a different
format; nothing else is known.

## Not yet known

Nothing past the sizes, hashes and boot-sector type has been examined. Open work item 1
records, with evidence classes: the volume labels, the file list of each disk, the
installer and any archive format, the release (title, version, date, language), the
executables and their packers, overlays, the drivers and what the installer writes.
