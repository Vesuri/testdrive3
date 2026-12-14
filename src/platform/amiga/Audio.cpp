/* Adapted from Ultima Underworld src/platform/amiga/Audio.cpp at be7b027 (manifest/references.tsv). */
#include <proto/exec.h>
#include <proto/dos.h>
#include <exec/memory.h>
#include <dos/dos.h>
#include <hardware/dmabits.h>
extern "C" {
#include "runtime.h"
#include "fm_paula.h"
#include "paula_out.h"
#include "amiga_platform.h"
#include "td2_paula.h"
#include "port_substep.h"     // PS_DGROUP, TD3.EXE's DGROUP (generated from the model)
#ifdef TD3_DRUM_KIT
#include "td3_drums.h"      // generated in the build from the reference's OPL traces (never committed)
#endif
}
#include "Audio.h"
#include "AmigaHardware.h"

// The shared Paula backend (src/runtime/audio/paula_out.c, PORT.md) plays the re-hoster's
// commands: every command a fixed delay of fields after the field that made it, a key-on's
// restart at its tick plus delay + 1.5 fields, so starts, envelopes and key-offs keep one
// latency. The game's only sound device is the AdLib (design "Sound"): only the TD2 option lends
// voices, to the Test Drive II samples (td2_paula.c). Delay 1 (50 ms), the owner's (2026-12-11; design "Sound"): each start queued a field
// ahead, so a field task that runs long still decides it in time (a1200-fast at delay 0: 227 of
// 524 restarts late, at 1: 48 of 469; a1200-030 0 at both). Steps off, performance first (the
// owner, 2026-12-11, through AmigaXDev).
#define POOL_BYTES (FM_POOL_BYTES)
#ifndef TD3_PO_DELAY        // -DTD3_PO_DELAY=0: a field less latency, for the measurement
#define TD3_PO_DELAY 1
#endif
#define PO_DELAY TD3_PO_DELAY
#ifndef TD3_PO_STEPS        // -DTD3_PO_STEPS=1: steps on, for the CPU measurement only
#define TD3_PO_STEPS 0
#endif
#define PO_STEPS TD3_PO_STEPS
#ifdef TD3_DRUM_KIT
#define DRUM_BYTES (td3_drums_BYTES)
#else
#define DRUM_BYTES 0
#endif
#define AUDIO_DMA (DMAF_AUD0 | DMAF_AUD1 | DMAF_AUD2 | DMAF_AUD3)
#define CHIP_BYTES (POOL_BYTES + PO_SILENCE_BYTES + DRUM_BYTES)

static int8_t* pool = 0;
static bool running = false;

// The Test Drive II sample player (open work 4, td2_paula.c): with the TD2 option the named
// effects play the Amiga Test Drive II samples, each its own Chip block.
static int8_t* td2Chip[TD2_SOUNDS];
static uint32_t td2ChipBytes[TD2_SOUNDS];
static bool td2 = false;
extern "C" {
extern volatile uint8_t port_sfx_id[9], port_sfx_starts[9];     // port_entry.i sfx_start
volatile uint32_t amiga_audio_td2_starts = 0;  // samples started (td2_starts), the smoke's TD2 check
volatile uint32_t amiga_audio_td2_fields = 0;  // fields with a voice lent to a sample
volatile uint32_t amiga_audio_td2_engine = 0;  // fields with the engine's sample on voice 3
volatile uint32_t amiga_audio_td2_both = 0;    // fields with the engine's sample and another together
volatile uint32_t amiga_audio_td2_music = 0;   // fields with a music voice audible, the FM halved
volatile uint32_t amiga_audio_td2_loud = 0;    // fields with a music voice above half volume (none expected)
}

extern "C" {
volatile uint32_t amiga_audio_restarts = 0;   // channel restarts (po_stats.restarts)
volatile uint32_t amiga_audio_fields = 0;     // fields the field task made (the smoke's sound check)
volatile uint32_t amiga_audio_audible = 0;    // of those, with a voice given a loop at a volume above 0
volatile uint32_t amiga_audio_onsets = 0;     // key-on restarts started on their time (po_stats.timed)
volatile uint32_t amiga_audio_onsets_late = 0;    // whose time had passed (po_stats.late)
volatile uint32_t amiga_audio_untimed = 0;    // with no tick kept: at the vertical blank (po_stats.untimed)
volatile uint32_t amiga_audio_drum_misses = 0;    // strikes not in the kit (fm_drum_misses)
volatile uint32_t amiga_audio_drum_renders = 0;   // of those, rendered at the strike (fm_drum_renders)
volatile uint32_t amiga_audio_service_lines = 0;  // raster lines in the field task's audio, in all
volatile uint32_t amiga_audio_service_max = 0;    // and the most in one field
}

