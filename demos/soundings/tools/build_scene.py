"""Write demos/soundings/soundings.scene.toml: a mole in the fog, the tide
organ in the middle of it, the buoys and the tender out on the water, and
eleven exhibits on a ring.

    python demos/soundings/tools/build_scene.py

The ring is geometry worth computing (eleven plinths, each turned to face
the middle), so the scene is written from here; edit this file and run it
again rather than editing the scene. The sounds are tools/sounds.py's, the
tour is tour.toml, the director scripts/soundings.rhai.

Each exhibit is a root entity on its plinth, turned to face the middle,
with its parts as children in its own frame: x along the ring (to the right
as you face it from the middle), y up from the plinth's top, z toward the
middle. An audio_source and an audio_trigger are heard from where they are
in the world, so the ones that make a sound are children like the rest.

A source the tour starts on cue has `autoplay = false`: the director calls
play_audio when its station comes round, and stop_audio when it leaves.

The renderer draws sixteen point lights, so each exhibit has one lamp that
lights its plinth; every other glow is a material's `emissive`, which the
director raises with each sound's loudness.
"""

import math
import os

HERE = os.path.dirname(os.path.abspath(__file__))
DEMO = os.path.normpath(os.path.join(HERE, ".."))
SCENE = os.path.join(DEMO, "soundings.scene.toml")

DECK = 1.6            # the mole's top, metres over the sea (the sea is y = 0)
MOLE_R = 17.5
RING = 12.5           # from the middle to each plinth's centre
SLOTS = 11
TOP = 0.5             # the plinths' height: an exhibit's y = 0 is its top

# ---------------------------------------------------------------------------
#  The palette: a cold blue world, and each bus's sounds a colour of light
# ---------------------------------------------------------------------------

STONE = [0.15, 0.16, 0.19, 1.0]
STONE_PALE = [0.42, 0.43, 0.46, 1.0]
SLATE = [0.045, 0.05, 0.065, 1.0]
IRON = [0.09, 0.095, 0.11, 1.0]
BRASS = [0.78, 0.56, 0.27, 1.0]
BRONZE = [0.52, 0.36, 0.2, 1.0]
MAPLE = [0.60, 0.45, 0.28, 1.0]
GLASS = [0.65, 0.80, 0.95, 0.14]
RED_LEAD = [0.55, 0.10, 0.07, 1.0]
SEA_GREEN = [0.06, 0.30, 0.22, 1.0]
PAPER = [0.86, 0.84, 0.78, 1.0]
DARK = [0.0, 0.0, 0.0]

# the desk's faders, in the order audio_buses() gives the tree (a bus, then its children by name)
BUSES = ["sfx", "music", "world", "bells", "shore", "weather", "signal"]
BUS_LIGHT = {
    "sfx": [0.92, 0.94, 1.0],
    "music": [0.80, 0.42, 1.0],
    "world": [1.0, 0.60, 0.20],
    "weather": [0.32, 0.62, 1.0],
    "bells": [1.0, 0.84, 0.50],
    "shore": [0.35, 0.85, 0.90],
    "signal": [0.30, 1.0, 0.55],
}

# ---------------------------------------------------------------------------
#  Writing TOML
# ---------------------------------------------------------------------------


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
        if fields is None:
            continue
        w(f"[entities.{name}.{tname}]")
        for k, v in fields.items():
            if v is not None:
                w(f"{k} = {f(v)}")
    w()


def tf(pos, rot=None, scale=None):
    t = {"position": list(pos)}
    if rot is not None:
        t["rotation"] = list(rot)
    if scale is not None:
        t["scale"] = list(scale) if isinstance(scale, (list, tuple)) else [scale] * 3
    return t


def mat(color, rough=0.6, metal=0.0, emissive=None, shadows=None):
    m = {"color": list(color), "roughness": rough, "metallic": metal}
    if emissive is not None:
        m["emissive"] = list(emissive)
    if len(color) == 4 and color[3] < 1.0:
        m["opacity"] = color[3]
        m["cast_shadows"] = False
    if shadows is not None:
        m["cast_shadows"] = shadows
    return m


def part(name, pos, shape, size, color, parent=None, rot=None, rough=0.6, metal=0.0, emissive=None,
         body=None, mass=None, comment=None, shadows=None, extra=None, **collider):
    """A box, sphere, capsule or cylinder of `size`, drawn from its bounds;
    with `body` it has a collider of the same shape and size."""
    hx, hy, hz = (s / 2 for s in size)
    b = {"min": [-hx, -hy, -hz], "max": [hx, hy, hz]}
    if shape != "box":
        b["shape"] = shape
    t = dict(archetype="furniture", transform=tf(pos, rot), bounds=b,
             material=mat(color, rough, metal, emissive, shadows))
    if parent:
        t["parent"] = parent
    if body:
        t["collider"] = {"shape": shape, "size": list(size), **collider}
        t["rigidbody"] = {"body_type": body, "mass": mass}
    if extra:
        t.update(extra)
    entity(name, comment, **t)


def lamp(name, pos, d, colour, parent=None, light=None, reach=7.0, comment=None):
    """A lamp: a sphere whose `emissive` the director raises with its sound.
    With `light`, also a point light of that strength (sixteen at most)."""
    extra = {}
    if light is not None:
        extra["light"] = {"type": "point", "color": list(colour), "intensity": light, "range": reach}
    part(name, pos, "sphere", (d, d, d), [0.10, 0.10, 0.11, 1.0], parent=parent, rough=0.25,
         emissive=[c * 0.05 for c in colour], shadows=False, extra=extra, comment=comment)


# ---------------------------------------------------------------------------
#  The ring
# ---------------------------------------------------------------------------


def slot_deg(k):
    # slot 0 faces north (-z), where the lighthouse stands off in the fog,
    # and the ring runs clockwise seen from above
    return 180.0 - k * 360.0 / SLOTS


