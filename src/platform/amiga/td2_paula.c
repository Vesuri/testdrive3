/* Adapted from Secret Weapons of the Luftwaffe src/platform/amiga/tfh_paula.c at 05b56c9 (manifest/references.tsv). */
/* Test Drive II sample player (td2_paula.h, open work 4). The samples take Paula voices ahead
 * of the music (the owner, 2026-12-14: the effects have priority, the music makes room): the
 * engine holds voice 3 while any OPL channel's effect (the driver's DS:CAA9) is the engine, and
 * the other effects with a Test Drive II counterpart (docs/source-inventory.md, "The sound
 * effects") take voices 2, 1 and 0 as they start, up to three at once, the oldest giving way to
 * a fourth. A one-shot plays once to its end; a loop plays while some channel's DS:CAA9 holds its
 * effect, at least once through. The FM channels the samples replace are muted, and the voices
 * they hold are left out of the music (FM_RESERVE). The engine's period follows the engine speed
 * an octave above Test Drive II's own (duel 0D154: 2,398,600 / the revs, 800 at least, within
 * 130-1,800; here halved, ENGINE_PERIOD_REVS), slid field by field between the passes' values, the
 * revs 9 x DS:1298, as TD3's tachometer reads it (MEASURED on the host: 125, 222, 305, 500 and
 * 772 read 1,000, 2,000, 3,000, 4,000 and 7,000 RPM); the siren's sweeps between 14,000 and 23,000 by a hundredth a
 * field, over the sample's 24 bytes (duel CF8E-D04E, its Doppler term left out). */
#include "td2_paula.h"

#define CHANNELS 9
#define VOLUME_FULL 64
#define PERIOD_FLOOR 124
#define SILENCE_BYTES 4
#define CLOCK_PAL 3546895u
#define CLOCK_NTSC 3579545u
#define NONE 0xff
/* The engine's period: Test Drive II's 2,398,600 / the revs (duel 0D154) halved, an octave
 * higher (the owner, 2026-12-15: Test Drive II's mapping sounded too low), within 124 (Paula's
 * floor, PERIOD_FLOOR) and 900. */
#define ENGINE_PERIOD_REVS 1199300u
#define ENGINE_PERIOD_MIN 124
#define ENGINE_PERIOD_MAX 900

const char *const td2_names[TD2_SOUNDS] = {"crash", "shortcrash", "Bump", "Squeal", "radar", "siren", "f40engine"};

struct sample {
    const int8_t *pcm;
    uint16_t bytes, period;
};
static struct sample samples[TD2_SOUNDS];
static const int8_t *silence;
static uint8_t ready;
uint32_t td2_starts;

/* Per effect (0-17h): its sample, or NONE (FM), and its volume. 0Ah and 0Ch, the hit of a
 * traffic sign, play shortcrash, and 6, driving into water, crash (owner, 2026-12-15); 0Bh
 * and the unnamed effects have no counterpart in Test Drive II (owner, 2026-12-14). */
#define EFFECTS 0x18
static const uint8_t sound_of[EFFECTS] = {
    NONE, TD2_ENGINE, TD2_CRASH, NONE, TD2_SHORTCRASH, NONE, TD2_CRASH, NONE, /* 0-7 */
    NONE, NONE, TD2_SHORTCRASH, NONE, TD2_SHORTCRASH, NONE, TD2_RADAR, TD2_SQUEAL, /* 8-0Fh */
    TD2_SQUEAL, TD2_SQUEAL, NONE, TD2_BUMP, TD2_SIREN, NONE, NONE, TD2_SIREN, /* 10h-17h */
};
static uint8_t loops(uint8_t s) { return s == TD2_ENGINE || s == TD2_SIREN || s == TD2_SQUEAL; }

#define ENGINE_EFFECT 1
#define ENGINE_VOICE 3
#ifdef TD3_PLANT_TD2_ONE_VOICE  /* make td2-player's plant: one voice for every other effect */
#define SLOTS 1
#else
#define SLOTS 3                 /* the other effects' voices: slot k on voice 2 - k */
#endif

struct play {
    uint8_t effect;         /* the effect held, NONE */
    uint8_t sound;
    uint8_t ch, starts;     /* the channel it started on and that channel's start count then */
    uint8_t first;          /* the start's field still to come */
    uint16_t fields;        /* fields left of its one play through */
    uint32_t order;         /* when it started, the oldest giving way */
    uint16_t sweep;         /* the siren's value */
    int8_t dir;
};
static struct play slots[SLOTS];
static uint8_t seen_starts[CHANNELS];
static uint8_t seen, engine_on;
static uint32_t clock_order;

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

/* The engine speed changes once a pass (annotations/substep-state.csv, DS:1298), a few times a
 * second; the revs slide to each new value over the fields the last change took (1-25), so the
 * pitch moves every field. Revs in 1/256ths. */
static int32_t revs_now, revs_step;
static uint16_t revs_target, revs_since;

