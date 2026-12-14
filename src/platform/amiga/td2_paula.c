/* Adapted from Secret Weapons of the Luftwaffe src/platform/amiga/tfh_paula.c at 05b56c9 (manifest/references.tsv). */
/* Test Drive II sample player (td2_paula.h, open work 4). Each OPL channel whose last started
 * effect has a Test Drive II counterpart (docs/source-inventory.md, "The sound effects") is
 * held by a sample on its own Paula voice and muted on the FM re-hoster: a one-shot plays
 * once, and holds the channel until both it and the FM effect it replaces (the driver's
 * DS:CAA9) have ended; a loop plays while DS:CAA9 still holds its effect. The engine's period
 * follows the engine speed as Test Drive II's own (duel 0D154: 2,398,600 / the revs, 800 at
 * least, within 130-1,800), the revs taken as 4 x DS:1298 + 800; the siren's sweeps between
 * 14,000 and 23,000 by a hundredth a field, over the sample's 24 bytes (duel CF8E-D04E, its
 * Doppler term left out). */
#include "td2_paula.h"

#define CHANNELS 9
#define VOLUME_FULL 64
#define PERIOD_FLOOR 124
#define SILENCE_BYTES 4
#define CLOCK_PAL 3546895u
#define CLOCK_NTSC 3579545u
#define NONE 0xff

const char *const td2_names[TD2_SOUNDS] = {"crash", "shortcrash", "Bump", "Squeal", "radar", "siren", "f40engine"};

struct sample {
    const int8_t *pcm;
    uint16_t bytes, period;
};
static struct sample samples[TD2_SOUNDS];
static const int8_t *silence;
static uint8_t ready;
uint32_t td2_starts;

/* Per effect (0-17h): its sample, or NONE (FM), and its volume. The police's 0Ah-0Ch have no
 * counterpart in Test Drive II, nor the unnamed effects (owner, 2026-12-14). */
#define EFFECTS 0x18
static const uint8_t sound_of[EFFECTS] = {
    NONE, TD2_ENGINE, TD2_CRASH, NONE, TD2_SHORTCRASH, NONE, NONE, NONE,    /* 0-7 */
    NONE, NONE, NONE, NONE, NONE, NONE, TD2_RADAR, TD2_SQUEAL,              /* 8-0Fh */
    TD2_SQUEAL, TD2_SQUEAL, NONE, TD2_BUMP, TD2_SIREN, NONE, NONE, TD2_SIREN, /* 10h-17h */
};
static const uint8_t volume_of[TD2_SOUNDS] = {64, 64, 64, 48, 48, 48, 40};
static uint8_t loops(uint8_t s) { return s == TD2_ENGINE || s == TD2_SIREN || s == TD2_SQUEAL; }

struct play {
    uint8_t starts;         /* the channel's start count last seen */
    uint8_t effect;         /* the effect held, NONE */
    uint8_t sound;
    uint8_t first;          /* the start's field still to come */
    uint16_t fields;        /* a one-shot's fields left */
    uint16_t sweep;         /* the siren's value */
    int8_t dir;
};
static struct play plays[CHANNELS];
static uint8_t seen;

static uint16_t be16(const uint8_t *p) { return (uint16_t)(p[0] << 8 | p[1]); }
static uint32_t be32(const uint8_t *p) { return (uint32_t)p[0] << 24 | (uint32_t)p[1] << 16 | (uint32_t)p[2] << 8 | p[3]; }

uint32_t td2_bytes(const uint8_t *file, uint32_t size)
{
    uint32_t n;
    if (size < 8) return 0;
    n = be32(file);
    if (n + 6 != size || n < 2 || n > 65534u || be16(file + 4) < 1000) return 0;
    return (n + 1) & ~1u;
}

