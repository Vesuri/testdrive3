<!-- Adapted from Ultima Underworld src/platform/amiga/framework/README.md at be7b027 (manifest/references.tsv). -->
# dA JoRMaS Amiga framework

The AGA display layer of `src/platform/amiga/Td3.cpp`: `AmigaHardware`, `Bitmap`,
`CopperList` and `Palette24Bit`, with the headers they include (`Palette.h`, `Sprite.h`,
`Util.h`). Copied unchanged (each file's first line names its source) from Ultima Underworld
at be7b027 (`manifest/references.tsv`), whose copy came from Wing Commander 2 bd4f356 and
Secret Weapons of the Luftwaffe 658fc60, the DanceDiverse3 lineage by way of Slicks a09987d:
every custom-chip and CIA register pointer `volatile`, Slicks' blitter-queue leak fix and
startup-only copper palette storage. `Palette.cpp`, `Sprite.cpp` and `Util.cpp` are not
copied: nothing here calls them.

Not AmigaXDev's canonical tree (`$AMIGA_FRAMEWORK`), which has diverged from this lineage:
it lacks `AmigaHardware::releaseBlitterQueue`, which `Td3.cpp` calls, and its assembler
`Bitmap` bodies trap on a non-interleaved bitmap, which `Td3.cpp` uses (its README, "What this
copy is"). Compare with it with `python3 -m amigaxdev.framework diff
src/platform/amiga/framework`: against the tree installed on 2026-12-06 every file differs,
and its `*Assembler.s` and `daj_math.h` have no counterpart here.

`SASCCompat.h` and the small conditional declarations in the headers adapt the original SAS/C
interfaces to the `m68k-amiga-elf-g++` build; `compat-include/stdint.h` lets the C++ sources
include the runtime's C headers, taking the fixed-width types from `SASCCompat.h`.
