#!/bin/bash
# Extract the Test Drive II sound files the TD2 option uses (design "Sound", open work 4) from the
# owner's Amiga Test Drive II archive, staged as tmp/donor/TestDrive2_v1.5_0588.lha (the WHDLoad
# install; manifest/donor-sound.sha256), into tmp/donor/td2-amiga, checked against
# manifest/donor-files.sha256. A differing tree already there moves to .replaced/.
set -eu
cd "$(dirname "$0")/.."
archive=tmp/donor/TestDrive2_v1.5_0588.lha
dest=tmp/donor/td2-amiga
manifest=manifest/donor-files.sha256

[ -f "$archive" ] || { echo "stage the Amiga Test Drive II archive as $archive" >&2; exit 1; }
want=$(grep ' TestDrive2_v1.5_0588.lha$' manifest/donor-sound.sha256 | cut -c1-64)
[ "$(shasum -a 256 "$archive" | cut -c1-64)" = "$want" ] || { echo "$archive differs from manifest/donor-sound.sha256" >&2; exit 1; }

if [ -d "$dest" ] && (cd "$dest" && shasum -a 256 -c --quiet "../../../$manifest") 2>/dev/null; then
  echo "DONOR SOUND PASS (already extracted)"
  exit 0
fi
new=$(mktemp -d tmp/donor/td2-amiga.XXXXXX)
(cd "$new" && lha xq "../../../$archive" $(cut -c67- "../../../$manifest") >/dev/null)
(cd "$new" && shasum -a 256 -c --quiet "../../../$manifest")
if [ -d "$dest" ]; then
  mkdir -p .replaced
  mv "$dest" ".replaced/td2-amiga.$(date +%Y%m%d%H%M%S)"
fi
mv "$new" "$dest"
echo "DONOR SOUND PASS"
