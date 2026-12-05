#!/usr/bin/env python3
"""Install and configure Test Drive III with its own INSTALL.EXE and SETUP.EXE (`make dos-install`).

The disks' files (tmp/dos/inspect/disks, checked against manifest/dos-disk-files.sha256)
form one union A: directory: no name repeats and no disk has a label (source inventory).
C: starts empty except for C:\\COMMAND.COM, copied from DOSBox-X's Z: because INSTALL.EXE
runs `copy` through c:\\command.com. Every EXEPACK program runs under an explicit `loadfix -a` (filling only the low 64 KiB; TD3.EXE needs 556K free):
the stubs run as on a PC and fail when loaded below 64 KiB (the hidden A20 and LOADFIX
retries are off, tools/dosref_run.py).

Two independent installs must each end at the script's DONE (after INSTALLATION COMPLETE and
the C:\\TD3> prompt), be identical, and equal manifest/dos-installed.sha256. The configure step
(tools/dos/configure.script, the owner's choices) must reach DONE and write the TD3.CFG that
manifest/dos-configured.sha256 pins, changing nothing else. Negative controls: an install
without loadfix and an install whose A: lacks disk 3's files must both fail to reach DONE.
--pin writes the two manifests instead of checking them. Prints INSTALL PASS only when every
check holds; the configured tree is kept in tmp/dos/configured (previous one to .replaced/).
"""
from __future__ import annotations

import argparse
import shutil
import sys
import tempfile
from pathlib import Path

import dosref_run
from pins import ROOT, hashes, keep, manifest_text, pins

DISKS = ROOT / 'tmp/dos/inspect/disks'
SCRIPTS = ROOT / 'tools/dos'
INSTALLED = ROOT / 'manifest/dos-installed.sha256'
CONFIGURED = ROOT / 'manifest/dos-configured.sha256'
OUT = ROOT / 'tmp/dos/configured'
INSTALL_EXEC = ['copy z:\\command.com c:\\', 'a:', 'loadfix -a install']
CONFIGURE_EXEC = ['c:', 'cd \\td3', 'loadfix -a setup']
LIMITS = dict(time_limit_ms=120_000, cpu_seconds=300, wall_seconds=900)
CONTROL_LIMITS = dict(time_limit_ms=30_000, cpu_seconds=120, wall_seconds=600)


class Fail(Exception):
    pass


def union(dest: Path, drop_disk=None):
    """The disks' files in one directory, checked against their pins first."""
    want = pins(ROOT / 'manifest/dos-disk-files.sha256')
    if hashes(DISKS) != want:
        raise Fail('INSTALL / THE DISK FILES DIFFER FROM THEIR MANIFEST; run make inspect')
    dest.mkdir()
    for name in sorted(want):
        disk, file = name.split('/')
        if disk == drop_disk:
            continue
        if (dest / file).exists():
            raise Fail('INSTALL / A FILE NAME REPEATS ACROSS THE DISKS: ' + file)
        shutil.copyfile(DISKS / name, dest / file)
    return dest


def tree(c: Path):
    """The installed game's files: C:\\TD3 only (C:\\COMMAND.COM is DOSBox-X's)."""
    if not (c / 'TD3').is_dir():
        raise Fail('INSTALL / NO C:\\TD3 DIRECTORY')
    return {'TD3/' + k: v for k, v in hashes(c / 'TD3').items()}


def install(name, scratch, exec_lines=INSTALL_EXEC, drop_disk=None, limits=LIMITS):
    a = union(scratch / f'{name}-a', drop_disk)
    return dosref_run.run(name, a_from=a, autoexec=exec_lines,
                          script=SCRIPTS / 'install.script', **limits)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--pin', action='store_true', help='write the two manifests instead of checking')
    args = ap.parse_args()
    (ROOT / 'tmp').mkdir(exist_ok=True)
    scratch = Path(tempfile.mkdtemp(prefix='install-', dir=ROOT / 'tmp'))
    try:
        trees = []
        for k in (1, 2):
            status, rd = install(f'install{k}', scratch)
            if status != 0:
                raise Fail(f'INSTALL / install {k} ended with status {status} ({rd.relative_to(ROOT)})')
            trees.append((tree(rd / 'c'), rd))
        if trees[0][0] != trees[1][0]:
            diff = sorted(k for k in trees[0][0].keys() | trees[1][0].keys()
                          if trees[0][0].get(k) != trees[1][0].get(k))
            raise Fail('INSTALL / THE TWO INSTALLS DIFFER: ' + ', '.join(diff))
        installed, rd = trees[0]
        if args.pin:
            INSTALLED.write_text(manifest_text(installed))
        elif pins(INSTALLED) != installed:
            raise Fail('INSTALL / THE INSTALLED TREE DIFFERS FROM manifest/dos-installed.sha256')
        print(f'installed: {len(installed)} files in C:\\TD3, two installs identical')

        status, cd = dosref_run.run('configure', c_from=rd / 'c', autoexec=CONFIGURE_EXEC,
                                    script=SCRIPTS / 'configure.script', **LIMITS)
        if status != 0:
            raise Fail(f'INSTALL / configure ended with status {status} ({cd.relative_to(ROOT)})')
        configured = tree(cd / 'c')
        changed = {k: v for k, v in configured.items() if installed.get(k) != v}
        if set(installed) - set(configured):
            raise Fail('INSTALL / CONFIGURE REMOVED FILES: ' + ', '.join(sorted(set(installed) - set(configured))))
        if set(changed) != {'TD3/TD3.CFG'}:
            raise Fail('INSTALL / CONFIGURE CHANGED ' + ', '.join(sorted(changed)) + ', NOT ONLY TD3.CFG')
        if args.pin:
            CONFIGURED.write_text(manifest_text(changed))
        elif pins(CONFIGURED) != changed:
            raise Fail('INSTALL / TD3.CFG DIFFERS FROM manifest/dos-configured.sha256')
        print(f'configured: TD3.CFG {(cd / "c/TD3/TD3.CFG").read_bytes().hex(" ")}')

        controls = {
            'no loadfix': dict(exec_lines=['copy z:\\command.com c:\\', 'a:', 'install']),
            'disk 3 missing': dict(drop_disk='disk3'),
        }
        for what, kw in controls.items():
            status, nd = install('control-' + what.replace(' ', '-'), scratch, limits=CONTROL_LIMITS, **kw)
            if status == 0:
                raise Fail(f'INSTALL / NEGATIVE CONTROL PASSED: {what} ({nd.relative_to(ROOT)})')
            print(f'negative control failed as it must: {what} (status {status})')

        staged = scratch / 'configured'
        shutil.copytree(cd / 'c', staged)
        keep(staged, OUT)
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    print('INSTALL PINNED' if args.pin else 'INSTALL PASS', '- configured tree in', OUT.relative_to(ROOT))


if __name__ == '__main__':
    try:
        main()
    except Fail as e:
        print('INSTALL FAIL:', e, file=sys.stderr)
        sys.exit(1)
