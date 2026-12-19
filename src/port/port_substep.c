/* Test Drive III's sub-stepped world (docs/design.md "Frame rate"): the driving loop runs
 * several times a pass. The fixed step takes a tenth of the original pass per run and draws
 * when caught up. The variable step takes f = the run's ticks (DGROUP:B6C2) / 29.
 *
 * Three kinds of state (annotations/substep-state.csv; tools/world_trace.py):
 * - scaled: the motion that is drawn takes f of its step, the remainders carried: the
 *   position (096F:0386), the target heading and the heading (096F:11EB/11F5, 127B/1285;
 *   the target's step computed for a whole pass, B6C2 read as 29 at 096F:112A) and the
 *   objects' positions (their steps at 0E0A:50BA), the pitch (DS:9445, its rate DS:9443 and the
 *   filter added at 096F:0763/0777) and the vertical speed (DS:1256, gravity at 096F:04EF and
 *   the road's push at 071E): carried from pass to pass, each pass's change taken f;
 * - once: the rest of what is carried from pass to pass (the speed, the engine, the objects'
 *   other state, counters) is put back at the loop's head unless the runs since the last
 *   whole pass have made up 29 ticks: it changes once a pass, as the original's;
 * - the rest the world writes is derived from these every run (the velocity, the camera, the
 *   objects' drawing data), so the frame shows the run's state.
 * TD3_SUBSTEP_FIXED is the Amiga default. TD3_SUBSTEP (make amiga-25) selects the variable
 * step. With neither set, port_substep is zero and the world runs at the original cadence. */
#include <stdint.h>
#include <string.h>
#include "runtime.h"
#include "port_substep.h"

#ifndef TD3_SYNC
void plat_td3_wait_for_display(void);
#endif
void gc_wipers(void);

#define PS_TICKS 29             /* PORT_FRAME_CAP_TICKS (port_entry.i): the original's pass */
/* The longest run whose time is owed, 1 s of the game's 145.65 ticks a second: a slow machine's
 * frame up to it is caught up in full (its world at true speed, few frames); a longer one is a
 * load or a wait in the loop, whose time is not owed (the drive with right held from pass 380
 * reaches a wait of 247-251 ticks at pass 166 of the run, MEASURED: owed, it came again every
 * step). The steps run without a drawing in a row are bounded by the same time, so a machine
 * whose world alone is slower than the game time still draws. */
#define PS_LONG 146

#if defined TD3_SUBSTEP_FIXED
uint8_t port_substep = 2;
#elif defined TD3_SUBSTEP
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
/* Set at each head for the frame cap (port_entry.i rt_hle_frame_cap): the ticks this run waits
 * for since its start (below the original's 5 the wait ends at it), and, with the fixed step,
 * whether the run leaves the drawing out (the frame_site hooks then skip their calls). */
uint8_t port_substep_cap = TD3_SUBSTEP_TICKS;
uint8_t port_substep_skip;
/* The frame_site hooks' copy of port_substep_skip (port_entry.i). The driving head sets it.
 * The frame copy and the drive exit both clear it before another scene uses the renderer. */
uint8_t port_substep_omit;
uint8_t port_substep_near = 1;    /* 0 (a harness's plant): 0E0A:5EFD every step */
uint8_t port_substep_surface = 1; /* 0 (a harness's plant): the slope left as the last drawn run's search found it */
uint8_t port_substep_raw_slope = 1; /* 0 (a harness's plant): infer the target from the limited correction */
uint8_t port_substep_road_active; /* inside the main driving loop's drawn call of 0E0A:76D4 */
uint8_t port_substep_alone = 1;  /* 0 (a harness's control): every fixed step drawn */
uint16_t port_substep_long = PS_LONG; /* PS_TICKS (a harness's plant): a frame of a pass or more not caught up */
uint8_t port_substep_restart = 1; /* 0 (a harness's plant): the restart's run put back as any step's */
uint8_t port_substep_level = 1;  /* 0 (a harness's plant): the drawn run's wait not held to the steps taken */
uint8_t port_substep_grade = 1;  /* 0 (a harness's plant): measure the rise over each step */
uint8_t port_substep_shake = 1;  /* 0 (a harness's plant): repeat the display start every step */
uint8_t port_substep_animation = 1; /* 0 (a harness's plant): use the renderer's frame clock */
uint8_t port_substep_wipers = 1; /* 0 (a harness's plant): advance the wipers on every draw */
uint8_t port_substep_wiper_hold; /* later fixed steps redraw the pose without sweeping */
uint8_t port_substep_wiper_undrawn; /* inside the guest wiper call on an undrawn step */
uint8_t port_substep_view = 1;   /* 0 (a harness's plant): draw whole-pass external poses */
uint8_t port_substep_cockpit = 1; /* 0 (a harness's plant): keep the dashboard's ordinary cadence on return */
uint8_t port_substep_replay_clock = 1; /* 0 (a harness's plant): read/write the ring every step */
uint8_t port_substep_view_active; /* in the driving loop's external scene update */
uint8_t port_substep_view_draw;   /* current scene has prepared an interpolated view */
uint8_t port_substep_view_mode;   /* 0: cockpit, 1: chase, 2: playing replay, 3: crash replay */
uint8_t port_substep_contact = 1; /* 0 (a harness's plant): take material changes mid-pass */
uint8_t port_substep_steering = 1; /* 0 (a harness's plant): scale the gap to the target again */
uint8_t port_substep_radar = 1; /* 0 (a harness's plant): use the last draw's depth */
uint8_t port_substep_car_clock; /* 0: guest cadence, 1: first fixed step, 2: later fixed step */
uint8_t port_substep_object_clock; /* same phases, independent of the car animation */
uint8_t port_substep_object_borrowed;
uint16_t port_substep_scaled = 0xFFFF; /* bit n clear (a harness's plant): hook n not taken f */
uint32_t port_substep_frames;    /* drawn runs ended */
#ifndef TD3_SYNC
uint8_t port_substep_frame_pending;
#endif

