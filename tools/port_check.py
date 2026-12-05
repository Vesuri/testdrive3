#!/usr/bin/env python3
"""src/port/ against the reference (P2, docs/phases.md gate 2): make port-check.

One run of the configured game as the reference loop starts it (fixed 1,800 cycles, the BIOS
ticks pinned at 0, the DOS date pinned, loadfix -a td3) with a snapshot at the real entry
1913:001C (image 1914C) and the run kept to the game's second chain to the BIOS IRQ0
(0D259), so the BIOS has read the PIC's mask. tools/port_dump.c, built on the host with
-Isrc/port, prints the constants and tables the runtime compiles; each must equal the
reference: the PSP and its MCBs, the environment, every non-null vector, the BIOS data area,
the swappable data area, the registers at the entry (and the EXEPACK stub's exit state the
runtime gives, RT_EXEC_EXEPACK), the media byte in RAM, the private IRQ stack unmapped,
the PIC mask, and (tools/dos_probe.py) the drive answers and the attribute palette. Every
runtime module must compile against src/port/ on the host with -Werror, and the shared
runtime lint (`python3 -m amigaxdev.dosrt lint`, port_entry.i against port_config.h) must
pass. PORT PASS needs all of it. --plant also checks that a changed vector, a changed BDA
byte, a changed constant, a dropped port_config.h name and a port_entry.i macro out of step
each fail.
"""
from __future__ import annotations

import argparse
import os
import shutil
import struct
import subprocess
import sys
from pathlib import Path

import code_wheel
import dos_probe
import dosref_run

ROOT = Path(__file__).resolve().parent.parent
PORT = ROOT / 'src/port'
RUNTIME = ROOT / 'src/runtime'
ENTRY, CHAIN = 'TD3.EXE+1914C', 'TD3.EXE+0D259'
LOAD = 0x105B
PSP = LOAD - 0x10
CFLAGS = ['-std=gnu11', '-O1', '-Wall', '-Wextra', '-Werror']


class Fail(Exception):
    pass


def run():
    env = dict(code_wheel.TRACE_ENV, DOSREF_BIOS_TICKS='0',
               DOSREF_SNAPSHOTS=f'entry@{ENTRY}#1,chain@{CHAIN}#2', DOSREF_EXIT_AFTER='chain')
    status, rd = dosref_run.run('port', c_from=ROOT / 'tmp/dos/configured',
                                autoexec=code_wheel.AUTOEXEC, cycles='fixed 1800',
                                time_limit_ms=30_000, cpu_seconds=300, wall_seconds=900,
                                extra_env=env)
    for s in ('entry', 'chain'):
        if not (rd / f'trace/snap-{s}').is_dir():
            raise Fail(f'PORT / NO SNAPSHOT {s} (status {status}, {rd.relative_to(ROOT)})')
    return rd


def dump(port: Path = PORT) -> dict:
    exe = ROOT / 'tmp/work/port_dump'
    exe.parent.mkdir(parents=True, exist_ok=True)
    r = subprocess.run(['cc', *CFLAGS, f'-I{port}', str(ROOT / 'tools/port_dump.c'), '-o', str(exe)],
                       capture_output=True, text=True)
    if r.returncode:
        raise Fail(f'PORT / THE DUMPER DOES NOT BUILD: {r.stderr.strip().splitlines()[0]}')
    out = {'vectors': {}, 'bda': {}}
    for line in subprocess.run([str(exe)], capture_output=True, text=True, check=True).stdout.splitlines():
        k, *v = line.split()
        if k == 'vector':
            seg, off = v[1].split(':')
            out['vectors'][int(v[0], 16)] = (int(seg, 16), int(off, 16))
        elif k == 'bda':
            for j, b in enumerate(v[1:]):
                out['bda'][int(v[0], 16) + j] = int(b, 16)
        elif k in ('environment', 'attr_palette', 'RT_PORT_MCB_NAME'):
            out[k] = bytes(int(b, 16) for b in v)
        else:
            out[k] = int(v[0], 16)
    return out


def build(port: Path = PORT):
    for c in [*sorted(RUNTIME.glob('*.c')), RUNTIME / 'audio/fm_paula.c', RUNTIME / 'audio/file_buffer.c']:
        r = subprocess.run(['cc', *CFLAGS, '-fsyntax-only', f'-I{port}', f'-I{RUNTIME}',
                            f'-I{RUNTIME / "audio"}', str(c)], capture_output=True, text=True)
        if r.returncode:
            first = next((x.split('error: ', 1)[1] for x in r.stderr.splitlines() if 'error: ' in x), 'failed')
            raise Fail(f'PORT / {c.name} DOES NOT COMPILE AGAINST {port.relative_to(ROOT)}: {first}')
    r = subprocess.run([sys.executable, '-m', 'amigaxdev.dosrt', 'lint', str(ROOT), '--port', str(port)],
                       capture_output=True, text=True)
    if r.returncode:
        first = (r.stdout + r.stderr).strip().splitlines() or [f'status {r.returncode}']
        raise Fail(f'PORT / THE RUNTIME LINT FAILS (status {r.returncode}): {first[0]}')


