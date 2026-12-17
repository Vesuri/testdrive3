# Adapted from Secret Weapons of the Luftwaffe tools/install-data/Makefile at 05b56c9 (manifest/references.tsv).
# Run from anywhere: make -C tools/install-data [amiga|test]
# Source amiga/env.sh before building the Amiga binary.
# io*, sha256*, start.s, COPYING.LIB: AmigaXDev share/install-data, vendored unchanged and
# pinned in vendored.sha256.
ROOT := ../..
BUILD ?= $(ROOT)/build/install-data
CC ?= cc
CFLAGS ?= -O2 -g
WARN = -std=c99 -Wall -Wextra -Werror
SOURCES = install.c sha256.c
HEADERS = io.h sha256.h install_config.h
AMIGA_CC = m68k-amiga-elf-gcc
AMIGA_NM = $(dir $(shell command -v $(AMIGA_CC)))../m68k-amiga-elf/bin/nm
AMIGA_FLAGS = -std=c99 -O2 -g -m68020 -msoft-float -nostdlib -fno-builtin -fno-tree-loop-distribute-patterns -fstack-usage -Wall -Wextra -Wno-volatile-register-var -DINSTALL_AMIGA
.PHONY: all amiga game test pinned
all: pinned $(BUILD)/Td3InstallTD2
pinned:
	@shasum -a 256 -c --quiet vendored.sha256
$(BUILD):
	mkdir -p "$@"
$(BUILD)/Td3InstallTD2: $(SOURCES) io_unix.c $(HEADERS) | $(BUILD)
	$(CC) $(CFLAGS) $(WARN) $(SOURCES) io_unix.c -o "$@"
amiga: pinned $(BUILD)/Td3InstallTD2.exe
$(BUILD)/install.o: install.c $(HEADERS) Makefile | $(BUILD)
	$(AMIGA_CC) $(AMIGA_FLAGS) -c $< -o "$@"
$(BUILD)/sha256.o: sha256.c sha256.h io.h Makefile | $(BUILD)
	$(AMIGA_CC) $(AMIGA_FLAGS) -c $< -o "$@"
$(BUILD)/io_amiga.o: io_amiga.c io.h install_config.h Makefile | $(BUILD)
	$(AMIGA_CC) $(AMIGA_FLAGS) -c $< -o "$@"
$(BUILD)/start.o: start.s | $(BUILD)
	$(AMIGA_CC) -m68020 -c $< -o "$@"
$(BUILD)/Td3InstallTD2.elf: $(BUILD)/start.o $(BUILD)/install.o $(BUILD)/sha256.o $(BUILD)/io_amiga.o
	$(AMIGA_CC) -nostdlib -m68020 -Wl,--emit-relocs,-Ttext=0,-e,_start,-Map=$(BUILD)/Td3InstallTD2.map $^ -o "$@"
	$(AMIGA_NM) -u "$@" > $(BUILD)/undefined.txt
	@test ! -s $(BUILD)/undefined.txt
$(BUILD)/Td3InstallTD2.exe: $(BUILD)/Td3InstallTD2.elf
	elf2hunk "$<" "$@" -s
game: pinned $(BUILD)/Td3InstallData.exe
$(BUILD)/game_hashes.h: game_hashes.py $(ROOT)/manifest/dos-installed.sha256 $(ROOT)/manifest/dos-configured.sha256 | $(BUILD)
	cd "$(ROOT)/tmp/dos/configured" && shasum -a 256 -c --quiet "$(abspath $(ROOT)/manifest/dos-installed.sha256)" "$(abspath $(ROOT)/manifest/dos-configured.sha256)"
	python3 game_hashes.py "$@"
$(BUILD)/game.o: install.c $(HEADERS) Makefile $(BUILD)/game_hashes.h | $(BUILD)
	$(AMIGA_CC) $(AMIGA_FLAGS) -DTD3_INSTALL_GAME -I"$(BUILD)" -c $< -o "$@"
$(BUILD)/game_io_amiga.o: io_amiga.c io.h install_config.h Makefile | $(BUILD)
	$(AMIGA_CC) $(AMIGA_FLAGS) -DTD3_INSTALL_GAME -c $< -o "$@"
$(BUILD)/Td3InstallData.elf: $(BUILD)/start.o $(BUILD)/game.o $(BUILD)/sha256.o $(BUILD)/game_io_amiga.o
	$(AMIGA_CC) -nostdlib -m68020 -Wl,--emit-relocs,-Ttext=0,-e,_start,-Map=$(BUILD)/Td3InstallData.map $^ -o "$@"
	$(AMIGA_NM) -u "$@" > $(BUILD)/game-undefined.txt
	@test ! -s $(BUILD)/game-undefined.txt
$(BUILD)/Td3InstallData.exe: $(BUILD)/Td3InstallData.elf
	elf2hunk "$<" "$@" -s
test: all
	python3 test_install.py "$(BUILD)/Td3InstallTD2"
