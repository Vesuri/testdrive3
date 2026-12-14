/* Adapted from Secret Weapons of the Luftwaffe src/platform/amiga/tfh_paula.h at 05b56c9 (manifest/references.tsv). */
/* Test Drive II sample player (design "Sound", open work 4): the game's named effects played
 * with the Amiga Test Drive II samples the installer copies (tools/install-data), the rest on
 * the FM re-hoster. Plain C, no Amiga headers, as fm_paula.c. */
#ifndef TD3_TD2_PAULA_H
#define TD3_TD2_PAULA_H

#include <stdint.h>
#include "fm_paula.h"

/* The samples, in the order of td2_names. */
enum { TD2_CRASH, TD2_SHORTCRASH, TD2_BUMP, TD2_SQUEAL, TD2_RADAR, TD2_SIREN, TD2_ENGINE, TD2_SOUNDS };
extern const char *const td2_names[TD2_SOUNDS];

/* A file's samples: Test Drive II's format, a big-endian long of sample bytes, a word of the
 * rate in Hz, then the signed bytes. The Chip bytes it needs (even), 0 if it is not one. */
uint32_t td2_bytes(const uint8_t *file, uint32_t size);
/* Sample k's file into `chip` (td2_bytes of it); 0 on success. */
int td2_load(uint8_t k, const uint8_t *file, uint32_t size, int8_t *chip);
/* After every td2_load: `silence` PO_SILENCE_BYTES zero Chip bytes. 1 if every sample loaded. */
int td2_ready(const int8_t *silence);

/* One field. id and starts: per OPL channel, the effect last started there and the starts
 * counted (port_sfx_id, port_sfx_starts); playing: the driver's effect by channel (DS:CAA9),
 * which holds a long effect while it plays; engine: the engine speed (DS:1298). Fills
 * voice[v] of each voice a sample holds (the engine voice 3, the others 2, 1 and 0), sets its
 * bit in *lent, and returns fm_field's mute mask (the channels whose effects the samples
 * replace, FM_RESERVE of their voices: the music makes room). */
uint16_t td2_field(const uint8_t *id, const uint8_t *starts, const uint8_t *playing, uint16_t engine,
                   struct fm_voice *voice, uint8_t *lent);

/* Samples started, for the smoke. */
extern uint32_t td2_starts;

#endif
