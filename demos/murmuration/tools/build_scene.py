"""Write demos/murmuration/murmuration.scene.toml: the garden and its eleven
exhibits, placed on a ring round the pool.

    python demos/murmuration/tools/build_scene.py

The ring is geometry worth computing (eleven plinths, each turned to face
the pool, a hedge of twenty-two panels), so the scene is written from here;
edit this file and run it again rather than editing the scene. The effects
themselves are hand-written, in particles/, and the tour is tour.toml.

Each exhibit is described in its own frame: x along the ring (to the right
as you face it from the pool), y up, z toward the pool. `place()` turns
that into world space.
"""

import math
import os

HERE = os.path.dirname(os.path.abspath(__file__))
SCENE = os.path.join(HERE, "..", "murmuration.scene.toml")

RING = 15.0           # metres from the pool's centre to each plinth
SLOTS = 11
HEDGE = 22.5
TOP = 0.6             # the plinths' height: exhibits stand on it


def slot_deg(k):
    return k * 360.0 / SLOTS


def place(k, local):
    """An exhibit-frame point to world, for slot k."""
    th = math.radians(slot_deg(k))
    out = (math.sin(th), 0.0, math.cos(th))      # from the pool outward
    right = (-math.cos(th), 0.0, math.sin(th))   # along the ring, seen from the pool
    lx, ly, lz = local
    return tuple(RING * out[i] + lx * right[i] + ly * (i == 1) - lz * out[i] for i in range(3))


def facing(k):
    """The y rotation that turns an entity's +z toward the pool."""
    return slot_deg(k) + 180.0


def f(v):
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, int):
        return str(v)
    if isinstance(v, float):
        s = f"{v:.4f}".rstrip("0")
        return s + "0" if s.endswith(".") else s
    if isinstance(v, str):
        return f'"{v}"'
    if isinstance(v, (list, tuple)):
        return "[" + ", ".join(f(x) for x in v) + "]"
    raise TypeError(v)


out = []


def w(s=""):
    out.append(s)


def entity(name, comment=None, **tables):
    if comment:
        w(f"# {comment}")
    w(f"[entities.{name}]")
    for key in ("archetype", "parent"):
        if key in tables:
            w(f"{key} = {f(tables.pop(key))}")
    for tname, fields in tables.items():
        w(f"[entities.{name}.{tname}]")
        for k, v in fields.items():
            w(f"{k} = {f(v)}")
    w()


def box(name, k, centre, size, colour, roughness=0.85, metallic=0.0, emissive=None, comment=None):
    """A box of `size` (x along the ring, y, z toward the pool) centred at
    `centre` in slot k's frame, turned to face the pool."""
    c = place(k, centre)
    hx, hy, hz = size[0] / 2, size[1] / 2, size[2] / 2
    mat = {"color": list(colour) + [1.0], "roughness": roughness, "metallic": metallic}
    if emissive:
        mat["emissive"] = emissive[0]
        mat["emissive_strength"] = emissive[1]
    entity(name, comment, archetype="furniture",
           transform={"position": c, "rotation": [0.0, facing(k), 0.0]},
           bounds={"min": [-hx, -hy, -hz], "max": [hx, hy, hz]},
           material=mat)


def effect(name, k, local, effect_name, comment=None, **extra):
    entity(name, comment,
           transform={"position": place(k, local), "rotation": [0.0, facing(k), 0.0]},
           particle_effect={"effect": effect_name, **extra})


def lamp(name, k, local, colour, intensity, range_=6.0):
    entity(name, transform={"position": place(k, local)},
           light={"type": "point", "color": colour, "intensity": intensity, "range": range_})


STONE = (0.30, 0.31, 0.34)
SLATE = (0.055, 0.06, 0.075)
PALE = (0.80, 0.77, 0.70)

# The exhibits, in tour order: slot, id, plinth width, backdrop
EXHIBITS = [
    (0, "shapes", 6.4),
    (1, "curves", 4.6),
    (2, "forces", 7.4),
    (3, "bursts", 5.2),
    (4, "fireworks", 3.0),
    (5, "blends", 6.0),
    (6, "speed", 5.0),
    (7, "pictures", 5.6),
    (8, "comet", 3.4),
    (9, "lanterns", 4.0),
    (10, "bench", 2.4),
]

