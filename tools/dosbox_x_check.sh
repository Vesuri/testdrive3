#!/bin/bash
# The installed shared DOSBox-X ($AMIGA_DOSBOX_X) is AmigaXDev's build of the installed series,
# unchanged, and that series and its base commit are the ones manifest/dosbox-x.tsv pins.
# Run before every reference run. Prints DOSBOX-X PASS; exits 1 with a named reason otherwise.
set -eu
cd "$(dirname "$0")/.."
. amiga/env.sh
pin() { awk -F'\t' -v k="$1" '$1 == k { print $2 }' manifest/dosbox-x.tsv; }
fail() { echo "DOSBOX-X FAIL: $*" >&2; exit 1; }

python3 -m amigaxdev.dos.dosbox_x installed >/dev/null || fail 'the installed build check failed'
series=$(python3 -m amigaxdev.dos.dosbox_x digest)
[ "$series" = "$(pin series_sha256)" ] || fail "installed series $series is not the pinned $(pin series_sha256)"
rev=$(python3 -m amigaxdev.dos.dosbox_x revision "$AMIGA_DOSBOX_X")
built_base=$(echo "$rev" | awk 'NR == 1 { print $2 }')
built_series=$(echo "$rev" | awk '$1 == "series" { print $2 }')
[ "$built_base" = "$(pin base_commit)" ] || fail "binary built on $built_base, pinned $(pin base_commit)"
[ "$built_series" = "$(pin series_sha256)" ] || fail "binary built from series $built_series, pinned $(pin series_sha256)"
echo "DOSBOX-X PASS $AMIGA_DOSBOX_X (series ${built_series:0:12}, base ${built_base:0:12})"
