#!/usr/bin/env python3
"""Exercise the original F5, F10 and F9 controls with a fixed replay clock."""
from __future__ import annotations

import math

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
        self.cockpit_frame = None

        @U.CODE_CB
        def read_record(*_):
            self.reads.append((self.m.get(0x16D0, 2), self.player()))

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

        @U.CODE_CB
        def after_view(*_):
            if self.live is not None and self.live != self.player():
                self.bad_restore = True
            self.live = None

        @U.CODE_CB
        def answer_replay_completed(*_):
            if self.watch_return and len(self.reads) == 3:
                self.key('enter')
                self.h.key_fill()

        @U.CODE_CB
        def after_copy(*_):
            if (self.watch_return and self.cockpit_frame is None and len(self.reads) == 3 and
                    not self.m.get(0x9441, 1) and self.m.get(0x8A, 2) == 1):
                self.cockpit_frame = self.h.guest(0xA0000, 320 * 200)

        for label, callback in (('T_0C00F', read_record), ('T_0BD60', write_record),
                                ('T_1576C', view), ('T_156CF', before_view),
                                ('T_07B01', after_view), ('T_0190C', answer_replay_completed),
                                ('T_07B4A', after_copy)):
            addr = self.h.syms[label]
            self.h.e.hook_range(U.HOOK_CODE, callback, addr, addr)
            self.h.e.drop_blocks(addr, addr + 2)

    def player(self):
        return tuple(self.m.get(off, 2) for off in PLAYER)

    def setup(self, checkpoint, mode, plant=None):
        self.m.restore(checkpoint)
        self.mode = mode
        self.h.e.write(self.h.syms['port_substep'], bytes([mode]))
        self.h.e.write(self.h.syms['port_substep_ticks'], b'\0')
        if plant:
            self.h.e.write(self.h.syms[plant], b'\0')
        self.reads.clear()
        self.frames.clear()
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

    def replay_tail(self, checkpoint, mode, plant=None, *, legacy_pitch=False):
        self.setup(checkpoint, mode, plant)
        self.watch_return = True
        self.legacy_pitch = legacy_pitch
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
    print('VIEW CHECK PASS')


if __name__ == '__main__':
    try:
        main()
    except Fail as error:
        raise SystemExit(f'VIEW CHECK FAIL: {error}')