static uint8_t once_saved[PS_ONCE_BYTES];
static uint8_t started;
static int32_t acc;             /* ticks of the runs since the last whole pass */
/* The fixed step (port_substep 2, open work 2f): each run a tenth of a pass. */
#define PS_STEPS 10
#define PS_OBJECT_SLOTS 160u
static int32_t debt;            /* tenths of a tick of game time not yet stepped */
static uint16_t last_now, frame_t0;
static uint8_t restarted;         /* the restart after a crash (078C:0879) ran in this run */
static uint8_t steps;           /* steps since the last whole pass */
static uint16_t undrawn;        /* steps run without a drawing in a row */
static int32_t slope_target;    /* the pitch the last drawn run's surface search aimed at */
static int32_t slope_pass;      /* the slope for this pass, taken at its first step */
static uint8_t slope_known;
static uint8_t slope_sampled;    /* the last road draw supplied its target before the clamp */
static uint8_t grade_height_saved; /* CE5A is the height before the first physics update of this pass */
static uint8_t shake_after_start, shake_saved;
static uint8_t drive_update;   /* inside the main driving loop's call of 0E0A:75EB */
static uint8_t pass_object_positions[3 * PS_OBJECT_SLOTS * 2];
static uint16_t live_object_position[3];
static uint16_t route_object;
static uint8_t pass_material, draw_material;
static uint8_t contact_valid, contact_borrowed;
/* Use the original pass's intended turn to decide grip. The target in guest
 * RAM still advances a tenth a step for the steering, physics and drawing. */
static int16_t pass_heading_gap;
static uint8_t steering_sample; /* 0: no target, 1: gap saved, 2: skid decision saved */
static uint8_t pass_skid;
static uint8_t dashed, dash_owed; /* the dashboard ran in this run; owed by a long run */
static uint8_t cockpit_pending; /* the cockpit has been reloaded and needs a complete draw */
static int8_t dash_run = -1;    /* this run draws the dashboard and the wheel (dash_now) */
static int32_t rem_pos[3], rem_target, rem_heading, rem_pitch, rem_filter, rem_fall, rem_spring;
/* The objects' remainders by slot (BX >> 1) % 160: port_entry.i's fast path for hook 7 (the
 * fixed step's most frequent, about 30 a step) works on them as part() does here. */
int16_t port_rem_obj[PS_OBJECT_SLOTS][3];

/* Guest linear L of n bytes: a pointer to its big-endian image (guest RAM is reversed). */
static uint8_t *at(uint32_t lin, uint32_t n) { return rt_guest - (lin + n - 1); }
static uint16_t guest_word(uint32_t lin) { const uint8_t *p = at(lin, 2); return (uint16_t)(p[0] << 8 | p[1]); }
static int32_t get16(uint32_t off) { return (int16_t)guest_word(PS_DGROUP + off); }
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

struct camera_controls {
    uint16_t pitch, height;
    uint8_t yaw, distance;
};

static struct camera_controls camera_previous, camera_current;
static uint16_t camera_yaw, camera_pitch, camera_height, camera_height_saved;
static int16_t camera_dx, camera_dz;

/* A replay record is decoded by the original before the camera and mesh
 * routines. The first slot is the player, followed by the objects actually
 * present in the record. Keep the positions at their original precision. */
static const uint16_t replay_anchor[] = {0x9CA9, 0x9F29, 0xA1A9};
static const uint16_t replay_fields[] = {0xA56F, 0xA6AF, 0xA7EF, 0xA92F, 0xAA6F};
static const uint16_t replay_masks[] = {0x7FFF, 0x3FFF, 0xFFFF};
struct replay_pose {
    uint32_t slots[PS_OBJECT_SLOTS / 32];
    uint16_t anchor[3];
    uint16_t objects[PS_OBJECT_SLOTS][5];
    uint8_t type[PS_OBJECT_SLOTS];
};

static struct replay_pose replay_poses[2];
static uint32_t replay_slots[PS_OBJECT_SLOTS / 32];
static uint16_t replay_cursor;
static uint8_t replay_index, replay_valid, replay_blending, replay_borrowed;

/* X and Z wrap at the course dimensions. The headings and pitch use their
 * shortest angular difference, including across the zero angle. */
static uint16_t blend(uint16_t from, uint16_t to, uint16_t mask, unsigned phase)
{
    int32_t delta = (to - from) & mask;
    if (delta > (mask >> 1))
        delta -= (int32_t)mask + 1;
    return (uint16_t)((from + delta * (int32_t)phase / PS_STEPS) & mask);
}

/* The mesh pitch byte is a signed shift count (0E0A:7582), with zero
 * meaning level. The magnitude of the slope decreases as the count grows. */
static int32_t mesh_slope(int8_t pitch)
{
    unsigned shift = pitch < 0 ? -pitch : pitch;
    if (!shift || shift > 16)
        return 0;
    int32_t slope = 65536L >> shift;
    return pitch < 0 ? -slope : slope;
}

