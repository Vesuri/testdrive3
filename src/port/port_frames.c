/* Test Drive III's frame scheduler (open work 2c; docs/design.md "Frame rate"): frames drawn
 * between the driving loop's ticks, the drawing as generated code through guest calls.
 *
 * A tick is the original's driving pass, its drawing included. At each of the view's drawing
 * sites (annotations/guest-calls.csv; the hooks frame_site_* of annotations/hle.csv) the pass
 * records the guest registers, the state block and the inputs (render-inputs.csv), and at
 * its first site the view's carried state (its scratch but the dashboard's, the side
 * effects, the frame buffer). The pass's wait (the frame cap's hook) then draws frames
 * between the last two ticks at alpha = the ticks since the pass began / 29: the carried
 * state put back from the nearer tick, then the nearer tick's sites in order on their
 * registers, each with the inputs mixed (continuous regions word by word by the shorter
 * signed difference, the rest the nearer tick's); after a frame the inputs, the carried
 * state but the frame buffer, and the free stack are put back. The dashboard and the race
 * clock stay the ticks' (they draw into VRAM themselves). While frames are drawn the pass's
 * own frame copy is skipped, so the screen shows only frames, one tick behind the world.
 * The lists are tools/frame_tables.py's, the same as the host gate's (make frames). */
#include <stdint.h>
#include "runtime.h"
#include "port_frames.h"

#define PF_RECORDS 12           /* site visits a pass: 7 sites, two of them conditional */
#define PF_TICKS 29u            /* PORT_FRAME_CAP_TICKS (port_entry.i) */
#define PF_FIELD 3u             /* ticks a field takes, rounded up (145.65 Hz / 50) */

extern uint8_t port_frames, port_frames_waited;

struct pf_record {
    uint8_t id;
    struct rt_regs r;
    uint8_t state[RT_STATE_BYTES];
    uint8_t in[PF_INPUT_BYTES];         /* the regions in guest RAM's own (reversed) order */
};
struct pf_tick {
    uint8_t n;
    struct pf_record rec[PF_RECORDS];
    uint8_t carried[PF_CARRIED_BYTES];
};

static struct pf_tick ticks[2];
static uint8_t latest;                  /* ticks[latest] is tick k, the other tick k-1 */
static uint8_t have_prev;               /* both ticks recorded in consecutive passes */
static uint8_t drawn;                   /* frames drawn in this pass's wait */
static uint8_t skipping;                /* this pass's own frame copy skipped: frames shown */
static uint8_t started;                 /* the wait's first call this pass seen */
static uint16_t pass_t0;                /* DGROUP:00A0 at this pass's first site */
static uint32_t lead = 2;               /* the pass's ticks before its first site, the last pass */
static uint32_t cost;                   /* the ticks the last frame took (DGROUP:00A0) */
static uint8_t saved[PF_PUTBACK_BYTES];
uint32_t port_frames_count;             /* frames drawn since the start (diagnostics) */

static inline uint8_t *at(uint32_t lin, uint32_t n)
{
    return rt_guest - lin - n + 1;
}

static void copy(uint8_t *dst, const uint8_t *src, uint32_t n)
{
    while (n >= 4) {
        *(uint32_t *)(void *)dst = *(const uint32_t *)(const void *)src;
        dst += 4;
        src += 4;
        n -= 4;
    }
    while (n--) {
        *dst++ = *src++;
    }
}

/* The game's tick count, DGROUP:00A0 (IRQ0 raises it). */
static uint16_t game_ticks(void)
{
    const uint8_t *w = at(PF_DGROUP + 0xA0, 2);
    return (uint16_t)(w[0] << 8 | w[1]);
}

/* A site of the pass (id in guest-calls.csv's order): recorded; nonzero skips its call. */
uint32_t port_frame_site(uint32_t id)
{
    struct pf_tick *t;
    if (id == PF_SITE_FIRST) {
        have_prev = port_frames_waited && ticks[latest].n;
        port_frames_waited = 0;
        drawn = 0;
        skipping = 0;
        started = 0;
        pass_t0 = game_ticks();
        latest ^= 1;
        t = &ticks[latest];
        t->n = 0;
        uint8_t *p = t->carried;
        for (unsigned k = 0; k < PF_CARRIED; ++k) {
            copy(p, at(pf_carried[k].lin, pf_carried[k].n), pf_carried[k].n);
            p += pf_carried[k].n;
        }
    }
    t = &ticks[latest];
    if (t->n < PF_RECORDS) {
        struct pf_record *r = &t->rec[t->n++];
        r->id = (uint8_t)id;
        r->r = rt_r;
        copy(r->state, rt_guest + 1, RT_STATE_BYTES);
        uint8_t *p = r->in;
        for (unsigned k = 0; k < PF_INPUTS; ++k) {
            copy(p, at(pf_inputs[k].lin, pf_inputs[k].n), pf_inputs[k].n);
            p += pf_inputs[k].n;
        }
    } else {
        have_prev = 0;                  /* a pass unlike the measured ones: no frames */
    }
    if (id == PF_SITE_COPY) {
        /* Skipped only when a frame should fit in the wait, judged by this pass's ticks so
         * far (the wait follows the copy): else the tick's own frame is shown and the wait
         * draws none, so frames never lengthen the pass past the cap (the pass's ticks,
         * DGROUP:B6C2, steer the car). */
        uint32_t at = (uint16_t)(game_ticks() - pass_t0) + lead;
        skipping = have_prev && at + cost + PF_FIELD <= PF_TICKS;
        return skipping;
    }
    return 0;
}

