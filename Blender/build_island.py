"""Builds the island: terrain, palms, undergrowth and rocks, with their textures.

    python Blender/build_island.py [--res 4096] [--preview out.png]

Writes Island.fbx (terrain), IslandPlants.fbx (everything growing or lying on it, sharing one small
texture) and IslandCollider.fbx (trunks and boulders to bump into). The ground itself is shaped by
island_shape.py. Blender axes: X = -u, Y = -v, Z = up; Z = 0 is the waterline.
"""
import math
import os
import random
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector, geometry, noise

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import island_shape as shape
import kit
from kit import BARK, LEAF, STONE, M, sweep

random.seed(4)
GRID = 1.0                              # metres between terrain vertices
DETAIL = 2.5                            # metres covered by one repeat of the close-up ground texture


def ground(u, v):
    return float(shape.height(u, v))


# --- Plant and rock parts -----------------------------------------------------
# Each part is modelled and textured once, then copied all over the island.

parts = {}


class part:
    """Records which vertices belong to a named part, and builds it out of the others' way."""

    def __init__(self, name):
        self.name, self.at = name, Vector((len(parts) * 14.0, 0, 20))

    def __enter__(self):
        self.first = len(M.verts)

    def __exit__(self, *_):
        for i in range(self.first, len(M.verts)):
            M.verts[i] = tuple(Vector(M.verts[i]) + self.at)
        parts[self.name] = (self.first, len(M.verts), self.at)


def add_blade(points, widths, side, tone, uv_at):
    """A leaf: a strip along the points, `side` giving the direction of its width."""
    first, n = len(M.verts), len(points)
    info = (random.random(), tone, LEAF)
    length = sum((points[i + 1] - points[i]).length for i in range(n - 1))
    for p, w in zip(points[:-1], widths):
        M.verts += [tuple(p - side * w / 2), tuple(p + side * w / 2)]
    M.verts.append(tuple(points[-1]))
    at, done = [], 0.0
    for i in range(n):
        at.append(done / length)
        done += (points[i + 1] - points[i]).length if i < n - 1 else 0
    corner = lambda i, s: ((uv_at[0] + at[i] * length, uv_at[1] + s * (widths[i] if i < n - 1 else 0) / 2), (at[i], s, 0.0))
    for i in range(n - 1):
        a = first + i * 2
        if i == n - 2:
            idx, keys = [a, a + 1, a + 2], [(i, -1), (i, 1), (i + 1, 0)]
        else:
            idx, keys = [a, a + 1, a + 3, a + 2], [(i, -1), (i, 1), (i + 1, 1), (i + 1, -1)]
        M.face(idx, [corner(*k)[0] for k in keys], [corner(*k)[1] for k in keys], info)


def add_frond(length, rise, droop, tone, leaflets=23):
    """A palm frond growing from the origin towards +X, bending down under its own weight."""
    def spine(s):
        return Vector((length * (s - 0.10 * droop * s ** 3), 0, length * (rise * s - 0.62 * droop * s ** 2.2)))

    rings = 8
    centers = [spine(i / (rings - 1)) for i in range(rings)]
    frames = []
    for i in range(rings):
        tan = (centers[min(i + 1, rings - 1)] - centers[max(i - 1, 0)]).normalized()
        frames.append((Vector((0, 1, 0)), tan.cross(Vector((0, 1, 0))) * -1))
    r = lambda i: 0.030 * (1 - 0.85 * i / (rings - 1))
    tri = [(1, 0), (0, 0.8), (-1, 0)]
    sweep(centers, frames, lambda i, s: (tri[s][0] * r(i), tri[s][1] * r(i)), LEAF,
          lambda l, p, _: (0.35, 0.05, 0.0), [(0, 3, 0.7)], caps=False, tone=tone)
    for side in (1, -1):
        for k in range(leaflets):
            s = 0.13 + 0.87 * (k + 0.5) / leaflets
            tan = (spine(min(1, s + 0.02)) - spine(s - 0.02)).normalized()
            up = tan.cross(Vector((0, side, 0))) * side
            reach = 0.80 * math.sin(math.pi * (0.20 + 0.76 * s)) ** 0.7 * random.uniform(0.88, 1.08) * length / 2.9
            sweep_f = 0.55 + 0.75 * s
            out = (Vector((0, side, 0)) + tan * sweep_f + up * random.uniform(0.10, 0.30)).normalized()
            hang = Vector((0, 0, -1)) * (0.30 + 0.35 * tone) * reach
            a = spine(s)
            pts = [a, a + out * reach * 0.5 + hang * 0.22, a + out * reach * 0.93 + hang]
            across = (tan - out * tan.dot(out)).normalized()
            add_blade(pts, [0.062, 0.078], across, tone, (0, 0))