static uint8_t blend_mesh_pitch(int8_t from, int8_t to, unsigned phase)
{
    if (!phase || from == to)
        return (uint8_t)from;
    int32_t start = mesh_slope(from);
    int32_t slope = start + (mesh_slope(to) - start) * (int32_t)phase / PS_STEPS;
    int32_t magnitude = slope < 0 ? -slope : slope;
    if (!magnitude)
        return 0;
    int32_t level = 32768;
    int pitch = 1;
    while (magnitude < level - (level >> 2)) {
        level >>= 1;
        ++pitch;
    }
    return (uint8_t)(slope < 0 ? -pitch : pitch);
}

/* The original orbit uses the high byte of the quarter-wave table and
 * rounds the offset before converting to projection coordinates. At close
 * range that rounding makes the viewpoint wander from side to side. Use
 * the same table at its full precision and round only the final offset. */
static int32_t orbit_offset(uint16_t yaw, uint16_t distance)
{
    unsigned angle = yaw & 0x7FFF;
    if (angle > 0x4000)
        angle = 0x8000 - angle;
    const uint32_t table = ((load_segment + 0x0E0A) << 4) + 0x0EF1;
    unsigned index = (angle >> 8) * 4;
    uint32_t wave = guest_word(table + index);
    unsigned fraction = angle & 0xFF;
    if (fraction)
        wave += ((guest_word(table + index + 4) - wave) * fraction) >> 8;
    /* The guest doubles the table product in 6E9B and again in 6D91,
     * then multiplies by four when converting to projection units. */
    int32_t offset = (wave * distance + (1u << 19)) >> 20;
    return yaw & 0x8000 ? offset : -offset;
}

static void read_replay_pose(void)
{
    replay_index ^= 1;
    struct replay_pose *pose = &replay_poses[replay_index];
    for (unsigned i = 0; i < 3; i++)
        pose->anchor[i] = (uint16_t)get16(replay_anchor[i]);
    for (unsigned i = 0; i < PS_OBJECT_SLOTS / 32; i++)
        pose->slots[i] = replay_slots[i];
    pose->slots[0] |= 1;         /* the player is in the record header */
    for (unsigned slot = 0; slot < PS_OBJECT_SLOTS; slot++) {
        if (!(pose->slots[slot / 32] & (1u << (slot % 32))))
            continue;
        pose->type[slot] = *at(PS_DGROUP + 0xA42F + 2 * slot, 1) & 0x3F;
        for (unsigned i = 0; i < 5; i++)
            pose->objects[slot][i] = (uint16_t)get16(replay_fields[i] + 2 * slot);
    }
    replay_blending = replay_valid;
    replay_valid = 1;
}

static void apply_replay_pose(unsigned phase)
{
    const struct replay_pose *current = &replay_poses[replay_index];
    const struct replay_pose *previous = &replay_poses[replay_index ^ 1];
    for (unsigned i = 0; i < 3; i++)
        put16(replay_anchor[i], phase == PS_STEPS ? current->anchor[i] :
              blend(previous->anchor[i], current->anchor[i], replay_masks[i], phase));
    for (unsigned slot = 0; slot < PS_OBJECT_SLOTS; slot++) {
        if (!((current->slots[slot / 32] & previous->slots[slot / 32]) & (1u << (slot % 32))) ||
            current->type[slot] != previous->type[slot])
            continue;
        for (unsigned i = 0; i < 5; i++) {
            uint16_t to = current->objects[slot][i];
            if (phase != PS_STEPS) {
                uint16_t from = previous->objects[slot][i];
                if (i < 3)
                    to = blend(from, to, replay_masks[i], phase);
                else if (i == 3)
                    to = (uint16_t)((to & 0xFF) | (blend(from >> 8, to >> 8, 0xFF, phase) << 8));
                else
                    to = (uint16_t)((to & 0xFF) |
                         (blend_mesh_pitch((int8_t)(from >> 8), (int8_t)(to >> 8), phase) << 8));
            }
            put16(replay_fields[i] + 2 * slot, to);
        }
    }
}

static void prepare_view(void)
{
    uint8_t mode = *at(PS_DGROUP + 0x9441, 1) ? 1 + *at(PS_DGROUP + 0x9468, 1) : 0;
    if (!mode) {
        /* Replay can clear the view mode inside the scene update. The
         * cockpit and its backing graphics are loaded at the next head. */
        if (port_substep_cockpit) {
            port_substep_omit = port_substep_skip = 1;
#ifndef TD3_SYNC
            port_substep_frame_pending = 0;
#endif
        }
        return;
    }
    if (!port_substep_view)
        return;
    if (mode != port_substep_view_mode || steps == 0) {
        struct camera_controls live = {
            (uint16_t)get16(0x945B), (uint16_t)get16(0x945D),
            *at(PS_DGROUP + 0x9461, 1), *at(PS_DGROUP + 0x9462, 1)
        };
        camera_previous = mode == port_substep_view_mode ? camera_current : live;
        camera_current = live;
    }
    if (mode != port_substep_view_mode)
        replay_valid = replay_blending = 0;
    port_substep_view_mode = mode;
    if (mode == 2 && steps == PS_STEPS - 1) {
        if (replay_cursor != (uint16_t)get16(0x16D0))
            read_replay_pose();
        else
            replay_blending = 0; /* paused or waiting at the end of the replay */
    }
    if (port_substep_omit)
        return;

    /* The camera origin and projection both use this draw's orbit. The
     * control values are still live for the guest's following logic. */
    camera_height_saved = (uint16_t)get16(0x945D);
    camera_yaw = blend(camera_previous.yaw << 8, camera_current.yaw << 8, 0xFFFF, steps);
    /* The zoom has a range of 16 to 248, with no wrap between the limits. */
    int32_t zoom = (int32_t)camera_current.distance - camera_previous.distance;
    uint16_t distance = (uint16_t)((camera_previous.distance << 8) + zoom * 256 * steps / PS_STEPS);
    camera_dx = (int16_t)orbit_offset(camera_yaw, distance);
    camera_dz = (int16_t)orbit_offset(camera_yaw + 0x4000, distance);
    camera_pitch = blend(camera_previous.pitch, camera_current.pitch, 0xFFFF, steps);
    camera_height = blend(camera_previous.height, camera_current.height, 0xFFFF, steps);
    put16(0x945D, camera_height);
    port_substep_view_draw = 1;
    if (mode == 2 && replay_blending) {
        /* The record is read on the step that commits a pass. */
        unsigned phase = (steps + 1) % PS_STEPS;
        apply_replay_pose(phase);
        replay_borrowed = 1;
    }
}