// paula_out's two platform calls: a DMACON write and a busy wait in raster lines.
extern "C" void plat_paula_dma(uint16_t bits)
{
    *dmaconPointer = bits;
}

extern "C" void plat_paula_wait(uint16_t lines)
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

// The beam's line, VPOSR's V8 with VHPOSR's line (0-312 PAL).
static uint16_t beamLine()
{
    return (uint16_t)((*(volatile uint32_t*)vposrPointer >> 8) & 511);
}

// The beam's time in lines since the takeover (a field's count read on both sides of the line).
static uint32_t beamTime()
{
    for (;;) {
        uint32_t f = amiga_frames;
        uint16_t line = beamLine();
        if (f == amiga_frames) return f * 313 + line;
    }
}

static void counters()
{
    amiga_audio_restarts = po_stats.restarts;
    amiga_audio_onsets = po_stats.timed;
    amiga_audio_onsets_late = po_stats.late;
    amiga_audio_untimed = po_stats.untimed;
    amiga_audio_drum_misses = fm_drum_misses;
    amiga_audio_drum_renders = fm_drum_renders;
}

#ifdef TD3_TEMPO_PROBE
// Measurement only (tmp/work/title.gdb): each tick's run count, owed count and beam time; at
// each key-on, the time each count maps it to (paula_out key_time's rule: the newest tick whose
// count is below the stamp), and whether the ticks between consecutive key-ons by that time
// equal the stamps' difference (a mismatch: a note off its beat by the stamping).
#define TP_RING 64
static uint32_t tp_runs[TP_RING], tp_owed[TP_RING], tp_time[TP_RING], tp_ticks;
extern "C" {
volatile uint32_t td3_tp_keyons, td3_tp_differ, td3_tp_miss_runs, td3_tp_miss_owed, td3_tp_pairs;
}
static uint32_t tp_map(const uint32_t* count, uint32_t stamp, uint32_t* t)
{
    for (uint32_t k = 1; k < TP_RING && k <= tp_ticks; ++k) {
        uint32_t i = (tp_ticks - k) % TP_RING;
        if ((int32_t)(stamp - count[i]) > 0) { *t = tp_time[i]; return 1; }
    }
    return 0;
}
static void tp_keyons(const uint32_t* at)
{
    static uint32_t prev[FM_SOURCES], last_s, last_r, last_o;
    static bool have;
    for (uint16_t k = 0; k < FM_SOURCES; ++k) {
        uint32_t s = at[k], tr, to;
        if (s == prev[k]) continue;
        prev[k] = s;
        if (!tp_map(tp_runs, s, &tr) || !tp_map(tp_owed, s, &to)) continue;
        ++td3_tp_keyons;
        if (tr != to) ++td3_tp_differ;
        if (have && s != last_s) {
            uint32_t den = 15650u * rt_pit_divisor / 1000u;     // lines a tick x 1193 (PIT clock / 1000)
            int32_t ds = (int32_t)(s - last_s);
            int32_t nr = (int32_t)(((int32_t)(tr - last_r) * 1193 + (int32_t)den / 2) / (int32_t)den);
            int32_t no = (int32_t)(((int32_t)(to - last_o) * 1193 + (int32_t)den / 2) / (int32_t)den);
            ++td3_tp_pairs;
            if (nr != ds) ++td3_tp_miss_runs;
            if (no != ds) ++td3_tp_miss_owed;
        }
        have = true; last_s = s; last_r = tr; last_o = to;
    }
}
#endif

