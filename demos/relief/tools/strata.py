"""Write the strata: the land's recipe cut after each height layer.

strata/N_<op>.terrain.toml keeps the first N height layers of
land/relief.terrain.toml (and all its splat rules), so loading them in order
shows what each step of the recipe adds. Each scene names its stratum's spec,
so the engine bakes it as the scene loads; nothing here is baked by hand.
Run from the repo root:

    python demos/relief/tools/strata.py
"""
import re
from pathlib import Path

root = Path(__file__).resolve().parent.parent
src = (root / "land" / "relief.terrain.toml").read_text(encoding="utf-8")
parts = re.split(r"(?m)^(?=\[\[height_layers\]\]|\[\[splat_rules\]\])", src)
prefix, rest = parts[0], parts[1:]
layers = [p for p in rest if p.startswith("[[height_layers]]")]
rules = [p for p in rest if p.startswith("[[splat_rules]]")]
out = root / "strata"
out.mkdir(exist_ok=True)
for n in range(1, len(layers) + 1):
    op = re.search(r'op = "(\w+)"', layers[n - 1]).group(1)
    kind = re.search(r'kind = "(\w+)"', layers[n - 1])
    if kind:
        tag = kind.group(1)
    elif op == "falloff":
        tag = "island"
    elif op == "noise":
        tag = "region" if 'blend = "multiply"' in layers[n - 1] else re.search(r'noise_type = "(\w+)"', layers[n - 1]).group(1)
    else:
        tag = op
    name = f"{n}_{tag}"
    body = prefix.replace('name = "relief"', f'name = "relief_{name}"')
    # The textures are the island's, from this folder; the grass is left out
    # (the strata are seen from 175 m up, where no blade is drawn)
    body = re.sub(r'(?m)^path = "(\w+\.png)"', r'path = "../land/\1"', body)
    body = re.sub(r"(?ms)^\[grass\]\n.*?\n\n", "", body)
    body = body.replace("The land's look and its grass live", "The land's look lives")
    body = re.sub(r"(?m)^# Relief:.*?\n(#.*\n)*", f"# Relief, stratum {n}: the land's recipe up to its height layer {n} ({tag}).\n# Written by tools/strata.py from land/relief.terrain.toml; don't edit.\n", body, count=1)
    text = body + "".join(layers[:n]) + "".join(rules)
    (out / f"{name}.terrain.toml").write_text(text, encoding="utf-8", newline="\n")
    print(out / f"{name}.terrain.toml")

# ...and a scene for each: the same sea, sky and sun as the island, its
# stratum's recipe in place of the island's, and scripts/strata.rhai to show
# the layer it added and step through them.
names = sorted(p.stem.replace(".terrain", "") for p in out.glob("*.terrain.toml"))
for i, name in enumerate(names):
    scene = f'''# Relief, stratum {i + 1} of {len(names)}: the island's recipe up to height layer {i + 1}.
# Written by tools/strata.py. The terrain names its stratum's recipe, which
# the engine bakes as the scene loads.
# Left and right step through the strata; Escape goes back to the island.
# scripts/strata.rhai knows which stratum this is from the scene's file name.

[scene]
name = "Relief: stratum {i + 1}"
version = "1.0"
description = "The island's recipe cut after height layer {i + 1}, for watching the land built a layer at a time"
input_config = "../relief.input.toml"

[camera]
position = [-170.0, 190.0, 170.0]
target = [10.0, 0.0, 5.0]
fov = 50.0

[environment]
ambient_sky = [0.42, 0.48, 0.58]
ambient_ground = [0.16, 0.14, 0.11]

[entities.sky.sky]
zenith_color = [0.20, 0.36, 0.66, 1.0]
horizon_color = [0.74, 0.70, 0.64, 1.0]
haze_color = [0.96, 0.78, 0.58, 0.3]
cloud_coverage = 0.35

[entities.sun.light]
type = "directional"
direction = [0.55, 0.62, 0.30]
color = [1.0, 0.93, 0.80]
intensity = 2.6

[post_process]
exposure = 1.05
ssao_enabled = true
fog_enabled = true
fog_color = [0.72, 0.76, 0.80]
fog_density = 0.0006
fog_start = 180.0
fog_end = 1400.0

[entities.sea.ocean]
amplitude = 0.35
wavelength_min = 1.0
wavelength_max = 18.0
deep_color = [0.02, 0.10, 0.20, 1.0]
shallow_color = [0.06, 0.30, 0.38, 1.0]
sky_reflection_strength = 0.45

[entities.island]
archetype = "terrain"
[entities.island.transform]
position = [-256.0, -51.0, -256.0]
[entities.island.terrain]
spec = "{name}.terrain.toml"

[entities.director]
[entities.director.script]
source = "strata.rhai"
'''
    (out / f"{name}.scene.toml").write_text(scene, encoding="utf-8", newline="\n")
    print(out / f"{name}.scene.toml")