def place(k, local):
    """An exhibit-frame point (y from the deck) to world, for slot k."""
    th = math.radians(slot_deg(k))
    out_ = (math.sin(th), 0.0, math.cos(th))     # from the middle outward
    right = (-math.cos(th), 0.0, math.sin(th))   # along the ring, seen from the middle
    lx, ly, lz = local
    return [RING * out_[i] + lx * right[i] + (ly + DECK) * (i == 1) - lz * out_[i] for i in range(3)]


def facing(k):
    """The y rotation that turns an entity's +z toward the middle."""
    return slot_deg(k) + 180.0


def root(k, name, size, comment, screen=True):
    """An exhibit's root, on its plinth's top, the plinth, and the slate
    screen behind it that catches its light."""
    p = place(k, (0.0, TOP, 0.0))
    rid = f"ex_{name}"
    entity(rid, comment, transform=tf(p, (0.0, facing(k), 0.0)))
    w_, d_ = size
    part(f"plinth_{name}", (0.0, -TOP / 2, 0.0), "box", (w_, TOP, d_), STONE, parent=rid, rough=0.55,
         body="static")
    part(f"plinth_{name}_lip", (0.0, -0.03, d_ / 2 + 0.012), "box", (w_ + 0.03, 0.06, 0.025), BRASS, parent=rid,
         rough=0.3, metal=1.0)
    if screen:
        part(f"screen_{name}", (0.0, 1.05, -d_ / 2 - 0.35), "box", (w_ + 1.2, 3.1 + TOP, 0.16), SLATE, parent=rid,
             rough=0.8)
    return rid


# ---------------------------------------------------------------------------
#  The world: blue hour, fog, the sea, the mole
# ---------------------------------------------------------------------------

w("""# Soundings: the audio package's mole in the fog. Written by
# tools/build_scene.py, which places the eleven exhibits on their ring; edit
# that and run it again. The sounds are tools/sounds.py's (audio/), the tour
# is tour.toml, the director scripts/soundings.rhai.

[scene]
name = "Soundings"
version = "1.0"
description = "A stone mole in sea fog at blue hour, where every sound is also a light: bell buoys, a tide organ and eleven exhibits, each one thing the audio package does"
input_config = "soundings.input.toml"

[camera]
position = [0.0, 7.0, 30.0]
target = [0.0, 2.5, 0.0]
fov = 50.0

[environment]
ambient_sky = [0.13, 0.17, 0.26]
ambient_ground = [0.04, 0.05, 0.07]

[post_process]
exposure = 1.0
bloom_enabled = true
bloom_threshold = 0.85
bloom_intensity = 0.16
ssao_enabled = true
vignette_enabled = true
vignette_intensity = 0.38
fog_enabled = true
fog_color = [0.050, 0.075, 0.120]
fog_density = 0.016
fog_start = 6.0
fog_end = 240.0

# The mixer's buses (ADR 0144), laid over the engine's own sfx and music
# while this scene is loaded and taken off when it goes, so no other demo
# carries them. The harbour's placed sounds are on world, with the weather,
# the bells and the far shore as its children; the signal lamp calls on
# signal. The desk (station 9) draws this tree from audio_buses().
[audio.buses.world]

[audio.buses.weather]
parent = "world"

[audio.buses.bells]
parent = "world"

# What comes back off the far shore: a bus that is all echo. The horn and a
# clap are sent to it (play_sound's `send`), 1.3 s being 220 m there and back.
[audio.buses.shore]
parent = "world"
echo = { time = 1.3, feedback = 0.35, mix = 1.0 }

[audio.buses.signal]

# The engine's music bus, as this scene wants it: the tide organ sounds in a
# chamber under the deck (a reverb, turned all the way down until the
# director turns it up with set_bus_reverb), and it ducks 12 dB under a call.
[audio.buses.music]
reverb = { mix = 0.0, feedback = 0.9, damping = 0.3 }
duck = { under = "signal", by_db = -12, attack = 0.08, release = 0.8 }

# Blue hour: the sun gone under the fog bank in the west, what is left of
# its light coming down cold from the whole sky
[entities.sky.sky]
zenith_color = [0.012, 0.024, 0.060, 1.0]
horizon_color = [0.045, 0.068, 0.110, 1.0]
haze_color = [0.050, 0.075, 0.120, 0.8]
cloud_tint = [0.06, 0.08, 0.125, 0.7]
cloud_coverage = 0.75
star_opacity = 0.15
sun_disc_size = 0.0
sun_glow = 0.15

[entities.afterglow.light]
type = "directional"
direction = [-0.62, 0.48, 0.42]
color = [0.48, 0.60, 0.92]
intensity = 0.8

# The sea: a low swell, dark, its foam faintly alight where it breaks on the stone
[entities.sea.ocean]
amplitude = 0.42
wavelength_min = 1.5
wavelength_max = 26.0
choppiness = 0.55
wind_speed = 5.0
fetch_km = 20.0
direction_deg = 200.0
deep_color = [0.010, 0.030, 0.055, 1.0]
shallow_color = [0.030, 0.085, 0.12, 1.0]
foam_color = [0.50, 0.62, 0.70, 1.0]
sss_color = [0.03, 0.22, 0.24, 1.0]
foam_glow = 0.35
foam_glow_color = [0.25, 0.85, 0.75, 1.0]
specular_strength = 0.35
turbidity = 0.6
sky_reflection_strength = 0.5
shore_foam_width = 0.7
shore_foam_reach = 2.0
shore_foam_strength = 0.7
shore_foam_color = [0.55, 0.70, 0.78, 1.0]

# The director: the tour, every sound a script plays, every lamp
[entities.director]
[entities.director.script]
source = "soundings.rhai"

# Who you walk as (Tab): the first-person package's player. It stands still
# until then: the director gives it its speed, its jump and its mouse on a
# walk (tour.toml's [walk]) and takes them back on the tour. The ears are on
# the camera all the while (set_listener_to_camera, Flint#2098), so a station
# is heard from where it is seen, not from where the walker waits.
[entities.walker]
archetype = "player"
[entities.walker.transform]
""")
w(f"position = {f([0.0, DECK + 0.9, 7.0])}")
w("""[entities.walker.character_controller]
move_speed = 0.0
jump_force = 0.0
look_sensitivity = 0.0
start_yaw = 180.0

# The swell against the stone: a sound with no place (spatial = false), on
# the weather bus, playing under everything
[entities.sea_bed]
[entities.sea_bed.audio_source]
file = "audio/sea.wav"
loop = true
spatial = false
volume = 0.0
bus = "weather"
""")

