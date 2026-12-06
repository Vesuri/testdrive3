#!/usr/bin/env python3
"""The code-wheel answer for a route, derived from the game's own comparison table.

The reference keeps the original's copy protection and answers it by script (design "Copy
protection"). The answer is byte-derived, so it is never committed: answer() runs the route
up to the question with a placeholder answer and a snapshot at the comparison loop
(01EE:2459, image 04339), reads the question's table from the snapshot and decodes it:
character k = FFh - nibble-swap(DS:8DB9 + si + k), k = 1..4, si from the routine's
[bp-0Ah] (source inventory, "Copy protection"). The question is chosen at random, but a
deterministic route at fixed cycles always gets the same one.

script(template, answer) writes a route script with the template's `@ANSWER@` replaced by
the answer's keys. A run that takes the right-answer path passes 0000:0182 (the caller's
`mov byte [0088h], 1`); RIGHT_SNAPSHOT names a snapshot there for runs to require.
"""
from __future__ import annotations

import re
import tempfile
from pathlib import Path

import dosref_run

ROOT = Path(__file__).resolve().parent.parent
COMPARE = 0x04339
RIGHT = 0x00182
RIGHT_SNAPSHOT = f'right@TD3.EXE+{RIGHT:05X}'
ALLOWED = set(b'.0123456789')                  # the keys the question accepts (01EE:2498)
TRACE_ENV = dict(DOSREF_TRACE='1', DOSREF_ROOT='TD3.EXE', DOSREF_DATE='1991-08-02',
                 DOSREF_IMAGE_BYTES='165744', DOSREF_TRACE_DIR='trace')
AUTOEXEC = ['c:', 'cd \\td3', 'loadfix -a td3']


class Fail(Exception):
    pass


def script(template: Path, answer: str, out: Path, stop_after_answer=False) -> Path:
    lines = template.read_text().splitlines()
    k = next((i for i, l in enumerate(lines) if '@ANSWER@' in l), None)
    if k is None:
        raise Fail(f'CODE WHEEL / NO @ANSWER@ LINE IN {template.name}')
    lines[k] = lines[k].replace('@ANSWER@', ' '.join(answer))
    if stop_after_answer:
        lines = lines[:k + 1] + ['delay 1000', 'done']
    out.write_text('\n'.join(lines) + '\n')
    return out


def decode(snapshot: Path) -> str:
    regs = dict(re.findall(r'(\w+)=([0-9a-fA-F]+)', (snapshot / 'regs.txt').read_text()))
    ram = (snapshot / 'ram.bin').read_bytes()
    ds, ss, bp = (int(regs[r], 16) for r in ('ds', 'ss', 'bp'))
    if int(regs['ip'], 16) != 0x2459:
        raise Fail('CODE WHEEL / THE SNAPSHOT IS NOT AT THE COMPARISON')

    def word(seg, off):
        a = seg * 16 + (off & 0xffff)
        return ram[a] | ram[a + 1] << 8
    si = word(ss, bp - 0x0a)
    table = [ram[ds * 16 + ((0x8db9 + si + k) & 0xffff)] for k in range(1, 5)]
    answer = bytes(0xff - (((t & 0x0f) << 4) | (t >> 4)) for t in table)
    if not set(answer) <= ALLOWED:
        raise Fail(f'CODE WHEEL / THE DECODED ANSWER HAS KEYS THE QUESTION REFUSES: {answer!r}')
    return answer.decode()


def answer(template: Path, cycles: str, extra_env: dict | None = None) -> str:
    """Runs the route to the question and returns the decoded answer (extra_env: the run's
    further DOSREF_ settings, such as the poll gate of a host reference, which moves the
    timing and with it the question)."""
    with tempfile.TemporaryDirectory(dir=ROOT / 'tmp') as tmp:
        probe = script(template, '0000', Path(tmp) / 'question.script', stop_after_answer=True)
        env = dict(TRACE_ENV, **(extra_env or {}), DOSREF_SNAPSHOTS=f'cmp@TD3.EXE+{COMPARE:05X}')
        status, rd = dosref_run.run('code-wheel', c_from=ROOT / 'tmp/dos/configured',
                                    autoexec=AUTOEXEC, script=probe, cycles=cycles,
                                    time_limit_ms=60_000, cpu_seconds=600, wall_seconds=1200,
                                    extra_env=env)
    snap = rd / 'trace/snap-cmp'
    if status != 0 or not snap.is_dir():
        raise Fail(f'CODE WHEEL / THE ROUTE DID NOT REACH THE COMPARISON ({rd.relative_to(ROOT)})')
    return decode(snap)