w("""# Murmuration: the particle package's garden. Written by
# tools/build_scene.py, which places the eleven exhibits on their ring; edit
# that and run it again. The effects are in particles/, the tour in
# tour.toml, the director in scripts/murmuration.rhai.

[scene]
name = "Murmuration"
version = "1.0"
description = "A garden at night kept by particles: eleven exhibits round a pool, each one thing the particles package does, and a murmuration of four thousand lights over the water"
input_config = "murmuration.input.toml"

[camera]
position = [0.0, 9.0, -34.0]
target = [0.0, 4.0, 0.0]
fov = 50.0

[environment]
ambient_sky = [0.10, 0.12, 0.20]
ambient_ground = [0.03, 0.03, 0.04]

[post_process]
exposure = 1.0
bloom_enabled = true
bloom_threshold = 0.9
bloom_intensity = 0.11
ssao_enabled = true
vignette_enabled = true
vignette_intensity = 0.35
fog_enabled = true
fog_color = [0.03, 0.04, 0.07]
fog_density = 0.004
fog_start = 25.0
fog_end = 160.0

# The night: a moon low in the south-west (the sky draws its disc where the
# first directional light comes from), and stars
[entities.sky.sky]
zenith_color = [0.010, 0.014, 0.035, 1.0]
horizon_color = [0.040, 0.050, 0.085, 1.0]
haze_color = [0.10, 0.10, 0.16, 0.25]
cloud_tint = [0.20, 0.22, 0.32, 0.45]
cloud_coverage = 0.22
star_opacity = 1.0
sun_disc_size = 0.018
sun_glow = 0.35

[entities.moon.light]
type = "directional"
direction = [-0.45, 0.42, -0.79]
color = [0.62, 0.70, 0.95]
intensity = 0.55
""")

# --- The ground, the pool and the hedge --------------------------------

entity("paving", "The paving: one slab of dark stone",
       archetype="furniture", transform={"position": [0.0, -0.2, 0.0]},
       bounds={"min": [-60.0, -0.2, -60.0], "max": [60.0, 0.2, 60.0]},
       material={"color": [0.09, 0.09, 0.10, 1.0], "roughness": 0.7, "metallic": 0.0})
entity("pool", "The pool: still black water, a mirror for the moon",
       archetype="furniture", transform={"position": [0.0, 0.01, 0.0]},
       bounds={"min": [-8.5, -0.01, -8.5], "max": [8.5, 0.01, 8.5]},
       material={"color": [0.006, 0.010, 0.018, 1.0], "roughness": 0.04, "metallic": 0.2})
for i, (x0, z0, x1, z1) in enumerate([(-9.0, -9.0, 9.0, -8.5), (-9.0, 8.5, 9.0, 9.0),
                                      (-9.0, -8.5, -8.5, 8.5), (8.5, -8.5, 9.0, 8.5)]):
    entity(f"kerb_{i}", archetype="furniture",
           transform={"position": [(x0 + x1) / 2, 0.09, (z0 + z1) / 2]},
           bounds={"min": [(x0 - x1) / 2, -0.09, (z0 - z1) / 2], "max": [(x1 - x0) / 2, 0.09, (z1 - z0) / 2]},
           material={"color": list(STONE) + [1.0], "roughness": 0.8, "metallic": 0.0})

w("# The hedge: twenty-two dark panels round the garden, so every exhibit")
w("# stands against something darker than itself")
w()
n = 22
for i in range(n):
    th = math.radians(i * 360.0 / n + 360.0 / n / 2)
    width = 2 * HEDGE * math.tan(math.pi / n) + 0.3
    entity(f"hedge_{i:02d}", archetype="furniture",
           transform={"position": [HEDGE * math.sin(th), 3.0, HEDGE * math.cos(th)],
                      "rotation": [0.0, math.degrees(th) + 180.0, 0.0]},
           bounds={"min": [-width / 2, -3.0, -0.6], "max": [width / 2, 3.0, 0.6]},
           material={"color": [0.018, 0.032, 0.026, 1.0], "roughness": 0.95, "metallic": 0.0})

