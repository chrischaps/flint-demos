"""Every exhibit, headless, on one contact sheet: renders/murmuration/sheet.png

    python demos/murmuration/tools/sheet.py [seconds]
"""
import os, subprocess, sys
from PIL import Image, ImageDraw
t = sys.argv[1] if len(sys.argv) > 1 else "4"
here = os.path.dirname(os.path.abspath(__file__))
names = ["shapes", "curves", "forces", "bursts", "fireworks", "blends", "speed", "pictures", "comet", "lanterns", "bench"]
# slot: distance, pitch, look height
frames = {4: ("16", "-8", "7"), 9: ("9", "4", "3")}
tiles = []
for k in range(11):
    d, p, y = frames.get(k, ("7", "6", "1.8"))
    env = dict(os.environ, OUT=f"renders/murmuration/slot_{k}.png", LOOK_Y=y)
    subprocess.run([sys.executable, os.path.join(here, "look.py"), str(k), t, d, p], env=env, check=True, capture_output=True)
    im = Image.open(f"renders/murmuration/slot_{k}.png").convert("RGB").resize((640, 360))
    ImageDraw.Draw(im).text((12, 10), f"slot {k}  {names[k]}", fill=(250, 240, 220))
    tiles.append(im)
sheet = Image.new("RGB", (4 * 640, 3 * 360), (10, 10, 12))
for i, im in enumerate(tiles):
    sheet.paste(im, ((i % 4) * 640, (i // 4) * 360))
sheet.save("renders/murmuration/sheet.png")
print("renders/murmuration/sheet.png")
