"""Test Drive 3's facts for the shared x86 translator (translator/port.py; AmigaXDev
share/x86-translator/ANNOTATIONS.md): a single EXEPACK MZ, 8086 only, no overlays, no
drivers, no EMS; its own IRQ0 and INT 9 handlers delivered asynchronously behind the
footprint proof (design "IRQ0 delivery")."""

from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tools"))
import td3_model as MODEL  # noqa: E402

VERSION = "td3-gen 1 (ir, 68020)"
OPTIONS = {"cpu": "8086", "overlays": "none", "interrupts": "async", "drivers": False, "ems": False}
GEN_INPUTS = ("tmp/dos/configured/TD3/TD3.EXE",)
LOADSEG = 0x105B                     # the reference's load segment (make entry, MEASURED)
GUEST_VECTORS = frozenset({0x00, 0x08, 0x09, 0x24})   # INT 21h AH=25h (service log, MEASURED)
VRAM_MODULES = ("TD3.EXE",)          # the frame copy to A000h, rep movsw at 0D703
BIOS_ENTRY = 0xFFEA5                 # the BIOS INT 08h the IRQ0 handler chains to (F000:FEA5)
SYNC_SYMBOL = "TD3_SYNC"
