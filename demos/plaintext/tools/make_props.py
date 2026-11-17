# Plaintext props: the rooftop, its garden furniture and the city round it.
#
# A Blender Python script. It builds every prop from code (seeded, so a rerun
# gives the same meshes) and writes one GLB each into ../models/.
#
#   "C:\Program Files\Blender Foundation\Blender 5.2\blender.exe" --background \
#       --factory-startup --python demos/plaintext/tools/make_props.py
#
#   ... -- terminal neon_sun        # only the named props
#
# Conventions every file keeps: metres, +Y up, the origin at the centre of the
# base on the floor (the builders say where they differ), the front toward +Z.
# Everything below is written in those glTF axes; `emit` turns the mesh into
# Blender's (+Z up) on the way out. No textures, images, vertex colours,
# cameras, lights or animation: flat PBR materials only, by the names in MATS.
# A script lights `screen`, `neon_disc`, `neon_rays` and `beacon` by name at
# run time, so they ship with black emission.
#
# Bytes are the budget (a game carries this folder): a bevelled box keeps 24
# vertices by giving each corner the normal of the big face it belongs to
# (`finish_solid`), and the towers' windows are single quads standing 12 cm
# proud of a recessed core wall.

import json
import math
import os
import random
import struct
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.normpath(os.path.join(HERE, "..", "models"))

MATS = {
    "concrete": dict(color=(0.30, 0.30, 0.31), rough=0.9, metal=0.0),
    "gravel": dict(color=(0.20, 0.20, 0.21), rough=0.95, metal=0.0),
    "brick": dict(color=(0.27, 0.13, 0.10), rough=0.9, metal=0.0),
    "metal": dict(color=(0.33, 0.35, 0.37), rough=0.45, metal=0.9),
    "metal_dark": dict(color=(0.06, 0.065, 0.07), rough=0.5, metal=0.9),
    "rust": dict(color=(0.30, 0.14, 0.07), rough=0.85, metal=0.3),
    "wood": dict(color=(0.33, 0.21, 0.12), rough=0.8, metal=0.0),
    "terracotta": dict(color=(0.48, 0.21, 0.12), rough=0.85, metal=0.0),
    "soil": dict(color=(0.07, 0.05, 0.04), rough=1.0, metal=0.0),
    "plastic_cream": dict(color=(0.62, 0.58, 0.48), rough=0.5, metal=0.0),
    "glass_dark": dict(color=(0.02, 0.03, 0.035), rough=0.1, metal=0.0),
    "facade": dict(color=(0.09, 0.10, 0.12), rough=0.8, metal=0.0),
    "facade_light": dict(color=(0.19, 0.19, 0.20), rough=0.85, metal=0.0),
    "window_dark": dict(color=(0.015, 0.02, 0.03), rough=0.15, metal=0.0),
    "window_lit": dict(color=(0.9, 0.7, 0.4), rough=0.4, metal=0.0,
                       emit=(1.0, 0.72, 0.38), strength=2.2),
    "window_cool": dict(color=(0.6, 0.8, 0.9), rough=0.4, metal=0.0,
                        emit=(0.55, 0.8, 1.0), strength=1.8),
    "lamp": dict(color=(1.0, 0.8, 0.5), rough=0.4, metal=0.0,
                 emit=(1.0, 0.66, 0.30), strength=4.0),
    "skylight": dict(color=(0.7, 0.9, 1.0), rough=0.3, metal=0.0,
                     emit=(0.5, 0.85, 1.0), strength=1.6),
    "screen": dict(color=(0.01, 0.015, 0.012), rough=0.15, metal=0.0, emit=(0, 0, 0), strength=1.0),
    "neon_disc": dict(color=(0.10, 0.09, 0.08), rough=0.4, metal=0.0, emit=(0, 0, 0), strength=1.0),
    "neon_rays": dict(color=(0.10, 0.09, 0.08), rough=0.4, metal=0.0, emit=(0, 0, 0), strength=1.0),
    "beacon": dict(color=(0.12, 0.02, 0.02), rough=0.4, metal=0.0, emit=(0, 0, 0), strength=1.0),
}

KB = 1024
TOWER = (12000, 120 * KB)
LIMITS = {  # name: (triangles, bytes)
    "roof_deck": (2000, 200 * KB), "home_tower": TOWER, "tower_a": TOWER, "tower_b": TOWER,
    "tower_c": TOWER, "tower_d": TOWER, "bulkhead": (8000, 200 * KB),
    "water_tower": (8000, 200 * KB), "ac_unit": (8000, 200 * KB), "vent_stack": (8000, 200 * KB),
    "antenna": (8000, 200 * KB), "workbench": (8000, 200 * KB), "terminal": (10000, 200 * KB),
    "planter_long": (8000, 200 * KB), "planter_round": (8000, 200 * KB), "pot": (8000, 200 * KB),
    "neon_sun": (8000, 200 * KB), "string_lights": (8000, 200 * KB), "skylight": (8000, 200 * KB),
    "chair": (8000, 200 * KB), "clutter": (8000, 200 * KB),
}
FLOOR = {"roof_deck": -0.6, "home_tower": -46.6, "terminal": -0.45}   # lowest y, where not 0
FOLDER_MAX = int(1.3 * 1024 * KB)
FAILED = []

X, Y, Z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))
Y_UP_TO_BLENDER = Matrix(((1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))
CN = "cn"   # a per-vertex normal a piece asks for; zero leaves Blender's own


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


def nbm():
    bm = bmesh.new()
    bm.verts.layers.float_vector.new(CN)
    return bm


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


def merged(*pieces):
    out = nbm()
    for p in pieces:
        join(out, p)
    return out


def xf(bm, m):
    """Transform a piece, its asked-for normals with it."""
    bm.transform(m)
    rot = m.to_3x3()
    lay = bm.verts.layers.float_vector[CN]
    for v in bm.verts:
        if v[lay].length_squared > 0.0:
            v[lay] = (rot @ v[lay]).normalized()
    return bm


def move(bm, offset):
    bm.transform(Matrix.Translation(offset))
    return bm


def shade_flat(bm):
    for f in bm.faces:
        f.smooth = False
    return bm


def shade_smooth(bm, angle=40.0):
    """Smooth, with an edge kept sharp where its faces meet past `angle` degrees."""
    limit = math.radians(angle)
    bm.normal_update()
    for f in bm.faces:
        f.smooth = True
    for e in bm.edges:
        if len(e.link_faces) == 2:
            e.smooth = e.calc_face_angle(0.0) <= limit
        else:
            e.smooth = False
    return bm


def outward(bm):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return bm


def read_glb(path):
    with open(path, "rb") as f:
        data = f.read()
    length, kind = struct.unpack_from("<II", data, 12)
    assert kind == 0x4E4F534A
    return json.loads(data[20:20 + length].decode("utf-8")), len(data)


class Prop:
    def __init__(self, name):
        self.name = name
        self.bm = nbm()
        self.slots = []

    def add(self, piece, mat):
        assert mat in MATS, mat
        if mat not in self.slots:
            self.slots.append(mat)
        join(self.bm, piece, self.slots.index(mat))

    def emit(self):
        emit(self.name, self.bm, self.slots)


def anchor(name, text):
    print(f"ANCHOR {name}: {text}")


def emit(name, bm, slots):
    """Triangulate, write <name>.glb, read it back and report what it holds."""
    bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method="BEAUTY", ngon_method="BEAUTY")
    xf(bm, Y_UP_TO_BLENDER)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    attr = me.attributes.get(CN)
    if attr is not None:
        asked = [tuple(d.vector) for d in attr.data]
        me.attributes.remove(attr)
        if any(n != (0.0, 0.0, 0.0) for n in asked):
            me.normals_split_custom_set([asked[l.vertex_index] for l in me.loops])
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
    assert len(doc["meshes"]) == 1 and len(doc["nodes"]) == 1, f"{name}: not one mesh object"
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
    max_tris, max_bytes = LIMITS[name]
    flags = []
    if tris > max_tris:
        flags.append(f"OVER {max_tris} TRIANGLES")
    if size > max_bytes:
        flags.append(f"OVER {max_bytes // KB} KB")
    floor = FLOOR.get(name, 0.0)
    if abs(lo[1] - floor) > 0.03:
        flags.append(f"LOWEST POINT {lo[1]:.3f}, NOT {floor}")
    if used != set(slots):
        flags.append(f"MATERIALS {sorted(set(slots) ^ used)} MISSING OR UNUSED")
    if flags:
        FAILED.append(f"{name}: {', '.join(flags)}")
    print(f"PROP {name}: {tris} tris, {size} bytes, "
          f"x {lo[0]:.3f}..{hi[0]:.3f}  y {lo[1]:.3f}..{hi[1]:.3f}  z {lo[2]:.3f}..{hi[2]:.3f}  "
          f"size {dims[0]:.2f} x {dims[1]:.2f} x {dims[2]:.2f}  "
          f"materials {sorted(used)} {' '.join(flags)}")


# --------------------------------------------------------------------------
# pieces
# --------------------------------------------------------------------------

def frame(d, up=None):
    """A rotation whose columns are (side, up', d): local +Z runs along d."""
    d = Vector(d).normalized()
    up = Vector(up).normalized() if up is not None else Y.copy()
    if abs(d.dot(up)) > 0.999:
        up = X.copy() if abs(d.dot(X)) < 0.9 else Z.copy()
    side = up.cross(d).normalized()
    up2 = d.cross(side).normalized()
    return Matrix((side, up2, d)).transposed()


def drop_faces(bm, dirs):
    """Delete the faces that look along any of `dirs`."""
    bm.normal_update()
    gone = [f for f in bm.faces if any(f.normal.dot(Vector(d).normalized()) > 0.99 for d in dirs)]
    bmesh.ops.delete(bm, geom=gone, context="FACES")
    return bm


def finish_solid(bm, bevel=0.0):
    """Flat faces; or, bevelled, every edge eased and each corner given the
    normal of the original face it sits on, so the big faces stay flat and the
    bevels read as rounded at no cost in vertices."""
    bm.normal_update()
    if bevel <= 0.0:
        return shade_flat(bm)
    planes = [(f.normal.copy(), f.normal.dot(f.verts[0].co)) for f in bm.faces]
    bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bevel, offset_type="OFFSET", segments=1,
                    profile=0.5, affect="EDGES")
    bm.normal_update()
    lay = bm.verts.layers.float_vector[CN]
    for f in bm.faces:
        f.smooth = True
        for n, d in planes:
            if f.normal.dot(n) > 0.9999 and abs(f.normal.dot(f.verts[0].co) - d) < 1e-5:
                for v in f.verts:
                    v[lay] = n
                break
    for e in bm.edges:
        e.smooth = True
    return bm


