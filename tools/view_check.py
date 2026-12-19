#!/usr/bin/env python3
"""Exercise the original F5, F10 and F9 controls with a fixed replay clock."""
from __future__ import annotations

import math
from itertools import groupby

import substep_probe as S
import uc as U
from substep_check import StepClock


PLAYER = (0x9CA9, 0x9F29, 0xA1A9, 0xA56F, 0xA6AF, 0xA7EF, 0xA92F, 0xAA6F)
REPLAY_RING = 0x105B0 + 0x0AAD0 + 0x020D


class Fail(Exception):
    pass


class Drive:
    def __init__(self):
        keys = [('@15000', 'enter'), ('@16500', 'enter'), ('@19000', 'a'),
                ('@19300', 'a'), ('@19600', 'a')]
        keys += [(f'@{tick}', 'up') for tick in range(20000, 26001, 150)]
        self.m = S.Machine(keys, 400, 40_000)
        self.h = self.m.h
        self.clock = StepClock(self.m)
        self.clock.DRAW_TICKS = 3
        self.mode = self.writes = 0
        self.reads = []
        self.frames = []
        self.live = None
        self.watch_return = self.legacy_pitch = False
        self.steer_on_return = False
        self.cockpit_frame = None
        self.orbit_plant = None
        self.watch_orbit_geometry = False
        self.orbit_geometry = []
        self.saved_view_draw = None
        self.saved_view_active = None
        self.watch_opponent = False
        self.opponent_frames = []
        self.opponent_drawn = False

        @U.CODE_CB
        def read_record(*_):
            self.reads.append((self.m.get(0x16D0, 2), self.player()))
            if self.watch_opponent:
                # Keep the recorded car and move it across the view 200
                # world units closer to the camera than the player.
                x, z, _, _, _, height, *_ = self.player()
                self.m.put(0xA571, 2, (x + 20 * (len(self.reads) - 3)) & 0x7FFF)
                self.m.put(0xA6B1, 2, (z - 200) & 0x3FFF)
                self.m.put(0xA7F1, 2, height)
                self.m.put(0xA931, 2, 0)
                self.m.put(0xAA71, 2, 0)

        @U.CODE_CB
        def write_record(*_):
            self.writes += 1

        @U.CODE_CB
        def view(*_):
            if (self.m.get(0x9441, 1) and
                    not self.h.mem(self.h.syms['port_substep_omit'], 1)[0]):
                step = self.h.mem(self.h.syms['steps'], 1)[0]
                if self.legacy_pitch and len(self.reads) == 2:
                    a, b = (entry[1][-1] >> 8 for entry in self.reads)
                    old = (a + int(S.signed(b - a, 256) * ((step + 1) % 10) / 10)) & 255
                    self.m.put(0xAA70, 1, old)
                self.frames.append((len(self.reads), step, self.m.get(0x944E, 2),
                                    self.m.get(0x9457, 2), self.m.get(0x9459, 2), self.player()))

        @U.CODE_CB
        def before_view(*_):
            if self.m.get(0x9468, 1) == 1:
                self.live = self.player()
                if self.watch_opponent:
                    self.m.put(0x16D4, 1, 1)  # hold the selected F10 heading
                    self.m.put(0x9461, 1, 0)
                    self.m.put(0x9462, 1, 128)

        @U.CODE_CB
        def after_view(*_):
            if self.live is not None and self.live != self.player():
                self.bad_restore = True
            self.live = None

        @U.CODE_CB
        def answer_replay_completed(*_):
            if self.watch_return and len(self.reads) == 3:
                self.key('enter')
                if self.steer_on_return:
                    self.key('left+')
                self.h.key_fill()

        @U.CODE_CB
        def after_copy(*_):
            if (self.watch_return and self.cockpit_frame is None and len(self.reads) == 3 and
                    not self.m.get(0x9441, 1) and self.m.get(0x8A, 2) == 1):
                self.cockpit_frame = self.h.guest(0xA0000, 320 * 200)
            if self.opponent_drawn and 1 <= len(self.reads) <= 5:
                frame = self.h.guest(0xA0000 + 16 * 320, (112 - 16) * 320)
                self.opponent_frames.append(red_width(frame))
            self.opponent_drawn = False

        @U.CODE_CB
        def orbit_origin(*_):
            if self.orbit_plant == 'scale' and self.native_byte('port_substep_view_draw'):
                for name in ('camera_dx', 'camera_dz'):
                    addr = self.h.syms[name]
                    offset = int.from_bytes(self.h.mem(addr, 2), 'big', signed=True)
                    self.h.e.write(addr, (offset // 2).to_bytes(2, 'big', signed=True))
            if self.orbit_plant == 'origin':
                self.saved_view_draw = self.native_byte('port_substep_view_draw')
                self.set_native_byte('port_substep_view_draw', 0)

        @U.CODE_CB
        def orbit_projection(*_):
            if self.saved_view_draw is not None:
                self.set_native_byte('port_substep_view_draw', self.saved_view_draw)
                self.saved_view_draw = None

        @U.CODE_CB
        def mesh_select(*_):
            if self.orbit_plant == 'mesh' and self.h.r('d3') & 0xFFFF == 0:
                self.saved_view_active = self.native_byte('port_substep_view_active')
                self.set_native_byte('port_substep_view_active', 0)

        @U.CODE_CB
        def mesh_selected(*_):
            if self.saved_view_active is not None:
                self.set_native_byte('port_substep_view_active', self.saved_view_active)
                self.saved_view_active = None

        @U.CODE_CB
        def geometry(*_):
            if self.watch_opponent:
                self.opponent_drawn = (self.m.get(0x9468, 1) == 1
                                       and not self.native_byte('port_substep_omit'))
            if (not self.watch_orbit_geometry or not self.m.get(0x9441, 1)
                    or self.native_byte('port_substep_omit')):
                return
            world = tuple(self.m.get(off, 2) for off in (0x9450, 0x9452))
            projection = tuple(self.m.get(off, 2) for off in (0x9457, 0x9459))
            radius = math.hypot(*(S.signed(p - 4 * a, 65536)
                                  for p, a in zip(projection, self.player())))
            zoom = self.m.get(0x9462, 1)
            self.orbit_geometry.append((radius, zoom, world, projection, self.m.get(0xB32F, 2)))

        for label, callback in (('T_0C00F', read_record), ('T_0BD60', write_record),
                                ('T_1576C', view), ('T_156CF', before_view),
                                ('T_07B01', after_view), ('T_0190C', answer_replay_completed),
                                ('T_07B4A', after_copy), ('T_14EA3', orbit_origin),
                                ('T_156D2', orbit_projection), ('T_132B7', mesh_select),
                                ('T_132CE', mesh_selected), ('T_11472', geometry)):
            addr = self.h.syms[label]
            self.h.e.hook_range(U.HOOK_CODE, callback, addr, addr)
            self.h.e.drop_blocks(addr, addr + 2)

    def player(self):
        return tuple(self.m.get(off, 2) for off in PLAYER)

    def native_byte(self, name):
        return self.h.mem(self.h.syms[name], 1)[0]

    def set_native_byte(self, name, value):
        self.h.e.write(self.h.syms[name], bytes([value]))

    def setup(self, checkpoint, mode, plant=None):
        self.m.restore(checkpoint)
        self.mode = mode
        self.h.e.write(self.h.syms['port_substep'], bytes([mode]))
        self.h.e.write(self.h.syms['port_substep_ticks'], b'\0')
        if plant:
            self.h.e.write(self.h.syms[plant], b'\0')
        self.reads.clear()
        self.frames.clear()
        self.orbit_geometry.clear()
        self.writes = 0
        self.bad_restore = False
        self.live = None

    def passes(self, count):
        for _ in range(count * (10 if self.mode == 2 else 1)):
            try:
                self.clock.step()
            except SystemExit as error:
                pc = self.h.r('pc')
                at = nearest_label(self.h.syms, pc)
                raise Fail(f'{error} at {at} in mode {self.mode}, after {len(self.reads)} replay reads') from error

    def key(self, name):
        self.h.press(name)

    def chase(self, checkpoint, mode, plant=None):
        self.setup(checkpoint, mode, plant)
        self.key('f5')
        self.passes(2)
        if self.m.get(0x9441, 1) != 1 or self.m.get(0x9468, 1):
            raise Fail('F5 did not open the chase view')
        self.key('up+')
        self.passes(6)
        self.key('up-')
        if self.m.get(0x9462, 1) != 16:
            raise Fail('F5 did not reach the closest zoom')
        # Turn through FFh -> 00h with the actual left key.
        self.m.put(0x9461, 1, 0xC0)
        self.key('left+')
        self.passes(2)
        self.frames.clear()
        self.passes(8)
        frames = self.frames[:]
        self.key('left-')
        self.key('f5')
        self.passes(2)
        if self.m.get(0x9441, 1) != 0:
            raise Fail('F5 did not return to the cockpit')
        return frames

    def recording(self, checkpoint, plant=None):
        self.setup(checkpoint, 2, plant)
        self.passes(2)
        if self.writes != 2:
            raise Fail(f'replay wrote {self.writes} records in two passes')

    def far_chase_start(self, checkpoint):
        self.setup(checkpoint, 0)
        self.key('f5')
        self.passes(2)
        self.key('down+')
        self.passes(10)
        self.key('down-')
        self.passes(1)
        if self.m.get(0x9462, 1) != 248:
            raise Fail('F5 did not reach the farthest zoom')
        return self.m.save()

    def far_chase(self, checkpoint, mode, plant=None):
        self.setup(checkpoint, mode)
        self.orbit_plant = plant
        self.watch_orbit_geometry = True
        self.key('left+')
        self.passes(5)
        self.key('left-')
        self.orbit_plant = None
        self.watch_orbit_geometry = False
        return self.orbit_geometry[:]

    def open_replay(self, checkpoint, mode):
        self.setup(checkpoint, mode)
        self.key('f10')
        self.advance_records(1)
        if self.m.get(0x9468, 1) != 1:
            raise Fail('F10 did not open the replay')
        return self.m.save()

    def advance_records(self, count):
        target = len(self.reads) + count
        for _ in range(count + 3):
            self.passes(1)
            if len(self.reads) >= target:
                break
        if len(self.reads) != target:
            raise Fail(f'F10 decoded {len(self.reads)} records at target {target} in mode {self.mode}')

    def replay_opponent(self, checkpoint, mode, plant=None):
        self.setup(checkpoint, mode)
        self.opponent_frames.clear()
        self.watch_opponent = True
        self.orbit_plant = plant
        self.advance_records(6)
        self.watch_opponent = False
        self.orbit_plant = None
        return self.opponent_frames[:]

    def replay(self, checkpoint, mode, plant=None):
        self.setup(checkpoint, mode, plant)
        self.advance_records(13)
        self.key('f9')
        self.passes(2)
        reads = len(self.reads)
        self.passes(4)
        if len(self.reads) != reads or not self.m.get(0xB688, 1):
            raise Fail('F9 did not hold the replay on the same record')
        self.key('left+')
        self.passes(2)
        start_orbit = len(self.frames)
        self.passes(8)
        orbit = self.frames[start_orbit:]
        self.key('left-')
        self.passes(2)
        self.key('down+')
        self.passes(1)
        start_zoom = len(self.frames)
        self.passes(4)
        zoom = self.frames[start_zoom:]
        self.key('down-')
        if len(self.reads) != reads:
            raise Fail('F10 camera controls advanced the paused replay')
        self.key('f9')
        self.advance_records(8)
        if self.m.get(0xB688, 1):
            raise Fail('F9 did not resume the replay')
        if self.bad_restore:
            raise Fail('a drawn pose escaped into the replay state')
        return self.reads[:], self.frames[:], orbit, zoom

    def replay_tail(self, checkpoint, mode, plant=None, *, legacy_pitch=False, steer=False):
        self.setup(checkpoint, mode, plant)
        self.watch_return = True
        self.legacy_pitch = legacy_pitch
        self.steer_on_return = steer
        self.cockpit_frame = None
        pos = self.m.get(0x16D2, 2)
        markers = []
        for _ in range(2048):
            pos = (pos - 2) & 0xFFF
            if self.h.guest(REPLAY_RING + pos, 2) == b'\xff\xff':
                markers.append(pos)
                if len(markers) == 3:
                    break
        if len(markers) != 3:
            raise Fail('could not locate the last three recorded poses')
        # Exercise the original pitch decoder with two gentle pitches of
        # opposite sign. Position, heading and the replay end stay recorded.
        for marker, pitch in zip(markers[1:], (16, -16)):
            off = REPLAY_RING + ((marker + 10) & 0xFFF)
            data = pitch.to_bytes(2, 'big', signed=True)
            self.h.e.write(S.H.TOP - (off + 1), data)
        self.m.put(0x16D0, 2, markers[-1])
        for _ in range(40):
            self.clock.waits = []
            self.m.run_pass(budget=5_000_000, instruction_clock=False)
            if self.cockpit_frame is not None:
                break
            if not self.clock.waits:
                # The cockpit reload can return directly to the next head.
                for _ in range(self.clock.DRAW_TICKS):
                    self.m.post_tick()
        self.watch_return = self.legacy_pitch = False
        self.steer_on_return = False
        if (self.cockpit_frame is None or len(self.reads) != 3 or
                self.m.get(0x9468, 1) or self.m.get(0xEA24, 1)):
            raise Fail('the Replay Completed dialog did not return to the cockpit')
        return self.reads[:], self.frames[:], self.cockpit_frame


def differences(angles):
    return [S.signed(b - a, 0x100) for a, b in zip(angles, angles[1:])]


def nearest_label(symbols, pc):
    address, name = max((a, n) for n, a in symbols.items() if n.startswith('T_') and a <= pc)
    return f'{name}+{pc - address:x}'


def check_chase(original, fixed, view='F5'):
    base = differences([f[2] >> 8 for f in original])
    smooth = differences([f[2] >> 8 for f in fixed])
    if (len(base) != 7 or not all(d > 0 for d in base) or
            len({f[3:5] for f in fixed}) < 40 or not smooth or min(smooth) < 0 or
            max(smooth) > 4 or abs(sum(smooth) - sum(base)) > max(base) * 2):
        raise Fail(f'{view} camera did not interpolate, original turns {base}, fixed range '
                   f'{(min(smooth), max(smooth)) if smooth else None}')


def check_zoom(original, fixed):
    samples = [{f[3:5] for f in frames} for frames in (original, fixed)]
    if len(samples[0]) != 4 or len(samples[1]) < 18:
        raise Fail(f'F10 zoom did not interpolate ({len(samples[0])} original positions, '
                   f'{len(samples[1])} fixed positions)')


def check_orbit(frames):
    errors = []
    for _, _, yaw, x, z, pose in frames:
        angle = yaw * math.tau / 65536
        dx = S.signed(x - 4 * pose[0], 65536)
        dz = S.signed(z - 4 * pose[1], 65536)
        errors.append(abs(dx * math.cos(angle) - dz * math.sin(angle)))
    error = max(errors)
    if error > 1:
        raise Fail(f'close orbit moved sideways by {error:.2f} projection units')
    return error


def check_far_geometry(original, fixed):
    if len(original) < 5 or len(fixed) < 30 or any(f[1] != 248 for f in original + fixed):
        raise Fail('the far orbit fixture did not draw both arms at maximum zoom')
    control_error = max(abs(radius - zoom * 16) for radius, zoom, *_ in original)
    error = max(abs(radius - zoom * 16) for radius, zoom, *_ in fixed)
    # Each original axis rounds the sine to eight bits and truncates the
    # product, <32 projection units per axis at maximum zoom.
    if not 0 < control_error < 46 or error > 2:
        raise Fail(f'far orbit drew at the wrong radius (error {error:.2f}, original {control_error:.2f})')
    for _, _, world, projection, _ in fixed:
        if any((coordinate & 0x3FFF) != point >> 2
               for coordinate, point in zip(world, projection)):
            raise Fail('scenery selection and projection used different camera positions')
    control_counts = {mesh for *_, mesh in original}
    fixed_counts = {mesh for *_, mesh in fixed}
    if len(fixed_counts) != 1 or min(fixed_counts) <= max(control_counts):
        raise Fail(f'zoomed-out player used the reduced mesh ({fixed_counts}, original {control_counts})')
    return error, control_counts, fixed_counts


def red_width(frame):
    # The two red pens in the fixture's opponent mesh. The crop excludes
    # the title, and measuring continuous spans excludes dithered fields.
    return max((sum(1 for _ in span)
                for start in range(0, len(frame), 320)
                for red, span in groupby(frame[start:start + 320], lambda pixel: pixel in (4, 12))
                if red), default=0)


def check_opponent(original, fixed):
    if len(original) != 5 or len(fixed) < 40 or min(original) < 20:
        raise Fail('the F10 opponent fixture did not draw both replay arms')
    if min(fixed) < min(original) - 8 or max(fixed) > max(original) + 8:
        raise Fail(f'F10 opponent left its expected width ({min(fixed)}–{max(fixed)} pixels, '
                   f'original {min(original)}–{max(original)})')


def check_pitch(reads, frames):
    def slope(word):
        code = S.signed(word >> 8, 256)
        return math.copysign(2 ** -abs(code), code) if code else 0

    first, second = (slope(record[1][-1]) for record in reads[:2])
    values = {slope(f[-1][-1]) for f in frames if f[0] == 2}
    low, high = sorted((first, second))
    if low >= 0 or high <= 0 or len(values) < 3 or min(values) < low or max(values) > high:
        raise Fail('replay mesh pitch left the interval between the decoded slopes')


def check_cockpit(original, fixed):
    # The shifter and the gauge backing pixels are both below the replay
    # viewport. Allow small needle/steering differences at the resumed tick.
    for x0, x1, y0, y1 in ((245, 305, 123, 173), (62, 202, 136, 195)):
        pixels = [y * 320 + x for y in range(y0, y1) for x in range(x0, x1)]
        matches = sum(original[i] == fixed[i] for i in pixels)
        if matches < 0.98 * len(pixels) or len({original[i] for i in pixels}) < 16:
            raise Fail(f'first cockpit frame differs in dashboard region at {x0},{y0} '
                       f'({matches / len(pixels):.1%} match)')


def check_replay_dashboard(drive, history):
    m, h = drive.m, drive.h
    page_seen = []

    @U.CODE_CB
    def select_backing_page(*_):
        # Reproduce the driver page left selected in the A1200/040 run.
        m.put(0x009A, 2, 1)
        m.put(0xBCF4, 1, 1)
        m.put(0xBD3C, 2, m.get(0xBD42, 2))
        if plant:
            drive.set_native_byte('port_substep_cockpit', 0)

    @U.CODE_CB
    def after_clear(*_):
        page_seen.append(m.get(0xBD3C, 2))
        drive.set_native_byte('port_substep_cockpit', 1)

    _, _, original = drive.replay_tail(history, 0, steer=True)
    if m.get(0xE512, 1) != 0:
        raise Fail('the whole-pass control did not draw the left steering wheel')

    hooks = []
    for label, callback in (('T_0BE5E', select_backing_page), ('T_0BE65', after_clear)):
        at = h.syms[label]
        hooks.append(h.e.hook_range(U.HOOK_CODE, callback, at, at))
        h.e.drop_blocks(at, at + 2)

    def check():
        page_seen.clear()
        _, _, fixed = drive.replay_tail(history, 2, steer=True)
        if m.get(0xE512, 1) != 0 or len(page_seen) != 1:
            raise Fail('the replay fixture missed the dialog or the left steering wheel')
        try:
            check_cockpit(original, fixed)
        except Fail as error:
            raise Fail(f'replay dialog overwrote the dashboard backing: {error}') from error
        if page_seen[0] != m.get(0xBD40, 2):
            raise Fail('the replay dialog did not clear the visible page')

    try:
        plant = False
        check()
        plant = True
        expect_failure(check, 'replay dialog overwrote the dashboard backing')
    finally:
        for hook in hooks:
            h.e.unhook(hook)


def mixed(a, b, phase):
    lengths = (0x8000, 0x4000, 0x10000, 0x8000, 0x4000, 0x10000)
    return tuple((x + int(S.signed(y - x, length) * phase / 10)) % length
                 for x, y, length in zip(a, b, lengths))


def check_replay(original, fixed, frames):
    if fixed != original:
        raise Fail('replay did not decode the same record sequence as the original')
    interiors = 0
    for read, step, _, _, _, pose in frames:
        if read < 2:
            continue
        previous, current = fixed[read - 2][1][:6], fixed[read - 1][1][:6]
        if pose[:6] == current:
            continue  # the pause holds the latest record
        if pose[:6] != mixed(previous, current, (step + 1) % 10):
            raise Fail(f'replay drew the wrong intermediate position at record {read}, step {step}')
        interiors += pose[:6] != previous
    if interiors < 10:
        raise Fail(f'replay drew only {interiors} intermediate positions')
    return interiors


def expect_failure(run, message):
    try:
        run()
    except Fail as error:
        if message in str(error):
            print(f'view check plant caught: {error}', flush=True)
            return
        raise
    raise Fail(f'plant escaped: {message}')


class CloseOrbit:
    def __init__(self, drive):
        self.d = drive
        self.m, self.h = drive.m, drive.h
        self.callbacks = []
        for label, probe in (('T_10907', self.sprite), ('T_1090F', self.sprite_column),
                             ('T_14706', self.wheel), ('T_1474D', self.wheel_span),
                             ('T_07B4A', self.frame)):
            callback = U.CODE_CB(lambda *_, probe=probe: probe())
            self.callbacks.append(callback)
            addr = self.h.syms[label]
            self.h.e.hook_range(U.HOOK_CODE, callback, addr, addr)
            self.h.e.drop_blocks(addr, addr + 2)
        self.watching = False

    def sprite(self):
        if self.watching:
            self.angle = self.h.r('d2') & 0xFFFF
            if self.m.get(0xB98C, 1) == 4 and 32 <= self.angle >> 5 < 288:
                self.moon = self.angle >> 5

    def sprite_column(self):
        if self.watching:
            angle = self.angle
            if self.plant == 'sprite':
                rotated = ((angle << 3) | (angle >> 13)) & 0xFFFF
                self.h.e.reg_write(U.M68K['d2'], ((rotated << 8) | (rotated >> 8)) & 0xFFFF)
            self.bad_columns += (self.h.r('d2') & 0xFFFF) != angle >> 5
            self.fractional_columns += bool(angle & 31)

    def wheel(self):
        if not self.watching or self.h.r('a4') & 0xFFFF:
            return
        get = self.m.get
        radius = get(0xBA75, 2) // 2
        if radius < 12:
            return
        centre = S.signed(get(0xBA50, 2), 65536) + radius
        row = min(centre - 1, get(0xBA45, 2) - 1)
        if row < 0 or abs(row + 0.5 - centre) >= radius:
            return
        point = self.h.r('d3') & 0xFFFF
        x = get(0x4A38 + point, 2) / 32
        cosine = ((self.h.r('d5') & 0xFFFF) ^ 0x7FFF) / 65536
        half = math.sqrt(radius ** 2 - (row + 0.5 - centre) ** 2) * cosine
        if half < 5 or x - half < 0 or x + half >= 320:
            return
        line = get(0x9086, 2) * 16 + get(0xB887 + 2 * row, 2)
        marker = 228 + self.wheel_draws % 4
        self.pending_wheel = (line, math.floor(x - half + 0.5), math.floor(x + half + 0.5),
                              marker, get(0xBA65, 2))
        self.m.put(0xBA65, 2, marker * 257)
        if self.plant == 'wheel':
            self.d.set_native_byte('port_substep_road_active', 0)

    def wheel_span(self):
        if not self.watching or self.pending_wheel is None:
            return
        line, left, right, marker, pen = self.pending_wheel
        self.pending_wheel = None
        self.m.put(0xBA65, 2, pen)
        if self.plant == 'wheel':
            self.d.set_native_byte('port_substep_road_active', 1)
        span = bytes([marker])
        pixels = self.h.guest(line, 320)
        self.width_error = max(self.width_error, abs(pixels.count(marker) - (right - left)),
                               abs(pixels.find(span) - left), abs(pixels.rfind(span) + 1 - right))
        self.wheel_draws += 1

    def frame(self):
        if self.watching and self.moon is not None:
            left = self.moon - 8
            self.moons += 1
            self.missing_moons += not any(
                14 in self.h.guest(0xA0000 + 320 * y + left, 17)
                for y in range(16, 52))
            self.moon = None

    def run(self, checkpoint, replay=False, plant=None):
        self.d.setup(checkpoint, 2)
        self.d.key('f9' if replay else 'f5')
        self.d.passes(2)
        self.d.key('up+')
        self.d.passes(6)
        self.d.key('up-')
        if self.m.get(0x9462, 1) != 16:
            raise Fail('the close sprite and wheel fixture missed minimum zoom')
        self.m.put(0x9461, 1, 0xEC)
        self.d.key('left+')
        self.d.passes(1)
        self.plant = plant
        self.moon = self.pending_wheel = None
        self.wheel_draws = self.width_error = 0
        self.moons = self.missing_moons = self.bad_columns = self.fractional_columns = 0
        self.watching = True
        self.d.passes(4)
        self.watching = False
        self.d.key('left-')
        if self.moons < 6 or self.fractional_columns < 30 or self.wheel_draws < 8:
            raise Fail('the close orbit did not draw the moon, fractional sprites and near wheels')
        if self.missing_moons or self.bad_columns:
            raise Fail(f'fractional sprite projection lost the moon in {self.missing_moons} '
                       f'of {self.moons} frames and misplaced {self.bad_columns} sprite columns')
        if self.width_error > 2:
            raise Fail(f'close wheel span was off by {self.width_error} pixels')
        return self.moons, self.wheel_draws, self.width_error


def main():
    d = Drive()
    start = d.m.save()
    original = d.chase(start, 0)
    fixed = d.chase(start, 2)
    check_chase(original, fixed)
    error = check_orbit(fixed)
    print(f'F5: {len(fixed)} drawn poses over eight passes, {error:.2f} units of close-orbit error',
          flush=True)
    planted_chase = d.chase(start, 2, 'port_substep_view')
    expect_failure(lambda: check_chase(original, planted_chase), 'F5 camera did not interpolate')
    expect_failure(lambda: check_orbit(planted_chase), 'close orbit moved sideways')

    far = d.far_chase_start(start)
    original_far = d.far_chase(far, 0)
    error, base_polygons, fixed_polygons = check_far_geometry(original_far, d.far_chase(far, 2))
    print(f'F5: far orbit radius error {error:.2f}, player mesh {base_polygons} -> {fixed_polygons} polygons',
          flush=True)
    for plant, reason in (('scale', 'wrong radius'), ('origin', 'different camera positions'),
                          ('mesh', 'reduced mesh')):
        expect_failure(lambda: check_far_geometry(original_far, d.far_chase(far, 2, plant)), reason)

    d.recording(start)
    expect_failure(lambda: d.recording(start, 'port_substep_replay_clock'), 'records in two passes')
    d.open_replay(start, 2)
    # Both playback arms use the very same recorded drive and decoded start.
    history = d.open_replay(start, 0)
    original, _, original_orbit, original_zoom = d.replay(history, 0)
    fixed, frames, orbit, zoom = d.replay(history, 2)
    check_chase(original_orbit, orbit, 'F10')
    check_orbit(orbit)
    check_zoom(original_zoom, zoom)
    count = check_replay(original, fixed, frames)
    print(f'F10: {len(fixed)} original records and {count} intermediate poses, with F9 pause/resume',
          flush=True)
    planted, planted_frames, planted_orbit, planted_zoom = d.replay(history, 2, 'port_substep_view')
    expect_failure(lambda: check_replay(original, planted, planted_frames),
                   'replay drew only 0 intermediate positions')
    expect_failure(lambda: check_chase(original_orbit, planted_orbit, 'F10'),
                   'F10 camera did not interpolate')
    expect_failure(lambda: check_zoom(original_zoom, planted_zoom), 'F10 zoom did not interpolate')

    original_opponent = d.replay_opponent(history, 0)
    opponent = d.replay_opponent(history, 2)
    check_opponent(original_opponent, opponent)
    print(f'F10: close opponent stayed within {min(opponent)}–{max(opponent)} pixels '
          f'across {len(opponent)} draws', flush=True)
    expect_failure(lambda: check_opponent(original_opponent, d.replay_opponent(history, 2, 'scale')),
                   'F10 opponent left its expected width')

    _, _, original_cockpit = d.replay_tail(history, 0)
    tail, frames, cockpit = d.replay_tail(history, 2)
    check_pitch(tail, frames)
    check_cockpit(original_cockpit, cockpit)
    print('F10: the mesh pitch stays between the recorded slopes and the first cockpit frame restores the dashboard',
          flush=True)
    tail, frames, _ = d.replay_tail(history, 2, legacy_pitch=True)
    expect_failure(lambda: check_pitch(tail, frames), 'replay mesh pitch left the interval')
    _, _, cockpit = d.replay_tail(history, 2, 'port_substep_cockpit')
    expect_failure(lambda: check_cockpit(original_cockpit, cockpit), 'first cockpit frame differs')
    check_replay_dashboard(d, history)
    print('F10: the left steering wheel and instruments survive the replay dialog clear', flush=True)

    close = CloseOrbit(d)
    for replay in (False, True):
        moons, wheels, error = close.run(history if replay else start, replay)
        print(f'F{10 if replay else 5}: moon visible in all {moons} close draws, '
              f'{wheels} wheel spans within {error} pixels of the ellipse', flush=True)
    expect_failure(lambda: close.run(start, plant='sprite'), 'fractional sprite projection')
    expect_failure(lambda: close.run(start, plant='wheel'), 'close wheel span was off')
    print('VIEW CHECK PASS')


if __name__ == '__main__':
    try:
        main()
    except Fail as error:
        raise SystemExit(f'VIEW CHECK FAIL: {error}')
