"""Builds the treasure chest and the sand drifted against it, bakes textures and exports for Unity.

    python Blender/build_chest.py [--res 2048] [--preview out.png]

Writes Chest.fbx (with its treasure), ChestLid.fbx (same textures, origin at the hinge) and
ChestSand.fbx, which is cut to fit the beach at the cross and wears the island's own textures.

Everything here is laid out in Unity's axes, x = right, y = up, z = back, and turned into
Blender's by U().  The origin is the middle of the chest's floor; its front faces -z.
"""
import math
import os
import random
import sys

import bpy
import bmesh                            # only importable once bpy is loaded
import numpy as np
from mathutils import Matrix, Vector, noise

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import island_shape as shape
import kit
from kit import GEM, GOLD, IRON, OAK, M, sweep

random.seed(11)

WIDTH, DEPTH, HEIGHT, LID = 0.88, 0.56, 0.36, 0.20
WALL = 0.026
STRAPS = (-0.27, 0.27)
# Baked apart, so that the open chest is not baked with the darkness of a closed one.
BASE_AT, LID_AT = Vector((0, 0, 2)), Vector((0, 0, 5))
# How it lies in the sand. RaftSceneBuilder places it the same way.
PITCH, YAW, ROLL, SUNK = -7.0, 28.0, 4.0, 0.13

at = BASE_AT


def U(x, y, z):
    return Vector((-x, -z, y)) + at


def way(x, y, z):
    return Vector((-x, -z, y))


def in_metres(l, p, _):
    return l, p[0], p[1]


# --- Parts --------------------------------------------------------------------

def add_plank(a, b, out, width, thick, weight=1.0, tone=None):
    """A board from a to b; its outer face looks along `out`."""
    rings, seed = 7, random.uniform(0, 100)
    along = (b - a).normalized()
    across = out.cross(along).normalized()
    w, t, c = width / 2 - 0.0012, thick / 2, 0.004
    box = [(-w, -t), (-w, t - c), (-w + c, t), (0, t), (w - c, t), (w, t - c), (w, -t)]
    centers = [a.lerp(b, i / (rings - 1)) for i in range(rings)]

    def profile(i, s):
        worn = 0.0022 * noise.noise((i * 0.8, seed, box[s][0] * 14))
        return box[s][0] + worn, box[s][1] + (worn if box[s][1] > 0 else 0)

    pith = random.uniform(-0.08, 0.08)
    sweep(centers, [(across, out)] * rings, profile, OAK, lambda l, p, _: (l, p[0] - pith, p[1] + 0.07),
          [(0, 6, weight), (6, 7, weight * 0.7)], tone=random.uniform(0.0, 0.5) if tone is None else tone)


def add_strap(points, normals, side, width=0.046, thick=0.005, kind=IRON, tone=0.0):
    """An iron band lying on the wood along the points."""
    w = width / 2
    box = [(-w, -0.002), (-w, thick - 0.0015), (-w + 0.002, thick), (w - 0.002, thick), (w, thick - 0.0015), (w, -0.002)]
    sweep(points, [(side, n) for n in normals], lambda i, s: box[s], kind, in_metres, [(0, 6, 1.0)], tone=tone)


def add_rivet(p, out, radius=0.0085):
    side = out.orthogonal().normalized()
    up = out.cross(side)
    rings = ((0.0, 1.0), (0.45, 0.86), (0.72, 0.40))
    sweep([p + out * (radius * h - 0.001) for h, _ in rings], [(side, up)] * 3,
          lambda i, s: (radius * rings[i][1] * math.cos(s / 7 * math.tau), radius * rings[i][1] * math.sin(s / 7 * math.tau)),
          IRON, in_metres, [(0, 7, 1.0)], tone=0.0)


