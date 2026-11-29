"""Write demos/cascade/cascade.scene.toml and the helix track's spec.

    python demos/cascade/tools/build_scene.py

Cascade is a hall of physics exhibits round a marble machine. The machine
and the eleven exhibits are geometry worth computing (a lift of slats whose
tops must meet, a helix, a ring of plinths turned to face the middle), so the
scene is written from here: edit this file and run it again rather than
editing the scene. The tour is tour.toml; the director is
scripts/cascade.rhai.

Exhibit k stands on the ring, described in its own frame: x along the ring
(to the right, seen from the machine), y up from the plinth's top, z toward
the machine. Each exhibit is a root entity (`ex_<id>`) placed and turned
there, and its parts are its children, so their positions here are the
exhibit's own. Bodies are placed from their world matrix, so a dynamic body
under a turned root falls straight down all the same.
"""

import math
import os

HERE = os.path.dirname(os.path.abspath(__file__))
DEMO = os.path.normpath(os.path.join(HERE, ".."))
SCENE = os.path.join(DEMO, "cascade.scene.toml")
SPECS = os.path.join(DEMO, "specs")

# ---------------------------------------------------------------------------
#  The palette
# ---------------------------------------------------------------------------

STONE = [0.56, 0.53, 0.49, 1.0]
STONE_DARK = [0.22, 0.21, 0.2, 1.0]
WALNUT = [0.30, 0.17, 0.09, 1.0]
MAPLE = [0.72, 0.55, 0.34, 1.0]
BRASS = [0.86, 0.64, 0.33, 1.0]
STEEL = [0.70, 0.72, 0.75, 1.0]
GLASS = [0.75, 0.85, 0.95, 0.16]
INK = [0.08, 0.08, 0.09, 1.0]
PAPER = [0.93, 0.90, 0.84, 1.0]
# The marbles' lacquer: vermilion, saffron, teal, ink blue, cream, plum
MARBLES = [
    [0.86, 0.24, 0.14, 1.0],
    [0.95, 0.63, 0.10, 1.0],
    [0.12, 0.58, 0.56, 1.0],
    [0.16, 0.27, 0.56, 1.0],
    [0.94, 0.90, 0.82, 1.0],
    [0.50, 0.20, 0.38, 1.0],
]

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


def block(name, pos, size, color, body=None, rot=None, parent=None, comment=None,
          rough=0.6, metal=0.0, fr=None, rest=None, show=True, collide=True,
          layer=None, mask=None, sensor=None, mass=None, script=None, emissive=None):
    """A box drawn from its bounds; with `body` it has a box collider of its size."""
    hx, hy, hz = (s / 2 for s in size)
    t = dict(transform=tf(pos, rot))
    if parent:
        t["parent"] = parent
    if show:
        t["archetype"] = "furniture"
        t["bounds"] = {"min": [-hx, -hy, -hz], "max": [hx, hy, hz]}
        t["material"] = mat(color, rough, metal, emissive)
    if body and collide:
        t["collider"] = {"shape": "box", "size": list(size), "friction": fr, "restitution": rest,
                         "layer": layer, "mask": mask, "is_sensor": sensor}
        t["rigidbody"] = {"body_type": body, "mass": mass}
    if script:
        t["script"] = {"source": script}
    entity(name, comment, **t)


def shaped(name, pos, shape, size, color, body="dynamic", rot=None, parent=None, rough=0.4, metal=0.0,
           fr=None, rest=None, mass=None, damping=None, adamp=None, joint=None, comment=None, script=None,
           layer=None, mask=None):
    """A body of any shape at unit scale, its collider `size` in metres, drawn
    by its own `bounds` in the same shape and size (`bounds.shape`), so it
    looks like its collider. Unscaled, so it can be jointed: a joint's anchor
    is metres along its body's axes."""
    t = dict(transform=tf(pos, rot))
    if parent:
        t["parent"] = parent
    t.update(drawn(shape, size, color, rough, metal))
    if body:
        t["collider"] = {"shape": shape, "size": list(size), "friction": fr, "restitution": rest,
                         "layer": layer, "mask": mask}
        t["rigidbody"] = {"body_type": body, "mass": mass, "linear_damping": damping, "angular_damping": adamp}
    if script:
        t["script"] = {"source": script}
    entity(name, comment, **t)
    if joint:
        w(f"[entities.{name}.joint]")
        for kk, vv in joint.items():
            w(f"{kk} = {f(vv)}")
        w()


def drawn(shape, size, color, rough=0.4, metal=0.0):
    """The tables that draw a box, sphere, capsule or cylinder of `size` (its
    collider's size) with no model: bounds round the middle, in that shape.
    A capsule or cylinder stands along y."""
    hx, hy, hz = (v / 2 for v in size)
    b = {"min": [-hx, -hy, -hz], "max": [hx, hy, hz]}
    if shape != "box":
        b["shape"] = shape
    return dict(archetype="furniture", bounds=b, material=mat(color, rough, metal))


def unit_shape(shape):
    """Bounds of a unit round shape (a capsule 2 m tall, as its collider's
    size [1, 2, 1]), which an entity's scale sizes: for a part that is never
    jointed, so it may scale."""
    hy = 1.0 if shape == "capsule" else 0.5
    return dict(archetype="furniture", bounds={"min": [-0.5, -hy, -0.5], "max": [0.5, hy, 0.5], "shape": shape})


def look(name, parent, pos, shape, size, color, rot=None, rough=0.4, metal=0.0):
    """A part that only draws, riding on its parent (if it has one)."""
    t = dict(transform=tf(pos, rot), **drawn(shape, size, color, rough, metal))
    if parent:
        t["parent"] = parent
    entity(name, **t)


def ball(name, pos, d, color, body="dynamic", parent=None, rough=0.18, metal=0.0,
         fr=0.4, rest=0.3, mass=None, damping=None, layer=None, mask=None, comment=None):
    t = dict(transform=tf(pos), **drawn("sphere", [d, d, d], color, rough, metal),
             collider={"shape": "sphere", "size": [d, d, d], "friction": fr, "restitution": rest,
                       "layer": layer, "mask": mask},
             rigidbody={"body_type": body, "mass": mass,
                        "linear_damping": damping, "angular_damping": damping})
    if parent:
        t["parent"] = parent
    entity(name, comment, **t)


# ---------------------------------------------------------------------------
#  The marble machine, in the middle of the hall (world coordinates)
# ---------------------------------------------------------------------------
#
#   basin -> stair lift (+x, rising) -> top shelf through the gate -> helix
#   round a brass column (2.5 turns down) -> glockenspiel (-x, eight chime
#   bars stepping down) -> basin
#
# The lift is 14 kinematic slats. Slat i's top is a thin cap leaning toward
# +x by TILT, so a marble on it rolls against the next slat. Even and odd
# slats move in antiphase over TRAVEL: when slat i is up and slat i + 1 down,
# i's low edge meets i + 1's high edge and the marble rolls across, one step
# a half-period. The director (scripts/cascade.rhai) moves them.

