"""Builds the old fishing boat and its oars, bakes their textures and exports for Unity.

    python Blender/build_boat.py [--res 4096] [--preview out.png]

Writes Boat.fbx, Oar.fbx (same textures) and BoatCollider.fbx (simple shape to stand on).
Blender axes: the bow points to -Y, X = width, Z = up.  Z = 0 is the waterline.
"""
import math
import os
import random
import sys

import bpy
import bmesh                            # only importable once bpy is loaded
from mathutils import Vector, noise

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit
from kit import CLOTH, LOG, NAIL, PAINT, PLANK, ROPE, M, sweep

random.seed(5)

LENGTH, HALF_BEAM = 6.1, 1.05
STRAKES, BOARD = 8, 0.018
FLOOR_Z = -0.03
MAST_T = 0.60
BLUE, CREAM = 0.0, 1.0                  # paint tones
OAR_PARK = Vector((0, 9, 3))            # baked out of the way of the boat, exported at the origin

# Planks that have come off: (side, strake, from, to) with 0 = stern and 1 = bow. None are below the water.
MISSING = [(1, 5, 0.50, 0.655), (1, 4, 0.545, 0.62), (1, 7, 0.735, 0.80),
           (-1, 5, 0.60, 0.74), (-1, 6, 0.655, 0.72)]
# Holes that somebody once nailed a board over: (side, from, to, middle in 0 = keel to 1 = rail, width).
PATCHES = [(-1, 0.21, 0.36, 0.45, 0.17), (-1, 0.31, 0.45, 0.80, 0.13), (1, 0.27, 0.41, 0.70, 0.15), (1, 0.84, 0.94, 0.66, 0.13),
           (1, 0.50, 0.68, 0.565, 0.10)]
ROWLOCKS = 0.27                         # where the oars go


# --- Hull shape ---------------------------------------------------------------

def lerp(a, b, f):
    return a + (b - a) * f


def hull_y(t):
    return 2.95 - LENGTH * t


def half_breadth(t):
    if t > 0.42:
        return max(0.025, HALF_BEAM * (1 - ((t - 0.42) / 0.58) ** 2.4))
    return HALF_BEAM * (1 - 0.22 * ((0.42 - t) / 0.42) ** 2)


def sheer_z(t):
    return 0.50 + (0.10 * ((0.45 - t) / 0.45) ** 2 if t < 0.45 else 0.48 * ((t - 0.45) / 0.55) ** 2)


def keel_z(t):
    return -0.34 + 0.10 * max(0, (0.40 - t) / 0.40) ** 2 + 0.85 * max(0, (t - 0.72) / 0.28) ** 2.6


def hull(side, t, s):
    """Point on the hull; s runs from the keel (0) to the sheer (1)."""
    a = s * math.pi / 2
    x = half_breadth(t) * (0.8 * math.sin(a) ** 0.85 + 0.2 * s)
    z = lerp(keel_z(t), sheer_z(t), 0.75 * (1 - math.cos(a)) + 0.25 * s)
    return Vector((side * x, hull_y(t), z))


def hull_normal(side, t, s):
    e = 0.01
    s = min(max(s, 0.02), 0.98)
    t = min(max(t, 0.02), 0.97)
    n = (hull(side, t + e, s) - hull(side, t - e, s)).cross(hull(side, t, s + e) - hull(side, t, s - e))
    return (n * (-side if n.x * -side * side > 0 else side)).normalized() if n.x else Vector((0, 0, -1))


def outward(side, t, s):
    n = hull_normal(side, t, s)
    return n if n.x * side > 0 or (abs(n.x) < 1e-3 and n.z < 0) else -n


def inside_x(t, z):
    """Half the width inside the boat at height z."""
    best = 0
    for k in range(101):
        p = hull(1, t, k / 100)
        if p.z <= z:
            best = p.x
    return best - 0.02


# --- Parts --------------------------------------------------------------------

