"""Plaintext's ground plan: the city round the roof, and where the grass grows.

    python demos/plaintext/tools/lay_out.py

Writes two things from one plan, so they can't drift apart:

  * the city, between the `# --- city:begin` and `# --- city:end` lines of
    plaintext.scene.toml (everything else in the scene is by hand): one
    tower to a block on a street grid, each one of four modelled towers
    turned, stretched and seeded here;
  * mask.png, the roof garden's grass mask: 512 x 384 px over the roof's
    24 x 18 m, pixel (0, 0) at the minimum corner (-12, -9) and rows running
    toward +Z, as `grass_ground` reads it. White inside a raised bed's soil,
    black everywhere else.

The plan: the roof is the top of the block at the origin, east is +X, and
the sun comes up there, so the blocks east of the roof stay low. The film
falls off the south edge (+Z), flies the street east and comes back up the
east face, so those two streets are the ones to keep in mind when changing
the grid. Needs numpy and Pillow.
"""

from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent.parent
SCENE = HERE / "plaintext.scene.toml"
MASK = HERE / "mask.png"

# --- the city -------------------------------------------------------------

STREET_Y = -46.6                   # the roof's surface is y = 0
PITCH_X, PITCH_Z = 44.0, 38.0      # a 24 x 18 m block and a 20 m street
REACH = 5                          # blocks out from the roof, each way

TOWERS = {
    # name: (footprint x, footprint z, height, share)
    "tower_a": (14.0, 14.0, 44.0, 0.34),
    "tower_b": (18.0, 16.0, 68.0, 0.24),
    "tower_c": (30.0, 12.0, 30.0, 0.24),
    "tower_d": (11.0, 11.0, 92.0, 0.18),
}


def place_city():
    rng = np.random.default_rng(404)
    names = list(TOWERS)
    shares = np.array([TOWERS[n][3] for n in names])
    out = []
    for i in range(-REACH, REACH + 1):
        for j in range(-REACH, REACH + 1):
            if i == 0 and j == 0:
                continue                    # the roof's own block
            ring = max(abs(i), abs(j))
            # The city thins toward its edge, where the fog has it anyway
            if ring > 3 and rng.random() < 0.4:
                continue
            east = i >= 1 and abs(j) <= 1   # under the sunrise: keep it low
            if east:
                name = "tower_c" if rng.random() < 0.6 else "tower_a"
            else:
                name = names[rng.choice(len(names), p=shares / shares.sum())]
            fx, fz, height, _ = TOWERS[name]
            turned = bool(rng.integers(0, 2))
            # A block is 24 wide in X and 18 in Z: turn or shrink to fit
            wx, wz = (fz, fx) if turned else (fx, fz)
            if wz > 19.0:
                turned, wx, wz = (not turned), wz, wx
            wide = float(rng.uniform(0.95, 1.3))
            wide = min(wide, 25.0 / wx, 19.0 / wz)
            if east:
                # Tops below the parapet, so the horizon is the sky's
                tall = float(rng.uniform(24.0, 40.0)) / height
            else:
                tall = float(rng.uniform(0.7, 1.4)) * (1.0 + 0.08 * ring)
            yaw = (90.0 if turned else 0.0) + (180.0 if rng.random() < 0.5 else 0.0)
            x = PITCH_X * i + float(rng.uniform(-1.5, 1.5))
            z = PITCH_Z * j + float(rng.uniform(-1.0, 1.0))
            out.append((i, j, name, x, z, yaw, wide, tall))
    return out


def city_toml(city):
    lines = ["# The city: one tower to a block, laid out by tools/lay_out.py.", ""]
    for i, j, name, x, z, yaw, wide, tall in city:
        ent = f"block_{'e' if i >= 0 else 'w'}{abs(i)}_{'s' if j >= 0 else 'n'}{abs(j)}"
        lines += [
            f"[entities.{ent}]",
            'parent = "city"',
            f"[entities.{ent}.transform]",
            f"position = [{x:.1f}, {STREET_Y}, {z:.1f}]",
            f"rotation = [0.0, {yaw:.0f}, 0.0]",
            f"scale = [{wide:.2f}, {tall:.2f}, {wide:.2f}]",
            f"[entities.{ent}.model]",
            f'asset = "{name}"',
            "",
        ]
    return "\n".join(lines)