MR = 0.11                  # marble radius
N_MARBLES = 22
LIFT_N = 14
LIFT_W = 0.34              # slat thickness along x
LIFT_D = 0.34              # the channel's width (z)
LIFT_H = 0.2               # step between slats' rest heights
LIFT_TILT = 12.0           # the caps' lean, degrees
LIFT_X0 = -3.0             # slat 0's centre
LIFT_BASE = 0.9            # slat 0's top at rest
SLAT_H = 3.2               # each slat's height (most of it hidden in the housing)
DROP = LIFT_W * math.tan(math.radians(LIFT_TILT))
TRAVEL = LIFT_H + DROP
LIFT_TOP = LIFT_BASE + (LIFT_N - 1) * LIFT_H + TRAVEL
LIFT_END = LIFT_X0 + (LIFT_N - 1) * LIFT_W + LIFT_W / 2

HELIX_R = 1.15
HELIX_CX = 2.45
HELIX_CZ = HELIX_R          # so the helix's first point is on z = 0, heading +x
HELIX_TOP = LIFT_TOP - 0.10
HELIX_TURNS = 2.5
HELIX_BOTTOM = 2.08
TROUGH_IN = 0.30            # inner width of the track's channel
TROUGH_WALL = 0.11

GLOCK_Z = HELIX_CZ + HELIX_R
GLOCK_X0 = HELIX_CX - 0.45  # the first bar's high end
GLOCK_BARS = 8
GLOCK_LEN = 0.7
GLOCK_SLOPE = 0.03
GLOCK_STEP = 0.035
GLOCK_TOP = HELIX_BOTTOM - 0.035


def glock_bar(k):
    """Bar k's centre x, its high end's top y, and its length."""
    x_hi = GLOCK_X0 - k * GLOCK_LEN
    y_hi = GLOCK_TOP - k * (GLOCK_LEN * GLOCK_SLOPE + GLOCK_STEP)
    return x_hi - GLOCK_LEN / 2, y_hi, GLOCK_LEN


GLOCK_END_X = GLOCK_X0 - GLOCK_BARS * GLOCK_LEN
GLOCK_END_Y = glock_bar(GLOCK_BARS - 1)[1] - GLOCK_LEN * GLOCK_SLOPE

# The return: a channel from under the last chime, round a U-turn, into
# slat 0. It is the queue: marbles wait in it single file, which is the one
# arrangement that can't jam (an open basin feeding a one-marble gutter
# arched within ten seconds)
RETURN_X0 = GLOCK_END_X - 0.02
RETURN_Y0 = GLOCK_END_Y - 0.03
RETURN_R = HELIX_R
RETURN_CX = -4.1
RETURN_END = LIFT_X0 - LIFT_W / 2 - 0.004
RETURN_Y1 = LIFT_BASE + DROP + 0.012           # 1.2 cm over slat 0's high edge at rest


def return_points():
    pts = [[RETURN_X0, RETURN_Y0, GLOCK_Z], [RETURN_CX, None, GLOCK_Z]]
    n = 14
    for i in range(1, n):
        a = math.pi / 2 + math.pi * i / n
        pts.append([RETURN_CX + RETURN_R * math.cos(a), None, RETURN_R + RETURN_R * math.sin(a)])
    pts += [[RETURN_CX, None, 0.0], [RETURN_END, RETURN_Y1, 0.0]]
    # heights fall evenly with the distance along the path
    d = [0.0]
    for a, b in zip(pts, pts[1:]):
        d.append(d[-1] + math.hypot(b[0] - a[0], b[2] - a[2]))
    for p, s in zip(pts, d):
        p[1] = RETURN_Y0 + (RETURN_Y1 - RETURN_Y0) * s / d[-1]
    return pts


def helix_points():
    """The track's path: a lead-in along +x, 2.5 turns down, a lead-out along -x."""
    pts = [[HELIX_CX - 0.55, HELIX_TOP + 0.02, 0.0], [HELIX_CX - 0.25, HELIX_TOP + 0.01, 0.0]]
    a0 = -math.pi / 2
    total = HELIX_TURNS * 2 * math.pi
    n = 60
    for i in range(n + 1):
        k = i / n
        a = a0 + total * k
        y = HELIX_TOP + (HELIX_BOTTOM - HELIX_TOP) * k
        pts.append([HELIX_CX + HELIX_R * math.cos(a), y, HELIX_CZ + HELIX_R * math.sin(a)])
    pts.append([HELIX_CX - 0.25, HELIX_BOTTOM - 0.008, GLOCK_Z])
    pts.append([HELIX_CX - 0.50, HELIX_BOTTOM - 0.015, GLOCK_Z])
    # pts[2] (a = -90 degrees) is (CX, top, 0): the lead-in joins it heading +x
    return pts


# A track is one spec, drawn and collided on: its mesh collider is the
# drawn model's own 5 cm segments (a ball crosses their edges smoothly since
# Flint#1767, so the collider needs no coarse copy)
DRAWN_SPACING = 0.05


def write_sweep_spec(name, points, spacing, description, notes, color="#d9a35a", folder=SPECS):
    wi, wt, fl = TROUGH_IN / 2, 0.03, 0.03
    # A U channel, closed so it is a solid: outer walls, the floor under the
    # path, inner walls; the marble rolls on up = 0
    profile = [[-wi - wt, TROUGH_WALL], [-wi - wt, -fl], [wi + wt, -fl], [wi + wt, TROUGH_WALL],
               [wi, TROUGH_WALL], [wi, 0.0], [-wi, 0.0], [-wi, TROUGH_WALL]]
    lines = [f"# {line}" for line in notes] + [
        "# Written by tools/build_scene.py (edit that and run it again).",
        "#",
        f"#   flint gen demos/cascade/specs/{name}.procgen.toml -o {name}.glb",
        "",
        'generator = "sweep_v1"',
        "",
        "[meta]",
        f'name = "{name}"',
        f'description = "{description}"',
        'version = "1.0.0"',
        'tags = ["sweep", "track", "cascade"]',
        "",
        "[seed]",
        'mode = "fixed"',
        "value = 1",
        "",
        "[params]",
        f"spacing = {f(spacing)}",
        f"profile = {f(profile)}",
        f'color = "{color}"',
        "metallic = 1.0",
        "roughness = 0.32",
        "",
    ]
    for p in points:
        lines += ["[[params.control_points]]", f"position = {f(p)}", ""]
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, f"{name}.procgen.toml"), "w", newline="\n") as fh:
        fh.write("\n".join(lines))


def write_track_specs():
    for track, pts, what, words in (
        ("helix", helix_points(), "two and a half turns of a helix",
         "the marble track from the lift's top shelf, two and a half turns down round the brass column"),
        ("return", return_points(), "a U-turn from the last chime into the lift",
         "the return: from under the last chime round a U-turn into the lift, where marbles queue"),
    ):
        write_sweep_spec(f"cascade_{track}", pts, DRAWN_SPACING, f"A U-channel marble track, {what}",
                         [f"Cascade's {track}, drawn: {words}."])


