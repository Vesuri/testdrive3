#!/usr/bin/env python3
"""The sub-stepped world against the original (open work 2e): make substep-check.

The host image (build/host/td3.elf) driven to the driving loop's head T_0794A#--start as
tools/substep_probe.py drives it, twice: the original (port_substep 0) and the sub-stepped
world (port_substep set there, src/port/port_substep.c), each run on for --ticks of the game's
own ticks (DGROUP:00A0). The host's slow drawing makes a run 13-23 ticks, so the sub-stepped
world takes 1.3-2 runs a pass here; the check is that it keeps the original's course and
pace over the same time:

- the pass counter DGROUP:BCED (once a pass) within 1 of the original's;
- the race clock (B6C0 minutes, B6BF seconds, B6BC fifths) within 1 s;
- the position's x and z within three passes of the original's travel (the original's mean
  change a pass over the run; make substep-probe measured 1 to 2 passes of drift with the
  steering held);
- the heading within two passes of the original's mean turn a pass, plus 64.

--mode fixed runs the fixed step instead (port_substep 2, open work 2f: each run a tenth of a
pass, the drawing left out while steps are owed), the same checks, and reports the drawn runs.
--contact checks that steering sees the first material of the pass and subsequent
scene calls see the latest drawn material. --plant contact disables the restore
of the first material for steering.
--radar checks the projected distance and radar signal against the full guest
projection at the same pose. --plant radar reuses the last drawn distance.
--slope-target checks the original road pitch target across undrawn passes after
a capped correction. --plant slope-target reconstructs the target from the cap.
--skid crosses the original's grip threshold within a pass and checks that the fixed
step enters the skid and keeps its turn limiter. --plant steering uses the smaller
sub-step target for the skid decision again.
--floor sets its frame's least ticks (port_substep_ticks, the host image's 6 unless set): 0 draws as soon as the
last frame is done, and with --tick large (a fast machine's short runs, shorter than a step's 2.9
ticks) the drawn run must still wait until its step is owed; --plant level leaves that wait out
(port_substep_level 0), so the world runs ahead of the game time: it must fail.
--slow runs the world, from the same start, on a slower machine (fewer host instructions a
tick, frames longer than a pass) against the original at --tick: the fixed step must still keep
the original's pace, catching up a slow frame's whole time (port_substep_long, 1 s); --plant long
sets that back to a pass (29 ticks), so a slow frame's time past a pass is lost: it must fail.

--climb also checks the pitch's range over the climb against the original's (by 1) and its
travel (the sum of its changes) over the frames against the original's over its passes (+ 2);
with --slow the world runs on a slower machine (frames of many steps); --plant slope leaves the slope under
the car as the last drawn run's search found it (port_substep_surface 0), so the steps between
frames keep adding the drawn run's difference past the road's pitch: it must fail (2026-12-10,
the owner's drive on a1200-fast: the nose up in some frames).
--climb checks the pitch instead, over the climb from pass 1008 of the straight route (the
pitch DS:9445 0 to 9 at pass 1014, 15 at 1046, MEASURED): the original's largest change of the
pitch in a pass bounds its change between any two drawn runs (a frame) of the sub-stepped world,
and between any two steps (a tenth of a pass) of the fixed one, whose frames on the host can span
more than a pass (reported). --plant pitch leaves the pitch's and the vertical speed's hooks untaken
(port_substep_scaled), so each run adds a whole pass's change: it must fail (2026-12-09, the
owner's drive: the pitch flipping every frame).

On the ordinary fixed-step climb the closing speed must also be within three of the
original's largest per-pass speed changes. --plant grade restores the per-step starting
height, which loses most of the rise used to compute drag.

Every run also checks the trip (the odometer, 078C:193A, in the dashboard's calls, which the
original makes once a pass): its distance within three passes of the original's. --plant dash
leaves the dashboard hook untaken (port_substep_scaled bit 12), so the dashboard runs every run
and the trip gains a whole pass's distance each time: it must fail (2026-12-09, the owner's
drive: the odometer about ten times too fast).

--preview leaves the race (the keys given end with Esc and Y) and checks the main select
screen's car preview: the 3D drawing's frame sites it reaches outside the driving loop are never
left out (port_substep_omit, cleared by the frame copy and the drive exit); --plant omit leaves it set
as the loop is left: it must fail.

--game-over compares the preview car's body before and after a race ends in a crash.
It makes the first crash the last life and seeds an undrawn step at the game-over
branch. --plant drive-exit preserves that draw suppression on entry to the preview.

--start-race runs from the drive's first heads, the car standing, through the start and the
shifts (start_race()), the fixed step against the original; --plant keys takes the key every run.
The gear is DS:B68B (0E0A:0110 steps it). The check also takes the speed (DS:124A, a dword): its
top within three passes of the original's largest gain a pass; --plant speed gives the speed's
once-a-pass span its old 2 bytes, so its high word gains the low word's carry every step: it
must fail (2026-12-09, the owner's third drive: the speed 50 to 100 MPH in a frame). The steering
wheel's mark as the screen has it (078C:12F8 keeps its position in DS:E567) is reported, its
travel against the original's: not a check, as drawing the wheel every step (the hook untaken)
travels as the original's with the keys (MEASURED), so nothing here would catch it.
--crash holds the accelerator from --start into a crash, answers its pause with Enter and checks
the car after the restart: the original's stands, and the fixed step's must (crash());
--plant restart puts the restart's run back as any step's, so the speed and the gear saved before
it come back: it must fail.
--shake arms the driving loop's four-pass shake from the same checkpoint in the original
and fixed-step runs. It compares countdown values, display starts and tick spacing.
--plant shake lets each sub-step call the shake as before.
--animation compares the driving car animations at whole-pass boundaries with a changing
draw schedule. --plant animation returns the counters to the draw clock.
--wipers checks the cockpit sweep and blade geometry with drawn and undrawn steps.
--plant wipers reverts to advancing the blade on every draw.
--objects compares traffic and train positions at matched race times.
--plant object-x leaves the last train car's x coordinate out of the pass snapshot.
--plant clock takes the race clock out of the once-a-pass table in the image
(src/port/port_substep.c's ps_once, the span at B6BC: its length zeroed), so it is counted every
run: the check must fail.
"""
from __future__ import annotations

import argparse
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tools'))
import substep_probe as S  # noqa: E402
import uc as U  # noqa: E402

DGROUP = S.DGROUP


def clock(m):
    return m.get(0xB6C0, 1) * 60 + m.get(0xB6BF, 1) + m.get(0xB6BC, 1) / 5


def trip(m):
    """The trip in tenths (078C:193A: DS:1182 gains |DS:124A| a call, a tenth DS:CE58 for each
    DS:946F of it, 60 tenths a unit DS:E50E), its fraction from the remainder."""
    return m.get(0xE50E, 1) * 60 + m.get(0xCE58, 1) + m.get(0x1182, 4) / max(m.get(0x946F, 4), 1)


def run(keys, start, ticks, on, plant, mode=1, alone=True, tick=40_000, floor=None, slow=None):
    m = S.Machine(keys, start, tick)
    h = m.h
    if slow:
        m.tick = slow           # a slower machine from the same start (run_pass's IRQ0 slice)
    if on:
        h.e.write(h.syms['port_substep'], bytes([mode]))
        if floor is not None:
            h.e.write(h.syms['port_substep_ticks'], bytes([floor]))
        if plant == 'level':
            h.e.write(h.syms['port_substep_level'], b'\0')
            plant = False
        if plant == 'long':
            h.e.write(h.syms['port_substep_long'], struct.pack('>H', 29))
            plant = False
        if plant == 'contact':
            h.e.write(h.syms['port_substep_contact'], b'\0')
            plant = False
        if plant == 'steering':
            h.e.write(h.syms['port_substep_steering'], b'\0')
            plant = False
        if not alone:
            h.e.write(h.syms['port_substep_alone'], b'\0')
        if plant == 'dash':
            h.e.write(h.syms['port_substep_scaled'], struct.pack('>H', 0xFFFF & ~(1 << 12)))
            plant = False
    if plant:
        t = h.syms['ps_once']
        for k in range(512):
            lin, n = struct.unpack('>IH', h.mem(t + 6 * k, 6))   # 6 bytes an entry: the 68k aligns to 2
            if lin == DGROUP + 0xB6BC:
                h.e.write(t + 6 * k + 4, b'\0\0')
                break
        else:
            raise SystemExit('substep check: no once-a-pass span at B6BC to plant')
    a0, b0, c0, t0 = m.get(0xA0, 2), m.get(0xBCED, 1), clock(m), trip(m)
    x0, z0, hd0 = m.get(0x125A, 4), m.get(0x125E, 4), m.get(0x1246, 2)
    runs = moved = turned = drawn = 0
    last = (x0, z0, hd0)
    while (m.get(0xA0, 2) - a0) & 0xFFFF < ticks:
        m.run_pass()
        runs += 1
        drawn += not h.mem(h.syms['port_substep_skip'], 1)[0]
        x, z, hd = m.get(0x125A, 4), m.get(0x125E, 4), m.get(0x1246, 2)
        moved += abs(x - last[0]) + abs(z - last[1])
        turned += abs(S.signed(hd - last[2], 1 << 16))
        last = (x, z, hd)
    return dict(runs=runs, drawn=drawn, ticks=(m.get(0xA0, 2) - a0) & 0xFFFF, passes=(m.get(0xBCED, 1) - b0) & 0xFF,
                clock=clock(m) - c0, x=last[0], z=last[1], heading=last[2], moved=moved, turned=turned,
                trip=trip(m) - t0, pass_trip=abs(S.signed(m.get(0x124A, 2), 1 << 16)) / max(m.get(0x946F, 4), 1))


