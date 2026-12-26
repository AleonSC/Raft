"""Builds the cargo adrift on the sea, bakes its textures and exports it for Unity.

    python Blender/build_cargo.py [--res 4096] [--preview out.png]

Writes BigCrate.fbx (the one the player sits on), Crate.fbx, LongCrate.fbx, Barrel.fbx, Pallet.fbx, Bale.fbx
and Plank.fbx, which all share the same textures.
Blender axes: Z = up.  Z = 0 is the waterline: every piece is modelled the way it floats.
"""
import math
import os
import random
import sys

import bpy
import bmesh                            # only importable once bpy is loaded
from mathutils import Matrix, Vector, noise

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit
from kit import CLOTH, IRON, OAK, PLANK, add_rope_loop, sweep

random.seed(23)

APART = 6.0                             # metres between the pieces while they are baked
BIG = Vector((1.35, 1.95, 1.0))
BIG_TOP = 0.36                          # height of the big crate's lid above the water; RaftSceneBuilder knows it too

pose = Matrix()                         # where the piece that is being built floats


def at(x, y, z):
    return pose @ Vector((x, y, z))


def way(v):
    return (pose.to_3x3() @ Vector(v)).normalized()


# --- Parts --------------------------------------------------------------------

def add_board(a, b, out, width, thick, kind=PLANK, weight=0.5, tone=None, broken=0.0):
    """A board from a to b, in the piece's own space. Its outer face looks along `out`."""
    rings, seed = 5, random.uniform(0, 100)
    along = (Vector(b) - Vector(a)).normalized()
    across = Vector(out).cross(along).normalized()
    w, t, c = width / 2, thick / 2, min(0.005, thick * 0.2)
    box = [(-w, -t), (-w, t - c), (-w + c, t), (0, t), (w - c, t), (w, t - c), (w, -t)]
    centers = [at(*Vector(a).lerp(Vector(b), i / (rings - 1))) for i in range(rings)]

    def profile(i, s):
        x, y = box[s]
        worn = 0.0035 * noise.noise((i * 1.4, seed, x * 11))
        if broken and i == rings - 1:                   # snapped off, in splinters
            x, y = x * 0.55 + 0.03 * noise.noise((seed, x * 40, 3)), y * 0.35
        return x + worn, y + (worn * 0.6 if y > 0 else 0)

    pith = random.uniform(-0.1, 0.1)
    sweep(centers, [(way(across), way(out))] * rings, profile, kind, lambda l, p, _: (l, p[0] - pith, p[1] + 0.07),
          [(0, 6, weight), (6, 7, weight * 0.25)], tone=random.uniform(0.2, 1.0) if tone is None else tone)


def add_nail(p, out):
    out = way(out)
    side = out.orthogonal().normalized()
    up = out.cross(side)
    rings = ((0.0, 1.0), (0.8, 0.7))
    sweep([at(*p) + out * (0.006 * h - 0.001) for h, _ in rings], [(side, up)] * 2,
          lambda i, s: (0.009 * rings[i][1] * math.cos(s / 6 * math.tau), 0.009 * rings[i][1] * math.sin(s / 6 * math.tau)),
          IRON, lambda l, p, _: (l, p[0], p[1]), [(0, 6, 0.4)], tone=0.0)


def add_dark(size):
    """What is seen through the gaps between the boards."""
    x, y, z = (d / 2 - 0.03 for d in size)
    ring = [(-x, -y), (x, -y), (x, y), (-x, y)]
    sweep([at(0, 0, -z), at(0, 0, z)], [(way((1, 0, 0)), way((0, 1, 0)))] * 2, lambda i, s: ring[s], IRON,
          lambda l, p, _: (l, p[0], p[1]), [(0, 4, 0.02)], cap_weight=0.02, tone=1.0)