def machine():
    w("# ---------------------------------------------------------------------------")
    w("#  The marble machine")
    w("# ---------------------------------------------------------------------------")
    w()
    block("dais", (-0.6, 0.15, 1.0), (10.4, 0.3, 5.4), STONE_DARK, body="static",
          comment="The machine's dais: dark stone", rough=0.8)

    # --- The lift: slats and their caps, a housing behind and glass in front
    for i in range(LIFT_N):
        x = LIFT_X0 + i * LIFT_W
        top = LIFT_BASE + i * LIFT_H
        name = f"slat_{i:02d}"
        block(name, (x, top - SLAT_H / 2, 0.0), (LIFT_W - 0.012, SLAT_H, LIFT_D),
              MAPLE if i % 2 else WALNUT, body="kinematic", rough=0.55, fr=0.0,
              comment="Lift slat 0: kinematic, moved by the director" if i == 0 else None)
        cap_len = LIFT_W / math.cos(math.radians(LIFT_TILT)) - 0.012
        block(f"cap_{i:02d}", (0.0, SLAT_H / 2 + DROP / 2 - 0.018, 0.0), (cap_len, 0.036, LIFT_D),
              BRASS, body="kinematic", rot=(0.0, 0.0, -LIFT_TILT), parent=name, rough=0.35,
              metal=1.0, fr=0.3)
    # the walls run on past slat 0 over the queue's head, where a marble the
    # queue presses against a rising slat is squeezed upward
    lift_mid = (LIFT_X0 - 0.9 + LIFT_END) / 2
    lift_len = LIFT_END - (LIFT_X0 - 0.9) + 0.1
    block("lift_back", (lift_mid, 0.95, -LIFT_D / 2 - 0.03), (lift_len, 1.3, 0.06), WALNUT,
          body="static", rough=0.7, comment="The lift's back wall, stepping up behind the slats, and its front glass")
    for i in range(LIFT_N):
        x = LIFT_X0 + i * LIFT_W
        top = LIFT_BASE + i * LIFT_H + TRAVEL + 0.45
        block(f"lift_back_{i:02d}", (x, (1.55 + top) / 2, -LIFT_D / 2 - 0.03), (LIFT_W + 0.002, top - 1.55, 0.06),
              WALNUT if i % 2 else [0.26, 0.15, 0.08, 1.0], body="static", rough=0.7)
    block("lift_glass", (lift_mid, 2.6, LIFT_D / 2 + 0.02), (lift_len, 3.4, 0.03), GLASS,
          body="static", rough=0.05)
    # the housing hides the slats' feet below the dais
    block("lift_housing", ((LIFT_X0 + LIFT_END) / 2, 0.55, 0.0), (LIFT_END - LIFT_X0 + 0.3, 0.5, LIFT_D + 0.16), WALNUT,
          rough=0.7, comment="The housing over the slats' feet (drawn only)")

    # --- The top shelf, through the gate, into the helix
    shelf_x0, shelf_x1 = LIFT_END + 0.006, HELIX_CX - 0.5
    sl = shelf_x1 - shelf_x0
    shelf_tilt = math.degrees(math.atan2(LIFT_TOP - 0.004 - (HELIX_TOP + 0.03), sl))
    sy = LIFT_TOP - 0.004 - sl / 2 * math.tan(math.radians(shelf_tilt)) - 0.02
    block("shelf", ((shelf_x0 + shelf_x1) / 2, sy, 0.0), (sl / math.cos(math.radians(shelf_tilt)) + 0.04, 0.04, LIFT_D),
          BRASS, body="static", rot=(0.0, 0.0, -shelf_tilt), rough=0.35, metal=1.0, fr=0.3,
          comment="The top shelf: from the last slat to the helix")
    # under the shelf's start: a marble thrown up at the lift's top can come
    # down on the last slat while it is low and roll on under the thin shelf
    lip_top = LIFT_TOP - 0.004 - 0.045
    block("shelf_lip", (shelf_x0 + 0.03, lip_top - 0.2, 0.0), (0.05, 0.4, LIFT_D), BRASS, body="static",
          rough=0.35, metal=1.0, comment="The shelf's lip: closes the gap under its start")
    for s, zz in (("n", -1), ("s", 1)):
        block(f"shelf_rail_{s}", ((shelf_x0 + shelf_x1) / 2, sy + 0.08, zz * (LIFT_D / 2 + 0.015)),
              (sl + 0.1, 0.16, 0.03), BRASS, body="static", rot=(0.0, 0.0, -shelf_tilt),
              rough=0.35, metal=1.0)
    gx = (shelf_x0 + shelf_x1) / 2
    entity("gate", "The gate: a brass ring the marbles roll through, and a sensor in it that counts them",
           transform=tf((gx, sy + 0.16, 0.0), (90.0, 0.0, 90.0), 0.62), model={"asset": "cascade_torus"},
           material=mat(BRASS, 0.3, 1.0))
    block("gate_sensor", (gx, sy + 0.14, 0.0), (0.12, 0.2, LIFT_D - 0.04), BRASS, body="static",
          sensor=True, show=False, script="gate.rhai")

    # --- The helix and its column
    entity("helix", "The helix: a swept channel (specs/cascade_helix.procgen.toml), colliding on its own triangles",
           transform=tf((0.0, 0.0, 0.0)), model={"asset": "cascade_helix"},
           collider={"shape": "mesh", "friction": 0.35, "restitution": 0.1},
           rigidbody={"body_type": "static"})
    entity("column", "The brass column the helix winds round",
           transform=tf((HELIX_CX, 2.15, HELIX_CZ), scale=[0.24, 3.7, 0.24]),
           **unit_shape("cylinder"), material=mat(BRASS, 0.3, 1.0))
    entity("column_cap", transform=tf((HELIX_CX, 4.05, HELIX_CZ), scale=0.34), **unit_shape("sphere"),
           material=mat(BRASS, 0.25, 1.0))

    # --- The glockenspiel: eight bars stepping down, rails either side
    for k in range(GLOCK_BARS):
        cx, y_hi, ln = glock_bar(k)
        tilt = math.degrees(math.atan(GLOCK_SLOPE))
        cy = y_hi - ln / 2 * GLOCK_SLOPE - 0.02
        tint = [BRASS[0] - 0.03 * k, BRASS[1] - 0.025 * k, BRASS[2] + 0.02 * k, 1.0]
        block(f"chime_{k}", (cx, cy, GLOCK_Z), (ln - 0.004, 0.04, TROUGH_IN + 0.02), tint,
              body="static", rot=(0.0, 0.0, tilt), rough=0.28, metal=1.0, fr=0.3, rest=0.2,
              script="chime.rhai", emissive=[0.0, 0.0, 0.0],
              comment="Chime 0: a static bar whose script hears every marble that lands on it" if k == 0 else None)
    run = GLOCK_X0 - GLOCK_END_X
    mid_y = (GLOCK_TOP + GLOCK_END_Y) / 2
    rail_tilt = math.degrees(math.atan2(GLOCK_TOP - GLOCK_END_Y, run))
    for s, zz in (("n", -1), ("s", 1)):
        rz = GLOCK_Z + zz * (TROUGH_IN / 2 + 0.025)
        block(f"glock_rail_{s}", ((GLOCK_X0 + GLOCK_END_X) / 2, mid_y + 0.07, rz),
              (run + 0.1, 0.18, 0.03), STEEL, body="static", rot=(0.0, 0.0, rail_tilt), show=False)
        # drawn: a thin brass rod at the marbles' middle, so the chimes show
        look(f"glock_rod_{s}", None, ((GLOCK_X0 + GLOCK_END_X) / 2, mid_y + 0.1, rz), "cylinder",
             [0.022, run + 0.1, 0.022], BRASS, rot=(0.0, 0.0, 90.0 + rail_tilt), rough=0.3, metal=1.0)
    for k in range(GLOCK_BARS + 1):
        x = GLOCK_X0 - k * GLOCK_LEN
        y = GLOCK_TOP - k * (GLOCK_LEN * GLOCK_SLOPE + GLOCK_STEP)
        entity(f"glock_post_{k}", transform=tf((x, (y + 0.3) / 2, GLOCK_Z - TROUGH_IN / 2 - 0.06), scale=[0.05, y - 0.3, 0.05]),
               **unit_shape("cylinder"), material=mat(BRASS, 0.3, 1.0))

    # --- The return, where the marbles queue for the lift
    entity("return", "The return: a swept channel round a U-turn into the lift; the marbles queue in it",
           transform=tf((0.0, 0.0, 0.0)), model={"asset": "cascade_return"},
           collider={"shape": "mesh", "friction": 0.35, "restitution": 0.1},
           rigidbody={"body_type": "static"})
    for k, p in enumerate(return_points()[2:-1:3]):
        entity(f"return_post_{k}", transform=tf((p[0], (p[1] + 0.3) / 2 - 0.02, p[2]), scale=[0.05, p[1] - 0.34, 0.05]),
               **unit_shape("cylinder"), material=mat(BRASS, 0.3, 1.0))

    # --- The marbles, queued single file from the lift back up the return
    pts = return_points()
    d = [0.0]
    for a, b in zip(pts, pts[1:]):
        d.append(d[-1] + math.dist(a, b))

    def along(s):
        """The point s metres back up the return from its end."""
        s = d[-1] - s
        for i in range(len(pts) - 1):
            if d[i + 1] >= s:
                k = (s - d[i]) / (d[i + 1] - d[i])
                return [pts[i][j] + (pts[i + 1][j] - pts[i][j]) * k for j in range(3)]
        return pts[0]

    hp = helix_points()
    on_helix = [hp[4 + 7 * i] for i in range(8)]          # eight down the helix
    on_glock = [[glock_bar(k)[0], glock_bar(k)[1] - 0.012, GLOCK_Z] for k in (1, 4, 6)]
    for k in range(N_MARBLES):
        col = MARBLES[k % len(MARBLES)]
        if k < len(on_helix):
            p = on_helix[k]
        elif k < len(on_helix) + len(on_glock):
            p = on_glock[k - len(on_helix)]
        else:
            p = along(0.13 + (k - len(on_helix) - len(on_glock)) * (2 * MR + 0.005))
        ball(f"marble_{k:02d}", (p[0], p[1] + MR + 0.005, p[2]), 2 * MR, col, fr=0.35, rest=0.25, mass=0.05,
             damping=0.25, comment=f"A marble: dynamic, one of {N_MARBLES} that go round for ever" if k == 0 else None)


