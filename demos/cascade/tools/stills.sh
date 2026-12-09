#!/usr/bin/env bash
# Cascade's stills for the docs, into renders/cascade/ (gitignored). Run from
# the repo root after `flint capture demos/cascade/cascade.shots.toml`:
#
#   bash demos/cascade/tools/stills.sh
#
# still_NN_<id>.png is one frame of each station's clean take (the player's
# frames: physics runs there, not in `flint render`), at the moment that shows
# the exhibit best: the dominoes mid-fall, the wall as the ball goes through
# it, the sieve full, the machine in the physics view.
# stills.png is all of them on one sheet. Frames are
# 30 a second from 1, so frame 0301 is 10 s in.
set -euo pipefail
OUT=renders/cascade
mkdir -p "$OUT"
frame_of() {
    case "$1" in
        05_bounce)   echo 0049 ;;   # 1.6 s: the balls coming back up
        06_dominoes) echo 0175 ;;   # 5.8 s: the fall halfway along the S
        08_chain)    echo 0190 ;;   # 6.3 s: the ball through the wall
        10_layers)   echo 0391 ;;   # 13 s: the pour sorted
        13_bench)    echo 0373 ;;   # 12.4 s: the ccd ball at rest on the glass
        14_seen)     echo 0181 ;;   # 6 s: the machine in the physics view
        *)           echo 0301 ;;
    esac
}
for d in captures/cascade/[01]*_*; do
    [ -d "$d/main" ] || continue
    id=$(basename "$d")
    cp "$d/main/frame_$(frame_of "$id").png" "$OUT/still_$id.png"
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
cols, rows = 4, (len(tiles) + 3) // 4
sheet = Image.new("RGB", (cols * 640 + (cols - 1) * 8, rows * 360 + (rows - 1) * 8), (20, 16, 12))
for i, im in enumerate(tiles):
    sheet.paste(im, ((i % cols) * 648, (i // cols) * 368))
sheet.save(f"{out}/stills.png")
PY
ls "$OUT"/still*