def add_base():
    x, z, h = WIDTH / 2, DEPTH / 2, HEIGHT / 3
    for row in range(3):
        y = (row + 0.5) * h
        for face in (-1, 1):
            mid = face * (z - WALL / 2)
            add_plank(U(-x, y, mid), U(x, y, mid), way(0, 0, face), h, WALL)
            mid = face * (x - WALL / 2)
            add_plank(U(mid, y, -z + WALL), U(mid, y, z - WALL), way(face, 0, 0), h, WALL)
    add_plank(U(-x + WALL, 0.012, 0), U(x - WALL, 0.012, 0), way(0, 1, 0), DEPTH - 2 * WALL, 0.022, 0.4)

    for face in (-1, 1):
        for along in (*STRAPS, -x + 0.023, x - 0.023):
            add_strap([U(along, y, face * z) for y in (0.0, HEIGHT / 2, HEIGHT - 0.002)], [way(0, 0, face)] * 3, way(1, 0, 0))
            for y in (0.06, 0.18, 0.31):
                add_rivet(U(along, y, face * (z + 0.005)), way(0, 0, face))
        for along in (-z + 0.021, z - 0.021):               # the corner straps fold round onto the sides
            add_strap([U(face * x, y, along) for y in (0.0, HEIGHT / 2, HEIGHT - 0.002)], [way(face, 0, 0)] * 3, way(0, 0, 1))
            for y in (0.06, 0.18, 0.31):
                add_rivet(U(face * (x + 0.005), y, along), way(face, 0, 0))

        # Rope handle through an iron staple.
        add_strap([U(face * (x + 0.002), 0.268, k) for k in (-0.05, 0, 0.05)], [way(face, 0, 0)] * 3, way(0, 1, 0), 0.05, 0.007)
        kit.add_rope_loop([U(face * (x + 0.020 + 0.012 * math.cos(a)), 0.215 - 0.062 * math.cos(a), 0.088 * math.sin(a))
                           for a in [k * math.tau / 12 for k in range(12)]], 0.011, 40, 7)
        for k in (-0.042, 0.042):
            add_rivet(U(face * (x + 0.009), 0.268, k), way(face, 0, 0))

    # Lock plate and keyhole.
    add_strap([U(0, y, -z) for y in (0.205, 0.27, 0.335)], [way(0, 0, -1)] * 3, way(1, 0, 0), 0.105, 0.007)
    for px in (-0.041, 0.041):
        for y in (0.217, 0.323):
            add_rivet(U(px, y, -z - 0.007), way(0, 0, -1), 0.0065)
    disc = [(math.cos(k / 12 * math.tau) * 0.0085, math.sin(k / 12 * math.tau) * 0.0085) for k in range(12)]
    front = -z - 0.0072
    sweep([U(0, 0.262, front), U(0, 0.262, front - 0.0006)], [(way(1, 0, 0), way(0, 1, 0))] * 2, lambda i, s: disc[s], IRON,
          in_metres, [(0, 12, 0.5)], tone=1.0)
    slot = [(-0.003, 0.0), (0.003, 0.0), (0.0055, -0.030), (-0.0055, -0.030)]
    sweep([U(0, 0.262, front), U(0, 0.262, front - 0.0006)], [(way(1, 0, 0), way(0, 1, 0))] * 2, lambda i, s: slot[s], IRON,
          in_metres, [(0, 4, 0.5)], tone=1.0)

    # Hinge: a rod along the whole edge, which also closes the gap behind the open lid.
    for x0, x1, r in ((-x + 0.004, x - 0.004, 0.008), *((k - 0.036, k + 0.036, 0.012) for k in STRAPS)):
        ring = [(math.cos(k / 8 * math.tau) * r, math.sin(k / 8 * math.tau) * r) for k in range(8)]
        sweep([U(x0, HEIGHT, z + 0.003), U(x1, HEIGHT, z + 0.003)], [(way(0, 1, 0), way(0, 0, 1))] * 2,
              lambda i, s: ring[s], IRON, in_metres, [(0, 8, 1.0)], tone=0.0)


def arch(a, inset=0.0):
    """Point on the lid's curve and its outward direction; a runs from the front (0) to the hinge (pi)."""
    z, y = -math.cos(a) * DEPTH / 2, math.sin(a) * LID
    n = Vector((-math.cos(a) / (DEPTH / 2), math.sin(a) / LID)).normalized()
    return z - n.x * inset, y - n.y * inset, n