# ---------------------------------------------------------------------------
#  The ring of exhibits
# ---------------------------------------------------------------------------

RING = 13.5           # metres from the machine to each plinth's centre
SLOTS = 11
TOP = 0.5             # the plinths' height: an exhibit's y = 0 is the top
CENTRE = (-0.6, 0.0, 1.0)   # the machine's middle, which the ring is round
EXHIBITS = ["bodies", "shapes", "bounce", "dominoes", "joints", "chain",
            "motors", "layers", "rays", "paths", "bench"]


def slot_deg(k):
    # slot 0 stands behind the machine's helix end, the ring running clockwise
    # seen from above, so the tour walks round with the sun
    return 90.0 - k * 360.0 / SLOTS


def place(k, local):
    """An exhibit-frame point to world, for slot k."""
    th = math.radians(slot_deg(k))
    out = (math.sin(th), 0.0, math.cos(th))      # from the middle outward
    right = (-math.cos(th), 0.0, math.sin(th))   # along the ring, seen from the middle
    lx, ly, lz = local
    c = CENTRE
    return [c[i] + RING * out[i] + lx * right[i] + ly * (i == 1) - lz * out[i] for i in range(3)]


def facing(k):
    """The y rotation that turns an entity's +z toward the middle."""
    return slot_deg(k) + 180.0


def root(k, name, size, comment):
    """An exhibit's root, on its plinth's top, and the plinth (a static body)."""
    p = place(k, (0.0, 0.0, 0.0))
    p[1] = TOP
    rid = f"ex_{name}"
    entity(rid, comment, transform=tf(p, (0.0, facing(k), 0.0)))
    w_, d_ = size
    block(f"plinth_{name}", (0.0, -TOP / 2, 0.0), (w_, TOP, d_), WALNUT, body="static", parent=rid, rough=0.65)
    block(f"plinth_{name}_lip", (0.0, -0.02, d_ / 2 + 0.01), (w_ + 0.02, 0.04, 0.02), BRASS, parent=rid,
          rough=0.3, metal=1.0)
    return rid