# --- the traffic ----------------------------------------------------------

CARS = 16      # the director drives them: lane = number % 4 (see plaintext.rhai)


def cars_toml():
    lines = ["# What moves down there. Each is two lamps' worth of light on a dark box;",
             "# the director (scripts/plaintext.rhai, `drive`) moves them along the two",
             "# streets the film flies: the one south of the roof and the one east of it.", ""]
    for n in range(CARS):
        lane = n % 4
        along_x = lane < 2
        head = lane in (1, 3)              # coming toward the film's flight: white; going with it: red
        lx, lz = (2.1, 0.9) if along_x else (0.9, 2.1)
        colour = "[1.0, 0.9, 0.7, 1.0]" if head else "[1.0, 0.08, 0.04, 1.0]"
        lines += [
            f"[entities.car_{n:02d}]",
            'archetype = "furniture"',
            'parent = "city"',
            f"[entities.car_{n:02d}.transform]",
            f"position = [0.0, {STREET_Y}, 0.0]",
            f"[entities.car_{n:02d}.bounds]",
            f"min = [{-lx}, 0.0, {-lz}]",
            f"max = [{lx}, 1.4, {lz}]",
            f"[entities.car_{n:02d}.material]",
            "color = [0.02, 0.02, 0.025, 1.0]",
            f"emissive = {colour}",
            f"emissive_scale = {2.2 if head else 1.6}",
            "roughness = 0.4",
            "",
        ]
    return "\n".join(lines)


# --- the garden's grass ---------------------------------------------------

ROOF_X, ROOF_Z = 24.0, 18.0
MASK_W, MASK_H = 512, 384

# Raised beds: (centre x, centre z, turned a quarter). Each is 4.0 x 1.1 m;
# the scene's planter entities stand at the same places.
BEDS = [
    (-6.2, 7.3, False), (-1.6, 7.3, False), (3.0, 7.3, False), (7.6, 7.3, False),
    (8.9, 2.6, True), (8.9, -2.0, True),
    (-3.4, -2.2, False),
]


def write_mask():
    xs = -ROOF_X / 2 + (np.arange(MASK_W) + 0.5) * ROOF_X / MASK_W
    zs = -ROOF_Z / 2 + (np.arange(MASK_H) + 0.5) * ROOF_Z / MASK_H
    x, z = np.meshgrid(xs, zs)              # rows run toward +Z
    rng = np.random.default_rng(61)
    density = np.zeros_like(x)
    for cx, cz, turned in BEDS:
        hx, hz = (0.43, 1.88) if turned else (1.88, 0.43)   # the soil, inside the planks
        inside = (np.abs(x - cx) < hx) & (np.abs(z - cz) < hz)
        # Thicker at one end than the other: every bed was sown by hand
        along = (z - cz) / hz if turned else (x - cx) / hx
        lean = rng.uniform(-0.3, 0.3)
        density = np.where(inside, np.clip(0.78 + lean * along, 0.4, 1.0), density)
    Image.fromarray((density * 255).astype(np.uint8), "L").save(MASK, optimize=True)


def main():
    city = place_city()
    text = SCENE.read_text(encoding="utf-8")
    begin, end = "# --- city:begin", "# --- city:end"
    a, b = text.index(begin), text.index(end)
    head = text[:a] + begin + text[a + len(begin):].split("\n", 1)[0] + "\n\n"
    SCENE.write_text(head + city_toml(city) + "\n" + cars_toml() + "\n" + text[b:], encoding="utf-8", newline="\n")
    write_mask()
    by = {}
    for c in city:
        by[c[2]] = by.get(c[2], 0) + 1
    print(f"{len(city)} towers {by}; {MASK.name} {MASK_W}x{MASK_H}, {len(BEDS)} beds")


if __name__ == "__main__":
    main()
