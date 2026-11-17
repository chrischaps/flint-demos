# Kindling props: the standing stones, gate, dais, brazier and waymarker.
#
# A Blender Python script. It builds every prop from code (seeded, so a rerun
# gives the same meshes) and writes one GLB each into ../models/.
#
#   "C:\Program Files\Blender Foundation\Blender 5.2\blender.exe" --background \
#       --factory-startup --python demos/kindling/tools/make_props.py
#
#   ... -- menhir_tall dais        # only the named props
#
# Conventions every file keeps: metres, +Y up in the GLB (Blender's +Z), the
# origin at the centre of the base on the ground, the carved face toward glTF
# +Z (Blender -Y). No textures, images, vertex colours, cameras, lights or
# animation: flat PBR materials only, named
#   stone, stone_paving, rune, iron, coals, lantern_glass
# A script lights `rune` and `coals` by name at run time, so they ship black.

import json
import math
import os
import random
import struct
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector, noise
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.normpath(os.path.join(HERE, "..", "models"))

MATS = {
    "stone": dict(color=(0.36, 0.35, 0.33), rough=0.92, metal=0.0),
    "stone_paving": dict(color=(0.30, 0.28, 0.25), rough=0.95, metal=0.0),
    "rune": dict(color=(0.10, 0.09, 0.08), rough=0.6, metal=0.0, emit=(0, 0, 0), strength=1.0),
    "iron": dict(color=(0.07, 0.07, 0.075), rough=0.55, metal=0.9),
    "coals": dict(color=(0.05, 0.03, 0.025), rough=1.0, metal=0.0, emit=(0, 0, 0), strength=1.0),
    "lantern_glass": dict(color=(0.9, 0.7, 0.4), rough=0.3, metal=0.0,
                          emit=(1.0, 0.62, 0.25), strength=3.0),
}

BUDGET = {  # triangles
    "menhir_tall": 4000, "menhir_broad": 4000, "menhir_leaning": 4000,
    "cairn_lantern": 4000, "trilithon": 8000, "brazier": 8000, "dais": 16000,
}
MAX_BYTES = 400 * 1024


# --------------------------------------------------------------------------
# materials, joining, export
# --------------------------------------------------------------------------

def get_mat(name):
    m = bpy.data.materials.get(name)
    if m:
        return m
    spec = MATS[name]
    m = bpy.data.materials.new(name)
    try:
        m.use_nodes = True
    except Exception:
        pass
    nt = m.node_tree
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf is None:
        nt.nodes.clear()
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        nt.links.new(bsdf.outputs[0], out.inputs[0])
    bsdf.inputs["Base Color"].default_value = (*spec["color"], 1.0)
    bsdf.inputs["Roughness"].default_value = spec["rough"]
    bsdf.inputs["Metallic"].default_value = spec["metal"]
    if "emit" in spec:
        bsdf.inputs["Emission Color"].default_value = (*spec["emit"], 1.0)
        bsdf.inputs["Emission Strength"].default_value = spec["strength"]
    m.diffuse_color = (*spec["color"], 1.0)
    return m


def join(dst, src, mat=None):
    """Append src's geometry to dst (and free src). `mat` sets its slot."""
    if mat is not None:
        for f in src.faces:
            f.material_index = mat
    me = bpy.data.meshes.new("tmp")
    src.to_mesh(me)
    dst.from_mesh(me)
    bpy.data.meshes.remove(me)
    src.free()


def shade_flat(bm):
    for f in bm.faces:
        f.smooth = False


def shade_smooth(bm, angle=math.radians(40)):
    """Smooth, with an edge kept sharp where its faces meet past `angle`."""
    bm.normal_update()
    for f in bm.faces:
        f.smooth = True
    for e in bm.edges:
        if len(e.link_faces) == 2:
            e.smooth = e.calc_face_angle(0.0) <= angle
        else:
            e.smooth = False


def outward(bm):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])


def read_glb(path):
    with open(path, "rb") as f:
        data = f.read()
    length, kind = struct.unpack_from("<II", data, 12)
    assert kind == 0x4E4F534A
    return json.loads(data[20:20 + length].decode("utf-8")), len(data)


def emit(name, bm, slots):
    """Triangulate, write <name>.glb, read it back and report what it holds."""
    bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method="BEAUTY", ngon_method="BEAUTY")
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for s in slots:
        me.materials.append(get_mat(s))
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    for o in bpy.context.scene.objects:
        o.select_set(False)
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob

    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, name + ".glb")
    want = dict(
        filepath=path, export_format="GLB", use_selection=True, export_yup=True,
        export_apply=True, export_texcoords=False, export_normals=True,
        export_tangents=False, export_materials="EXPORT", export_vertex_color="NONE",
        export_cameras=False, export_lights=False, export_animations=False,
        export_skins=False, export_morph=False, export_extras=False,
        export_image_format="NONE",
    )
    props = bpy.ops.export_scene.gltf.get_rna_type().properties.keys()
    bpy.ops.export_scene.gltf(**{k: v for k, v in want.items() if k in props})
    bpy.data.objects.remove(ob)
    bpy.data.meshes.remove(me)

    doc, size = read_glb(path)
    tris = 0
    lo = [1e9] * 3
    hi = [-1e9] * 3
    used = set()
    for mesh in doc["meshes"]:
        for prim in mesh["primitives"]:
            tris += doc["accessors"][prim["indices"]]["count"] // 3
            acc = doc["accessors"][prim["attributes"]["POSITION"]]
            lo = [min(a, b) for a, b in zip(lo, acc["min"])]
            hi = [max(a, b) for a, b in zip(hi, acc["max"])]
            used.add(doc["materials"][prim["material"]]["name"])
            extra = set(prim["attributes"]) - {"POSITION", "NORMAL"}
            assert not extra, f"{name}: unexpected attributes {extra}"
    for key in ("images", "textures", "cameras", "animations", "skins"):
        assert key not in doc, f"{name}: the file has {key}"
    for node in doc["nodes"]:
        assert not ({"translation", "rotation", "scale", "matrix"} & set(node)), \
            f"{name}: a node carries a transform"
    dims = [h - l for l, h in zip(lo, hi)]
    flags = []
    if tris > BUDGET[name]:
        flags.append("OVER TRIANGLE BUDGET")
    if size > MAX_BYTES:
        flags.append("OVER 400 KB")
    if abs(lo[1]) > 0.01:
        flags.append(f"BASE NOT ON GROUND ({lo[1]:.3f})")
    print(f"PROP {name}: {tris} tris, {size} bytes, "
          f"x {lo[0]:.3f}..{hi[0]:.3f}  y {lo[1]:.3f}..{hi[1]:.3f}  z {lo[2]:.3f}..{hi[2]:.3f}  "
          f"size {dims[0]:.2f} x {dims[1]:.2f} x {dims[2]:.2f}  "
          f"materials {sorted(used)} {' '.join(flags)}")