def ex_bodies(k):
    r = root(k, "bodies", (6.4, 3.6), "Exhibit 1, bodies: static, kinematic and dynamic, and a scale that changes")
    # static: a stone arch, which nothing moves
    block("bodies_arch_l", (2.15, 0.45, 0.0), (0.3, 0.9, 0.5), STONE, body="static", parent=r)
    block("bodies_arch_r", (2.95, 0.45, 0.0), (0.3, 0.9, 0.5), STONE, body="static", parent=r)
    block("bodies_arch_top", (2.55, 1.0, 0.0), (1.2, 0.2, 0.6), STONE, body="static", parent=r)
    # kinematic: a turntable the director turns, carrying dynamic blocks
    entity("bodies_turntable", "The turntable: a kinematic cylinder the director turns with set_rotation",
           parent=r, transform=tf((-0.9, 0.06, 0.0), scale=[2.7, 0.12, 2.7]), **unit_shape("cylinder"),
           material=mat(MAPLE, 0.5), collider={"shape": "cylinder", "size": [1.0, 1.0, 1.0], "friction": 0.8},
           rigidbody={"body_type": "kinematic"})
    for i in range(9):
        a = 2 * math.pi * i / 9
        rr = 0.55 + 0.45 * (i % 2)
        col = MARBLES[i % len(MARBLES)]
        x, z = -0.9 + rr * math.cos(a), rr * math.sin(a)
        block(f"bodies_block_{i}", (x, 0.12 + 0.13 + 0.01, z), (0.26, 0.26, 0.26), col, body="dynamic", parent=r,
              rot=(0.0, math.degrees(a), 0.0), fr=0.8, rough=0.35)
    # kinematic: a crate that breathes (set_scale) with a marble on it
    block("bodies_crate", (1.1, 0.3, -0.9), (0.6, 0.6, 0.6), MAPLE, body="kinematic", parent=r, rough=0.5,
          comment="A crate the director scales: its collider is remade at each new size, lifting what sits on it")
    ball("bodies_crate_ball", (1.1, 0.72, -0.9), 0.24, MARBLES[1], parent=r, rest=0.1, damping=0.6)
    # dynamic: a marble that rolls under the arch, down a ramp and back up
    block("bodies_ramp_a", (1.75, 0.18, 0.8), (1.6, 0.06, 0.5), STONE, body="static", parent=r,
          rot=(0.0, 0.0, -11.0), rough=0.5)
    block("bodies_ramp_b", (3.35, 0.18, 0.8), (1.6, 0.06, 0.5), STONE, body="static", parent=r,
          rot=(0.0, 0.0, 11.0), rough=0.5)
    ball("bodies_roller", (1.05, 0.62, 0.8), 0.26, MARBLES[0], parent=r, fr=0.5, rest=0.2, mass=1.0,
         comment="The roller: dynamic, Rapier's to move; the director throws it back up the ramp with apply_impulse")
    # end stops at both ramps' high ends, so a kick too hard comes back
    block("bodies_ramp_stop_w", (0.93, 0.42, 0.8), (0.06, 0.24, 0.5), STONE, body="static", parent=r, rough=0.5)
    block("bodies_ramp_stop_e", (4.17, 0.42, 0.8), (0.06, 0.24, 0.5), STONE, body="static", parent=r, rough=0.5)
    for s in (-1, 1):
        block(f"bodies_ramp_wall_{'n' if s < 0 else 's'}", (2.55, 0.3, 0.8 + s * 0.27), (3.3, 0.6, 0.04), GLASS,
              body="static", parent=r)


def ex_shapes(k):
    r = root(k, "shapes", (6.0, 3.6), "Exhibit 2, shapes: box, sphere, capsule, cylinder and convex bodies, a mesh bowl")
    # a chute down into the bowl; the director drops a shape at its top every few seconds
    block("shapes_chute", (-1.45, 1.2, -0.1), (2.4, 0.06, 0.9), STONE, body="static", parent=r,
          rot=(0.0, 0.0, -32.0), rough=0.5, fr=0.15)
    for s in (-1, 1):
        block(f"shapes_chute_wall_{'n' if s < 0 else 's'}", (-1.45, 1.35, -0.1 + s * 0.47), (2.4, 0.3, 0.04), GLASS,
              body="static", parent=r, rot=(0.0, 0.0, -32.0))
    entity("shapes_bowl", "The bowl: a static `mesh` collider, its own triangles (models/cascade_bowl.glb)",
           parent=r, transform=tf((1.0, 0.03, 0.0), scale=[1.45, 1.0, 1.45]), model={"asset": "cascade_bowl"},
           material=mat(STEEL, 0.25, 1.0), collider={"shape": "mesh", "friction": 0.4, "restitution": 0.15},
           rigidbody={"body_type": "static"})


def ex_bounce(k):
    r = root(k, "bounce", (6.4, 3.6), "Exhibit 3, bounce and grip: restitution 0 to 0.95, friction 0.05 to 0.8")
    for i in range(5):
        x = -2.6 + i * 0.75
        e = [0.0, 0.25, 0.5, 0.75, 0.95][i]
        block(f"bounce_pad_{i}", (x, 0.04, -0.6), (0.6, 0.08, 0.6), [0.25 + 0.15 * e, 0.22, 0.2 + 0.1 * e, 1.0],
              body="static", parent=r, rest=0.0, rough=0.4,
              comment="Bounce pads: restitution 0; each ball says restitution_combine = max, so it bounces as itself" if i == 0 else None)
        entity(f"bounce_tube_{i}", parent=r, transform=tf((x, 1.6, -0.6), scale=[0.34, 3.0, 0.34]),
               **unit_shape("cylinder"), material=mat(GLASS, 0.05))
    # the grip slope: one incline, four blocks of four frictions
    block("grip_slope", (1.85, 0.62, -0.25), (2.4, 0.08, 2.4), STONE, body="static", parent=r,
          rot=(25.0, 0.0, 0.0), fr=0.0, rough=0.5,
          comment="The grip slope: 25 degrees, rising away, friction 0; each block says friction_combine = max, so it grips as itself and holds over tan 25 = 0.47")
    block("grip_stop", (1.85, 0.12, 0.95), (2.4, 0.24, 0.1), WALNUT, body="static", parent=r)


def ex_dominoes(k):
    r = root(k, "dominoes", (6.6, 3.6), "Exhibit 4, dominoes: momentum passed along a line of bodies")
    # the hammer: a hinged arm the director swings with a joint motor
    block("dominoes_post", (-2.62, 0.6, -0.62), (0.12, 1.2, 0.12), BRASS, body="static", parent=r, rough=0.3, metal=1.0)
    block("dominoes_bracket", (-2.62, 0.99, -0.48), (0.08, 0.06, 0.3), BRASS, parent=r, rough=0.3, metal=1.0)
    block("dominoes_hammer", (-2.62, 0.62, -0.35), (0.08, 0.7, 0.08), WALNUT, body="dynamic", parent=r,
          mass=0.5, comment="The hammer: a hinge with a motor; the director swings its motor_target")
    w("[entities.dominoes_hammer.joint]")
    w('type = "hinge"')
    w('parent = "dominoes_post"')
    w("anchor = [0.0, 0.35, 0.0]")
    w("axis = [0.0, 0.0, 1.0]")
    w("motor_stiffness = 60.0")
    w("motor_damping = 6.0")
    w()


