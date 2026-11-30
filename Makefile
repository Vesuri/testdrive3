SHELL := /bin/bash
.DEFAULT_GOAL := help
ENV := . amiga/env.sh &&

.PHONY: help verify-input dos-disks inspect test-inspect check

help:
	@echo 'make verify-input   verify the staged floppy archive (manifest/originals.sha256)'
	@echo 'make dos-disks      extract the three 360 KB images into tmp/dos/disks and verify them'
	@echo 'make inspect        inventory the disks without running them (tmp/dos/inspect); INSPECT PASS'
	@echo 'make test-inspect   planted defects against the unpack, census and FAT12 checks'
	@echo 'make check          verify the inputs, the shared toolchain and the pinned reference DOSBox-X'

verify-input:
	@shasum -a 256 -c manifest/originals.sha256

dos-disks:
	@tools/dos_disks.sh

inspect: dos-disks
	@$(ENV) nice -n 10 python3 tools/inspect_disks.py

test-inspect: inspect
	@$(ENV) nice -n 10 python3 tools/test_inspect.py

check: verify-input
	@$(ENV) m68k-amiga-elf-gcc --version | head -1
	@$(ENV) python3 -c 'import amigaxdev.dos.mz_info' && echo 'amigaxdev: ok'
	@tools/dosbox_x_check.sh
	@command -v 7zz >/dev/null && echo '7zz: ok'
