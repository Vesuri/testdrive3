#!/bin/bash
# Source in the same shell as builds and runs; AmigaXDev's make setup installs the shared tools.
# Project values that differ from the shared defaults go before the source line.
. "${AMIGA_ENV:-$HOME/.local/share/amiga/env.sh}"
# Emulator: the shared native arm64 FS-UAE (as Ultima Underworld be7b027). Measurements compare
# one binary only.
export FSUAE="${FSUAE:-$FSUAE_ARM}"
# The machine (shared docs/reference/headless-fsuae.md, "Named machine setups"), after Ultima
# Underworld be7b027: AMIGA_CPU=68030, 68040 or 68060 is the shared preset a1200-030, a1200-040
# or a1200-060 (fsuae_common.sh fsuae_setup); an explicit AMIGA_SETUP wins. Unset: the
# launchers' default, a1200-030 (the development model, docs/phases.md P5).
td3_machine() {
  case "${AMIGA_CPU:-}" in
    '') AMIGA_SETUP="${AMIGA_SETUP:-a1200-030}" ;;
    68030|68040|68060) AMIGA_SETUP="${AMIGA_SETUP:-a1200-0${AMIGA_CPU#680}}" ;;
    *) echo "AMIGA_CPU must be 68030, 68040 or 68060" >&2; return 1 ;;
  esac
  export AMIGA_SETUP
}
