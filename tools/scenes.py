"""Scene checks: what a route's last snapshot must show (P1, docs/phases.md gate 1).

RAM, VRAM and DAC equal between two runs prove a run repeats; they do not prove it ended in
the right scene. manifest/scenes.tsv says what each milestone's frame must hold, as stable
crops of the chained mode-13h frame (VRAM in DOSBox-X's chained layout, vga_png.py):

  hash   ROWS COLS SHA256: the crop's pixels, then the DAC triples of the colours it uses in
         ascending order, hash to SHA256 (the cockpit: the same on the start line, moving and
         with the view pitched, MEASURED on 14 frames; the steering wheel in it turns with
         the joystick, so each held position has its own, MEASURED on 15 make joy runs);
         The answer box under the code-wheel question: one hash on all 33 right-answer
         frames (make ref, make pace at 1,800 to 25,000 cycles), another on all 7 wrong ones;
  share  ROWS COLS C,C,...:F: at least the fraction F of the crop's pixels are one of the
         colour indices C (the sky band; the road just ahead of the bonnet).

ROWS and COLS are inclusive ranges `A-B`, comma-separated. The idea is Ultima Underworld's
tools/scenes.py (a scene table checked at every route's end); no code is shared.
"""
from __future__ import annotations

import csv
import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TABLE = ROOT / 'manifest/scenes.tsv'
W, H = 320, 200


def frame(vram: bytes) -> bytes:
    """The 320x200 chained mode-13h frame from a DOSBox-X VRAM capture (start 0)."""
    return bytes(vram[((a & ~3) << 2) | (a & 3)] for a in range(W * H))


def spans(text: str) -> list[int]:
    out = []
    for part in text.split(','):
        a, b = part.split('-')
        out += range(int(a), int(b) + 1)
    return out


def crop(pix: bytes, rows: str, cols: str) -> bytes:
    xs = spans(cols)
    return bytes(pix[y * W + x] for y in spans(rows) for x in xs)


def digest(c: bytes, dac: bytes) -> str:
    return hashlib.sha256(c + b''.join(dac[3 * k:3 * k + 3] for k in sorted(set(c)))).hexdigest()


def load(path: Path = TABLE) -> list[dict]:
    with path.open() as f:
        return list(csv.DictReader(f, delimiter='\t'))


def check(milestone: str, vram: bytes, dac: bytes, rows=None) -> list[str]:
    """Problems with the frame against the milestone's rows (none: the scene holds)."""
    rows = [r for r in (rows if rows is not None else load()) if r['milestone'] == milestone]
    if not rows:
        return [f'scene: no scene rows for {milestone}']
    pix = frame(vram)
    problems = []
    for r in rows:
        c = crop(pix, r['rows'], r['cols'])
        where = f"{r['name']} (rows {r['rows']}, columns {r['cols']})"
        if r['kind'] == 'hash':
            if digest(c, dac) != r['value']:
                problems.append(f'scene: {where} differs from its pinned hash')
        elif r['kind'] == 'share':
            colours, need = r['value'].split(':')
            want = {int(k) for k in colours.split(',')}
            got = sum(1 for p in c if p in want) / len(c)
            if got < float(need):
                problems.append(f'scene: {where}: {got:.2f} of the pixels in {sorted(want)}, '
                                f'not at least {need}')
        else:
            problems.append(f"scene: {where}: unknown kind {r['kind']!r}")
    return problems