/* The k-th visit of site id in tick t, or 0. */
static const struct pf_record *visit(const struct pf_tick *t, uint8_t id, unsigned k)
{
    for (unsigned j = 0; j < t->n; ++j) {
        if (t->rec[j].id == id && k-- == 0) {
            return &t->rec[j];
        }
    }
    return 0;
}

/* Region bytes a (tick k-1) and b (tick k), reversed guest order, mixed at alpha/256 into
 * guest RAM at dst: a guest word at offset i is the big-endian word at n - 2 - i. */
static void mix(uint8_t *dst, const uint8_t *a, const uint8_t *b, unsigned n, int cont,
                unsigned alpha)
{
    if (!cont) {
        copy(dst, alpha < 128 ? a : b, n);
        return;
    }
    for (unsigned i = 0; i + 1 < n; i += 2) {
        unsigned j = n - 2 - i;
        int x = a[j] << 8 | a[j + 1];
        int y = b[j] << 8 | b[j + 1];
        int d = (int16_t)(uint16_t)(y - x);
        int v = x + ((d * (int)alpha + 128) >> 8);  /* floor: arithmetic shift (gcc) */
        dst[j] = (uint8_t)(v >> 8);
        dst[j + 1] = (uint8_t)v;
    }
    if (n & 1)  /* an odd last guest byte, at index 0: the nearer tick's */
        dst[0] = (alpha < 128 ? a : b)[0];
}

static void frame(unsigned alpha)
{
    const struct pf_tick *A = &ticks[latest ^ 1], *B = &ticks[latest];
    const struct pf_tick *near = alpha < 128 ? A : B, *far = alpha < 128 ? B : A;
    struct rt_regs regs = rt_r;
    uint8_t state[RT_STATE_BYTES];
    copy(state, rt_guest + 1, RT_STATE_BYTES);
    uint8_t *p = saved;
    for (unsigned k = 0; k < PF_PUTBACK; ++k) {
        copy(p, at(pf_putback[k].lin, pf_putback[k].n), pf_putback[k].n);
        p += pf_putback[k].n;
    }
    p = (uint8_t *)near->carried;
    for (unsigned k = 0; k < PF_CARRIED; ++k) {
        copy(at(pf_carried[k].lin, pf_carried[k].n), p, pf_carried[k].n);
        p += pf_carried[k].n;
    }
    uint8_t seen[PF_SITES] = {0};
    for (unsigned j = 0; j < near->n; ++j) {
        const struct pf_record *r = &near->rec[j];
        const struct pf_record *o = visit(far, r->id, seen[r->id]++);
        const struct pf_record *a = near == A ? r : (o ? o : r);
        const struct pf_record *b = near == B ? r : (o ? o : r);
        unsigned off = 0;
        for (unsigned k = 0; k < PF_INPUTS; ++k) {
            unsigned n = pf_inputs[k].n;
            mix(at(pf_inputs[k].lin, n), a->in + off, b->in + off, n, pf_inputs[k].cont, alpha);
            off += n;
        }
        rt_r = r->r;
        copy(rt_guest + 1, r->state, RT_STATE_BYTES);
        rt_call_guest(pf_entry[r->id]);
    }
    p = saved;
    for (unsigned k = 0; k < PF_PUTBACK; ++k) {
        copy(at(pf_putback[k].lin, pf_putback[k].n), p, pf_putback[k].n);
        p += pf_putback[k].n;
    }
    rt_r = regs;
    copy(rt_guest + 1, state, RT_STATE_BYTES);
    *(volatile uint8_t *)&G_IRQ = G_IF && rt_irq_pending;
    ++drawn;
    ++port_frames_count;
}

static void timed_frame(unsigned alpha)
{
    uint16_t t0 = game_ticks();
    frame(alpha);
    rt_video_frame();                   /* finished: shown at the next vertical blank */
    cost = (uint16_t)(game_ticks() - t0) + 1u;
}

/* The pass's wait (rt_hle_frame_cap), ax the ticks since the pass began: while the pass's
 * own copy is skipped, a frame at alpha ax / 29 when one fits before the cap; at or above
 * the cap the pass's only frame, at alpha 1, if none fitted (the prediction missed). */
void port_frames_draw(uint32_t ax)
{
    if (!started) {
        uint16_t since = (uint16_t)(game_ticks() - pass_t0);
        started = 1;
        lead = ax > since ? ax - since : 0;
    }
    if (!skipping) {
        return;
    }
    if (ax + cost + PF_FIELD <= PF_TICKS) {
        /* finished a field before the cap: on the screen when the next pass begins */
        timed_frame(ax * 256u / PF_TICKS);
    } else if (!drawn && ax >= PF_TICKS) {
        timed_frame(256);
    }
}