#ifdef TD3_PLANT_OPL_DELAY     // the OPL delays' plant (tests/amiga_smoke.py): the hooks decline
extern "C" volatile uint8_t port_opl_delay_short;
#endif
bool Audio::begin()
{
#ifdef TD3_PLANT_OPL_DELAY
    port_opl_delay_short = 0;
#endif
    pool = (int8_t*)AllocMem(CHIP_BYTES, MEMF_CHIP | MEMF_CLEAR);
    if (!pool) return false;
    po_init((volatile struct po_channel*)aud0ptrPointer, pool + POOL_BYTES, PO_DELAY, PO_STEPS);
    fm_init(pool, POOL_BYTES);
#if defined TD3_DRUM_KIT && !defined TD3_PLANT_NO_KIT   // the drums' plant (tests/amiga_smoke.py): no kit
    fm_drum_kit(td3_drums, td3_drums_COUNT, pool + POOL_BYTES + PO_SILENCE_BYTES, DRUM_BYTES);
#endif
    return true;
}

void Audio::end()
{
    if (pool) FreeMem(pool, CHIP_BYTES);
    pool = 0;
    for (uint16_t k = 0; k < TD2_SOUNDS; ++k) {
        if (td2Chip[k]) FreeMem(td2Chip[k], td2ChipBytes[k]);
        td2Chip[k] = 0;
    }
    td2 = false;
}

void Audio::takeOver()
{
    if (!pool) return;
    Disable();
    po_start();
    running = true;
    Enable();
}

void Audio::handBack()
{
    Disable();
    running = false;
    po_stop();
    Enable();
}

void Audio::service()
{
    if (!running) return;
    uint32_t began = beamTime();
    // The OPL state between two ticks' writes: the field task runs at
    // interrupt level, the tick (the game's IRQ0, which drives its sound
    // driver) masked for the copy.
    typedef uint32_t __attribute__((may_alias)) Long;
    static uint8_t opl[256] __attribute__((aligned(4)));
    static uint8_t keyon[FM_KEYS];
    static uint32_t keyon_at[FM_SOURCES];
    Disable();
    for (uint16_t k = 0; k < 256; k += 4) *(Long*)(opl + k) = *(const Long*)(rt_opl + k);
    for (uint16_t k = 0; k < FM_KEYS; ++k) keyon[k] = rt_opl_keyon[k];
    for (uint16_t k = 0; k < FM_SOURCES; ++k) keyon_at[k] = rt_opl_keyon_at[k];
    Enable();
#ifdef TD3_TEMPO_PROBE
    tp_keyons(keyon_at);
#endif
#ifdef TD3_PLANT_FIELD_ONSETS   // the note timing's plant (tests/amiga_smoke.py): no key-on's tick kept
    for (uint16_t k = 0; k < FM_SOURCES; ++k) keyon_at[k] = 0xffffffffu;
#endif
    struct fm_voice v[FM_VOICES];
    struct fm_voice t[FM_VOICES];
    uint8_t lent = 0;
    uint16_t mask = 0;
    if (td2 && rt_guest) {
        // The effects started and playing by channel, and the engine speed: the hook's
        // counts and the driver's DS:CAA9 and the game's DS:1298 (guest RAM reversed).
        uint8_t id[9], starts[9], playing[9];
        Disable();
        for (uint16_t k = 0; k < 9; ++k) {
            id[k] = port_sfx_id[k];
            starts[k] = port_sfx_starts[k];
            playing[k] = *(rt_guest - (PS_DGROUP + 0xCAA9 + k));
        }
        uint16_t engine = (uint16_t)(*(rt_guest - (PS_DGROUP + 0x1298)) | *(rt_guest - (PS_DGROUP + 0x1299)) << 8);
        Enable();
#ifdef TD3_PLANT_TD2_SILENT     // the TD2 check's plant (tests/amiga_smoke.py): no effect seen
        for (uint16_t k = 0; k < 9; ++k) id[k] = 0xff, playing[k] = 0;
#endif
        mask = td2_field(id, starts, playing, engine, t, &lent);
        amiga_audio_td2_starts = td2_starts;
        if (lent) ++amiga_audio_td2_fields;
        if (lent & 8) ++amiga_audio_td2_engine;
        if ((lent & 8) && (lent & 7)) ++amiga_audio_td2_both;
    }
#ifdef TD3_PLANT_SILENT     // the sound check's plant (tests/amiga_smoke.py): every OPL channel muted
    fm_field(opl, keyon, 0x1ff, v);
#else
    fm_field(opl, keyon, mask, v);
#endif
    if (td2) {
        // With the samples the FM plays 6 dB lower, the music under the effects at full volume
        // (the owner, 2026-12-15: the engine was hard to hear; X-Wing and Wing Commander 2 halve
        // theirs at build time, FM_LEVEL_SHIFT, here only with TD2, so the AdLib choice keeps
        // the full range). Rounded up: a voice at 1 stays audible.
        bool music = false, loud = false;
        for (uint16_t k = 0; k < FM_VOICES; ++k) {
            if (lent & (1u << k)) continue;
#ifndef TD3_PLANT_TD2_FM_FULL   // the TD2 check's plant (tests/amiga_smoke.py): the FM at full volume
            v[k].volume = (uint8_t)((v[k].volume + 1) >> 1);
            for (uint16_t s = 0; s < v[k].steps; ++s) v[k].step[s].volume = (uint8_t)((v[k].step[s].volume + 1) >> 1);
#endif
            if (v[k].loop && v[k].volume) music = true;
            if (v[k].volume > 32) loud = true;
            for (uint16_t s = 0; s < v[k].steps; ++s) if (v[k].step[s].volume > 32) loud = true;
        }
        if (music) ++amiga_audio_td2_music;
        if (loud) ++amiga_audio_td2_loud;
    }
    for (uint16_t k = 0; k < FM_VOICES; ++k) {
        if (lent & (1u << k)) v[k] = t[k];     // a sample's voice: the next vertical blank, no delay
    }
    bool audible = false;
    for (uint16_t c = 0; c < FM_VOICES; ++c) {
        if (v[c].loop && v[c].volume) audible = true;
    }
    Disable();
    po_field(v, lent, keyon, keyon_at);
    ++amiga_audio_fields;
    if (audible) ++amiga_audio_audible;
    counters();
    Enable();
    int32_t spent = (int32_t)(beamTime() - began);
    if (spent < 0) return;      // a vertical blank counted late against the line read: not measured
    amiga_audio_service_lines += (uint32_t)spent;
    if ((uint32_t)spent > amiga_audio_service_max) amiga_audio_service_max = (uint32_t)spent;
}

