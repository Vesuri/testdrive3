#!/usr/bin/env python3
# Adapted from Comanche tools/test_release_installer.py at 52b582b (manifest/references.tsv).
"""Exercise the extracted release in real Installer 43 with scripted answers.

    python3 tools/test_release_installer.py DRAWER [mode ...] [--keep DIR]

--keep copies the last mode's installed TestDrive3 drawer to DIR and its drawer icon beside
it (DIR.info), before any Workbench launch, for tools/package_preinstalled.py (as Ultima
Underworld's at 6df60a9)."""
import argparse
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
SHARED = Path.home() / '.local/share/amiga'
INSTALLER = Path(os.environ.get('INSTALLER43', SHARED / 'Installer43/Installer'))
WORKBENCH = Path(os.environ.get('WORKBENCH_ADF', SHARED / 'Workbenchv2.04rev37.67Workbench.adf'))
DOS = ROOT / 'tmp/dos/configured/TD3'
TD2 = ROOT / 'tmp/donor/td2-amiga/TestDrive2'
DOS_FILES = tuple(Path(line.split()[1]).name for name in ('dos-installed', 'dos-configured')
                  for line in (ROOT / f'manifest/{name}.sha256').read_text().splitlines())
SOUNDS = {Path(line.split()[1]).name: Path(line.split()[1]).relative_to('TestDrive2')
          for line in (ROOT / 'manifest/donor-files.sha256').read_text().splitlines()}
MODES = ('fresh', 'td2', 'keep', 'replace', 'bad-data', 'bad-td2', 'plant-icon')
SCORE = 'SCENE01.HI'


def replace_form(text, start, replacement):
    begin = text.index(start)
    depth = 0
    quoted = False
    i = begin
    while i < len(text):
        c = text[i]
        if quoted and c == '\\':
            i += 2
            continue
        if c == '"':
            quoted = not quoted
        elif not quoted:
            if c == '(':
                depth += 1
            elif c == ')':
                depth -= 1
                if not depth:
                    return text[:begin] + replacement + text[i + 1:]
        i += 1
    raise ValueError('unbalanced Installer form: ' + start)


def answer(text, form, variable, value):
    marker = f'(textfile (dest "DH2:asked-{variable}") (append "yes"))'
    return replace_form(text, form, f'({marker} (set #{variable} {value}))')


def script(content, mode):
    text = content.decode('ascii')
    text = replace_form(text, '(welcome)', '(if 0 (welcome))')
    text = replace_form(text, '(set #source', '(set #source "DH0:Release files")')
    text = text.replace('SYS:Utilities/MultiView', 'Execute DH0:ShowReadMe')
    text = answer(text, '(set #parent', 'parent', '"DH2:Installed games"')
    text = answer(text, '(set #replace-data\n', 'replace-data', int(mode != 'keep'))
    text = answer(text, '(set #dos\n', 'dos', '"DH2:DOS files"')
    text = answer(text, '(set #td2\n', 'td2', int(mode in ('td2', 'bad-td2')))
    text = answer(text, '(set #td2-source\n', 'td2-source', '"DH2:Donor files"')
    for case, start in (('bad-data', '(abort "The DOS game'),
                        ('bad-td2', '(abort "The selected samples')):
        text = replace_form(text, start,
                            f'((textfile (dest "DH2:{case}-refused") (append "yes")) (exit (quiet)))')
    if mode == 'plant-icon':
        assert '(setdefaulttool "data/Td3")' in text
        text = text.replace('(setdefaulttool "data/Td3")', '(setdefaulttool "Td3")')
    return replace_form(text, '(exit)\n', '(exit (quiet))').encode('ascii')


def contents(path):
    return {str(p.relative_to(path)): p.read_bytes()
            for p in path.rglob('*') if p.is_file() and not p.name.endswith('.uaem')}


