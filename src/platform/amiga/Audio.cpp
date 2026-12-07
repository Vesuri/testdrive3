/* Adapted from Ultima Underworld src/platform/amiga/Audio.cpp at be7b027 (manifest/references.tsv). */
#include <proto/exec.h>
#include <proto/dos.h>
#include <exec/memory.h>
#include <dos/dos.h>
#include <hardware/dmabits.h>
extern "C" {
#include "runtime.h"
#include "fm_paula.h"
#include "amiga_platform.h"
extern volatile ULONG amiga_ticks;   // amiga_platform.c: CIA ticks
}
#include "Audio.h"
#include "AmigaHardware.h"

// Voice v plays on Paula channel v (the donor's voice assignment). The game's only
// sound device is the AdLib (design "Sound"): no Sound Blaster block shares a voice.
#define POOL_BYTES (FM_POOL_BYTES)
#define SILENCE_BYTES 4
#define AUDIO_DMA (DMAF_AUD0 | DMAF_AUD1 | DMAF_AUD2 | DMAF_AUD3)
#define PERIOD_FLOOR 124
// A restart's DMA-off window: Paula goes idle only at the end of a period in
// its second-byte state, up to two outgoing periods (AUDxPER does not cut a
// countdown short; Revs, Rescue on Fractalus, Vette), capped; a loop
// restarted late still plays valid samples (fm_paula.c keeps the last
// field's loops).
#define RESTART_LINES_MAX 16
// Note timing (the shared runtime's rt_opl_keyon_at, PORT.md): a key-on's restart starts
// ONSET_TICKS CIA ticks after the tick it came in, fired from the tick (Audio::tick), so
// notes keep the game's timer grid (145.6 Hz) with a constant 34 ms latency instead of
// starting at the next field's vertical blank (20 ms of onset jitter, MEASURED 2026-12-06).
// 5 ticks leave the field task (after the next vertical blank, at most 2.9 ticks later) 2
// ticks to stage it. A restart whose key-on is older than ONSET_SPAN ticks (a voice moved to
// another channel) starts at the vertical blank as before.
#define ONSET_TICKS 5
#define ONSET_SPAN 8
#define ENTRY_RING 64

// AUDxLC, LEN, PER, VOL, DAT, 16 bytes a channel
struct Channel {
    const int8_t* volatile lc;
    volatile uint16_t len, per, vol, dat;
    uint16_t pad[2];
};
#define PAULA ((volatile Channel*)aud0ptrPointer)

static int8_t* pool = 0;
static const int8_t* silence = 0;
static struct fm_voice pending[FM_VOICES];
static volatile bool fresh = false;
static bool running = false;
static const int8_t* shownLoop[FM_VOICES];
static uint16_t shownBytes[FM_VOICES], shownPeriod[FM_VOICES];
// rt_irq0_runs at each CIA tick's entry (by tick & ENTRY_RING - 1): a key-on stamped run r came
// in the latest tick whose entry count is below r.
static volatile uint32_t tickEntry[ENTRY_RING];
// A voice's restart waiting for its tick; the vertical blank leaves the channel alone meanwhile.
struct Onset {
    struct fm_voice v;
    uint32_t tick;
    volatile bool armed;
};
static Onset onset[FM_VOICES];

extern "C" {
volatile uint32_t amiga_audio_restarts = 0;   // channel restarts (diagnostics)
volatile uint32_t amiga_audio_fields = 0;     // fields staged on Paula (the smoke's sound check)
volatile uint32_t amiga_audio_audible = 0;    // of those, with a voice given a loop at a volume above 0
volatile uint32_t amiga_audio_onsets = 0;     // key-on restarts started at their tick (the smoke's note timing)
volatile uint32_t amiga_audio_onsets_late = 0;    // started after it
}

bool Audio::begin()
{
    pool = (int8_t*)AllocMem(POOL_BYTES + SILENCE_BYTES, MEMF_CHIP | MEMF_CLEAR);
    if (!pool) return false;
    silence = pool + POOL_BYTES;
    fm_init(pool, POOL_BYTES);
    return true;
}

