#!/usr/bin/env bash
# Tesseract's Arabic model, from the official tessdata_fast repo (Apache-2.0).
# Debian/Ubuntu ship tesseract without `ara`; this puts it in a private dir so
# the system tessdata is left alone.
set -euo pipefail
DIR="${TESSDATA_DIR:-$HOME/.local/share/tessdata}"
mkdir -p "$DIR"
for L in ara eng; do
  [ -f "$DIR/$L.traineddata" ] || curl -fsSL -o "$DIR/$L.traineddata" \
    "https://github.com/tesseract-ocr/tessdata_fast/raw/main/$L.traineddata"
done
echo "TESSDATA_PREFIX=$DIR"
