/* make td2-player (open work 4): the Test Drive II sample player (src/platform/amiga/td2_paula.c)
 * on the host, fed fields as the game makes them: the engine looping on OPL channel 5, then a
 * collision thud and a tyre screech started on channel 4 while it plays, then the siren taking
 * channel 5 and moving the engine to 4, then a crash with every other voice held. The engine
 * must hold voice 3 throughout, the others voices 2, 1 and 0 together with it, each of them at
 * full volume, left out of the music (FM_RESERVE) with the channels they replace muted; the
 * oldest one-shot gives way to a fourth effect. Prints TD2 PLAYER PASS or the first failure.
 * The samples are made up, with the lengths and rates of Test Drive II's files. */
#include <stdio.h>
#include <string.h>
#include "td2_paula.h"

uint8_t fm_ntsc = 0;

static int8_t chip[TD2_SOUNDS][20000];
static int8_t quiet[64];
static uint8_t id[9], starts[9], playing[9];
static struct fm_voice voice[4];
static int failed;

static void fail(int field, const char *what)
{
    if (!failed) printf("TD2 PLAYER FAIL field %d: %s\n", field, what);
    failed = 1;
}

static uint8_t field(int n, uint16_t *mask)
{
    uint8_t lent;
    memset(voice, 0, sizeof voice);
    *mask = td2_field(id, starts, playing, 300, voice, &lent);
    for (int v = 0; v < 4; ++v)
        if (lent & (1u << v)) {
            if (!(*mask & FM_RESERVE(v))) fail(n, "a sample's voice not left out of the music");
            if (voice[v].volume != 64) fail(n, "a sample not at full volume");
            if (!voice[v].loop) fail(n, "a sample's voice silent");
        }
    return lent;
}

static void begin(uint8_t ch, uint8_t effect)
{
    id[ch] = effect;
    ++starts[ch];
}

int main(void)
{
    static const struct { uint32_t bytes; uint16_t rate; } file[TD2_SOUNDS] = {
        {16090, 5326}, {5144, 5326}, {340, 9400}, {904, 10000}, {3354, 20000}, {24, 7202}, {1572, 7919}};
    uint16_t mask;
    uint8_t lent;
    int n = 0, most = 0;
    for (int k = 0; k < TD2_SOUNDS; ++k) {
        static uint8_t f[20006];
        f[0] = f[1] = 0; f[2] = (uint8_t)(file[k].bytes >> 8); f[3] = (uint8_t)file[k].bytes;
        f[4] = (uint8_t)(file[k].rate >> 8); f[5] = (uint8_t)file[k].rate;
        for (uint32_t i = 0; i < file[k].bytes; ++i) f[6 + i] = (uint8_t)(i * 7 + k);
        if (td2_load((uint8_t)k, f, file[k].bytes + 6, chip[k])) fail(0, "a sample not loaded");
    }
    if (!td2_ready(quiet)) fail(0, "the player not ready");
    field(n++, &mask);                      /* the counts as they stand */
    begin(5, 1); playing[5] = 1;            /* the engine on channel 5 */
    for (int i = 0; i < 5; ++i) {
        lent = field(n++, &mask);
        if (lent != 8 || !(mask & (1u << 5))) fail(n, "the engine not on voice 3 with channel 5 muted");
        if (voice[3].period != 2398600u / (9u * 300u)) fail(n, "the engine's period not Test Drive II's at 2,700 RPM (DS:1298 300)");
    }
    begin(4, 0x13); playing[4] = 0x13;      /* a collision thud on channel 4 */
    lent = field(n++, &mask);
    if ((lent & 8) == 0 || (lent & 7) == 0 || !(mask & (1u << 4))) fail(n, "the thud not with the engine");
    playing[4] = 0;                         /* a short effect ends within a pass */
    begin(4, 0x0F); playing[4] = 0x0F;      /* a tyre screech on channel 4 */
    lent = field(n++, &mask);
    if (lent != 0xE) fail(n, "the engine, the thud and the screech not on three voices");
    begin(5, 0x14); playing[5] = 0x14; playing[4] = 1;   /* the siren takes 5, the engine moves to 4 */
    for (int i = 0; i < 3; ++i) {
        lent = field(n++, &mask);
        if (!(lent & 8)) fail(n, "the engine lost to the siren");
        if (!(mask & (1u << 4)) || !(mask & (1u << 5))) fail(n, "the engine's or the siren's channel not muted");
        int c = 0;
        for (int v = 0; v < 4; ++v) c += (lent >> v) & 1;
        if (c > most) most = c;
    }
    if (most < 4) fail(n, "four samples never at once");
    playing[3] = 0x0F;                      /* the screech held, and a second one on channel 6 */
    begin(6, 0x10); playing[6] = 0x10;
    for (int i = 0; i < 8; ++i) field(n++, &mask);        /* the thud long over */
    begin(7, 2); playing[7] = 2; playing[4] = 0;          /* the crash, the engine stopped */
    lent = field(n++, &mask);
    if (lent & 8) fail(n, "the engine played with no channel playing it");
    if ((lent & 7) != 7) fail(n, "three voices not held by the crash and two loops");
    int crash = 0, siren = 0;
    for (int v = 0; v < 3; ++v) {
        crash |= voice[v].loop == chip[TD2_CRASH];
        siren |= voice[v].loop == chip[TD2_SIREN];
    }
    if (!crash) fail(n, "the crash not given a voice, the oldest not giving way");
    if (!siren) fail(n, "the siren, newer than the screech, gave way");
    memset(playing, 0, sizeof playing);
    for (int i = 0; i < 2000 && lent; ++i) lent = field(n++, &mask);
    if (lent) fail(n, "a sample never ended");
    if (!failed) printf("TD2 PLAYER PASS %d fields, %u starts, four samples at once\n", n, (unsigned)td2_starts);
    return failed;
}
