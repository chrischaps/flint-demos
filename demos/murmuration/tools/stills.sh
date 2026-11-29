#!/usr/bin/env bash
# Murmuration's stills for the docs, into renders/murmuration/ (gitignored).
# Run from the repo root after `flint capture demos/murmuration/murmuration.shots.toml`:
#
#   bash demos/murmuration/tools/stills.sh
#
# still_NN_<id>.png is a frame from 14 s into each station's clean take (the
# player's frames: scripts, the flock and the lanterns all run there), and
# stills.png is all twelve on one sheet. The bursts' still is 0.6 s later,
# on the beat, when all three lamps are lit.
set -euo pipefail
OUT=renders/murmuration
FRAME=${FRAME:-0421}
mkdir -p "$OUT"
for d in captures/murmuration/[01]*_*; do
    [ -d "$d/main" ] || continue
    id=$(basename "$d")
    f=$FRAME
    [ "$id" = 05_bursts ] && f=${BURSTS_FRAME:-0440}
    cp "$d/main/frame_$f.png" "$OUT/still_$id.png"
done
python - "$OUT" <<'PY'
import glob, os, sys
from PIL import Image, ImageDraw
out = sys.argv[1]
files = sorted(glob.glob(f"{out}/still_*.png"))
tiles = []
for f in files:
    im = Image.open(f).convert("RGB").resize((640, 360))
    ImageDraw.Draw(im).text((14, 12), os.path.basename(f)[6:-4], fill=(250, 240, 220))
    tiles.append(im)
sheet = Image.new("RGB", (4 * 640 + 3 * 8, 3 * 360 + 2 * 8), (8, 9, 14))
for i, im in enumerate(tiles):
    sheet.paste(im, ((i % 4) * 648, (i // 4) * 368))
sheet.save(f"{out}/stills.png")
PY
ls "$OUT"/still*