def straight_grain(l, p, _):
    return l, p[0], p[1] + 0.09


def add_strake(side, k, t0, t1, broken0, broken1):
    """One overlapping hull plank, painted outside and bare inside."""
    rings = max(5, round((t1 - t0) * 34))
    lo, hi = max(0.0, k / STRAKES - 0.012), (k + 1) / STRAKES
    droop = random.uniform(0, 0.012)
    jag = [[random.uniform(-0.024, 0.024) for _ in range(2)] for _ in range(2)]
    centers, frames, offsets = [], [], []
    for i in range(rings):
        t = lerp(t0, t1, i / (rings - 1))
        tl = th = t
        if (i == 0 and broken0) or (i == rings - 1 and broken1):
            tl, th = t + jag[i > 0][0], t + jag[i > 0][1]
        n = outward(side, t, (lo + hi) / 2)
        a = hull(side, tl, lo) + outward(side, t, lo) * (BOARD * 1.05 if k else 0)
        b = hull(side, th, hi)
        if broken0 or broken1:                          # sprung planks curl away at the break
            edge = min((t - t0) if broken0 else 1, (t1 - t) if broken1 else 1)
            a += n * max(0, 0.05 - edge) * droop * 40
        mid = (a + b) / 2
        up = (b - a).normalized()
        n = (n - up * n.dot(up)).normalized()
        half = (b - a).length / 2
        centers.append(mid)
        frames.append((up, n))
        wob = 0.003 * noise.noise((t * 9, k * 3.1, side))
        offsets.append([(-half, wob), (half, wob), (half, BOARD + wob), (-half + 0.006, BOARD + wob),
                        (-half, BOARD - 0.006 + wob)])
    shift = random.uniform(-0.1, 0.1)
    sweep(centers, frames, lambda i, s: offsets[i][s], lambda seg: PLANK if seg == 0 else PAINT,
          lambda l, p, _: (l, p[0] + shift, p[1] + 0.1), [(0, 1, 0.75), (1, 5, 1.0)],
          tone=CREAM if k == STRAKES - 1 else BLUE)


def add_hull():
    for side in (1, -1):
        for k in range(STRAKES):
            gaps = sorted((a, b) for sd, st, a, b in MISSING if sd == side and st == k)
            start, broken = 0.0, False
            for a, b in gaps + [(1.0, None)]:
                add_strake(side, k, start, a, broken, b is not None)
                start, broken = b, True

    ribs = [0.07, 0.17, 0.27, 0.37, 0.47, 0.57, 0.67, 0.77, 0.86]
    for index, t in enumerate(ribs):
        top = [0.97, 0.97]
        if index == 5:
            top[0] = 0.62                               # snapped off
        steps = 13
        path = [(1, top[0] * (1 - i / steps)) for i in range(steps)]
        path += [(-1, top[1] * i / steps) for i in range(0, steps + 1)]
        centers, frames = [], []
        for side, s in path:
            n = outward(side, t, s) if s > 0.03 else Vector((0, 0, -1))
            centers.append(hull(side, t, s) - n * 0.022)
            frames.append((n, Vector((0, 1, 0))))
        sweep(centers, frames,
              lambda i, s: ((0.022, 0.022), (0.022, -0.022), (-0.022, -0.022), (-0.022, 0.022))[s],
              LOG, straight_grain, [(0, 4, 0.55)])

    def rail(side, t0, t1):
        rings = max(4, round((t1 - t0) * 34))
        centers, frames = [], []
        for i in range(rings):
            t = lerp(t0, t1, i / (rings - 1))
            out = Vector((side, 0, 0))
            centers.append(hull(side, t, 1.0) + Vector((side * 0.012, 0, 0.012)))
            frames.append((out, Vector((0, 0, 1))))
        box = [(-0.04, -0.018), (-0.04, 0.013), (-0.033, 0.02), (0.033, 0.02), (0.04, 0.013), (0.04, -0.018)]
        sweep(centers, frames, lambda i, s: box[s], PAINT, straight_grain, [(0, 6, 1.0)], tone=CREAM)

    rail(-1, 0.0, 0.985)
    rail(1, 0.0, 0.728)
    rail(1, 0.808, 0.985)


