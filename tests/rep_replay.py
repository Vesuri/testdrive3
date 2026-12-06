# Adapted from Ultima Underworld tests/rep_replay.py at be7b027 (manifest/references.tsv), which copied it from Wing Commander 2's.
# Adapted for Test Drive III: only the reader of trace/rep.csv. This port's host references have
# no REP slices (DOSREF_REP_CHUNKS recorded none), so tests/host_run.py requires the list empty
# and the diagnostic REP image (Replay, host_image) is left out until a reference has one.
"""DOSBox-X restarts a REP instruction when its cycle slice ends (trace/rep.csv,
DOSREF_REP_CHUNKS), so an interrupt taken inside one lands at a slice boundary; a host
lockstep would have to replay those boundaries at the REP's poll point."""
import csv
from dataclasses import dataclass
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from translator import emit  # noqa: E402

FIELDS = ('module', 'offset', 'service', 'hits', 'cx', 'si', 'di',
          'end_cx', 'end_si', 'end_di', 'restart')


@dataclass(frozen=True)
class Chunk:
    label: str
    service: int
    hits: int
    start: tuple
    end: tuple
    restart: bool


def read(trace):
    """The REP slices of trace/rep.csv (which must exist, with its schema)."""
    path = trace / 'rep.csv'
    if not path.exists():
        raise ValueError('required REP metadata is missing')
    result = []
    with path.open() as f:
        rows = csv.DictReader(f)
        if tuple(rows.fieldnames or ()) != FIELDS:
            raise ValueError('REP metadata schema differs')
        for r in rows:
            values = [int(r[k], 0) for k in FIELDS[1:]]
            off, service, hits, cx, si, di, end_cx, end_si, end_di, restart = values
            if min(values) < 0 or max(values[3:9]) > 65535 or restart not in (0, 1):
                raise ValueError(f'invalid REP metadata: {r}')
            if end_cx > cx or restart and not 0 < end_cx < cx:
                raise ValueError(f'invalid REP progress: {r}')
            result.append(Chunk(emit.label(r['module'], off), service, hits,
                                (cx, si, di), (end_cx, end_si, end_di), bool(restart)))
    return result