# --------------------------------------------------------------------------
# hewn stone
# --------------------------------------------------------------------------

def smooth01(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3.0 - 2.0 * x)


def rand3(scale=1.0):
    return Vector((random.uniform(-1, 1), random.uniform(-1, 1), random.uniform(-1, 1))) * scale


def chip(bm, co, no, protect=(), max_frac=0.12, margin=0.035, keep_foot=False, keep_above=None):
    """Cut away what lies past the plane and close the wound with one facet."""
    for q in protect:
        if (q - co).dot(no) > -margin:
            return False
    out = [v for v in bm.verts if (v.co - co).dot(no) > 0.0]
    if not out or len(out) > max_frac * len(bm.verts):
        return False
    if keep_foot and any(v.co.z < 0.03 for v in out):
        return False
    if keep_above is not None and any(v.co.z > keep_above for v in out):
        return False
    res = bmesh.ops.bisect_plane(
        bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], dist=1e-4,
        plane_co=co, plane_no=no, clear_outer=True)
    edges = [g for g in res["geom_cut"] if isinstance(g, bmesh.types.BMEdge)]
    if edges:
        bmesh.ops.edgeloop_fill(bm, edges=edges)
    still_open = [e for e in bm.edges if len(e.link_faces) < 2]
    if still_open:
        bmesh.ops.holes_fill(bm, edges=still_open, sides=0)
    return True


def make_stone(w, t, h, shape, seed, cell=0.24, chips=9, chip_depth=(0.04, 0.12),
               amp=1.0, protect_uv=(), extra_cuts=None, manual_chips=(), fit_height=True,
               keep_top=False, front_calm=0.4, flakes=7):
    """A rough-hewn block: a gridded box, shaped, pushed about by slow noise,
    then knocked back with plane cuts so its faces are big clean facets.

    The block spans x -w/2..w/2, y -t/2..t/2, z 0..h before `shape` moves it.
    `protect_uv` are (x, z) points on the -Y face no chip may come near.
    """
    random.seed(seed)
    extra_cuts = extra_cuts or {}
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * w, v.co.y * t, (v.co.z + 0.5) * h))
    for axis, (lo, hi) in enumerate(((-w / 2, w / 2), (-t / 2, t / 2), (0.0, h))):
        n = max(1, round((hi - lo) / cell))
        step = (hi - lo) / n
        cuts = [lo + step * (i + random.uniform(-0.25, 0.25)) for i in range(1, n)]
        for c in sorted(cuts + list(extra_cuts.get(axis, ()))):
            co = Vector((0, 0, 0))
            no = Vector((0, 0, 0))
            co[axis] = c
            no[axis] = 1.0
            bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:],
                                   dist=1e-5, plane_co=co, plane_no=no)

    eps = 1e-4
    off = Vector((seed * 1.37 % 97.0, seed * 0.71 % 89.0, seed * 2.13 % 83.0))
    sites = []   # on the block's edges and corners: where a blow takes a chip
    faces = []   # on its faces: where one shears off a flake
    for v in bm.verts:
        p = v.co.copy()
        nb = Vector((0, 0, 0))
        k = 0
        if abs(p.x) > w / 2 - eps:
            nb.x = math.copysign(1.0, p.x)
            k += 1
        if abs(p.y) > t / 2 - eps:
            nb.y = math.copysign(1.0, p.y)
            k += 1
        if p.z > h - eps:
            nb.z = 1.0
            k += 1
        bottom = p.z < eps
        q = shape(p)
        nbh = nb.normalized()
        d = 0.07 * noise.noise(q * 0.9 + off) + 0.045 * noise.noise(q * 2.1 + off * 1.7)
        d += random.uniform(-0.016, 0.016)
        if k == 1 and nb.y < 0:
            d *= front_calm
        q += nbh * d * amp
        q += rand3(0.012)
        if bottom:
            q.z = 0.0
        v.co = q
        if not bottom and q.z > 0.35 and not (keep_top and nb.z > 0):
            if k >= 2:
                sites.append((q.copy(), nbh.copy(), k))
            elif k == 1:
                faces.append((q.copy(), nbh.copy(), k))
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=0.05)

    protect = []
    if protect_uv:
        bvh = BVHTree.FromBMesh(bm)
        for (u, vv) in protect_uv:
            loc = bvh.ray_cast(Vector((u, -10.0, vv)), Vector((0, 1, 0)))[0]
            if loc is not None:
                protect.append(loc)

    for co, no, frac in manual_chips:
        chip(bm, Vector(co), Vector(no).normalized(), protect, max_frac=frac)

    head = h - 0.12 if keep_top else None   # a stone that carries a lintel keeps its head
    done = tries = 0
    while done < chips and tries < chips * 12:
        tries += 1
        p, nb, k = random.choice(sites)
        n = (nb + rand3(0.55)).normalized()
        depth = random.uniform(*chip_depth) * (1.5 if k >= 3 else 1.0)
        if chip(bm, p - n * depth, n, protect, max_frac=0.07, keep_foot=True, keep_above=head):
            done += 1
    done = tries = 0
    while done < flakes and tries < flakes * 12:
        tries += 1
        p, nb, k = random.choice(faces)
        n = (nb + rand3(0.4)).normalized()
        if chip(bm, p - n * random.uniform(0.015, 0.05), n, protect, max_frac=0.05,
                keep_foot=True, keep_above=head):
            done += 1

    bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(6.0),
                             verts=bm.verts[:], edges=bm.edges[:])
    bmesh.ops.dissolve_degenerate(bm, dist=1e-4, edges=bm.edges[:])
    bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method="BEAUTY", ngon_method="BEAUTY")
    if fit_height:
        top = max(v.co.z for v in bm.verts)
        for v in bm.verts:
            v.co.z *= h / top
    outward(bm)
    shade_flat(bm)
    return bm