def add_backbone():
    """Keel and stem in one piece, plus the flat stern board."""
    pts = [Vector((0, hull_y(t), keel_z(t))) for t in [i / 30 for i in range(31)]]
    pts += [Vector((0, hull_y(1) - 0.02, z)) for z in (0.68, 0.84, 1.0, 1.13)]
    centers, frames = [], []
    for i, p in enumerate(pts):
        tan = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        out = Vector((0, tan.z, -tan.y))
        out = out if out.z < 0 or out.y < 0 else -out
        centers.append(p + out * 0.028)
        frames.append((Vector((1, 0, 0)), out))
    box = [(-0.034, -0.045), (0.034, -0.045), (0.034, 0.03), (0.022, 0.045), (-0.022, 0.045), (-0.034, 0.03)]
    sweep(centers, frames, lambda i, s: box[s], PAINT, straight_grain, [(0, 6, 0.6)], tone=BLUE)

    outline = [hull(1, 0, 1 - k / 10) for k in range(10)] + [hull(-1, 0, k / 10) for k in range(11)]
    centers = [Vector((0, hull_y(0) + dy, 0)) for dy in (0.026, -0.004)]
    frames = [(Vector((1, 0, 0)), Vector((0, 0, 1)))] * 2
    sweep(centers, frames, lambda i, s: (outline[s].x * 1.012, outline[s].z), PAINT,
          lambda l, p, _: (p[0], p[1], l), [(0, len(outline), 0.6)], cap_weight=1.0, tone=BLUE)


def add_patches():
    for side, t0, t1, s, width in PATCHES:
        rings = 9
        slant = random.uniform(-0.03, 0.03)
        centers, frames = [], []
        for i in range(rings):
            f = i / (rings - 1)
            t, at = lerp(t0, t1, f), s + slant * (f - 0.5)
            n = outward(side, t, at)
            along = (hull(side, t + 0.01, at) - hull(side, t - 0.01, at)).normalized()
            centers.append(hull(side, t, at) + n * (BOARD * 2 + 0.016))
            frames.append((n.cross(along).normalized(), n))
        w, h, c = width / 2, 0.011, 0.004
        box = [(-w, -h), (-w, h - c), (-w + c, h), (0, h), (w - c, h), (w, h - c), (w, -h)]
        seed = random.uniform(0, 100)
        sweep(centers, frames,
              lambda i, k: (box[k][0] * (1 + 0.09 * noise.noise((i * 0.6, seed, box[k][0] * 9))), box[k][1]), PLANK,
              lambda l, p, _: (l, p[0] + 0.03, p[1] + 0.06), [(0, 6, 1.0), (6, 7, 0.3)], tone=random.uniform(0.6, 1.0))
        for i in (0, rings - 1):
            along = (centers[1] - centers[0]).normalized() * (0.03 if i == 0 else -0.03)
            for k in (-0.32, 0.32):
                add_nail(centers[i] + along + frames[i][0] * width * k + frames[i][1] * h, frames[i][1])


def add_nail(p, out):
    side = out.orthogonal().normalized()
    up = out.cross(side)
    rings = ((0.0, 1.0), (0.6, 0.85), (0.9, 0.4))
    sweep([p + out * (0.006 * h - 0.001) for h, _ in rings], [(side, up)] * 3,
          lambda i, s: (0.009 * rings[i][1] * math.cos(s / 6 * math.tau), 0.009 * rings[i][1] * math.sin(s / 6 * math.tau)),
          NAIL, lambda l, p, _: (l, p[0], p[1]), [(0, 6, 0.6)])