/* 0E0A:6666: the guest has projected the wheel centre and looked up the
 * cosine of its angle to the camera. Its close-up parabolic rasteriser
 * truncates the curvature to a word in angular units per scanline squared.
 * Draw an ellipse from the same inputs, rounding only the pixel edges. */
static int draw_close_player_wheel(void)
{
    int diameter = (uint16_t)get16(0xBA75);
    if (rt_r.si || diameter < 24 || !port_substep_view || !*at(PS_DGROUP + 0x9441, 1))
        return 0;

    uint16_t pen = (uint16_t)get16(0xBA65);
    uint32_t buffer = (uint32_t)(uint16_t)get16(0x9086) << 4;
    int bottom = (uint16_t)get16(0xBA45);
    /* 0E0A:24F3 builds 96 row offsets for the main viewport. */
    if ((pen >> 8) != (pen & 0xFF) || buffer <= smc_hi ||
        buffer + 0x10000 > 0xA0000 || bottom > 96 || diameter > 512)
        return 0;

    int centre_x = get16(0x4A38 + rt_r.bx);
    int centre_y = get16(0xBA50) + diameter / 2;
    int radius_squared = diameter * diameter;
    int x = diameter;
    for (int y = 1; y < diameter; y += 2) {
        int extent = radius_squared - y * y;
        while (x * x > extent)
            --x;
        /* x is twice the vertical radius at this row. Convert to
         * horizontal angle units (32 per pixel), scaled by the cosine. */
        int half_width = (x * (uint32_t)rt_r.bp + 2048) >> 12;
        int left = (centre_x - half_width + 16) >> 5;
        int right = (centre_x + half_width + 16) >> 5;
        if (left < 0)
            left = 0;
        if (right > 320)
            right = 320;
        if (left >= right)
            continue;
        int rows[] = {centre_y - (y + 1) / 2, centre_y + y / 2};
        for (unsigned i = 0; i < 2; i++) {
            if (rows[i] >= 0 && rows[i] < bottom) {
                uint32_t row = buffer + (uint16_t)get16(0xB887 + 2 * rows[i]);
                memset(at(row + left, right - left), (uint8_t)pen, right - left);
            }
        }
    }
    return 1;
}

/* This run's ticks, 1..29. */
static int32_t ticks(void)
{
    int32_t t = *at(PS_DGROUP + 0xB6C2, 1);
    return t < 1 ? 1 : t > PS_TICKS ? PS_TICKS : t;
}

/* f of v, its remainder carried in *rem (in 29ths, or tenths with the fixed step). */
static int32_t part(int32_t v, int32_t *rem)
{
    int32_t den = port_substep == 2 ? PS_STEPS : PS_TICKS;
    int32_t num = v * (port_substep == 2 ? 1 : ticks()) + *rem;
    int32_t q = num / den;
    *rem = num - q * den;
    return q;
}

static uint32_t point_delta(uint32_t point, uint32_t camera)
{
    int32_t delta = (int16_t)(get16(point) - get16(camera));
    return (uint32_t)(delta < 0 ? -delta : delta);
}

/* The distance that 0E0A:384B would write at DS:6338+point. The radar only
 * needs this one point. Use the same angle and depth tables as the projection. */
static uint16_t radar_depth(uint32_t point)
{
    uint32_t major = point_delta(0x3138 + point, 0x9457);
    uint32_t minor = point_delta(0x3DB8 + point, 0x9459);
    if (major < minor) {
        uint32_t x = major;
        major = minor;
        minor = x;
    }
    uint32_t angle = major == minor ? 0x1FF : ((minor << 16) / major) >> 7;
    uint32_t cs = (load_segment + 0x0E0A) << 4;
    uint32_t angle_word = guest_word(cs + 0x11F5 + 2 * angle);
    uint32_t divisor = guest_word(cs + 0x0FF5 + (angle_word >> 4));
    if (divisor <= major)
        rt_stop("radar depth divide", major, divisor);
    return (uint16_t)(((major << 16) / divisor) + point_delta(0x24B8 + point, 0x9454));
}

/* Find the once-a-pass spans in the current guest RAM. Single words and longs use one
 * move on the 68020. Larger spans use the platform's bulk copy. */