int td2_load(uint8_t k, const uint8_t *file, uint32_t size, int8_t *chip)
{
    uint32_t n = td2_bytes(file, size), i;
    uint32_t clock = fm_ntsc ? CLOCK_NTSC : CLOCK_PAL;
    uint32_t per;
    if (k >= TD2_SOUNDS || !n) return 1;
    for (i = 0; i < n; ++i) chip[i] = i < size - 6 ? (int8_t)file[6 + i] : 0;
    per = clock / be16(file + 4);
    samples[k].pcm = chip;
    samples[k].bytes = (uint16_t)n;
    samples[k].period = (uint16_t)(per < PERIOD_FLOOR ? PERIOD_FLOOR : per > 65535u ? 65535u : per);
    return 0;
}

int td2_ready(const int8_t *quiet)
{
    uint8_t k;
    silence = quiet;
    ready = 0;
    for (k = 0; k < TD2_SOUNDS; ++k)
        if (!samples[k].pcm) return 0;
    ready = 1;
    return 1;
}

static uint8_t voice_of(uint8_t ch) { return ch == 5 ? 3 : ch == 4 ? 2 : ch == 3 ? 1 : 0; }

static uint16_t engine_period(uint16_t engine)
{
    uint32_t revs = 4u * engine + 800u, per = 2398600u / revs;
    return (uint16_t)(per < 130 ? 130 : per > 1800 ? 1800 : per);
}

static uint16_t siren_period(struct play *p)
{
    uint16_t per;
    if (p->dir > 0) {
        p->sweep = (uint16_t)(p->sweep + p->sweep / 100);
        if (p->sweep > 23000) p->dir = -1;
    } else {
        p->sweep = (uint16_t)(p->sweep - p->sweep / 100);
        if (p->sweep < 14000) p->dir = 1;
    }
    per = (uint16_t)(p->sweep / samples[TD2_SIREN].bytes);
    return per < PERIOD_FLOOR ? PERIOD_FLOOR : per;
}

uint16_t td2_field(const uint8_t *id, const uint8_t *starts, const uint8_t *playing, uint16_t engine,
                   struct fm_voice *voice, uint8_t *lent)
{
    uint16_t mask = 0;
    uint8_t ch;
    *lent = 0;
    if (!ready) return 0;
    if (!seen) {            /* the counts as they stand: no start before the player's first field */
        for (ch = 0; ch < CHANNELS; ++ch) plays[ch].starts = starts[ch], plays[ch].effect = NONE;
        seen = 1;
    }
    for (ch = 0; ch < CHANNELS; ++ch) {
        struct play *p = &plays[ch];
        uint8_t v = voice_of(ch);
        struct fm_voice *o;
        const struct sample *s;
        if (starts[ch] != p->starts) {
            uint8_t e = id[ch];
            p->starts = starts[ch];
            p->effect = NONE;
            if (e < EFFECTS && sound_of[e] != NONE) {
                p->effect = e;
                p->sound = sound_of[e];
                p->first = 1;
                s = &samples[p->sound];
                p->fields = (uint16_t)((uint32_t)s->bytes * s->period / ((fm_ntsc ? CLOCK_NTSC : CLOCK_PAL) / 50u) + 2);
                p->sweep = 14000;
                p->dir = 1;
                ++td2_starts;
            }
        }
        if (p->effect == NONE) continue;
        if (loops(p->sound) ? playing[ch] != p->effect && !p->first
                            : !p->fields && playing[ch] != p->effect) {
            p->effect = NONE;
            continue;
        }
        if (*lent & (1u << v)) continue;    /* another channel holds the voice this field */
        s = &samples[p->sound];
        o = &voice[v];
        o->channel = -1;
        o->steps = 0;
        o->restart = p->first;
        o->volume = volume_of[p->sound];
        if (p->first || loops(p->sound)) {
            o->loop = s->pcm;
            o->bytes = s->bytes;
        } else {
            o->loop = silence;      /* the one-shot's repeat: silence after its one play */
            o->bytes = SILENCE_BYTES;
        }
        o->period = p->sound == TD2_ENGINE ? engine_period(engine)
                  : p->sound == TD2_SIREN ? siren_period(p) : s->period;
        if (p->fields) --p->fields;
        p->first = 0;
        *lent |= (uint8_t)(1u << v);
        mask = (uint16_t)(mask | 1u << ch | FM_RESERVE(v));
    }
    return mask;
}
