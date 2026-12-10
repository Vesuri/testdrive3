#!/usr/bin/env python3
# Adapted from Ultima Underworld tools/package_preinstalled.py at 6df60a9 (manifest/references.tsv).
"""Pack the installed and configured game with the Amiga program, for the owner's own A1200.

    python3 tools/package_preinstalled.py build/package/Td3.exe build/package

  build/package/TestDrive3-<version>-preinstalled.lha   TestDrive3.info and TestDrive3/: the
      configured TD3 tree (tmp/dos/configured/TD3, every file checked against
      manifest/dos-installed.sha256 and dos-configured.sha256), Td3, ReadMe and ReadMe.info

The DOS README is left out: AmigaDOS names are case-insensitive, so it and the port's ReadMe
would be one file, and the game does not read it. Packed as the pre-alpha archive is
(amigaxdev.release: LH5, level-0 headers, sorted members, its DOS stamp); extracted, it gives a
drawer to run Td3 in.

The archive holds the installed game files, original material: it is for the owner's own copy
only, stays under ignored build/ and is never published or committed. An earlier archive that
differs moves to .replaced/.
"""
import argparse
import hashlib
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _amigaxdev  # noqa: F401,E402  (puts AmigaXDev's pylib on the path)
from amigaxdev import release  # noqa: E402
from package_release import ICONS, PREFIX, STAMP, members  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
TREE = ROOT / 'tmp/dos/configured/TD3'
PINS = [ROOT / 'manifest/dos-installed.sha256', ROOT / 'manifest/dos-configured.sha256']
LEFT_OUT = {'README'}


def pinned():
    want = {}
    for pins in PINS:  # the configured TD3.CFG replaces the installed one
        for line in pins.read_text().splitlines():
            if line.strip():
                digest, name = line.split(None, 1)
                want[name.strip().split('/', 1)[1]] = digest
    return want


def tree_files():
    want = pinned()
    found = {p.name for p in TREE.iterdir() if p.is_file()}
    if found != set(want):
        raise SystemExit(f'{TREE}: not the pinned tree: extra {sorted(found - set(want))}, '
                         f'missing {sorted(set(want) - found)}')
    files = {}
    for name, digest in sorted(want.items()):
        data = (TREE / name).read_bytes()
        if hashlib.sha256(data).hexdigest() != digest:
            raise SystemExit(f'{TREE / name}: differs from its pin')
        if name not in LEFT_OUT:
            files[name] = data
    return files


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('executable', type=Path, help='the image without symbols (make package: build/package/Td3.exe)')
    parser.add_argument('output_directory', type=Path)
    parser.add_argument('--tag', help="a variant's name in the archive's (TestDrive3-<version>-<tag>-preinstalled.lha)")
    args = parser.parse_args()
    files = tree_files()
    port = members(args.executable)
    clash = {n.lower() for n in files} & {n.lower() for n in port}
    if clash:
        raise SystemExit(f'names the Amiga would take as one: {sorted(clash)}')
    files.update(port)
    version = (ROOT / 'VERSION').read_text().strip()
    tag = f'-{args.tag}' if args.tag else ''
    out = args.output_directory / f'{PREFIX}-{version}{tag}-preinstalled.lha'
    data = release.archive(PREFIX, files, release.template_icon(ICONS, 'drawer.info.b64'), STAMP)
    if out.exists():
        if out.read_bytes() == data:
            print(f'{out}: unchanged')
            return
        moved = ROOT / '.replaced' / f'{out.stem}-{int(out.stat().st_mtime)}{out.suffix}'
        moved.parent.mkdir(exist_ok=True)
        shutil.move(str(out), str(moved))
    release.write(out, data, refuse_overwrite=True)
    print(f'{out}: {PREFIX}.info and {len(files)} files under {PREFIX}/, {out.stat().st_size} bytes')


if __name__ == '__main__':
    main()
