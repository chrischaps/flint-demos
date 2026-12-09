#!/usr/bin/env bash
# Soundings' stills for the docs, into renders/soundings/ (gitignored). Run
# from the repo root after `flint capture demos/soundings/soundings.shots.toml`:
#
#   bash demos/soundings/tools/stills.sh
#
# still_NN_<id>.png is one frame of each station's clean take, at the moment
# that shows the exhibit best: a buoy just rung, the tender dead ahead, the
# cutter abeam, the jar down, the music ducked. stills.png is all of them on
# one sheet. Frames are 30 a second from 1, so frame 0301 is 10 s in. The
# stations come from soundings.shots.toml, so a take left over from an older
# list is passed by.
set -euo pipefail
python - <<'PY'
import os, shutil, sys, tomllib
from PIL import Image, ImageDraw

OUT = "renders/soundings"
TAKES = "captures/soundings"
FRAME = {                    # the moment of each station; 10 s in when unsaid
    "02_source": 100,        # 3.3 s: inside both rings, the beacon lit
    "03_rolloff": 22,        # 0.7 s: close, the first pinger sounding
    "04_ears": 259,          # 8.6 s: the tender dead ahead
    "05_passing": 370,       # 12.3 s: the second pass, the cutter abeam and its pitch falling
    "06_carillon": 218,
    "07_loops": 190,         # 6.3 s: rain up, wind coming
    "09_buses": 260,         # 8.6 s: the world bus down, weather, bells and shore with it
    "10_duck": 130,          # 4.3 s: the lamp calling, the music ducked
    "11_lowpass": 200,       # 6.6 s: the jar down
    "12_room": 345,          # 11.5 s: the organ just stopped, the stone still ringing
    "13_triggers": 40,       # 1.3 s: the balls in the air
}
os.makedirs(OUT, exist_ok=True)
shots = tomllib.load(open("demos/soundings/soundings.shots.toml", "rb"))["shot"]
tiles = []
for shot in shots:
    sid = shot["id"]
    if sid == "tour":
        continue
    src = f"{TAKES}/{sid}/main/frame_{FRAME.get(sid, 301):04d}.png"
    if not os.path.exists(src):
        sys.exit(f"{src}: not filmed yet (flint capture demos/soundings/soundings.shots.toml --shot {sid})")
    dst = f"{OUT}/still_{sid}.png"
    shutil.copyfile(src, dst)
    im = Image.open(dst).convert("RGB").resize((640, 360), Image.LANCZOS)
    ImageDraw.Draw(im).text((14, 12), sid, fill=(235, 240, 255))
    tiles.append(im)
    print(dst)
cols = 4
rows = (len(tiles) + cols - 1) // cols
sheet = Image.new("RGB", (cols * 640 + (cols - 1) * 8, rows * 360 + (rows - 1) * 8), (8, 12, 20))
for i, im in enumerate(tiles):
    sheet.paste(im, ((i % cols) * 648, (i // cols) * 368))
sheet.save(f"{OUT}/stills.png")
print(f"{OUT}/stills.png")
PY