# --- The plinths and their backdrops ----------------------------------

w("# The plinths, each with a dark screen behind it (the blends' is half pale)")
w()
for k, eid, width in EXHIBITS:
    box(f"plinth_{eid}", k, (0.0, TOP / 2, 0.0), (width, TOP, 1.6), STONE, 0.75)
    if eid == "blends":
        box("screen_blends_dark", k, (0.0, TOP + 0.8, -1.3), (width + 0.8, 1.6, 0.2), SLATE, 0.9)
        box("screen_blends_pale", k, (0.0, TOP + 1.6 + 1.5, -1.3), (width + 0.8, 3.0, 0.2), PALE, 0.9)
    elif eid in ("fireworks", "lanterns"):
        pass    # these look up, into the sky
    else:
        box(f"screen_{eid}", k, (0.0, TOP + 2.2, -1.3), (width + 0.8, 4.4, 0.2), SLATE, 0.9)

# --- The exhibits -------------------------------------------------------

w("# ---------------------------------------------------------------------")
w("#  2  Four shapes: inline particle_emitter components, no effect file.")
w("#     The same slow blue motes from a point, a sphere, a cone and a box.")
w("# ---------------------------------------------------------------------")
w()
shape_common = {
    "emission_rate": 130.0, "max_particles": 500, "lifetime": [1.1, 1.5],
    "gravity": [0.0, 0.1, 0.0], "blend_mode": "additive",
    "size": {"start": [0.08, 0.08], "end": [0.0, 0.0]},
    "color": {"start": [0.6, 0.82, 1.0, 1.0], "end": [0.35, 0.4, 1.0, 0.0]},
    "brightness": [1.2, 2.2],
    "prewarm": True,     # the scene opens on them already flowing
}
# Each slow enough that the motes stay near where they were born, so the
# shape they were born in is what you see
shapes = [
    ("point", -2.4, {"shape": "point", "speed": [0.7, 0.9], "spread": 35.0, "emission_rate": 90.0}),
    ("sphere", -0.8, {"shape": "sphere", "shape_radius": 0.4, "speed": 0.0}),
    ("cone", 0.8, {"shape": "cone", "shape_radius": 0.1, "shape_angle": 22.0, "speed": [0.9, 1.0], "spread": 0.0, "emission_rate": 90.0}),
    ("box", 2.4, {"shape": "box", "shape_extents": [0.4, 0.4, 0.4], "speed": 0.0}),
]


def inline_table(d):
    """A TOML value for the dict-valued keys (curves)"""
    return "{ " + ", ".join(f"{k} = {f(v)}" for k, v in d.items()) + " }"


for sid, lx, extra in shapes:
    w(f"[entities.shape_{sid}]")
    w(f"[entities.shape_{sid}.transform]")
    w(f"position = {f(place(0, (lx, TOP + (0.15 if sid in ("point", "cone") else 0.55), 0.0)))}")
    w(f"[entities.shape_{sid}.particle_emitter]")
    w(f'name = "{sid}"')
    for key, v in {**shape_common, **extra}.items():
        w(f"{key} = {inline_table(v) if isinstance(v, dict) else f(v)}")
    w()
lamp("lamp_shapes", 0, (0.0, TOP + 1.2, 0.6), [0.45, 0.6, 1.0], 1.2)

w("#  3  Over a life: curves, read linear, smooth and step")
w()
effect("curves", 1, (0.0, TOP + 0.05, 0.0), "curves")
lamp("lamp_curves", 1, (0.0, TOP + 2.2, 0.8), [1.0, 0.5, 0.6], 2.0)

w("#  4  Forces: one fountain five times, one force each, in one effect whose")
w("#     forces turn with the plinth (local_axes)")
w()
effect("forces", 2, (0.0, TOP + 0.05, 0.0), "forces")
lamp("lamp_forces", 2, (0.0, TOP + 1.6, 0.8), [0.6, 0.85, 1.0], 2.5)

