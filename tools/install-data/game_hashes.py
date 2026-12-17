#!/usr/bin/env python3
# Adapted from Comanche tools/install-data/hashes.py at 52b582b (manifest/references.tsv).
"""Emit the DOS installer's file allowlist from the pinned manifests."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]


def main():
    source = ROOT / 'tmp/dos/configured'
    rows = []
    for manifest in ('dos-installed', 'dos-configured'):
        for line in (ROOT / f'manifest/{manifest}.sha256').read_text().splitlines():
            digest, name = line.split(maxsplit=1)
            path = source / name
            # The generated table includes only file names, lengths and hashes.
            # Its inputs have been verified by the Makefile recipe.
            sha = ','.join(f'0x{byte:02x}' for byte in bytes.fromhex(digest))
            rows.append(f'    {{0, "{path.name}", {path.stat().st_size}UL, {{{sha}}}}},')
    Path(sys.argv[1]).write_text('\n'.join(rows) + '\n')


if __name__ == '__main__':
    main()