def add_lid():
    """Laid out with the hinge at the origin and the front edge towards -z."""
    x, back = WIDTH / 2, -DEPTH / 2                         # shifts the arch so that it ends at the hinge

    def on(px, a, lift=0.0):
        z, y, n = arch(a, -lift)
        return U(px, y, z + back), way(0, n.y, n.x)

    staves = 8
    for k in range(staves):
        a0, a1 = math.pi * k / staves + 0.004, math.pi * (k + 1) / staves - 0.004
        outer, inner = (arch(a0), arch(a1)), (arch(a0, WALL), arch(a1, WALL))
        mid_z, mid_y = (outer[0][0] + outer[1][0]) / 2, (outer[0][1] + outer[1][1]) / 2
        corners = [(p[0] - mid_z, max(p[1], 0) - mid_y) for p in (outer[0], outer[1], inner[1], inner[0])]
        seed, rings = random.uniform(0, 100), 7

        def profile(i, s):
            worn = 0.0016 * noise.noise((i * 0.8, seed, s)) if s < 2 else 0
            return corners[s][0], corners[s][1] + worn

        pith = random.uniform(-0.08, 0.08)
        sweep([U(-x + WIDTH * i / (rings - 1), mid_y, mid_z + back) for i in range(rings)],
              [(way(0, 0, 1), way(0, 1, 0))] * rings, profile, OAK,
              lambda l, p, _: (l, p[0] - pith, p[1] + 0.07), [(0, 1, 1.0), (1, 4, 0.7)], tone=random.uniform(0.0, 0.5))
    outline = [arch(math.pi * k / 16, WALL * 0.8)[:2] for k in range(17)]
    for face in (-1, 1):
        sweep([U(face * (x - 0.004), 0, back), U(face * (x - WALL), 0, back)], [(way(0, 0, 1), way(0, 1, 0))] * 2,
              lambda i, s: (outline[s][0], max(outline[s][1], 0)), OAK,
              lambda l, p, _: (p[0], p[1], l + 0.05), [(0, 17, 0.6)], cap_weight=1.0, tone=0.3)

    for px in (*STRAPS, -x + 0.023, x - 0.023):
        path = [on(px, math.pi * k / 18) for k in range(19)]
        add_strap([p for p, _ in path], [n for _, n in path], way(1, 0, 0))
        for k in (1.2, 5, 9, 13, 16.8):
            p, n = on(px, math.pi * k / 18, 0.005)
            add_rivet(p, n)
    hasp = [on(0, math.pi * k / 18, 0.001) for k in (4, 3, 2, 1, 0)]
    drop = [(U(0, y, back - DEPTH / 2 - 0.009), way(0, 0, -1)) for y in (-0.03, -0.062)]
    path = hasp + drop
    add_strap([p for p, _ in path], [n for _, n in path], way(1, 0, 0), 0.042, 0.006)
    for p, n in (on(0, math.pi * 3.3 / 18, 0.007), (U(0, -0.050, back - DEPTH / 2 - 0.015), way(0, 0, -1))):
        add_rivet(p, n)


# --- Treasure -----------------------------------------------------------------

INSIDE_X, INSIDE_Z = WIDTH / 2 - WALL, DEPTH / 2 - WALL


def heap(x, z):
    """Height of the gold: up to the rim in the middle of each side, higher in the middle."""
    dome = max(0.0, 1 - (x / INSIDE_X) ** 2) ** 0.7 * max(0.0, 1 - (z / INSIDE_Z) ** 2) ** 0.7
    return 0.285 + 0.135 * dome + 0.016 * noise.noise((x * 7, z * 7, 3)) + 0.012 * noise.noise((x * 17, z * 17, 8))


def heap_normal(x, z):
    e = 0.01
    return way(heap(x - e, z) - heap(x + e, z), 2 * e, heap(x, z - e) - heap(x, z + e)).normalized()


def add_coin(p, up, radius):
    side = up.orthogonal().normalized()
    side = (side * math.cos(turn := random.uniform(0, math.tau)) + up.cross(side) * math.sin(turn)).normalized()
    fwd = up.cross(side)
    n = 11
    sweep([p, p + up * radius * 0.19], [(side, fwd)] * 2,
          lambda i, s: (radius * math.cos(s / n * math.tau), radius * math.sin(s / n * math.tau)), GOLD,
          lambda l, q, _: (q[0] / radius, q[1] / radius, 0.0), [(0, n, 1.0)], cap_weight=1.6, tone=random.uniform(0, 0.25))