# --------------------------------------------------------------------------
# runes: ribbons and dots laid on a surface, with skirts sunk into it
# --------------------------------------------------------------------------

class Rune:
    """Strokes drawn in a 2D plane and dropped onto a surface by `proj`.

    proj(u, v, lift) gives the 3D point `lift` metres proud of the surface
    (negative: sunk into it). CCW in (u, v) must face outward from it.
    """

    def __init__(self, proj, lift=0.007, depth=0.02):
        self.bm = bmesh.new()
        self.proj = proj
        self.lift = lift
        self.depth = depth
        self.uv = {}
        self.count = 0

    def _vert(self, u, v, lift):
        vert = self.bm.verts.new(self.proj(u, v, lift))
        self.uv[vert] = (u, v)
        return vert

    def _next_lift(self, lift):
        # each stroke a hair above the last, so crossing strokes never coincide
        if lift is None:
            lift = self.lift + 0.0015 * (self.count % 4)
        self.count += 1
        return lift

    def stroke(self, pts, width, closed=False, spacing=0.03, lift=None):
        lift = self._next_lift(lift)
        pts = [Vector(p) for p in pts]
        dense = []
        segs = list(zip(pts, pts[1:] + pts[:1])) if closed else list(zip(pts, pts[1:]))
        for a, b in segs:
            n = max(1, math.ceil((b - a).length / spacing))
            dense += [a + (b - a) * (i / n) for i in range(n)]
        if not closed:
            dense.append(pts[-1])
        m = len(dense)
        left, right = [], []
        for i, p in enumerate(dense):
            prev = dense[i - 1] if (closed or i > 0) else None
            nxt = dense[(i + 1) % m] if (closed or i < m - 1) else None
            d1 = (p - prev).normalized() if prev is not None else (nxt - p).normalized()
            d2 = (nxt - p).normalized() if nxt is not None else d1
            n1 = Vector((-d1.y, d1.x))
            n2 = Vector((-d2.y, d2.x))
            o = (n1 + n2) / max(0.35, 1.0 + n1.dot(n2))
            left.append(self._vert(*(p + o * width / 2), lift))
            right.append(self._vert(*(p - o * width / 2), lift))
        for i in range(m if closed else m - 1):
            j = (i + 1) % m
            self.bm.faces.new((right[i], right[j], left[j], left[i]))

    def ring(self, c, r, width, seg=None, lift=None):
        seg = seg or max(12, math.ceil(2 * math.pi * r / 0.035))
        pts = [(c[0] + r * math.cos(2 * math.pi * i / seg),
                c[1] + r * math.sin(2 * math.pi * i / seg)) for i in range(seg)]
        self.stroke(pts, width, closed=True, spacing=1.0, lift=lift)

    def dot(self, c, r, seg=10, lift=None):
        lift = self._next_lift(lift)
        rim = [self._vert(c[0] + r * math.cos(2 * math.pi * i / seg),
                          c[1] + r * math.sin(2 * math.pi * i / seg), lift) for i in range(seg)]
        self.bm.faces.new(rim)

    def finish(self):
        bm = self.bm
        back = {}
        for e in [e for e in bm.edges if len(e.link_faces) == 1]:
            f = e.link_faces[0]
            loop = next(l for l in f.loops if l.edge == e)
            a, b = loop.vert, loop.link_loop_next.vert
            for v in (a, b):
                if v not in back:
                    back[v] = bm.verts.new(self.proj(*self.uv[v], -self.depth))
            bm.faces.new((b, a, back[a], back[b]))
        shade_flat(bm)
        return bm


def face_proj(bm_stone):
    """Drop (x, z) onto the stone's -Y face (glTF +Z)."""
    bvh = BVHTree.FromBMesh(bm_stone)

    def proj(u, v, lift):
        loc = bvh.ray_cast(Vector((u, -10.0, v)), Vector((0, 1, 0)))[0]
        if loc is None:
            raise RuntimeError(f"a rune point missed the stone at x={u:.3f} z={v:.3f}")
        return loc + Vector((0.0, -lift, 0.0))
    return proj


def box_points(x0, x1, z0, z1, n=5):
    return [(x0 + (x1 - x0) * i / (n - 1), z0 + (z1 - z0) * j / (n - 1))
            for i in range(n) for j in range(n)]


# --------------------------------------------------------------------------
# 1-3. the menhirs
# --------------------------------------------------------------------------

def menhir_tall():
    W, T, H = 1.0, 0.6, 3.7
    lean = -math.tan(math.radians(3.0))

    def shape(p):
        s, u = p.z / H, p.x / (W / 2)
        k = smooth01((s - 0.60) / 0.40)
        fw = (1.0 - 0.10 * s) * (1.0 - 0.76 * k)
        ft = (1.0 - 0.12 * s) * (1.0 - 0.55 * k)
        z = p.z - 0.42 * k * (1.0 - u) / 2
        x = p.x * fw + 0.21 * k + 0.03 * math.sin(s * 5.0)
        y = p.y * ft + 0.03 * k
        return Vector((x + z * lean, y, z))

    cz = 1.8
    cx = cz * lean
    stone = make_stone(W, T, H, shape, seed=11, chips=11,
                       protect_uv=box_points(cx - 0.31, cx + 0.31, cz - 0.31, cz + 0.31))
    rune = Rune(face_proj(stone))
    turns, r0, r1 = 2.5, 0.035, 0.25
    n = 90
    pts = []
    for i in range(n + 1):
        f = i / n
        a = 2 * math.pi * turns * f + 0.6
        r = r0 + (r1 - r0) * f
        pts.append((cx + r * math.cos(a), cz + r * math.sin(a)))
    rune.stroke(pts, 0.05, spacing=1.0)
    join(stone, rune.finish(), mat=1)
    emit("menhir_tall", stone, ["stone", "rune"])


