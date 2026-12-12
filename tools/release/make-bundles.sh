#!/bin/bash
# make-bundles.sh: builds the downloads for a GitHub release into dist/ (not in git).
#   sir-otto-all.tar.gz        the look + both mappings (this is what the one-line installer fetches)
#   sir-otto-rane-one.tar.gz   the look + Rane ONE
#   sir-otto-ns7.tar.gz        the look + Numark NS7
#   sir-otto-skin-only.tar.gz  only the look
#   install.sh                 the installer on its own, for:  wget -qO- .../install.sh | bash
# Each archive holds the installer, the files it needs (same folders as this repo) and a README.txt.
set -e
ROOT=$(cd "$(dirname "$0")/../.." && pwd); OUT="$ROOT/dist"; W=$(mktemp -d); trap 'rm -rf "$W"' EXIT
mkdir -p "$OUT"
bundle() {   # bundle <name> <gear for install.sh> <title> <controller folders...>
    local name="$1" gear="$2" title="$3" d="$W/$1"; shift 3
    mkdir -p "$d/skins/serato-style/build" "$d/controllers" "$d/tools" "$d/docs"
    cp -r "$ROOT/skins/serato-style/build/Serato" "$d/skins/serato-style/build/"
    cp "$ROOT/install.sh" "$ROOT/LICENSE" "$d/"; chmod +x "$d/install.sh"
    cp "$ROOT/docs/linux-setup.md" "$d/docs/"
    if [ $# -gt 0 ]; then
        mkdir -p "$d/controllers/common"; cp "$ROOT/controllers/common/sir-otto-skin.js" "$d/controllers/common/"
        cp -r "$ROOT/tools/launcher" "$d/tools/"
        for c in "$@"; do mkdir -p "$d/controllers/$c"; cp -r "$ROOT/controllers/$c/mapping" "$d/controllers/$c/"; done
    fi
    [ "$gear" = ask ] || echo "$gear" > "$d/.gear"
    sed "s/@TITLE@/$title/" "$ROOT/tools/release/bundle-readme.txt" > "$d/README.txt"
    tar -czf "$OUT/$name.tar.gz" -C "$W" --owner=0 --group=0 "$name"
    echo "$name.tar.gz  $(du -h "$OUT/$name.tar.gz" | cut -f1)"
}
bundle sir-otto-all        ask       "everything"                 rane-one numark-ns7
bundle sir-otto-rane-one   rane-one  "for the Rane ONE"           rane-one
bundle sir-otto-ns7        ns7       "for the Numark NS7"         numark-ns7
bundle sir-otto-skin-only  skin      "only the Serato look"
cp "$ROOT/install.sh" "$OUT/install.sh"
echo "in $OUT"