def box(size, centre=(0, 0, 0), bevel=0.0, drop=()):
    bm = nbm()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * size[0], v.co.y * size[1], v.co.z * size[2]))
    finish_solid(bm, bevel)
    if drop:
        drop_faces(bm, drop)
    return move(bm, Vector(centre))


def beam(a, b, w, h=None, up=None, bevel=0.0, caps=True):
    """A bar from a to b. `w` lies along up x d, `h` along the up left over."""
    a, b = Vector(a), Vector(b)
    h = w if h is None else h
    bm = box((w, h, (b - a).length), drop=() if caps else (Z, -Z), bevel=bevel)
    return xf(bm, Matrix.Translation((a + b) / 2) @ frame(b - a, up).to_4x4())


def prism(outline, y0, y1):
    """An (x, z) outline pulled from y0 up to y1."""
    bm = nbm()
    lo = [bm.verts.new((p[0], y0, p[1])) for p in outline]
    hi = [bm.verts.new((p[0], y1, p[1])) for p in outline]
    n = len(outline)
    bm.faces.new(lo)
    bm.faces.new(hi[::-1])
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((lo[i], lo[j], hi[j], hi[i]))
    return shade_flat(outward(bm))


def tube(path, r, sides=6, caps=True, angle=50.0, flat=False):
    """A round bar along `path`. `r` is a radius or a function of 0..1."""
    pts = [Vector(p) for p in path]
    n = len(pts)
    rad = r if callable(r) else (lambda t: r)
    bm = nbm()
    tans = [(pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]).normalized() for i in range(n)]
    side = frame(tans[0]).col[0].copy()
    prev = tans[0]
    rings = []
    for i, (p, t) in enumerate(zip(pts, tans)):
        if i:
            side = prev.rotation_difference(t) @ side
            prev = t
        side = (side - t * side.dot(t)).normalized()
        up = t.cross(side)
        rr = rad(i / (n - 1))
        rings.append([bm.verts.new(p + (side * math.cos(2 * math.pi * k / sides)
                                        + up * math.sin(2 * math.pi * k / sides)) * rr)
                      for k in range(sides)])
    for a, b in zip(rings, rings[1:]):
        for k in range(sides):
            j = (k + 1) % sides
            bm.faces.new((a[k], a[j], b[j], b[k]))
    if caps:
        bm.faces.new(rings[0][::-1])
        bm.faces.new(rings[-1])
    return shade_flat(bm) if flat else shade_smooth(bm, angle)


def cyl(a, b, r0, r1=None, seg=12, caps=True, flat=False, angle=50.0):
    r1 = r0 if r1 is None else r1
    return tube([a, b], lambda t: r0 + (r1 - r0) * t, sides=seg, caps=caps, flat=flat, angle=angle)


def revolve(profile, seg, origin=(0, 0, 0), axis=(0, 1, 0), closed=False, angle=40.0, flat=False):
    """Turn an (r, h) profile about `axis` through `origin`."""
    f = frame(axis)
    o = Vector(origin)
    bm = nbm()
    rows = []
    for r, h in profile:
        if r < 1e-7:
            rows.append([bm.verts.new(o + f @ Vector((0, 0, h)))])
        else:
            rows.append([bm.verts.new(o + f @ Vector((r * math.cos(2 * math.pi * i / seg),
                                                      r * math.sin(2 * math.pi * i / seg), h)))
                         for i in range(seg)])
    pairs = list(zip(rows, rows[1:]))
    if closed:
        pairs.append((rows[-1], rows[0]))
    for a, b in pairs:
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
    outward(bm)
    return shade_flat(bm) if flat else shade_smooth(bm, angle)


def sphere(c, r, seg=10, rings=6, squash=1.0):
    prof = [(r * math.sin(math.pi * i / rings), -r * squash * math.cos(math.pi * i / rings))
            for i in range(rings + 1)]
    prof[0] = (0.0, prof[0][1])
    prof[-1] = (0.0, prof[-1][1])
    return revolve(prof, seg, origin=c, angle=80.0)


def torus(R, r, seg=32, sub=8, origin=(0, 0, 0), axis=(0, 1, 0)):
    return revolve([(R + r * math.cos(2 * math.pi * k / sub), r * math.sin(2 * math.pi * k / sub))
                    for k in range(sub)], seg, origin=origin, axis=axis, closed=True, angle=80.0)


def sheet(polys, smooth=False):
    """Open faces, each a (points, normal) pair turned to look along its normal."""
    bm = nbm()
    for pts, n in polys:
        f = bm.faces.new([bm.verts.new(p) for p in pts])
        f.normal_update()
        if f.normal.dot(Vector(n)) < 0.0:
            f.normal_flip()
    return shade_smooth(bm, 80.0) if smooth else shade_flat(bm)


def disc(r, y, seg, centre=(0.0, 0.0)):
    return sheet([([(centre[0] + r * math.cos(2 * math.pi * i / seg), y,
                     centre[1] + r * math.sin(2 * math.pi * i / seg)) for i in range(seg)], Y)])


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


def rot_y(deg):
    return Matrix.Rotation(math.radians(deg), 4, "Y")


def place(bm, pos, yaw=0.0):
    return xf(bm, Matrix.Translation(pos) @ rot_y(yaw))


# --------------------------------------------------------------------------
# 1. the roof
# --------------------------------------------------------------------------

def roof_deck():
    P = Prop("roof_deck")
    W, D, T = 24.0, 18.0, 0.6
    wall_t, wall_h, cap_h, over = 0.35, 0.88, 0.07, 0.05
    P.add(sheet([([(-W / 2, 0, -D / 2), (W / 2, 0, -D / 2), (W / 2, 0, D / 2), (-W / 2, 0, D / 2)], Y)]),
          "gravel")
    P.add(box((W, T, D), (0, -T / 2, 0), drop=(Y,)), "concrete")
    for s in (-1, 1):
        P.add(box((W, wall_h, wall_t), (0, wall_h / 2, s * (D - wall_t) / 2), drop=(-Y, Y)), "concrete")
        P.add(box((wall_t, wall_h, D - 2 * wall_t), (s * (W - wall_t) / 2, wall_h / 2, 0),
                  drop=(-Y, Y, Z, -Z)), "concrete")
        P.add(box((W + 2 * over, cap_h, wall_t + 2 * over),
                  (0, wall_h + cap_h / 2, s * (D - wall_t) / 2), bevel=0.015), "facade_light")
        P.add(box((wall_t + 2 * over, cap_h, D - 2 * wall_t - 2 * over),
                  (s * (W - wall_t) / 2, wall_h + cap_h / 2, 0), bevel=0.015, drop=(Z, -Z)),
              "facade_light")
        # scuppers: a collar on the deck side, a spout through the wall
        for x in (-7.0, 7.0):
            zi = s * (D / 2 - wall_t)
            P.add(box((0.40, 0.22, 0.04), (x, 0.11, zi - s * 0.02), bevel=0.008), "metal")
            P.add(box((0.28, 0.11, 0.02), (x, 0.085, zi - s * 0.045)), "metal")
            P.add(cyl((x, 0.09, s * (D / 2 - 0.03)), (x, -0.03, s * (D / 2 + 0.30)), 0.06, seg=10), "metal")
    P.emit()


# --------------------------------------------------------------------------
# 2-6. the home tower and the city
# --------------------------------------------------------------------------

WINDOWS = ("window_dark", "window_lit", "window_cool")
WINDOW_PROUD = 0.12   # how far a window stands off the core wall behind it: no z-fighting at 150 m


def faces_of(cx, cz, w, d, off):
    """The four walls `off` inside a footprint: (centre, along, normal, width)."""
    return [
        (Vector((cx, 0, cz + d / 2 - off)), X, Z, w),
        (Vector((cx, 0, cz - d / 2 + off)), -X, -Z, w),
        (Vector((cx + w / 2 - off, 0, cz)), -Z, X, d),
        (Vector((cx - w / 2 + off, 0, cz)), Z, -X, d),
    ]


def window_row(sheets, rng, mix, face, ncol, ya, yb, corner, frac, skip=()):
    o, u, n, width = face
    usable = width - 2 * corner
    pitch = usable / ncol
    ww = pitch * frac
    for i in range(ncol):
        r = rng.random()
        if i in skip:
            continue
        uc = -usable / 2 + pitch * (i + 0.5)
        a, b = o + u * (uc - ww / 2), o + u * (uc + ww / 2)
        mat = WINDOWS[0] if r < mix[0] else WINDOWS[1] if r < mix[0] + mix[1] else WINDOWS[2]
        sheets[mat].append(([a + Y * ya, b + Y * ya, b + Y * yb, a + Y * yb], n))


def tier(P, rng, sheets, cx, cz, w, d, y0, y1, cols, mix, ground=0.0, fh=3.4, inset=0.3,
         corner=0.7, frac=0.62, band=0.9, band_mat="facade_light", band_inset=0.0, sill=0.15,
         head=0.15, piers=None, post=0.6, post_mat="facade_light", cap=0.6, skip_ground=(),
         ground_frac=0.78):
    """One box of a building: a recessed core wall, floor bands and corner
    posts flush with the footprint, and a window quad per bay per floor."""
    P.add(box((w - 2 * inset, y1 - y0, d - 2 * inset), (cx, (y0 + y1) / 2, cz), drop=(-Y,)), "facade")
    top = y1 - cap
    floors = max(1, round((top - y0 - ground) / fh))
    fh = (top - y0 - ground) / floors
    walls = faces_of(cx, cz, w, d, inset - WINDOW_PROUD)
    ncols = (cols[0], cols[0], cols[1], cols[1])
    if ground > 0.0:
        P.add(box((w, 0.6, d), (cx, y0 + 0.3, cz), drop=(-Y,)), band_mat if band else "facade_light")
        for k, (face, nc) in enumerate(zip(walls, ncols)):
            window_row(sheets, rng, mix, face, nc, y0 + 0.9, y0 + ground - 0.5, corner, ground_frac,
                       skip=skip_ground if k == 0 else ())
    for k in range(floors):
        yb = y0 + ground + k * fh
        if band:
            P.add(box((w - 2 * band_inset, band, d - 2 * band_inset), (cx, yb + band / 2, cz)), band_mat)
        for face, nc in zip(walls, ncols):
            window_row(sheets, rng, mix, face, nc, yb + band + sill, yb + fh - head, corner, frac)
    P.add(box((w, cap, d), (cx, y1 - cap / 2, cz)), "facade_light")
    # corner posts, and piers between the bays
    hh = top - y0
    for sx in (-1, 1):
        for sz in (-1, 1):
            P.add(box((post, hh, post), (cx + sx * (w - post) / 2, y0 + hh / 2, cz + sz * (d - post) / 2),
                      drop=(Y, -Y, (-sx, 0, 0), (0, 0, -sz))), post_mat)
    if piers:
        pw, pmat = piers
        for (o, u, n, width), nc in zip(faces_of(cx, cz, w, d, inset / 2), ncols):
            usable = width - 2 * corner
            for i in range(nc + 1):
                c = o + u * (-usable / 2 + usable * i / nc) + Y * (y0 + hh / 2)
                size = (pw, hh, inset) if abs(n.z) > 0.5 else (inset, hh, pw)
                P.add(box(size, c, drop=(Y, -Y, -n)), pmat)


