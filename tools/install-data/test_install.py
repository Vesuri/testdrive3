# Adapted from Secret Weapons of the Luftwaffe tools/install-data/test_install.py at 05b56c9 (manifest/references.tsv).
"""The Test Drive II sound helper on the host (make -C tools/install-data test).

Inputs are local: TD2_AMIGA, the Amiga Test Drive II drawer (default: the donor extracted by
make donor-sound, tmp/donor/td2-amiga/TestDrive2), and TD2_DOS, a DOS Test Drive II drawer
(default tmp/donor/td2-dos/d1, optional). Checks: the drawer and its data drawer as sources, each
copied file byte for byte; a DOS copy, a missing file and a changed byte refused with nothing
left behind; an existing destination refused untouched."""
import hashlib, os, shutil, subprocess, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HELPER = sys.argv[1]
TD2 = Path(os.environ.get('TD2_AMIGA', ROOT / 'tmp/donor/td2-amiga/TestDrive2'))
DOS = Path(os.environ.get('TD2_DOS', ROOT / 'tmp/donor/td2-dos/d1'))
FILES = {'crash': 'sfx', 'shortcrash': 'sfx', 'Bump': 'sfx', 'Squeal': 'sfx', 'radar': 'sfx',
         'siren': 'sfx', 'f40engine': 'cars'}
fails = []


def run(src, dest):
    r = subprocess.run([HELPER, str(src), str(dest)], capture_output=True, text=True)
    return r.returncode, r.stdout


def expect(name, cond, out=''):
    print(('ok   ' if cond else 'FAIL ') + name)
    if not cond:
        fails.append(name)
        print(out)


if not (TD2 / 'data/sfx/crash').exists():
    sys.exit(f'no Amiga Test Drive II at {TD2} (make donor-sound, or set TD2_AMIGA)')
with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    for label, src in (('drawer', TD2), ('data drawer', TD2 / 'data')):
        dest = tmp / f'out-{label.replace(" ", "")}'
        rc, out = run(src, dest)
        same = rc == 0 and all((dest / n).read_bytes() == (TD2 / 'data' / d / n).read_bytes()
                               for n, d in FILES.items())
        expect(f'{label}: the seven files copied byte for byte', same and len(list(dest.iterdir())) == 7, out)
    if DOS.exists():
        dest = tmp / 'dos'
        rc, out = run(DOS, dest)
        expect('a DOS Test Drive II refused, nothing written', rc == 20 and not dest.exists()
               and 'DOS version' in out, out)
    # A copy of the donor with one file missing, and with one byte changed (the plant).
    for case in ('missing', 'changed'):
        src = tmp / f'src-{case}'
        shutil.copytree(TD2 / 'data', src / 'data')
        f = src / 'data/sfx/radar'
        if case == 'missing':
            f.unlink()
        else:
            b = bytearray(f.read_bytes()); b[100] ^= 1; f.write_bytes(bytes(b))
        dest = tmp / f'out-{case}'
        rc, out = run(src, dest)
        expect(f'a {case} file refused, nothing written', rc == 20 and not dest.exists(), out)
    dest = tmp / 'exists'
    dest.mkdir(); (dest / 'keep').write_text('x')
    rc, out = run(TD2, dest)
    expect('an existing destination refused untouched', rc == 20 and [p.name for p in dest.iterdir()] == ['keep'], out)
print('INSTALL TD2 TEST ' + ('PASS' if not fails else 'FAIL: ' + ', '.join(fails)))
sys.exit(1 if fails else 0)