def menhir_broad():
    W, T, H = 1.5, 0.55, 2.7

    def shape(p):
        s, u = p.z / H, p.x / (W / 2)
        fw = 1.0 - 0.10 * s ** 1.5
        ft = 1.0 - 0.26 * s
        g = 1.0 - 0.24 * (1.0 - u) / 2
        z = p.z * g - 0.10 * s ** 4 * abs(u) ** 3
        x = p.x * fw + 0.04 * math.sin(s * 3.0 + 1.0)
        y = p.y * ft + 0.03 * math.sin(u * 2.0) * s
        return Vector((x, y, z))

    strokes = [(-0.23, 0.90, 1.66), (0.0, 0.84, 1.84), (0.22, 0.98, 1.46)]
    circle = (0.0, 2.08, 0.085)
    protect = box_points(-0.30, 0.29, 0.80, 2.21, n=6)
    # the broken corner: one steep, skewed cut through the high shoulder
    broken = ((0.44, 0.0, 2.24), (0.80, -0.30, 0.50), 0.5)
    stone = make_stone(W, T, H, shape, seed=23, chips=10, protect_uv=protect,
                       manual_chips=[broken])
    rune = Rune(face_proj(stone))
    for x, z0, z1 in strokes:
        rune.stroke([(x - 0.012, z0), (x + 0.012, z1)], 0.05)
    rune.ring(circle[:2], circle[2], 0.04)
    join(stone, rune.finish(), mat=1)
    emit("menhir_broad", stone, ["stone", "rune"])


def menhir_leaning():
    W, T, H = 1.1, 0.8, 3.2
    lean = math.tan(math.radians(9.0))
    notch_z, notch_h, notch_d = 2.42, 0.5, 0.2

    def shape(p):
        s, u = p.z / H, p.x / (W / 2)
        fw = 1.0 - 0.36 * s
        ft = 1.0 - 0.62 * s ** 0.9
        z = p.z - 0.30 * s ** 3 * (1.0 - u) / 2
        x = p.x * fw
        if u > 0:   # a ledge with a long sloping return above it
            f = (p.z - (notch_z - 0.07)) / 0.07 if p.z < notch_z else 1.0 - (p.z - notch_z) / notch_h
            x -= notch_d * u * min(1.0, max(0.0, f))
        return Vector((x + z * lean, p.y * ft, z))

    cz = 1.45
    cx = cz * lean
    a = Vector((cx - 0.31, cz - 0.46))
    b = Vector((cx + 0.31, cz + 0.46))
    protect = box_points(cx - 0.28, cx + 0.28, cz - 0.28, cz + 0.28) + \
        [tuple(a + (b - a) * i / 8) for i in range(9)]
    stone = make_stone(W, T, H, shape, seed=37, chips=10, protect_uv=protect,
                       extra_cuts={2: (notch_z - 0.07, notch_z, notch_z + notch_h / 2, notch_z + notch_h)})
    rune = Rune(face_proj(stone))
    rune.ring((cx, cz), 0.2, 0.05)
    rune.stroke([tuple(a), tuple(b)], 0.05)
    join(stone, rune.finish(), mat=1)
    emit("menhir_leaning", stone, ["stone", "rune"])


# --------------------------------------------------------------------------
# 4. the trilithon
# --------------------------------------------------------------------------

def glyphs(rune, cx, cz):
    """Seven marks, each about 0.3 m tall, 0.5 m apart, centred on (cx, cz)."""
    w = 0.036

    def at(i, pts):
        x = cx + (i - 3) * 0.5
        return [(x + px, cz + pz) for px, pz in pts]

    rune.stroke(at(0, [(0, -0.15), (0.01, 0.06)]), w)
    rune.dot(at(0, [(0.012, 0.125)])[0], 0.026)

    rune.stroke(at(1, [(-0.09, -0.14), (0.0, 0.14), (0.09, -0.14)]), w)

    rune.ring(at(2, [(0, 0.0)])[0], 0.085, w)
    rune.dot(at(2, [(0, 0.0)])[0], 0.022)

    rune.stroke(at(3, [(-0.055, -0.15), (-0.045, 0.15)]), w)
    rune.stroke(at(3, [(0.05, -0.15), (0.058, 0.03)]), w)

    rune.stroke(at(4, [(-0.09, 0.14), (0.0, -0.13), (0.09, 0.14)]), w)
    rune.dot(at(4, [(0.0, 0.115)])[0], 0.024)

    rune.stroke(at(5, [(0, -0.15), (0, 0.13)]), w)
    rune.stroke(at(5, [(-0.085, 0.04), (0, 0.15), (0.085, 0.04)]), w)

    rune.ring(at(6, [(0, 0.09)])[0], 0.05, w * 0.9)
    rune.stroke(at(6, [(0, -0.15), (0, 0.015)]), w)


def trilithon():
    def upright(W, T, H, seed, phase, x):
        def shape(p):
            s = p.z / H
            fw = 1.0 - 0.07 * s
            ft = 1.0 - 0.10 * s
            return Vector((p.x * fw + 0.035 * math.sin(2.4 * s + phase),
                           p.y * ft + 0.03 * math.sin(1.7 * s + phase * 2.0), p.z))
        bm = make_stone(W, T, H, shape, seed=seed, chips=10, cell=0.26, keep_top=True)
        bm.transform(Matrix.Translation((x, 0, 0)))
        return bm

    all_bm = upright(0.92, 0.75, 3.5, 41, 0.4, -1.45)
    join(all_bm, upright(0.88, 0.79, 3.5, 43, 2.6, 1.45))

    W, T, H = 4.3, 0.85, 0.7

    def lshape(p):
        u = p.x / (W / 2)
        z = p.z * (1.0 - 0.09 * u * u - 0.05 * u)
        return Vector((p.x, p.y * (1.0 - 0.06 * u * u) + 0.05 * u * u, z))

    place = Matrix.Translation((0.09, 0.03, 3.46)) @ Matrix.Rotation(math.radians(2.5), 4, "Z") \
        @ Matrix.Rotation(math.radians(0.8), 4, "Y")
    # chips are cut before the lintel is placed, so guard the band in its own frame
    protect = box_points(-1.72, 1.72, 0.14, 0.56, n=9)
    lintel = make_stone(W, T, H, lshape, seed=47, chips=12, cell=0.3, protect_uv=protect,
                        fit_height=False, chip_depth=(0.04, 0.11))
    lintel.transform(place)
    rune = Rune(face_proj(lintel))
    glyphs(rune, 0.09, 3.46 + 0.345)
    join(all_bm, lintel)
    join(all_bm, rune.finish(), mat=1)
    emit("trilithon", all_bm, ["stone", "rune"])