def add_trunk(height, lean, radius=0.15):
    rings, segs = 15, 9
    centers, frames, radii = [], [], []
    for i in range(rings):
        f = i / (rings - 1)
        centers.append(Vector((lean * f ** 1.8, 0.10 * math.sin(f * 5), height * f - 0.5 * (1 - f))))
        radii.append(radius * (1 - 0.38 * f + 0.85 * math.exp(-f * 11) + (0.18 if f > 0.97 else 0)))
    for i in range(rings):
        tan = (centers[min(i + 1, rings - 1)] - centers[max(i - 1, 0)]).normalized()
        ax = (Vector((1, 0, 0)) - tan * tan.x).normalized()
        frames.append((ax, tan.cross(ax)))
    ang = lambda s: s / segs * 2 * math.pi
    sweep(centers, frames, lambda i, s: (radii[i] * math.cos(ang(s)), radii[i] * math.sin(ang(s))), BARK,
          lambda l, p, _: (l, p[0], p[1]), [(0, segs, 0.55)], cap_weight=0.3)
    return centers[-1]


def ico(level):
    import bmesh
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=level, radius=1)
    verts = [v.co.copy() for v in bm.verts]
    faces = [[v.index for v in f.verts] for f in bm.faces]
    bm.free()
    return verts, faces


def add_lump(level, place, kind, tone, weight):
    """A closed blob; every face is laid out by the side of a cube it faces."""
    verts, faces = ico(level)
    first = len(M.verts)
    moved = [place(v) for v in verts]
    M.verts += [tuple(v) for v in moved]
    info = (random.random(), tone, kind)
    for f in faces:
        n = sum((verts[i] for i in f), Vector())
        axis = max(range(3), key=lambda k: abs(n[k]))
        side = axis * 2 + (n[axis] > 0)
        a, b = [k for k in range(3) if k != axis]
        uv = [(moved[i][a] * weight + side * 40, moved[i][b] * weight) for i in f]
        M.face([first + i for i in f], uv, [tuple(moved[i]) for i in f], info)


def add_rock(level, stretch, seed):
    def place(p):
        q = Vector((p.x * stretch[0], p.y * stretch[1], p.z * stretch[2]))
        s = Vector((seed * 7.3, seed * 3.1, 0))
        bulge = 1 + 0.42 * noise.noise(p * 1.1 + s) + 0.20 * noise.noise(p * 2.6 + s) + 0.09 * noise.noise(p * 6 + s)
        return Vector((round_off(q.x * bulge), round_off(q.y * bulge), q.z * bulge))

    def round_off(x, block=0.35):                       # hints at flat, broken faces
        return x + 0.10 * math.sin(x / block * math.pi)

    add_lump(level, place, STONE, 0.5, 0.30)


