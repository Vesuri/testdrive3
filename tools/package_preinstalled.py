#!/usr/bin/env python3
# Adapted from Ultima Underworld tools/package_preinstalled.py at 6df60a9 (manifest/references.tsv).
"""Pack an installed TestDrive3 drawer as an LHA archive for the owner's own A1200.

    python3 tools/test_release_installer.py "build/package/x/TestDrive3 Install" td2 \
        --keep tmp/preinstalled/TestDrive3
    python3 tools/package_preinstalled.py tmp/preinstalled/TestDrive3 dist

  dist/TestDrive3-<version>-preinstalled.lha   TestDrive3.info and TestDrive3/

The drawer is the one real Installer 43 installed from the release in FS-UAE (the release
installer test's --keep; make preinstalled chooses Test Drive II's sounds), with its drawer icon
beside it (TestDrive3.info). Packed as the release is (amigaxdev.release: LH5, level-0 headers,
sorted members, the release's DOS stamp); extracted, it gives TestDrive3.info and TestDrive3/
in place.

The archive holds the installed game files and Test Drive II's samples, original material: it is
for the owner's own copy only and is never published or committed (dist/ is ignored). An
earlier archive that differs moves to .replaced/.
"""
import argparse
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _amigaxdev  # noqa: F401,E402  (puts AmigaXDev's pylib on the path)
from amigaxdev import release  # noqa: E402
from package_release import STAMP  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
# What Install leaves in the drawer (release/Install), besides data/'s game files.
REQUIRED = ('TestDrive3.info', 'ReadMe', 'ReadMe.info', 'data/Td3', 'data/TD3.EXE', 'data/TD3.CFG')


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('drawer', type=Path, help='the installed TestDrive3 drawer, its .info beside it')
    parser.add_argument('output_directory', type=Path)
    args = parser.parse_args()
    drawer, icon = args.drawer, args.drawer.with_name(args.drawer.name + '.info')
    files = {str(p.relative_to(drawer)): p.read_bytes() for p in sorted(drawer.rglob('*'))
             if p.is_file() and p.suffix != '.uaem'}
    missing = [n for n in REQUIRED if n not in files]
    if missing or not icon.is_file():
        raise SystemExit(f'not an installed TestDrive3 drawer: missing {missing or [icon.name]}')
    left = [n for n in files if 'Install' in n.split('/')[0]]
    if left:
        raise SystemExit(f'the install left its staging behind: {left[:3]}')
    version = (ROOT / 'VERSION').read_text().strip()
    out = args.output_directory / f'TestDrive3-{version}-preinstalled.lha'
    data = release.archive(drawer.name, files, icon.read_bytes(), STAMP)
    if out.exists():
        if out.read_bytes() == data:
            print(f'{out}: unchanged')
            return
        moved = ROOT / '.replaced' / f'{out.stem}-{int(out.stat().st_mtime)}{out.suffix}'
        moved.parent.mkdir(exist_ok=True)
        shutil.move(str(out), str(moved))
    args.output_directory.mkdir(parents=True, exist_ok=True)
    release.write(out, data, refuse_overwrite=True)
    print(f'{out}: {drawer.name}.info and {len(files)} files under {drawer.name}/, {out.stat().st_size} bytes')


if __name__ == '__main__':
    main()
