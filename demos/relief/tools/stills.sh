#!/usr/bin/env bash
# Relief's stills for the docs, into renders/relief/ (gitignored). Run from
# the repo root after `flint capture demos/relief/shots/relief.shots.toml`:
#
#   bash demos/relief/tools/stills.sh
#
# - strata_N.png: the recipe after each height layer, no words, from
#   `flint render` (headless, deterministic), and strata.png, all seven
# - chunks.png: the island's triangles over its shading, the 8 x 8 chunks'
#   borders in amber (--debug-mode wireframe-overlay)
# - grass_density.png, sun.png: one key of the scene swept across a sheet
#   (--sweep <entity>.<component>.<field>)
# - station_NN_<id>.png: a frame from the middle of each station's take
#   (the player's frames: physics, the boulders and the grass all run there)
set -euo pipefail
F=${FLINT:-engine/target/release/flint}
OUT=renders/relief
SCENE=demos/relief/relief.scene.toml
mkdir -p "$OUT"
STRATA=$(ls demos/relief/strata/*.scene.toml | xargs -n1 basename | sed 's/\.scene\.toml$//')
for s in $STRATA; do
    "$F" render "demos/relief/strata/$s.scene.toml" --no-grid --width 1600 --height 900 \
        --expression-timeline demos/relief/shots/timelines/clean.timeline.json --time 3 \
        -o "$OUT/strata_$s.png"
done
python - "$OUT" $STRATA <<'PY'
import sys
from PIL import Image, ImageDraw
out, names = sys.argv[1], sys.argv[2:]
ims = [Image.open(f"{out}/strata_{n}.png").convert("RGB").resize((640, 360)) for n in names]
cols = 4
rows = (len(ims) + cols - 1) // cols
sheet = Image.new("RGB", (cols * 640 + (cols - 1) * 8, rows * 360 + (rows - 1) * 8), (14, 16, 18))
for i, im in enumerate(ims):
    ImageDraw.Draw(im).text((14, 12), f"{i + 1}  {names[i].split('_', 1)[1]}", fill=(250, 240, 220))
    sheet.paste(im, ((i % cols) * 648, (i // cols) * 368))
sheet.save(f"{out}/strata.png")
PY

# The chunks: the north-west flank, from above
"$F" render "$SCENE" --no-grid --width 1600 --height 900 \
    --target -20,10,-40 --distance 150 --pitch 50 --yaw -30 \
    --debug-mode wireframe-overlay -o "$OUT/chunks.png"

# The grass at four densities, looking along the grass station's slope
"$F" render "$SCENE" --no-grid --width 1600 --height 900 \
    --target 6,14.5,-36 --distance 7 --pitch 28 --yaw 90 \
    --sweep island.terrain.grass.density=5,15,45,90 -o "$OUT/grass_density.png"

# The tour's three suns over the island: day, morning, dusk
"$F" render "$SCENE" --no-grid --width 1600 --height 900 \
    --target 10,10,0 --distance 260 --pitch 22 --yaw 200 \
    --sweep "sun.light.direction=0.55,0.62,0.30|-0.75,0.32,0.45|0.85,0.10,-0.30" -o "$OUT/sun.png"

for d in captures/relief/0*_*; do
    [ -d "$d/main" ] || continue
    id=$(basename "$d")
    cp "$d/main/frame_0240.png" "$OUT/station_$id.png"
done
ls "$OUT"
