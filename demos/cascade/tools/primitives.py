"""Write Cascade's two models that no bounds shape can draw.

    python demos/cascade/tools/primitives.py

A box, sphere, capsule or cylinder is drawn by its entity's `bounds.shape`
(Flint#1771). What's left is drawn from here, each centred on its origin:

    cascade_torus     a ring 1 m across, tube 0.12 m (the gate)
    cascade_bowl      a dish 2 m across, 0.42 m deep: the shapes' bowl, a
                      static mesh collider of its own triangles

One white material, which a scene's `material.color` tints. Every vertex is
computed, so the files are the same bytes every run.
"""

import json
import math
import os
import struct

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "models")


def glb(path, positions, normals, indices, name):
    """A one-mesh, one-material GLB."""
    pos = b"".join(struct.pack("<3f", *p) for p in positions)
    nor = b"".join(struct.pack("<3f", *n) for n in normals)
    idx = b"".join(struct.pack("<I", i) for i in indices)
    blob = pos + nor + idx
    lo = [min(p[i] for p in positions) for i in range(3)]
    hi = [max(p[i] for p in positions) for i in range(3)]
    doc = {
        "asset": {"version": "2.0", "generator": "cascade primitives.py"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"mesh": 0, "name": name}],
        "meshes": [{"name": name, "primitives": [{
            "attributes": {"POSITION": 0, "NORMAL": 1}, "indices": 2, "material": 0}]}],
        "materials": [{"name": "body", "pbrMetallicRoughness": {
            "baseColorFactor": [1, 1, 1, 1], "metallicFactor": 0.0, "roughnessFactor": 0.5}}],
        "buffers": [{"byteLength": len(blob)}],
        "bufferViews": [
            {"buffer": 0, "byteOffset": 0, "byteLength": len(pos), "target": 34962},
            {"buffer": 0, "byteOffset": len(pos), "byteLength": len(nor), "target": 34962},
            {"buffer": 0, "byteOffset": len(pos) + len(nor), "byteLength": len(idx), "target": 34963},
        ],
        "accessors": [
            {"bufferView": 0, "componentType": 5126, "count": len(positions), "type": "VEC3", "min": lo, "max": hi},
            {"bufferView": 1, "componentType": 5126, "count": len(normals), "type": "VEC3"},
            {"bufferView": 2, "componentType": 5125, "count": len(indices), "type": "SCALAR"},
        ],
    }
    js = json.dumps(doc, separators=(",", ":")).encode()
    js += b" " * ((4 - len(js) % 4) % 4)
    blob += b"\0" * ((4 - len(blob) % 4) % 4)
    out = struct.pack("<III", 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(blob))
    out += struct.pack("<II", len(js), 0x4E4F534A) + js
    out += struct.pack("<II", len(blob), 0x004E4942) + blob
    with open(path, "wb") as f:
        f.write(out)
    print(f"{os.path.relpath(path)}: {len(positions)} vertices, {len(indices) // 3} triangles")


def r6(v):
    return tuple(round(x, 6) for x in v)


def lathe(rings, sides):
    """A surface of revolution about +y from (radius, y, nr, ny) rings, the
    normal given in the (r, y) plane. Returns positions, normals, indices."""
    P, N, I = [], [], []
    for (r, y, nr, ny) in rings:
        for s in range(sides + 1):
            a = 2 * math.pi * s / sides
            c, sn = math.cos(a), math.sin(a)
            P.append(r6((r * c, y, r * sn)))
            N.append(r6((nr * c, ny, nr * sn)))
    w = sides + 1
    for k in range(len(rings) - 1):
        for s in range(sides):
            a, b = k * w + s, k * w + s + 1
            c, d = a + w, b + w
            for tri in ((a, c, b), (b, c, d)):
                # a ring of radius 0 (a pole) makes zero-area triangles; a
                # mesh collider built from them let a ball through the bowl's
                # bottom (Flint passes no DELETE_DEGENERATE_TRIANGLES)
                if len({P[i] for i in tri}) == 3:
                    I += list(tri)
    return P, N, I


def merge(*parts):
    P, N, I = [], [], []
    for (p, n, i) in parts:
        base = len(P)
        P += p
        N += n
        I += [base + j for j in i]
    return P, N, I


def torus(major=0.5, minor=0.06, sides=48, tube=16):
    """A ring lying in the xz plane."""
    P, N, I = [], [], []
    for i in range(sides + 1):
        u = 2 * math.pi * i / sides
        cu, su = math.cos(u), math.sin(u)
        for j in range(tube + 1):
            v = 2 * math.pi * j / tube
            cv, sv = math.cos(v), math.sin(v)
            P.append(r6(((major + minor * cv) * cu, minor * sv, (major + minor * cv) * su)))
            N.append(r6((cv * cu, sv, cv * su)))
    w = tube + 1
    for i in range(sides):
        for j in range(tube):
            a, b = i * w + j, i * w + j + 1
            c, d = a + w, b + w
            I += [a, b, c, b, d, c]
    return P, N, I


def bowl(radius=1.0, depth=0.42, wall=0.05, rings=14, sides=40):
    """A dish: an inner and an outer surface of y = depth * (r / radius)^2,
    joined by a rim, its lowest point at the origin. A static `mesh` collider
    of its own triangles: what the shapes land in."""
    def profile(off):
        out = []
        for k in range(rings + 1):
            r = radius * k / rings
            y = depth * (r / radius) ** 2 - off
            dy = 2 * depth * r / radius ** 2          # slope dy/dr
            n = math.hypot(dy, 1.0)
            out.append((r, y, -dy / n, 1.0 / n))       # the inner normal, up and in
        return out
    # lathe() winds faces outward-and-down for rings listed outward, so the
    # inner surface is listed rim first and the outer from the pole
    inner = profile(0.0)
    inner.reverse()
    outer = [(r, y, -nr, -ny) for (r, y, nr, ny) in profile(wall)]
    rim = [(radius, depth - wall, 1.0, 0.0), (radius, depth, 1.0, 0.0)]
    return merge(lathe(inner, sides), lathe(rim, sides), lathe(outer, sides))


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for name, mesh in (("cascade_torus", torus()), ("cascade_bowl", bowl())):
        glb(os.path.join(OUT, name + ".glb"), *mesh, name)