# --- The mole -------------------------------------------------------------
part("mole", (0.0, DECK - 3.0, 0.0), "cylinder", (MOLE_R * 2, 6.0, MOLE_R * 2), STONE, rough=0.42,
     body="static", friction=0.8, comment="The mole: a round head of stone standing in the sea")
part("mole_inlay", (0.0, DECK + 0.004, 0.0), "cylinder", (RING * 2 - 4.6, 0.012, RING * 2 - 4.6),
     [0.10, 0.105, 0.125, 1.0], rough=0.32, shadows=False)
part("mole_kerb", (0.0, DECK + 0.006, 0.0), "cylinder", (9.0, 0.02, 9.0), [0.20, 0.21, 0.24, 1.0], rough=0.3,
     shadows=False)
for i in range(22):
    a = 2 * math.pi * (i + 0.5) / 22
    x, z = (MOLE_R - 0.55) * math.sin(a), (MOLE_R - 0.55) * math.cos(a)
    part(f"bollard_{i:02d}", (x, DECK + 0.28, z), "cylinder", (0.34, 0.56, 0.34), IRON, rough=0.5, metal=0.8)
    part(f"bollard_{i:02d}_cap", (x, DECK + 0.58, z), "sphere", (0.42, 0.14, 0.42), IRON, rough=0.4, metal=0.8)
# the compass rose's points: pale stone let into the deck
for i in range(16):
    a = 2 * math.pi * i / 16
    long_ = 3.4 if i % 4 == 0 else (2.2 if i % 2 == 0 else 1.2)
    r = 4.6 + long_ / 2
    part(f"rose_{i:02d}", (r * math.sin(a), DECK + 0.008, r * math.cos(a)), "box", (0.09, 0.012, long_),
         STONE_PALE, rot=(0.0, math.degrees(a), 0.0), rough=0.35, shadows=False)

# --- The tide organ, in the middle -----------------------------------------
w("# ---------------------------------------------------------------------------")
w("#  The tide organ: twelve pipes round a lantern. The music is its one")
w("#  audio_source, on the music bus; the pipes glow with it.")
w("# ---------------------------------------------------------------------------")
w()
part("organ_dais", (0.0, DECK + 0.14, 0.0), "cylinder", (5.2, 0.28, 5.2), [0.11, 0.115, 0.135, 1.0], rough=0.4,
     body="static")
part("organ_dais_ring", (0.0, DECK + 0.29, 0.0), "cylinder", (4.6, 0.03, 4.6), BRASS, rough=0.3, metal=1.0,
     shadows=False)
entity("organ", "The organ's voice: the eight-bar loop, placed, on the music bus",
       transform=tf((0.0, DECK + 2.0, 0.0)),
       audio_source={"file": "audio/music.wav", "loop": True, "spatial": True, "volume": 0.0, "autoplay": False,
                     "min_distance": 9.0, "max_distance": 90.0, "bus": "music"})
for i in range(12):
    a = 2 * math.pi * i / 12
    h = 1.5 + 2.3 * (0.5 + 0.5 * math.cos(a * 2.0 + 0.6)) * (0.75 + 0.25 * math.sin(a * 3.0))
    d = 0.20 + 0.11 * (h - 1.5) / 2.3
    x, z = 1.75 * math.sin(a), 1.75 * math.cos(a)
    part(f"organ_pipe_{i:02d}", (x, DECK + 0.28 + h / 2, z), "cylinder", (d, h, d), BRONZE, rough=0.28, metal=1.0,
         emissive=DARK)
    part(f"organ_mouth_{i:02d}", (x * 1.07, DECK + 0.75, z * 1.07), "box", (d * 0.7, 0.07, 0.05), SLATE,
         rot=(0.0, math.degrees(a), 0.0), shadows=False)
lamp("organ_lamp", (0.0, DECK + 1.5, 0.0), 0.55, BUS_LIGHT["music"], light=3.0, reach=16.0,
     comment="The lantern in the organ: the music's light")
part("organ_lamp_post", (0.0, DECK + 0.75, 0.0), "cylinder", (0.12, 1.0, 0.12), IRON, rough=0.5, metal=0.8)

# --- The lighthouse, off in the fog ----------------------------------------
LIGHTHOUSE = (-70.0, 0.0, -210.0)
part("lighthouse", (LIGHTHOUSE[0], 13.0, LIGHTHOUSE[2]), "cylinder", (7.0, 26.0, 7.0), [0.20, 0.21, 0.24, 1.0],
     rough=0.7, comment="The lighthouse: 220 m off, a glow in the fog and a horn heard across the water")
lamp("lighthouse_lamp", (LIGHTHOUSE[0], 28.5, LIGHTHOUSE[2]), 5.0, BUS_LIGHT["world"])
# tour.toml's [place] horn* and [room] send say the same, for the plots and the words
entity("lighthouse_horn",
       "The horn: an audio_source the director sounds with play_audio. `send` gives it a second voice "
       "on the shore bus, which is all echo, so it comes back 1.3 s later (Flint#2102)",
       transform=tf((LIGHTHOUSE[0], 28.5, LIGHTHOUSE[2])),
       audio_source={"file": "audio/horn.wav", "loop": False, "spatial": True, "volume": 1.0, "autoplay": False,
                     "min_distance": 60.0, "max_distance": 1200.0, "rolloff": 0.6, "bus": "world",
                     "send": "shore", "send_volume": 0.6})