# --------------------------------------------------------------------------
# 5. the dais
# --------------------------------------------------------------------------

def poly_area(poly):
    return 0.5 * sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(poly, poly[1:] + poly[:1]))


def poly_centroid(poly):
    return (sum(p[0] for p in poly) / len(poly), sum(p[1] for p in poly) / len(poly))


def poly_clean(poly, tol=0.004):
    out = []
    for p in poly:
        if not out or (Vector(p) - Vector(out[-1])).length > tol:
            out.append(p)
    if len(out) > 1 and (Vector(out[0]) - Vector(out[-1])).length <= tol:
        out.pop()
    return out


def poly_clip(poly, a, n):
    """Keep the part of `poly` on the side of the line through `a` where n points away."""
    out = []
    for p, q in zip(poly, poly[1:] + poly[:1]):
        dp = (p[0] - a[0]) * n[0] + (p[1] - a[1]) * n[1]
        dq = (q[0] - a[0]) * n[0] + (q[1] - a[1]) * n[1]
        if dp <= 0:
            out.append(p)
        if (dp < 0) != (dq < 0) and abs(dp - dq) > 1e-9:
            f = dp / (dp - dq)
            out.append((p[0] + (q[0] - p[0]) * f, p[1] + (q[1] - p[1]) * f))
    return poly_clean(out)


def poly_inset(poly, d):
    out = []
    n = len(poly)
    for i in range(n):
        p = Vector(poly[i])
        d1 = (p - Vector(poly[i - 1])).normalized()
        d2 = (Vector(poly[(i + 1) % n]) - p).normalized()
        n1 = Vector((-d1.y, d1.x))
        n2 = Vector((-d2.y, d2.x))
        o = (n1 + n2) / max(0.5, 1.0 + n1.dot(n2))
        out.append(tuple(p + o * d))
    return out


def paver(bm, poly, z_top, z_bot, dz=0.0, tilt=(0.0, 0.0), bevel=0.012):
    """One paving stone: a bevelled top that may sit high, low or tilted, on
    sides that drop to a fixed z_bot. Returns the height of its highest point."""
    poly = poly_clean(poly)
    if len(poly) < 3 or poly_area(poly) < 0.004:
        return None
    c = poly_centroid(poly)

    def up(p, z):
        return Vector((p[0], p[1], z + dz + (p[0] - c[0]) * tilt[0] + (p[1] - c[1]) * tilt[1]))

    top = [bm.verts.new(up(q, z_top)) for q in poly_inset(poly, bevel)]
    mid = [bm.verts.new(up(p, z_top - bevel)) for p in poly]
    bot = [bm.verts.new((p[0], p[1], z_bot)) for p in poly]
    bm.faces.new(top)
    n = len(poly)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((mid[i], mid[j], top[j], top[i]))
        bm.faces.new((bot[i], bot[j], mid[j], mid[i]))
    return max(v.co.z for v in top)


def wedge(r0, r1, a0, a1, gap=0.02, seg_deg=8.0):
    """A paving stone's outline between two radii and two angles, CCW, with
    half the joint taken off every side. Returns (outline, its 4 corners)."""
    ri, ro = r0 + gap / 2, r1 - gap / 2
    n = max(1, math.ceil(math.degrees(a1 - a0) / seg_deg))

    def arc(r, rev):
        d = math.asin(gap / 2 / r)
        s, e = a0 + d, a1 - d
        pts = [(r * math.cos(s + (e - s) * i / n), r * math.sin(s + (e - s) * i / n))
               for i in range(n + 1)]
        return pts[::-1] if rev else pts
    poly = arc(ro, False) + arc(ri, True)
    return poly, [0, n, n + 1, 2 * n + 1]


def dais():
    random.seed(53)
    bm = bmesh.new()
    slope = math.tan(math.radians(1.0))
    rune_r = 1.9
    rune_tops = []

    #        r0    r1    count  top   bottom  calm
    rings = [
        (0.60, 1.10, 9, 0.32, 0.20, False),
        (1.10, 1.64, 14, 0.32, 0.20, False),
        (1.64, 2.16, 19, 0.32, 0.20, True),    # the rune ring lies on this course
        (2.16, 2.70, 25, 0.32, 0.10, False),
        (2.56, 2.99, 29, 0.16, 0.04, False),
        (2.99, 3.40, 34, 0.16, 0.00, False),
    ]
    for r0, r1, count, z_top, z_bot, calm in rings:
        weights = [random.uniform(0.8, 1.25) for _ in range(count)]
        total = sum(weights)
        a = random.uniform(0, 2 * math.pi)
        for wgt in weights:
            a1 = a + 2 * math.pi * wgt / total
            poly, corners = wedge(r0, r1, a, a1)
            a = a1
            if calm:
                dz = random.uniform(-0.003, 0.003)
                tl = [random.uniform(-0.25, 0.25) * slope for _ in range(2)]
            else:
                dz = random.uniform(-0.015, 0.015)
                tl = [random.uniform(-1, 1) * slope * 0.7 for _ in range(2)]
            fate = random.random()
            pieces = [poly]
            if not calm and fate < 0.10:
                # a corner gone
                k = random.choice(corners)
                c = Vector(poly_centroid(poly))
                n = (Vector(poly[k]) - c).normalized()
                n.rotate(Matrix.Rotation(random.uniform(-0.5, 0.5), 2))
                cut = Vector(poly[k]) - n * random.uniform(0.09, 0.20)
                pieces = [poly_clip(poly, cut, n)]
            elif not calm and fate < 0.19:
                # cracked through: two stones a centimetre apart
                c = Vector(poly_centroid(poly))
                n = Vector((1, 0))
                n.rotate(Matrix.Rotation(random.uniform(0, math.pi), 2))
                c += n * random.uniform(-0.06, 0.06)
                pieces = [poly_clip(poly, c - n * 0.006, n), poly_clip(poly, c + n * 0.006, -n)]
            for i, piece in enumerate(pieces):
                top = paver(bm, piece, z_top, z_bot, dz - 0.006 * i, tl)
                if calm and top is not None:
                    rune_tops.append(top)

    # the hearth slab at the centre
    seg = 28
    slab = [(0.59 * math.cos(2 * math.pi * i / seg), 0.59 * math.sin(2 * math.pi * i / seg))
            for i in range(seg)]
    paver(bm, slab, 0.325, 0.20, bevel=0.015)

    # the beds the stones sit in, seen down the joints
    def bed(r, z, z_bot, seg=48):
        top = [bm.verts.new((r * math.cos(2 * math.pi * i / seg),
                             r * math.sin(2 * math.pi * i / seg), z)) for i in range(seg)]
        bot = [bm.verts.new((v.co.x, v.co.y, z_bot)) for v in top]
        bm.faces.new(top)
        for i in range(seg):
            j = (i + 1) % seg
            bm.faces.new((bot[i], bot[j], top[j], top[i]))
    bed(3.33, 0.105, 0.0)
    bed(2.63, 0.265, 0.105)
    shade_flat(bm)

    # the rune ring, flat, 3 mm over the highest stone of its course
    z_rune = max(rune_tops) + 0.003

    def proj(u, v, lift):
        return Vector((u, v, z_rune + lift))
    rune = Rune(proj, lift=0.0, depth=0.03)
    rune.ring((0, 0), rune_r, 0.05, seg=120, lift=0.0)
    for i in range(12):
        a = 2 * math.pi * (i + 0.5) / 12
        c, s = math.cos(a), math.sin(a)
        rune.stroke([(1.80 * c, 1.80 * s), (2.07 * c, 2.07 * s)], 0.04, spacing=1.0, lift=0.001)
    join(bm, rune.finish(), mat=1)
    print(f"dais: rune ring at y = {z_rune:.4f}")
    emit("dais", bm, ["stone_paving", "rune"])