static uint16_t engine_period(uint16_t engine, uint8_t restart)
{
    int32_t target = (int32_t)(9u * engine) << 8;
    uint32_t revs, per;
    if (revs_since < 25) ++revs_since;
    if (restart) {
        revs_now = target, revs_step = 0, revs_target = engine, revs_since = 0;
    } else if (engine != revs_target) {
        revs_step = (target - revs_now) / (int32_t)revs_since;
        revs_target = engine, revs_since = 0;
    }
    revs_now += revs_step;
    if ((revs_step > 0 && revs_now > target) || (revs_step < 0 && revs_now < target)) revs_now = target;
    revs = (uint32_t)revs_now >> 8;
    if (revs < 800u) revs = 800u;
    per = ENGINE_PERIOD_REVS / revs;
    return (uint16_t)(per < ENGINE_PERIOD_MIN ? ENGINE_PERIOD_MIN : per > ENGINE_PERIOD_MAX ? ENGINE_PERIOD_MAX : per);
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

static uint16_t play_fields(const struct sample *s)
{
    return (uint16_t)((uint32_t)s->bytes * s->period / ((fm_ntsc ? CLOCK_NTSC : CLOCK_PAL) / 50u) + 2);
}

static void start(uint8_t e, uint8_t ch, uint8_t count)
{
    struct play *p = 0;
    uint8_t k;
    for (k = 0; k < SLOTS && !p; ++k)       /* the same effect again: started over */
        if (slots[k].effect == e) p = &slots[k];
    for (k = 0; k < SLOTS && !p; ++k)
        if (slots[k].effect == NONE) p = &slots[k];
    if (!p) {                               /* every voice held: the oldest gives way */
        p = &slots[0];
        for (k = 1; k < SLOTS; ++k)
            if (slots[k].order < p->order) p = &slots[k];
    }
    p->effect = e;
    p->sound = sound_of[e];
    p->ch = ch;
    p->starts = count;
    p->first = 1;
    p->fields = play_fields(&samples[p->sound]);
    p->order = ++clock_order;
    p->sweep = 14000;
    p->dir = 1;
    ++td2_starts;
}

static uint8_t held(const uint8_t *playing, uint8_t e)
{
    uint8_t ch;
    for (ch = 0; ch < CHANNELS; ++ch)
        if (playing[ch] == e) return 1;
    return 0;
}

static void fill(struct fm_voice *o, const struct sample *s, uint8_t restart, uint8_t again, uint16_t period)
{
    o->channel = -1;
    o->steps = 0;
    o->restart = restart;
    o->volume = VOLUME_FULL;    /* every sample at full volume, against the music (the owner, 2026-12-14) */
    if (again) {
        o->loop = s->pcm;
        o->bytes = s->bytes;
    } else {
        o->loop = silence;      /* a one-shot's repeat: silence after its one play */
        o->bytes = SILENCE_BYTES;
    }
    o->period = period;
}

uint16_t td2_field(const uint8_t *id, const uint8_t *starts, const uint8_t *playing, uint16_t engine,
                   struct fm_voice *voice, uint8_t *lent)
{
    uint16_t mask = 0;
    uint8_t ch, k;
    *lent = 0;
    if (!ready) return 0;
    if (!seen) {            /* the counts as they stand: no start before the player's first field */
        for (ch = 0; ch < CHANNELS; ++ch) seen_starts[ch] = starts[ch];
        for (k = 0; k < SLOTS; ++k) slots[k].effect = NONE;
        seen = 1;
    }
    for (ch = 0; ch < CHANNELS; ++ch) {
        uint8_t e = id[ch];
        if (starts[ch] == seen_starts[ch]) continue;
        seen_starts[ch] = starts[ch];
        if (e < EFFECTS && sound_of[e] != NONE && e != ENGINE_EFFECT) start(e, ch, starts[ch]);
    }
    /* The engine: whenever a channel plays it, on its own voice. */
    if (held(playing, ENGINE_EFFECT)) {
        if (!engine_on) ++td2_starts;
        fill(&voice[ENGINE_VOICE], &samples[TD2_ENGINE], !engine_on, 1, engine_period(engine, !engine_on));
        *lent |= 1u << ENGINE_VOICE;
        mask = (uint16_t)(mask | FM_RESERVE(ENGINE_VOICE));
        engine_on = 1;
    } else {
        engine_on = 0;
    }
    for (k = 0; k < SLOTS; ++k) {
        struct play *p = &slots[k];
        uint8_t v = (uint8_t)(SLOTS - 1 - k);
        const struct sample *s;
        if (p->effect == NONE) continue;
        if (!p->first && !p->fields && (!loops(p->sound) || !held(playing, p->effect))) {
            p->effect = NONE;
            continue;
        }
        s = &samples[p->sound];
        fill(&voice[v], s, p->first, p->first || loops(p->sound),
             p->sound == TD2_SIREN ? siren_period(p) : s->period);
        if (p->fields) --p->fields;
        p->first = 0;
        *lent |= (uint8_t)(1u << v);
        mask = (uint16_t)(mask | FM_RESERVE(v));
        if (starts[p->ch] == p->starts) mask = (uint16_t)(mask | 1u << p->ch);  /* its channel not yet reused */
    }
    /* Every channel playing an effect a sample stands for is muted. */
    for (ch = 0; ch < CHANNELS; ++ch)
        if (playing[ch] < EFFECTS && sound_of[playing[ch]] != NONE) mask = (uint16_t)(mask | 1u << ch);
    return mask;
}