# --- The bell buoys ---------------------------------------------------------
w("# ---------------------------------------------------------------------------")
w("#  Seven bell buoys round the mole. The director floats each on the swell")
w("#  (ocean_height) and rings it with play_sound_on, so the bell rides with it;")
w("#  its lamp is its bell.")
w("# ---------------------------------------------------------------------------")
w()
BUOYS = [(28.0, 20.0), (41.0, 78.0), (33.0, 128.0), (52.0, 171.0), (30.0, 221.0), (46.0, 268.0), (36.0, 322.0)]
for k, (r, deg) in enumerate(BUOYS):
    a = math.radians(deg)
    x, z = r * math.sin(a), r * math.cos(a)
    b = f"buoy_{k}"
    entity(b, transform=tf((x, 0.0, z)))
    col = RED_LEAD if k % 2 == 0 else SEA_GREEN
    part(f"{b}_float", (0.0, 0.1, 0.0), "cylinder", (1.7, 0.7, 1.7), col, parent=b, rough=0.5)
    part(f"{b}_deck", (0.0, 0.48, 0.0), "cylinder", (1.3, 0.08, 1.3), IRON, parent=b, rough=0.5, metal=0.6)
    for j in range(3):
        aa = 2 * math.pi * j / 3
        part(f"{b}_leg_{j}", (0.36 * math.sin(aa), 1.35, 0.36 * math.cos(aa)), "cylinder", (0.06, 1.75, 0.06), IRON,
             parent=b, rot=(math.degrees(math.cos(aa)) * -0.22, 0.0, math.degrees(math.sin(aa)) * 0.22), rough=0.5,
             metal=0.8)
    part(f"{b}_bell", (0.0, 1.35, 0.0), "cylinder", (0.44, 0.46, 0.44), BRASS, parent=b, rough=0.3, metal=1.0)
    part(f"{b}_crown", (0.0, 1.62, 0.0), "sphere", (0.40, 0.22, 0.40), BRASS, parent=b, rough=0.3, metal=1.0)
    lamp(f"{b}_lamp", (0.0, 2.45, 0.0), 0.5, BUS_LIGHT["bells"], parent=b)

# --- The tender --------------------------------------------------------------
w("# ---------------------------------------------------------------------------")
w("#  The tender: a launch the director steers round the mole. Its engine is")
w("#  an audio_source that rides it: a loop, placed, pitch and volume set live,")
w("#  with the Doppler shift of its own slow passing (doppler = 1, the physical one).")
w("# ---------------------------------------------------------------------------")
w()
entity("tender", transform=tf((0.0, 0.0, 34.0)),
       audio_source={"file": "audio/motor.wav", "loop": True, "spatial": True, "volume": 0.0, "autoplay": False,
                     "min_distance": 7.0, "max_distance": 110.0, "bus": "world", "doppler": 1.0})
part("tender_hull", (0.0, 0.25, 0.0), "box", (1.5, 0.7, 4.2), [0.10, 0.16, 0.24, 1.0], parent="tender", rough=0.45)
part("tender_bow", (0.0, 0.25, 2.35), "box", (1.06, 0.7, 1.06), [0.10, 0.16, 0.24, 1.0], parent="tender",
     rot=(0.0, 45.0, 0.0), rough=0.45)
part("tender_rail", (0.0, 0.63, 0.0), "box", (1.6, 0.08, 4.3), PAPER, parent="tender", rough=0.5)
part("tender_cabin", (0.0, 1.0, -0.5), "box", (1.1, 0.8, 1.5), PAPER, parent="tender", rough=0.5)
part("tender_window", (0.0, 1.08, 0.26), "box", (0.9, 0.34, 0.03), [0.9, 0.7, 0.4, 1.0], parent="tender",
     emissive=[1.6, 1.0, 0.4], shadows=False)
part("tender_mast", (0.0, 1.9, -0.5), "cylinder", (0.05, 1.0, 0.05), IRON, parent="tender", metal=0.8)
lamp("tender_lamp", (0.0, 2.5, -0.5), 0.3, BUS_LIGHT["world"], parent="tender", light=2.0, reach=12.0)

# --- The cutter ---------------------------------------------------------------
w("# ---------------------------------------------------------------------------")
w("#  The cutter: a fast launch the director runs past the mole's west side,")
w("#  24 m/s, sounding a steady whistle that a script hangs on it (play_sound_on).")
w("#  It waits under the sea until it is wanted.")
w("# ---------------------------------------------------------------------------")
w()
entity("cutter", transform=tf((-36.0, -30.0, 0.0)))
part("cutter_hull", (0.0, 0.3, 0.0), "box", (1.9, 0.8, 6.4), RED_LEAD, parent="cutter", rough=0.4)
part("cutter_bow", (0.0, 0.3, 3.5), "box", (1.34, 0.8, 1.34), RED_LEAD, parent="cutter", rot=(0.0, 45.0, 0.0), rough=0.4)
part("cutter_stripe", (0.0, 0.66, 0.0), "box", (1.96, 0.1, 6.5), PAPER, parent="cutter", rough=0.5)
part("cutter_house", (0.0, 1.2, -0.6), "box", (1.4, 0.9, 2.2), PAPER, parent="cutter", rough=0.5)
part("cutter_window", (0.0, 1.3, 0.52), "box", (1.15, 0.36, 0.03), [0.9, 0.7, 0.4, 1.0], parent="cutter",
     emissive=[1.8, 1.1, 0.45], shadows=False)
part("cutter_funnel", (0.0, 2.0, -1.0), "cylinder", (0.4, 0.8, 0.4), IRON, parent="cutter", metal=0.8)
part("cutter_whistle", (0.0, 2.5, -1.0), "cylinder", (0.14, 0.34, 0.14), BRASS, parent="cutter", rough=0.3, metal=1.0)
lamp("cutter_lamp", (0.0, 3.0, -1.0), 0.42, BUS_LIGHT["world"], parent="cutter", light=2.6, reach=16.0)

# ---------------------------------------------------------------------------
#  The exhibits
# ---------------------------------------------------------------------------


def banner(n, title):
    w("# ---------------------------------------------------------------------------")
    w(f"#  {n}  {title}")
    w("# ---------------------------------------------------------------------------")
    w()


def post(name, r, x, z, h, d=0.09, colour=IRON):
    part(name, (x, h / 2, z), "cylinder", (d, h, d), colour, parent=r, rough=0.5, metal=0.8)