# --------------------------------------------------------------------------
# 6. the brazier
# --------------------------------------------------------------------------

def revolve(bm, profile, seg):
    """Turn an (r, z) profile about Z. A point on the axis becomes one vertex."""
    rows = []
    for r, z in profile:
        if r < 1e-6:
            rows.append([bm.verts.new((0, 0, z))])
        else:
            rows.append([bm.verts.new((r * math.cos(2 * math.pi * i / seg),
                                       r * math.sin(2 * math.pi * i / seg), z))
                         for i in range(seg)])
    for a, b in zip(rows, rows[1:]):
        for i in range(seg):
            j = (i + 1) % seg
            if len(a) == 1 and len(b) == 1:
                continue
            if len(a) == 1:
                bm.faces.new((a[0], b[i], b[j]))
            elif len(b) == 1:
                bm.faces.new((a[i], b[0], a[j]))
            else:
                bm.faces.new((a[i], b[i], b[j], a[j]))


def torus(bm, R, r, seg=32, sub=8):
    rows = []
    for i in range(seg):
        a = 2 * math.pi * i / seg
        row = []
        for k in range(sub):
            b = 2 * math.pi * k / sub
            rr = R + r * math.cos(b)
            row.append(bm.verts.new((rr * math.cos(a), rr * math.sin(a), r * math.sin(b))))
        rows.append(row)
    for i in range(seg):
        for k in range(sub):
            a, b = rows[i], rows[(i + 1) % seg]
            bm.faces.new((a[k], b[k], b[(k + 1) % sub], a[(k + 1) % sub]))


def catmull(pts, per=5):
    pts = [Vector(p) for p in pts]
    ext = [pts[0] * 2 - pts[1]] + pts + [pts[-1] * 2 - pts[-2]]
    out = []
    for i in range(1, len(ext) - 2):
        p0, p1, p2, p3 = ext[i - 1], ext[i], ext[i + 1], ext[i + 2]
        for k in range(per):
            t = k / per
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                              + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    out.append(pts[-1])
    return out


def lump(size, subdiv=2):
    """A small faceted lump about `size` across."""
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=1.0)
    off = rand3(50.0)
    sc = Vector((random.uniform(0.75, 1.1), random.uniform(0.75, 1.1), random.uniform(0.6, 0.9)))
    for v in bm.verts:
        d = v.co.normalized()
        r = 1.0 + 0.22 * noise.noise(d * 1.6 + off) + random.uniform(-0.13, 0.13)
        v.co = Vector((d.x * sc.x, d.y * sc.y, d.z * sc.z)) * r * size / 2
    bm.transform(Matrix.Rotation(random.uniform(0, 6.28), 4, rand3().normalized()))
    return bm