// Each CIA tick's entry, before the game's IRQ0 runs (amiga_platform.c cia_tick): the tick's
// time for the key-ons it delivers, and the restarts and steps due. The count is the deliveries
// owed (run, and posted and not yet taken: AmigaXDev 24e7d5e), so a tick posted while a service
// holds it (the delay at 16D30 polling INT 1Ah) and run at the next keeps its own time.
void Audio::tick()
{
    if (!running) return;
#ifdef TD3_TEMPO_PROBE
    tp_runs[tp_ticks % TP_RING] = rt_irq0_runs;
    tp_owed[tp_ticks % TP_RING] = rt_irq0_owed();
    {   // at the tick's level the vertical blank may not have counted the field yet
        uint32_t t = beamTime();
        if ((*(volatile uint16_t*)0xdff01e & 0x0020) && (t % 313) < 156) t += 313;
        tp_time[tp_ticks % TP_RING] = t;
    }
    ++tp_ticks;
#endif
#ifdef TD3_PLANT_TICK_RUNS      // the owed count's plant (measurement): the deliveries run, as before
    po_tick(rt_irq0_runs, beamLine());
#else
    po_tick(rt_irq0_owed(), beamLine());    // a delivery posted at tick N and run later: N's time
#endif
}

// The vertical blank (Td3.cpp; at its level, the tick held off for the backend).
void Audio::verticalBlank()
{
    if (!running) return;
    Disable();
    po_vblank();
    counters();
    Enable();
}

extern "C" void amiga_audio_service(void)
{
    Audio::service();
}

extern "C" void amiga_audio_tick(void)
{
    Audio::tick();
}

// The TD2 option's samples (amiga_platform.c reads the files before the takeover): sample k's
// file into its own Chip block; 0 if it is not a Test Drive II sample or Chip runs out.
extern "C" int amiga_audio_td2_sample(uint8_t k, const uint8_t* file, uint32_t size)
{
    uint32_t bytes = td2_bytes(file, size);
    if (k >= TD2_SOUNDS || !bytes || !pool) return 0;
    td2Chip[k] = (int8_t*)AllocMem(bytes, MEMF_CHIP);
    if (!td2Chip[k]) return 0;
    td2ChipBytes[k] = bytes;
    return td2_load(k, file, size, td2Chip[k]) == 0;
}

// After every sample: the player on if all of them loaded.
extern "C" int amiga_audio_td2_ready(void)
{
    td2 = pool && td2_ready(pool + POOL_BYTES);
    return td2;
}