void Audio::end()
{
    if (pool) FreeMem(pool, POOL_BYTES + SILENCE_BYTES);
    pool = 0;
}

void Audio::takeOver()
{
    if (!pool) return;
    for (uint16_t c = 0; c < FM_VOICES; ++c) {
        PAULA[c].vol = 0;
        PAULA[c].lc = silence;
        PAULA[c].len = SILENCE_BYTES / 2;
        PAULA[c].per = PERIOD_FLOOR;
        shownLoop[c] = silence;
        shownBytes[c] = SILENCE_BYTES;
        shownPeriod[c] = PERIOD_FLOOR;
        onset[c].armed = false;
    }
    AmigaHardware::setDMAChannels(AUDIO_DMA, true);
    running = true;
}

void Audio::handBack()
{
    running = false;
    for (uint16_t c = 0; c < FM_VOICES; ++c) {
        PAULA[c].vol = 0;
        onset[c].armed = false;
    }
    AmigaHardware::setDMAChannels(AUDIO_DMA, false);
}

static void waitLines(uint16_t lines);
static void start(uint16_t c);

// The CIA tick of the key-on stamped run r (rt_opl_keyon_at), or -1 past ONSET_SPAN ticks.
static int32_t keyTick(uint32_t r)
{
    uint32_t now = amiga_ticks;
    for (uint32_t k = 1; k <= ONSET_SPAN && k <= now; ++k) {
        uint32_t t = now - k;
        if ((int32_t)(r - tickEntry[t & (ENTRY_RING - 1)]) > 0) return (int32_t)t;
    }
    return -1;
}