def ex_joints(k):
    r = root(k, "joints", (6.4, 3.6), "Exhibit 5, joints: hinge, prismatic, spherical and fixed")
    block("joints_beam", (0.0, 2.6, -0.4), (5.6, 0.14, 0.14), BRASS, body="static", parent=r, rough=0.3, metal=1.0)
    for s in (-1, 1):
        block(f"joints_leg_{'w' if s < 0 else 'e'}", (s * 2.75, 1.3, -0.4), (0.12, 2.6, 0.12), BRASS, body="static",
              parent=r, rough=0.3, metal=1.0)
    pivot_y = 2.53
    # hinge: a pendulum let go from 70 degrees, on a hinge about z. The bob is
    # the body; its anchor is the pivot, L above it along its own +y
    L, a = 1.1, math.radians(70)
    px = -1.9
    shaped("joints_hinge_bob", (px + L * math.sin(a), pivot_y - L * math.cos(a), -0.4), "sphere", [0.3, 0.3, 0.3],
           MARBLES[0], rot=(0.0, 0.0, 70.0), parent=r, mass=1.0, rough=0.2,
           joint={"type": "hinge", "parent": "joints_beam", "anchor": [0.0, L, 0.0], "axis": [0.0, 0.0, 1.0]},
           comment="Hinge: a pendulum let go from 70 degrees, undamped, so it swings on")
    look("joints_hinge_rod", "joints_hinge_bob", (0.0, L / 2, 0.0), "cylinder", [0.035, L, 0.035], STEEL, rough=0.3, metal=1.0)
    # prismatic: a sprung plate on a vertical slider; the director drops a ball on it
    block("joints_spring_base", (-0.55, 0.05, -0.4), (0.7, 0.1, 0.7), STEEL, body="static", parent=r, rough=0.3, metal=1.0)
    block("joints_spring_plate", (-0.55, 0.6, -0.4), (0.6, 0.06, 0.6), MARBLES[2], body="dynamic", parent=r,
          mass=1.0, comment="Prismatic: a plate on a vertical slider, held up by its motor as a spring")
    w("[entities.joints_spring_plate.joint]")
    w('type = "prismatic"')
    w('parent = "joints_spring_base"')
    w("axis = [0.0, 1.0, 0.0]")
    w("limits = [-0.45, 0.6]")
    w("motor_stiffness = 90.0")
    w("motor_damping = 1.2")
    w()
    look("joints_spring_rod", "joints_spring_base", (0.0, 0.3, 0.0), "cylinder", [0.05, 0.6, 0.05], STEEL, rough=0.3, metal=1.0)
    # spherical: a rope of five links from a kinematic anchor the director circles
    # a crank under the beam, which the director turns: the anchor rides on its tip
    look("joints_crank_hub", r, (0.75, 2.5, -0.4), "cylinder", [0.07, 0.06, 0.07], STEEL, rough=0.3, metal=1.0)
    entity("joints_crank", "The crank: drawn only, turned by the director; the rope's anchor rides its tip",
           parent=r, transform=tf((0.75, 2.49, -0.4)))
    block("joints_crank_arm", (0.16, 0.0, 0.0), (0.34, 0.03, 0.045), STEEL, parent="joints_crank", rough=0.3, metal=1.0)
    block("joints_rope_anchor", (1.07, 2.45, -0.4), (0.12, 0.08, 0.12), BRASS, body="kinematic", parent=r,
          rough=0.3, metal=1.0, comment="Spherical: five links on ball joints from an anchor at the crank's tip")
    # the rope hangs under the anchor's starting place (the crank's tip at angle 0):
    # a joint keeps the offset its two bodies were made at
    prev, y = "joints_rope_anchor", 2.41
    for i in range(5):
        nm = f"joints_link_{i}"
        y -= 0.18
        shaped(nm, (1.07, y, -0.4), "capsule", [0.07, 0.36, 0.07], BRASS if i % 2 else STEEL, parent=r, mass=0.2,
               adamp=0.3, rough=0.3, metal=1.0,
               joint={"type": "spherical", "parent": prev, "anchor": [0.0, 0.18, 0.0]})
        y -= 0.18
        prev = nm
    shaped("joints_rope_bob", (1.07, y - 0.15, -0.4), "sphere", [0.3, 0.3, 0.3], MARBLES[3], parent=r, mass=1.0,
           rough=0.2, joint={"type": "spherical", "parent": prev, "anchor": [0.0, 0.15, 0.0]})
    # fixed: a pendulum whose bob is two blocks, the second welded to the first
    L, a = 1.0, math.radians(-50)
    qx = 2.0
    c = (qx + L * math.sin(a), pivot_y - L * math.cos(a), -0.4)
    shaped("joints_fixed_bob", c, "box", [0.36, 0.2, 0.36], MARBLES[1], rot=(0.0, 0.0, -50.0), parent=r, mass=1.0,
           joint={"type": "hinge", "parent": "joints_beam", "anchor": [0.0, L, 0.0], "axis": [0.0, 0.0, 1.0]},
           comment="Fixed: a pendulum whose bob is two blocks, the second welded to the first (a fixed joint)")
    look("joints_fixed_rod", "joints_fixed_bob", (0.0, L / 2, 0.0), "cylinder", [0.035, L, 0.035], STEEL, rough=0.3, metal=1.0)
    off = 0.28
    c2 = (c[0] + off * math.cos(a), c[1] + off * math.sin(a), -0.4)
    shaped("joints_fixed_weld", c2, "box", [0.2, 0.36, 0.2], MARBLES[5], rot=(0.0, 0.0, -50.0), parent=r, mass=0.6,
           joint={"type": "fixed", "parent": "joints_fixed_bob", "anchor": [-0.1, 0.0, 0.0]})


def ex_chain(k):
    r = root(k, "chain", (6.6, 3.6), "Exhibit 6, a chain and a wrecking ball: ball joints, a heavy body, a wall to knock down")
    block("chain_beam", (-0.5, 3.4, -0.6), (5.0, 0.16, 0.16), BRASS, body="static", parent=r, rough=0.3, metal=1.0)
    for s in (-1, 1):
        block(f"chain_leg_{'w' if s < 0 else 'e'}", (-0.5 + s * 2.45, 1.7, -0.6), (0.14, 3.4, 0.14), BRASS,
              body="static", parent=r, rough=0.3, metal=1.0)
    block("chain_trolley", (-1.6, 3.27, -0.6), (0.3, 0.1, 0.24), STEEL, body="kinematic", parent=r, rough=0.3,
          metal=1.0, comment="The trolley: kinematic, run along the beam by the director, so the ball swings")
    prev, y = "chain_trolley", 3.22
    for i in range(7):
        nm = f"chain_link_{i}"
        y -= 0.15
        shaped(nm, (-1.6, y, -0.6), "capsule", [0.08, 0.3, 0.08], STEEL if i % 2 else INK, parent=r, mass=2.0,
               adamp=0.2, rough=0.3, metal=1.0, joint={"type": "spherical", "parent": prev, "anchor": [0.0, 0.15, 0.0]})
        y -= 0.15
        prev = nm
    shaped("chain_ball", (-1.6, y - 0.275, -0.6), "sphere", [0.55, 0.55, 0.55], INK, parent=r, mass=12.0,
           rough=0.35, metal=1.0, rest=0.05, joint={"type": "spherical", "parent": prev, "anchor": [0.0, 0.275, 0.0]},
           comment="The wrecking ball: 12 kg on 2 kg links (25 kg on 0.4 kg links stretched the joints half a metre) against 0.4 kg blocks")


def ex_motors(k):
    r = root(k, "motors", (6.4, 3.6), "Exhibit 7, motors: three arms chasing one target at three stiffnesses")
    for i, (stiff, damp, col) in enumerate(((800.0, 40.0, MARBLES[2]), (90.0, 6.0, MARBLES[1]), (30.0, 1.5, MARBLES[0]))):
        x = -1.9 + i * 1.9
        block(f"motors_post_{i}", (x, 0.5, -0.4), (0.16, 1.0, 0.16), BRASS, body="static", parent=r, rough=0.3, metal=1.0)
        block(f"motors_arm_{i}", (x, 1.6, -0.4 + 0.12), (0.1, 1.2, 0.06), col, body="dynamic", parent=r, mass=0.6,
              comment="Motor arms: the same target, stiffness 800, 90 and 30" if i == 0 else None)
        w(f"[entities.motors_arm_{i}.joint]")
        w('type = "hinge"')
        w(f'parent = "motors_post_{i}"')
        w("anchor = [0.0, -0.6, 0.0]")
        w("axis = [0.0, 0.0, 1.0]")
        w(f"motor_stiffness = {f(stiff)}")
        w(f"motor_damping = {f(damp)}")
        w()
        look(f"motors_tip_{i}", f"motors_arm_{i}", (0.0, 0.6, 0.0), "sphere", [0.18, 0.18, 0.18], col, rough=0.2)


