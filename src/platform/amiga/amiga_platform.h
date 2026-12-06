/* Adapted from Ultima Underworld src/platform/amiga/amiga_platform.h at be7b027 (manifest/references.tsv). */
#ifndef TD3_AMIGA_PLATFORM_H
#define TD3_AMIGA_PLATFORM_H

#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

/* The Workbench start message (start.c), 0 from a Shell. */
struct WBStartup;
extern struct WBStartup *amiga_wb_startup;

/* The translated program's lifetime (amiga_platform.c). open: dos.library,
 * the arguments (from Workbench the icon's drawer), guest memory, the machine
 * model and the PIT; 0 on failure; call it before the takeover. run: from the
 * program entry until it stops; returns the plat_exit code. close: after the
 * hand-back. */
int amiga_guest_open(void);
int32_t amiga_guest_start(uint8_t *block);   /* amiga_run.s */
long amiga_guest_run(void);
void amiga_guest_close(void);

/* An I/O window around DOS calls (Td3.cpp); nests, no-op outside the
 * takeover. */
void amiga_io_begin(void);
void amiga_io_end(void);

/* 1 for an NTSC display (60 Hz fields, NTSC clocks), from graphics'
 * DisplayFlags at Td3's open: the mode LoadView(NULL) gives at the
 * takeover, whatever the Workbench screen's. Display, CIA timer and key
 * repeat follow it. */
extern uint8_t amiga_ntsc;
/* Beam line of the display's first row (Td3.cpp window): PAL $38; NTSC $2C,
 * the standard 200-line window $2C-$F4. */
#define AMIGA_TOP_LINE (amiga_ntsc ? 0x2c : 0x38)

extern volatile uint32_t amiga_frames;
extern volatile uint32_t amiga_io_frames;
/* 1 from the VERTB handler's first statement (before its acknowledge) to its
 * end. While it is set or VERTB is requested, a CIA tick posts
 * (amiga_platform.c vblank_owed). The guest handlers run with the mask lowered
 * to 2; run over an interrupted blank, VERTB could be taken again nested and
 * the interrupted blank resume after the guest handler (Wing Commander 2
 * 377426a, MEASURED there: the field counted twice). */
extern volatile uint8_t amiga_vblank_busy;

#ifdef __cplusplus
}
#endif

#endif