def add_crate(size, rows, weight, tone, braces=(1, 1, 1, 1), missing=()):
    """Boards on a frame. `rows` is how many there are up each side; `missing` lists the ones that are not."""
    half = size / 2
    thick, frame, batten = 0.022, 0.022, 0.095
    add_dark(size - Vector((2, 2, 2)) * frame)
    axes = (Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1)))
    shade = lambda: min(1.0, max(0.0, tone + random.uniform(-0.25, 0.25)))

    def face(out_axis, sign, along_axis, across_axis, count, name, brace):
        out, along, across = axes[out_axis] * sign, axes[along_axis], axes[across_axis]
        reach, span = half[along_axis], half[across_axis]
        pitch = 2 * span / count
        inner = out * (half[out_axis] - frame - thick / 2)
        outer = out * (half[out_axis] - frame / 2)
        for k in range(count):
            if (name, k) in missing:
                continue
            mid = inner + across * ((k + 0.5) * pitch - span)
            end = along * (reach - frame)
            add_board(mid - end, mid + end, out, pitch - random.uniform(0.006, 0.014), thick, OAK, weight, shade())
        # The frame outside: two battens across the boards, two along them, and a brace from corner to corner.
        for side in (-1, 1):
            mid = outer + along * side * (reach - batten / 2)
            add_board(mid - across * span, mid + across * span, out, batten, frame, PLANK, weight, shade())
            for k in range(count):
                if (name, k) not in missing and name != "bottom":
                    spot = mid + across * ((k + 0.5) * pitch - span) + out * frame / 2
                    add_nail(spot + along * random.uniform(-0.02, 0.02), out)
            mid = outer + across * side * (span - batten / 2)
            end = along * (reach - batten - 0.002)
            add_board(mid - end, mid + end, out, batten, frame, PLANK, weight, shade())
        if brace:
            a = along * (reach - batten * 1.25) * brace + across * (span - batten * 1.45)
            add_board(outer - a, outer + a, out, batten * 0.9, frame * 0.9, PLANK, weight, shade())

    face(0, 1, 1, 2, rows, "+x", braces[0])
    face(0, -1, 1, 2, rows, "-x", braces[1])
    face(1, 1, 0, 2, rows, "+y", braces[2])
    face(1, -1, 0, 2, rows, "-y", braces[3])
    lid = max(4, round(size.y / size.z * rows))
    face(2, 1, 0, 1, lid, "top", 0)
    face(2, -1, 0, 1, max(3, lid // 2), "bottom", 0)


def add_lashing(size, y, radius=0.014):
    """Rope pulled tight around a crate."""
    a, z, bend = size.x / 2 + radius * 0.8, size.z / 2 + radius * 0.8, 0.02
    corners = [(a - bend, z - bend, 90), (a - bend, -z + bend, 0), (-a + bend, -z + bend, -90), (-a + bend, z - bend, -180)]
    path = []
    for x, h, start in corners:
        for step in (0, 30, 60, 90):
            angle = math.radians(start - step)
            path.append(Vector((x + bend * math.cos(angle), 0, h + bend * math.sin(angle))))
    points = []
    for p, q in zip(path, path[1:] + path[:1]):         # close together, or the rope flares out at the corners
        count = max(1, round((q - p).length / 0.02))
        points += [p.lerp(q, k / count) for k in range(count)]
    slack = random.uniform(0, 100)
    add_rope_loop([at(p.x, y + 0.016 * noise.noise((p.x * 1.5, p.z * 1.5, slack)), p.z) for p in points], radius, 150, 6)


def add_barrel(length, belly, waist):
    staves, rings = 17, 13

    def radius(f):
        return waist + (belly - waist) * (1 - (2 * f - 1) ** 2)

    for k in range(staves):
        a0, a1 = k / staves * math.tau + 0.006, (k + 1) / staves * math.tau - 0.006
        seed = random.uniform(0, 100)

        def profile(i, s):
            r = radius(i / (rings - 1)) + 0.002 * noise.noise((i * 0.7, seed, s))
            a = (a0, (a0 + a1) / 2, a1, a1, a0)[s]
            r = r if s < 3 else r - 0.024
            return r * math.cos(a), r * math.sin(a)

        pith = random.uniform(-0.05, 0.05)
        sweep([at(0, (i / (rings - 1) - 0.5) * length, 0) for i in range(rings)],
              [(way((1, 0, 0)), way((0, 0, 1)))] * rings, profile, OAK, lambda l, p, _: (l, p[0] - pith, p[1]),
              [(0, 2, 0.5), (2, 5, 0.12)], cap_weight=0.4, tone=random.uniform(0.1, 0.8))
    for f in (0.045, 0.20, 0.80, 0.955):                # iron hoops
        r, around = radius(f) + 0.001, 34
        centers, frames = [], []
        for k in range(around):
            a = k / around * math.tau
            centers.append(at(r * math.cos(a), (f - 0.5) * length, r * math.sin(a)))
            frames.append((way((0, 1, 0)), way((math.cos(a), 0, math.sin(a)))))
        flat = [(-0.022, -0.004), (-0.022, 0.003), (0.022, 0.003), (0.022, -0.004)]
        sweep(centers, frames, lambda i, s: flat[s], IRON, lambda l, p, _: (l, p[0], p[1]), [(0, 4, 0.5)],
              caps=False, closed=True, tone=0.0)
    disc = [(math.cos(k / 28 * math.tau), math.sin(k / 28 * math.tau)) for k in range(28)]
    r = waist - 0.012
    ends = length / 2 - 0.045
    sweep([at(0, -ends, 0), at(0, ends, 0)], [(way((1, 0, 0)), way((0, 0, 1)))] * 2,
          lambda i, s: (disc[s][0] * r, disc[s][1] * r), OAK, lambda l, p, _: (p[0], p[1], l), [(0, 28, 0.02)],
          cap_weight=0.5, tone=0.5)


def add_pallet(width, length):
    for x in (-1, 0, 1):
        x *= width / 2 - 0.05
        add_board((x, -length / 2, 0), (x, length / 2, 0), (0, 0, 1), 0.085, 0.085, weight=0.4)
    for count, z, up in ((7, 0.054, 1), (4, -0.054, -1)):
        for k in range(count):
            y = (k / (count - 1) - 0.5) * (length - 0.11)
            snapped = up > 0 and k == 4
            add_board((-width / 2, y, z), (width * (0.12 if snapped else 0.5), y, z), (0, 0, up), 0.105, 0.022,
                      weight=0.5, broken=float(snapped))
            if up > 0:
                for x in (-1, 0) if snapped else (-1, 0, 1):
                    for d in (-0.025, 0.025):
                        add_nail((x * (width / 2 - 0.05) + d, y + d * 0.6, z + 0.011), (0, 0, 1))


def add_bale(size):
    """Something soft, sewn up in sailcloth and tied."""
    rings, segs, seed = 18, 40, random.uniform(0, 100)
    centers = [at(0, (i / (rings - 1) - 0.5) * size.y, 0) for i in range(rings)]

    def profile(i, s):
        f = abs(2 * i / (rings - 1) - 1)
        girth = (1 - f ** 5) ** 0.3 * 0.86 + 0.14
        for tie in (0.27, 0.73):                        # the ropes cut in
            girth *= 1 - 0.07 * math.exp(-(((i / (rings - 1) - tie) / 0.035) ** 2))
        a = -s / segs * math.tau
        c, z = math.cos(a), math.sin(a)
        corner = (abs(c) ** 4 + abs(z) ** 4) ** -0.25
        r = corner * girth * (1 + 0.06 * noise.noise((c * 1.7 + seed, z * 1.7, i * 0.35)))
        return c * r * size.x / 2, z * r * size.z / 2

    sweep(centers, [(way((1, 0, 0)), way((0, 0, 1)))] * rings, profile, CLOTH, lambda l, p, t: (l * 1.3, t * 2.2, 0.0),
          [(0, segs, 0.45)], cap_weight=0.45)
    for tie in (0.27, 0.73):
        ring = []
        for k in range(16):
            a = k / 16 * math.tau
            c, z = math.cos(a), math.sin(a)
            corner = (abs(c) ** 4 + abs(z) ** 4) ** -0.25 * 0.985
            ring.append(at(c * corner * size.x / 2, (tie - 0.5) * size.y, z * corner * size.z / 2))
        add_rope_loop(ring, 0.012, 60, 6)


# --- Pieces -------------------------------------------------------------------

def floating(tilt_x, tilt_y, z):
    return Matrix.Translation((0, 0, z)) @ Matrix.Rotation(math.radians(tilt_x), 4, "X") @ Matrix.Rotation(math.radians(tilt_y), 4, "Y")


def build_big_crate():
    add_crate(BIG, 5, 1.0, 0.75, braces=(1, -1, 0, 0), missing=(("top", 7),))
    for y in (-0.55, 0.62):
        add_lashing(BIG, y, 0.016)


def build_crate():
    size = Vector((0.92, 0.92, 0.88))
    add_crate(size, 5, 0.5, 0.5, braces=(1, 1, -1, 1))


def build_long_crate():
    size = Vector((0.62, 1.55, 0.52))
    add_crate(size, 3, 0.5, 0.3, braces=(0, 0, 0, 0), missing=(("top", 2),))
    add_lashing(size, 0.42, 0.012)


PIECES = [
    ("BigCrate", floating(0, 0, BIG_TOP - BIG.z / 2), build_big_crate),
    ("Crate", floating(9, -7, -0.06), build_crate),
    ("LongCrate", floating(3, 6, 0.0), build_long_crate),
    ("Barrel", floating(3, 0, -0.04), lambda: add_barrel(0.92, 0.335, 0.27)),
    ("Pallet", floating(1, -2, 0.0), lambda: add_pallet(1.0, 1.2)),
    ("Bale", floating(-5, 8, -0.05), lambda: add_bale(Vector((0.72, 1.08, 0.60)))),
    ("Plank", floating(0, 3, 0.005), lambda: add_board((0, -0.95, 0), (0, 0.95, 0), (0, 0, 1), 0.21, 0.035, weight=0.5, broken=1.0)),
]


def split(ob):
    """One model for each piece, with its origin on the water in the middle of it."""
    parts = []
    for index, (name, _, _) in enumerate(PIECES):
        part = ob.copy()
        part.data = ob.data.copy()
        part.name = part.data.name = name
        bpy.context.collection.objects.link(part)
        bm = bmesh.new()
        bm.from_mesh(part.data)
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if round(v.co.x / APART) != index], context="VERTS")
        bmesh.ops.translate(bm, verts=bm.verts, vec=(-index * APART, 0, 0))
        bm.to_mesh(part.data)
        bm.free()
        part.location = (index * 2.2, 0, 0)
        parts.append(part)
        print(f"{name}: {len(part.data.polygons)} triangles, {tuple(round(d, 2) for d in part.dimensions)}")
    bpy.data.objects.remove(ob)
    return parts


args = kit.parse_args()
bpy.ops.wm.read_factory_settings(use_empty=True)
for index, (_, how, build) in enumerate(PIECES):
    pose = Matrix.Translation((index * APART, 0, 0)) @ how
    build()
cargo = kit.make_object("Cargo")
print(f"triangles = {len(cargo.data.polygons)}", flush=True)
if not args.geometry_only:
    kit.finish(cargo, "Cargo", args, with_metal=True)
parts = split(cargo)
folder = kit.art_folder("Cargo")
for part in parts:
    spot, part.location = part.location.copy(), (0, 0, 0)
    kit.export_fbx(part, os.path.join(folder, part.name + ".fbx"))
    part.location = spot
if not args.geometry_only:
    kit.save_blend("cargo.blend")
if args.preview:
    kit.render_previews(args.preview, (
        ("all", (5.4, -9.5, 4.6), (6.2, 0, 0), 30),
        ("seat", (0.0, 0.75, 1.25), (0.0, -0.75, 0.3), 24)))
