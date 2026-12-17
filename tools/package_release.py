#!/usr/bin/env python3
# Adapted from Ultima Underworld tools/package_release.py at be7b027 (manifest/references.tsv).
"""Create the deterministic Test Drive III alpha installer archive (LH5).

    python3 tools/package_release.py build/package/Td3.exe build/package

  build/package/TestDrive3-<version>.lha   the `TestDrive3 Install` drawer

The members are an explicit allowlist; none may equal an original: every hash of the
manifests that pin the owner's archive, floppy images, their files, the installed and
configured tree and the unpacked executables. The archive holds translated game code, so
it stays under ignored build/ and is never committed.
"""
import argparse
from pathlib import Path
from tempfile import mkdtemp
import _amigaxdev  # noqa: F401  (puts AmigaXDev's pylib on the path)
from amigaxdev import release

ROOT = Path(__file__).resolve().parent.parent
ORIGINAL_LISTS = [f'manifest/{n}.sha256' for n in (
    'originals', 'dos-disks', 'dos-disk-files', 'dos-installed', 'dos-configured',
    'dos-unpacked', 'donor-sound', 'donor-files')]
ORIGINAL_HASHES = {line.split()[0] for name in ORIGINAL_LISTS
                   for line in (ROOT / name).read_text().splitlines() if line.strip()}
PREFIX = 'TestDrive3 Install'
STAMP = release.dos_stamp(2026, 12, 17)
VERSION = (ROOT / 'VERSION').read_text().strip()
DATE = '17.12.2026'
ICONS = ROOT / 'release/icons'


def archive_name(version):
    return f'TestDrive3-{version}.lha'


def members(executable):
    files = {
        'Td3': Path(executable).read_bytes(),
        'Td3InstallData': (ROOT / 'build/install-data/Td3InstallData.exe').read_bytes(),
        'Td3InstallTD2': (ROOT / 'build/install-data/Td3InstallTD2.exe').read_bytes(),
        'Install': (ROOT / 'release/Install').read_bytes(),
        'Install.info': release.installer_icon(ICONS, 'Test Drive III', require=(b'PRETEND=FALSE\0',)),
        'TestDrive3.inf': release.installer_icon(ICONS, 'Test Drive III', game=True),
        'ReadMe': (ROOT / 'release/ReadMe').read_bytes(),
        'ReadMe.info': release.template_icon(ICONS, 'readme.info.b64'),
        'LICENSE.LGPL.txt': (ROOT / 'tools/install-data/COPYING.LIB').read_bytes(),
    }
    for name, label in (('Td3', 'Test Drive III'), ('Td3InstallData', 'Td3InstallData'),
                        ('Td3InstallTD2', 'Td3InstallTD2')):
        if not files[name].startswith(b'\0\0\x03\xf3') or ver(label) not in files[name]:
            raise ValueError(f'{name} is not a HUNK for version {VERSION} ({DATE})')
    if ver('Install') not in files['Install'] or f'Version {VERSION} ({DATE})'.encode() not in files['ReadMe']:
        raise ValueError('Install and ReadMe must match the release version and date')
    return files


def ver(label):
    return f'$VER: {label} {VERSION} ({DATE})'.encode()


def check_extracted(directory, files):
    expected = {f'{PREFIX}/{name}': data for name, data in files.items()}
    expected[f'{PREFIX}.info'] = release.template_icon(ICONS, 'drawer.info.b64')
    release.check_extracted_names(directory, expected)
    for name, data in expected.items():
        if (directory / name).read_bytes() != data:
            raise ValueError(f'extracted member differs from its input: {name}')


def package(files, output_directory, version):
    release.refuse_originals(files, ORIGINAL_HASHES)
    out = Path(output_directory) / archive_name(version)
    data = release.archive(PREFIX, files, release.template_icon(ICONS, 'drawer.info.b64'), STAMP)
    if out.exists():
        if out.read_bytes() == data:
            return out
        replaced = ROOT / '.replaced'
        replaced.mkdir(exist_ok=True)
        out.rename(Path(mkdtemp(prefix='td3-release-', dir=replaced)) / out.name)
    return release.write(out, data, refuse_overwrite=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('executable', type=Path)
    parser.add_argument('output_directory', type=Path)
    parser.add_argument('--check-extracted', type=Path)
    parser.add_argument('--plant-original', action='store_true',
                        help='a plant: add the configured TD3.CFG as a member, which must be refused')
    args = parser.parse_args()
    files = members(args.executable)
    if args.check_extracted:
        check_extracted(args.check_extracted, files)
        print('PACKAGE MEMBERS PASS')
        return
    if args.plant_original:
        files['TD3.CFG'] = (ROOT / 'tmp/dos/configured/TD3/TD3.CFG').read_bytes()
    archive = package(files, args.output_directory, VERSION)
    print(f'{archive}: {len(files)} drawer contents plus drawer icon, {archive.stat().st_size} bytes')


if __name__ == '__main__':
    main()