static uint8_t *once_at[PS_ONCE_COUNT];
static const uint8_t *once_base;

static void once_find(void)
{
    if (once_base == rt_guest)
        return;
    for (uint32_t k = 0; k < PS_ONCE_COUNT; k++)
        once_at[k] = at(ps_once[k].lin, ps_once[k].n);
    once_base = rt_guest;
}

static inline void span_copy(uint8_t *d, const uint8_t *s, uint16_t n)
{
    switch (n) {
    case 1:
        *d = *s;
        break;
    case 2:
        __asm__ volatile("move.w %1,%0" : "=m"(*(rt_u16 *)d) : "m"(*(const rt_u16 *)s));
        break;
    case 4:
        __asm__ volatile("move.l %1,%0" : "=m"(*(rt_u32 *)d) : "m"(*(const rt_u32 *)s));
        break;
    default:
        __builtin_memcpy(d, s, n);
    }
}

static void save_once(void)
{
    uint8_t *d = once_saved;
    once_find();
    for (uint32_t k = 0; k < PS_ONCE_COUNT; k++) {
        span_copy(d, once_at[k], ps_once[k].n);
        d += ps_once[k].n;
    }
}

static void put_back_once(void)
{
    const uint8_t *s = once_saved;
    once_find();
    for (uint32_t k = 0; k < PS_ONCE_COUNT; k++) {
        span_copy(once_at[k], s, ps_once[k].n);
        s += ps_once[k].n;
    }
}

/* The loop's head: the last run's once-a-pass changes kept when the runs since the last
 * whole pass make up 29 ticks (or the last run was long: a load, a restart), put back
 * otherwise; then this run's starting values saved. */
static void head_fixed(void);
static void head(void)
{
    dash_run = -1;
    if (port_substep == 2) {
        head_fixed();
        return;
    }
    if (!started) {
        started = 1;
        acc = 0;
    } else {
        int32_t t = *at(PS_DGROUP + 0xB6C2, 1);
        acc += t;
        if (restarted && port_substep_restart)
            acc = 0;            /* the restart's run: its resets kept */
        else if (t >= PS_TICKS || acc >= PS_TICKS)
            acc = t >= PS_TICKS ? 0 : acc - PS_TICKS;
        else
            put_back_once();
    }
    restarted = 0;
    save_once();
}

/* The slope under the car (BC91, the pitch's rate on the ground, 096F:0565-057C): the
 * background's surface search (0E0A:64E0-64FE, in the drawing) sets it to the pitch the road
 * asks for less the pitch DS:9445, at most 24 either way, once a drawn run; the world adds its
 * part every step. Left as found, a run of steps without a drawing kept adding the drawn run's
 * difference, past the road's pitch, and the next drawn run took it back (the owner's drive on
 * a1200-fast, 2026-12-10: the nose up in some frames, more the longer a frame). So the drawn
 * run's aim is kept before the clamp at 64E5 and the difference taken again from the pitch at
 * the first step of each pass, as in the original search. Every step takes its part of that
 * difference. A draw that did not calculate the aim keeps the existing BC91-based behavior. */
static int32_t clamp24(int32_t d)
{
    return d > 24 ? 24 : d < -24 ? -24 : d;
}

static void slope_step(void)
{
    uint8_t sampled = slope_sampled;
    slope_sampled = 0;
    if (!port_substep_surface || !port_substep_alone)
        return;
    int32_t pitch = get16(0x9445);
    if (!port_substep_skip) {   /* the last run drew: its search set BC91 */
        if (!sampled)
            slope_target = get16(0xBC91) + pitch;
        if (!slope_known)
            slope_pass = get16(0xBC91);
        slope_known = 1;
    }
    if (!slope_known)
        return;
    if (steps == 0)             /* this run starts a pass */
        slope_pass = clamp24(slope_target - pitch);
    put16(0xBC91, slope_pass);
}

/* The guest has copied the road and finished the dashboard. Publish before its
 * clock wait, which can otherwise keep a completed frame out of the VBL. The
 * next head also covers a drawn step that returned by another path. The sync
 * host has no Amiga handoff and keeps the loop head as its capture boundary. */
#ifdef TD3_SYNC
static inline
#endif
void port_substep_finish_frame(void)
{
#ifndef TD3_SYNC
    port_substep_frame_pending = 0;
#endif
#ifndef TD3_PLANT_FRAME_END
#ifndef TD3_SYNC
    if (rt_present_due)
        plat_td3_wait_for_display();
#endif
    rt_video_frame();
#endif
    ++port_substep_frames;
}

/* The fixed step's head: the game time since the last head (DGROUP:00A0, its ticks) owed in
 * tenths of a tick, this run's step of 2.9 ticks taken from it; the once-a-pass changes kept
 * every tenth step, or after a run of PS_LONG ticks or more (a load, the message box's
 * wait on the BIOS ticks: put back, its trigger came again every run), whose time is not owed;
 * the run of the restart after a crash (078C:0879, hook substep_restart) begins a pass, its
 * resets kept (it follows the pause's run, an ordinary step: put back, the car went on at its
 * speed before the crash); the run leaves the drawing out while another step is still owed after it
 * (at most PS_LONG behind, and at most PS_LONG's steps undrawn in a row), and the
 * drawn run waits for the frame's ticks since its first step to reach port_substep_ticks (the
 * floor; 0 draws as soon as the last frame is done) and, ahead of the game time, until its step
 * is owed. */
