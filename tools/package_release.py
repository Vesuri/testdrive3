#!/usr/bin/env python3
# Adapted from Ultima Underworld tools/package_release.py at be7b027 (manifest/references.tsv).
"""Create the pre-alpha Amiga LHA archive (LH5), deterministic.

    python3 tools/package_release.py build/package/Td3.exe build/package

  build/package/TestDrive3-<version>.lha   the drawer `TestDrive3` with Td3, ReadMe

The members are an explicit allowlist; none may equal an original: every hash of the
manifests that pin the owner's archive, floppy images, their files, the installed and
configured tree and the unpacked executables. The archive holds translated game code, so
it stays under ignored build/ and is never committed.
"""
import argparse
from pathlib import Path
import _amigaxdev  # noqa: F401  (puts AmigaXDev's pylib on the path)
from amigaxdev import release

ROOT = Path(__file__).resolve().parent.parent
ORIGINAL_LISTS = [f'manifest/{n}.sha256' for n in (
    'originals', 'dos-disks', 'dos-disk-files', 'dos-installed', 'dos-configured',
    'dos-unpacked')]
ORIGINAL_HASHES = {line.split()[0] for name in ORIGINAL_LISTS
                   for line in (ROOT / name).read_text().splitlines() if line.strip()}
PREFIX = 'TestDrive3'
STAMP = release.dos_stamp(2026, 12, 6)
ICONS = ROOT / 'release/icons'


def archive_name(version):
    return f'TestDrive3-{version}.lha'


def members(executable):
    return {
        'Td3': Path(executable).read_bytes(),
        'ReadMe': (ROOT / 'release/ReadMe').read_bytes(),
        'ReadMe.info': release.template_icon(ICONS, 'readme.info.b64'),
    }


def package(files, output_directory, version):
    release.refuse_originals(files, ORIGINAL_HASHES)
    return release.write(Path(output_directory) / archive_name(version),
                         release.archive(PREFIX, files, release.template_icon(ICONS, 'drawer.info.b64'), STAMP),
                         refuse_overwrite=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('executable', type=Path)
    parser.add_argument('output_directory', type=Path)
    parser.add_argument('--plant-original', action='store_true',
                        help='a plant: add the configured TD3.CFG as a member, which must be refused')
    args = parser.parse_args()
    version = (ROOT / 'VERSION').read_text().strip()
    files = members(args.executable)
    if args.plant_original:
        files['TD3.CFG'] = (ROOT / 'tmp/dos/configured/TD3/TD3.CFG').read_bytes()
    archive = package(files, args.output_directory, version)
    print(f'{archive}: {len(files)} drawer contents plus drawer icon, {archive.stat().st_size} bytes')


if __name__ == '__main__':
    main()