def brazier():
    random.seed(61)
    iron = bmesh.new()

    # the bowl: a spherical cap with real thickness and a rolled rim
    rim_z = 1.03            # centre of the roll; its top is the rim top, 1.05
    roll = 0.02
    a_in = 0.441            # inner radius at the rim
    depth = 0.25
    th = 0.012
    R = (a_in ** 2 + depth ** 2) / (2 * depth)
    cz = rim_z - depth + R  # the sphere's centre

    def z_inner(r):
        return cz - math.sqrt(max(0.0, R * R - r * r))

    def z_outer(r):
        return cz - math.sqrt(max(0.0, (R + th) ** 2 - r * r))

    phi = math.asin(a_in / R)
    n = 9
    profile = [(R * math.sin(phi * i / n), cz - R * math.cos(phi * i / n)) for i in range(n + 1)]
    rc = (a_in + th / 2 + 0.008, rim_z)
    for i in range(9):
        b = math.radians(205 - 265 * i / 8)
        profile.append((rc[0] + roll * math.cos(b), rc[1] + roll * math.sin(b)))
    Ro = R + th
    phio = math.asin((a_in + th * 0.8) / Ro)
    profile += [(Ro * math.sin(phio * i / n), cz - Ro * math.cos(phio * i / n))
                for i in range(n, -1, -1)]
    bowl = bmesh.new()
    revolve(bowl, profile, 40)
    outward(bowl)
    shade_smooth(bowl, math.radians(60))
    join(iron, bowl)

    # three legs of flat bar, each ending in a scroll
    path = catmull([(0.335, 0.893), (0.30, 0.80), (0.24, 0.63), (0.205, 0.50), (0.215, 0.36),
                    (0.28, 0.20), (0.38, 0.085), (0.45, 0.028), (0.50, 0.006)], per=5)
    rho0, rho1, turns = 0.046, 0.013, 1.3
    sc = Vector((0.50, 0.006 + rho0))
    steps = 20
    for i in range(1, steps + 1):
        f = i / steps
        ang = -math.pi / 2 + 2 * math.pi * turns * f
        rho = rho0 + (rho1 - rho0) * f
        path.append(sc + Vector((math.cos(ang), math.sin(ang))) * rho)
    bar_t = 0.012
    m = len(path)
    for leg in range(3):
        az = 2 * math.pi * leg / 3 + math.radians(90)
        er = Vector((math.cos(az), math.sin(az), 0))
        et = Vector((-math.sin(az), math.cos(az), 0))
        lb = bmesh.new()
        rings = []
        for i, p in enumerate(path):
            tng = (path[min(i + 1, m - 1)] - path[max(i - 1, 0)]).normalized()
            nrm = Vector((-tng.y, tng.x))
            wide = 0.042 - 0.016 * smooth01((i - (m - steps - 6)) / (steps + 6))
            ring = []
            for sn, sb in ((1, 1), (1, -1), (-1, -1), (-1, 1)):
                q = p + nrm * (sn * bar_t / 2)
                ring.append(lb.verts.new(er * q.x + et * (sb * wide / 2) + Vector((0, 0, q.y))))
            rings.append(ring)
        for a, b in zip(rings, rings[1:]):
            for k in range(4):
                lb.faces.new((a[k], b[k], b[(k + 1) % 4], a[(k + 1) % 4]))
        lb.faces.new(rings[0])
        lb.faces.new(rings[-1])
        outward(lb)
        shade_smooth(lb)
        join(iron, lb)

    # the ring that ties the legs at mid height, and a collar under the bowl
    for R_ring, r_ring, z_ring in ((0.205, 0.011, 0.50), (0.318, 0.009, 0.862)):
        tb = bmesh.new()
        torus(tb, R_ring, r_ring, seg=36, sub=8)
        tb.transform(Matrix.Translation((0, 0, z_ring)))
        outward(tb)
        shade_smooth(tb)
        join(iron, tb)

    all_bm = bmesh.new()
    join(all_bm, iron, mat=0)

    # the fire bed: a mound of ash and embers that fills the bowl
    def mound(r):
        return 1.02 - 0.06 * (r / 0.40) ** 2

    r_edge = 0.2    # where the mound meets the bowl
    while mound(r_edge) > z_inner(r_edge):
        r_edge += 0.002

    coals = bmesh.new()
    seg = 22
    radii = [0.0, 0.10, 0.20, 0.30, r_edge + 0.004]
    rows = []
    for ri, r in enumerate(radii):
        if r == 0.0:
            rows.append([coals.verts.new((0, 0, mound(0) + 0.01))])
            continue
        row = []
        for i in range(seg):
            a = 2 * math.pi * (i + 0.5 * (ri % 2)) / seg
            if ri == len(radii) - 1:
                rr, z = r, z_inner(r) - 0.01
            else:
                rr = r + random.uniform(-0.02, 0.02)
                z = max(mound(rr) + random.uniform(-0.018, 0.018), z_inner(rr) - 0.004)
            row.append(coals.verts.new((rr * math.cos(a), rr * math.sin(a), z)))
        rows.append(row)
    for i in range(seg):
        coals.faces.new((rows[0][0], rows[1][i], rows[1][(i + 1) % seg]))
    for ri in range(1, len(rows) - 1):
        a, b = rows[ri], rows[ri + 1]
        for i in range(seg):
            j = (i + 1) % seg
            coals.faces.new((a[i], b[i], b[j], a[j]))
    bmesh.ops.triangulate(coals, faces=coals.faces[:])
    outward(coals)
    for f in coals.faces:   # an open sheet: make sure it faces up
        if f.normal.z < 0:
            f.normal_flip()

    # 30 lumps of charcoal on the mound
    placed = []
    tries = 0
    while len(placed) < 34 and tries < 4000:
        tries += 1
        r = (r_edge - 0.05) * random.random() ** 0.6
        a = random.uniform(0, 2 * math.pi)
        size = random.uniform(0.045, 0.09)
        p = Vector((r * math.cos(a), r * math.sin(a)))
        if any((p - q).length < (size + s) * 0.52 for q, s in placed):
            continue
        placed.append((p, size))
        lb = lump(size)
        z = max(mound(r), z_inner(r)) + size * 0.22
        lb.transform(Matrix.Translation((p.x, p.y, z)))
        join(coals, lb)

    # five split logs leaning into a cone
    logs = bmesh.new()
    for i in range(5):
        a = 2 * math.pi * i / 5 + random.uniform(-0.25, 0.25)
        rb = random.uniform(0.19, 0.25)
        A = Vector((rb * math.cos(a), rb * math.sin(a), mound(rb) - 0.01))
        over = random.uniform(0.0, 0.06)
        side = random.uniform(-0.04, 0.04)
        B = Vector((-over * math.cos(a) - side * math.sin(a),
                    -over * math.sin(a) + side * math.cos(a), random.uniform(1.26, 1.35)))
        d = (B - A).normalized()
        e1 = d.cross(Vector((0, 0, 1))).normalized()
        e2 = d.cross(e1)
        rad = random.uniform(0.045, 0.06)
        span = random.uniform(1.7, 2.9)
        twist = random.uniform(0, 6.28)
        lb = bmesh.new()
        rings = []
        for t in (-0.04, 0.5, 1.0):
            c = A + (B - A) * t + (e1 * random.uniform(-0.008, 0.008))
            k = rad * (1.0 - 0.18 * t) * random.uniform(0.93, 1.07)
            ring = [lb.verts.new(c)]
            for j in range(5):
                ang = twist + span * j / 4
                ring.append(lb.verts.new(c + (e1 * math.cos(ang) + e2 * math.sin(ang)) * k
                                         * random.uniform(0.9, 1.08)))
            rings.append(ring)
        for ra, rb2 in zip(rings, rings[1:]):
            for j in range(6):
                lb.faces.new((ra[j], rb2[j], rb2[(j + 1) % 6], ra[(j + 1) % 6]))
        lb.faces.new(rings[0])
        lb.faces.new(rings[-1])
        outward(lb)
        join(logs, lb)
    top = max(v.co.z for v in logs.verts)
    for v in logs.verts:    # the cone's tip at 1.35
        v.co.z = 1.0 + (v.co.z - 1.0) * (0.35 / (top - 1.0)) if v.co.z > 1.0 else v.co.z
    join(coals, logs)
    shade_flat(coals)
    join(all_bm, coals, mat=1)

    low = min(v.co.z for v in all_bm.verts)
    all_bm.transform(Matrix.Translation((0, 0, -low)))
    emit("brazier", all_bm, ["iron", "coals"])