def add_rowlocks():
    """Two pegs on each side to hold an oar between them."""
    for side in (1, -1):
        add_board(hull(side, ROWLOCKS - 0.035, 1.0) + Vector((side * 0.008, 0, 0.044)),
                  hull(side, ROWLOCKS + 0.035, 1.0) + Vector((side * 0.008, 0, 0.044)), 0.07, 0.03)
        for along in (-0.055, 0.055):
            foot = hull(side, ROWLOCKS + along / LENGTH, 1.0) + Vector((side * 0.008, 0, 0.03))
            add_pole(foot, foot + Vector((0, 0, 0.125)), 0.014, 0.011, segs=8, rings=4)


def add_board(a, b, width, thick, kind=PLANK, weight=0.9, twist=0.0):
    """A plain plank between two points, lying flat."""
    rings, seed = 10, random.uniform(0, 100)
    along = (b - a).normalized()
    across = Vector((0, 0, 1)).cross(along).normalized()
    centers, frames = [], []
    for i in range(rings):
        f = i / (rings - 1)
        roll = twist * f
        x = across * math.cos(roll) + Vector((0, 0, 1)) * math.sin(roll)
        centers.append(a.lerp(b, f) + Vector((0, 0, 0.004 * noise.noise((f * 3, seed, 0)))))
        frames.append((x, along.cross(x)))
    w, h, c = width / 2, thick / 2, 0.006
    box = [(-w, -h), (-w, h - c), (-w + c, h), (0, h), (w - c, h), (w, h - c), (w, -h)]
    pith = random.uniform(-0.1, 0.1)
    sweep(centers, frames,
          lambda i, s: (box[s][0] * (1 + 0.05 * noise.noise((i * 0.5, seed, box[s][0] * 9))), box[s][1]),
          kind, lambda l, p, _: (l, p[0] - pith, p[1] + 0.06), [(0, 6, weight), (6, 7, weight * 0.6)])


def add_inside():
    seat_z = 0.27
    for t, frac0, frac1, dz in ((0.16, -1, 1, 0.0), (0.20, -1, 1, 0.0), (0.45, -1, 1, 0.0), (0.68, -1, -0.12, -0.20)):
        x = inside_x(t, seat_z)
        add_board(Vector((x * frac0, hull_y(t), seat_z)), Vector((x * frac1, hull_y(t) + 0.03, seat_z + dz)),
                  0.225, 0.034)
    for i, x in enumerate((-0.40, -0.21, 0.0, 0.20, 0.41)):
        t0, t1 = (0.05, 0.74) if i != 3 else (0.05, 0.43)      # one floorboard is broken short
        wander = 0.05 if i == 1 else 0.0
        add_board(Vector((x, hull_y(t0), FLOOR_Z)), Vector((x + wander, hull_y(t1), FLOOR_Z)), 0.175, 0.024,
                  kind=LOG, weight=0.7)


def add_pole(a, b, r0, r1, splinter=False, segs=12, rings=16, weight=0.8):
    along = (b - a).normalized()
    ax = along.cross(Vector((0.3, 1, 0.1))).normalized()
    ay = along.cross(ax)
    seed = random.uniform(0, 100)
    centers = [a.lerp(b, i / (rings - 1)) for i in range(rings)]
    if splinter:                                        # a long, uneven break at the top
        centers += [b + along * 0.10, b + along * 0.24]

    def profile(i, s):
        ang = -s / segs * 2 * math.pi
        f = min(1, i / (rings - 1))
        r = lerp(r0, r1, f) * (1 + 0.05 * noise.noise((math.cos(ang), math.sin(ang), f * 6 + seed)))
        ox = 0.0
        if i >= rings:
            r *= 0.62 if i == rings else 0.16
            ox = r1 * (0.3 if i == rings else 0.7)
        return ox + r * math.cos(ang), r * math.sin(ang)

    sweep(centers, [(ax, ay)] * len(centers), profile, PLANK,
          lambda l, p, _: (l, p[0], p[1] + 0.02), [(0, segs, weight)])