def ex_source(k):
    banner(2, "A sound has a place: one audio_source, its two distances drawn on the deck")
    r = root(k, "source", (2.6, 2.4), "Exhibit: a beacon", screen=False)
    part("source_foot", (0.0, 0.1, 0.0), "cylinder", (0.9, 0.2, 0.9), IRON, parent=r, rough=0.5, metal=0.8)
    post("source_post", r, 0.0, 0.0, 1.7, 0.16)
    part("source_cage", (0.0, 1.95, 0.0), "cylinder", (0.72, 0.06, 0.72), BRASS, parent=r, rough=0.3, metal=1.0)
    part("source_roof", (0.0, 2.52, 0.0), "sphere", (0.8, 0.3, 0.8), BRASS, parent=r, rough=0.3, metal=1.0)
    entity("source_beacon", "The beacon's hum: a placed loop, full within 2.5 m and silent past 16 m",
           parent=r, transform=tf((0.0, 2.22, 0.0)),
           audio_source={"file": "audio/hum.wav", "loop": True, "spatial": True, "volume": 0.0, "autoplay": False,
                         "min_distance": 2.5, "max_distance": 16.0, "bus": "world"})
    lamp("source_lamp", (0.0, 2.22, 0.0), 0.5, BUS_LIGHT["world"], parent=r, light=2.5, reach=14.0)


ROLLOFFS = [0.6, 1.0, 2.0]


def ex_rolloff(k):
    banner(3, "How far it carries: three pingers, one rolloff each (audio_source.rolloff)")
    r = root(k, "rolloff", (4.6, 2.2), "Exhibit: three pingers", screen=False)
    for i in range(3):
        x = -1.5 + i * 1.5
        # tour.toml's [place] ping_min, ping_max and rolloffs say the same
        entity(f"rolloff_pinger_{i}", f"A pinger: one ping each play_audio, rolloff {ROLLOFFS[i]}",
               parent=r, transform=tf((x, 1.95, 0.0)),
               audio_source={"file": "audio/ping.wav", "loop": False, "spatial": True, "volume": 0.9,
                             "autoplay": False, "min_distance": 4.0, "max_distance": 60.0,
                             "rolloff": ROLLOFFS[i], "bus": "world", "group": "rolloff"})
        part(f"rolloff_foot_{i}", (x, 0.08, 0.0), "cylinder", (0.6, 0.16, 0.6), IRON, parent=r, metal=0.8)
        post(f"rolloff_post_{i}", r, x, 0.0, 1.5, 0.11)
        part(f"rolloff_horn_{i}", (x, 1.5, 0.12), "cylinder", (0.34, 0.3, 0.34), BRASS, parent=r,
             rot=(90.0, 0.0, 0.0), rough=0.3, metal=1.0)
        lamp(f"rolloff_lamp_{i}", (x, 1.95, 0.0), 0.36, BUS_LIGHT["world"], parent=r,
             light=1.6 if i == 1 else None, reach=12.0)


SCALE = [0, 2, 4, 5, 7, 9, 11, 12]     # a major scale, in semitones over the tenor


def ex_carillon(k):
    banner(6, "One sample, a whole scale: eight bells, one file, play_sound's pitch")
    r = root(k, "carillon", (6.0, 2.4), "Exhibit: a carillon of eight bells")
    for s in (-1, 1):
        post(f"carillon_post_{'l' if s < 0 else 'r'}", r, s * 2.8, -0.2, 2.9, 0.14)
    part("carillon_beam", (0.0, 2.9, -0.2), "box", (5.9, 0.14, 0.18), IRON, parent=r, metal=0.8, rough=0.5)
    for i, semis in enumerate(SCALE):
        pitch = 2.0 ** (semis / 12.0)
        s = pitch ** -0.75                       # a bell an octave up is about 0.6 the size
        x = -2.28 + i * 0.65
        d, h = 0.56 * s, 0.6 * s
        y = 2.9 - 0.07 - 0.35 - h / 2 - 0.22 * s
        part(f"carillon_rod_{i}", (x, (2.83 + y + h / 2) / 2, -0.2), "cylinder", (0.03, 2.83 - y - h / 2, 0.03), IRON,
             parent=r, metal=0.8)
        part(f"carillon_bell_{i}", (x, y, -0.2), "cylinder", (d, h, d), BRASS, parent=r, rough=0.26, metal=1.0,
             emissive=DARK, comment=f"Bell {i + 1}: the one bell file at pitch {pitch:.3f}")
        part(f"carillon_crown_{i}", (x, y + h / 2, -0.2), "sphere", (d * 0.92, d * 0.5, d * 0.92), BRASS, parent=r,
             rough=0.26, metal=1.0)
        part(f"carillon_lip_{i}", (x, y - h / 2, -0.2), "cylinder", (d * 1.16, 0.035, d * 1.16), BRASS, parent=r,
             rough=0.26, metal=1.0)
    lamp("carillon_lamp", (0.0, 0.16, 0.75), 0.2, BUS_LIGHT["bells"], parent=r, light=2.2, reach=9.0)


def ex_loops(k):
    banner(7, "Loops, fades and a queue: looping, set_sound_volume, stop_sound, is_sound_playing")
    r = root(k, "loops", (5.0, 2.4), "Exhibit: two beds and three calls")
    for name, x, bus in (("rain", -1.75, "weather"), ("wind", -0.65, "weather")):
        part(f"loops_base_{name}", (x, 0.07, -0.1), "cylinder", (0.8, 0.14, 0.8), IRON, parent=r, metal=0.8)
        part(f"loops_glass_{name}", (x, 1.0, -0.1), "cylinder", (0.66, 1.72, 0.66), GLASS, parent=r, rough=0.1)
        part(f"loops_cap_{name}", (x, 1.9, -0.1), "cylinder", (0.8, 0.1, 0.8), IRON, parent=r, metal=0.8)
        # the core: its height is the loop's volume, its light the loop's sound
        entity(f"loops_core_{name}", parent=r, transform=tf((x, 0.16, -0.1), scale=[1.0, 0.02, 1.0]))
        part(f"loops_fill_{name}", (0.0, 0.8, 0.0), "cylinder", (0.4, 1.6, 0.4), [0.08, 0.09, 0.12, 1.0],
             parent=f"loops_core_{name}", rough=0.3, emissive=DARK, shadows=False)
    for i in range(3):
        x = 0.75 + i * 0.7
        post(f"loops_call_post_{i}", r, x, 0.0, 0.9 + 0.25 * i, 0.07)
        lamp(f"loops_call_{i}", (x, 1.08 + 0.25 * i, 0.0), 0.34, BUS_LIGHT["signal"], parent=r)
    lamp("loops_lamp", (-1.2, 2.3, 0.5), 0.16, BUS_LIGHT["weather"], parent=r, light=1.8, reach=9.0)


