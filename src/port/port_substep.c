/* Test Drive III's sub-stepped world (open work 2e; docs/design.md "Frame rate"): the driving
 * loop run several times a pass, each run advancing the world by a fraction f of the
 * original's pass, f = the ticks the run took (DGROUP:B6C2) / 29, so frames come 25 times a
 * second where the machine draws them that fast and the world keeps the original's speed.
 *
 * Three kinds of state (annotations/substep-state.csv; tools/world_trace.py):
 * - scaled: the motion that is drawn takes f of its step, the remainders carried: the
 *   position (096F:0386), the target heading and the heading (096F:11EB/11F5, 127B/1285;
 *   the target's step computed for a whole pass, B6C2 read as 29 at 096F:112A) and the
 *   objects' positions (their steps at 0E0A:50BA);
 * - once: the rest of what is carried from pass to pass (the speed, the engine, the objects'
 *   other state, counters) is put back at the loop's head unless the runs since the last
 *   whole pass have made up 29 ticks: it changes once a pass, as the original's;
 * - the rest the world writes is derived from these every run (the velocity, the camera, the
 *   objects' drawing data), so the frame shows the run's state.
 * The race clock counts each run's own ticks. Off (every hook returns EQ, nothing touched)
 * unless port_substep is set: the build with TD3_SUBSTEP (make amiga-25) sets it. */
#include <stdint.h>
#include "runtime.h"
#include "port_substep.h"

#define PS_TICKS 29             /* PORT_FRAME_CAP_TICKS (port_entry.i): the original's pass */

#ifdef TD3_SUBSTEP
uint8_t port_substep = 1;
#else
uint8_t port_substep = 0;
#endif
/* The frame cap's wait in ticks with port_substep (port_entry.i rt_hle_frame_cap): a run
 * shorter than this waits for it, so runs come at most 145.65 / ticks a second. */
#ifndef TD3_SUBSTEP_TICKS
#define TD3_SUBSTEP_TICKS 6
#endif
uint8_t port_substep_ticks = TD3_SUBSTEP_TICKS;
extern uint8_t port_frames;

static uint8_t once_saved[PS_ONCE_BYTES];
static uint8_t started;
static int32_t acc;             /* ticks of the runs since the last whole pass */
static int32_t rem_pos[3], rem_target, rem_heading;
static int16_t rem_obj[160][3];

/* Guest linear L of n bytes: a pointer to its big-endian image (guest RAM is reversed). */
static uint8_t *at(uint32_t lin, uint32_t n) { return rt_guest - (lin + n - 1); }
static int32_t get16(uint32_t off) { const uint8_t *p = at(PS_DGROUP + off, 2); return (int16_t)(p[0] << 8 | p[1]); }
static void put16(uint32_t off, int32_t v) { uint8_t *p = at(PS_DGROUP + off, 2); p[0] = (uint8_t)(v >> 8); p[1] = (uint8_t)v; }
static int32_t get32(uint32_t off)
{
    const uint8_t *p = at(PS_DGROUP + off, 4);
    return (int32_t)((uint32_t)p[0] << 24 | (uint32_t)p[1] << 16 | (uint32_t)p[2] << 8 | p[3]);
}
static void put32(uint32_t off, int32_t v)
{
    uint8_t *p = at(PS_DGROUP + off, 4);
    p[0] = (uint8_t)(v >> 24); p[1] = (uint8_t)(v >> 16); p[2] = (uint8_t)(v >> 8); p[3] = (uint8_t)v;
}

/* This run's ticks, 1..29. */
static int32_t ticks(void)
{
    int32_t t = *at(PS_DGROUP + 0xB6C2, 1);
    return t < 1 ? 1 : t > PS_TICKS ? PS_TICKS : t;
}

/* f of v, its remainder carried in *rem (in 29ths). */
static int32_t part(int32_t v, int32_t *rem)
{
    int32_t num = v * ticks() + *rem;
    int32_t q = num / PS_TICKS;
    *rem = num - q * PS_TICKS;
    return q;
}

