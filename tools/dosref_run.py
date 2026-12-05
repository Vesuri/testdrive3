#!/usr/bin/env python3
"""One run of the shared reference DOSBox-X ($AMIGA_DOSBOX_X) in a fresh run directory.

Each run gets tmp/dos/runs/<name>-<stamp>/ with fresh copies of the trees that become C:
and A: (mounted by relative paths, so no host path reaches guest RAM), its own
dosbox-x.conf, and the logs. The mixer keeps running (no -silent, no mixer nosound); a
headless run silences the host with SDL_AUDIODRIVER=dummy. The emulator's PID is recorded in
the run directory and a stuck run is stopped only through fsuae_kill_recorded. Every run is
bounded by emulated time (-time-limit), CPU time (RLIMIT_CPU) and, to catch a stuck host
only, wall time.

Exit status: 0 the script logged DONE; 2 no DONE (emulated time limit, or the emulator
exited); 4 emulator failure (a script FAIL, CPU limit, host deadline). 3 is reserved for a
guest fault (INT 0 or INT 6), which needs the trace and is not detected yet. An interactive
window without a script returns 0 when closed normally and 4 otherwise.
tools/dosbox_x_check.sh runs first and must pass. DOSREF_ settings come only from the
caller (extra_env), never from the calling shell.
"""
from __future__ import annotations

import argparse
import os
import resource
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RUNS = ROOT / 'tmp/dos/runs'

CONF = """\
[sdl]
fullscreen = false
output = {output}

[dosbox]
machine = svga_s3
memsize = 16
quit warning = false
fastbioslogo = true
startbanner = false

[cpu]
core = normal
cputype = 386
cycles = {cycles}

[mixer]
nosound = false

[sblaster]
sbtype = sb16

[speaker]
pcspeaker = true

[dos]
# The EXEPACK stubs run as on a PC (this build has no built-in unpacker); a load below 64 KiB
# fails them. No hidden A20 or LOADFIX retry: a script uses loadfix explicitly.
autoa20fix = false
autoloadfix = false
xms = true
ems = true
umb = true

[autoexec]
{autoexec}
"""


def copy_tree(src: Path, dst: Path):
    shutil.copytree(src, dst)
    for p in [dst, *dst.rglob('*')]:            # openrsync ignores --chmod; do it here
        p.chmod(0o755 if p.is_dir() else 0o644)


def check_emulator():
    subprocess.run([str(ROOT / 'tools/dosbox_x_check.sh')], check=True)


def kill_recorded(pidfile: Path):
    common = os.environ['FSUAE_COMMON']
    subprocess.run(['/bin/bash', '-c', '. "$1"; fsuae_kill_recorded "$2" dosbox-x', '-',
                    common, str(pidfile)])


def run(name, c_from=None, a_from=None, autoexec=(), script=None, time_limit_ms=600_000,
        cpu_seconds=600, wall_seconds=1800, cycles='max', window=False, keep_c_from=None, extra_env=None):
    """Returns (status, run directory)."""
    check_emulator()
    emulator = os.environ['AMIGA_DOSBOX_X']
    RUNS.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime('%Y%m%d-%H%M%S')
    rd = RUNS / f'{name}-{stamp}'
    k = 1
    while True:                       # mkdir claims the name: runs started together never share it
        try:
            rd.mkdir()
            break
        except FileExistsError:
            rd = RUNS / f'{name}-{stamp}-{k}'
            k += 1
    if c_from:
        copy_tree(Path(c_from), rd / 'c')
    else:
        (rd / 'c').mkdir()
    lines = ['mount c c']
    if a_from:
        copy_tree(Path(a_from), rd / 'a')
        lines.append('mount a a -t floppy')
    lines += list(autoexec)
    (rd / 'dosbox-x.conf').write_text(CONF.format(
        output='opengl' if window else 'surface', cycles=cycles,
        autoexec='\n'.join(lines)))
    env = {k: v for k, v in os.environ.items() if not k.startswith('DOSREF_')}
    env.update(extra_env or {})
    args = [emulator, '-conf', 'dosbox-x.conf', '-fastlaunch', '-nomenu']
    if not window:
        env.update(SDL_VIDEODRIVER='dummy', SDL_AUDIODRIVER='dummy')
        # -time-limit takes seconds (atof, times 1000 into time_limit_ms, sdlmain.cpp).
        args += ['-nogui', '-time-limit', f'{time_limit_ms / 1000:.3f}']
    if script:
        shutil.copy(script, rd / 'run.script')
        env.update(DOSREF_SCRIPT='run.script', DOSREF_SCRIPT_LOG='script.log',
                   DOSREF_SCREEN_LOG='screen.log')

    def limit():
        os.setpgrp()
        if not window:
            resource.setrlimit(resource.RLIMIT_CPU, (cpu_seconds, cpu_seconds + 5))
        os.nice(10)

    pidfile = rd / 'dosbox-x.pid'
    with open(rd / 'dosbox-x.log', 'wb') as log:
        p = subprocess.Popen(args, cwd=rd, env=env, stdout=log, stderr=subprocess.STDOUT,
                             preexec_fn=limit)
        pidfile.write_text(f'{p.pid}\n')
        try:
            rc = p.wait(timeout=None if window else wall_seconds)
        except subprocess.TimeoutExpired:
            kill_recorded(pidfile)
            p.wait()
            print(f'RUN {name}: HOST DEADLINE ({wall_seconds} s wall)', file=sys.stderr)
            return 4, rd
    pidfile.unlink(missing_ok=True)
    if window and not script:
        # An interactive window has no DONE to wait for: closing it is the normal end.
        return (0 if rc == 0 else 4), rd
    slog = (rd / 'script.log').read_text() if (rd / 'script.log').exists() else ''
    if rc == -signal.SIGXCPU or rc == -signal.SIGKILL:
        print(f'RUN {name}: CPU LIMIT ({cpu_seconds} s) or killed, status {rc}', file=sys.stderr)
        return 4, rd
    if '\tFAIL\t' in slog:
        print(f'RUN {name}: SCRIPT FAIL: ' + slog.split('\tFAIL\t', 1)[1].splitlines()[0], file=sys.stderr)
        return 4, rd
    if slog.splitlines() and slog.splitlines()[-1].endswith('\tDONE'):
        return 0, rd
    return 2, rd


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('name')
    ap.add_argument('--c', help='tree copied as C:')
    ap.add_argument('--a', help='tree copied as A: (floppy)')
    ap.add_argument('--script')
    ap.add_argument('--exec', action='append', default=[], help='an autoexec line')
    ap.add_argument('--time-limit-ms', type=int, default=600_000)
    ap.add_argument('--cpu-seconds', type=int, default=600)
    ap.add_argument('--cycles', default='max')
    ap.add_argument('--window', action='store_true')
    a = ap.parse_args()
    status, rd = run(a.name, a.c, a.a, a.exec, a.script, a.time_limit_ms, a.cpu_seconds,
                     cycles=a.cycles, window=a.window)
    print(f'RUN {a.name}: status {status}, {rd.relative_to(ROOT)}')
    sys.exit(status)


if __name__ == '__main__':
    main()