def measure(rd: Path, probe: dict) -> dict:
    snap = rd / 'trace/snap-entry'
    ram = (snap / 'ram.bin').read_bytes()
    w = lambda a: struct.unpack_from('<H', ram, a)[0]
    regs = dict(kv.split('=') for kv in (snap / 'regs.txt').read_text().split() if '=' in kv)
    reg = {k: int(v, 16) for k, v in regs.items() if k not in ('icount', 'hits', 'vga_mode')}
    if reg.get('load_seg') != LOAD:
        raise Fail(f'PORT / LOAD SEGMENT {reg.get("load_seg", 0):04X}, NOT {LOAD:04X}')
    p = PSP * 16
    env = w(p + 0x2c)
    m_env, m_psp = (env - 1) * 16, (PSP - 1) * 16
    if (chr(ram[m_env]), w(m_env + 1), chr(ram[m_psp]), w(m_psp + 1)) != ('M', PSP, 'Z', PSP):
        raise Fail('PORT / THE ENVIRONMENT AND PROGRAM MCBS ARE NOT M, Z OWNED BY THE PSP')
    if (env - 1) + w(m_env + 3) + 1 != PSP - 1:
        raise Fail('PORT / THE ENVIRONMENT MCB DOES NOT CHAIN TO THE PROGRAM MCB')
    paras = w(m_env + 3)
    block = ram[env * 16:env * 16 + paras * 16]
    sda = ram.find(struct.pack('<4H', 0x80, PSP, PSP, 0)[:6])
    if sda < 0 or ram.find(struct.pack('<4H', 0x80, PSP, PSP, 0)[:6], sda + 1) >= 0:
        raise Fail('PORT / THE SWAPPABLE DATA AREA (DTA PSP:0080, PSP) IS NOT FOUND ONCE')
    sda -= 0x0c
    ports = (rd / 'trace/ports.csv').read_text().splitlines()[1:]
    pic = {f[3] for f in (x.split(',') for x in ports) if f[0] == 'in' and f[2] == '0x0021'}
    if any(x.split(',')[0] == 'out' and x.split(',')[2] == '0x0021' for x in ports):
        raise Fail('PORT / PORT 21h WRITTEN BEFORE THE CHAIN: THE MASK AT THE ENTRY IS NOT THE READ ONE')
    if len(pic) != 1:
        raise Fail(f'PORT / THE PIC MASK READ {sorted(pic)}, NOT ONE VALUE')
    stack = ram[0xb0000:0xb8000]
    if stack != b'\xff' * len(stack):
        raise Fail('PORT / B0000-B7FFF IS MAPPED AT THE ENTRY: NOT FREE FOR THE IRQ STACK')
    exepack = {'ax': PSP, 'bx': 0, 'cx': 0, 'dx': 0xf000, 'ds': PSP, 'es': PSP,
               'si': reg['ss'], 'di': reg['sp']}
    for k, v in exepack.items():
        if reg[k] != v:
            raise Fail(f'PORT / {k.upper()} = {reg[k]:04X} AT THE ENTRY, NOT THE STUB EXIT {v:04X}')
    vectors = {v: (w(v * 4 + 2), w(v * 4)) for v in range(256) if w(v * 4) or w(v * 4 + 2)}
    return {
        'RT_ENV_SEG': env, 'RT_ENV_PARAS': paras, 'RT_TOP_SEG': w(p + 2),
        'RT_PARENT_PSP': w(p + 0x16), 'RT_PSP_HANDLER_SEG': w(p + 0x10),
        'handler seg (INT 24h)': w(p + 0x14),
        'RT_PSP_INT22_SEG': w(p + 0x0c), 'RT_PSP_INT22_OFF': w(p + 0x0a),
        'RT_PSP_INT23_OFF': w(p + 0x0e), 'RT_PSP_INT24_OFF': w(p + 0x12),
        'RT_PSP_SAVED_SP': w(p + 0x2e), 'RT_PSP_SAVED_SS': w(p + 0x30),
        'RT_EXEC_BP': reg['bp'], 'RT_EXEC_FLAGS': reg['flags'], 'RT_DOS_SDA': sda,
        'drive at the SDA': ram[sda + 0x16],
        'RT_BIOS_INT08_SEG': vectors[8][0], 'RT_BIOS_INT08_OFF': vectors[8][1],
        'RT_BIOS_INT74_SEG': vectors[0x74][0], 'RT_BIOS_INT74_OFF': vectors[0x74][1],
        'RT_IRQ_SS': 0xb000, 'RT_IRQ_SP': 0x8000, 'RT_PIC_MASK': int(pic.pop(), 16),
        'RT_MEDIA_SEG': probe['RT_MEDIA_SEG'], 'RT_MEDIA_OFF': probe['RT_MEDIA_OFF'],
        'RT_MEDIA_BYTE': probe['RT_MEDIA_BYTE'],
        'media byte in RAM': ram[probe['RT_MEDIA_SEG'] * 16 + probe['RT_MEDIA_OFF']],
        'RT_DRIVE_CLUSTER_SECTORS': probe['RT_DRIVE_CLUSTER_SECTORS'],
        'RT_DRIVE_SECTOR_BYTES': probe['RT_DRIVE_SECTOR_BYTES'],
        'RT_DRIVE_CLUSTERS': probe['RT_DRIVE_CLUSTERS'],
        'RT_PORT_MCB_NAME': ram[m_psp + 8:m_psp + 16], 'env MCB name': ram[m_env + 8:m_env + 16],
        'environment': block, 'vectors': vectors,
        'bda': {0x400 + k: b for k, b in enumerate(ram[0x400:0x500]) if b},
        'attr_palette': probe['attr_palette'],
    }