def build_parts():
    crowns = {}
    for name, height, lean in (("trunk_a", 6.6, 1.5), ("trunk_b", 8.2, 2.6), ("trunk_c", 5.2, 0.7)):
        with part(name):
            crowns[name] = add_trunk(height, lean)
    for name, args in (("frond_a", (3.1, 0.62, 0.85, 0.0)), ("frond_b", (3.0, 0.30, 0.95, 0.04)),
                       ("frond_c", (2.7, 0.05, 1.15, 0.22)), ("frond_dead", (2.3, -0.55, 1.2, 0.95))):
        with part(name):
            add_frond(*args)
    with part("nut"):
        add_lump(1, lambda p: Vector((p.x * 0.115, p.y * 0.115, p.z * 0.14)), LEAF, 0.75, 1.0)
    for name, count, size, width in (("shrub_a", 17, 1.0, 0.085), ("shrub_b", 13, 0.75, 0.13)):
        with part(name):
            for k in range(count):
                a = k * 2.39996
                rise = 0.45 + 0.9 * (k / count)
                out = Vector((math.cos(a), math.sin(a), 0))
                n = size * random.uniform(0.8, 1.15)
                pts = [Vector((0, 0, -0.08)), out * n * 0.30 + Vector((0, 0, n * 0.42 * rise)),
                       out * n * 0.68 + Vector((0, 0, n * 0.58 * rise)), out * n + Vector((0, 0, n * 0.30 * rise - 0.05))]
                add_blade(pts, [width * 0.7, width, width * 0.75], out.cross(Vector((0, 0, 1))),
                          0.75 if k % 9 == 7 else 0.05 * (k % 4), (0, 0))
    with part("grass"):
        for k in range(12):
            a = k * 2.39996
            out = Vector((math.cos(a), math.sin(a), 0)) * random.uniform(0.6, 1.0)
            n = random.uniform(0.35, 0.6)
            base = out * 0.07
            add_blade([base, base + out * n * 0.18 + Vector((0, 0, n * 0.65)), base + out * n * 0.55 + Vector((0, 0, n))],
                      [0.018, 0.015], out.cross(Vector((0, 0, 1))).normalized(), random.choice((0.1, 0.3, 0.5)), (0, 0))
    for name, level, stretch, seed in (("rock_a", 3, (1.2, 0.9, 0.8), 1), ("rock_b", 3, (0.9, 1.0, 1.5), 2),
                                       ("rock_c", 2, (1.0, 0.75, 0.6), 3), ("rock_d", 2, (0.8, 0.95, 0.7), 4)):
        with part(name):
            add_rock(level, stretch, seed)
    return crowns


# --- Placing the copies -------------------------------------------------------

class Copies:
    """Joins transformed copies of the parts into one mesh that keeps their texture layout."""

    def __init__(self, source):
        me = source.data
        co = np.empty(len(me.vertices) * 3, np.float32)
        me.vertices.foreach_get("co", co)
        self.co = co.reshape(-1, 3)
        vi = np.empty(len(me.loops), np.int32)
        me.loops.foreach_get("vertex_index", vi)
        self.tri = vi.reshape(-1, 3)
        uv = np.empty(len(me.loops) * 2, np.float32)
        me.uv_layers[0].data.foreach_get("uv", uv)
        self.uv = uv.reshape(-1, 3, 2)
        no = np.empty(len(me.loops) * 3, np.float32)
        me.corner_normals.foreach_get("vector", no)
        self.no = no.reshape(-1, 3, 3)
        self.verts, self.tris, self.uvs, self.nos, self.count = [], [], [], [], 0
        self.pieces = {}
        for name, (first, last, at) in parts.items():
            pick = (self.tri[:, 0] >= first) & (self.tri[:, 0] < last)
            self.pieces[name] = (self.co[first:last] - np.array(at), self.tri[pick] - first, self.uv[pick], self.no[pick])

    def add(self, name, matrix, leafy=None):
        """leafy: centre of the plant; its leaves are then lit softly, as one rounded mass."""
        co, tri, uv, no = self.pieces[name]
        mat = np.array(matrix)
        turn = np.array(matrix.to_quaternion().to_matrix())
        world = co @ mat[:3, :3].T + mat[:3, 3]
        no = no @ turn.T
        if leafy is not None:
            no = np.where(no[..., 2:3] < 0, -no, no)
            out = world[tri] - np.array(leafy)
            out /= np.linalg.norm(out, axis=-1, keepdims=True) + 1e-6
            no = no * 0.45 + out * 0.45 + np.array([0, 0, 0.40])
        no = no / (np.linalg.norm(no, axis=-1, keepdims=True) + 1e-9)
        self.verts.append(world)
        self.tris.append(tri + self.count)
        self.uvs.append(uv)
        self.nos.append(no)
        self.count += len(world)

    def mesh(self, name):
        me = bpy.data.meshes.new(name)
        me.from_pydata(np.concatenate(self.verts).tolist(), [], np.concatenate(self.tris).tolist())
        me.uv_layers.new(name="UVMap").data.foreach_set("uv", np.concatenate(self.uvs).astype(np.float32).ravel())
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
        me.normals_split_custom_set(np.concatenate(self.nos).reshape(-1, 3).tolist())
        ob = bpy.data.objects.new(name, me)
        bpy.context.collection.objects.link(ob)
        return ob