def add_line(points, radius=0.009, count=26):
    """A slack rope through the points."""
    pts = [Vector(p) for p in points]
    dense = []
    for i in range(len(pts) - 1):
        p0, p1, p2, p3 = pts[max(i - 1, 0)], pts[i], pts[i + 1], pts[min(i + 2, len(pts) - 1)]
        for k in range(count):
            t = k / count
            dense.append(0.5 * ((2 * p1) + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                                + (3 * p1 - p0 - 3 * p2 + p3) * t ** 3))
    dense.append(pts[-1])
    step = max(1, len(dense) // 40)
    dense = dense[::step] + ([dense[-1]] if (len(dense) - 1) % step else [])
    frames, side = [], Vector((1, 0.2, 0))
    for i in range(len(dense)):
        tan = (dense[min(i + 1, len(dense) - 1)] - dense[max(i - 1, 0)]).normalized()
        side = (side - tan * side.dot(tan)).normalized()
        frames.append((side, tan.cross(side)))
    segs = 6
    sweep(dense, frames, lambda i, s: (radius * math.cos(-s / segs * 2 * math.pi), radius * math.sin(-s / segs * 2 * math.pi)),
          ROPE, lambda l, p, turn: (l / 0.045, turn, 0.0), [(0, segs, 0.5)])


def add_rig():
    foot = Vector((0, hull_y(MAST_T), keel_z(MAST_T) + 0.05))
    head = Vector((-0.20, hull_y(MAST_T) + 0.34, 3.05))
    add_pole(foot, head, 0.062, 0.046, splinter=True, rings=22)
    at = lambda f: foot.lerp(head, f)

    # The yard has slipped and hangs at an angle, with what is left of the sail.
    centre = at(0.86) + Vector((0.075, 0, 0))
    fore, aft = centre + Vector((0.06, -0.85, -0.42)), centre + Vector((-0.05, 1.45, 0.52))
    add_pole(fore, aft, 0.030, 0.024, segs=9, rings=12)
    add_sail(fore, aft)

    port, star = hull(-1, 0.50, 1.0), hull(1, 0.50, 1.0)
    bow = Vector((0, hull_y(1) - 0.02, 1.1))
    top = at(0.985)
    add_line([top, top.lerp(bow, 0.5) + Vector((0, 0, -0.16)), bow])
    add_line([top, top.lerp(port, 0.5) + Vector((0, 0, -0.05)), port])
    add_line([top, top + Vector((0.14, 0.05, -0.8)), top + Vector((0.20, 0.10, -1.5)), Vector((0.42, hull_y(0.5), 0.50)),
              star + Vector((0.06, 0, 0.02)), star + Vector((0.12, 0.1, -0.35))])
    for turn in range(4):                               # rope holding the yard to the mast
        z = centre.z + (turn - 1.5) * 0.02
        c = at((z - foot.z) / (head.z - foot.z)) + Vector((0.03, 0, 0))
        kit.add_rope_loop([(c.x + 0.095 * math.cos(a), c.y + 0.07 * math.sin(a), z + 0.02 * math.sin(a * 2))
                           for a in [k * math.pi / 4 for k in range(8)]], 0.009, 20, 6)


def add_sail(fore, aft):
    cols, rows = 72, 52
    drop = []
    for i in range(cols + 1):
        u = i / cols
        ragged = 0.5 + 0.5 * noise.noise((u * 5.5, 1.7, 0)) + 0.22 * noise.noise((u * 19, 4.1, 0))
        drop.append((0.75 + 0.35 * u) * lerp(0.30, 1.0, min(1, max(0, ragged))))
    pos, front, back = {}, {}, {}
    for i in range(cols + 1):
        for j in range(rows + 1):
            u, v = i / cols, j / rows
            p = fore.lerp(aft, 0.04 + 0.92 * u)
            fall = drop[i] * v
            wave = 0.10 * math.sin(u * 7 + v * 1.5) * v + 0.16 * noise.noise((u * 2.4, v * 1.6, 8)) * v
            fray = 0.010 if 0 < j else 0.0                 # breaks up the grid along the rips
            pos[i, j] = p + Vector((0.03 + wave, -0.16 * v * v * (1 - u) + random.uniform(-fray, fray),
                                    -fall + random.uniform(-fray, fray)))

    def torn(i, j):
        u, v = (i + 0.5) / cols, (j + 0.5) / rows
        if noise.noise((u * 7, v * 5, 21)) > 0.30 and v > 0.12:
            return True
        return abs(u - 0.62 - 0.05 * math.sin(v * 9)) < 0.018 and v > 0.45      # a long rip

    cells = [(i, j) for i in range(cols) for j in range(rows) if not torn(i, j)]
    info = (random.random(), 0.5, CLOTH)

    def vert(table, key, off):
        if key not in table:
            table[key] = len(M.verts)
            M.verts.append(tuple(pos[key] + Vector((off, 0, 0))))
        return table[key]

    def grain(key):
        return key[0] / cols * 2.3, key[1] / rows * 1.6, 0.0

    edges = {}
    for i, j in cells:
        ring = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
        for table, off, order in ((front, 0.0025, ring), (back, -0.0025, ring[::-1])):
            shift = 0 if table is front else 5
            M.face([vert(table, k, off) for k in order],
                   [((k[0] / cols * 2.3 + shift) * 0.6, k[1] / rows * 1.6 * 0.6) for k in order],
                   [grain(k) for k in order], info)
        for a, b in zip(ring, ring[1:] + ring[:1]):
            edges[a, b] = edges.get((a, b), 0) + 1
    for (a, b) in edges:
        if (b, a) not in edges:                         # hem around every ragged edge
            ga, gb = grain(a), grain(b)
            M.face([front[b], front[a], back[a], back[b]],
                   [(gb[0] * .6, 9), (ga[0] * .6, 9), (ga[0] * .6, 9.003), (gb[0] * .6, 9.003)],
                   [gb, ga, ga, gb], info)


def add_oar():
    """Origin at the collar that lies between the pegs; blade towards -X."""
    stations = [(0.87, .017, .017), (0.85, .021, .021), (0.75, .022, .022), (0.63, .020, .020), (0.59, .026, .026),
                (0.16, .027, .027), (0.15, .033, .033), (0.0, .034, .034), (-0.15, .033, .033), (-0.16, .027, .027),
                (-0.80, .026, .026), (-1.45, .024, .024), (-1.80, .023, .021), (-1.93, .034, .018), (-2.05, .062, .013),
                (-2.20, .078, .010), (-2.37, .082, .009), (-2.49, .078, .008), (-2.52, .060, .007)]
    segs = 12
    centers = [OAR_PARK + Vector((x, 0, 0)) for x, _, _ in stations]
    frames = [(Vector((0, 1, 0)), Vector((0, 0, 1)))] * len(stations)
    sweep(centers, frames,
          lambda i, s: (stations[i][1] * math.cos(s / segs * 2 * math.pi), stations[i][2] * math.sin(s / segs * 2 * math.pi)),
          PLANK, lambda l, p, _: (l, p[0], p[1] + 0.05), [(0, segs, 1.6)], tone=0.2)


# --- Collision shape ----------------------------------------------------------

def build_collider():
    bm = bmesh.new()

    def loft(rings):
        loops = [[bm.verts.new(p) for p in ring] for ring in rings]
        for a, b in zip(loops, loops[1:]):
            for i in range(len(a)):
                j = (i + 1) % len(a)
                bm.faces.new((a[i], a[j], b[j], b[i]))
        bm.faces.new(loops[0])
        bm.faces.new(loops[-1][::-1])

    def box(centre, size):
        cx, cy, cz = centre
        x, y, z = (d / 2 for d in size)
        loft([[(cx - x, cy + sy, cz - z), (cx + x, cy + sy, cz - z), (cx + x, cy + sy, cz + z), (cx - x, cy + sy, cz + z)]
              for sy in (-y, y)])

    rings = []
    for t in (0.0, 0.12, 0.26, 0.42, 0.58, 0.72, 0.84, 0.93, 0.99):
        section = [(1, 1.0), (1, 0.6), (1, 0.3), (1, 0.0), (-1, 0.3), (-1, 0.6), (-1, 1.0)]
        outer = [hull(side, t, s) + Vector((side * 0.03 if s else 0, 0, 0.02 if s == 1 else 0)) for side, s in section]
        inner = [Vector((p.x * max(0, 1 - 0.09 / max(abs(p.x), 0.10)), p.y, p.z + (0 if s == 1 else 0.05)))
                 for p, (_, s) in zip(outer, section)]
        rings.append(outer + inner[::-1])
    loft(rings)
    top = sheer_z(0)
    box((0, hull_y(0), (top - 0.24) / 2), (1.55, 0.06, top + 0.24))
    box((0, hull_y(0.38), FLOOR_Z - 0.04), (1.05, LENGTH * 0.72, 0.10))
    for t in (0.18, 0.45):
        box((0, hull_y(t), 0.27), (inside_x(t, 0.27) * 2, 0.24 if t > 0.3 else 0.48, 0.035))
    box((-0.03, hull_y(MAST_T) + 0.05, 1.0), (0.13, 0.16, 2.4))
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("BoatCollider")
    bm.to_mesh(mesh)
    ob = bpy.data.objects.new("BoatCollider", mesh)
    bpy.context.collection.objects.link(ob)
    return ob


def split_oar(ob):
    """The oar shares the boat's textures but is its own model."""
    oar = ob.copy()
    oar.data = ob.data.copy()
    oar.name = oar.data.name = "Oar"
    bpy.context.collection.objects.link(oar)
    for target, keep_oar in ((ob, False), (oar, True)):
        bm = bmesh.new()
        bm.from_mesh(target.data)
        drop = [v for v in bm.verts if (v.co.y > 6) != keep_oar]
        bmesh.ops.delete(bm, geom=drop, context="VERTS")
        if keep_oar:
            bmesh.ops.translate(bm, verts=bm.verts, vec=-OAR_PARK)
        bm.to_mesh(target.data)
        bm.free()
    return oar


args = kit.parse_args()
bpy.ops.wm.read_factory_settings(use_empty=True)
kit.AGE = 1.0
add_hull()
add_patches()
add_backbone()
add_inside()
add_rowlocks()
add_rig()
add_oar()
boat = kit.make_object("Boat")
print(f"triangles = {len(boat.data.polygons)}")
if not args.geometry_only:
    kit.finish(boat, "Boat", args)
oar = split_oar(boat)
collider = build_collider()
bpy.context.view_layer.update()
print(f"boat = {tuple(round(d, 2) for d in boat.dimensions)}, collider triangles = {len(collider.data.polygons)}")
folder = kit.art_folder("Boat")
for ob in (boat, oar, collider):
    kit.export_fbx(ob, os.path.join(folder, ob.name + ".fbx"))
oar.location = (1.9, 0, 0.45)
oar.rotation_euler = (0, 0, math.radians(90))
if not args.geometry_only:
    kit.save_blend("boat.blend")
if args.preview:
    collider.hide_render = True
    kit.render_previews(args.preview, (
        ("side", (7.6, -3.4, 2.3), (0, 0.1, 0.95), 38),
        ("inside", (2.3, 2.6, 2.6), (-0.1, -0.3, 0.1), 28),
        ("bow", (-3.6, -5.6, 1.7), (0, -0.4, 0.75), 38)))