w("#  5  Timelines: three lamps keeping time with bursts")
w()
effect("bursts", 3, (0.0, TOP + 1.0, 0.0), "bursts")
lamp("lamp_bursts", 3, (0.0, TOP + 1.0, 0.8), [1.0, 0.6, 0.5], 1.5)

w("#  6  Sub-emitters: fireworks, launched from the plinth into the sky")
w()
effect("fireworks", 4, (0.0, TOP + 0.05, 0.0), "fireworks")

w("#  7  Four blends, in front of the half-pale screen")
w()
effect("blends", 5, (0.0, TOP + 0.3, 0.0), "blends")
lamp("lamp_blends", 5, (0.0, TOP + 3.4, 1.6), [1.0, 0.85, 0.7], 3.0, 8.0)

w("#  8  Speed: stretched and unstretched sparks off a wheel, rain behind")
w()
box("wheel_flat", 6, (-1.4 - 0.25, TOP + 0.35, 0.0), (0.12, 0.7, 0.7), (0.42, 0.42, 0.45), 0.35, 0.8)
box("wheel_stretched", 6, (1.4 - 0.25, TOP + 0.35, 0.0), (0.12, 0.7, 0.7), (0.42, 0.42, 0.45), 0.35, 0.8)
effect("speed", 6, (0.0, TOP + 0.4, 0.0), "speed")
lamp("lamp_speed", 6, (0.0, TOP + 0.9, 0.6), [1.0, 0.6, 0.25], 3.0)

w("#  9  Pictures: a sheet of four leaves, and a sixteen-frame flipbook")
w()
effect("leaves", 7, (0.0, TOP, 0.0), "leaves")
effect("blooms", 7, (0.0, TOP, 0.0), "blooms")
lamp("lamp_pictures", 7, (0.0, TOP + 2.2, 0.9), [1.0, 0.78, 0.6], 2.0)

w("# 10  In motion: the comet (the director flies it round its plinth)")
w()
effect("comet", 8, (0.0, TOP + 1.3, 0.0), "comet")
lamp("lamp_comet", 8, (0.0, TOP + 1.3, 0.6), [0.5, 0.65, 1.0], 1.5)

w("# 11  From a script: lanterns launched off the water by the director")
w("#     (play_effect needs no entity: this one only marks where)")
w()
entity("lantern_jetty", transform={"position": place(9, (0.0, TOP, 0.0))})

w("# 12  The bench: one inline emitter the director lets you retune live")
w()
w("[entities.bench]")
w("[entities.bench.transform]")
w(f"position = {f(place(10, (0.0, TOP + 0.3, 0.0)))}")
w("[entities.bench.particle_emitter]")
w('name = "bench"')
bench = {
    "emission_rate": 60.0, "max_particles": 2000, "lifetime": 2.0, "speed": 2.0,
    "spread": 20.0, "direction": [0.0, 1.0, 0.0], "gravity": [0.0, -2.0, 0.0], "damping": 0.0,
    "size_start": 0.08, "size_end": 0.0, "color_start": [1.0, 0.8, 0.45, 1.0],
    "color_end": [1.0, 0.35, 0.2, 0.0], "blend_mode": "additive", "shape": "point",
    "shape_radius": 0.3, "shape_angle": 25.0, "shape_extents": [0.3, 0.05, 0.3],
    "stretch": 0.0, "sort": "none", "prewarm": True,
}
for key, v in bench.items():
    w(f"{key} = {f(v)}")
w()
lamp("lamp_bench", 10, (0.0, TOP + 1.4, 0.7), [1.0, 0.75, 0.5], 1.5)

w("# ---------------------------------------------------------------------")
w("#  1  The murmuration, over the pool (the director flies it)")
w("# ---------------------------------------------------------------------")
w()
entity("murmuration", transform={"position": [0.0, 11.0, 0.0]}, particle_effect={"effect": "murmuration"})

w("# The director: the tour, the comet, the lanterns, the bench")
entity("director", script={"source": "murmuration.rhai"})

with open(SCENE, "w", newline="\n") as fh:
    fh.write("\n".join(out).rstrip() + "\n")
print(SCENE)