def at(u, v, z=None, yaw=0.0, scale=1.0, tilt=0.0, tilt_way=0.0):
    z = ground(u, v) if z is None else z
    return (Matrix.Translation((-u, -v, z)) @ Matrix.Rotation(tilt, 4, Vector((math.cos(tilt_way), math.sin(tilt_way), 0)))
            @ Matrix.Rotation(yaw, 4, "Z") @ Matrix.Scale(scale, 4))


def scatter(count, spacing, accept, taken=()):
    spots, tries = [], 0
    while len(spots) < count and tries < count * 400:
        tries += 1
        u, v = random.uniform(-80, 72), random.uniform(-52, 54)
        if random.random() > accept(u, v):
            continue
        if all((u - a) ** 2 + (v - b) ** 2 > spacing ** 2 for a, b in [*spots, *taken]):
            spots.append((u, v))
    return spots


def slope(u, v):
    return math.hypot(ground(u + 0.5, v) - ground(u - 0.5, v), ground(u, v + 0.5) - ground(u, v - 0.5))


def populate(copies, crowns):
    solids = []                         # (centre, radius, height, tilt) for the collision mesh
    bay = lambda u, v: math.exp(-(((u - 14) / 22) ** 2 + ((v + 32) / 16) ** 2))

    def palm_ground(u, v):
        h = ground(u, v)
        if not 1.0 < h < 9 or slope(u, v) > 0.6:
            return 0
        return 0.25 + 0.75 * bay(u, v) if h < 4 else 0.12

    palms = scatter(56, 3.0, palm_ground)
    for u, v in palms:
        name = random.choice(("trunk_a", "trunk_a", "trunk_b", "trunk_c"))
        # Palms lean out towards the light over the beach.
        sea = math.atan2(v / 47 ** 2, u / 68 ** 2) + random.uniform(-0.7, 0.7)
        base = at(u, v, yaw=sea + math.pi, scale=random.uniform(0.85, 1.2))
        copies.add(name, base)
        crown = base @ crowns[name]
        solids.append(("trunk", base, crowns[name]))
        fronds = random.randint(14, 17)
        start = random.uniform(0, 6)
        for k in range(fronds):
            f = k / fronds
            kind = "frond_a" if f < 0.36 else "frond_b" if f < 0.75 else "frond_c"
            turn = (Matrix.Translation(crown) @ Matrix.Rotation(start + k * 2.39996, 4, "Z")
                    @ Matrix.Rotation(random.uniform(-0.16, 0.12), 4, "Y") @ Matrix.Rotation(random.uniform(-0.3, 0.3), 4, "X")
                    @ Matrix.Scale(random.uniform(0.88, 1.10) * base.to_scale().x, 4))
            copies.add(kind, turn, leafy=crown - Vector((0, 0, 1.2)))
        for k in range(random.randint(1, 3)):
            copies.add("frond_dead", Matrix.Translation(crown) @ Matrix.Rotation(random.uniform(0, 6.28), 4, "Z"),
                       leafy=crown + Vector((0, 0, 1)))
        for k in range(random.randint(0, 5)):
            a = random.uniform(0, 6.28)
            copies.add("nut", Matrix.Translation(crown + Vector((math.cos(a) * 0.24, math.sin(a) * 0.24, -0.22))))

    def shrub_ground(u, v):
        h = ground(u, v)
        if h < 1.25 or slope(u, v) > 0.85:
            return 0
        return 1.0 if h < 3.4 else 0.22

    for u, v in scatter(330, 1.0, shrub_ground, palms):
        size = random.uniform(0.8, 1.9)
        middle = at(u, v) @ Vector((0, 0, -0.2))
        copies.add(random.choice(("shrub_a", "shrub_b")), at(u, v, yaw=random.uniform(0, 6.28), scale=size), leafy=middle)
    for u, v in scatter(420, 0.5, lambda u, v: 1.0 if 0.95 < ground(u, v) < 2.4 else 0.10 if ground(u, v) > 2.4 and slope(u, v) < 0.8 else 0):
        copies.add("grass", at(u, v, yaw=random.uniform(0, 6.28), scale=random.uniform(0.8, 1.5)), leafy=at(u, v) @ Vector((0, 0, -0.3)))

    # Boulders: tumbled to the foot of the crags, a few on the beach, and stacks off the left-hand point.
    rocks = [(u, v, random.uniform(0.7, 2.0)) for u, v in
             scatter(22, 3.0, lambda u, v: 1.0 if 0.35 < slope(u, v) < 0.7 and 3 < ground(u, v) < 11 else 0.02 if 0.2 < ground(u, v) < 3 else 0)]
    rocks += [(-83, -13, 4.6), (-88, -8, 3.0), (-79, -20, 2.2), (-76, -7, 1.6), (60, -27, 2.6), (64, -22, 1.7), (44, -38, 1.2)]
    for u, v, size in rocks:
        name = "rock_b" if size > 2.5 else random.choice(("rock_a", "rock_c", "rock_d"))
        matrix = at(u, v, z=ground(u, v) + size * 0.12, yaw=random.uniform(0, 6.28), scale=size,
                    tilt=random.uniform(-0.2, 0.2), tilt_way=random.uniform(0, 6.28))
        copies.add(name, matrix)
        solids.append((name, matrix, None))
    return palms, solids