static void head_fixed(void)
{
    uint16_t now = (uint16_t)get16(0x00A0);
    int cockpit_return = port_substep_cockpit && *at(PS_DGROUP + 0xEA24, 1) &&
                         !*at(PS_DGROUP + 0x9441, 1);
    if (cockpit_return)
        cockpit_pending = 1;
#ifdef TD3_SYNC
    if (started && !port_substep_skip)
#else
    if (port_substep_frame_pending)
#endif
        port_substep_finish_frame();
    if (!started) {
        started = 1;
        debt = 0;
        steps = 0;
        undrawn = 0;
        frame_t0 = now;
    } else {
        uint16_t dt = (uint16_t)(now - last_now);
        if (dt >= port_substep_long) {   /* a long run (a load, the message box's wait): a whole */
            port_substep_view_mode = 0;
            steps = 0;          /* pass, as the original's, its time not owed */
            debt = PS_TICKS;
            if (!dashed)
                dash_owed = 1;  /* its dashboard comes in this run */
        } else {
            debt += (int32_t)dt * PS_STEPS;
            if (restarted && port_substep_restart) {
                port_substep_view_mode = 0;
                steps = 0;      /* the restart's run: a pass begins, its resets kept */
            } else if (++steps >= PS_STEPS)
                steps = 0;
            else {
                put_back_once();
                if (steps == 1 && shake_saved)
                    *at(PS_DGROUP + 0x9432, 1) = shake_after_start;
            }
        }
        if (!port_substep_skip)
            frame_t0 = now;     /* the last run drew: this one starts a frame */
    }
    last_now = now;
    restarted = 0;
    port_substep_wiper_hold = port_substep_wipers && steps != 0;
    if (steps == 0) {
        grade_height_saved = 0;
        shake_saved = 0;
        contact_valid = 0;
        steering_sample = 0;
    }
    slope_step();
    debt -= PS_TICKS;
    if (debt > PS_LONG * PS_STEPS)
        debt = PS_LONG * PS_STEPS;
    if (debt < -PS_TICKS * PS_STEPS)
        debt = -PS_TICKS * PS_STEPS;
    port_substep_skip = port_substep_alone && debt >= PS_TICKS && undrawn < PS_LONG * PS_STEPS / PS_TICKS;
    if (cockpit_pending) {
        port_substep_skip = 0;
        dash_owed = 1;
    }
    undrawn = port_substep_skip ? undrawn + 1 : 0;
    port_substep_omit = port_substep_skip;
#ifndef TD3_SYNC
    port_substep_frame_pending = !port_substep_skip;
#endif
    dashed = 0;
    if (port_substep_skip) {
        port_substep_cap = 0;
    } else {
        uint16_t spent = (uint16_t)(now - frame_t0);
        int32_t cap = spent >= port_substep_ticks ? 0 : port_substep_ticks - spent;
        /* the world never ahead of the game time: past what is owed (debt below 0, a frame
         * shorter than its steps' 2.9 ticks), the run also waits until it is owed */
        if (port_substep_level && debt < 0 && (-debt + PS_STEPS - 1) / PS_STEPS > cap)
            cap = (-debt + PS_STEPS - 1) / PS_STEPS;
        port_substep_cap = (uint8_t)cap;
    }
    save_once();
}

/* Whether this run completes a whole pass, its once-a-pass changes kept at the next head:
 * with the fixed step the tenth step since the last whole pass (or the run after a long one
 * whose own came too early to know it); else when its ticks (B6C2,
 * written at 078C:0090 after the head) make up the pass. The dashboard's calls (078C:10B0,
 * 15BC, 16AC, 193A: the gauges' and the shifter's steps a call, the trip's distance |DS:124A|
 * a call at 078C:1964) draw straight to the screen and are left out of the other runs, as the
 * original draws them once a pass. The key's poll (0000:0F58, the key the keyboard's handler
 * left in DS:9111) and its dispatch (0E0A:0092: the shift, B68A-B68B, the race's start B6BB)
 * likewise: a key taken in a run whose changes are put back was lost (the race never started),
 * so it waits for the run that keeps them, as the original takes a key once a pass. The
 * steering wheel's drawing (078C:12F8, after each of the pass's three input calls: the wheel's
 * image and its mark drawn straight to the screen at the wheel's position DS:E2EA against the
 * position they keep, E567) runs with the dashboard: E2EA is put back at the other steps, so
 * the mark went there and back every step. */
static int whole_pass(void)
{
    if (port_substep == 2)
        return steps == PS_STEPS - 1;
    int32_t t = *at(PS_DGROUP + 0xB6C2, 1);
    return t >= PS_TICKS || acc + t >= PS_TICKS;
}

/* Whether this run makes the dashboard's and the wheel's drawing, decided at the first of
 * them in the run (B6C2 is written after the head) and kept for the rest. */
static int dash_now(void)
{
    if (port_substep == 2 && port_substep_cockpit && *at(PS_DGROUP + 0xEA24, 1))
        return 0;               /* the cockpit backing graphics are still out of view */
    if (dash_run < 0) {
        dash_run = whole_pass() || (port_substep == 2 && dash_owed);
        if (dash_run) {
            cockpit_pending = 0;
            dash_owed = 0, dashed = 1;
        }
    }
    return dash_run;
}