# --------------------------------------------------------------------------
# 7. the cairn and its lantern
# --------------------------------------------------------------------------

def box(bm, size, centre):
    ret = bmesh.ops.create_cube(bm, size=1.0)
    for v in ret["verts"]:
        v.co = Vector((v.co.x * size[0] + centre[0], v.co.y * size[1] + centre[1],
                       v.co.z * size[2] + centre[2]))


def cairn_stone(rx, ry, hz, flat_top=False, flat_bottom=False):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
    bm.transform(Matrix.Rotation(random.uniform(0, 6.28), 4, rand3().normalized()))
    off = rand3(40.0)
    for v in bm.verts:
        d = v.co.normalized()
        r = 1.0 + 0.11 * noise.noise(d * 1.4 + off) + random.uniform(-0.035, 0.035)
        v.co = Vector((d.x * rx, d.y * ry, d.z * hz * 0.70)) * r
    for sign, flat in ((1, flat_top), (-1, flat_bottom)):
        n = Vector((0, 0, sign))
        if not flat:
            n = (n + Vector((random.uniform(-0.07, 0.07), random.uniform(-0.07, 0.07), 0))).normalized()
        chip(bm, Vector((0, 0, sign * hz / 2)), n, max_frac=1.0)
    for _ in range(3):
        a = random.uniform(0, 6.28)
        n = Vector((math.cos(a), math.sin(a), random.uniform(-0.5, 0.5))).normalized()
        co = Vector((math.cos(a) * rx, math.sin(a) * ry, 0)) * random.uniform(0.80, 0.9)
        chip(bm, co, n, max_frac=0.2)
    outward(bm)
    shade_flat(bm)
    return bm


def cairn_lantern():
    random.seed(71)
    stone = bmesh.new()
    sizes = [(0.355, 0.26), (0.30, 0.225), (0.25, 0.195), (0.21, 0.17), (0.175, 0.15)]
    z = 0.0
    c = Vector((0, 0))
    for i, (rx, hz) in enumerate(sizes):
        last = i == len(sizes) - 1
        sb = cairn_stone(rx, rx * random.uniform(0.8, 0.93), hz,
                         flat_top=last, flat_bottom=(i == 0))
        if i:
            c = c + Vector((random.uniform(-0.035, 0.035), random.uniform(-0.035, 0.035)))
            z -= 0.012
        sb.transform(Matrix.Translation((c.x, c.y, z + hz / 2))
                     @ Matrix.Rotation(random.uniform(0, 6.28), 4, "Z"))
        join(stone, sb)
        z += hz
    low = min(v.co.z for v in stone.verts)
    top = max(v.co.z for v in stone.verts)
    for v in stone.verts:
        v.co.z = (v.co.z - low) * 0.95 / (top - low)

    # the lantern: 0.22 m square, about 0.35 m to the top of its ring
    iron = bmesh.new()
    box(iron, (0.22, 0.22, 0.025), (0, 0, 0.0125))
    box(iron, (0.22, 0.22, 0.02), (0, 0, 0.225))
    for sx in (-1, 1):
        for sy in (-1, 1):
            box(iron, (0.02, 0.02, 0.19), (sx * 0.095, sy * 0.095, 0.12))
    cap = bmesh.new()
    base = [cap.verts.new((sx * 0.128, sy * 0.128, 0.235))
            for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    apex = [cap.verts.new((sx * 0.022, sy * 0.022, 0.305))
            for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    cap.faces.new(base[::-1])
    cap.faces.new(apex)
    for i in range(4):
        j = (i + 1) % 4
        cap.faces.new((base[i], base[j], apex[j], apex[i]))
    join(iron, cap)
    outward(iron)
    shade_flat(iron)
    ring = bmesh.new()
    torus(ring, 0.027, 0.0055, seg=18, sub=6)
    ring.transform(Matrix.Translation((0, 0, 0.323)) @ Matrix.Rotation(math.pi / 2, 4, "X"))
    outward(ring)
    shade_smooth(ring)
    join(iron, ring)

    glass = bmesh.new()
    for k in range(4):
        pane = bmesh.new()
        box(pane, (0.17, 0.004, 0.19), (0, -0.095, 0.12))
        pane.transform(Matrix.Rotation(math.pi / 2 * k, 4, "Z"))
        join(glass, pane)
    shade_flat(glass)
    core = bmesh.new()
    bmesh.ops.create_icosphere(core, subdivisions=2, radius=0.034)
    core.transform(Matrix.Translation((0, 0, 0.115)) @ Matrix.Diagonal((1, 1, 1.5, 1)))
    shade_smooth(core, math.radians(80))
    join(glass, core)

    place = Matrix.Translation((c.x, c.y, 0.945)) @ Matrix.Rotation(math.radians(18), 4, "Z")
    iron.transform(place)
    glass.transform(place)
    join(stone, iron, mat=1)
    join(stone, glass, mat=2)
    emit("cairn_lantern", stone, ["stone", "iron", "lantern_glass"])


# --------------------------------------------------------------------------

PROPS = {
    "menhir_tall": menhir_tall,
    "menhir_broad": menhir_broad,
    "menhir_leaning": menhir_leaning,
    "trilithon": trilithon,
    "dais": dais,
    "brazier": brazier,
    "cairn_lantern": cairn_lantern,
}


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for name in (argv or PROPS):
        PROPS[name]()


main()
