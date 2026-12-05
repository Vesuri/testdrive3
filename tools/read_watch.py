#!/usr/bin/env python3
"""The copy-protection read watch (open work item 1, source inventory "Copy protection"):
make read-watch.

Right-answer routes from disposable copies of the configured tree, at fixed 25,000 cycles,
with the shared trace's read watch on the flag bytes DS:0088-0089 (TD3.EXE+1BBF8-1BBF9,
DOSREF_READ_WATCH) and its code reads (DOSREF_CODE_READS), and snapshots at the first two
departures from the main select screen to a drive (sel1, sel2: the flag read at 00206):
  third-car  a drive, Esc and Y, the car changed to the third (the Pininfarina Mythos), a
             second drive: DS:0AFA (the car index, MEASURED) is 0 at sel1 and 2 at sel2;
  play-disk  a drive, Esc and Y, the play-disk drive selection (C:, after D: and back), its
             catalogue, a second drive: the catalogue's opens of every car's .LST file come
             between sel1 and sel2.
The files each route writes (the trace's write events) are WRITES: the car change rewrites
PLAYDISK.DAT, the play-disk route writes nothing.
READ WATCH PASS needs, on each route: both snapshots and the route's own signal; every read
of DS:0088-0089 from a known site (READERS, the inventory's table, or the EXEPACK stub moving
the image); the question asked once (03DA9 read once) and both drives' loop reads (07BBD);
no code reader reading more than CODE_WORDS distinct targets in executed paragraphs (a
checksum would), the stub's read of its own header (1D83A) excepted; TD3.EXE never opened
as a file. --plant checks that an unknown reader, a second question, a code reader over the
limit, an open of TD3.EXE, the car unchanged, a catalogue not scanned and a write the route
does not make each fail.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import sys
from pathlib import Path

import code_wheel
import dosref_run

ROOT = Path(__file__).resolve().parent.parent
CYCLES = 'fixed 25000'
DGROUP = 0x2C12
FLAG, AGAIN = 0x1BBF8, 0x1BBF9        # DS:0088 (right answer), DS:0089 (the wheel to ask again)
STUB = ('-', 0x38DAE)                 # the EXEPACK stub moving the image (its own copy, no module)
READERS = {                           # target -> reading instructions (TD3.EXE image offsets)
    FLAG: {0x00206, 0x0027B, 0x00621, 0x00673, 0x00758, 0x00799, 0x03DA9, 0x07BBD,
           0x086F6, 0x088AC, 0x0969D},
    AGAIN: {0x04046},
}
QUESTION, LOOP = 0x03DA9, 0x07BBD
LOOP_READS = 500                      # both drives: about 290 a drive on these routes (MEASURED)
CODE_WORDS = 8
HEADER_READER = 0x1D83A
CAR = 0x0AFA
CATALOGUE = ('CCERV.LST', 'CDIAB.LST', 'CMYTH.LST')
SNAPS = 'sel1@TD3.EXE+00206#1,sel2@TD3.EXE+00206#1'
WRITES = {'third-car': {'PLAYDISK.DAT'}, 'play-disk': set()}


class Fail(Exception):
    pass


def run(name: str, answer: str):
    route = code_wheel.script(ROOT / f'tools/dos/{name}.script', answer,
                              ROOT / f'tmp/dos/{name}.script')
    env = dict(code_wheel.TRACE_ENV, DOSREF_READ_WATCH=f'TD3.EXE+{FLAG:05X}-{AGAIN:05X}',
               DOSREF_CODE_READS='1', DOSREF_SNAPSHOTS=SNAPS)
    status, rd = dosref_run.run(name, c_from=ROOT / 'tmp/dos/configured',
                                autoexec=code_wheel.AUTOEXEC, script=route, cycles=CYCLES,
                                time_limit_ms=120_000, cpu_seconds=900, wall_seconds=1800,
                                extra_env=env)
    if status != 0:
        raise Fail(f'READ WATCH / {name} ended with status {status} ({rd.relative_to(ROOT)})')
    return rd


def rows(path: Path) -> list[dict]:
    with path.open() as f:
        return list(csv.DictReader(f))


def events(rd: Path) -> list[list[str]]:
    with gzip.open(rd / 'trace/events.csv.gz', 'rt') as f:
        return [line.rstrip('\n').split(',', 4) for line in f][1:]


def snap_icount(rd: Path, name: str) -> int:
    for line in (rd / 'dosbox-x.log').read_text(errors='replace').splitlines():
        if f'DOSREF: snapshot {name} at icount ' in line:
            return int(line.rsplit(' ', 1)[1])
    raise Fail(f'READ WATCH / SNAPSHOT {name} NOT TAKEN ({rd.relative_to(ROOT)})')


def check_reads(watch: list[dict], code: list[dict], evs: list[list[str]]):
    counts = {}
    for r in watch:
        site = (r['reader_module'], int(r['reader_offset'], 16))
        target = int(r['target_offset'], 16)
        if r['target_module'] != 'TD3.EXE' or target not in READERS:
            raise Fail(f'READ WATCH / A READ OUTSIDE THE FLAGS: {r}')
        if site != STUB and (site[0] != 'TD3.EXE' or site[1] not in READERS[target]):
            raise Fail(f'READ WATCH / AN UNKNOWN READER OF {target:05X}: {site[0]}+{site[1]:05X}')
        counts[site[1]] = counts.get(site[1], 0) + int(r['count'])
    if counts.get(QUESTION) != 1:
        raise Fail(f'READ WATCH / THE QUESTION READ THE FLAG {counts.get(QUESTION, 0)} TIMES, NOT ONCE')
    if counts.get(LOOP, 0) < LOOP_READS:
        raise Fail(f'READ WATCH / ONLY {counts.get(LOOP, 0)} DRIVING-LOOP READS, NOT {LOOP_READS}')
    targets = {}
    for r in code:
        targets.setdefault((r['reader_module'], r['reader_offset']), set()).add(r['target_offset'])
    for (m, off), t in targets.items():
        if len(t) > CODE_WORDS and not (m == 'TD3.EXE' and int(off, 16) == HEADER_READER):
            raise Fail(f'READ WATCH / {m}+{off} READS {len(t)} TARGETS IN CODE, OVER {CODE_WORDS}')
    for e in evs:
        if e[1] == 'open' and e[4].split(' ', 1)[0].upper() == 'TD3.EXE':
            raise Fail('READ WATCH / TD3.EXE OPENED AS A FILE')
    return counts


def check_third_car(rd: Path, evs):
    got = []
    for s in ('sel1', 'sel2'):
        ram = (rd / f'trace/snap-{s}/ram.bin').read_bytes()
        got.append(ram[DGROUP * 16 + CAR])
    if got != [0, 2]:
        raise Fail(f'READ WATCH / third-car: DS:{CAR:04X} = {got} at sel1, sel2, NOT [0, 2]')


def check_play_disk(rd: Path, evs):
    a, b = snap_icount(rd, 'sel1'), snap_icount(rd, 'sel2')
    opened = {e[4].split(' ', 1)[0] for e in evs if e[1] == 'open' and a < int(e[0]) < b}
    missing = [f for f in CATALOGUE if f not in opened]
    if missing:
        raise Fail(f'READ WATCH / play-disk: THE CATALOGUE DID NOT OPEN {", ".join(missing)}')


ROUTES = {'third-car': check_third_car, 'play-disk': check_play_disk}


def check_writes(name: str, evs):
    got = {e[4].split(' ', 1)[0] for e in evs if e[1] == 'write'}
    if got != WRITES[name]:
        raise Fail(f'READ WATCH / {name}: WROTE {sorted(got)}, NOT {sorted(WRITES[name])}')


def check(name: str, rd: Path):
    for s in ('sel1', 'sel2'):
        if not (rd / f'trace/snap-{s}').is_dir():
            raise Fail(f'READ WATCH / {name}: SNAPSHOT {s} NOT TAKEN ({rd.relative_to(ROOT)})')
    evs = events(rd)
    ROUTES[name](rd, evs)
    check_writes(name, evs)
    return check_reads(rows(rd / 'trace/read-watch.csv'), rows(rd / 'trace/code-reads.csv'), evs)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--plant', action='store_true', help='also run the planted defects')
    a = ap.parse_args()
    answer = code_wheel.answer(ROOT / 'tools/dos/drive.script', CYCLES)
    done = {}
    for name in ROUTES:
        rd = run(name, answer)
        counts = check(name, rd)
        done[name] = rd
        sites = ', '.join(f'{k:05X}' for k in sorted(counts))
        print(f'{name}: every flag read from a known site ({sites}), the question once, '
              f'{counts[LOOP]} loop reads, no checksum reader, TD3.EXE not opened, writes '
              f'{sorted(WRITES[name]) or "none"} '
              f'({rd.relative_to(ROOT)})')
    if a.plant:
        rd = done['third-car']
        watch, code, evs = (rows(rd / 'trace/read-watch.csv'), rows(rd / 'trace/code-reads.csv'),
                            events(rd))
        row = dict(watch[-1])
        plants = {
            'an unknown reader': lambda: check_reads(
                watch + [dict(row, reader_offset='0x12345')], code, evs),
            'a second question': lambda: check_reads(
                watch + [dict(row, reader_offset=f'0x{QUESTION:05x}', count='1')], code, evs),
            'a code reader over the limit': lambda: check_reads(watch, code + [
                dict(reader_module='TD3.EXE', reader_offset='0x01000', target_module='TD3.EXE',
                     target_offset=f'0x{0x2000 + 2 * k:05x}', width='2', count='1')
                for k in range(CODE_WORDS + 1)], evs),
            'an open of TD3.EXE': lambda: check_reads(watch, code, evs + [
                ['1', 'open', 'TD3.EXE', '0x1a7ba', 'TD3.EXE ok=1 handle=5 mode=00']]),
            'the car unchanged (the play-disk route)': lambda: check_third_car(done['play-disk'], None),
            'a catalogue not scanned (the third-car route)': lambda: check_play_disk(rd, evs),
            'a write the route does not make (the car change against the play-disk route)':
                lambda: check_writes('play-disk', evs),
        }
        for what, f in plants.items():
            try:
                f()
            except Fail as e:
                print(f'planted {what}: failed as it must ({e})')
            else:
                raise Fail(f'READ WATCH / THE PLANTED DEFECT PASSED: {what}')
    print('READ WATCH PASS -', ', '.join(str(r.relative_to(ROOT)) for r in done.values()))


if __name__ == '__main__':
    try:
        main()
    except (Fail, code_wheel.Fail) as e:
        sys.exit(f'READ WATCH FAIL: {e}')