def build_collider(copies, solids):
    """Six-sided trunks and simplified boulders."""
    import bmesh
    out = bmesh.new()
    for name, matrix, crown in solids:
        if name == "trunk":
            rings = []
            for f in (0.0, 0.4, 0.8):
                c = matrix @ Vector((crown.x * f ** 1.8, 0, crown.z * f - 0.4 * (1 - f)))
                rings.append([out.verts.new(c + Vector((0.17 * math.cos(k * math.pi / 3), 0.17 * math.sin(k * math.pi / 3), 0)))
                              for k in range(6)])
            for a, b in zip(rings, rings[1:]):
                for k in range(6):
                    out.faces.new((a[k], a[(k + 1) % 6], b[(k + 1) % 6], b[k]))
            out.faces.new(rings[-1])
        else:
            co = copies.pieces[name][0]
            hull = bmesh.new()
            for p in co[:: max(1, len(co) // 60)]:
                hull.verts.new(matrix @ Vector(p.tolist()))
            bmesh.ops.convex_hull(hull, input=hull.verts)
            loose = [v for v in hull.verts if not v.link_faces]
            bmesh.ops.delete(hull, geom=loose, context="VERTS")
            made = {v: out.verts.new(v.co) for v in hull.verts}
            for f in hull.faces:
                out.faces.new([made[v] for v in f.verts])
            hull.free()
    bmesh.ops.triangulate(out, faces=out.faces)
    bmesh.ops.recalc_face_normals(out, faces=out.faces)
    me = bpy.data.meshes.new("IslandCollider")
    out.to_mesh(me)
    ob = bpy.data.objects.new("IslandCollider", me)
    bpy.context.collection.objects.link(ob)
    return ob


# --- Terrain ------------------------------------------------------------------

def build_terrain():
    nu, nv = int(2 * shape.HALF_U / GRID) + 1, int(2 * shape.HALF_V / GRID) + 1
    u, v = np.meshgrid(np.linspace(-shape.HALF_U, shape.HALF_U, nu), np.linspace(-shape.HALF_V, shape.HALF_V, nv))
    h = shape.height(u, v)
    index = np.arange(nu * nv).reshape(nv, nu)
    a, b, c, d = index[:-1, :-1], index[:-1, 1:], index[1:, 1:], index[1:, :-1]
    keep = np.maximum.reduce([h[:-1, :-1], h[:-1, 1:], h[1:, 1:], h[1:, :-1]]) > -9.0
    # Split each cell along its flatter diagonal, so ridges stay ridges. Seen from above in
    # Blender both axes are mirrored, which leaves the winding order unchanged.
    flat = np.abs(h[:-1, :-1] - h[1:, 1:]) <= np.abs(h[:-1, 1:] - h[1:, :-1])
    one = np.where(flat[..., None], np.stack([a, b, c], -1), np.stack([a, b, d], -1))
    two = np.where(flat[..., None], np.stack([a, c, d], -1), np.stack([b, c, d], -1))
    tris = np.concatenate([one[keep], two[keep]])
    pu, pv, ph, tris = cut_shaft(u.ravel(), v.ravel(), h.ravel(), tris)
    used, tris = np.unique(tris, return_inverse=True)
    tris = tris.reshape(-1, 3)
    pu, pv, ph = pu[used], pv[used], ph[used]
    me = bpy.data.meshes.new("Island")
    me.from_pydata(np.stack([-pu, -pv, ph], 1).tolist(), [], tris.tolist())
    uv = np.stack([pu / (2 * shape.HALF_U) + 0.5, pv / (2 * shape.HALF_V) + 0.5], 1)
    me.uv_layers.new(name="UVMap").data.foreach_set("uv", uv[tris.ravel()].astype(np.float32).ravel())
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    ob = bpy.data.objects.new("Island", me)
    bpy.context.collection.objects.link(ob)
    return ob


def cut_shaft(pu, pv, ph, tris):
    """Opens the ground under the chest. The sand drifted against the chest hides the edge."""
    (lu, lv), (turn, half_w, half_d) = shape.LANDING, shape.SHAFT
    around = np.hypot(pu[tris].mean(1) - lu, pv[tris].mean(1) - lv) < 1.0       # the 2 x 2 cells it lies in
    corners = np.unique(tris[around])
    corners = corners[np.hypot(pu[corners] - lu, pv[corners] - lv) > 0.5]
    corners = corners[np.argsort(np.arctan2(pv[corners] - lv, pu[corners] - lu))]
    c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
    rim = [(lu + x * c + z * s, lv - x * s + z * c) for x, z in
           ((-half_w, -half_d), (0, -half_d), (half_w, -half_d), (half_w, half_d), (0, half_d), (-half_w, half_d))]
    n, k = len(corners), len(rim)
    points = [Vector((pu[i], pv[i])) for i in corners] + [Vector(p) for p in rim]
    edges = [(i, (i + 1) % n) for i in range(n)] + [(n + i, n + (i + 1) % k) for i in range(k)]
    _, _, faces, *_ = geometry.delaunay_2d_cdt(points, edges, [], 1, 1e-5)
    ids = np.concatenate([corners, len(pu) + np.arange(k)])
    ring = []
    for f in faces:
        mid = sum((points[i] for i in f), Vector((0, 0))) / 3 - Vector((lu, lv))
        x, z = mid.x * c - mid.y * s, mid.x * s + mid.y * c
        if abs(x) < half_w and abs(z) < half_d:
            continue                                                            # that is the hole itself
        a, b, d = (points[i] for i in f)
        ring.append(ids[list(f if (b - a).cross(d - a) > 0 else f[::-1])])
    ru, rv = np.array(rim, np.float32).T
    return (np.append(pu, ru), np.append(pv, rv), np.append(ph, shape.height(ru, rv)), np.concatenate([tris[~around], ring]))


def paint_terrain(folder, size, palms):
    """Colours the ground by height and steepness, straight into the textures."""
    from PIL import Image
    fbm, ridged, step = shape.fbm, shape.ridged, shape.step
    mix = lambda a, b, f: a + (np.asarray(b, np.float32) - a) * f[..., None]
    rows = 4                                            # done in bands to keep memory down
    band = size // rows
    out = {k: [] for k in ("Albedo", "Normal", "Mask")}
    us = (np.arange(size, dtype=np.float32) + 0.5) / size * 2 * shape.HALF_U - shape.HALF_U
    for row in range(rows):
        lines = np.arange(row * band - 1, (row + 1) * band + 1, dtype=np.float32)       # one spare each side
        vs = shape.HALF_V - (lines + 0.5) / size * 2 * shape.HALF_V
        u, v = np.meshgrid(us, vs)
        du, dv = 2 * shape.HALF_U / size, 2 * shape.HALF_V / size
        h = shape.height(u, v)
        gv, gu = np.gradient(h, dv, du)
        steep = np.hypot(gu, gv)
        big, mid, fine = fbm(u / 9, v / 9, 3, 50), fbm(u / 2.2, v / 2.2, 3, 60), fbm(u / 0.35, v / 0.35, 2, 70)
        crag = ridged(u / 5, v / 5, 4, 80)

        rock = step(steep + 0.35 * mid + 0.25 * (crag - 0.5), 0.72, 1.0) * step(h, 1.8, 3.5)
        green = step(h + 1.1 * mid + 0.7 * big, 1.15, 2.1)
        damp = 1 - step(h + 0.10 * mid, 0.10, 0.42)

        sand = mix(np.full((*u.shape, 3), (0.56, 0.455, 0.300), np.float32), (0.44, 0.35, 0.225), step(big, -0.3, 0.5) * 0.7)
        sand = sand * (1 + 0.16 * fine + 0.10 * mid)[..., None]
        sand = mix(sand, sand * np.array([0.52, 0.50, 0.50], np.float32), damp)
        sand = mix(sand, (0.36, 0.37, 0.26), step(-h, 0.5, 5) * 0.6)
        wrack = np.exp(-((h - 0.62 - 0.12 * big) / 0.055) ** 2) * step(fbm(u / 0.8, v / 0.8, 3, 90), 0.02, 0.30)
        sand = mix(sand, (0.085, 0.060, 0.030), wrack * 0.85)

        grass = mix(np.full((*u.shape, 3), (0.082, 0.128, 0.030), np.float32), (0.205, 0.215, 0.070), step(big + 0.6 * mid, -0.25, 0.55))
        grass = mix(grass, (0.040, 0.075, 0.018), step(fbm(u / 4, v / 4, 4, 100), 0.05, 0.40) * 0.8)
        grass = grass * (1 + 0.55 * fine)[..., None]
        soil = step(fbm(u / 1.3, v / 1.3, 3, 110), 0.18, 0.42)
        grass = mix(grass, (0.150, 0.105, 0.062), soil * 0.55)

        layers = np.sin((h * 1.3 + 2.6 * mid + 3.0 * big) * 2.2) * 0.5 + 0.5
        chips = ridged(u / 1.1, v / 1.1, 3, 130)
        stone = mix(np.full((*u.shape, 3), (0.135, 0.120, 0.102), np.float32), (0.345, 0.310, 0.260), step(0.75 * crag + 0.2 * layers + 0.45 * chips, 0.30, 1.0))
        stone = mix(stone, (0.050, 0.043, 0.036), step(0.30 - crag, 0, 0.16) * 0.7)
        stone = stone * (1 + 0.35 * fine)[..., None]
        moss = step(fbm(u / 3, v / 3, 3, 120) - 0.45 * (steep - 1.0), 0.05, 0.35)
        stone = mix(stone, (0.085, 0.110, 0.038), moss * 0.65)

        color = mix(mix(sand, 0, np.zeros_like(h)) * (1 - green[..., None]) + grass * green[..., None], 0, np.zeros_like(h))
        color = color * (1 - rock[..., None]) + stone * rock[..., None]

        shade = np.ones_like(h)
        for pu, pv in palms:                            # soft shade under each crown
            shade *= 1 - 0.42 * np.exp(-((u - pu) ** 2 + (v - pv) ** 2) / 5.0)
        shade *= 1 - 0.30 * rock * step(0.45 - crag, 0, 0.35)
        color = color * (0.55 + 0.45 * shade)[..., None]

        # Relief too small for the mesh.
        ripples = 0.012 * np.sin((v + 0.9 * mid) * 9 + 1.5 * big) * (1 - green) * step(-h, -0.35, 0.1)
        relief = (1 - rock) * (ripples + 0.018 * fine + green * 0.07 * mid) + rock * (0.85 * crag + 0.03 * layers + 0.16 * chips + 0.04 * fine)
        rv, ru = np.gradient(relief, dv, du)
        n = np.stack([-ru, rv, np.ones_like(h)], -1)                    # rows run down, V runs up
        n /= np.linalg.norm(n, axis=-1, keepdims=True)
        smooth = 0.10 + 0.42 * damp * (1 - rock) + 0.06 * green
        crop = slice(1, -1)
        srgb = np.clip(color, 0, 1)
        srgb = np.where(srgb <= 0.0031308, srgb * 12.92, 1.055 * srgb ** (1 / 2.4) - 0.055)
        to8 = lambda x: (np.clip(x, 0, 1) * 255 + 0.5).astype(np.uint8)
        zero = np.zeros_like(h)
        out["Albedo"].append(to8(srgb)[crop])
        out["Normal"].append(to8(n * 0.5 + 0.5)[crop])
        out["Mask"].append(to8(np.stack([zero, shade, zero, smooth], -1))[crop])
        print("painted band", row + 1, "of", rows, flush=True)
    for name, bands in out.items():
        im = Image.fromarray(np.concatenate(bands))
        if name == "Mask":
            im = im.resize((size // 2, size // 2), Image.BOX)
        im.save(os.path.join(folder, f"Island_{name}.png"), optimize=True)


def paint_detail(folder, size=1024):
    """Seamless close-up grain that is repeated all over the ground."""
    from PIL import Image
    rng = np.random.default_rng(3)
    f = np.fft.fftfreq(size) * size
    r = np.hypot(*np.meshgrid(f, f))

    def grain(lo, hi, power):
        spectrum = np.fft.fft2(rng.normal(size=(size, size))) * ((r >= lo) & (r <= hi)) / np.maximum(r, 1) ** power
        x = np.fft.ifft2(spectrum).real
        return x / x.std()

    pebbles = np.clip(grain(18, 90, 0.4) - 1.5, 0, 1.2)
    height = 0.55 * grain(3, 40, 1.0) + 0.30 * grain(60, 420, 0.3) + 2.2 * pebbles
    tone = 0.5 + 0.045 * grain(2, 30, 0.9) + 0.050 * grain(80, 480, 0.2) - 0.10 * pebbles
    step_m = DETAIL / size
    gv, gu = np.gradient(np.pad(height * 0.0016, 1, mode="wrap"), step_m)
    n = np.stack([-gu, gv, np.ones_like(gu)], -1)[1:-1, 1:-1]
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    to8 = lambda x: (np.clip(x, 0, 1) * 255 + 0.5).astype(np.uint8)
    Image.fromarray(np.repeat(to8(tone)[..., None], 3, -1)).save(os.path.join(folder, "Ground_Detail.png"), optimize=True)
    Image.fromarray(to8(n * 0.5 + 0.5)).save(os.path.join(folder, "Ground_DetailNormal.png"), optimize=True)


# --- Everything together ------------------------------------------------------

if __name__ == "__main__":
    args = kit.parse_args()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    folder = kit.art_folder("Island")

    crowns = build_parts()
    source = kit.make_object("IslandPlants")
    if not args.geometry_only:
        tree, nodes = kit.make_material(source)
        kit.save_textures("IslandPlants", folder, *kit.bake_all(tree, nodes, max(256, args.res // 2), args.ao_samples))
        kit.use_baked_material(source, "IslandPlants", folder)
    copies = Copies(source)
    palms, solids = populate(copies, crowns)
    material = source.data.materials[0] if source.data.materials else None
    bpy.data.objects.remove(source)
    plants = copies.mesh("IslandPlants")
    if material:
        plants.data.materials.append(material)
    collider = build_collider(copies, solids)

    terrain = build_terrain()
    if not args.geometry_only:
        paint_terrain(folder, args.res, palms)
        paint_detail(folder)
        kit.use_baked_material(terrain, "Island", folder)

    bpy.context.view_layer.update()
    for ob in (terrain, plants, collider):
        print(ob.name, "triangles:", len(ob.data.polygons), "size:", tuple(round(d, 1) for d in ob.dimensions))
        kit.export_fbx(ob, os.path.join(folder, ob.name + ".fbx"))
    if not args.geometry_only:
        kit.save_blend("island.blend")
    if args.preview:
        collider.hide_render = True
        sea = bpy.data.meshes.new("Sea")
        sea.from_pydata([(-400, -400, 0), (400, -400, 0), (400, 400, 0), (-400, 400, 0)], [], [(0, 1, 2, 3)])
        blue = bpy.data.materials.new("Sea")
        blue.diffuse_color = (0.02, 0.12, 0.2, 1)
        blue.use_nodes = True
        blue.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.02, 0.12, 0.2, 1)
        sea.materials.append(blue)
        bpy.context.collection.objects.link(bpy.data.objects.new("Sea", sea))
        kit.render_previews(args.preview, (
            ("far", (0, 300, 3), (0, 0, 12), 60),
            ("near", (-14, 66, 3.2), (-6, 0, 6), 24),
            ("beach", (-30, 36, 2.6), (4, 22, 3.2), 24)))