def add_treasure():
    # What shows between the coins: a solid, darker heap.
    nx, nz = 22, 14
    rows = [[(INSIDE_X * (2 * i / nx - 1), INSIDE_Z * (2 * j / nz - 1)) for i in range(nx + 1)] for j in range(nz + 1)]
    first = len(M.verts)
    for lift in (True, False):
        for row in rows:
            for x, z in row:
                M.verts.append(tuple(U(x, heap(x, z) - 0.004 if lift else 0.03, z)))
    index = lambda i, j, low: first + low * (nx + 1) * (nz + 1) + j * (nx + 1) + i
    info = (0.5, 1.0, GOLD)

    def quad(keys, uv, weight):
        M.face([index(*k) for k in keys], [(a * weight, b * weight) for a, b in uv], [(9.0, 9.0, 0.0)] * 4, info)

    for j in range(nz):
        for i in range(nx):
            ring = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
            for low, weight in ((0, 0.7), (1, 0.05)):
                quad([(a, b, low) for a, b in ring], [rows[b][a] for a, b in ring], weight)
    rim = [(i, 0) for i in range(nx)] + [(nx, j) for j in range(nz)]
    rim += [(i, nz) for i in range(nx, 0, -1)] + [(0, j) for j in range(nz, 0, -1)]
    for k, (a, b) in enumerate(zip(rim, rim[1:] + rim[:1])):
        quad([(*a, 0), (*b, 0), (*b, 1), (*a, 1)], [(k * 0.04, 0.3), (k * 0.04 + 0.04, 0.3), (k * 0.04 + 0.04, 0), (k * 0.04, 0)], 0.1)

    # Coins, as evenly spread as chance allows, lying every way on the slope of the heap.
    spots, step = [], 0.0205
    for _ in range(12000):
        x, z = random.uniform(-1, 1) * (INSIDE_X - 0.016), random.uniform(-1, 1) * (INSIDE_Z - 0.016)
        if all((x - a) ** 2 + (z - b) ** 2 > step * step for a, b in spots):
            spots.append((x, z))
    for x, z in spots:
        up = heap_normal(x, z)
        tip = Vector((random.gauss(0, 1), random.gauss(0, 1), 0)) * 0.24
        add_coin(U(x, heap(x, z) + random.uniform(-0.004, 0.007), z), (up + tip).normalized(), random.choice((0.0175, 0.0185, 0.021)))
    print("coins", len(spots))

    add_goblet(U(-0.20, heap(-0.20, -0.02) - 0.022, -0.02), way(0.62, 0.50, -0.45).normalized())
    for x, z, size, tone in ((0.10, -0.13, 0.024, 0.1), (0.21, -0.04, 0.021, 0.4), (-0.03, -0.17, 0.019, 0.6), (0.04, 0.03, 0.026, 0.6),
                             (0.30, -0.15, 0.018, 0.1), (-0.32, -0.15, 0.020, 0.4), (0.27, 0.10, 0.023, 0.1), (-0.09, 0.12, 0.020, 0.4),
                             (-0.14, -0.19, 0.015, 0.1), (0.17, -0.19, 0.016, 0.4)):
        lean = Vector((random.uniform(-1, 1), random.uniform(-1, 1), 0)) * 0.45
        add_gem(U(x, heap(x, z) + 0.004, z), (heap_normal(x, z) + lean).normalized(), size, tone)
    for k in range(34):                                     # a string of pearls
        a = k / 33
        x, z = 0.36 - 0.30 * a, 0.02 + 0.075 * math.sin(a * 6.5) - 0.09 * a
        add_pearl(U(x, heap(x, z) + 0.0085, z), 0.0062)


