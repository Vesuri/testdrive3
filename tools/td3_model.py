# Adapted from AmigaXDev share/x86-translator/testport/tools/tp_model.py at e7cdb7c.
"""Test Drive 3's image model for the shared x86 translator (translator/port.py MODEL_NAMES).

One MZ, TD3.EXE, packed with EXEPACK: the model gives the translator the image the stub
unpacks (tools/unexepack.py, proved against the reference's entry dump by `make entry`),
never the packed file. No overlays, no loaded drivers. The root's code segments are the
paragraphs the static descent of `make inspect` (tools/inspect_disks.py, Census) reaches
from the real entry through relocated far transfers; the code ends where DGROUP (1BB7h)
begins. Image offsets are at load segment 0, the original's own numbering.

The executed starts (`executed`) leave out the packed file's own entry, the EXEPACK stub's
prologue at the MZ CS:IP (1D81:0010, image 1D820-1D841): it runs on the packed file's
bytes, which the unpacked image does not hold there, copies the stub up and returns far
to the copy (traced as its own code, module -). The runtime's EXEC (`RT_EXEC_EXEPACK`)
does the unpacking instead, checked byte for byte by tools/exepack_check.py. The span is
decoded from the packed file to its first RETF, not listed by hand.
"""

from __future__ import annotations

import csv
import functools
import sys
from dataclasses import dataclass, field
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / 'tools'))
import inspect_disks  # noqa: E402
import unexepack  # noqa: E402

REF = REPO / 'tmp/dos/configured/TD3'      # the installed and configured game (make dos-install)
RUNS = REPO / 'tmp/dos/runs'               # the reference runs (tools/dosref_run.py)
ROOT = 'TD3.EXE'
X86_SCOPE = [ROOT]
SCOPE = [ROOT]
OUT_OF_SCOPE: list[str] = []
DGROUP = 0x1BB7                            # the data group's link paragraph (source inventory)
CODE_END = DGROUP * 16


@dataclass
class Module:
    name: str
    data: bytes                            # the load image, unrelocated
    code_start: int
    link_seg: int
    fixups: list[int] = field(default_factory=list)   # image offsets of segment words

    @property
    def link_lo(self) -> int:
        return self.link_seg * 16

    @property
    def link_hi(self) -> int:
        return self.link_lo + len(self.data) - self.code_start

    def to_link(self, off: int) -> int:
        return self.link_lo + off - self.code_start

    def from_link(self, linear: int) -> int:
        return linear - self.link_lo + self.code_start


@dataclass
class CodeRange:
    name: str
    module: str
    lo: int
    hi: int
    base: int | None                       # None: the highest root code segment at or below

    def has(self, off: int) -> bool:
        return self.lo <= off < self.hi


@functools.lru_cache(maxsize=4)
def _unpacked(path: Path):
    image, relocs, (ip, cs, _sp, _ss), _ = unexepack.unpack(path.read_bytes())
    return bytes(image), list(relocs), (cs, ip)


def mz(path: Path):
    """(load image, [(offset, segment)] relocations, (CS, IP)) of the unpacked program."""
    return _unpacked(Path(path))


def module_path(name: str, ref: Path = REF) -> Path:
    return ref / name


def image_file(ref: Path = REF) -> bytes:
    return mz(ref / ROOT)[0]


@functools.lru_cache(maxsize=4)
def _code_segs(image: bytes) -> tuple[int, ...]:
    _, relocs, (cs, ip) = mz(REF / ROOT)
    c = inspect_disks.Census(image, relocs)
    c.run([(cs, ip)])
    return tuple(sorted({seg for seg, _ in c.insns.values()}))


def root_code_segs(image: bytes) -> list[int]:
    """The code segments the static descent reaches, as paragraphs at load segment 0."""
    return list(_code_segs(bytes(image)))


def code_ranges(ref: Path = REF) -> list[CodeRange]:
    return [CodeRange(ROOT, ROOT, 0, CODE_END, None)]


def load_modules(ref: Path = REF) -> dict[str, Module]:
    image, rels, _ = mz(ref / ROOT)
    return {ROOT: Module(ROOT, image, 0, 0, sorted(s * 16 + o for o, s in rels))}


def entry(ref: Path = REF) -> int:
    _, _, (cs, ip) = mz(ref / ROOT)
    return cs * 16 + ip


def runs(patterns: str = '') -> list[Path]:
    return sorted(p / 'trace' for p in RUNS.glob(patterns or '*')
                  if (p / 'trace/summary.txt').exists())


@functools.lru_cache(maxsize=4)
def packed_prologue(path: Path = REF / ROOT) -> frozenset[int]:
    """The instruction starts of the packed file's entry up to its first RETF, at image
    offsets (the stub's prologue, run in place before it moves itself)."""
    import capstone
    raw = Path(path).read_bytes()
    words = memoryview(raw[:28]).cast('H')
    header, ip, cs = words[4] * 16, words[10], words[11]
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_16)
    out = set()
    for i in md.disasm(raw[header + cs * 16 + ip:header + cs * 16 + ip + 0x100], cs * 16 + ip):
        out.add(i.address)
        if i.mnemonic == 'retf':
            return frozenset(out)
    raise ValueError(f'{path}: no RETF in the packed entry\'s first 256 bytes')


def executed(traces: list[Path]) -> dict[str, set[int]]:
    out: dict[str, set[int]] = {}
    for t in traces:
        for f in t.glob('executed-*.bin'):
            out.setdefault(f.name[9:-4], set()).update(i for i, b in enumerate(f.read_bytes()) if b)
    if ROOT in out:
        out[ROOT] -= packed_prologue()
    return out


def residency(path: Path) -> list[tuple[int, int, str, int]]:
    with path.open() as f:
        return [(int(r['first_para'], 16) * 16, (int(r['last_para'], 16) + 1) * 16, r['module'],
                 int(r['module_offset'], 16)) for r in csv.DictReader(f)]