def ex_pitch(k):
    banner(8, "Speed heard as pitch: a rotor whose note is its turning (set_sound_pitch)")
    r = root(k, "pitch", (3.8, 2.4), "Exhibit: a rotor")
    part("pitch_foot", (0.0, 0.09, -0.25), "box", (1.3, 0.18, 0.7), IRON, parent=r, metal=0.8)
    post("pitch_post", r, 0.0, -0.25, 1.75, 0.2)
    entity("pitch_rotor", "The rotor: the director turns it as fast as its loop's pitch", parent=r,
           transform=tf((0.0, 1.75, 0.0)))
    part("pitch_hub", (0.0, 0.0, 0.0), "cylinder", (0.36, 0.2, 0.36), BRASS, parent="pitch_rotor",
         rot=(90.0, 0.0, 0.0), rough=0.3, metal=1.0)
    for i in range(6):
        a = 2 * math.pi * i / 6
        part(f"pitch_blade_{i}", (0.62 * math.sin(a), 0.62 * math.cos(a), 0.0), "box", (0.16, 1.0, 0.04), PAPER,
             parent="pitch_rotor", rot=(0.0, 18.0, -math.degrees(a)), rough=0.5)
    lamp("pitch_tip", (0.0, 1.12, 0.0), 0.16, BUS_LIGHT["world"], parent="pitch_rotor")
    lamp("pitch_lamp", (1.3, 0.2, 0.6), 0.22, BUS_LIGHT["world"], parent=r, light=2.0, reach=9.0)


def ex_buses(k):
    banner(9, "A mixer in a table: the scene's buses as seven faders")
    r = root(k, "buses", (5.4, 2.4), "Exhibit: the desk")
    part("buses_board", (0.0, 1.05, -0.45), "box", (4.9, 2.0, 0.12), [0.07, 0.075, 0.09, 1.0], parent=r, rough=0.6)
    part("buses_rail", (0.0, 2.1, -0.45), "box", (5.0, 0.07, 0.18), BRASS, parent=r, rough=0.3, metal=1.0)
    for i, bus in enumerate(BUSES):
        x = -2.1 + i * 0.7
        part(f"buses_slot_{bus}", (x, 0.95, -0.38), "box", (0.07, 1.34, 0.03), [0.02, 0.02, 0.025, 1.0], parent=r,
             shadows=False)
        part(f"buses_fader_{bus}", (x, 0.3, -0.33), "box", (0.34, 0.12, 0.12), PAPER, parent=r, rough=0.4,
             comment=f"The {bus} fader: the director sets its height to the bus's volume")
        lamp(f"buses_lamp_{bus}", (x, 1.86, -0.3), 0.2, BUS_LIGHT[bus], parent=r)
    lamp("buses_key", (0.0, 2.5, 0.7), 0.14, [0.9, 0.85, 0.75], parent=r, light=2.4, reach=9.0)


def ex_duck(k):
    banner(10, "Making room: the music dips under the signal lamp's call (a bus's duck)")
    r = root(k, "duck", (3.8, 2.4), "Exhibit: the signal lamp")
    part("duck_foot", (-0.8, 0.09, -0.2), "cylinder", (0.8, 0.18, 0.8), IRON, parent=r, metal=0.8)
    post("duck_mast", r, -0.8, -0.2, 2.5, 0.13)
    part("duck_yard", (-0.8, 2.15, -0.2), "box", (1.5, 0.07, 0.07), IRON, parent=r, metal=0.8)
    part("duck_hood", (-0.8, 2.72, -0.2), "cylinder", (0.66, 0.1, 0.66), IRON, parent=r, metal=0.8)
    lamp("duck_lamp", (-0.8, 2.45, -0.2), 0.5, BUS_LIGHT["signal"], parent=r, light=0.6, reach=12.0,
         comment="The signal lamp: lit while its call is keyed, on the signal bus")
    # the music's level: a column whose height is the music bus's gain
    part("duck_gauge_base", (0.75, 0.07, -0.2), "cylinder", (0.7, 0.14, 0.7), IRON, parent=r, metal=0.8)
    part("duck_gauge_glass", (0.75, 1.1, -0.2), "cylinder", (0.56, 1.92, 0.56), GLASS, parent=r, rough=0.1)
    part("duck_gauge_cap", (0.75, 2.1, -0.2), "cylinder", (0.7, 0.1, 0.7), IRON, parent=r, metal=0.8)
    entity("duck_gauge", parent=r, transform=tf((0.75, 0.16, -0.2)))
    part("duck_gauge_fill", (0.0, 0.9, 0.0), "cylinder", (0.34, 1.8, 0.34), [0.08, 0.07, 0.11, 1.0],
         parent="duck_gauge", rough=0.3, emissive=DARK, shadows=False)