def ex_layers(k):
    r = root(k, "layers", (6.0, 3.6), "Exhibit 8, collision layers: a sieve that sorts by layer, not by size")
    # three grates, each meeting one colour: a grate's mask holds one layer
    for i, (col, lay) in enumerate(((MARBLES[0], "red"), (MARBLES[1], "gold"), (MARBLES[2], "teal"))):
        y = 2.3 - i * 0.75
        block(f"layers_grate_{lay}", (0.0, y, 0.0), (2.2, 0.04, 1.4), [col[0], col[1], col[2], 0.55], body="static",
              parent=r, rot=(0.0, 0.0, 8.0 if i % 2 == 0 else -8.0), layer="sieve", mask=[lay], fr=0.2,
              comment=f"Grate {i + 1}: layer `sieve`, mask [\"{lay}\"]: only {lay} balls meet it" )
        side = -1 if i % 2 == 0 else 1
        block(f"layers_tray_{lay}", (side * 1.55, y - 0.35, 0.0), (0.8, 0.04, 1.3), [col[0] * 0.6, col[1] * 0.6, col[2] * 0.6, 1.0],
              body="static", parent=r, rough=0.5)
        for s in (-1, 1):
            block(f"layers_tray_{lay}_wall_{'n' if s < 0 else 's'}", (side * 1.55, y - 0.2, s * 0.67), (0.8, 0.3, 0.04),
                  GLASS, body="static", parent=r)
        block(f"layers_tray_{lay}_end", (side * 1.97, y - 0.2, 0.0), (0.04, 0.3, 1.3), GLASS, body="static", parent=r)
        block(f"layers_count_{lay}", (side * 1.55, y - 0.2, 0.0), (0.7, 0.25, 1.2), col, body="static", parent=r,
              sensor=True, show=False, script="tray.rhai")
    # the case the balls fall in: glass front and back
    for s in (-1, 1):
        block(f"layers_glass_{'n' if s < 0 else 's'}", (0.0, 1.5, s * 0.72), (2.4, 3.0, 0.04), GLASS, body="static", parent=r)
    block("layers_floor", (0.0, 0.05, 0.0), (2.4, 0.1, 1.4), STONE_DARK, body="static", parent=r)


def ex_rays(k):
    r = root(k, "rays", (6.4, 3.6), "Exhibit 9, rays: a spinning head casts 64 rays a frame at what stands round it")
    entity("rays_head", "The head: drawn only; its rays are raycast() calls from the director",
           parent=r, transform=tf((0.0, 0.9, 0.0), scale=[0.3, 0.3, 0.3]), **unit_shape("cylinder"),
           material=mat(INK, 0.3, 0.8))
    block("rays_mast", (0.0, 0.37, 0.0), (0.08, 0.74, 0.08), BRASS, parent=r, rough=0.3, metal=1.0)
    things = [
        ("box", (1.6, 0.35, -0.6), (0.6, 0.7, 0.6), 20.0),
        ("pillar", (-1.7, 0.6, -0.9), None, 0.0),
        ("ball", (-1.4, 0.3, 0.9), None, 0.0),
        ("capsule", (1.2, 0.3, 1.0), None, 0.0),
        ("barrel", (-2.4, 0.3, 0.2), None, 0.0),
        ("wall", (2.6, 0.4, 0.4), (0.15, 0.8, 1.6), -10.0),
    ]
    for nm, p, size, yaw in things:
        n = f"rays_{nm}"
        if nm in ("box", "wall"):
            block(n, p, size, STONE, body="static", parent=r, rot=(0.0, yaw, 0.0), rough=0.6)
        elif nm == "pillar":
            entity(n, parent=r, transform=tf(p, scale=[0.4, 1.2, 0.4]), **unit_shape("cylinder"),
                   material=mat(STONE, 0.6), collider={"shape": "cylinder", "size": [1, 1, 1]}, rigidbody={"body_type": "static"})
        elif nm == "ball":
            ball(n, p, 0.6, STONE, body="static", parent=r)
        elif nm == "capsule":
            entity(n, parent=r, transform=tf(p, (90.0, 30.0, 0.0), 0.3), **unit_shape("capsule"),
                   material=mat(STONE, 0.6), collider={"shape": "capsule", "size": [1, 2, 1]}, rigidbody={"body_type": "static"})
        elif nm == "barrel":
            entity(n, parent=r, transform=tf(p, scale=0.3), model={"asset": "barrel"},
                   collider={"shape": "mesh"}, rigidbody={"body_type": "static"})
    # something that moves through the rays: a kinematic slider
    block("rays_slider", (0.0, 0.25, -1.3), (0.5, 0.5, 0.3), MARBLES[1], body="kinematic", parent=r, rough=0.4,
          comment="A kinematic block the director slides through the rays")


def ex_paths(k):
    r = root(k, "paths", (6.6, 3.8), "Exhibit 10, paths: find_path over the fixed colliders, and a door that opens")
    walls = [
        ((-1.6, -0.6), (0.12, 2.4)), ((-0.4, 0.7), (0.12, 2.2)), ((0.8, -0.7), (0.12, 2.2)),
        ((2.0, 0.6), (0.12, 2.4)), ((-0.4, -1.75), (2.5, 0.12)), ((1.4, 1.75), (3.4, 0.12)),
    ]
    for i, ((x, z), (sx, sz)) in enumerate(walls):
        block(f"paths_wall_{i}", (x, 0.2, z), (sx, 0.4, sz), PAPER, body="static", parent=r, rough=0.7,
              comment="The maze: static walls, which find_path walks round" if i == 0 else None)
    block("paths_door", (0.8, 0.2, 1.05), (0.12, 0.4, 0.8), MARBLES[0], body="static", parent=r, rough=0.5,
          comment="The door: the director makes it a sensor (open) and solid again; the grid bakes again round it")
    entity("paths_walker", "The walker: no body, moved by move_along_path. It has no parent: move_along_path\n"
           "# reads and writes the position as world space, so a child of the turned exhibit would walk off (Flint#1778)",
           transform=tf(place(k, (-2.6, TOP + 0.3, -1.2)), scale=[0.3, 0.3, 0.3]), **unit_shape("capsule"),
           material=mat(MARBLES[3], 0.35))
    for i, (x, z) in enumerate(((-2.6, -1.2), (2.7, 1.2), (2.7, -1.3), (-2.6, 1.3))):
        block(f"paths_mark_{i}", (x, 0.01, z), (0.3, 0.02, 0.3), BRASS, parent=r, rough=0.3, metal=1.0)