def new_sheets():
    return {m: [] for m in WINDOWS}


def glaze(P, sheets):
    for m in WINDOWS:
        if sheets[m]:
            P.add(sheet(sheets[m]), m)


def home_tower():
    P = Prop("home_tower")
    rng = random.Random(101)
    sh = new_sheets()
    y0, y1 = -46.6, -0.6
    tier(P, rng, sh, 0, 0, 24, 18, y0, y1, (10, 7), (0.55, 0.33, 0.12), ground=5.2, corner=0.9,
         cap=0.5, skip_ground=(4, 5))
    # the entrance on +Z: a portal, two glass doors and a transom
    zf = 9.0
    zg = zf - 0.3 + WINDOW_PROUD
    for sx in (-1, 1):
        P.add(box((0.4, 4.4, 0.3), (sx * 2.05, y0 + 2.2, zf - 0.15), drop=(-Z, -Y)), "facade_light")
        sh["window_lit"].append(([(sx * 0.08, y0 + 0.62, zg), (sx * 1.8, y0 + 0.62, zg),
                                  (sx * 1.8, y0 + 3.5, zg), (sx * 0.08, y0 + 3.5, zg)], Z))
    P.add(box((4.5, 0.45, 0.3), (0, y0 + 4.42, zf - 0.15), drop=(-Z,)), "facade_light")
    sh["window_cool"].append(([(-1.8, y0 + 3.62, zg), (1.8, y0 + 3.62, zg),
                               (1.8, y0 + 4.15, zg), (-1.8, y0 + 4.15, zg)], Z))
    glaze(P, sh)
    P.emit()


def tower_a():
    P = Prop("tower_a")
    rng = random.Random(202)
    sh = new_sheets()
    tier(P, rng, sh, 0, 0, 14, 14, 0, 44, (6, 6), (0.55, 0.33, 0.12), ground=3.6, band=0.8)
    glaze(P, sh)
    # the roof: a mechanical box with a vent on it
    P.add(box((4.6, 2.4, 3.4), (-2.2, 45.2, 1.6), drop=(-Y,)), "facade")
    P.add(box((4.9, 0.2, 3.7), (-2.2, 46.4, 1.6)), "facade_light")
    P.add(box((1.6, 0.9, 1.6), (3.2, 44.45, -3.0), drop=(-Y,)), "metal_dark")
    P.emit()


def tower_b():
    P = Prop("tower_b")
    rng = random.Random(303)
    sh = new_sheets()
    mix = (0.55, 0.33, 0.12)
    kw = dict(band=0.0, sill=1.0, head=0.35, frac=0.66, piers=(0.45, "facade_light"), corner=0.5,
              post=0.5, cap=0.8)
    tier(P, rng, sh, 0, 0, 18, 16, 0, 40, (8, 7), mix, ground=5.0, **kw)
    tier(P, rng, sh, 0, 0, 13, 11, 40, 58, (6, 5), mix, **kw)
    tier(P, rng, sh, 0, 0, 8, 7, 58, 68, (4, 3), mix, **kw)
    glaze(P, sh)
    P.add(box((2.4, 1.2, 2.4), (0, 68.6, 0), drop=(-Y,)), "facade_light")
    P.add(cyl((0, 69.2, 0), (0, 71.0, 0), 0.16, 0.10, seg=6), "metal_dark")
    P.add(box((0.6, 0.6, 0.6), (0, 71.3, 0)), "beacon")
    anchor("tower_b", "beacon cube centre (0, 71.3, 0), side 0.6")
    P.emit()


def tower_c():
    P = Prop("tower_c")
    rng = random.Random(404)
    sh = new_sheets()
    tier(P, rng, sh, 0, 0, 30, 12, 0, 30, (12, 5), (0.55, 0.33, 0.12), ground=3.6, fh=3.3,
         band=1.45, frac=0.94, corner=0.5, sill=0.05, head=0.05, post=0.4, ground_frac=0.9)
    glaze(P, sh)
    # the roof: a stair hut and a water tank on a stand
    P.add(box((5.0, 2.6, 4.0), (-8.5, 31.3, 0.5), drop=(-Y,)), "facade")
    P.add(box((5.3, 0.2, 4.3), (-8.5, 32.7, 0.5)), "facade_light")
    tx, tz = 9.0, -0.5
    for sx in (-1, 1):
        for sz in (-1, 1):
            P.add(beam((tx + sx * 1.3, 30, tz + sz * 1.3), (tx + sx * 1.2, 32.3, tz + sz * 1.2), 0.22,
                       caps=False), "metal_dark")
        P.add(beam((tx + sx * 1.25, 31.0, tz - 1.25), (tx + sx * 1.25, 32.2, tz + 1.25), 0.1, caps=False),
              "metal_dark")
        P.add(beam((tx - 1.25, 31.0, tz + sx * 1.25), (tx + 1.25, 32.2, tz + sx * 1.25), 0.1, caps=False),
              "metal_dark")
    P.add(box((3.4, 0.2, 3.4), (tx, 32.4, tz)), "metal_dark")
    P.add(revolve([(0, 32.5), (1.85, 32.5), (1.8, 35.5), (0, 35.5)], 16, origin=(tx, 0, tz), flat=True),
          "rust")
    P.add(revolve([(0, 35.5), (2.0, 35.5), (0, 36.5)], 16, origin=(tx, 0, tz), flat=True), "metal_dark")
    P.emit()


