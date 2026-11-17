"""Kindling's ground plan: where the trees stand and where the grass grows.

    python demos/kindling/tools/lay_out.py

Writes two things from one plan, so they can't drift apart:

  * the living trees, between the `# --- trees:begin` and `# --- trees:end`
    lines of kindling.scene.toml (everything else in the scene is by hand);
  * mask.png, the meadow's grass mask: 512 px over the 72 m square from
    (-36, -36) to (36, 36), pixel (0, 0) at the minimum corner and rows running
    toward +Z, as `grass_ground` reads it. White is full meadow, black bare.

The plan: a stone circle 7 m across its radius round a dais, a gate on its
north side (-Z), and a path worn from the north edge through the gate. Trees
keep clear of the circle and of the path, which is the film's way in, and of
the long sight line south (+Z) where the sun goes down behind the tallest
stone. Needs numpy and Pillow.
"""

from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent.parent
SCENE = HERE / "kindling.scene.toml"
MASK = HERE / "mask.png"

SIZE = 512
LO, HI = -36.0, 36.0

CIRCLE = 7.0                       # the standing stones' radius
PATH = [(0.6, -34.0), (1.6, -26.0), (-1.2, -18.0), (0.3, -12.0), (0.0, -8.6), (0.0, -3.4)]

# The stones and the cairns, (x, z): the grass thins at their feet.
STONE_ANGLES = [0, 42, 88, 132, 228, 272, 318]
STONES = [(CIRCLE * np.sin(np.radians(a)), CIRCLE * np.cos(np.radians(a))) for a in STONE_ANGLES]
STONES += [(-1.45, -8.6), (1.45, -8.6)]
CAIRNS = [(2.6, -13.4), (-2.9, -19.6), (3.4, -26.5)]

SPECIES = {
    # name: (spec, lineage seeds to draw from, scale range, share)
    "oak": ("kindling_oak", [11, 12, 13], (0.92, 1.18), 0.55),
    "birch": ("kindling_birch", [37, 38, 39, 40], (0.9, 1.15), 0.30),
    "cypress": ("kindling_cypress", [23, 24, 25], (0.95, 1.25), 0.30),
}
TREES = 32
LIVING = 20                        # of TREES; the rest stand still
FAR_TREES = 46


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def value_noise(x, z, scale, seed):
    rng = np.random.default_rng(seed)
    n = int((HI - LO) / scale) + 3
    lattice = rng.random((n, n))
    fx, fz = (x - LO) / scale, (z - LO) / scale
    ix, iz = np.floor(fx).astype(int), np.floor(fz).astype(int)
    tx, tz = fx - ix, fz - iz
    tx, tz = tx * tx * (3 - 2 * tx), tz * tz * (3 - 2 * tz)
    a = lattice[iz, ix] * (1 - tx) + lattice[iz, ix + 1] * tx
    b = lattice[iz + 1, ix] * (1 - tx) + lattice[iz + 1, ix + 1] * tx
    return a * (1 - tz) + b * tz