def ex_lowpass(k):
    banner(11, "Something in between: a bell under glass (set_bus_lowpass, set_audio_lowpass)")
    r = root(k, "lowpass", (3.6, 2.4), "Exhibit: the bell jar")
    part("lowpass_stand", (0.0, 0.2, 0.0), "cylinder", (1.2, 0.4, 1.2), [0.10, 0.105, 0.125, 1.0], parent=r,
         rough=0.4)
    post("lowpass_post", r, 0.0, 0.0, 1.15, 0.05, BRASS)
    part("lowpass_arm", (0.0, 1.15, 0.0), "box", (0.5, 0.04, 0.04), BRASS, parent=r, metal=1.0, rough=0.3)
    part("lowpass_bell", (0.2, 0.9, 0.0), "cylinder", (0.34, 0.36, 0.34), BRASS, parent=r, rough=0.26, metal=1.0,
         emissive=DARK, comment="The bell under the jar: rung on the bells bus")
    part("lowpass_bell_crown", (0.2, 1.08, 0.0), "sphere", (0.31, 0.17, 0.31), BRASS, parent=r, rough=0.26,
         metal=1.0)
    for s in (-1, 1):
        post(f"lowpass_rail_{'l' if s < 0 else 'r'}", r, s * 0.95, -0.3, 3.3, 0.06)
    part("lowpass_rail_top", (0.0, 3.3, -0.3), "box", (2.0, 0.07, 0.07), IRON, parent=r, metal=0.8)
    entity("lowpass_jar", "The jar: the director lowers it as it lowers the bells bus's cutoff", parent=r,
           transform=tf((0.0, 2.3, 0.0)))
    part("lowpass_jar_glass", (0.0, 0.0, 0.0), "cylinder", (1.05, 1.5, 1.05), [0.65, 0.85, 0.95, 0.22],
         parent="lowpass_jar", rough=0.05)
    part("lowpass_jar_dome", (0.0, 0.75, 0.0), "sphere", (1.05, 0.5, 1.05), [0.65, 0.85, 0.95, 0.22],
         parent="lowpass_jar", rough=0.05)
    part("lowpass_jar_knob", (0.0, 1.05, 0.0), "sphere", (0.14, 0.14, 0.14), BRASS, parent="lowpass_jar", metal=1.0,
         rough=0.3)
    lamp("lowpass_lamp", (-1.2, 0.2, 0.7), 0.2, BUS_LIGHT["bells"], parent=r, light=2.2, reach=9.0)


def ex_triggers(k):
    banner(13, "Sounds without a script: audio_trigger on three plates and a gate")
    r = root(k, "triggers", (5.8, 2.6), "Exhibit: plates, balls, and a pendulum through a gate")
    plates = [("wood", "knock", MAPLE, 0.6, 0.0), ("glass", "plink", [0.55, 0.75, 0.85, 1.0], 0.1, 0.0),
              ("drum", "thud", RED_LEAD, 0.7, 0.0)]
    # A plate's knock is as hard as the hit (impulse_volume): a 0.2 kg ball from
    # 1.7 m lands at about 2 N s and keeps 72% of its speed, so each bounce is
    # 72% as loud, and the resting contact's last nudges play nothing. The
    # triggers start switched off (enabled = false, Flint#2102): the balls fall
    # and the bob swings from the first frame without a sound, and the director
    # switches them on at this station. A ball's bounces come faster than a
    # plink ends, so max_same makes room for eight of one sound (at volume 0.8,
    # which keeps eight at once under full scale); `group` lets leaving the
    # station stop whatever is still ringing.
    for i, (name, sound, colour, rough, metal) in enumerate(plates):
        x = -2.2 + i * 1.05
        post(f"trig_leg_{name}", r, x, 0.0, 0.5, 0.1)
        entity(f"trig_plate_{name}",
               f"A plate with audio_trigger.on_collision = \"{sound}\": the trigger plays it, no script does",
               archetype="furniture", parent=r, transform=tf((x, 0.55, 0.0)),
               bounds={"min": [-0.4, -0.05, -0.4], "max": [0.4, 0.05, 0.4],
                       **({"shape": "cylinder"} if name == "drum" else {})},
               material=mat(colour, rough, metal, emissive=DARK),
               collider={"shape": "cylinder" if name == "drum" else "box", "size": [0.8, 0.1, 0.8],
                         "restitution": 0.72, "restitution_combine": "max", "friction": 0.4},
               rigidbody={"body_type": "static"},
               audio_trigger={"on_collision": sound, "volume": 0.8, "impulse_volume": [0.08, 1.9], "pitch_spread": 0.5,
                              "min_gap": 0.04, "min_distance": 3.0, "max_distance": 30.0,
                              "enabled": False, "group": "triggers", "max_same": 8},
               script={"source": "plate.rhai"})
        entity(f"trig_ball_{i}", archetype="furniture", parent=r, transform=tf((x, 2.3 + 0.25 * i, 0.0)),
               bounds={"min": [-0.11, -0.11, -0.11], "max": [0.11, 0.11, 0.11], "shape": "sphere"},
               material=mat(PAPER, 0.2),
               collider={"shape": "sphere", "size": [0.22, 0.22, 0.22], "restitution": 0.72, "friction": 0.3},
               rigidbody={"body_type": "dynamic", "mass": 0.2})
    # the pendulum and the gate it swings through
    for s in (-1, 1):
        post(f"trig_frame_{'l' if s < 0 else 'r'}", r, 1.75 + s * 0.95, -0.55, 2.5, 0.09)
    part("trig_beam", (1.75, 2.5, -0.55), "box", (2.1, 0.09, 0.09), IRON, parent=r, body="static", metal=0.8)
    L = 1.75
    a0 = math.radians(48.0)
    entity("trig_bob", "The pendulum's bob: a dynamic body on a hinge, swinging through the gate",
           archetype="furniture", parent=r,
           transform=tf((1.75 + L * math.sin(a0), 2.5 - L * math.cos(a0), -0.55), (0.0, 0.0, math.degrees(a0))),
           bounds={"min": [-0.15, -0.15, -0.15], "max": [0.15, 0.15, 0.15], "shape": "sphere"},
           material=mat(BRASS, 0.25, 1.0),
           collider={"shape": "sphere", "size": [0.3, 0.3, 0.3]},
           rigidbody={"body_type": "dynamic", "mass": 2.0, "linear_damping": 0.3, "angular_damping": 0.0})
    w("[entities.trig_bob.joint]")
    w('type = "hinge"')
    w('parent = "trig_beam"')
    w(f"anchor = {f([0.0, L, 0.0])}")
    w("axis = [0.0, 0.0, 1.0]")
    w()
    part("trig_rod", (0.0, L / 2, 0.0), "cylinder", (0.03, L, 0.03), IRON, parent="trig_bob", metal=0.8)
    for s in (-1, 1):
        post(f"trig_gate_{'a' if s < 0 else 'b'}", r, 1.75, -0.55 + s * 0.42, 1.1, 0.07, BRASS)
    part("trig_gate_top", (1.75, 1.1, -0.55), "box", (0.07, 0.07, 0.91), BRASS, parent=r, metal=1.0, rough=0.3,
         emissive=DARK)
    entity("trig_gate", "The gate: a sensor with audio_trigger.on_enter and on_exit",
           parent=r, transform=tf((1.75, 0.72, -0.55)),
           collider={"shape": "box", "size": [0.5, 0.7, 0.7], "is_sensor": True},
           rigidbody={"body_type": "static"},
           audio_trigger={"on_enter": "enter", "on_exit": "exit", "volume": 0.7, "min_distance": 3.0,
                          "max_distance": 30.0, "enabled": False, "group": "triggers"},
           script={"source": "gate.rhai"})
    # a hand bell: walk up to it (Tab) and press F. on_interact is the third
    # thing a trigger answers, and the bell is on the bells bus at its own pitch.
    post("trig_handbell_post", r, 2.55, 0.85, 1.0, 0.06, BRASS)
    # A child of the exhibit like everything else on it: its reach is measured
    # from where it is drawn (Flint#2099)
    part("trig_handbell", (2.55, 1.16, 0.85), "cylinder", (0.26, 0.28, 0.26), BRASS, parent=r, rough=0.26,
         metal=1.0, emissive=DARK,
         comment="The hand bell: audio_trigger.on_interact, rung by whoever walks up and presses F",
         extra={"interactable": {"prompt_text": "Ring", "range": 2.6},
                "audio_trigger": {"on_interact": "bell", "pitch": 1.682, "volume": 0.7, "bus": "bells",
                                  "min_distance": 3.0, "max_distance": 30.0, "group": "triggers"},
                "script": {"source": "handbell.rhai"}})
    part("trig_handbell_crown", (2.55, 1.32, 0.85), "sphere", (0.24, 0.13, 0.24), BRASS, parent=r, rough=0.26,
         metal=1.0)
    lamp("triggers_lamp", (-1.2, 0.18, 0.95), 0.2, BUS_LIGHT["sfx"], parent=r, light=2.4, reach=9.0)