static void save_once(void)
{
    uint8_t *d = once_saved;
    for (uint32_t k = 0; k < PS_ONCE_COUNT; k++) {
        const uint8_t *s = at(ps_once[k].lin, ps_once[k].n);
        for (uint16_t j = 0; j < ps_once[k].n; j++)
            *d++ = s[j];
    }
}

static void put_back_once(void)
{
    const uint8_t *s = once_saved;
    for (uint32_t k = 0; k < PS_ONCE_COUNT; k++) {
        uint8_t *d = at(ps_once[k].lin, ps_once[k].n);
        for (uint16_t j = 0; j < ps_once[k].n; j++)
            d[j] = *s++;
    }
}

/* The loop's head: the last run's once-a-pass changes kept when the runs since the last
 * whole pass make up 29 ticks (or the last run was long: a load, a restart), put back
 * otherwise; then this run's starting values saved. */
static void head(void)
{
    if (!started) {
        started = 1;
        port_frames = 0;        /* frames come from the runs, not between them */
        acc = 0;
    } else {
        int32_t t = *at(PS_DGROUP + 0xB6C2, 1);
        acc += t;
        if (t >= PS_TICKS || acc >= PS_TICKS)
            acc = t >= PS_TICKS ? 0 : acc - PS_TICKS;
        else
            put_back_once();
    }
    save_once();
}

/* d7 at the hook: which (port_entry.i). Nonzero skips the guest instruction(s). */
int port_substep_hook(uint32_t id)
{
    if (!port_substep)
        return 0;
    switch (id) {
    case 0:                     /* T_0794A, the loop's head: runs as in the original */
        head();
        return 0;
    case 1: {                   /* 096F:0386 add [bx+125A],ax; adc [bx+125C],dx */
        uint32_t i = (rt_r.bx >> 2) & 3;
        int32_t v = (int32_t)((uint32_t)rt_r.dx << 16 | rt_r.ax);
        if (i > 2)
            return 0;
        put32(0x125A + 4 * i, get32(0x125A + 4 * i) + part(v, &rem_pos[i]));
        return 1;
    }
    case 2:                     /* 096F:112A mov al,[B6C2]: the target's step for a whole pass */
        rt_r.ax = (uint16_t)((rt_r.ax & 0xFF00) | PS_TICKS);
        return 1;
    case 3:                     /* 096F:11EB add [1248],ax */
        put16(0x1248, get16(0x1248) + part((int16_t)rt_r.ax, &rem_target));
        return 1;
    case 4:                     /* 096F:11F5 sub [1248],ax */
        put16(0x1248, get16(0x1248) - part((int16_t)rt_r.ax, &rem_target));
        return 1;
    case 5:                     /* 096F:127B sub [1246],ax */
        put16(0x1246, get16(0x1246) - part((int16_t)rt_r.ax, &rem_heading));
        return 1;
    case 6:                     /* 096F:1285 add [1246],ax */
        put16(0x1246, get16(0x1246) + part((int16_t)rt_r.ax, &rem_heading));
        return 1;
    case 7: {                   /* 0E0A:50BA: the object's steps DX, CX, AX taken f */
        uint32_t s = (rt_r.bx >> 1) % 160;
        int32_t r;
        r = rem_obj[s][0]; rt_r.dx = (uint16_t)part((int16_t)rt_r.dx, &r); rem_obj[s][0] = (int16_t)r;
        r = rem_obj[s][1]; rt_r.cx = (uint16_t)part((int16_t)rt_r.cx, &r); rem_obj[s][1] = (int16_t)r;
        r = rem_obj[s][2]; rt_r.ax = (uint16_t)part((int16_t)rt_r.ax, &r); rem_obj[s][2] = (int16_t)r;
        return 0;
    }
    }
    return 0;
}