class StepClock:
    """Supply the same ticks at guest waits in both runs of a fixed-step check."""

    DRAW_TICKS = 8

    def __init__(self, machine):
        self.machine = machine
        h = machine.h
        self.skip = h.syms['port_substep_skip']
        self.waits = []
        frame_at = h.syms['T_07BDD']

        @U.CODE_CB
        def frame_wait(uc, addr, size, user):
            # Allow eight game ticks for a drawn step and one for an undrawn one.
            # A further visit to the wait spends one tick until the cap is met.
            ticks = 1 if h.mem(self.skip, 1)[0] or any(at == frame_at for at, _ in self.waits) else self.DRAW_TICKS
            self.waits.append((addr, ticks))
            for _ in range(ticks):
                machine.post_tick()

        @U.CODE_CB
        def delay_poll(uc, addr, size, user):
            # A modal delay's repeated INT 1Ah poll advances one BIOS tick.
            self.waits.append((addr, 8))
            for _ in range(8):
                machine.post_tick()

        for label, hook in (('T_07BDD', frame_wait), ('T_16D46', delay_poll)):
            at = h.syms[label]
            h.e.hook_range(U.HOOK_CODE, hook, at, at)
            h.e.drop_blocks(at, at + 2)

    def step(self):
        m = self.machine
        self.waits = []
        m.run_pass(budget=5_000_000, instruction_clock=False)
        if not self.waits:
            raise SystemExit('substep check: no clocked wait in the fixed step')
        return tuple(self.waits), m.h.mem(self.skip, 1)[0]


def objects(keys, a):
    """Keep other vehicles within one original pass of motion on each axis."""
    m = S.Machine(keys, a.start, a.tick, section=a.section)
    h = m.h
    if m.get(0xB06, 1) != a.section - 1 or m.get(0x86, 1) != 5:
        raise SystemExit(f'SUBSTEP CHECK FAIL (objects): section {a.section} did not reach the drive')
    checkpoint = m.save()
    step_clock = StepClock(m)
    models = {
        1: {4: 0x30, 7: 0x2F, 23: 0x2E, 39: 0x12, 40: 0x14, 41: 0x13},
        2: {6: 0x2F, 29: 0x12, 30: 0x14, 31: 0x14, 32: 0x12, 33: 0x13, 34: 0x13},
        3: {40: 0x12, 41: 0x13, 42: 0x14, 43: 0x12, 44: 0x14, 45: 0x13},
    }[a.section]
    tag = ' (objects)' + (f' (plant {a.plant})' if a.plant else '')
    print(f'Vehicle motion on course section {a.section}', flush=True)

    def sample():
        tables = struct.unpack('<640H', h.guest(DGROUP + 0xA42F, 1280))
        if any(tables[slot] & 0x3F != model for slot, model in models.items()):
            raise SystemExit('SUBSTEP CHECK FAIL' + tag + ': traffic or train model missing')
        return (m.get(0xA0, 2), clock(m),
                {slot: tuple(tables[axis * 160 + slot] for axis in (1, 2, 3)) for slot in models})

    def distance(first, second):
        return tuple(abs(S.signed(y - x, wrap))
                     for x, y, wrap in zip(first, second, (32768, 16384, 65536)))

    plant_hits = 0

    @U.CODE_CB
    def omit_object_x(*_):
        nonlocal plant_hits
        slot = 41
        if mode == 2 and (h.r('d3') & 0xFFFF) == 2 * slot:
            # Before the route calculation, replace the saved word with the live
            # one, as if this object did not have a carried x coordinate.
            x = m.get(0xA56F + 2 * slot, 2)
            # The snapshot holds the three 160-word tables in reversed guest order.
            at = h.syms['pass_object_positions'] + 2 * (479 - slot)
            h.e.write(at, struct.pack('>H', x))
            plant_hits += 1

    if a.plant == 'object-x':
        at = h.syms['T_13481']
        h.e.hook_range(U.HOOK_CODE, omit_object_x, at, at)
        h.e.drop_blocks(at, at + 2)

    routes = []
    drawn = 0
    for mode, steps in ((0, 1), (2, 10)):
        m.restore(checkpoint)
        h.e.write(h.syms['port_substep'], bytes([mode]))
        h.e.write(h.syms['port_substep_ticks'], b'\0')
        if mode == 2 and a.plant == 'object-route':
            for k in range(512):
                entry = h.syms['ps_once'] + 6 * k
                address, size = struct.unpack('>IH', h.mem(entry, 6))
                if address == DGROUP + 0xAE31:
                    # Recreate the missing countdowns for the last train slots.
                    first_missing = 45
                    shortened = 2 * (first_missing - 1)
                    if size <= shortened:
                        raise SystemExit('substep check: no later route countdowns to plant')
                    h.e.write(entry + 4, struct.pack('>H', shortened))
                    break
            else:
                raise SystemExit('substep check: no vehicle route countdowns to plant')
        route = [sample()]
        for _ in range(120):
            for _ in range(steps):
                _, skipped = step_clock.step()
                drawn += bool(mode and not skipped)
            route.append(sample())
        routes.append(route)

    original, fixed = routes
    matched = all(o[1] == f[1] and abs(S.signed(o[0] - f[0], 65536)) < 29
                  for o, f in zip(original, fixed))
    if not matched or not 0 < drawn < 1200 or (a.plant == 'object-x' and not plant_hits):
        print('SUBSTEP CHECK FAIL' + tag + ': unmatched clock or missing draw or plant coverage')
        return 1
    print(f'{original[-1][1] - original[0][1]:.1f} s of matched race time, {drawn}/1200 fixed steps drawn')
    bad = []
    for slot in models:
        positions = [entry[2][slot] for entry in original]
        limits = tuple(map(max, zip(*(distance(x, y) for x, y in zip(positions, positions[1:])))))
        errors = tuple(map(max, zip(*(distance(p, f[2][slot]) for p, f in zip(positions, fixed)))))
        print(f'slot {slot}: x/z/y errors {errors}, largest original pass {limits}')
        changes_height = a.section == 1 and ((a.start == 400 and slot == 4)
                                             or (a.start == 1008 and slot in (39, 40, 41)))
        if not any(limits[:2]) or (changes_height and not limits[2]):
            bad.append(f'slot {slot} did not cover the expected motion')
        if any(error > limit for error, limit in zip(errors, limits)):
            bad.append(f'slot {slot} exceeds one original pass of motion')
    if bad:
        print('SUBSTEP CHECK FAIL' + tag + ':\n  ' + '\n  '.join(bad))
        return 1
    print('SUBSTEP CHECK PASS' + tag)
    return 0