def ex_bench(k):
    r = root(k, "bench", (6.0, 3.6), "Exhibit 11, the bench: a body of any shape and settings, dropped from any height")
    block("bench_pad", (0.4, 0.04, 0.0), (1.6, 0.08, 1.6), STONE_DARK, body="static", parent=r, rough=0.5, fr=0.0, rest=0.0,
          comment="The bench's pad, and a 2 cm pane of glass over it that a fast body goes through, unless it says ccd.\n"
                  "# Both have friction and restitution 0, and each body says max: its own values are the contact's")
    block("bench_pane", (0.4, 1.2, 0.0), (1.6, 0.02, 1.6), GLASS, body="static", parent=r, fr=0.0, rest=0.0)
    for nm, (x, z, sx, sz) in {"n": (0.4, -0.82, 1.68, 0.04), "s": (0.4, 0.82, 1.68, 0.04),
                               "w": (-0.42, 0.0, 0.04, 1.6), "e": (1.22, 0.0, 0.04, 1.6)}.items():
        block(f"bench_pane_frame_{nm}", (x, 1.2, z), (sx, 0.05, sz), BRASS, parent=r, rough=0.3, metal=1.0)
    for i, (x, z) in enumerate(((-0.42, -0.82), (1.22, -0.82), (-0.42, 0.82), (1.22, 0.82))):
        block(f"bench_pane_leg_{i}", (x, 0.6, z), (0.04, 1.2, 0.04), BRASS, parent=r, rough=0.3, metal=1.0)
    block("bench_mast", (-1.6, 2.0, -1.0), (0.1, 4.0, 0.1), BRASS, body="static", parent=r, rough=0.3, metal=1.0)


EXHIBIT_BUILDERS = [ex_bodies, ex_shapes, ex_bounce, ex_dominoes, ex_joints, ex_chain,
                    ex_motors, ex_layers, ex_rays, ex_paths, ex_bench]


def exhibits():
    w("# ---------------------------------------------------------------------------")
    w("#  The exhibits, on a ring round the machine")
    w("# ---------------------------------------------------------------------------")
    w()
    for k, build in enumerate(EXHIBIT_BUILDERS):
        build(k)


# ---------------------------------------------------------------------------
#  The scene
# ---------------------------------------------------------------------------


def header():
    w("# Cascade: the physics package's hall. Written by tools/build_scene.py,")
    w("# which works out the marble machine and places the exhibits on their")
    w("# ring; edit that and run it again. The tour is tour.toml, the director")
    w("# scripts/cascade.rhai.")
    w()
    w("[scene]")
    w('name = "Cascade"')
    w('version = "1.0"')
    w('description = "A hall of physics exhibits round a marble machine that plays itself: every body is simulated live by Rapier through Flint"')
    w('input_config = "cascade.input.toml"')
    w()
    w("[camera]")
    w("position = [0.0, 6.0, 14.0]")
    w("target = [0.0, 2.0, 0.0]")
    w("fov = 45.0")
    w()
    w("[environment]")
    w("ambient_sky = [0.30, 0.34, 0.42]")
    w("ambient_ground = [0.16, 0.13, 0.10]")
    w()
    w("[post_process]")
    w("exposure = 1.0")
    w("bloom_enabled = true")
    w("bloom_threshold = 1.1")
    w("bloom_intensity = 0.06")
    w("ssao_enabled = true")
    w("vignette_enabled = true")
    w("vignette_intensity = 0.3")
    w("fog_enabled = true")
    w("fog_color = [0.78, 0.66, 0.55]")
    w("fog_density = 0.006")
    w("fog_start = 30.0")
    w("fog_end = 180.0")
    w()
    w("# Late afternoon: a low warm sun from the west, long shadows across the stone")
    w("[entities.sky.sky]")
    w("zenith_color = [0.16, 0.30, 0.56, 1.0]")
    w("horizon_color = [0.98, 0.70, 0.46, 1.0]")
    w("haze_color = [1.0, 0.70, 0.46, 0.2]")
    w("cloud_tint = [1.0, 0.86, 0.74, 0.6]")
    w("cloud_coverage = 0.25")
    w("sun_disc_size = 0.03")
    w("sun_glow = 0.6")
    w()
    w("[entities.sun.light]")
    w('type = "directional"')
    w("direction = [-0.72, 0.34, -0.6]")
    w("color = [1.0, 0.80, 0.60]")
    w("intensity = 3.2")
    w()
    block("ground", (0.0, -0.2, 0.0), (140.0, 0.4, 140.0), STONE, body="static", rough=0.75,
          comment="The hall's floor: pale stone")
    entity("director", "The director: the tour, the lift, every exhibit that moves",
           script={"source": "cascade.rhai"})
    entity("player", "Who you walk as (Tab): the first-person package's player, by the machine",
           archetype="player", transform=tf((-0.6, 0.9, 8.0)),
           character_controller={"move_speed": 3.2, "start_yaw": 180.0})


def write_machine_data():
    """machine.toml: the numbers the director needs, so it moves what this built."""
    lines = [
        "# Written by tools/build_scene.py: the machine's numbers, read by",
        "# scripts/cascade.rhai with load_data. Edit the builder, not this.",
        "",
        "[lift]",
        f"n = {LIFT_N}", f"x0 = {f(LIFT_X0)}", f"w = {f(LIFT_W)}", f"h = {f(LIFT_H)}",
        f"base = {f(LIFT_BASE)}", f"travel = {f(TRAVEL)}", f"slat_h = {f(SLAT_H)}", "period = 2.0",
        "",
        "[machine]",
        f"marbles = {N_MARBLES}", f"chimes = {GLOCK_BARS}",
        f"glock = [{f(GLOCK_X0)}, {f(GLOCK_TOP)}, {f(GLOCK_Z)}, {f(GLOCK_END_X)}, {f(GLOCK_END_Y)}]",
        f"helix = [{f(HELIX_CX)}, {f(HELIX_CZ)}, {f(HELIX_R)}, {f(HELIX_TOP)}, {f(HELIX_BOTTOM)}]",
        "",
    ]
    with open(os.path.join(DEMO, "machine.toml"), "w", newline="\n") as fh:
        fh.write("\n".join(lines))


def main():
    header()
    machine()
    exhibits()
    write_track_specs()
    write_machine_data()
    with open(SCENE, "w", newline="\n") as fh:
        fh.write("\n".join(out))
    print(f"wrote {os.path.relpath(SCENE)} ({len(out)} lines) and specs/cascade_helix.procgen.toml")
    print(f"lift top {LIFT_TOP:.3f} at x {LIFT_END:.3f}; helix {HELIX_TOP:.3f} -> {HELIX_BOTTOM:.3f}; "
          f"glockenspiel {GLOCK_TOP:.3f} -> {GLOCK_END_Y:.3f} at x {GLOCK_END_X:.3f}; return {RETURN_Y0:.3f} -> {RETURN_Y1:.3f}")


if __name__ == "__main__":
    main()