def add_goblet(foot, up):
    side = up.orthogonal().normalized()
    fwd = up.cross(side)
    # (height, radius): up the outside, over the lip and down into the cup
    line = [(0.0, 0.030), (0.004, 0.031), (0.010, 0.012), (0.030, 0.0065), (0.042, 0.011), (0.050, 0.0065), (0.060, 0.012),
            (0.072, 0.027), (0.095, 0.034), (0.128, 0.036), (0.130, 0.0345), (0.127, 0.033), (0.096, 0.031), (0.076, 0.022), (0.071, 0.002)]
    n = 18
    sweep([foot + up * h for h, _ in line], [(side, fwd)] * len(line),
          lambda i, s: (line[i][1] * math.cos(s / n * math.tau), line[i][1] * math.sin(s / n * math.tau)), GOLD,
          lambda l, p, turn: (0.60 if 0.092 < l < 0.150 else 1.5, 0.60 * math.sin(turn * math.tau * 9), 0.0), [(0, n, 1.3)], tone=0.0)


gem_verts = set()


def add_gem(p, up, size, tone):
    side = up.orthogonal().normalized()
    fwd = up.cross(side)
    first, n = len(M.verts), 6
    # Flat top, girdle, point. Every facet gets its own brightness, as light inside a cut stone would.
    for height, radius, twist in ((0.42, 0.58, 0.0), (0.12, 1.0, 0.5), (-0.75, 0.02, 0.5)):
        for s in range(n):
            a = (s + twist) / n * math.tau
            M.verts.append(tuple(p + (side * math.cos(a) + fwd * math.sin(a)) * radius * size + up * height * size))
    gem_verts.update(range(first, len(M.verts)))
    v = lambda ring, s: first + ring * n + s % n

    def facet(idx, light):
        a = random.uniform(0, 1)
        uv = [(math.cos(a + k * math.tau / len(idx)) * size, math.sin(a + k * math.tau / len(idx)) * size) for k in range(len(idx))]
        M.face(idx, uv, [(light, 0.0, 0.0)] * len(idx), (0.5, tone, GEM))

    facet([v(0, s) for s in range(n)], 1.15)
    for s in range(n):
        facet([v(0, s), v(1, s), v(0, s + 1)], random.uniform(0.35, 1.7))
        facet([v(1, s), v(1, s + 1), v(0, s + 1)], random.uniform(0.35, 1.7))
        facet([v(1, s), v(2, s), v(2, s + 1), v(1, s + 1)], random.uniform(0.3, 1.0))


def add_pearl(p, radius):
    n, levels = 8, 5
    ups = [math.sin(math.pi * (k / levels - 0.5) * 0.96) for k in range(levels + 1)]
    sweep([p + Vector((0, 0, radius * h)) for h in ups], [(Vector((1, 0, 0)), Vector((0, 1, 0)))] * (levels + 1),
          lambda i, s: (radius * math.sqrt(1 - ups[i] ** 2) * math.cos(s / n * math.tau),
                        radius * math.sqrt(1 - ups[i] ** 2) * math.sin(s / n * math.tau)),
          GEM, lambda l, q, _: (1.0, 0.0, 0.0), [(0, n, 0.8)], tone=0.9)


# --- Sand ---------------------------------------------------------------------

def beach(x, z):
    """Height of the island's 1 m terrain grid, relative to the cross."""
    u, v = shape.LANDING[0] + x, shape.LANDING[1] + z
    i, j = np.floor(u), np.floor(v)
    corner = lambda di, dj: shape.height(np.float32(i + di), np.float32(j + dj))
    fu, fv = u - i, v - j
    near, far = corner(0, 0) * (1 - fu) + corner(1, 0) * fu, corner(0, 1) * (1 - fu) + corner(1, 1) * fu
    return near * (1 - fv) + far * fv - shape.height(np.float32([shape.LANDING[0]]), np.float32([shape.LANDING[1]]))[0]


