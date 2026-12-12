/* Test Drive III's tick delay (disasm/symbols.csv tick_delay, 16D3:0000; annotations/hle.csv
 * tick_delay), native: the original reads the BIOS tick count's low word (INT 1Ah AH=00h) and
 * polls it until the ticks since then reach its argument (the word at SS:BP+6, signed; the
 * difference taken modulo 65536 and compared signed), every poll a runtime service that holds
 * the platform's tick, so three of four IRQ0 ticks on the title ran a tick late (open work, the
 * sound). Here the wait reads the count's word from guest RAM with nothing held: IRQ0 runs at
 * its own tick, and its handler's every-eighth chain to the BIOS advances the count as before.
 * It leaves what the original's range 16D35-16D5E leaves: BX the count at entry, CX the
 * argument, DX the ticks since (the count at entry when the argument is 0 or less), AL the
 * midnight flag, which every INT 1Ah read clears (AX is cleared at 16D60 after the range).
 * Off in the host image (port_tick_delay 0, a sync build: no tick arrives while it waits, so
 * the original's polls run). */
#include <stdint.h>
#include "runtime.h"

#define BIOS_TICKS 0x46c
#define BIOS_MIDNIGHT 0x470

/* Calls, and those whose ticks since were not the argument or one more when it ended (a
 * smoke's check: the wait ends at the first count at or past its target). */
volatile uint32_t port_tick_delay_calls, port_tick_delay_bad;

/* The count's low word, read once per call (an interrupt never splits one move.w). */
static uint16_t ticks(void)
{
    uint16_t v;
    __asm__ volatile("move.w %1,%0" : "=d"(v) : "m"(*(const volatile uint16_t *)(rt_guest - BIOS_TICKS - 1)));
    return v;
}

void port_tick_delay(void)
{
    int16_t n = (int16_t)rd16(lin(G_SS, (uint16_t)(rt_r.bp + 6)));
    /* A frame boundary: the game waits with what it drew finished (the crash's cracks and
     * message between its shake steps, the introduction's pictures), so the runtime presents it
     * now; after a drawn run's frame end (port_substep.c) its driver returns present nothing
     * for up to a second, which held the crash's drawing back until a shake step (open work 3b). */
    rt_video_frame();
    uint16_t start = ticks(), since = start;
    if (n > 0) {
#ifdef TD3_PLANT_DELAY      /* the delay's plant (tests/amiga_smoke.py): it ends at once */
        since = 0;
#else
        do {
            since = (uint16_t)(ticks() - start);
        } while ((int16_t)since < n);
#endif
        if ((int16_t)since < n || (int16_t)since > n + 1) {
            ++port_tick_delay_bad;
        }
    }
    ++port_tick_delay_calls;
    rt_r.ax = rd8(BIOS_MIDNIGHT);       /* AH cleared at 16D35, AL the flag */
    wr8(BIOS_MIDNIGHT, 0);
    rt_r.bx = start;
    rt_r.cx = (uint16_t)n;
    rt_r.dx = since;
}