/* d7 at the hook: which (port_entry.i). Nonzero skips the guest instruction(s). */
int port_substep_hook(uint32_t id)
{
    if (!port_substep || (id < 16 && !(port_substep_scaled >> id & 1)))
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
    case 4: {                   /* 096F:11F5 sub [1248],ax */
        int32_t target = get16(0x1248);
        int32_t turn = (int16_t)rt_r.ax;
        if (drive_update && port_substep_steering && !steering_sample) {
            pass_heading_gap = (int16_t)(target + (id == 3 ? turn : -turn) - get16(0x1246));
            steering_sample = 1;
        }
        int32_t step = part(turn, &rem_target);
        put16(0x1248, target + (id == 3 ? step : -step));
        return 1;
    }
    case 5:                     /* 096F:127B sub [1246],ax */
    case 6: {                   /* 096F:1285 add [1246],ax */
        if (drive_update && port_substep_steering && steering_sample == 2 && !pass_skid) {
            put16(0x1246, get16(0x1248));
            rem_heading = 0;
        } else {
            int32_t step = part((int16_t)rt_r.ax, &rem_heading);
            put16(0x1246, get16(0x1246) + (id == 6 ? step : -step));
        }
        return 1;
    }
    case 7: {                   /* 0E0A:50BA: the object's steps DX, CX, AX taken f */
        uint32_t s = (rt_r.bx >> 1) % 160;
        int32_t r;
        r = port_rem_obj[s][0]; rt_r.dx = (uint16_t)part((int16_t)rt_r.dx, &r); port_rem_obj[s][0] = (int16_t)r;
        r = port_rem_obj[s][1]; rt_r.cx = (uint16_t)part((int16_t)rt_r.cx, &r); port_rem_obj[s][1] = (int16_t)r;
        r = port_rem_obj[s][2]; rt_r.ax = (uint16_t)part((int16_t)rt_r.ax, &r); port_rem_obj[s][2] = (int16_t)r;
        return 0;
    }
    case 8:                     /* 096F:0763 add ax,[9443]: the pitch plus f of its rate */
        rt_r.ax = (uint16_t)(rt_r.ax + part(get16(0x9443), &rem_pitch));
        return 1;
    case 9:                     /* 096F:0777 add [bp-2],ax: f of the filter, then runs */
        rt_r.ax = (uint16_t)part((int16_t)rt_r.ax, &rem_filter);
        return 0;
    case 10:                    /* 096F:04EF sub [1256],ax; sbb [1258],dx: f of gravity */
    case 11: {                  /* 096F:071E add [1256],ax; adc [1258],dx: f of the push */
        int32_t v = (int32_t)((uint32_t)rt_r.dx << 16 | rt_r.ax);
        v = part(v, id == 10 ? &rem_fall : &rem_spring);
        rt_r.ax = (uint16_t)v;
        rt_r.dx = (uint16_t)((uint32_t)v >> 16);
        return 0;
    }
    case 12:                    /* 078C:0267-0277, the dashboard's four calls: once a pass */
        return !dash_now();
    case 13:                    /* 078C:0452-045E, the key's poll and dispatch: once a pass */
        return !whole_pass();
    case 14:                    /* 078C:04BA-04BB, the wheel's drawing: with the dashboard */
        return !dash_now();
    case 15:                    /* 0E0A:76C9, the scenery's tables for the drawing: with it */
        return port_substep == 2 && port_substep_omit;
    case 16:                    /* 0E0A:33E8, the check near the car: once a pass */
        return port_substep == 2 && port_substep_near && !whole_pass();
    case 17:                    /* 078C:0879, the restart after a crash: its run kept */
        restarted = 1;
        return 0;
    case 18:                    /* 096F:01C0–01C3, the height before the pass's rise */
        if (drive_update && port_substep_grade) {
            int saved = grade_height_saved;
            grade_height_saved = 1;
            return saved;
        }
        return 0;
    case 19:                    /* 0E0A:75FE, step the shake at the start of a whole pass */
        return drive_update && port_substep_shake && steps != 0;
    case 20:                    /* 0E0A:7603, keep that decrement while restoring once-per-pass state */
        if (drive_update && port_substep_shake && steps == 0) {
            shake_after_start = *at(PS_DGROUP + 0x9432, 1);
            shake_saved = 1;
        }
        return 0;
    case 21:                    /* 078C:023A, the main driving loop's world update */
        drive_update = port_substep == 2;
        port_substep_view_active = drive_update && *at(PS_DGROUP + 0x9441, 1);
        if (!port_substep_view_active)
            port_substep_view_mode = 0;
        if (drive_update)
            port_substep_object_clock = steps == 0 ? 1 : 2;
        if (drive_update && port_substep_animation)
            port_substep_car_clock = steps == 0 ? 1 : 2;
        return 0;
    case 22:                    /* 078C:023F, leave shared scene code with its guest cadence */
        if (replay_borrowed) {
            apply_replay_pose(PS_STEPS);
            replay_borrowed = 0;
        }
        port_substep_view_active = port_substep_view_draw = 0;
        drive_update = 0;
        port_substep_object_clock = 0;
        port_substep_car_clock = 0;
        return 0;
    case 23:                    /* 0E0A:7625, physics reads one material for the whole pass */
        if (drive_update && port_substep_contact) {
            uint8_t *material = at(PS_DGROUP + 0xBA4F, 1);
            if (!contact_valid) {
                pass_material = *material;
                contact_valid = 1;
            } else if (*material != pass_material) {
                draw_material = *material;
                *material = pass_material;
                contact_borrowed = 1;
            }
        }
        return 0;
    case 24:                    /* 0E0A:762A, restore material and advance the replay ring */
        if (contact_borrowed) {
            *at(PS_DGROUP + 0xBA4F, 1) = draw_material;
            contact_borrowed = 0;
        }
        if (!drive_update)
            return 0;
        if (port_substep_replay_clock && !whole_pass())
            return 1;
        if (port_substep_view_active && port_substep_view) {
            replay_cursor = (uint16_t)get16(0x16D0);
            for (unsigned i = 0; i < PS_OBJECT_SLOTS / 32; i++)
                replay_slots[i] = 0;
        }
        return 0;
    case 25:                    /* 096F:11F9, the target as read by the grip calculation */
        if (drive_update && port_substep_steering && steering_sample) {
            rt_r.ax = (uint16_t)(get16(0x1246) + pass_heading_gap);
            return 1;
        }
        return 0;
    case 26:                    /* 096F:125F, keep the pass's original grip decision */
        if (drive_update && port_substep_steering && steering_sample) {
            uint8_t *skid = at(PS_DGROUP + 0x129D, 1);
            if (steering_sample == 1) {
                pass_skid = *skid;
                steering_sample = 2;
            } else {
                *skid = pass_skid;
            }
        }
        return 0;
    case 27:                    /* 0E0A:5FC4, the radar's read of the projected distance */
        if (drive_update && port_substep_omit && port_substep_radar &&
            rt_r.si < 2u * (uint16_t)get16(0xBA8E)) {
            rt_r.ax = radar_depth(rt_r.si);
            return 1;
        }
        return 0;
    case 28:                    /* 0E0A:64E5, the road's desired pitch before limiting the difference */
        if (port_substep_road_active && port_substep_raw_slope) {
            slope_target = (int16_t)rt_r.cx;
            slope_sampled = 1;
        }
        return 0;
    case 29: {                  /* 0E0A:4F9A, before the objects advance */
        const uint8_t *positions = at(PS_DGROUP + 0xA56F, sizeof pass_object_positions);
        for (unsigned i = 0; i < sizeof pass_object_positions; i += 4)
            span_copy(pass_object_positions + i, positions + i, 4);
        return 0;
    }
    case 30:                    /* 0E0A:53E1, the route countdown has expired */
        /* The route calculation replays the pass's carried state. Use the
         * coordinates it started with until the calculation returns. */
        route_object = rt_r.bx;
        if (route_object >= PS_OBJECT_SLOTS * 2)
            return 0;
        for (unsigned axis = 0; axis < 3; axis++) {
            unsigned offset = axis * PS_OBJECT_SLOTS * 2 + route_object;
            const uint8_t *position = pass_object_positions + sizeof pass_object_positions - offset - 2;
            live_object_position[axis] = (uint16_t)get16(0xA56F + offset);
            put16(0xA56F + offset, position[0] << 8 | position[1]);
        }
        port_substep_object_borrowed = 1;
        return 0;
    case 31:                    /* 0E0A:5036, before integrating or drawing */
        for (unsigned axis = 0; axis < 3; axis++)
            put16(0xA56F + axis * PS_OBJECT_SLOTS * 2 + route_object, live_object_position[axis]);
        port_substep_object_borrowed = 0;
        return 0;
    case 32:                    /* 078C:0249, the first step of a pass without a road draw */
        /* The road reaches the wipers only in the cockpit and outside the
         * preview. Run the original sweep, including clearing the swept drops. */
        if (!*at(PS_DGROUP + 0x9441, 1) && !*at(PS_DGROUP + 0x9442, 1)) {
            port_substep_wiper_undrawn = 1;
            rt_call_guest(gc_wipers);
            port_substep_wiper_undrawn = 0;
        }
        return 1;              /* skip the road draw */
    case 33:                    /* 0E0A:762F, before the external camera's world position */
        prepare_view();
        return 0;
    case 34:                    /* 0E0A:7632, refine the projected origin and restore the height */
        put16(0x9457, get16(0x9CA9) * 4 + camera_dx);
        put16(0x9459, get16(0x9F29) * 4 + camera_dz);
        put16(0x945D, camera_height_saved);
        return 0;
    case 35:                    /* 0E0A:7672, use the displayed yaw, pitch and height */
        rt_r.ax = camera_yaw;
        rt_r.bx = camera_pitch;
        rt_r.cx = camera_height;
        rt_r.dx = (uint16_t)((rt_r.dx & 0xFF00) | *at(PS_DGROUP + 0x9463, 1));
        return 1;
    case 36: {                  /* 0AAD:1614, note an object actually present in the record */
        unsigned slot = rt_r.si / 2;
        if (slot < PS_OBJECT_SLOTS)
            replay_slots[slot / 32] |= 1u << (slot % 32);
        return 0;
    }
    case 37:                    /* 0E0A:6E03, before finding the camera's world cell */
        rt_r.cx = (uint16_t)(camera_dx >> 2);
        rt_r.dx = (uint16_t)(camera_dz >> 2);
        return 0;
    case 38:                    /* 0E0A:5217, keep the detailed mesh when it fits */
        /* CL and CH count its points and polygons. Respect the limits of
         * 0E0A:74C0 and 7386 when the scenery has nearly filled either list. */
        return (uint16_t)get16(0xBA8E) + (rt_r.cx & 0xFF) < 0x630 &&
               (uint16_t)get16(0xBA8C) + (rt_r.cx >> 8) <= 0x640;
    case 39:
        return draw_close_player_wheel();
    }
    return 0;
}
