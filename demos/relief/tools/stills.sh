#!/usr/bin/env bash
# Relief's stills for the docs, into renders/relief/ (gitignored). Run from
# the repo root after `flint capture demos/relief/relief.shots.toml`:
#
#   bash demos/relief/tools/stills.sh
#
# - strata_N.png: the recipe after each height layer, no words, from
#   `flint render` (headless, deterministic), and strata.png, all six in a row
# - station_NN_<id>.png: a frame from the middle of each station's take
#   (the player's frames: physics, the boulders and the grass all run there)
set -euo pipefail
F=${FLINT:-engine/target/release/flint}
OUT=renders/relief
mkdir -p "$OUT"
for s in 1_perlin 2_ridged 3_region 4_flatten 5_hydraulic 6_thermal; do
    "$F" render "demos/relief/strata/$s.scene.toml" --no-grid --width 1600 --height 900 \
        --expression-timeline demos/relief/shots/timelines/clean.timeline.json --time 3 \
        -o "$OUT/strata_$s.png"
done
python - "$OUT" <<'PY'
import sys
from PIL import Image, ImageDraw
out = sys.argv[1]
names = ["1_perlin", "2_ridged", "3_region", "4_flatten", "5_hydraulic", "6_thermal"]
ims = [Image.open(f"{out}/strata_{n}.png").convert("RGB").resize((640, 360)) for n in names]
sheet = Image.new("RGB", (3 * 640 + 2 * 8, 2 * 360 + 8), (14, 16, 18))
for i, im in enumerate(ims):
    ImageDraw.Draw(im).text((14, 12), f"{i + 1}  {names[i].split('_', 1)[1]}", fill=(250, 240, 220))
    sheet.paste(im, ((i % 3) * 648, (i // 3) * 368))
sheet.save(f"{out}/strata.png")
PY
for d in captures/relief/0*_*; do
    [ -d "$d/main" ] || continue
    id=$(basename "$d")
    cp "$d/main/frame_0240.png" "$OUT/station_$id.png"
done
ls "$OUT"