def matched_steps(keys, a, label, option, disable_value, plant):
    """Count guest calls from one checkpoint with the optimization off and on."""
    m = S.Machine(keys, a.start, a.tick)
    h = m.h
    checkpoint = m.save()
    step_clock = StepClock(m)
    at = h.syms[label]
    seen = 0

    @U.CODE_CB
    def count_call(uc, addr, size, user):
        nonlocal seen
        seen += 1

    h.e.hook_range(U.HOOK_CODE, count_call, at, at)
    h.e.drop_blocks(at, at + 2)
    out = []
    for disabled in (True, a.plant == plant):
        m.restore(checkpoint)
        h.e.write(h.syms['port_substep'], b'\x02')
        if disabled:
            h.e.write(h.syms[option], disable_value)
        seen = 0
        a0, c0, p0 = m.get(0xA0, 2), clock(m), m.get(0xBCED, 1)
        x, z, hd, lo = m.get(0x125A, 4), m.get(0x125E, 4), m.get(0x1246, 2), pitch(m)
        hi = lo
        drawn = whole = moved = turned = 0
        schedule = []
        while (m.get(0xA0, 2) - a0) & 0xFFFF < a.ticks:
            previous_pass = m.get(0xBCED, 1)
            tick = m.get(0xA0, 2)
            waits, skipped = step_clock.step()
            schedule.append((waits, skipped, (m.get(0xA0, 2) - tick) & 0xFFFF))
            drawn += not skipped
            whole += m.get(0xBCED, 1) != previous_pass
            nx, nz, nh = m.get(0x125A, 4), m.get(0x125E, 4), m.get(0x1246, 2)
            moved += abs(nx - x) + abs(nz - z)
            turned += abs(S.signed(nh - hd, 1 << 16))
            x, z, hd = nx, nz, nh
            p = pitch(m)
            lo, hi = min(lo, p), max(hi, p)
        out.append(dict(schedule=schedule, runs=len(schedule), drawn=drawn, whole=whole, built=seen,
                        x=x, z=z, heading=hd, moved=moved, turned=turned, lo=lo, hi=hi,
                        passes=(m.get(0xBCED, 1) - p0) & 0xFF, clock=clock(m) - c0))
    return out


def schedule_errors(control, checked):
    if control != checked:
        first = next((i for i, (a, b) in enumerate(zip(control, checked)) if a != b),
                     min(len(control), len(checked)))
        return [f'the tick and draw schedule differs at step {first + 1}']
    drawn = sum(not skipped for _, skipped, _ in checked)
    if not 0 < drawn < len(checked):
        return ['the schedule did not reach both drawn and undrawn steps']
    return []


def skid(keys, a):
    m = S.Machine(keys, a.start, a.tick)
    h = m.h
    step_clock = StepClock(m)
    heading = m.get(0x1246, 2)
    m.put(0x1248, 2, heading)
    m.put(0x124A, 4, 0x30000)   # a moving car within the held-throttle speed range
    m.put(0x129D, 1, 0)
    limits = []

    @U.CODE_CB
    def capture_limit(uc, addr, size, user):
        limits.append(h.r('d0') & 0xFFFF)

    for label in ('T_0A916', 'T_0A932'):
        at = h.syms[label]       # 096F:1226 and 1242 compare the gap with these limits
        h.e.hook_range(U.HOOK_CODE, capture_limit, at, at)
        h.e.drop_blocks(at, at + 2)
    start = m.save()
    step_clock.step()
    turn = S.signed(m.get(0x1248, 2) - heading, 1 << 16)
    if len(limits) != 2 or not 0 < abs(turn) < max(limits) < 0x7FFF:
        print('SUBSTEP CHECK FAIL (skid): the original did not reach the grip limits')
        return 1
    # Leave room for part of the turn before the larger threshold. A whole
    # pass crosses it, but testing only the first tenth misses the skid.
    gap = max(limits) - abs(turn) // 2
    m.restore(start)
    m.put(0x1248, 2, heading + (gap if turn > 0 else -gap))
    start = m.save()
    step_clock.step()
    original = S.signed(m.get(0x1246, 2) - heading, 1 << 16)
    if m.get(0x129D, 1) != 1 or not 0 < abs(original) < gap + abs(turn):
        print('SUBSTEP CHECK FAIL (skid): the original did not skid and limit its turn')
        return 1

    m.restore(start)
    h.e.write(h.syms['port_substep'], b'\2')
    if a.plant == 'steering':
        h.e.write(h.syms['port_substep_steering'], b'\0')
    states = []
    drawn = 0
    for _ in range(10):
        _, skipped = step_clock.step()
        states.append(m.get(0x129D, 1))
        drawn += not skipped
    fixed = S.signed(m.get(0x1246, 2) - heading, 1 << 16)
    print(f'skid turn: the original {original}, the fixed step {fixed}, {sum(states)} of 10 steps skidding')
    tag = ' (skid, plant steering)' if a.plant else ' (skid)'
    if states != [1] * 10 or abs(fixed - original) > (abs(original) + 9) // 10:
        print('SUBSTEP CHECK FAIL' + tag + ': the fixed step did not keep the original skid and turn limit')
        return 1
    if not 0 < drawn < 10:
        print('SUBSTEP CHECK FAIL' + tag + ': both drawn and undrawn steps must reach the skid')
        return 1
    print('SUBSTEP CHECK PASS' + tag)
    return 0


def contact(keys, a):
    m = S.Machine(keys, a.start, a.tick)
    h = m.h
    h.e.write(h.syms['port_substep'], b'\2')
    if a.plant == 'contact':
        h.e.write(h.syms['port_substep_contact'], b'\0')
    world, before, physics, after = (h.syms[label] for label in
                                       ('T_1568B', 'T_156C5', 'T_096F0', 'T_0BCEE'))
    phase = h.syms['port_substep_car_clock']
    readings = []

    @U.CODE_CB
    def read_material(uc, addr, size, user):
        if addr == world:
            readings.append((addr, h.mem(phase, 1)[0]))
        else:
            readings.append((addr, m.get(0xBA4F, 1)))

    for at in (world, before, physics, after):
        h.e.hook_range(U.HOOK_CODE, read_material, at, at)
        h.e.drop_blocks(at, at + 2)

    tag = ' (contact)' + (' (plant contact)' if a.plant else '')
    initial_tick = m.get(0xA0, 2)
    held = None
    changes = 0
    while (m.get(0xA0, 2) - initial_tick) & 0xFFFF < a.ticks:
        readings.clear()
        m.run_pass()
        if (world, 1) in readings:
            held = None
        if not any(at == before for at, _ in readings):
            continue
        if [at for at, _ in readings] != [world, before, physics, after]:
            print('SUBSTEP CHECK FAIL' + tag + ': the physics and scene calls were not both observed')
            return 1
        latest, seen, restored = (value for _, value in readings[1:])
        if held is None:
            held = latest
        changes += latest != held
        if seen != held:
            print('SUBSTEP CHECK FAIL' + tag + ': physics took a different material within the pass')
            return 1
        if restored != latest:
            print('SUBSTEP CHECK FAIL' + tag + ': the scene did not get its latest material back')
            return 1
    if not changes:
        print('SUBSTEP CHECK FAIL' + tag + ': no material change within a pass was observed')
        return 1
    print(f'SUBSTEP CHECK PASS{tag}: physics kept its material across {changes} steps with a changed scene value')
    return 0


