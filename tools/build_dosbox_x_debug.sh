#!/bin/bash
# Adapted from Ultima Underworld tools/build_dosbox_x_debug.sh at be7b027 (manifest/references.tsv).
# Build the unpatched heavy-debug DOSBox-X, the single-step tie-breaker where Unicorn deviates
# (shared reference/x86-real-mode.md: RETF at SP >= FFFDh), used by tests/dosbox_retf.py.
# Never used for reference runs. The tree is $TD3_DOSBOX_X_DEBUG_SRC (default
# ~/.local/src/td3-dosbox-x-debug), the reference's base commit (manifest/dosbox-x.tsv)
# without the patch series, cloned from $TD3_DOSBOX_X_CLONE_FROM (a local checkout holding the
# commit) or fetched from the upstream repository. Built at nice 10 with $AMIGA_JOBS jobs.
set -eu
REPO=$(cd "$(dirname "$0")/.." && pwd)
. "$REPO/amiga/env.sh"
COMMIT=$(awk -F'\t' '$1 == "base_commit" {print $2}' "$REPO/manifest/dosbox-x.tsv")
DBG=${TD3_DOSBOX_X_DEBUG_SRC:-$HOME/.local/src/td3-dosbox-x-debug}
case "$DBG" in *' '*) echo "BUILD / $DBG has a space (autoconf fails on it)" >&2; exit 1 ;; esac

if [ ! -d "$DBG/.git" ]; then
	if [ -n "${TD3_DOSBOX_X_CLONE_FROM:-}" ]; then
		git clone -q --no-checkout "$TD3_DOSBOX_X_CLONE_FROM" "$DBG"
	else
		git init -q "$DBG"
		git -C "$DBG" remote add origin https://github.com/joncampbell123/dosbox-x.git
		git -C "$DBG" fetch -q --depth 1 origin "$COMMIT"
	fi
	git -C "$DBG" checkout -q --detach "$COMMIT"
fi
cd "$DBG"
if [ "$(git rev-parse HEAD)" != "$COMMIT" ] || ! git diff --quiet HEAD -- . ':!*.in'; then
	echo "BUILD / DEBUG DOSBOX-X IS NOT THE CLEAN PINNED COMMIT ($COMMIT)" >&2
	exit 1
fi
[ -d /opt/homebrew/bin ] && PATH="/opt/homebrew/bin:$PATH"
[ -f configure ] || nice -n 10 ./autogen.sh
[ -f Makefile ] || nice -n 10 ./configure --enable-debug=heavy --enable-sdl2 --disable-sdl2test \
	--disable-sdl --disable-sdltest --prefix="$DBG/local"
nice -n 10 make -j"$AMIGA_JOBS"
echo "BUILD PASS: $DBG/src/dosbox-x"