def ex_clock(k):
    banner(14, "The sound's own clock: sixteen pads lit from audio_position, sixteen from summed frames")
    r = root(k, "clock", (5.6, 2.4), "Exhibit: two rows of pads")
    entity("clock_source", "The click track: two bars of sixteenths, a loop, placed on the plinth",
           parent=r, transform=tf((0.0, 1.0, 0.0)),
           audio_source={"file": "audio/clock.wav", "loop": True, "spatial": True, "volume": 0.0, "autoplay": False,
                         "min_distance": 6.5, "max_distance": 16.0, "rolloff": 1.0, "bus": "sfx"})
    part("clock_rail_a", (0.0, 1.28, -0.35), "box", (5.2, 0.05, 0.05), IRON, parent=r, metal=0.8)
    part("clock_rail_d", (0.0, 0.5, 0.25), "box", (5.2, 0.05, 0.05), IRON, parent=r, metal=0.8)
    for s in (-1, 1):
        post(f"clock_post_a_{'l' if s < 0 else 'r'}", r, s * 2.6, -0.35, 1.28, 0.06)
        post(f"clock_post_d_{'l' if s < 0 else 'r'}", r, s * 2.6, 0.25, 0.5, 0.06)
    for i in range(16):
        x = -2.4 + i * 0.32
        big = i % 4 == 0
        sz = 0.26 if big else 0.2
        part(f"clock_a_{i:02d}", (x, 1.28, -0.35), "box", (sz, sz, 0.08), [0.09, 0.09, 0.10, 1.0], parent=r,
             rough=0.3, emissive=DARK, shadows=False)
        part(f"clock_d_{i:02d}", (x, 0.5, 0.25), "box", (sz, sz, 0.08), [0.09, 0.09, 0.10, 1.0], parent=r,
             rough=0.3, emissive=DARK, shadows=False)
    lamp("clock_lamp", (0.0, 2.2, 0.6), 0.14, BUS_LIGHT["sfx"], parent=r, light=1.6, reach=9.0)


def ex_bench(k):
    banner(15, "The bench: one sound, every option")
    r = root(k, "bench", (3.0, 2.4), "Exhibit: the bench", screen=False)
    part("bench_table", (0.0, 0.42, 0.2), "box", (1.6, 0.06, 0.8), MAPLE, parent=r, rough=0.5)
    for sx in (-1, 1):
        for sz in (-1, 1):
            post(f"bench_leg_{'l' if sx < 0 else 'r'}{'b' if sz < 0 else 'f'}", r, sx * 0.72, 0.2 + sz * 0.32, 0.42,
                 0.05)
    part("bench_key", (0.0, 0.5, 0.2), "box", (0.5, 0.1, 0.3), BRASS, parent=r, metal=1.0, rough=0.3)
    lamp("bench_table_lamp", (-0.55, 0.62, 0.2), 0.16, [0.9, 0.85, 0.75], parent=r, light=1.4, reach=7.0)


EXHIBITS = [ex_source, ex_rolloff, ex_carillon, ex_loops, ex_pitch, ex_buses, ex_duck, ex_lowpass, ex_triggers,
            ex_clock, ex_bench]
for k, make in enumerate(EXHIBITS):
    make(k)

# The bench's sound: a lamp the director puts wherever the sound is played
banner("", "The bench's lamp: where its sound is, out along the line from the plinth")
lamp("bench_lamp", place(10, (0.0, 2.0, -3.0)), 0.4, BUS_LIGHT["bells"])

with open(SCENE, "w", encoding="utf-8", newline="\n") as fh:
    fh.write("\n".join(out))
print(f"{os.path.relpath(SCENE)}: {sum(1 for line in out if line.startswith('[entities.') and line.count('.') == 1)} entities")