def radar(keys, a):
    m = S.Machine(keys, a.start, a.tick)
    h = m.h
    checkpoint = m.save()
    step_clock = StepClock(m)
    omit = h.syms['port_substep_omit']
    radar_update = h.syms['port_substep_radar']
    full_projection = borrowed_omit = False
    readings = []

    @U.CODE_CB
    def projection(uc, addr, size, user):
        nonlocal borrowed_omit
        borrowed_omit = full_projection and bool(h.mem(omit, 1)[0])
        if borrowed_omit:
            h.e.write(omit, b'\0')

    @U.CODE_CB
    def projection_done(uc, addr, size, user):
        nonlocal borrowed_omit
        if borrowed_omit:
            h.e.write(omit, b'\1')
            borrowed_omit = False

    @U.CODE_CB
    def read_depth(uc, addr, size, user):
        readings.append(h.r('d0') & 0xFFFF)

    for label, callback in (('T_11472', projection), ('T_11475', projection_done),
                            ('T_14068', read_depth)):
        at = h.syms[label]
        h.e.hook_range(U.HOOK_CODE, callback, at, at)
        h.e.drop_blocks(at, at + 2)

    runs = []
    for full_projection in (True, False):
        m.restore(checkpoint)
        h.e.write(h.syms['port_substep'], b'\2')
        if full_projection or a.plant == 'radar':
            h.e.write(radar_update, b'\0')
        initial_tick = m.get(0xA0, 2)
        schedule = []
        results = []
        while (m.get(0xA0, 2) - initial_tick) & 0xFFFF < a.ticks:
            tick = m.get(0xA0, 2)
            readings.clear()
            waits, skipped = step_clock.step()
            schedule.append((waits, skipped, (m.get(0xA0, 2) - tick) & 0xFFFF))
            results.append((tuple(readings), m.get(0xB6C4, 1)))
        runs.append((schedule, results))

    tag = ' (radar)' + (' (plant radar)' if a.plant else '')
    (expected_schedule, expected), (actual_schedule, actual) = runs
    bad = schedule_errors(expected_schedule, actual_schedule)
    undrawn_reads = sum(len(depths) for (_, skipped, _), (depths, _) in zip(expected_schedule, expected) if skipped)
    drawn_reads = sum(len(depths) for (_, skipped, _), (depths, _) in zip(expected_schedule, expected) if not skipped)
    if not drawn_reads or not undrawn_reads:
        bad.append('the radar did not read the projection on both drawn and undrawn steps')
    if any(signal != target for (_, signal), (_, target) in zip(actual, expected)):
        bad.append('the radar signal differs from the full projection')
    if any(depths != target for (depths, _), (target, _) in zip(actual, expected)):
        bad.append('the radar distance differs from the full projection')
    if bad:
        print('SUBSTEP CHECK FAIL' + tag + ': ' + '; '.join(bad))
        return 1
    print(f'SUBSTEP CHECK PASS{tag}: {drawn_reads} drawn and {undrawn_reads} undrawn reads match the full projection')
    return 0


def slope_target(keys, a):
    m = S.Machine(keys, a.start, a.tick)
    h = m.h
    step_clock = StepClock(m)
    step_clock.DRAW_TICKS = 65   # leave two whole-pass boundaries without another draw
    h.e.write(h.syms['port_substep'], b'\2')
    if a.plant == 'slope-target':
        h.e.write(h.syms['port_substep_raw_slope'], b'\0')
    captures = []
    corrections = []
    steps = h.syms['steps']

    @U.CODE_CB
    def tilt_car(uc, addr, size, user):
        if not captures:
            m.put(0x9445, 2, -64)

    @U.CODE_CB
    def read_target(uc, addr, size, user):
        captures.append((S.signed(h.r('d1'), 1 << 16), pitch(m)))

    @U.CODE_CB
    def read_correction(uc, addr, size, user):
        if captures and h.mem(steps, 1) == b'\0' and h.mem(step_clock.skip, 1)[0]:
            corrections.append((pitch(m), S.signed(m.get(0xBC91, 2), 1 << 16)))

    for label, callback in (('T_07B09', tilt_car), ('T_14585', read_target),
                            ('T_07AFA', read_correction)):
        at = h.syms[label]
        h.e.hook_range(U.HOOK_CODE, callback, at, at)
        h.e.drop_blocks(at, at + 2)

    for _ in range(30):
        step_clock.step()

    tag = ' (slope target)' + (' (plant slope-target)' if a.plant else '')
    if len(captures) != 1 or len(corrections) < 2:
        print('SUBSTEP CHECK FAIL' + tag + ': expected one draw and two undrawn pass boundaries')
        return 1
    target, original_pitch = captures[0]
    limited = lambda change: max(-24, min(24, change))
    capped_target = original_pitch + limited(target - original_pitch)
    expected = [limited(target - p) for p, _ in corrections]
    if capped_target == target or expected == [limited(capped_target - p) for p, _ in corrections]:
        print('SUBSTEP CHECK FAIL' + tag + ': the fixture did not distinguish the capped target')
        return 1
    measured = [change for _, change in corrections]
    if measured != expected:
        print('SUBSTEP CHECK FAIL' + tag + f': the pitch target was shortened, corrections {measured} against {expected}')
        return 1
    print(f'SUBSTEP CHECK PASS{tag}: the road target {target} gives corrections {measured} on undrawn passes')
    return 0


def shake(keys, a):
    m = S.Machine(keys, a.start, a.tick)
    h = m.h
    m.put(0x9432, 1, 4)
    checkpoint = m.save()
    step_clock = StepClock(m)
    marks = []
    tick0 = 0

    @U.CODE_CB
    def decrement(uc, addr, size, user):
        marks.append((m.ticks - tick0, m.get(0x9432, 1)))

    at = h.syms['T_0EF4A']
    h.e.hook_range(U.HOOK_CODE, decrement, at, at)
    h.e.drop_blocks(at, at + 2)
    runs = {}
    for mode in (0, 2):
        m.restore(checkpoint)
        marks = []
        starts = []
        tick0 = m.ticks
        h.e.write(h.syms['port_substep'], bytes([mode]))
        if mode and a.plant == 'shake':
            h.e.write(h.syms['port_substep_shake'], b'\0')
        while m.ticks - tick0 < 145:
            step_clock.step()
            starts.extend([h.crtc_start] * (len(marks) - len(starts)))
        runs[mode] = (marks, starts, m.get(0x9432, 1))
    reference, ref_starts, ref_left = runs[0]
    fixed, fixed_starts, fixed_left = runs[2]
    print(f'shake ticks and countdowns: original {reference}; fixed {fixed[:8]} ({len(fixed)} writes)')
    print(f'shake display starts: original {ref_starts}; fixed {fixed_starts[:8]}')
    tag = f' (shake{f", plant {a.plant}" if a.plant else ""})'
    if ([n for _, n in reference] != [4, 3, 2, 1] or ref_left or
            not any(ref_starts) or ref_starts[-1] != 0):
        print('SUBSTEP CHECK FAIL' + tag + ': the original did not finish a visible shake')
        return 1
    if ([n for _, n in fixed] != [4, 3, 2, 1] or fixed_left or fixed_starts != ref_starts or
            any(abs(t - r) > 9 for (t, _), (r, _) in zip(fixed, reference))):
        print('SUBSTEP CHECK FAIL' + tag + ': the fixed step changed the shake countdown or pacing')
        return 1
    print('SUBSTEP CHECK PASS' + tag)
    return 0


