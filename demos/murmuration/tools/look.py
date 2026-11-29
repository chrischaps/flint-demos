"""Render one exhibit from the pool side, headless, for tuning:

    python demos/murmuration/tools/look.py <slot> [seconds] [distance] [pitch] [extra flint render args...]

writes renders/murmuration/look_<slot>.png. Slot k sits at k * 360/11 degrees.
"""
import math, os, subprocess, sys
F = os.environ.get("FLINT", "engine/target/release/flint")
k = int(sys.argv[1]); t = sys.argv[2] if len(sys.argv) > 2 else "4"
d = sys.argv[3] if len(sys.argv) > 3 else "7"; pitch = sys.argv[4] if len(sys.argv) > 4 else "8"
extra = sys.argv[5:]
th = math.radians(k * 360.0 / 11)
ty = float(os.environ.get("LOOK_Y", "1.8"))
target = f"{15 * math.sin(th):.3f},{ty},{15 * math.cos(th):.3f}"
yaw = (math.degrees(th) + 180.0 + float(os.environ.get("YAW_OFF", "0"))) % 360.0
os.makedirs("renders/murmuration", exist_ok=True)
out = os.environ.get("OUT", f"renders/murmuration/look_{k}.png")
cmd = [F, "render", "demos/murmuration/murmuration.scene.toml", "--particle-time", t, "--no-grid",
       "--width", "1280", "--height", "720", f"--target={target}", "--yaw", f"{yaw:.2f}",
       "--distance", d, f"--pitch={pitch}", "-o", out] + extra
r = subprocess.run(cmd, capture_output=True, text=True)
print("\n".join(l for l in (r.stdout + r.stderr).splitlines() if "Particles:" in l or "rror" in l or "arn" in l))
