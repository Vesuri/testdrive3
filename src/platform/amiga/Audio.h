/* Adapted from Ultima Underworld src/platform/amiga/Audio.h at be7b027 (manifest/references.tsv). */
#ifndef _AUDIO_H
#define _AUDIO_H

#include "Util.h"

// AdLib FM on Paula: the shared FM re-hoster (fm_paula.c) turns the guest's
// OPL registers into four voice commands in the field task; the shared Paula
// backend (paula_out.c) plays them a fixed delay later, a key-on's restart
// from the tick it came in (src/runtime/PORT.md).
class Audio {
public:
    // The Chip loop pool and the re-hoster (before the takeover); false
    // without the Chip RAM.
    static bool begin();
    static void end();

    // DMA on for the four channels on a silent loop; off again, volume 0.
    static void takeOver();
    static void handBack();

    // The field task after a vertical blank (plat_service; in I/O windows a
    // software interrupt, Td3.cpp): the next commands.
    static void service();
    // Vertical blank (in I/O windows Exec's VERTB chain): the backend's field (po_vblank).
    static void verticalBlank();
    // Each CIA tick's entry, before the game's IRQ0 (amiga_platform.c cia_tick): the tick's
    // time for its key-ons, the restarts and steps due (po_tick).
    static void tick();
};

#endif
