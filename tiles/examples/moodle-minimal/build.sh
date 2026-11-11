#!/usr/bin/env bash
# Baut das fertige Plugin-Verzeichnis: Beispiel-Plugin (plugin/) + die zwei benoetigten Kachel-Ordner (tiles/).
# Aufruf: ./build.sh [Zielordner]   (Standard: ./build/polaris_example)
# Das Ergebnis nach <moodle>/local/polaris_example kopieren (Ordnername genau so).
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
tiles="$here/../.."
out="${1:-$here/build/polaris_example}"
rm -rf "$out"
mkdir -p "$out/tiles"
cp -R "$here/plugin/." "$out/"
cp -R "$tiles/shared" "$tiles/cohort-trend" "$out/tiles/"
echo "Fertig: $out"
