#!/usr/bin/env bash
# Build the Bybletoolz Obsidian plugin and install it, with fresh data, into a vault.
#
#   obsidian/install.sh "/path/to/vault"
#
# Writes only to <vault>/.obsidian/plugins/bybletoolz/. Turn the plugin on
# afterwards in Obsidian: Settings → Community plugins → Bybletoolz.
set -euo pipefail

VAULT="${1:?Usage: obsidian/install.sh /path/to/vault}"
HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="$(dirname "$HERE")"
DEST="$VAULT/.obsidian/plugins/bybletoolz"

[ -d "$VAULT/.obsidian" ] || { echo "Not an Obsidian vault: $VAULT" >&2; exit 1; }

(cd "$HERE/plugin" && npm install --silent && npm run build --silent)

mkdir -p "$DEST"
cp "$HERE/plugin/main.js" "$HERE/plugin/manifest.json" "$HERE/plugin/styles.css" "$DEST/"
rm -rf "$DEST/data"
"$REPO/.venv/bin/python" "$HERE/export.py" "$DEST/data"

echo "Installed to $DEST"