void Audio::service()
{
    if (!running) return;
    // The OPL state between two ticks' writes: the field task runs at
    // interrupt level, the tick (the game's IRQ0, which drives its sound
    // driver) masked for the copy.
    typedef uint32_t __attribute__((may_alias)) Long;
    static uint8_t opl[256] __attribute__((aligned(4)));
    static uint8_t keyon[9];
    Disable();
    for (uint16_t k = 0; k < 256; k += 4) *(Long*)(opl + k) = *(const Long*)(rt_opl + k);
    for (uint16_t k = 0; k < 9; ++k) keyon[k] = rt_opl_keyon[k];
    Enable();
    struct fm_voice v[FM_VOICES];
#ifdef TD3_PLANT_SILENT     // the sound check's plant (tests/amiga_smoke.py): every OPL channel muted
    fm_field(opl, keyon, 0x1ff, v);
#else
    fm_field(opl, keyon, 0, v);
#endif
    Disable();
    for (uint16_t c = 0; c < FM_VOICES; ++c) {
        if (onset[c].armed) {
            if (!v[c].restart) {
                // the waiting restart starts with this field's settings
                v[c].restart = 1;
                onset[c].v = v[c];
                pending[c] = v[c];
                pending[c].restart = 0;
                continue;
            }
            start(c);           // a newer key-on: the older one starts now
            ++amiga_audio_onsets_late;
        }
        // a restart the vertical blank has not staged yet still happens
        if (fresh && pending[c].restart) v[c].restart = 1;
        pending[c] = v[c];
#ifdef TD3_PLANT_FIELD_ONSETS   // the note timing's plant (tests/amiga_smoke.py): every restart at the field
        if (false) {
#else
        if (v[c].restart && v[c].channel >= 0) {
#endif
            int32_t t = keyTick(rt_opl_keyon_at[(uint8_t)v[c].channel]);
            if (t >= 0) {
                onset[c].v = v[c];
                onset[c].tick = (uint32_t)t + ONSET_TICKS;
                onset[c].armed = true;
                pending[c].restart = 0;
                if ((int32_t)(amiga_ticks - onset[c].tick) > 0) {
                    start(c);   // its tick has passed
                    ++amiga_audio_onsets_late;
                }
            }
        }
    }
    fresh = true;
    Enable();
}

static void waitLines(uint16_t lines)
{
    uint16_t line = *vhposrPointer >> 8;
    while (lines) {
        uint16_t now = *vhposrPointer >> 8;
        if (now != line) {
            line = now;
            --lines;
        }
    }
}

// A waiting restart now (the tick, or the field task under Disable): the channel's DMA
// off for up to two outgoing periods, its loop, then on.
static void start(uint16_t c)
{
    const struct fm_voice& v = onset[c].v;
    onset[c].armed = false;
    if (!v.loop) {
        PAULA[c].vol = 0;
        return;
    }
    *dmaconPointer = DMAF_AUD0 << c;
    PAULA[c].vol = 0;
    uint16_t lines = (2u * shownPeriod[c] + 226) / 227 + 2;
    waitLines(lines < RESTART_LINES_MAX ? lines : RESTART_LINES_MAX);
    PAULA[c].lc = v.loop;
    PAULA[c].len = v.bytes / 2;
    PAULA[c].per = v.period;
    PAULA[c].vol = v.volume;
    shownLoop[c] = v.loop;
    shownBytes[c] = v.bytes;
    shownPeriod[c] = v.period;
    ++amiga_audio_restarts;
    *dmaconPointer = DMAF_SETCLR | (DMAF_AUD0 << c);
}

// Each CIA tick's entry, before the game's IRQ0 runs (amiga_platform.c cia_tick): the
// runs count for keyTick, then the restarts due at this tick.
void Audio::tick()
{
    uint32_t t = amiga_ticks;
    tickEntry[t & (ENTRY_RING - 1)] = rt_irq0_runs;
    if (!running) return;
    for (uint16_t c = 0; c < FM_VOICES; ++c) {
        if (!onset[c].armed) continue;
        int32_t late = (int32_t)(t - onset[c].tick);
        if (late < 0) continue;
        start(c);
        if (late) ++amiga_audio_onsets_late; else ++amiga_audio_onsets;
    }
}

void Audio::verticalBlank()
{
    if (!running || !fresh) return;
    fresh = false;
    uint16_t restart = 0, outgoing = 0;
    bool audible = false;
    for (uint16_t c = 0; c < FM_VOICES; ++c) {
        if (onset[c].armed) {   // the tick starts it
            if (onset[c].v.loop && onset[c].v.volume) audible = true;
            continue;
        }
        const struct fm_voice& v = pending[c];
        if (!v.loop) {
            PAULA[c].vol = 0;   // silence: the loop plays on, unheard
            continue;
        }
        if (v.volume) audible = true;
        // A silent attack still starts its PCM and latches its repeat segment.
        if (v.restart) {
            restart |= DMAF_AUD0 << c;
            if (shownPeriod[c] > outgoing) outgoing = shownPeriod[c];
            PAULA[c].vol = 0;
            continue;
        }
        if (v.loop != shownLoop[c] || v.bytes != shownBytes[c]) {
            PAULA[c].lc = v.loop;   // latched at the running loop's end
            PAULA[c].len = v.bytes / 2;
        }
        PAULA[c].per = v.period;
        PAULA[c].vol = v.volume;
        shownLoop[c] = v.loop;
        shownBytes[c] = v.bytes;
        shownPeriod[c] = v.period;
    }
    ++amiga_audio_fields;
    if (audible) ++amiga_audio_audible;
    if (!restart) return;
    *dmaconPointer = restart;
    uint16_t lines = (2u * outgoing + 226) / 227 + 2;
    waitLines(lines < RESTART_LINES_MAX ? lines : RESTART_LINES_MAX);
    for (uint16_t c = 0; c < FM_VOICES; ++c) {
        if (!(restart & (DMAF_AUD0 << c))) continue;
        const struct fm_voice& v = pending[c];
        PAULA[c].lc = v.loop;
        PAULA[c].len = v.bytes / 2;
        PAULA[c].per = v.period;
        PAULA[c].vol = v.volume;
        shownLoop[c] = v.loop;
        shownBytes[c] = v.bytes;
        shownPeriod[c] = v.period;
        ++amiga_audio_restarts;
    }
    *dmaconPointer = DMAF_SETCLR | restart;
}

extern "C" void amiga_audio_service(void)
{
    Audio::service();
}

extern "C" void amiga_audio_tick(void)
{
    Audio::tick();
}