def catmull_rom(points, per_segment=24):
    p = [points[0]] + list(points) + [points[-1]]
    out = []
    for i in range(1, len(p) - 2):
        p0, p1, p2, p3 = (np.array(q) for q in p[i - 1 : i + 3])
        for t in np.linspace(0.0, 1.0, per_segment, endpoint=False):
            out.append(0.5 * (2 * p1 + (-p0 + p2) * t
                              + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                              + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    out.append(np.array(points[-1]))
    return np.array(out)


def distance_to_polyline(x, z, line):
    best = np.full(np.shape(x), np.inf)
    for a, b in zip(line[:-1], line[1:]):
        ab = b - a
        t = np.clip(((x - a[0]) * ab[0] + (z - a[1]) * ab[1]) / max(ab @ ab, 1e-9), 0, 1)
        best = np.minimum(best, np.hypot(x - (a[0] + t * ab[0]), z - (a[1] + t * ab[1])))
    return best


def place_trees():
    """Trees by dart throwing: the same every run, none on the path or the circle."""
    rng = np.random.default_rng(1856)
    path = catmull_rom(PATH)
    names = list(SPECIES)
    shares = np.array([SPECIES[n][3] for n in names])
    placed = []
    tries = 0
    while len(placed) < TREES and tries < 20000:
        tries += 1
        angle = rng.uniform(0, 2 * np.pi)
        radius = rng.uniform(12.5, 31.0)
        x, z = radius * np.sin(angle), radius * np.cos(angle)
        if distance_to_polyline(np.array(x), np.array(z), path) < 3.4:
            continue
        # The sight line south, where the sun sets behind the tall stone: a
        # gap in the trees about 30 degrees wide.
        if z > 0 and abs(np.degrees(np.arctan2(x, z)) - 8.0) < 15.0:
            continue
        species = names[rng.choice(len(names), p=shares / shares.sum())]
        # Cypress stand back, oaks crowd the clearing's edge
        if species == "cypress" and radius < 17.0:
            continue
        if species == "oak" and radius > 25.0:
            continue
        gap = 6.2 if species == "oak" else 4.0
        if any(np.hypot(x - px, z - pz) < max(gap, pg) for px, pz, pg, *_ in placed):
            continue
        spec, seeds, (s0, s1), _ = SPECIES[species]
        placed.append((x, z, gap, species, spec, int(rng.choice(seeds)),
                       rng.uniform(0, 360), rng.uniform(s0, s1)))
    return placed


def place_far_trees(near):
    """The forest beyond: the same species grown once and left standing still,
    since nothing out there is close enough to be seen moving."""
    rng = np.random.default_rng(2206)
    placed = []
    tries = 0
    while len(placed) < FAR_TREES and tries < 20000:
        tries += 1
        angle = rng.uniform(0, 2 * np.pi)
        radius = rng.uniform(33.0, 58.0)
        x, z = radius * np.sin(angle), radius * np.cos(angle)
        if z < -28.0 and abs(x) < 5.0:
            continue
        if z > 0 and abs(np.degrees(np.arctan2(x, z)) - 8.0) < 9.0:
            continue
        species = "cypress" if rng.random() < 0.6 else "birch"
        if any(np.hypot(x - q[0], z - q[1]) < 4.5 for q in placed + near):
            continue
        spec = SPECIES[species][0]
        placed.append((x, z, 4.5, species, spec, 0, rng.uniform(0, 360), rng.uniform(1.1, 1.6)))
    return placed


def far_trees_toml(placed):
    lines = ["# The forest beyond the clearing: grown once, standing still.", ""]
    for i, (x, z, _gap, _species, spec, _seed, yaw, scale) in enumerate(sorted(placed, key=lambda q: (q[1], q[0]))):
        name = f"far_{i:02d}"
        lines += [
            f"[entities.{name}.transform]",
            f"position = [{x:.1f}, 0.0, {z:.1f}]",
            f"rotation = [0.0, {yaw:.1f}, 0.0]",
            f"scale = [{scale:.2f}, {scale:.2f}, {scale:.2f}]",
            f"[entities.{name}.model]",
            f'asset = "{spec}"',
            "",
        ]
    return "\n".join(lines)


def trees_toml(placed):
    counts = {}
    lines = []
    for x, z, _gap, species, spec, seed, yaw, scale in sorted(placed, key=lambda p: (p[3], p[1], p[0])):
        i = counts.get(species, 0)
        counts[species] = i + 1
        name = f"{species}_{i:02d}"
        lines += [
            f"[entities.{name}.transform]",
            f"position = [{x:.1f}, 0.0, {z:.1f}]",
            f"rotation = [0.0, {yaw:.1f}, 0.0]",
            f"scale = [{scale:.2f}, {scale:.2f}, {scale:.2f}]",
            f"[entities.{name}.model]",
            f'asset = "{spec}"',
            f"[entities.{name}.living_prop]",
            f"lineage_seed = {seed}",
            "",
        ]
    return "\n".join(lines)


def write_mask(placed):
    centres = LO + (np.arange(SIZE) + 0.5) * (HI - LO) / SIZE
    x, z = np.meshgrid(centres, centres)  # rows run toward +Z

    clumps = (0.55 * value_noise(x, z, 6.0, 11) + 0.3 * value_noise(x, z, 2.5, 12)
              + 0.15 * value_noise(x, z, 1.0, 14))
    density = 0.45 + 0.55 * smoothstep(0.2, 0.75, clumps)

    # Inside the circle the ground is trodden: bare at the dais, short to the stones.
    d_centre = np.hypot(x, z)
    density *= smoothstep(3.6, 5.2, d_centre) * (0.35 + 0.65 * smoothstep(5.2, 9.5, d_centre))

    # The path in from the north, wavering in width.
    waver = 0.3 * (value_noise(x, z, 2.0, 13) - 0.5)
    d_path = distance_to_polyline(x, z, catmull_rom(PATH)) + waver
    density *= 0.04 + 0.96 * smoothstep(0.45, 1.5, d_path)

    for sx, sz in STONES + CAIRNS:
        density *= 0.1 + 0.9 * smoothstep(0.5, 1.3, np.hypot(x - sx, z - sz))

    # Every trunk keeps a bare foot and a thinner ring of shade.
    for tx, tz, *_ in placed:
        d = np.hypot(x - tx, z - tz)
        density *= smoothstep(0.4, 1.0, d) * (0.6 + 0.4 * smoothstep(1.0, 3.0, d))

    # Fade out before the mask's edge, where the fog has the ground anyway.
    density *= 1.0 - smoothstep(31.0, 35.5, d_centre)

    Image.fromarray((np.clip(density, 0, 1) * 255).astype(np.uint8), "L").save(MASK, optimize=True)


def main():
    grown = place_trees()
    # Only the trees nearest the circle live: a pose costs the same however
    # far away it is, and the ones behind them are never seen moving.
    grown.sort(key=lambda q: np.hypot(q[0], q[1]))
    placed, still = grown[:LIVING], grown[LIVING:]
    text = SCENE.read_text(encoding="utf-8")
    begin, end = "# --- trees:begin", "# --- trees:end"
    a, b = text.index(begin), text.index(end)
    head = text[:a] + begin + text[a + len(begin):].split("\n", 1)[0] + "\n\n"
    far = still + place_far_trees(grown)
    SCENE.write_text(head + trees_toml(placed) + "\n" + far_trees_toml(far) + "\n" + text[b:],
                     encoding="utf-8", newline="\n")
    write_mask(grown)
    by = {}
    for p in placed:
        by[p[3]] = by.get(p[3], 0) + 1
    print(f"{len(placed)} living trees {by}, {len(far)} beyond; {MASK.name} {SIZE}x{SIZE}")


if __name__ == "__main__":
    main()