def animation(keys, a):
    m = S.Machine(keys, a.start, a.tick)
    h = m.h
    m.put(0xBC82, 1, 1)
    m.put(0xBC83, 1, 0)
    m.put(0xBC85, 1, 0)
    m.put(0xBC75, 1, 250)
    checkpoint = m.save()
    step_clock = StepClock(m)
    states = []
    draws = []
    undrawn_pass_starts = 0
    car_draws = 0

    @U.CODE_CB
    def car_draw(uc, addr, size, user):
        nonlocal car_draws
        car_draws += 1

    draw_at = h.syms['T_12D41']   # first instruction after the draw guard
    h.e.hook_range(U.HOOK_CODE, car_draw, draw_at, draw_at)
    h.e.drop_blocks(draw_at, draw_at + 2)
    for mode, steps_per_pass in ((0, 1), (2, 10)):
        m.restore(checkpoint)
        h.e.write(h.syms['port_substep'], bytes([mode]))
        if mode and a.plant == 'animation':
            h.e.write(h.syms['port_substep_animation'], b'\0')
        run = []
        drawn = 0
        for _ in range(12):
            for step in range(steps_per_pass):
                car_draws = 0
                _, skipped = step_clock.step()
                if car_draws != int(not skipped):
                    print('SUBSTEP CHECK FAIL (animation): the cars drew on the wrong step')
                    return 1
                drawn += not skipped
                if mode and step == 0:
                    undrawn_pass_starts += skipped
                run.append(tuple(m.get(addr, 1) for addr in (0xBC75, 0xBC82, 0xBC83, 0xBC85)))
        states.append(run)
        draws.append(drawn)
    original, fixed = states
    tag = f' (animation{f", plant {a.plant}" if a.plant else ""})'
    print(f'animation over 12 passes: the original {draws[0]} draws, the fixed step {draws[1]}, '
          f'{undrawn_pass_starts} passes started without a draw')
    if (not 12 < draws[1] < 120 or not undrawn_pass_starts or original[-1][0] != 6 or
            original[-1][3] != 12 or len({state[2] for state in original}) < 2):
        print('SUBSTEP CHECK FAIL' + tag + ': no animation cycle at the required draw cadence')
        return 1
    for i, got in enumerate(fixed):
        want = original[i // 10]
        if want != got:
            print('SUBSTEP CHECK FAIL' + tag + f': the animation counters differ at step {i + 1}, '
                  f'original {want}, fixed step {got}')
            return 1
    print('SUBSTEP CHECK PASS' + tag)
    return 0


def wipers(keys, a):
    m = S.Machine(keys, a.start, a.tick)
    h = m.h
    checkpoint = m.save()
    step_clock = StepClock(m)
    sweeps = 0
    blades = []

    @U.CODE_CB
    def sweep(*_):
        nonlocal sweeps
        sweeps += 1

    @U.CODE_CB
    def blade(*_):
        # Six input points for each blade, just before the original polygon draw.
        blades.append(tuple(m.get(base, 12) for base in (0x6320, 0x632C, 0x56A0, 0x56AC)))

    for label, callback in (('T_12A3C', sweep), ('T_12ACF', blade)):
        at = h.syms[label]
        h.e.hook_range(U.HOOK_CODE, callback, at, at)
        h.e.drop_blocks(at, at + 2)

    plant = a.plant == 'wipers'
    tag = ' (wipers)' + (' (plant wipers)' if plant else '')
    original = []
    fixed = []
    draw_count = undrawn_sweeps = 0
    for mode, steps_per_pass, samples in ((0, 1, original), (2, 10, fixed)):
        m.restore(checkpoint)
        h.e.write(h.syms['port_substep'], bytes([mode]))
        if mode and plant:
            h.e.write(h.syms['port_substep_wipers'], b'\0')
        for p in range(12):
            m.put(0xBC2F, 1, int(1 <= p < 6))
            for step in range(steps_per_pass):
                sweeps = 0
                blades.clear()
                _, skipped = step_clock.step()
                samples.append((m.get(0xBC30, 1), sweeps, tuple(blades)))
                if mode:
                    draw_count += not skipped
                    undrawn_sweeps += sweeps if skipped else 0
                    if len(blades) != int(not skipped):
                        print('SUBSTEP CHECK FAIL' + tag + ': a step drew the wrong number of blades')
                        return 1

    if ([pose for pose, _, _ in original] != [0, 1, 2, 3, 4, 0x83, 0x82, 0x81, 0, 0, 0, 0] or
            len({points for _, _, points in original if points}) != 5 or not 12 < draw_count < 120):
        print('SUBSTEP CHECK FAIL' + tag + ': the fixture missed the full sweep or mixed draw cadence')
        return 1
    for i, (pose, sweeps, points) in enumerate(fixed):
        expected_pose, expected_sweeps, expected_points = original[i // 10]
        if pose != expected_pose or sweeps != (expected_sweeps if i % 10 == 0 else 0):
            print('SUBSTEP CHECK FAIL' + tag + f': sweep cadence differs at fixed step {i + 1}')
            return 1
        if points and points != expected_points:
            print('SUBSTEP CHECK FAIL' + tag + f': blade geometry differs at fixed step {i + 1}')
            return 1
    if not undrawn_sweeps:
        print('SUBSTEP CHECK FAIL' + tag + ': no sweeps advanced without a draw')
        return 1
    print(f'SUBSTEP CHECK PASS{tag}: 12 passes, {draw_count} blade draws, '
          f'{undrawn_sweeps} sweeps on undrawn steps')
    return 0


def scenery(keys, a):
    """Off the road (the keys holding right from pass 380, --start 370), the fixed step: the
    scenery's tables (0E0A:6FCC, called at 0E0A:76C9 before the drawing; 42,000 instructions a
    pass off the road, MEASURED: make pass-map) built only in runs that draw, at most one more
    than the drawn runs, and the world as the same fixed step's with them built every step (the
    hook untaken), within a pass of travel and of turn: the tables feed only the drawing. (Against
    the original the fixed step with right held parts by several passes either way: open work
    2f.) --plant scenery leaves the hook untaken in the run checked: it must fail (2026-12-10, the
    owner's drive on a1200-fast: the drawing slowed to a crawl off the road)."""
    r, c = matched_steps(keys, a, 'T_1506C', 'port_substep_scaled',
                         struct.pack('>H', 0xFFFF & ~(1 << 15)), 'scenery')
    per_pass = r['moved'] / max(a.ticks / 29, 1)
    dist = abs(c['x'] - r['x']) + abs(c['z'] - r['z'])
    dh = abs(S.signed(c['heading'] - r['heading'], 1 << 16))
    tag = ' (fixed step) (scenery)' + (f' (plant {a.plant})' if a.plant else '')
    print(f"off the road over {a.ticks} ticks: {c['runs']} runs ({c['drawn']} drawn), the scenery's tables built "
          f"{c['built']} times (every step: {r['built']}); against the run building them every step the position "
          f"{dist} off (a pass {per_pass:.0f}), the heading {dh} off")
    bad = schedule_errors(r['schedule'], c['schedule'])
    if r['built'] < r['runs']:
        bad.append(f"the control built the tables {r['built']} times in {r['runs']} runs: not every step")
    if c['built'] > c['drawn'] + 1:
        bad.append(f"the scenery's tables built {c['built']} times in {c['drawn']} drawn runs")
    if dist > per_pass:
        bad.append(f'the position {dist} off the control\'s, more than a pass of travel ({per_pass:.0f})')
    if dh > 64:
        bad.append(f'the heading {dh} off the control\'s, more than 64')
    if bad:
        print('SUBSTEP CHECK FAIL' + tag + ':\n  ' + '\n  '.join(bad))
        return 1
    print('SUBSTEP CHECK PASS' + tag)
    return 0


def near(keys, a):
    """The fixed step: the check of the objects near the car (0E0A:5EFD, called at 0E0A:33E8)
    only in the run completing a pass, once a pass as in the original, at most one more than
    those, and the world as the same fixed step's running it every step (port_substep_near 0):
    the pass counter within 1, the clock within 1 s, the position within a pass of travel, the
    heading within a pass of its turn (at least 64), the pitch's range within 1.
    --plant near runs it every step in the run checked: it must fail."""
    r, c = matched_steps(keys, a, 'T_13F9D', 'port_substep_near', b'\0', 'near')
    per_pass = r['moved'] / max(r['passes'], 1)
    turn = max(64, r['turned'] / max(r['passes'], 1))
    dist = abs(c['x'] - r['x']) + abs(c['z'] - r['z'])
    dh = abs(S.signed(c['heading'] - r['heading'], 1 << 16))
    tag = ' (fixed step) (near)' + (f' (plant {a.plant})' if a.plant else '')
    print(f"over {a.ticks} ticks: {c['runs']} runs ({c['drawn']} drawn, {c['whole']} completing a pass), the check "
          f"run {c['built']} times (every step: {r['built']} in {r['runs']}); "
          f"against the run checking every step: passes +{c['passes']}/+{r['passes']}, "
          f"clock +{c['clock']:.1f}/+{r['clock']:.1f} s, the position {dist} off (a pass {per_pass:.0f}), the heading "
          f"{dh} off (a pass {turn:.0f}), the pitch {c['lo']}..{c['hi']} against {r['lo']}..{r['hi']}")
    bad = schedule_errors(r['schedule'], c['schedule'])
    if r['built'] < r['runs']:
        bad.append(f"the control ran the check {r['built']} times in {r['runs']} runs: not every step")
    if c['built'] > c['whole'] + 1:
        bad.append(f"the check run {c['built']} times, more than the {c['whole']} whole runs")
    if abs(c['passes'] - r['passes']) > 1:
        bad.append(f"the pass counter +{c['passes']} against +{r['passes']}")
    if abs(c['clock'] - r['clock']) > 1:
        bad.append(f"the race clock +{c['clock']:.1f} s against +{r['clock']:.1f} s")
    if dist > per_pass:
        bad.append(f'the position {dist} off the control\'s, more than a pass of travel ({per_pass:.0f})')
    if dh > turn:
        bad.append(f'the heading {dh} off the control\'s, more than a pass of its turn ({turn:.0f})')
    if c['lo'] < r['lo'] - 1 or c['hi'] > r['hi'] + 1:
        bad.append(f"the pitch {c['lo']}..{c['hi']} against the control's {r['lo']}..{r['hi']}")
    if bad:
        print('SUBSTEP CHECK FAIL' + tag + ':\n  ' + '\n  '.join(bad))
        return 1
    print('SUBSTEP CHECK PASS' + tag)
    return 0


def pitch(m):
    return S.signed(m.get(0x9445, 2), 1 << 16)


def climb(keys, a):
    start = 1008 if a.start == 400 else a.start
    m = S.Machine(keys, start, a.tick)
    h = m.h
    checkpoint = m.save()
    seen = {}
    speeds = {}
    for name, mode in (('original', 0), ('world', 2 if a.mode == 'fixed' else 1)):
        m.restore(checkpoint)
        m.tick = a.tick
        if mode:
            h.e.write(h.syms['port_substep'], bytes([mode]))
            if a.plant == 'pitch':
                h.e.write(h.syms['port_substep_scaled'], struct.pack('>H', 0xF0FF))
            if a.plant == 'slope':
                h.e.write(h.syms['port_substep_surface'], b'\0')
            if a.plant == 'grade':
                h.e.write(h.syms['port_substep_grade'], b'\0')
            if a.slow:
                m.tick = a.slow
        t0, last, worst, frames, top = m.get(0xA0, 2), pitch(m), 0, 0, 0
        step_last, step_worst, lo, hi, travel = last, 0, last, last, 0
        speed0 = speed = m.get(0x124A, 4)
        speed_change = 0
        while (m.get(0xA0, 2) - t0) & 0xFFFF < 1200:
            m.run_pass()
            next_speed = m.get(0x124A, 4)
            speed_change = max(speed_change, abs(next_speed - speed))
            speed = next_speed
            p = pitch(m)
            step_worst, step_last, lo, hi = max(step_worst, abs(p - step_last)), p, min(lo, p), max(hi, p)
            if mode and h.mem(h.syms['port_substep_skip'], 1)[0]:
                continue
            travel += abs(p - last)
            worst, frames, top, last = max(worst, abs(p - last)), frames + 1, max(top, abs(p)), p
        # the fixed step: every step (a tenth of a pass) bounded, as a frame can span more
        # than a pass of game time on the host (22-35 ticks here; 9-12 on a1200-030)
        seen[name] = (step_worst if mode == 2 else worst, frames, top, worst, lo, hi, travel)
        speeds[name] = (speed0, speed, speed_change)
    (ow, of, ot, _, olo, ohi, otr), (ww, wf, wt, wframe, wlo, whi, wtr) = seen['original'], seen['world']
    tag = (' (fixed step)' if a.mode == 'fixed' else '') + (f' (slow {a.slow})' if a.slow else '') \
        + (f' (plant {a.plant})' if a.plant else '')
    print(f'climb from pass {start}: the original {of} passes, the pitch to {ot}, at most {ow} a pass; '
          f'the world {wf} frames, the pitch to {wt}, at most {ww} a ' + ('step' if a.mode == 'fixed' else 'frame')
          + (f' ({wframe} a frame)' if a.mode == 'fixed' else ''))
    if ot == 0:
        print('SUBSTEP CHECK FAIL' + tag + ': the original\'s pitch never moved: no climb in the window')
        return 1
    if ww > ow:
        print('SUBSTEP CHECK FAIL' + tag + f': the pitch changes {ww} between ' + ('steps' if a.mode == 'fixed' else 'frames') + ', more than the '
              f'original\'s {ow} in a pass')
        return 1
    print(f'the pitch from {wlo} to {whi} against the original\'s {olo} to {ohi}; its travel over the frames {wtr} '
          f'against the original\'s {otr} over its passes')
    if wlo < olo - 1 or whi > ohi + 1:
        print('SUBSTEP CHECK FAIL' + tag + f': the pitch from {wlo} to {whi}, past the original\'s {olo} to {ohi} (by more than 1)')
        return 1
    if wtr > otr + 2:
        print('SUBSTEP CHECK FAIL' + tag + f': the pitch travels {wtr} over the frames, more than the original\'s {otr} + 2 '
              '(it goes past the road\'s pitch and back)')
        return 1
    if a.mode == 'fixed' and a.slow is None:
        before, original, change = speeds['original']
        _, fixed, _ = speeds['world']
        print(f'the climb speed {before} to {original} in the original, {fixed} in the fixed step')
        if before <= original:
            print('SUBSTEP CHECK FAIL' + tag + ': the original did not slow on the climb')
            return 1
        if abs(fixed - original) > 3 * change:
            print('SUBSTEP CHECK FAIL' + tag + f": the climb speed {fixed} differs from {original} "
                  f"by more than three passes of the original's largest change ({3 * change})")
            return 1
    print('SUBSTEP CHECK PASS' + tag + ' (climb)')
    return 0


def start_race(keys, a):
    """From the drive's first heads (the car standing, the race not started) over --ticks of
    game time, the keys after the start pressed by the host's ticks: the original and the
    fixed step, the race clock within 1 s, the gear DS:B68B equal and the position within three
    passes of travel. --tick 160000 gives runs as short as a1200-030's (9-12 ticks); at the
    default the host's runs are a pass long and every run is kept. --plant keys takes the key's
    poll every run (port_substep_scaled bit 13), so a key is taken by runs put back and lost:
    it must fail (2026-12-09, with the carried state's table completed: the race never started)."""
    pre = [k for k in keys if not k[0].startswith('@') or int(k[0][1:]) <= 15340]
    later = sorted((int(t[1:]), k) for t, k in keys if t.startswith('@') and int(t[1:]) > 15340)
    out = {}
    for name, mode in (('original', 0), ('fixed', 2)):
        m = S.Machine(pre, 2, a.tick)
        h = m.h
        h.e.write(h.syms['port_substep'], bytes([mode]))
        if mode and a.plant == 'keys':
            h.e.write(h.syms['port_substep_scaled'], struct.pack('>H', 0xFFFF & ~(1 << 13)))
        if mode and a.plant == 'speed':
            once_span(h, 0x124A, 2)
        todo, a0, moved, last = list(later), m.get(0xA0, 2), 0, m.get(0x125A, 4)
        mark, travel, top, gain, pass0, speed0 = m.get(0xE567, 1), 0, 0, 0, m.get(0xBCED, 1), m.get(0x124A, 4)
        mark0, mgain, stalled = mark, 0, None
        while (m.get(0xA0, 2) - a0) & 0xFFFF < a.ticks:
            while todo and todo[0][0] <= m.ticks:
                h.press(todo.pop(0)[1])
            try:
                m.run_pass()
            except SystemExit as e:             # a pass over the harness's budget: a stall
                stalled = f'{e} at tick {m.ticks}'
                break
            x = m.get(0x125A, 4)
            moved, last = moved + abs(x - last), x
            # the wheel's mark as the screen has it (078C:12F8 keeps its position in E567)
            k = m.get(0xE567, 1)
            travel, mark = travel + abs(k - mark), k
            v = S.signed(m.get(0x124A, 4), 1 << 32)
            top = max(top, abs(v))
            if m.get(0xBCED, 1) != pass0:       # the largest changes of the speed and the mark a pass
                gain, pass0, speed0 = max(gain, abs(v - speed0)), m.get(0xBCED, 1), v
                mgain, mark0 = max(mgain, abs(k - mark0)), k
        out[name] = dict(clock=clock(m), gear=m.get(0xB68B, 1), x=last, z=m.get(0x125E, 4),
                         passes=m.get(0xBCED, 1), moved=moved, travel=travel, top=top, gain=gain, mgain=mgain,
                         stalled=stalled)
    o, f = out['original'], out['fixed']
    tag = ' (fixed step) (start)' + (f' (plant {a.plant})' if a.plant else '')
    per_pass = o['moved'] / max(a.ticks / 29, 1)
    dist = abs(f['x'] - o['x']) + abs(f['z'] - o['z'])
    print(f"from the drive's start over {a.ticks} ticks: the original clock {o['clock']:.1f} s, gear {o['gear']}; "
          f"the fixed step clock {f['clock']:.1f} s, gear {f['gear']}, position {dist} off (a pass {per_pass:.0f})")
    bad = [f"the {n} run stalled: {r['stalled']}" for n, r in (('original', o), ('fixed', f)) if r['stalled']]
    if o['clock'] < 1:
        bad.append("the original's race never started: no start in the window")
    if abs(f['clock'] - o['clock']) > 1:
        bad.append(f"the race clock {f['clock']:.1f} s against the original's {o['clock']:.1f} s")
    if f['gear'] != o['gear']:
        bad.append(f"the gear {f['gear']} against the original's {o['gear']}")
    if dist > 3 * per_pass:
        bad.append(f'the position {dist} off, more than three passes of travel ({3 * per_pass:.0f})')
    print(f"the wheel's mark on the screen: travelled {f['travel']} against the original's {o['travel']}; "
          f"(at most {o['mgain']} a pass); the speed's top {f['top']} against the original's {o['top']} (at most {o['gain']} a pass)")
    if abs(f['top'] - o['top']) > 3 * o['gain']:
        bad.append(f"the speed's top {f['top']} against the original's {o['top']}, more than three passes of its gain ({3 * o['gain']})")
    if bad:
        print('SUBSTEP CHECK FAIL' + tag + ':\n  ' + '\n  '.join(bad))
        return 1
    print('SUBSTEP CHECK PASS' + tag)
    return 0


def once_span(h, off, n):
    """A plant: the image's once-a-pass span at DGROUP:off given n bytes."""
    t = h.syms['ps_once']
    for k in range(512):
        lin, _ = struct.unpack('>IH', h.mem(t + 6 * k, 6))   # 6 bytes an entry: the 68k aligns to 2
        if lin == DGROUP + off:
            h.e.write(t + 6 * k + 4, struct.pack('>H', n))
            return
    raise SystemExit(f'substep check: no once-a-pass span at {off:04X} to plant')


SITES = ('T_11472', 'T_11475', 'T_1147F', 'T_11482', 'T_11485', 'T_07B09', 'T_07B45')


def preview(keys, a):
    """The race left (Esc, Y: the keys after the route's) into the main select screen, whose
    car preview reaches the 3D drawing's frame sites outside the driving loop: none may be
    left out there. --plant omit leaves the flag set as the loop is left, as a left-out run's
    head left it before 2026-12-09 (the owner's drive: the preview without the car after a
    race; whether the last head left it set depends on the run's timing, so the plant sets
    it): it must fail."""
    import host_play as H
    import uc as U
    h = H.Host(H.ELF, H.TREE, a.tick)
    h.e.write(h.syms['port_substep'], b'\2')
    st = dict(head=0, outside=0, omitted=0)

    @U.CODE_CB
    def head(uc, addr, size, user):
        st['head'] = int.from_bytes(h.guest(DGROUP + 0xA0, 2), 'little')

    @U.CODE_CB
    def site(uc, addr, size, user):
        now = int.from_bytes(h.guest(DGROUP + 0xA0, 2), 'little')
        if (now - st['head']) & 0xFFFF > 100:      # no head for 100 ticks: outside the loop
            if a.plant == 'omit' and not st['outside']:   # the plant: the flag left set as
                h.e.write(h.syms['port_substep_omit'], b'\1')   # the loop is left
            st['outside'] += 1
            st['omitted'] += h.mem(h.syms['port_substep_omit'], 1)[0] != 0

    h.e.hook_range(U.HOOK_CODE, head, h.syms[S.HEAD], h.syms[S.HEAD])
    for lab in SITES:
        h.e.hook_range(U.HOOK_CODE, site, h.syms[lab], h.syms[lab])
    h.run(keys, '', a.budget)
    tag = ' (preview)' + (f' (plant {a.plant})' if a.plant else '')
    print(f"the race left: {st['outside']} frame sites reached outside the loop, {st['omitted']} left out")
    if not st['outside']:
        print('SUBSTEP CHECK FAIL' + tag + ': no frame site reached outside the loop: the menu not reached')
        return 1
    if st['omitted']:
        print('SUBSTEP CHECK FAIL' + tag + f": {st['omitted']} frame sites left out outside the loop")
        return 1
    print('SUBSTEP CHECK PASS' + tag)
    return 0


def crash(keys, a):
    """Into a crash: from --start the accelerator held until a pass runs past
    the budget of --pause host instructions (the crash's "you have N lives left", a key
    awaited), then the accelerator released and Enter pressed; the restart (078C:0879, T_08139)
    sets the speed DS:124A to 0. The original's car stands after it (MEASURED: 0 over 80
    passes, the engine speed rising from 1 a pass); the fixed step's must too: the speed 0 at
    every head over --ticks of game time after the restart, in both. The restart comes in the
    run after the pause's, an ordinary step; --plant restart puts its run back as any step's
    (port_substep_restart 0), so the speed and gear saved before it come back: it must fail."""
    seen = {}
    for name, mode in (('original', 0), ('fixed step', 2)):
        m = S.Machine(keys, a.start, a.tick)
        h = m.h
        if mode:
            h.e.write(h.syms['port_substep'], bytes([mode]))
            if a.plant == 'restart':
                h.e.write(h.syms['port_substep_restart'], b'\0')
        hits = []

        @U.CODE_CB
        def restart(uc, addr, size, user, m=m, hits=hits):
            hits.append(m.get(0xA0, 2))

        h.e.hook_range(U.HOOK_CODE, restart, h.syms['T_08139'], h.syms['T_08139'])
        h.press('up+')
        runs = pauses = 0
        t0 = None
        top = 0
        while True:
            try:
                m.run_pass(a.pause)
            except SystemExit as e:
                if 'budget' not in str(e) or pauses:
                    raise
                pauses += 1
                h.press('up-')
                h.press('enter')
                continue
            runs += 1
            if hits and t0 is None:
                t0 = m.get(0xA0, 2)
            if t0 is not None:
                v = m.get(0x124A, 4)
                top = max(top, abs(v - (1 << 32) if v >= 1 << 31 else v))
                if (m.get(0xA0, 2) - t0) & 0xFFFF >= a.ticks:
                    break
            if runs > 60000:
                break
        seen[name] = (bool(hits), pauses, top, runs)
        print(f"{name}: the restart {'reached' if hits else 'not reached'}, {pauses} pause(s), "
              f"the speed after it at most {top} over {a.ticks} ticks ({runs} runs)")
    tag = ' (crash)' + (f' (plant {a.plant})' if a.plant else '')
    for name, (hit, pauses, top, _) in seen.items():
        if not hit or not pauses:
            print('SUBSTEP CHECK FAIL' + tag + f': {name}: no crash and restart on the route')
            return 1
    if seen['original'][2]:
        print('SUBSTEP CHECK FAIL' + tag + ': the original\'s car moved after the restart: not the case measured')
        return 1
    if seen['fixed step'][2]:
        print('SUBSTEP CHECK FAIL' + tag + f": the fixed step's car moved after the restart (speed {seen['fixed step'][2]}), "
              'the original\'s stood')
        return 1
    print('SUBSTEP CHECK PASS' + tag)
    return 0


def game_over(keys, a):
    """Drive into a crash and compare the preview car's body at equal yaw across game over."""
    import host_play as H
    h = H.Host(H.ELF, H.TREE, a.tick)
    s = h.syms
    omit = s['port_substep_omit']
    h.e.write(s['port_substep'], b'\2')
    # Match the guest's angles in the two visits. Menu spin has its own gate.
    h.e.write(s['port_menu_spin'], b'\0')
    before, after = [], []
    last_life = False
    replied = False
    score_pages = set()
    callbacks = []

    def guest_byte(off):
        return h.guest(DGROUP + off, 1)[0]

    def on(label, f):
        hook = U.CODE_CB(lambda *_: f())
        callbacks.append(hook)
        h.e.hook_range(U.HOOK_CODE, hook, s[label], s[label])

    def crash_prompt():
        if guest_byte(0x86) == 5:
            print('GAME OVER CHECK: crash prompt reached', flush=True)
            h.e.write(H.TOP - (DGROUP + 0x9DA), b'\1')
            h.press('up-')
            h.press('left-')

    def answer():
        nonlocal replied
        if guest_byte(0x86) == 5 and not replied:
            replied = True
            print('GAME OVER CHECK: answering the last-life message', flush=True)
            h.press('enter')

    def end():
        nonlocal last_life
        last_life = guest_byte(0x9DA) == 0
        print(f'GAME OVER CHECK: game-over branch, {guest_byte(0x9DA)} lives', flush=True)
        h.e.write(omit, b'\1')

    def score(page):
        if last_life and page not in score_pages:
            score_pages.add(page)
            h.press('enter')

    def preview_start():
        if last_life and a.plant == 'drive-exit':
            h.e.write(omit, b'\1')

    def preview_frame():
        frames = after if last_life else before
        if len(frames) == 4:
            return
        # Isolate the default CERV III's blue body from the landscape and wheels.
        frame = h.guest(0xA0000, 320 * 200)
        car = bytes(pixel in (1, 9, 75) for y in range(68, 109)
                    for pixel in frame[y * 320 + 88:y * 320 + 233])
        frames.append((guest_byte(0xA930), car))
        if len(after) == 4:
            h.reached = True
            h.e.stop()

    # The normal five-life route can display two score pages before returning.
    for label, f in (('T_0E4A8', crash_prompt), ('T_0190C', answer), ('T_0E529', end),
                     ('T_06C4A', lambda: score(1)), ('T_065E3', lambda: score(2)),
                     ('T_035D5', preview_start), ('T_035ED', preview_frame)):
        on(label, f)
    h.run(keys, '', a.budget)
    if not (replied and last_life and h.reached and len(before) == len(after) == 4):
        print(f'GAME OVER CHECK FAIL: route incomplete ({len(before)} initial frames, '
              f'{len(after)} returning frames, {len(score_pages)} score pages, '
              f'{h.stop_why or h.exit or "budget"})')
        return 1
    if [yaw for yaw, _ in before] != [yaw for yaw, _ in after]:
        print('GAME OVER CHECK FAIL: different preview angles')
        return 1
    if any(sum(car) < 1000 for _, car in before) or len({car for _, car in before}) < 2:
        print('GAME OVER CHECK FAIL: the initial preview did not show a rotating car')
        return 1
    overlaps = []
    for (_, first), (_, second) in zip(before, after):
        common = sum(x & y for x, y in zip(first, second))
        combined = sum(x | y for x, y in zip(first, second))
        overlaps.append(100 * common // combined)
    # Equal yaw can still move the polygon edges. The DOS and Amiga previews
    # overlap by 96% at entry on this route.
    if min(overlaps) < 90 or len({car for _, car in after}) < 2:
        print(f'GAME OVER CHECK FAIL: returning preview differs, car body overlap {overlaps}%')
        return 1
    print(f'GAME OVER CHECK PASS: rotating car, body overlap {overlaps}% at matched angles')
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--keys', required=True)
    ap.add_argument('--start', type=int, default=400)
    ap.add_argument('--ticks', type=int, default=2900)
    ap.add_argument('--plant', choices=['clock', 'pitch', 'dash', 'omit', 'keys', 'speed', 'level', 'long',
                                       'slope', 'scenery', 'near', 'restart', 'grade', 'shake', 'animation',
                                       'contact', 'steering', 'radar', 'slope-target', 'drive-exit',
                                       'object-x', 'object-route', 'wipers'])
    ap.add_argument('--start-race', action='store_true')
    ap.add_argument('--preview', action='store_true')
    ap.add_argument('--game-over', action='store_true', help='check the preview after a last-life crash')
    ap.add_argument('--objects', action='store_true', help='compare traffic and train motion with the original')
    ap.add_argument('--section', type=int, choices=(1, 2, 3), default=1,
                    help='course section for --objects')
    ap.add_argument('--budget', type=int, default=1_300_000_000, help='with --preview or --game-over, host instructions')
    ap.add_argument('--climb', action='store_true')
    ap.add_argument('--mode', choices=['f', 'fixed'], default='f')
    ap.add_argument('--tick', type=int, default=40_000, help='host instructions an IRQ0 tick')
    ap.add_argument('--near', action='store_true', help='the check of the objects near the car once a pass (near)')
    ap.add_argument('--scenery', action='store_true', help='off the road: the scenery\'s tables only in drawn runs (scenery)')
    ap.add_argument('--slow', type=int, help='the world run only, from the start: host instructions an IRQ0 tick (a slower machine than the original\'s --tick)')
    ap.add_argument('--floor', type=int, help="with --mode fixed, the frame's least ticks (port_substep_ticks; the host image's 6 unless set)")
    ap.add_argument('--crash', action='store_true', help='into a crash with up held, the car after the restart (crash)')
    ap.add_argument('--skid', action='store_true', help='keeps the original grip threshold and turn limit')
    ap.add_argument('--contact', action='store_true', help='holds the pass material for physics and restores the scene material')
    ap.add_argument('--radar', action='store_true', help='compares radar distance and signal with a full projection')
    ap.add_argument('--slope-target', action='store_true', help='checks a capped slope correction on later undrawn passes')
    ap.add_argument('--shake', action='store_true', help='the driving loop keeps the shake on the whole-pass clock')
    ap.add_argument('--animation', action='store_true', help='the car animation clocks advance once per whole pass')
    ap.add_argument('--wipers', action='store_true', help='the wiper sweeps once per pass and draws on each cockpit frame')
    ap.add_argument('--pause', type=int, default=300_000_000, help='with --crash, host instructions a pass runs before its pause is answered')
    ap.add_argument('--draw-all', action='store_true', help='with --mode fixed, every step drawn (a control)')
    a = ap.parse_args()
    keys = [tuple(x.split('=', 1)) for x in a.keys.split(',') if x]
    if a.game_over:
        return game_over(keys, a)
    if a.objects:
        return objects(keys, a)
    if a.crash:
        return crash(keys, a)
    if a.skid:
        return skid(keys, a)
    if a.contact:
        return contact(keys, a)
    if a.radar:
        return radar(keys, a)
    if a.slope_target:
        return slope_target(keys, a)
    if a.shake:
        return shake(keys, a)
    if a.animation:
        return animation(keys, a)
    if a.wipers:
        return wipers(keys, a)
    if a.scenery:
        return scenery(keys, a)
    if a.near:
        return near(keys, a)
    if a.climb:
        return climb(keys, a)
    if a.preview:
        return preview(keys, a)
    if a.start_race:
        return start_race(keys, a)
    o = run(keys, a.start, a.ticks, False, False, tick=a.tick)
    s = run(keys, a.start, a.ticks, True,
            a.plant if a.plant in ('clock', 'dash', 'level', 'long', 'contact', 'steering') else False,
            2 if a.mode == 'fixed' else 1,
            not a.draw_all, a.tick, a.floor, a.slow)
    per_pass = o['moved'] / max(o['passes'], 1)
    turn = o['turned'] / max(o['passes'], 1)
    bad = []
    if abs(s['passes'] - o['passes']) > 1:
        bad.append(f"the pass counter +{s['passes']} against the original's +{o['passes']}")
    if abs(s['clock'] - o['clock']) > 1:
        bad.append(f"the race clock +{s['clock']:.1f} s against the original's +{o['clock']:.1f} s")
    dist = abs(s['x'] - o['x']) + abs(s['z'] - o['z'])
    if dist > 3 * per_pass:
        bad.append(f'the position {dist} off, more than three passes of travel ({3 * per_pass:.0f})')
    dt = abs(s['trip'] - o['trip'])
    if dt > 3 * o['pass_trip'] + 0.01:
        bad.append(f"the trip +{s['trip']:.2f} tenths against the original's +{o['trip']:.2f}, more than "
                   f"three passes of it ({3 * o['pass_trip']:.2f})")
    dh = abs(S.signed(s['heading'] - o['heading'], 1 << 16))
    if dh > 2 * turn + 64:
        bad.append(f'the heading {dh} off, more than two passes of turn ({2 * turn:.0f}) + 64')
    print(f"original: {o['runs']} runs in {o['ticks']} ticks, passes +{o['passes']}, clock +{o['clock']:.1f} s")
    print(f"{'fixed step' if a.mode == 'fixed' else 'sub-stepped'}: {s['runs']} runs ({s['drawn']} drawn) in {s['ticks']} ticks, passes +{s['passes']}, clock +{s['clock']:.1f} s, "
          f"position {dist} off (a pass {per_pass:.0f}), heading {dh} off (a pass {turn:.0f}), "
          f"trip +{s['trip']:.2f} tenths against +{o['trip']:.2f}")
    tag = (' (fixed step)' if a.mode == 'fixed' else '') + (f' (floor {a.floor})' if a.floor is not None else '') \
        + (f' (slow {a.slow})' if a.slow else '') \
        + (f' (plant {a.plant})' if a.plant else '')
    if bad:
        print('SUBSTEP CHECK FAIL' + tag + ':\n  ' + '\n  '.join(bad))
        return 1
    print('SUBSTEP CHECK PASS' + tag)
    return 0


if __name__ == '__main__':
    sys.exit(main())