def compare(have: dict, want: dict):
    derived = {'handler seg (INT 24h)': 'RT_PSP_HANDLER_SEG', 'drive at the SDA': None,
               'media byte in RAM': 'RT_MEDIA_BYTE', 'env MCB name': 'RT_PORT_MCB_NAME'}
    for k, v in want.items():
        if k in derived:
            ref = 2 if k == 'drive at the SDA' else have[derived[k]]
            if v != ref:
                raise Fail(f'PORT / {k}: THE REFERENCE HAS {v!r}, src/port/ GIVES {ref!r}')
        elif k == 'environment':
            e = have['environment']
            if v[:len(e)] != e or any(v[len(e):]):
                raise Fail('PORT / THE ENVIRONMENT BLOCK DIFFERS FROM port_data.c environment[]')
        elif k == 'RT_PSP_HANDLER_SEG' and 'RT_PSP_HANDLER_SEG' not in have:
            raise Fail('PORT / src/port/ DOES NOT GIVE RT_PSP_HANDLER_SEG')
        elif isinstance(v, dict):
            mine = have.get(k) or {}
            d = sorted(x for x in set(v) | set(mine) if v.get(x) != mine.get(x))
            if d:
                def h(y):
                    return 'none' if y is None else ':'.join(f'{z:04X}' for z in y) if isinstance(y, tuple) else f'{y:02X}'
                first = ', '.join(f'{x:X}: reference {h(v.get(x))}, src/port/ {h(mine.get(x))}' for x in d[:3])
                raise Fail(f'PORT / {k}: {len(d)} DIFFER ({first})')
        elif have.get(k) != v:
            def show(x):
                return x.hex(' ') if isinstance(x, bytes) else f'{x:04X}' if isinstance(x, int) else x
            raise Fail(f'PORT / {k}: THE REFERENCE HAS {show(v)}, src/port/ GIVES {show(have.get(k))}')


def plant_port(edit) -> Path:
    d = ROOT / 'tmp/work/port-plant'
    if d.exists():
        shutil.rmtree(d)
    shutil.copytree(PORT, d)
    edit(d)
    return d


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--plant', action='store_true', help='also run the planted defects')
    a = ap.parse_args()
    build()
    have = dump()
    status, prd = dos_probe.run('port-probe')
    if status not in (0, 2):
        raise Fail(f'PORT / the probe run ended with status {status}')
    rd = run()
    want = measure(rd, dos_probe.check(prd))
    compare(have, want)
    print(f'src/port/ equals the reference at the entry: {len(want["vectors"])} vectors, '
          f'{len(want["bda"])} BDA bytes, {len(have["environment"])} environment bytes, '
          f'PSP, MCBs, SDA {want["RT_DOS_SDA"]:04X}, PIC mask {want["RT_PIC_MASK"]:02X}, '
          f'the stub exit state; every runtime module compiles against it, the lint passes')
    if a.plant:
        def sub(name, old, new):
            def edit(d):
                f = d / name
                s = f.read_text()
                assert old in s, old
                f.write_text(s.replace(old, new, 1))
            return edit
        tries = {
            'a changed vector': lambda: compare(dict(have, vectors={**have['vectors'], 0x10: (0xc000, 0)}), want),
            'a changed BDA byte': lambda: compare(dict(have, bda={**have['bda'], 0x46c: 0x55}), want),
            'a changed constant': lambda: compare(dump(plant_port(sub(
                'port_config.h', '#define RT_PSP_SAVED_SP 0x01e8', '#define RT_PSP_SAVED_SP 0x01ea'))), want),
            'a dropped port_config.h name': lambda: build(plant_port(sub(
                'port_config.h', '#define RT_DOS_SDA 0x0a30u', ''))),
            'a port_entry.i macro out of step': lambda: build(plant_port(sub(
                'port_entry.i', 'RT_IRQ1_GUEST\tmacro\n\tendm\n', ''))),
        }
        for what, f in tries.items():
            try:
                f()
            except Fail as e:
                print(f'planted {what}: failed as it must ({e})')
            else:
                raise Fail(f'PORT / THE PLANTED DEFECT PASSED: {what}')
    print('PORT PASS -', rd.relative_to(ROOT))


if __name__ == '__main__':
    try:
        main()
    except (Fail, dos_probe.Fail) as e:
        sys.exit(f'PORT FAIL: {e}')