def fixture(directory, archive, mode):
    boot = directory / 'boot'
    release = boot / 'Release files'
    shutil.copytree(archive, release)
    (release / 'Install').write_bytes(script((release / 'Install').read_bytes(), mode))
    shutil.copyfile(INSTALLER, boot / 'Installer')
    (boot / 's').mkdir()
    (boot / 'ShowReadMe').write_text('.key FILE/A\nEcho "<FILE>" >DH2:readme\n')
    (boot / 's/startup-sequence').write_text(
        'DH0:SetPatch QUIET\n'
        'DF0:C/Assign C: DF0:C\nDF0:C/Assign LIBS: DF0:Libs\n'
        'DF0:C/Assign ENV: RAM:\nDF0:C/Assign T: RAM:\n'
        'Path DH0: ADD\nStack 16384\nC:LoadWB\n'
        'DH0:Installer SCRIPT "DH0:Release files/Install" APPNAME TestDrive3 '
        'MINUSER NOVICE DEFUSER NOVICE NOPRETEND LOGFILE DH2:install.log >DH2:console\n'
        'Echo done >DH2:finished\n')
    shutil.copyfile(os.environ['SETPATCH'], boot / 'SetPatch')
    parent = directory / 'Installed games'
    parent.mkdir()
    (parent / 'unrelated').write_bytes(b'keep')
    source = directory / 'DOS files'
    shutil.copytree(DOS, source)
    if mode == 'bad-data':
        data = source / 'DATAB.DAT'
        bad = bytearray(data.read_bytes())
        bad[-1] ^= 1
        data.write_bytes(bad)
    if mode == 'td2':
        shutil.copytree(TD2, directory / 'Donor files')
    elif mode == 'bad-td2':
        shutil.copytree(DOS, directory / 'Donor files')
    existing = parent / 'TestDrive3/data'
    if mode in ('keep', 'replace', 'bad-data', 'bad-td2'):
        shutil.copytree(DOS, existing)
        catalogue = bytearray((existing / 'PLAYDISK.DAT').read_bytes())
        catalogue[0xA6] = 2
        (existing / 'PLAYDISK.DAT').write_bytes(catalogue + b'\0')
        (existing / SCORE).write_bytes(b'score fixture')
        (existing / 'Td3').write_bytes(b'previous executable')
        return contents(parent)
    return {}


def run_installer(directory):
    # The shared launcher owns the named preset, PID tracking and cleanup.
    command = r'''
set -eu
. amiga/env.sh
export FSUAE_RUN="$3" AMIGA_SETUP=a1200-030 SDL_AUDIODRIVER=dummy
mkdir -p "$FSUAE_RUN"
. "$FSUAE_COMMON"
td3_machine
WARP=1 SOUND=0 WINDOW=none
fsuae_options
trap 'fsuae_stop' EXIT
ulimit -t 120
fsuae_launch --hard_drive_0="$1/boot" --hard_drive_0_priority=10 \
  --hard_drive_2="$1" --floppy_drive_0="$2"
for ((i=0; i<360; i++)); do
    if [ -f "$1/finished" ]; then exit 0; fi
    kill -0 "$FSUAE_PID" 2>/dev/null || break
    sleep 1
done
exit 1
'''
    run_dir = os.path.relpath(directory / 'state', ROOT)
    result = subprocess.run(['/bin/bash', '-c', command, 'installer', str(directory), str(WORKBENCH), run_dir],
                            cwd=ROOT, capture_output=True, text=True)
    if result.returncode:
        raise ValueError(f'Installer did not complete. Logs in {directory}\n{result.stdout}\n{result.stderr}')


def workbench(installed, archive):
    log_path = installed.parent.parent / 'workbench.log'
    with log_path.open('w') as log:
        result = subprocess.run(
            ['python3', 'tools/gate_launch.py', 'amiga/debug.sh',
             str(ROOT / 'amiga/release_workbench.gdb'), str(archive / 'Td3')],
            cwd=ROOT, stdout=log, stderr=subprocess.STDOUT,
            env=dict(os.environ, TD3_WORKBENCH=str(installed), WINDOW='none',
                     SDL_AUDIODRIVER='dummy', SOUND='0'))
    tokens = ('TD3_WORKBENCH_PROJECT', 'TD3_TD2_OK')
    lines = log_path.read_text().splitlines()
    if result.returncode or any(not any(line.startswith(token) for line in lines) for token in tokens):
        raise ValueError(f'installed Workbench launch failed. Log in {log_path}')
    print('INSTALLER PASS Workbench project and TD2 tooltype', flush=True)