def build_sand():
    """Drift piled against the chest, in island axes around the cross, matching the terrain's texture."""
    spokes, wall = 96, 0.008                                # starts just inside the outer face of the walls
    ax, ay, az = (math.radians(k) for k in (PITCH, YAW, ROLL))
    lie = Matrix.Rotation(ay, 3, "Y") @ Matrix.Rotation(ax, 3, "X") @ Matrix.Rotation(az, 3, "Z")
    outward = [0.0, 0.012, 0.03, 0.07, 0.12, 0.18, 0.26, 0.36, 0.48, 0.62, 0.78, 0.95]
    xs, zs, ys = [], [], []
    for d in outward:
        for k in range(spokes):
            a = k / spokes * math.tau
            c, s = math.cos(a), math.sin(a)
            reach = 1 / max(abs(c) / (WIDTH / 2 - wall), abs(s) / (DEPTH / 2 - wall))
            # Where the leaning wall is at the height the sand reaches, then d away from it.
            side = lie @ Vector((c * reach, SUNK + 0.07, s * reach))
            away = lie @ Vector((c, 0, s))
            ix, iz = side.x + away.x * d, side.z + away.z * d
            uphill = 0.5 + 0.5 * s
            lump = 1 + 0.55 * noise.noise((ix * 3.1, iz * 3.1, 4)) + 0.25 * noise.noise((ix * 9, iz * 9, 6))
            rise = (0.055 + 0.075 * uphill + 0.03 * max(0, c)) * lump * math.exp(-(max(d, 0) / 0.30) ** 1.4)
            xs.append(ix), zs.append(iz), ys.append(rise - 0.03 * max(0, (d - 0.55) / 0.40))
    xs, zs = np.array(xs), np.array(zs)
    ys = np.array(ys) + beach(xs, zs)
    faces = []
    for r in range(len(outward) - 1):
        for k in range(spokes):
            a, b, c, d = (r * spokes + k, r * spokes + (k + 1) % spokes, (r + 1) * spokes + (k + 1) % spokes, (r + 1) * spokes + k)
            faces += [(a, b, c), (a, c, d)]
    me = bpy.data.meshes.new("ChestSand")
    me.from_pydata([(-x, -z, y) for x, y, z in zip(xs, ys, zs)], [], faces)
    if sum(p.normal.z for p in me.polygons) < 0:
        me.flip_normals()
    uv = np.stack([(shape.LANDING[0] + xs) / (2 * shape.HALF_U) + 0.5, (shape.LANDING[1] + zs) / (2 * shape.HALF_V) + 0.5], 1)
    loops = np.empty(len(me.loops), np.int32)
    me.loops.foreach_get("vertex_index", loops)
    me.uv_layers.new(name="UVMap").data.foreach_set("uv", uv[loops].astype(np.float32).ravel())
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    ob = bpy.data.objects.new("ChestSand", me)
    bpy.context.collection.objects.link(ob)
    return ob


def split_lid(ob):
    """The lid shares the chest's textures but is its own model, so that it can open."""
    lid = ob.copy()
    lid.data = ob.data.copy()
    lid.name = lid.data.name = "ChestLid"
    bpy.context.collection.objects.link(lid)
    for target, keep_lid, moved in ((ob, False, BASE_AT), (lid, True, LID_AT)):
        bm = bmesh.new()
        bm.from_mesh(target.data)
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if (v.co.z > 3.5) != keep_lid], context="VERTS")
        bmesh.ops.translate(bm, verts=bm.verts, vec=-moved)
        bm.to_mesh(target.data)
        bm.free()
    return lid


if __name__ == "__main__":
    args = kit.parse_args()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    folder = kit.art_folder("Chest")
    add_base()
    add_treasure()
    at = LID_AT
    add_lid()
    chest = kit.make_object("Chest")
    for edge in chest.data.edges:                           # cut stones have hard facets
        if edge.vertices[0] in gem_verts and edge.vertices[1] in gem_verts:
            edge.use_edge_sharp = True
    print(f"triangles = {len(chest.data.polygons)}", flush=True)
    if not args.geometry_only:
        args.res = min(args.res, 2048)
        kit.finish(chest, "Chest", args, with_metal=True)
    lid = split_lid(chest)
    sand = build_sand()
    for ob in (chest, lid, sand):
        kit.export_fbx(ob, os.path.join(folder, ob.name + ".fbx"))
    lid.location = (0, -DEPTH / 2, HEIGHT)                  # shown open
    lid.rotation_euler = (math.radians(105), 0, 0)
    bpy.data.objects.remove(sand)
    if not args.geometry_only:
        kit.save_blend("chest.blend")
    if args.preview:
        kit.render_previews(args.preview, (
            ("open", (-0.55, 1.35, 1.25), (0, 0, 0.30), 40),
            ("gold", (0.18, 0.72, 0.98), (0.02, 0, 0.36), 42),
            ("side", (-1.7, 0.9, 0.75), (0, 0, 0.32), 45)))