def tower_d():
    P = Prop("tower_d")
    rng = random.Random(505)
    sh = new_sheets()
    tier(P, rng, sh, 0, 0, 11, 11, 0, 84, (5, 5), (0.72, 0.20, 0.08), ground=4.6, band=0.6,
         band_mat="facade", band_inset=0.05, frac=0.7, corner=0.6, post=0.6, cap=0.8)
    glaze(P, sh)
    # the crown: two tapering steps, a mast and its beacon
    crown = nbm()
    lo = [crown.verts.new((sx * 5.0, 84.0, sz * 5.0)) for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    mid = [crown.verts.new((sx * 3.4, 88.5, sz * 3.4)) for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    hi = [crown.verts.new((sx * 1.3, 92.0, sz * 1.3)) for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    for a, b in ((lo, mid), (mid, hi)):
        for i in range(4):
            j = (i + 1) % 4
            crown.faces.new((a[i], a[j], b[j], b[i]))
    crown.faces.new(hi)
    crown.faces.new(lo[::-1])
    P.add(shade_flat(outward(crown)), "facade_light")
    P.add(cyl((0, 92, 0), (0, 102, 0), 0.32, 0.07, seg=6), "metal_dark")
    P.add(sphere((0, 101.0, 0), 0.45, seg=10, rings=6), "beacon")
    anchor("tower_d", "beacon sphere centre (0, 101.0, 0), radius 0.45; mast tip y 102")
    P.emit()


# --------------------------------------------------------------------------
# 7. the stair bulkhead
# --------------------------------------------------------------------------

def bulkhead():
    P = Prop("bulkhead")
    W, H, D = 4.2, 2.9, 3.2
    wall_h = H - 0.15
    P.add(box((W, wall_h, D), (0, wall_h / 2, 0), drop=(-Y, Y)), "brick")
    P.add(box((W + 0.3, 0.15, D + 0.3), (0, H - 0.075, 0), bevel=0.02), "concrete")
    zf = D / 2
    dx = 0.45
    P.add(box((0.95, 2.05, 0.05), (dx, 1.025, zf + 0.012), bevel=0.008), "metal_dark")
    for sx in (-1, 1):
        P.add(box((0.07, 2.12, 0.09), (dx + sx * 0.51, 1.06, zf + 0.02)), "metal")
    P.add(box((1.09, 0.07, 0.09), (dx, 2.155, zf + 0.02)), "metal")
    P.add(box((0.87, 0.22, 0.006), (dx, 0.16, zf + 0.04)), "metal")                 # kick plate
    P.add(box((0.05, 0.16, 0.012), (dx + 0.37, 1.02, zf + 0.043), bevel=0.004), "metal")
    P.add(beam((dx + 0.37, 1.05, zf + 0.085), (dx + 0.25, 1.05, zf + 0.085), 0.02, bevel=0.005), "metal")
    P.add(cyl((dx + 0.37, 1.05, zf + 0.04), (dx + 0.37, 1.05, zf + 0.09), 0.012, seg=8), "metal")
    P.add(box((1.3, 0.08, 0.3), (dx, 0.04, zf + 0.15), bevel=0.012), "concrete")    # the step
    P.add(box((1.2, 0.14, 0.05), (dx, 2.27, zf + 0.012), bevel=0.01), "concrete")   # lintel

    # the caged lamp over the door
    bulb = Vector((dx, 2.50, zf + 0.15))
    P.add(box((0.13, 0.13, 0.03), (dx, 2.60, zf + 0.015), bevel=0.006), "metal_dark")
    P.add(cyl((dx, 2.60, zf + 0.02), (dx, 2.60, zf + 0.15), 0.014, seg=8), "metal_dark")
    P.add(revolve([(0, 0.105), (0.03, 0.10), (0.085, 0.07), (0.085, 0.06), (0, 0.06)], 12, origin=bulb),
          "metal_dark")
    P.add(sphere(bulb, 0.045, seg=10, rings=6, squash=1.15), "lamp")
    for i in range(6):
        a = 2 * math.pi * i / 6
        c, s = math.cos(a), math.sin(a)
        path = [bulb + Vector((c * r, h, s * r)) for r, h in
                ((0.074, 0.06), (0.076, 0.0), (0.062, -0.055), (0.03, -0.085), (0.0, -0.09))]
        P.add(tube(path, 0.004, sides=3, caps=False), "metal_dark")
    P.add(torus(0.076, 0.004, seg=12, sub=3, origin=bulb), "metal_dark")
    anchor("bulkhead", f"door-lamp bulb centre ({bulb.x:.2f}, {bulb.y:.2f}, {bulb.z:.2f}), radius 0.045; "
           f"door centre x {dx}, 0.95 x 2.05 on the z = {zf} face")

    # the louvred vent on +X
    xs, vy, vz = W / 2, 2.05, -0.55
    P.add(box((0.02, 0.44, 0.60), (xs + 0.012, vy, vz)), "metal_dark")
    for sy in (-1, 1):
        P.add(box((0.07, 0.04, 0.70), (xs + 0.035, vy + sy * 0.24, vz), bevel=0.006), "metal")
        P.add(box((0.07, 0.44, 0.04), (xs + 0.035, vy, vz + sy * 0.33), bevel=0.006), "metal")
    for i in range(6):
        y = vy - 0.19 + i * 0.075
        P.add(beam((xs + 0.04, y, vz - 0.31), (xs + 0.04, y, vz + 0.31), 0.085, 0.008,
                   up=(0.55, 0.83, 0), caps=False), "metal")
    P.emit()


# --------------------------------------------------------------------------
# 8. the water tower
# --------------------------------------------------------------------------

def water_tower():
    P = Prop("water_tower")
    foot, head, leg_top = 1.2, 1.05, 3.25

    def leg(sx, sz, y):
        k = foot + (head - foot) * y / leg_top
        return Vector((sx * k, y, sz * k))

    corners = ((1, 1), (-1, 1), (-1, -1), (1, -1))
    for sx, sz in corners:
        P.add(beam(leg(sx, sz, 0), leg(sx, sz, leg_top), 0.11, up=X), "metal_dark")
        P.add(box((0.26, 0.02, 0.26), (sx * foot, 0.01, sz * foot)), "metal_dark")
    for i in range(4):
        a, b = corners[i], corners[(i + 1) % 4]
        out = Vector((a[0] + b[0], 0, a[1] + b[1])).normalized()
        for y in (0.3, 1.75, 3.1):
            P.add(beam(leg(*a, y), leg(*b, y), 0.06, caps=False), "metal_dark")
        for ya, yb in ((0.3, 1.75), (1.75, 3.1)):
            P.add(beam(leg(*a, ya) + out * 0.02, leg(*b, yb) + out * 0.02, 0.035, caps=False), "metal_dark")
            P.add(beam(leg(*b, ya) - out * 0.02, leg(*a, yb) - out * 0.02, 0.035, caps=False), "metal_dark")
    for sz in (-1, 1):
        P.add(box((3.1, 0.15, 0.12), (0, leg_top + 0.075, sz * head)), "metal_dark")
    for i in range(6):
        P.add(box((0.08, 0.10, 3.0), (-1.25 + 0.5 * i, leg_top + 0.2, 0)), "metal_dark")

    # the tank: 32 staves, four hoops (closer together low down), a cone roof
    y0, y1 = 3.5, 6.5
    r0, r1 = 1.42, 1.38
    P.add(revolve([(0, y0), (r0, y0), (r1, y1), (0, y1)], 32, flat=True), "wood")
    for y in (3.72, 4.32, 5.12, 6.12):
        r = r0 + (r1 - r0) * (y - y0) / (y1 - y0)
        P.add(torus(r + 0.004, 0.024, seg=32, sub=4, origin=(0, y, 0)), "metal_dark")
    P.add(revolve([(0, 6.47), (1.56, 6.47), (1.58, 6.50), (0.11, 7.36), (0.05, 7.38), (0.05, 7.45),
                   (0.09, 7.50), (0.06, 7.56), (0, 7.60)], 32, angle=35.0), "rust")

    # the ladder up the +X side
    lx = 1.68
    for sz in (-1, 1):
        P.add(beam((lx, 0, sz * 0.2), (lx, 6.95, sz * 0.2), 0.05, 0.03, up=X), "metal_dark")
        for y, x_in in ((1.75, 1.13), (3.3, 1.05), (4.6, 1.39), (6.2, 1.38)):
            P.add(beam((x_in, y, sz * 0.2), (lx, y, sz * 0.2), 0.025, caps=False), "metal_dark")
    for i in range(22):
        P.add(beam((lx, 0.3 + 0.3 * i, -0.2), (lx, 0.3 + 0.3 * i, 0.2), 0.024, caps=False), "metal_dark")

    # the fill pipe down the (-X, +Z) leg
    pipe = [(-1.33, 0.0, 1.33), (-1.33, 0.1, 1.33), (-1.185, 3.2, 1.185), (-1.18, 3.55, 1.18),
            (-1.14, 3.78, 1.14), (-0.97, 3.85, 0.97)]
    P.add(tube(pipe, 0.04, sides=8), "metal")
    P.add(cyl((-1.33, 0.0, 1.33), (-1.33, 0.03, 1.33), 0.08, seg=8), "metal")
    anchor("water_tower", "total height 7.60 (finial tip); tank y 3.5..6.5, radius 1.42..1.38; "
           "legs at (+-1.2, 0, +-1.2); ladder on +X at x 1.68")
    P.emit()


# --------------------------------------------------------------------------
# 9-11. the plant on the roof
# --------------------------------------------------------------------------

def ac_unit():
    P = Prop("ac_unit")
    for sx in (-1, 1):
        P.add(box((0.10, 0.08, 0.9), (sx * 0.55, 0.04, 0), bevel=0.008), "metal_dark")
    top = 1.02
    P.add(box((1.5, top - 0.08, 0.84), (0, (top + 0.08) / 2, 0), bevel=0.015), "metal")
    # the fan: a collar, a dark well, a grille of rings and spokes over it
    fx = -0.22
    P.add(revolve([(0.37, top - 0.01), (0.37, top + 0.045), (0.40, top + 0.045), (0.42, top - 0.01)], 24,
                  origin=(fx, 0, 0)), "metal")
    P.add(disc(0.37, top + 0.004, 24, centre=(fx, 0)), "metal_dark")
    gy = top + 0.06
    for r in (0.12, 0.24, 0.36):
        P.add(torus(r, 0.007, seg=24, sub=4, origin=(fx, gy, 0)), "metal_dark")
    for i in range(8):
        a = 2 * math.pi * i / 8
        P.add(beam((fx + 0.05 * math.cos(a), gy, 0.05 * math.sin(a)),
                   (fx + 0.39 * math.cos(a), gy - 0.012, 0.39 * math.sin(a)), 0.012, 0.01, caps=False),
              "metal_dark")
    P.add(cyl((fx, top + 0.004, 0), (fx, gy + 0.02, 0), 0.06, seg=10), "metal_dark")
    for i in range(5):   # fan blades in the well
        a = 2 * math.pi * i / 5
        d = Vector((math.cos(a), 0, math.sin(a)))
        P.add(beam(Vector((fx, top + 0.025, 0)) + d * 0.05, Vector((fx, top + 0.025, 0)) + d * 0.33,
                   0.11, 0.006, up=(d.z * 0.5, 1, -d.x * 0.5), caps=False), "metal")
    # an access panel beside the fan
    P.add(box((0.42, 0.012, 0.6), (0.46, top + 0.004, 0), bevel=0.004), "metal")
    # louvres on +Z
    zf = 0.42
    P.add(box((1.26, 0.62, 0.012), (0, 0.55, zf + 0.004)), "metal_dark")
    for i in range(9):
        y = 0.28 + i * 0.068
        P.add(beam((-0.63, y, zf + 0.018), (0.63, y, zf + 0.018), 0.075, 0.006, up=(0, 0.85, 0.5),
                   caps=False), "metal")
    for sx in (-1, 1):
        P.add(box((0.04, 0.68, 0.03), (sx * 0.65, 0.55, zf + 0.015)), "metal")
    # the conduit on +X
    P.add(box((0.06, 0.22, 0.18), (0.78, 0.5, -0.2), bevel=0.008), "metal_dark")
    path = [(0.80, 0.42, -0.2), (0.86, 0.38, -0.2), (0.885, 0.31, -0.2), (0.885, 0.0, -0.2)]
    P.add(tube(path, 0.025, sides=8), "metal")
    P.emit()


def vent_stack():
    P = Prop("vent_stack")
    r = 0.2
    P.add(revolve([(0, 0), (0.42, 0), (0.42, 0.015), (0.26, 0.16), (r, 0.20), (r, 1.80), (r - 0.012, 1.80),
                   (r - 0.012, 1.25), (0, 1.25)], 20), "metal")
    for y in (0.75, 1.72):
        P.add(revolve([(r, y - 0.03), (r + 0.012, y - 0.025), (r + 0.012, y + 0.025), (r, y + 0.03)], 20),
              "metal")
    # the rain cap on three struts
    P.add(revolve([(0, 1.95), (0.33, 1.95), (0.34, 1.965), (0.02, 2.15), (0, 2.15)], 20), "metal")
    for i in range(3):
        a = 2 * math.pi * i / 3 + 0.5
        c, s = math.cos(a), math.sin(a)
        P.add(beam((c * (r + 0.008), 1.70, s * (r + 0.008)), (c * 0.28, 1.955, s * 0.28), 0.03, 0.008,
                   up=(c, 0, s), caps=False), "metal")
    # the side branch: out of the stack and down through the roof
    br = 0.125
    path = [(0.12, 1.0, 0), (0.40, 1.0, 0), (0.50, 0.97, 0), (0.57, 0.90, 0), (0.60, 0.80, 0), (0.60, 0.0, 0)]
    P.add(tube(path, br, sides=14, angle=30.0), "metal")
    P.add(revolve([(br, 0.0), (br + 0.07, 0.0), (br + 0.07, 0.012), (br, 0.07)], 14, origin=(0.60, 0, 0)),
          "metal")
    anchor("vent_stack", "top opening centre (0, 1.80, 0), inner radius 0.188; the rain cap spans "
           "y 1.95..2.15 (radius 0.34), so steam leaves through the 0.15 m gap under it")
    P.emit()


def antenna():
    P = Prop("antenna")
    H = 6.0
    R = 0.3 / math.sqrt(3)
    legs = [Vector((R * math.cos(math.radians(a)), 0, R * math.sin(math.radians(a)))) for a in (90, 210, 330)]
    P.add(box((0.5, 0.03, 0.5), (0, 0.015, 0)), "metal_dark")
    for p in legs:
        P.add(cyl(p, p + Y * H, 0.014, seg=5), "metal_dark")
    bays = 12
    step = H / bays
    for i in range(3):
        a, b = legs[i], legs[(i + 1) % 3]
        for k in range(bays):
            lo, hi = Y * (k * step + 0.02), Y * ((k + 1) * step - 0.02)
            pa, pb = (a + lo, b + hi) if (k + i) % 2 == 0 else (b + lo, a + hi)
            P.add(cyl(pa, pb, 0.006, seg=3, caps=False), "metal_dark")
        for k in range(0, bays + 1, 2):
            P.add(cyl(a + Y * max(0.03, k * step - 0.01), b + Y * max(0.03, k * step - 0.01), 0.006, seg=3,
                      caps=False), "metal_dark")
    P.add(revolve([(0, H), (0.2, H), (0.2, H + 0.02), (0.02, H + 0.03), (0.015, H + 0.05), (0, H + 0.05)], 6),
          "metal_dark")
    tip = Vector((0, H + 0.10, 0))
    P.add(sphere(tip, 0.06, seg=10, rings=6), "beacon")

    # the dish, looking up and out toward +Z
    elev = math.radians(35)
    axis = Vector((0, math.sin(elev), math.cos(elev)))
    apex = Vector((0, 4.0, 0.42))
    rim, depth = 0.45, 0.13
    k = depth / rim ** 2
    n = 6
    front = [(rim * i / n, k * (rim * i / n) ** 2) for i in range(n + 1)]
    back = [(r, h - 0.014) for r, h in reversed(front)]
    P.add(revolve(front + [(rim + 0.006, depth - 0.007)] + back, 20, origin=apex, axis=axis, angle=60.0),
          "metal")
    focus = apex + axis * (rim ** 2 / (4 * depth))
    fr = frame(axis)
    for i in range(3):
        a = 2 * math.pi * i / 3 + math.pi / 2
        p = apex + fr @ Vector((rim * math.cos(a), rim * math.sin(a), depth))
        P.add(cyl(p, focus, 0.006, seg=3, caps=False), "metal_dark")
    P.add(cyl(focus - axis * 0.05, focus + axis * 0.03, 0.03, 0.022, seg=8), "metal_dark")
    P.add(cyl(apex - axis * 0.012, apex - axis * 0.16, 0.05, seg=8), "metal_dark")
    P.add(beam(apex - axis * 0.13, (0, 4.05, 0.17), 0.05, 0.04), "metal_dark")
    P.add(beam(apex - axis * 0.13, (0, 3.75, 0.17), 0.03, 0.03), "metal_dark")

    # a yagi toward -X and a whip on an outrigger
    P.add(beam((0.12, 5.2, 0.0), (-1.05, 5.2, 0.0), 0.022), "metal_dark")
    for x, length in ((-0.15, 0.52), (-0.36, 0.48), (-0.58, 0.44), (-0.80, 0.40), (-1.0, 0.36)):
        P.add(cyl((x, 5.213, -length / 2), (x, 5.213, length / 2), 0.006, seg=4), "metal")
    P.add(beam((0.05, 4.7, -0.1), (0.5, 4.7, -0.28), 0.022), "metal_dark")
    P.add(cyl((0.5, 4.66, -0.28), (0.5, 4.84, -0.28), 0.018, seg=6), "metal_dark")
    P.add(cyl((0.5, 4.84, -0.28), (0.5, 5.95, -0.28), 0.007, 0.004, seg=4), "metal")

    # three guys to anchors on the roof
    for a in (90, 210, 330):
        d = Vector((math.cos(math.radians(a)), 0, math.sin(math.radians(a))))
        foot = d * 1.3
        P.add(box((0.14, 0.10, 0.14), foot + Y * 0.05, bevel=0.01), "metal_dark")
        P.add(torus(0.022, 0.006, seg=8, sub=3, origin=foot + Y * 0.115, axis=d.cross(Y)), "metal_dark")
        P.add(cyl(foot + Y * 0.12, d * R + Y * 3.5, 0.004, seg=3, caps=False), "metal_dark")
    anchor("antenna", f"beacon sphere centre (0, {tip.y:.2f}, 0), radius 0.06; dish centre "
           f"({apex.x:.2f}, {apex.y:.2f}, {apex.z:.2f}) axis (0, {axis.y:.3f}, {axis.z:.3f}); "
           "guy anchors 1.3 m out at 90/210/330 degrees in XZ (the first on +Z)")
    P.emit()


# --------------------------------------------------------------------------
# 12. the workbench under its awning
# --------------------------------------------------------------------------

def coil(centre, radius, turns, r, rise, per=16, sides=5, shrink=0.0):
    """A stacked coil lying flat: a tube round `centre`, climbing `rise` a turn."""
    n = int(turns * per)
    path = []
    for i in range(n + 1):
        a = 2 * math.pi * i / per
        rr = radius - shrink * i / n + 0.004 * math.sin(a * 2.3)
        path.append(Vector(centre) + Vector((rr * math.cos(a), rise * i / per, rr * math.sin(a))))
    return tube(path, r, sides=sides)


def workbench():
    P = Prop("workbench")
    top = 0.85
    for i in range(4):   # four planks
        P.add(box((1.8, 0.05, 0.1845), (0, top - 0.025, -0.375 + 0.1875 * (i + 0.5)), bevel=0.006), "wood")
    for sx in (-1, 1):
        for sz in (-1, 1):
            P.add(box((0.08, top - 0.05, 0.08), (sx * 0.84, (top - 0.05) / 2, sz * 0.315), bevel=0.006,
                      drop=(Y,)), "wood")
        P.add(box((0.03, 0.11, 0.55), (sx * 0.85, 0.735, 0), bevel=0.004), "wood")
        P.add(box((0.03, 0.07, 0.55), (sx * 0.85, 0.20, 0), bevel=0.004), "wood")
        P.add(box((1.6, 0.11, 0.03), (0, 0.735, sx * 0.33), bevel=0.004), "wood")
    shelf = 0.2475
    P.add(box((1.66, 0.025, 0.62), (0, shelf - 0.0125, 0), bevel=0.004), "wood")

    # on the shelf: a toolbox and a coil of cable
    tx = 0.48
    P.add(box((0.42, 0.14, 0.2), (tx, shelf + 0.07, 0.02), bevel=0.008), "rust")
    P.add(box((0.43, 0.035, 0.21), (tx, shelf + 0.155, 0.02), bevel=0.008), "rust")
    P.add(box((0.05, 0.05, 0.012), (tx, shelf + 0.13, 0.126), bevel=0.003), "metal")
    handle = catmull([(tx - 0.09, shelf + 0.17, 0.02), (tx - 0.075, shelf + 0.205, 0.02),
                      (tx + 0.075, shelf + 0.205, 0.02), (tx + 0.09, shelf + 0.17, 0.02)], per=3)
    P.add(tube(handle, 0.007, sides=5), "metal_dark")
    P.add(coil((-0.5, shelf + 0.013, 0.0), 0.15, 3.6, 0.012, 0.024), "metal_dark")

    # the lean-to: tall posts behind, short in front, a corrugated sheet on them
    zb, zf, px = -0.6, 0.7, 1.05
    hb, hf = 2.3, 2.0
    for sx in (-1, 1):
        P.add(beam((sx * px, 0, zb), (sx * px, hb, zb), 0.05, up=X), "metal_dark")
        P.add(beam((sx * px, 0, zf), (sx * px, hf, zf), 0.05, up=X), "metal_dark")
        for z in (zb, zf):
            P.add(box((0.14, 0.012, 0.14), (sx * px, 0.006, z)), "metal_dark")
        P.add(beam((sx * px, hb - 0.02, zb - 0.06), (sx * px, hf - 0.02, zf + 0.06), 0.04, 0.05, up=X),
              "metal_dark")
    slope = (hf - hb) / (zf - zb)
    for z in (zb + 0.05, 0.05, zf - 0.05):
        y = hb + slope * (z - zb) + 0.02
        P.add(beam((-1.12, y, z), (1.12, y, z), 0.035, 0.035), "metal_dark")
    # the sheet: 2.3 wide, 1.4 down the slope, its waves running with the fall
    z0, z1 = -0.65, 0.75
    amp, pitch, n = 0.014, 0.1, 92
    lift = 0.055

    def roof_y(z):
        return hb + slope * (z - zb) + lift

    polys = []
    for i in range(n):
        xa, xb = -1.15 + 2.3 * i / n, -1.15 + 2.3 * (i + 1) / n
        wa = amp * math.sin(2 * math.pi * (xa + 1.15) / pitch)
        wb = amp * math.sin(2 * math.pi * (xb + 1.15) / pitch)
        for off, nrm in ((0.0, Y), (-0.004, -Y)):
            polys.append(([(xa, roof_y(z0) + wa + off, z0), (xb, roof_y(z0) + wb + off, z0),
                           (xb, roof_y(z1) + wb + off, z1), (xa, roof_y(z1) + wa + off, z1)], nrm))
    top_bm = sheet(polys[0::2])
    bmesh.ops.remove_doubles(top_bm, verts=top_bm.verts[:], dist=1e-5)
    und_bm = sheet(polys[1::2])
    bmesh.ops.remove_doubles(und_bm, verts=und_bm.verts[:], dist=1e-5)
    P.add(shade_smooth(top_bm, 80.0), "metal")
    P.add(shade_smooth(und_bm, 80.0), "metal")
    P.add(beam((-1.16, roof_y(z1) - 0.002, z1 + 0.005), (1.16, roof_y(z1) - 0.002, z1 + 0.005), 0.03, 0.045,
               bevel=0.004), "rust")
    anchor("workbench", f"top surface y = {top}; bench top spans x -0.9..0.9, z -0.375..0.375, all of it "
           f"clear; lower shelf surface y = {shelf}; awning sheet x -1.15..1.15, z {z0}..{z1}, "
           f"y {roof_y(z0):.3f} at the back to {roof_y(z1):.3f} at the front; posts at x +-{px}, "
           f"z {zb} (2.3 tall) and z {zf} (2.0 tall)")
    P.emit()


# --------------------------------------------------------------------------
# 13. the terminal
# --------------------------------------------------------------------------

def rrect(hw, hh, r, cy, z, cs=6, es=4):
    """A rounded rectangle in the XY plane at z, CCW seen from +Z: the points
    and each point's outward direction."""
    pts, nrm = [], []
    corners = [(hw - r, hh - r, 0), (-(hw - r), hh - r, 90), (-(hw - r), -(hh - r), 180),
               (hw - r, -(hh - r), 270)]
    for ci, (px, py, a0) in enumerate(corners):
        for k in range(cs + 1):
            a = math.radians(a0 + 90.0 * k / cs)
            pts.append(Vector((px + r * math.cos(a), cy + py + r * math.sin(a), z)))
            nrm.append(Vector((math.cos(a), math.sin(a), 0)))
        nx, ny, na = corners[(ci + 1) % 4]
        nxt = Vector((nx + r * math.cos(math.radians(na)), cy + ny + r * math.sin(math.radians(na)), z))
        last = pts[-1]
        for k in range(1, es):
            pts.append(last + (nxt - last) * (k / es))
            nrm.append(nrm[-1].copy())
    return pts, nrm


def terminal():
    P = Prop("terminal")
    cream = nbm()
    lay = cream.verts.layers.float_vector[CN]

    def ring(hw, y0, y1, r, z):
        pts, nrm = rrect(hw, (y1 - y0) / 2, r, (y0 + y1) / 2, z)
        return [cream.verts.new(p) for p in pts], nrm

    def bridge(a, b):
        n = len(a)
        return [cream.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i])) for i in range(n)]

    def loop_edges(vs):
        n = len(vs)
        return [cream.edges.get((vs[i], vs[(i + 1) % n])) for i in range(n)]

    # the case, back to front
    b0, _ = ring(0.176, 0.034, 0.386, 0.030, -0.250)
    b1, n_b1 = ring(0.190, 0.020, 0.400, 0.040, -0.238)
    mid, _ = ring(0.260, 0.020, 0.490, 0.040, 0.030)
    f1, n_f1 = ring(0.260, 0.020, 0.490, 0.040, 0.241)
    f0, _ = ring(0.251, 0.029, 0.481, 0.034, 0.250)
    scx, scy = 0.0, 0.30
    sw, sh_ = 0.36, 0.27
    z_edge, bulge = 0.223, 0.012
    op, _ = ring(0.204, scy - 0.159, scy + 0.159, 0.042, 0.250)
    inn_pts, _ = rrect(sw / 2, sh_ / 2, 0.030, scy, z_edge)
    inn = [cream.verts.new(p) for p in inn_pts]
    cream.faces.new(b0[::-1])
    bridge(b0, b1)
    bridge(b1, mid)
    bridge(mid, f1)
    bridge(f1, f0)
    bridge(f0, op)
    bridge(op, inn)
    cream.normal_update()
    for f in cream.faces:
        f.smooth = True
    for e in cream.edges:
        e.smooth = True
    for vs in (b1, mid, op, inn):
        for e in loop_edges(vs):
            e.smooth = False
    for v in b0:
        v[lay] = -Z
    for v, n in zip(f1, n_f1):
        v[lay] = n
    for v in f0:
        v[lay] = Z
    P.add(cream, "plastic_cream")

    # the glass: rings shrinking from the bezel's lip to the centre, bulging as they go
    glass = nbm()
    c = Vector((scx, scy, 0))
    rows = []
    for s in (1.0, 0.86, 0.68, 0.48, 0.26):
        rows.append([glass.verts.new((c.x + (p.x - c.x) * s, c.y + (p.y - c.y) * s,
                                      z_edge + bulge * (1 - s * s))) for p in inn_pts])
    mid_v = glass.verts.new((scx, scy, z_edge + bulge))
    n = len(inn_pts)
    for a, b in zip(rows, rows[1:]):
        for i in range(n):
            glass.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
    for i in range(n):
        glass.faces.new((rows[-1][i], rows[-1][(i + 1) % n], mid_v))
    glass.normal_update()
    assert all(f.normal.z > 0 for f in glass.faces)
    for f in glass.faces:
        f.smooth = True
    P.add(glass, "screen")
    anchor("terminal", f"screen centre ({scx}, {scy}, {z_edge + bulge:.3f}), normal (0, 0, 1); glass "
           f"{sw} wide x {sh_} high, corner radius 0.03, its rim at z = {z_edge} (bulge {bulge}); "
           "case x -0.26..0.26, y 0..0.49, z -0.25..0.25; keyboard x -0.23..0.23, z 0.33..0.50")

    # the foot it stands on, and the chin's furniture
    P.add(box((0.34, 0.02, 0.42), (0, 0.01, 0.01), drop=(Y,)), "metal_dark")
    P.add(box((0.016, 0.007, 0.004), (0.20, 0.085, 0.251)), "lamp")
    P.add(box((0.085, 0.02, 0.004), (-0.165, 0.085, 0.2505), bevel=0.0015), "metal_dark")
    for x in (0.115, 0.15):
        P.add(revolve([(0.012, 0.0), (0.012, 0.010), (0.010, 0.013), (0, 0.013)], 12, origin=(x, 0.085, 0.25),
                      axis=Z), "metal_dark")
    anchor("terminal", "power LED (lamp) centre (0.20, 0.085, 0.252), 16 x 7 mm")

    # vent slots along the sloping top: a dark panel with ribs over it
    a, b = Vector((0, 0.49, 0.03)), Vector((0, 0.40, -0.238))
    along = (a - b).normalized()
    nrm = X.cross(along) * -1.0
    if nrm.y < 0:
        nrm = -nrm
    m = Matrix.Translation((a + b) / 2) @ Matrix((X, nrm, X.cross(nrm))).transposed().to_4x4()
    P.add(xf(box((0.25, 0.002, 0.15), (0, 0.0012, 0)), m), "metal_dark")
    ribs = nbm()
    for i in range(12):
        join(ribs, box((0.009, 0.006, 0.156), (-0.121 + 0.022 * i, 0.003, 0), drop=(-Y,)))
    for sz in (-1, 1):
        join(ribs, box((0.262, 0.006, 0.009), (0, 0.003, sz * 0.0795), drop=(-Y,)))
    P.add(xf(ribs, m), "plastic_cream")

    # the keyboard: a wedge, keys on its slope
    kz0, kz1, kh0, kh1 = 0.33, 0.50, 0.060, 0.035
    body = nbm()
    bmesh.ops.create_cube(body, size=1.0)
    for v in body.verts:
        z = kz0 if v.co.z < 0 else kz1
        y = 0.0 if v.co.y < 0 else (kh0 if v.co.z < 0 else kh1)
        v.co = Vector((v.co.x * 0.46, y, z))
    P.add(finish_solid(body, 0.006), "plastic_cream")
    kd = Vector((0, kh1 - kh0, kz1 - kz0)).normalized()
    kn = Vector((0, kd.z, -kd.y))
    km = Matrix.Translation((0, kh0, kz0)) @ Matrix((X, kn, kd)).transposed().to_4x4()

    def key(x, s, w, d=0.021, h=0.009):
        k = nbm()
        lo = [k.verts.new((x + sx * w / 2, -0.001, s + sz * d / 2))
              for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        hi = [k.verts.new((x + sx * (w / 2 - 0.003), h, s + sz * (d / 2 - 0.003) - 0.001))
              for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        k.faces.new(hi[::-1])
        for i in range(4):
            j = (i + 1) % 4
            k.faces.new((lo[j], lo[i], hi[i], hi[j]))
        return k

    keys = nbm()
    pitch = 0.0285
    for row, stagger in enumerate((0.0, 0.007, 0.013, 0.004)):
        s = 0.026 + row * 0.0262
        for i in range(14):
            x = -6.5 * pitch + i * pitch + stagger - 0.006
            join(keys, key(x, s, 0.0245))
    s = 0.026 + 4 * 0.0262
    for i in (0, 1, 2, 11, 12, 13):
        join(keys, key(-6.5 * pitch + i * pitch, s, 0.0245))
    join(keys, key(0.0, s, 8 * pitch - 0.004))
    P.add(xf(shade_flat(keys), km), "metal_dark")

    # the keyboard's lead, and the mains cable drooping off the back of the bench
    lead = catmull([(-0.15, 0.030, 0.333), (-0.152, 0.008, 0.31), (-0.158, 0.006, 0.285),
                    (-0.15, 0.022, 0.262), (-0.15, 0.04, 0.245)], per=3)
    P.add(tube(lead, 0.004, sides=5), "metal_dark")
    P.add(cyl((0.08, 0.10, -0.245), (0.08, 0.10, -0.275), 0.012, 0.009, seg=8), "metal_dark")
    cable = catmull([(0.08, 0.10, -0.27), (0.08, 0.097, -0.305), (0.083, 0.05, -0.335), (0.087, -0.08, -0.345),
                     (0.092, -0.27, -0.340), (0.088, -0.45, -0.334)], per=4)
    P.add(tube(cable, 0.006, sides=6), "metal_dark")
    anchor("terminal", "mains cable leaves the back at (0.08, 0.10, -0.25) and hangs to y = -0.45 at "
           "z = -0.34: stand the case's back within 0.06 of the bench's -Z edge")
    P.emit()


# --------------------------------------------------------------------------
# 14-16. planters
# --------------------------------------------------------------------------

def planter_long():
    P = Prop("planter_long")
    W, H, D = 4.0, 0.5, 1.1
    post, rail = 0.09, 0.03
    ph = H - rail
    for sx in (-1, 1):
        for sz in (-1, 1):
            P.add(box((post, ph, post), (sx * (W - post) / 2, ph / 2, sz * (D - post) / 2), bevel=0.006,
                      drop=(Y, -Y)), "wood")
        for x in (-0.67, 0.67):
            P.add(box((0.07, ph, 0.035), (x, ph / 2, sx * (D / 2 - 0.0175)), bevel=0.005, drop=(Y, -Y)),
                  "wood")
        for k in range(3):
            y = 0.085 + 0.15 * k
            P.add(box((W - 2 * post + 0.01, 0.14, 0.03), (0, y, sx * (D / 2 - 0.035)), bevel=0.006), "wood")
            P.add(box((0.03, 0.14, D - 2 * post + 0.01), (sx * (W / 2 - 0.035), y, 0), bevel=0.006), "wood")
        P.add(box((W, rail, 0.12), (0, H - rail / 2, sx * (D - 0.12) / 2), bevel=0.007), "wood")
        P.add(box((0.12, rail, D - 0.24), (sx * (W - 0.12) / 2, H - rail / 2, 0), bevel=0.007), "wood")
    soil = 0.44
    xs, zs = W / 2 - 0.05, D / 2 - 0.05
    P.add(sheet([([(-xs, soil, -zs), (xs, soil, -zs), (xs, soil, zs), (-xs, soil, zs)], Y)]), "soil")
    anchor("planter_long", f"soil surface y = {soil}, open between x +-{W / 2 - 0.12:.2f}, z +-{D / 2 - 0.12:.2f}")
    P.emit()


def planter_round():
    P = Prop("planter_round")
    soil = 0.62
    P.add(revolve([(0, 0), (1.05, 0), (1.07, 0.02), (1.07, 0.30), (1.055, 0.315), (1.055, 0.345),
                   (1.07, 0.36), (1.07, 0.58), (1.10, 0.64), (1.10, 0.69), (1.09, 0.70), (0.99, 0.70),
                   (0.98, 0.69), (0.98, soil - 0.03), (0, soil - 0.03)], 48), "concrete")
    P.add(disc(0.98, soil, 48), "soil")
    anchor("planter_round", f"soil surface y = {soil}, radius 0.98; lip top y 0.70, outer radius 1.10")
    P.emit()


def pot():
    P = Prop("pot")
    soil = 0.40
    P.add(revolve([(0, 0), (0.19, 0), (0.205, 0.012), (0.21, 0.03), (0.20, 0.034), (0.185, 0.02),
                   (0, 0.02)], 24), "terracotta")
    P.add(revolve([(0, 0.02), (0.15, 0.02), (0.158, 0.03), (0.228, 0.395), (0.244, 0.398), (0.25, 0.412),
                   (0.25, 0.438), (0.244, 0.45), (0.228, 0.45), (0.222, 0.44), (0.216, soil - 0.02),
                   (0, soil - 0.02)], 24), "terracotta")
    P.add(disc(0.219, soil, 24), "soil")
    anchor("pot", f"soil surface y = {soil}, radius 0.22; rim top y 0.45, radius 0.25")
    P.emit()


# --------------------------------------------------------------------------
# 17. the neon sun
# --------------------------------------------------------------------------

def neon_sun():
    P = Prop("neon_sun")
    cy, zt = 2.9, 0.1
    half, top = 2.2, 4.6
    tube_r = 0.035

    def bar(a, b, w=0.035, t=0.03, caps=True):
        """A frame member in the sign's plane (z = 0), `w` wide, `t` deep."""
        return beam((a[0], a[1], 0), (b[0], b[1], 0), w, t, up=Z, caps=caps)

    def polar(r, deg):
        return (r * math.cos(math.radians(deg)), cy + r * math.sin(math.radians(deg)))

    def post(x, y, z=zt):
        return cyl((x, y, 0.012), (x, y, z), 0.008, seg=5, caps=False)

    # legs, chords and the truss under the horizon
    for sx in (-1, 1):
        P.add(beam((sx * half, 0, 0), (sx * half, top + 0.025, 0), 0.07, 0.07, up=X), "metal_dark")
        P.add(beam((sx * half, 3.2, -0.03), (sx * half, 0, -1.7), 0.05, 0.05, up=X), "metal_dark")
        P.add(beam((sx * half, 0.03, 0), (sx * half, 0.03, -1.7), 0.04, 0.04), "metal_dark")
        P.add(beam((sx * half, 1.6, 0), (sx * half, 1.2, -1.06), 0.03, 0.03, up=X), "metal_dark")
        for z in (0.0, -1.7):
            P.add(box((0.24, 0.015, 0.24), (sx * half, 0.0075, z)), "metal_dark")
    rail_y, chord_y = 1.9, 1.5
    for y, w in ((top, 0.05), (rail_y, 0.05), (chord_y, 0.05)):
        P.add(bar((-half, y), (half, y), w), "metal_dark")
    n = 11
    for i in range(n):
        xa, xb = -half + 2 * half * i / n, -half + 2 * half * (i + 1) / n
        ya, yb = (chord_y, rail_y) if i % 2 == 0 else (rail_y, chord_y)
        P.add(bar((xa, ya), (xb, yb), 0.022, 0.02, caps=False), "metal_dark")

    # the arc that carries the rays, tied to the rail, the legs, the corners and the top
    rays = [180.0 * i / 8 for i in range(9)]
    arc_r = 1.42
    for a, b in zip(rays, rays[1:]):
        P.add(bar(polar(arc_r, a), polar(arc_r, b)), "metal_dark")
    for sx in (-1, 1):
        P.add(bar((sx * arc_r, cy), (sx * arc_r, rail_y)), "metal_dark")
        ax, ay = polar(arc_r, 22.5)
        P.add(bar((sx * ax, ay), (sx * half, ay), 0.03), "metal_dark")
        ax, ay = polar(arc_r, 45.0)
        P.add(bar((sx * ax, ay), (sx * half, top), 0.03), "metal_dark")
        ax, ay = polar(arc_r, 67.5)
        P.add(bar((sx * ax, ay), (sx * ax, top), 0.03), "metal_dark")

    # the disc: two rings, held from outside so nothing crosses the inside
    for r in (0.85, 0.70):
        P.add(torus(r, tube_r, seg=56, sub=8, origin=(0, cy, zt), axis=Z), "neon_disc")
    hold = [33.75, 78.75, 101.25, 146.25]
    for deg in hold:
        inner = polar(0.87, deg)
        P.add(bar(inner, polar(arc_r * math.cos(math.radians(11.25)), deg), 0.025, 0.02, caps=False),
              "metal_dark")
        P.add(post(*polar(0.875, deg)), "metal_dark")
    for x in (-0.5, 0.0, 0.5):   # tabs up from the rail to the ring's foot
        ytop = cy - math.sqrt(0.875 ** 2 - x * x)
        P.add(bar((x, rail_y), (x, ytop + 0.012), 0.025, 0.02, caps=False), "metal_dark")
        P.add(post(x, ytop), "metal_dark")
    for deg in (45, 135, 225, 315):   # spacers between the rings
        a, b = polar(0.70, deg), polar(0.85, deg)
        P.add(cyl((a[0], a[1], zt), (b[0], b[1], zt), 0.007, seg=5, caps=False), "metal_dark")

    # nine rays over the upper half, and the horizon
    def lit_tube(a, b, mat):
        a, b = Vector(a), Vector(b)
        d = (b - a).normalized()
        P.add(cyl(a, b, tube_r, seg=10), mat)
        for p, s in ((a, 1), (b, -1)):
            P.add(cyl(p - d * s * 0.012, p + d * s * 0.03, tube_r + 0.006, seg=10), "metal_dark")

    for deg in rays:
        a, b = polar(1.1, deg), polar(1.75, deg)
        lit_tube((a[0], a[1], zt), (b[0], b[1], zt), "neon_rays")
        P.add(post(*polar(arc_r, deg)), "metal_dark")
    hz, hy = 0.05, 2.0
    lit_tube((-1.9, hy, hz), (1.9, hy, hz), "neon_rays")
    for x in (-1.7, -0.9, 0.9, 1.7):
        P.add(box((0.02, 0.09, 0.02), (x, 1.955, 0.022)), "metal_dark")

    # the transformer at the -X leg, and its lead up to the horizon
    P.add(box((0.30, 0.36, 0.22), (-half, 0.21, -0.32), bevel=0.012), "metal_dark")
    P.add(box((0.34, 0.03, 0.26), (-half, 0.405, -0.32), bevel=0.008), "metal_dark")
    lead = catmull([(-half, 0.42, -0.30), (-half - 0.02, 0.62, -0.12), (-half - 0.045, 0.95, -0.02),
                    (-half - 0.045, 1.80, -0.02), (-half + 0.06, 1.97, 0.03), (-1.94, hy, hz)], per=3)
    P.add(tube(lead, 0.011, sides=5), "metal_dark")
    anchor("neon_sun", f"disc centre (0, {cy}, {zt}); neon_disc rings of radius 0.85 and 0.70 (tube "
           f"radius {tube_r}), nothing inside 0.70 and only four 7 mm spacers between the rings; "
           f"neon_rays: 9 rays at 0, 22.5 .. 180 degrees from radius 1.1 to 1.75 at z = {zt}, and the "
           f"horizon x -1.9..1.9 at y = {hy}, z = {hz}; legs at x +-{half}, back-stays to z = -1.7")
    P.emit()


# --------------------------------------------------------------------------
# 18. string lights
# --------------------------------------------------------------------------

def string_lights():
    P = Prop("string_lights")
    # a parabola through the two ends with its lowest point at y = 1.85
    xa, ya, xb, yb, low = -4.0, 2.6, 4.0, 2.2, 1.85
    k = math.sqrt((ya - low) / (yb - low))
    x0 = (k * xb + xa) / (k + 1)
    a = (yb - low) / (xb - x0) ** 2

    def wire(x):
        return Vector((x, low + a * (x - x0) ** 2, 0))

    P.add(tube([wire(xa + (xb - xa) * i / 40) for i in range(41)], 0.01, sides=6), "metal_dark")
    fine = [wire(xa + (xb - xa) * i / 800) for i in range(801)]
    run = [0.0]
    for p, q in zip(fine, fine[1:]):
        run.append(run[-1] + (q - p).length)
    bulbs = []
    j = 0
    for i in range(1, 14):
        want = run[-1] * i / 14
        while run[j] < want:
            j += 1
        p = fine[j]
        c = p - Y * 0.08
        bulbs.append(c)
        P.add(cyl(c + Y * 0.034, c + Y * 0.074, 0.016, seg=8), "metal_dark")
        P.add(revolve([(0, -0.04), (0.02, -0.034), (0.032, -0.018), (0.035, 0.0), (0.029, 0.018),
                       (0.018, 0.032), (0.015, 0.038), (0, 0.038)], 8, origin=c, angle=80.0), "lamp")
    # the pole at the -X end
    P.add(box((0.3, 0.02, 0.3), (xa, 0.01, 0), bevel=0.005), "metal_dark")
    P.add(cyl((xa, 0.02, 0), (xa, 2.62, 0), 0.03, 0.024, seg=8), "metal_dark")
    P.add(sphere((xa, 2.63, 0), 0.034, seg=8, rings=4), "metal_dark")
    anchor("string_lights", "bulb centres (0.07 across): "
           + ", ".join(f"({b.x:.3f}, {b.y:.3f}, 0)" for b in bulbs))
    anchor("string_lights", f"+X attach point ({xb}, {yb}, 0); pole top (-4, 2.6, 0); the wire's lowest "
           f"point is y = {low} at x = {x0:.3f}")
    P.emit()


# --------------------------------------------------------------------------
# 19-21. skylight, chair, clutter
# --------------------------------------------------------------------------

def skylight():
    P = Prop("skylight")
    half, kerb, apex = 1.2, 0.25, Vector((0, 0.9, 0))
    P.add(box((2 * half, kerb, 2 * half), (0, kerb / 2, 0), bevel=0.02), "concrete")
    e = half - 0.08
    corners = [Vector((sx * e, kerb + 0.01, sz * e)) for sx, sz in ((1, 1), (-1, 1), (-1, -1), (1, -1))]
    panes = []
    for i in range(4):
        a, b = corners[i], corners[(i + 1) % 4]
        n = (a + b) / 2
        panes.append(([a, b, apex], Vector((n.x, 0.6, n.z))))
    P.add(sheet(panes), "skylight")
    lift = Y * 0.012
    for i in range(4):
        a, b = corners[i], corners[(i + 1) % 4]
        mid = (a + b) / 2
        out = Vector((mid.x, 0, mid.z)).normalized()
        nrm = (out * (apex.y - kerb) + Y * e).normalized()
        P.add(beam(a + lift, apex + lift, 0.05, 0.03, up=Y), "metal_dark")
        P.add(beam(mid + nrm * 0.008, apex + nrm * 0.008, 0.035, 0.02, up=nrm), "metal_dark")
        P.add(beam(a + (b - a).normalized() * -0.03, b + (b - a).normalized() * 0.03, 0.03, 0.07,
                   up=Y), "metal_dark")
        p, q = a + (apex - a) * 0.5, b + (apex - b) * 0.5
        P.add(beam(p + nrm * 0.008, q + nrm * 0.008, 0.02, 0.03, up=nrm, caps=False), "metal_dark")
    P.add(revolve([(0, 0.89), (0.09, 0.89), (0.07, 0.93), (0, 0.96)], 4, flat=True), "metal_dark")
    anchor("skylight", "panes rise from y 0.26 at the kerb to the apex (0, 0.9, 0); cap to 0.96")
    P.emit()


def chair():
    P = Prop("chair")
    a0, a1 = Vector((0, 0.0, 0.20)), Vector((0, 0.85, -0.22))     # front foot to the top of the back
    b0, b1 = Vector((0, 0.0, -0.27)), Vector((0, 0.44, 0.22))     # rear foot to the seat's front
    s0, s1 = Vector((0, 0.445, 0.24)), Vector((0, 0.405, -0.17))  # the seat rail
    da, ds = (a1 - a0).normalized(), (s1 - s0).normalized()
    back_n = Vector((0, -da.z, da.y))
    seat_n = Vector((0, ds.z, -ds.y))
    if seat_n.y < 0:
        seat_n = -seat_n
    xa, xb, xs = 0.238, 0.213, 0.188
    for sx in (-1, 1):
        P.add(beam(a0 + X * sx * xa, a1 + X * sx * xa, 0.042, 0.022, up=X, bevel=0.004), "wood")
        P.add(beam(b0 + X * sx * xb, b1 + X * sx * xb, 0.042, 0.022, up=X, bevel=0.004), "wood")
        P.add(beam(s0 + X * sx * xs, s1 + X * sx * xs, 0.036, 0.022, up=X, bevel=0.004), "wood")
    for t in (0.80, 0.93):   # back slats
        p = a0 + (a1 - a0) * t + back_n * 0.027
        P.add(beam(p - X * 0.25, p + X * 0.25, 0.085, 0.014, up=back_n, bevel=0.004), "wood")
    for i in range(6):       # seat slats
        p = s0 + (s1 - s0) * (0.06 + 0.176 * i) + seat_n * 0.025
        P.add(beam(p - X * 0.21, p + X * 0.21, 0.06, 0.014, up=seat_n, bevel=0.004), "wood")
    # pins where the frames cross, and the stretchers low down
    ta = (0.20 + 0.27) / ((b1.z - b0.z) / (b1.y - b0.y) - (a1.z - a0.z) / (a1.y - a0.y))
    cross = a0 + (a1 - a0) * (ta / a1.y)
    seat_a = a0 + (a1 - a0) * (0.425 / 0.85)
    for p in (cross, b1 - (b1 - b0).normalized() * 0.02, Vector((0, 0.425, seat_a.z))):
        for sx in (-1, 1):
            P.add(cyl(p + X * sx * 0.170, p + X * sx * 0.256, 0.007, seg=6), "metal_dark")
            P.add(cyl(p + X * sx * 0.249, p + X * sx * 0.255, 0.014, seg=8), "metal_dark")
    for p in (a0 + (a1 - a0) * 0.13, b0 + (b1 - b0) * 0.25):
        P.add(cyl(p - X * 0.24, p + X * 0.24, 0.008, seg=6), "metal_dark")
    low = min(v.co.y for v in P.bm.verts)
    move(P.bm, (0, -low, 0))
    anchor("chair", "seat top y = 0.46 at the front, 0.43 at the back; back top y = 0.85")
    P.emit()


def crate(w, h, d):
    bm = nbm()
    t = 0.012
    for sx in (-1, 1):
        for sz in (-1, 1):
            join(bm, box((0.03, h, 0.03), (sx * (w / 2 - 0.027), h / 2, sz * (d / 2 - 0.027))))
        for k in range(3):
            y = 0.045 + k * (h - 0.09) / 2
            join(bm, box((w, 0.075, t), (0, y, sx * (d - t) / 2)))
            join(bm, box((t, 0.075, d - 2 * t), (sx * (w - t) / 2, y, 0)))
    for i in range(4):
        join(bm, box((w - 2 * t, t, 0.07), (0, 0.012 + t / 2, -d / 2 + 0.06 + i * (d - 0.12) / 3)))
    return bm


def clutter():
    P = Prop("clutter")
    # two crates, stacked a little askew
    P.add(place(crate(0.45, 0.28, 0.33), (-0.44, 0, -0.28), 4), "wood")
    P.add(place(crate(0.45, 0.28, 0.33), (-0.42, 0.28, -0.27), -11), "wood")

    # a watering can
    can = nbm()
    join(can, revolve([(0, 0), (0.112, 0), (0.118, 0.008), (0.108, 0.25), (0.112, 0.256), (0.108, 0.262),
                       (0.098, 0.258), (0.104, 0.02), (0, 0.02)], 16))
    spout = [(0.09, 0.07, 0), (0.17, 0.12, 0), (0.26, 0.21, 0), (0.33, 0.285, 0)]
    join(can, tube(spout, lambda t: 0.024 - 0.009 * t, sides=8))
    sd = (Vector(spout[-1]) - Vector(spout[-2])).normalized()
    join(can, revolve([(0.014, -0.005), (0.042, 0.04), (0.042, 0.046), (0, 0.052)], 10,
                      origin=Vector(spout[-1]), axis=sd))
    join(can, tube(catmull([(-0.10, 0.235, 0), (-0.17, 0.25, 0), (-0.215, 0.19, 0), (-0.20, 0.10, 0),
                            (-0.108, 0.05, 0)], per=3), 0.008, sides=5))
    join(can, tube(catmull([(-0.085, 0.258, 0), (-0.05, 0.33, 0), (0.05, 0.33, 0), (0.085, 0.258, 0)],
                           per=3), 0.008, sides=5))
    P.add(place(can, (0.18, 0, 0.24), 28), "metal")

    # a bucket, its bail lying against the side
    bx, bz = 0.52, -0.22
    P.add(revolve([(0, 0), (0.10, 0), (0.105, 0.008), (0.135, 0.265), (0.142, 0.268), (0.142, 0.278),
                   (0.130, 0.278), (0.097, 0.014), (0, 0.014)], 16, origin=(bx, 0, bz)), "metal")
    bail = []
    for i in range(13):
        f = math.pi * i / 12
        bail.append((bx + 0.146 * math.cos(f), 0.255 - 0.15 * math.sin(f) * 0.42, bz + 0.15 * math.sin(f) * 0.9))
    P.add(tube(bail, 0.005, sides=4), "metal_dark")

    # a coil of hose with a brass-less nozzle, and a trowel on the floor
    hx, hz = -0.30, 0.22
    P.add(coil((hx, 0.016, hz), 0.21, 3.5, 0.016, 0.031, per=18, sides=5, shrink=0.03), "rust")
    end = Vector((hx + 0.21, 0.016, hz))
    P.add(cyl(end + Vector((0, 0, 0.0)), end + Vector((0.01, 0.0, -0.09)), 0.016, 0.011, seg=6), "metal")
    trowel_m = Matrix.Translation((0.30, 0.0, -0.02)) @ rot_y(-38)
    P.add(xf(cyl((0, 0.017, 0), (0.12, 0.017, 0), 0.015, 0.017, seg=8), trowel_m), "wood")
    P.add(xf(tube([(0.12, 0.017, 0), (0.15, 0.017, 0), (0.175, 0.008, 0), (0.20, 0.005, 0)], 0.005, sides=5),
             trowel_m), "metal")
    blade = prism([(0.185, -0.022), (0.21, -0.04), (0.27, -0.037), (0.34, 0.0), (0.27, 0.037), (0.21, 0.04),
                   (0.185, 0.022)], 0.0, 0.004)
    P.add(xf(blade, trowel_m), "metal")
    P.emit()


# --------------------------------------------------------------------------

PROPS = {
    "roof_deck": roof_deck,
    "home_tower": home_tower,
    "tower_a": tower_a,
    "tower_b": tower_b,
    "tower_c": tower_c,
    "tower_d": tower_d,
    "bulkhead": bulkhead,
    "water_tower": water_tower,
    "ac_unit": ac_unit,
    "vent_stack": vent_stack,
    "antenna": antenna,
    "workbench": workbench,
    "terminal": terminal,
    "planter_long": planter_long,
    "planter_round": planter_round,
    "pot": pot,
    "neon_sun": neon_sun,
    "string_lights": string_lights,
    "skylight": skylight,
    "chair": chair,
    "clutter": clutter,
}


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for name in (argv or PROPS):
        PROPS[name]()
    total = sum(os.path.getsize(os.path.join(OUT, f)) for f in os.listdir(OUT) if f.endswith(".glb"))
    print(f"FOLDER {total} bytes of {FOLDER_MAX}")
    if total > FOLDER_MAX:
        FAILED.append(f"models/: {total} bytes, over {FOLDER_MAX}")
    if FAILED:
        for line in FAILED:
            print("FAILED " + line)
        sys.exit(1)


main()