def check(directory, archive, mode, before):
    def marked(name):
        return (directory / name).exists()

    parent = directory / 'Installed games'
    dest = parent / 'TestDrive3'
    data = dest / 'data'
    assert marked('asked-parent') and marked('asked-td2')
    assert (directory / 'readme').read_text().strip() == 'DH0:Release files/ReadMe'
    assert (parent / 'unrelated').read_bytes() == b'keep'
    assert not (parent / 'TestDrive3 InstallData').exists()
    assert not (parent / 'TestDrive3 InstallSound').exists()
    assert marked('asked-replace-data') == bool(before)
    assert marked('asked-dos') == (mode != 'keep')
    assert marked('asked-td2-source') == (mode in ('td2', 'bad-td2'))
    if mode in ('bad-data', 'bad-td2'):
        assert marked(f'{mode}-refused'), 'wrong input did not reach its refusal'
        assert contents(parent) == before, 'refusal changed existing installation'
        return
    assert not marked('bad-data-refused') and not marked('bad-td2-refused')
    assert (data / 'Td3').read_bytes() == (archive / 'Td3').read_bytes()
    for name in DOS_FILES:
        expected = (DOS / name).read_bytes()
        if mode == 'keep' and name == 'PLAYDISK.DAT':
            expected = before[f'TestDrive3/data/{name}']
        assert (data / name).read_bytes() == expected, name
    assert (data / SCORE).exists() == bool(before)
    if before:
        assert (data / SCORE).read_bytes() == b'score fixture'
    for name in ('ReadMe', 'ReadMe.info'):
        assert (dest / name).read_bytes() == (archive / name).read_bytes()
    assert (parent / 'TestDrive3.info').read_bytes()[:4] == b'\xe3\x10\0\1'
    icon = (dest / 'TestDrive3.info').read_bytes()
    assert icon[:4] == b'\xe3\x10\0\1' and icon[48] == 4
    assert icon[74:78] == (16384).to_bytes(4, 'big')
    assert b'data/Td3\0' in icon, 'wrong Workbench default tool'
    assert (b'TD2\0' in icon) == (mode == 'td2'), 'wrong TD2 tooltype'
    assert (data / 'TD2').exists() == (mode == 'td2')
    if mode == 'td2':
        for name, relative in SOUNDS.items():
            assert (data / 'TD2' / name).read_bytes() == (TD2 / relative).read_bytes(), name


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive_drawer', type=Path)
    parser.add_argument('modes', nargs='*', metavar='mode')
    parser.add_argument('--keep', type=Path, help="copy the last mode's installed drawer here")
    args = parser.parse_args()
    if set(args.modes) - set(MODES):
        parser.error('modes must be among ' + ', '.join(MODES))
    tools = {'Installer43/Installer': INSTALLER, 'Workbenchv2.04rev37.67Workbench.adf': WORKBENCH,
             'SetPatch': Path(os.environ['SETPATCH'])}
    for line in (ROOT / 'manifest/release-fixtures.sha256').read_text().splitlines():
        digest, name = line.split(maxsplit=1)
        if hashlib.sha256(tools[name].read_bytes()).hexdigest() != digest:
            raise SystemExit(f'unsupported installer test input: {tools[name]}')
    archive = args.archive_drawer.resolve()
    for mode in args.modes or MODES:
        directory = Path(tempfile.mkdtemp(prefix=f'td3-installer-{mode}-', dir=ROOT / 'tmp'))
        print(mode, directory.relative_to(ROOT), flush=True)
        before = fixture(directory, archive, mode)
        run_installer(directory)
        if mode == 'plant-icon':
            try:
                check(directory, archive, mode, before)
            except AssertionError as error:
                if str(error) != 'wrong Workbench default tool':
                    raise
                print('INSTALLER PLANT caught the wrong Workbench default tool', flush=True)
            else:
                raise SystemExit('INSTALLER FAIL: the planted icon passed')
        else:
            check(directory, archive, mode, before)
            print(f'INSTALLER PASS {mode}', flush=True)
            if args.keep and mode == (args.modes or MODES)[-1]:
                installed = directory / 'Installed games/TestDrive3'
                shutil.rmtree(args.keep, ignore_errors=True)
                shutil.copytree(installed, args.keep, ignore=shutil.ignore_patterns('*.uaem'))
                shutil.copyfile(installed.with_name('TestDrive3.info'), args.keep.with_name(args.keep.name + '.info'))
                print('Installed drawer:', args.keep, flush=True)
            if mode == 'td2':
                workbench(directory / 'Installed games/TestDrive3', archive)


if __name__ == '__main__':
    main()
