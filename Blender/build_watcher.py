"""Builds the Watcher's field: every model in it, and where everything stands.

    python Blender/build_watcher.py

Writes to Assets/Raft/Art/Watcher: Field.fbx, Scours.fbx, Sky.fbx and Void.fbx, each a box of loose
models that WatcherSceneBuilder.cs takes meshes out of by name, and Field.json, which says where they
go. The shapes come from watcher_meshes.py and have no textures: the shaders in Assets/Raft/Shaders/Watcher
colour them.

In here x is east, y is north and z is up, in metres, and angles turn left. The field is a square that
joins up with itself: walk SIZE metres in a straight line and you are back. Unity knows the same place
as (x, z, y), so everything is turned half round before it is exported, because the FBX route turns it too.
"""
import json
import math
import os
import random
import sys

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit
import watcher_meshes as gm

# WatcherField.cs and WatcherGame.cs know these too.
SIZE = 500.0
HALF = SIZE / 2
LAMP_COUNT = 10
HOLE = (0.0, -19.0)                     # where the shaft from the island comes out
VOID_GATE_Y = 98.0                      # the maze entrance, metres down the void path
COLOSSUS_AZ = math.radians(24)          # where it hangs, relative to north
COLOSSUS_FAR, COLOSSUS_HANG_Z = 500.0, 62.0

SEED = 11                               # change for a different field
TILES = 5                               # the ground is cut in so many squares each way
SHAFT, LADDER, SPREAD, RUNG = 0.62, 0.38, 0.19, 0.30        # as in build_chute.py, from the shaft's middle
CEILING = 0.34


# --- Ground -------------------------------------------------------------------

def wrap(d):
    """Shortest signed distance on the looping map."""
    return (d + HALF) % SIZE - HALF


def tdist(ax, ay, bx, by):
    return math.hypot(wrap(ax - bx), wrap(ay - by))


def smooth(t, a=0.0, b=1.0):
    t = np.clip((t - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


_K = 2 * math.pi / SIZE
_WAVES = ((2, 1, .5, 2.0), (-1, 3, 1.7, 1.7), (5, 2, 4.0, .9), (3, -6, 2.2, .7),
          (11, 7, 0.0, .28), (-9, 13, 1.0, .24), (17, -4, 2.0, .16))


def ground_raw(x, y):
    """Rolling terrain made only of whole waves per SIZE, so the edges join up."""
    return sum(amp * np.sin(_K * (a * x + b * y) + p) for a, b, p, amp in _WAVES)


GROUND0 = float(ground_raw(0.0, 0.0))


def ground(x, y):
    """Terrain height, flattened around the door."""
    f = smooth(np.hypot(wrap(x), wrap(y)), 7, 34)
    return GROUND0 * (1 - f) + ground_raw(x, y) * f


def ground_normals(x, y, e=.05):
    n = np.stack([ground(x - e, y) - ground(x + e, y), ground(x, y - e) - ground(x, y + e), np.full(np.shape(x), 2 * e)], -1)
    return n / np.linalg.norm(n, axis=-1, keepdims=True)


def maze_rise(y):
    """The maze climbs toward the horizon, so its plan shows from the landing."""
    return 120.0 * np.maximum(0.0, y / 290.0) ** 1.6


def void_ground(y):
    """Floor of the void path: a landing, a long descent, then the plaza."""
    return 25.0 * (1 - smooth(y, 8, 80))


# --- Layout -------------------------------------------------------------------

def make_layout(seed=SEED):
    """Where everything stands."""
    rng = random.Random(seed)

    def far(x, y, pts, d):
        return all(tdist(x, y, p[0], p[1]) >= d for p in pts)

    need = 125.0
    lamps = []
    while len(lamps) < LAMP_COUNT:
        lamps = []
        for _ in range(4000):
            x, y = rng.uniform(-HALF, HALF), rng.uniform(-HALF, HALF)
            if tdist(x, y, 0, 0) > 85 and far(x, y, lamps, need):
                lamps.append((x, y))
                if len(lamps) == LAMP_COUNT:
                    break
        need *= 0.985
    keep = [(0.0, 0.0)] + lamps

    # landmarks: (kind, x, y, rotation)
    marks = []
    for kind, n in (("chain", 4), ("wall", 5), ("poles", 3)):
        for _ in range(n):
            for _ in range(500):
                x, y = rng.uniform(-HALF, HALF), rng.uniform(-HALF, HALF)
                if far(x, y, keep, 30) and far(x, y, [(m[1], m[2]) for m in marks], 60):
                    marks.append((kind, x, y, rng.uniform(0, math.tau)))
                    break
    clear = keep + [(m[1], m[2]) for m in marks]

    trees = []                      # (x, y, scale, rotation, variant)
    groves = [(rng.uniform(-HALF, HALF), rng.uniform(-HALF, HALF)) for _ in range(9)]
    for _ in range(9000):
        if len(trees) >= 270:
            break
        if rng.random() < 0.6:
            g = rng.choice(groves)
            x = wrap(g[0] + rng.gauss(0, 26))
            y = wrap(g[1] + rng.gauss(0, 26))
        else:
            x, y = rng.uniform(-HALF, HALF), rng.uniform(-HALF, HALF)
        if far(x, y, clear, 12) and tdist(x, y, 0, 0) > 26 and far(x, y, trees, 4.5):
            trees.append((x, y, rng.uniform(.75, 1.45), rng.uniform(0, math.tau), rng.randrange(6)))

    rocks = []
    for _ in range(4000):
        if len(rocks) >= 190:
            break
        x, y = rng.uniform(-HALF, HALF), rng.uniform(-HALF, HALF)
        if far(x, y, clear, 9) and far(x, y, trees, 2.5) and far(x, y, rocks, 5):
            rocks.append((x, y, 0.35 + 1.5 * rng.random() ** 2.6, rng.uniform(0, math.tau), rng.randrange(5)))
    trees = [t for t in trees if tdist(t[0], t[1], *HOLE) > 6]
    rocks = [r for r in rocks if tdist(r[0], r[1], *HOLE) > 4]
    return lamps, marks, trees, rocks


def mark_circles(kind, x, y, r):
    """What a landmark is to someone walking into it."""
    c, s = math.cos(r), math.sin(r)
    if kind == "wall":
        pts = [(u * .8 - 4.4, 0, .5) for u in range(12) if u not in (6, 7)]
    elif kind == "chain":
        pts = [(u * 2.6 - 9.1, math.sin(u * 1.1) * 1.2, 1.0) for u in range(8)]
    else:
        pts = [(u * 17.0 - 25.5, 0, .3) for u in range(4)]
    return [(x + c * a - s * b, y + s * a + c * b, q) for a, b, q in pts]


# --- Where things go ----------------------------------------------------------

things, solids = [], []


def euler(x, y, z):
    """Turned about x first, then y, then z."""
    return gm.rot("z", z) @ gm.rot("y", y) @ gm.rot("x", x)


def quaternion(m):
    """Of a turn in here, as Unity writes it down for the same turn over there."""
    w = math.sqrt(max(0.0, 1 + m[0, 0] + m[1, 1] + m[2, 2])) / 2
    x = math.copysign(math.sqrt(max(0.0, 1 + m[0, 0] - m[1, 1] - m[2, 2])) / 2, m[2, 1] - m[1, 2])
    y = math.copysign(math.sqrt(max(0.0, 1 - m[0, 0] + m[1, 1] - m[2, 2])) / 2, m[0, 2] - m[2, 0])
    z = math.copysign(math.sqrt(max(0.0, 1 - m[0, 0] - m[1, 1] + m[2, 2])) / 2, m[1, 0] - m[0, 1])
    return dict(x=round(-x, 5), y=round(-z, 5), z=round(-y, 5), w=round(w, 5))


def put(model, material, parent, at, turned=(0, 0, 0), scale=1.0, shadow=True):
    x, y, z = (float(k) for k in at)
    things.append(dict(model=model, material=material, parent=parent, place=dict(x=round(x, 4), y=round(z, 4), z=round(y, 4)),
                       turn=quaternion(turned if isinstance(turned, np.ndarray) else euler(*turned)),
                       scale=round(float(scale), 4), shadow=shadow))


def tile_at(x, y):
    """The square of ground under a spot, and the spot measured from its middle, on the ground."""
    x, y = wrap(x), wrap(y)
    c = SIZE / TILES
    i, j = int((x + HALF) // c) % TILES, int((y + HALF) // c) % TILES
    return f"Ground {i}{j}", x - (i - TILES // 2) * c, y - (j - TILES // 2) * c, float(ground(x, y))


# --- Models -------------------------------------------------------------------

def add(name, geometry, soft=False, normals=None, uvs=()):
    """A model in the box that is being filled. uvs: lists of two numbers for every vertex, for the shaders."""
    v, faces = geometry
    v = np.asarray(v, float) * (-1, -1, 1)
    me = bpy.data.meshes.new(name)
    me.from_pydata(v.tolist(), [], [f for a in faces for f in np.asarray(a).tolist()])
    me.validate()
    loops = np.zeros(len(me.loops), np.int32)
    me.loops.foreach_get("vertex_index", loops)
    for k, uv in enumerate(uvs):
        layer = me.uv_layers.new(name=f"UV{k}")
        layer.data.foreach_set("uv", np.asarray(uv, np.float32)[loops].ravel())
    me.polygons.foreach_set("use_smooth", np.full(len(me.polygons), soft))
    if normals is not None:
        me.normals_split_custom_set_from_vertices((np.asarray(normals) * (-1, -1, 1)).tolist())
    me.update()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)


def export(filename):
    """Writes the box and empties it."""
    obs = list(bpy.data.objects)
    count = sum(len(p.vertices) - 2 for ob in obs for p in ob.data.polygons)
    kit.export_fbx(obs, os.path.join(kit.art_folder("Watcher"), filename))
    print(f"{filename}: {len(obs)} models, {count} triangles")
    for ob in obs:
        bpy.data.meshes.remove(ob.data)


# --- The field ----------------------------------------------------------------

def add_ground():
    """Squares of ground, one of them with the hole that the player comes out of."""
    c, n = SIZE / TILES, 51
    a = np.linspace(-c / 2, c / 2, n)
    for i in range(TILES):
        for j in range(TILES):
            cx, cy = (i - TILES // 2) * c, (j - TILES // 2) * c
            x, y = (q.ravel() for q in np.meshgrid(a, a, indexing="ij"))
            faces = [gm.grid_faces(n, n)[:, ::-1]]
            if cx == cy == 0:
                mid = np.stack([x[faces[0]].mean(1), y[faces[0]].mean(1)], 1)
                gone = (np.abs(mid[:, 0] - HOLE[0]) < 2) & (np.abs(mid[:, 1] - HOLE[1]) < 1)
                edge = [(-2, -1), (0, -1), (2, -1), (2, 1), (0, 1), (-2, 1)]            # what is left around it
                edge = [int(np.argmin(np.hypot(x - HOLE[0] - p, y - HOLE[1] - q))) for p, q in edge]
                sides, r = 24, SHAFT + .12
                t = np.arange(sides) / sides * math.tau
                first = len(x)
                corner = [math.atan2(y[k] - HOLE[1], x[k] - HOLE[0]) for k in edge]
                x, y = np.append(x, HOLE[0] + r * np.cos(t)), np.append(y, HOLE[1] + r * np.sin(t))
                fan = []
                near = lambda angle: int(np.argmin([abs(math.remainder(q - angle, math.tau)) for q in corner]))
                for k in range(sides):
                    p, q = near(t[k]), near(t[(k + 1) % sides])
                    fan.append([first + k, edge[p], first + (k + 1) % sides])
                    if p != q:
                        fan.append([edge[p], edge[q], first + (k + 1) % sides])
                faces = [faces[0][~gone], np.array(fan)]
            wx, wy = x + cx, y + cy
            add(f"Ground_{i}{j}", (np.stack([x, y, ground(wx, wy)], 1), faces), True, ground_normals(wx, wy))
            put(f"Ground_{i}{j}", "Ground", f"Ground {i}{j}", (0, 0, 0), shadow=False)


def add_hole(rng):
    """The end of the shaft from the island: a rim of field stones, and the top of the ladder."""
    a = np.arange(24) / 24 * math.tau
    ring = lambda r, z: np.stack([r * np.cos(a), r * np.sin(a), np.full(24, z)], 1)
    wall = np.concatenate([ring(SHAFT + .32, -.22), ring(SHAFT + .16, .03), ring(SHAFT + .015, .06), ring(SHAFT + .035, -CEILING - .03)])
    parts = [(wall, [gm.grid_faces(4, 24, True)])]      # its lip covers the edge of the ground
    for k in range(11):
        t = (k + rng.uniform(-.12, .12)) / 11 * math.tau
        r = rng.uniform(.86, .92)
        stone = gm.move(gm.rock(rng, 7), (0, 0, -.25), scale=(rng.uniform(.21, .27), rng.uniform(.26, .31), rng.uniform(.17, .24)))
        parts.append(gm.move(stone, (r * math.cos(t), r * math.sin(t), rng.uniform(.0, .06)), euler(rng.normal(0, .12), rng.normal(0, .12), t)))
    add("HoleRim", gm.join(parts))
    rails = [gm.box(.046, .032, CEILING + .62, (s * SPREAD, -LADDER, (.60 - CEILING - .02) / 2)) for s in (-1, 1)]
    rungs = [gm.tube([(-SPREAD - .012, -LADDER, z), (SPREAD + .012, -LADDER, z)], .0165, 8) for z in (-CEILING + .5 * RUNG, -CEILING + 1.5 * RUNG)]
    add("HoleLadder", gm.join(rails + rungs))
    solids.append((*HOLE, SHAFT + .38))


def add_plants_and_stones(rng, trees, rocks):
    for k in range(6):
        add(f"Tree_{k}", gm.tree(rng), True)
    for k in range(5):
        add(f"Rock_{k}", gm.rock(rng))
    for k in range(4):
        add(f"Grass_{k}", gm.grass_patch(rng))
    for x, y, s, r, k in trees:
        tile, *at = tile_at(x, y)
        put(f"Tree_{k}", "Bark", tile, at, (0, 0, r), s)
        solids.append((x, y, .30 * s))
    for x, y, s, r, k in rocks:
        tile, *at = tile_at(x, y)
        put(f"Rock_{k}", "Stone", tile, at, (0, 0, r), s)
        if s > .55:
            solids.append((x, y, s * .85))
    count = 0
    for _ in range(6000):
        if count >= 520:
            break
        x, y = rng.uniform(-HALF, HALF, 2)
        if tdist(x, y, 0, 0) < 13.5 or math.sin(x * .05 + 1) * math.sin(y * .043 + 2) + rng.normal(0, .35) < 0 or tdist(x, y, *HOLE) < 8.2:
            continue
        tile, *at = tile_at(x, y)
        n = ground_normals(x, y, 2.0)
        put(f"Grass_{count % 4}", "Grass", tile, at, (-n[1] / n[2], n[0] / n[2], 0), rng.uniform(.8, 1.2), shadow=False)
        count += 1


def add_landmarks(rng, marks):
    """So that a second lap is recognisable."""
    add("BigLink", gm.link(3.6, 2.1, .30, 28, 9), True)
    add("Post", gm.tube([(0, 0, -.5), (.03, 0, 3), (.0, .04, 6.6)], [.13, .11, .08], 7), True)
    add("Crossbar", gm.box(1.9, .1, .1))
    for k in range(4):
        add(f"WallStone_{k}", gm.move(gm.rock(rng, 6), (0, 0, -.25), scale=(.62, .50, .62)))
    for n, (kind, x, y, r) in enumerate(marks):
        c, s = math.cos(r), math.sin(r)
        solids.extend(mark_circles(kind, x, y, r))

        def at(u, w, lift=0.0):
            tile, px, py, z = tile_at(x + c * u - s * w, y + s * u + c * w)
            return tile, (px, py, z + lift)
        if kind == "chain":
            for q in range(8):
                tile, p = at(q * 2.6 - 9.1, math.sin(q * 1.1) * 1.2, (.28, .75)[q % 2])
                put("BigLink", "Iron", tile, p, (0 if q % 2 else math.pi / 2 + rng.normal(0, .12), math.pi / 2 + rng.normal(0, .10), r + rng.normal(0, .18)))
        elif kind == "wall":
            for q in range(12):
                for h in range(0 if q in (6, 7) else 2 + int(2.4 * abs(math.sin(q * 1.9 + n)))):
                    tile, p = at(q * .8 - 4.4 + (h % 2) * .35, rng.normal(0, .05), .18 + h * .46)
                    put(f"WallStone_{(q + h) % 4}", "Stone", tile, p, (0, 0, r + rng.normal(0, .15)), rng.uniform(.9, 1.1))
        else:
            for q in range(4):
                tile, p = at(q * 17.0 - 25.5, 0)
                lean = euler(*rng.normal(0, .09, 2), r + math.pi / 2)
                put("Post", "Bark", tile, p, lean)
                put("Crossbar", "Bark", tile, np.array(p) + lean @ (0, 0, 6.0), lean @ euler(0, rng.normal(0, .12), 0))


def add_door(rng):
    add("LampPost", gm.lamp_post(), True)
    add("LampGlass", gm.lamp_glass())
    add("Ball", gm.sphere(20, 32), True)
    slab = gm.lathe([(5.6, -.4), (5.6, .02), (5.45, .07), (3.0, .085), (.001, .09)], 40)
    add("DoorSlab", slab)
    add("DoorFrame", gm.join([gm.box(.20, .26, 2.62, (s * .80, 0, 1.31)) for s in (-1, 1)]
                             + [gm.box(1.98, .32, .22, (0, 0, 2.60)), gm.box(2.14, .38, .08, (0, 0, 2.75)), gm.box(1.5, .30, .10, (0, 0, .09))]))
    leaf = [gm.box(1.38, .07, 2.36, (.69, 0, 1.18))]
    for px, pz, w, h in ((.36, .56, .46, .74), (1.02, .56, .46, .74), (.36, 1.62, .46, 1.02), (1.02, 1.62, .46, 1.02)):
        for s in (-1, 1):
            leaf += [gm.box(w, .03, h, (px, s * .045, pz)), gm.box(w * .72, .03, h * .82, (px, s * .062, pz))]
    add("DoorLeaf", gm.join(leaf))
    add("DoorKnob", gm.join([gm.move(gm.sphere(8, 12, .045), (1.27, s * .10, 1.08)) for s in (-1, 1)]
                            + [gm.tube([(1.27, -.1, 1.08), (1.27, .1, 1.08)], .018, 8)]), True)
    add("DoorPortal", gm.box(1.40, .02, 2.36, (0, 0, 1.31)))
    beam = gm.lathe([(1, 0), (1, .5), (1, 1)], 20)
    add("Beam", (beam[0], beam[1][:1]), True)
    for i in range(LAMP_COUNT):
        a = math.radians(171 - 18 * i)
        at, turned = (3.78 * math.cos(a), 0, .30 + 3.78 * math.sin(a)), (0, math.pi / 2 - a, 0)
        add(f"GlyphStone_{i}", gm.move(gm.rock(rng, 8), (0, 0, -.25), scale=(.60, .30, .66)))
        glyph = gm.glyph(i)
        add(f"Glyph_{i}", gm.join([gm.move(glyph, (0, -.285, 0)), gm.move(glyph, (0, .285, 0))]))
        put(f"GlyphStone_{i}", "Stone", "Door", at, turned)
        put(f"Glyph_{i}", "Glow", "Door", at, turned, shadow=False)
    for s in (-1, 1):
        solids.append((s * 3.75, 0, .75))   # the lowest stones
        solids.append((s * .92, 0, .26))    # door posts


# --- Those who live there -----------------------------------------------------

def add_scours():
    for pose in ("stand", "reach", "crouch", "lunge"):
        v, f, pale, eyes = gm.scour(pose)
        add(f"Scour_{pose}", (v, f), True, uvs=[np.stack([pale, 0 * pale], 1)])
        ball = gm.sphere(6, 8, .0050)
        add(f"ScourEyes_{pose}", gm.join([gm.move(ball, e) for e in eyes]), True)


def add_sky():
    rng = np.random.default_rng(4)
    ring = gm.lathe([(170, -7), (3400, -7)], 64)
    add("FarGround", (ring[0], [ring[1][0][:, ::-1]]))

    # empty chains, some still holding what they held it with
    base = gm.chain(50, 26, 14, 2.6, 12, 5)
    a = np.linspace(.5, 5.6, 22)
    hook = gm.tube(np.stack([15 * np.sin(a), 0 * a, -24 + 15 * np.cos(a)], 1), np.linspace(2.8, .6, 22), 6)
    a = np.linspace(0, 2 * np.pi, 27)[:-1]
    collar = gm.tube(np.stack([12.5 * np.cos(a), 12.5 * np.sin(a), -12 + 3 * np.sin(a)], 1), 2.6, 6, closed=True)
    broken = gm.tube(np.stack([12.5 * np.cos(a[:15]), 12.5 * np.sin(a[:15]), -12 + 5 * np.sin(a[:15])], 1), 2.6, 6)
    kinds = ("plain", "hook", "collar", "broken")
    for name, end in zip(kinds, (None, hook, collar, broken)):
        add(f"SkyChain_{name}", gm.join([base, end]) if end else base, True)
    n = 17
    for i in range(n):
        az = COLOSSUS_AZ + math.radians(20) + (i + rng.uniform(-.28, .28)) / n * math.radians(330)
        d = rng.uniform(430, 1050)
        z = d * math.tan(math.radians(rng.uniform(5, 21)))
        put(f"SkyChain_{kinds[int(rng.integers(4))]}", "SkyChain", "Sky", (-math.sin(az) * d, math.cos(az) * d, z),
            (0, 0, rng.uniform(0, 3)), (d / 640) ** .5, shadow=False)

    # The giant. Its bones move in the shader (WatcherGiant.cs says how): every vertex names up to four,
    # as whole numbers, each with nine tenths of its weight behind the point.
    v, f, names, w = gm.colossus()
    order = np.argsort(-w, 1)[:, :4]
    share = np.take_along_axis(w, order, 1)
    share /= share.sum(1, keepdims=True)
    code = order + .9 * share
    add("Colossus", (v, f), True, uvs=[code[:, :2], code[:, 2:]])
    print("bones:", ", ".join(names))
    up = gm.chain(56, 26, 14, 2.7, 12, 5)       # what it hangs from, measured from the top
    top = up[0][:, 2].max()
    add("ColossusChain", (up[0] - (0, 0, top), up[1]), True)
    az, off = COLOSSUS_AZ, COLOSSUS_FAR + 9.0
    put("ColossusChain", "SkyChain", "Sky", (-math.sin(az) * off, math.cos(az) * off, COLOSSUS_HANG_Z + gm.CHAIN_TOP - 5.4 + top), (0, 0, az), shadow=False)
    print("bone ends:", {k: h for k, (_, h, _) in gm.BONES.items()})

    # the eye: one flat sheet, everything on it is drawn by Eye.shader
    e, el = 1900.0, .90
    size = 2 * e * math.tan(math.radians(34))
    p = np.array([[-.5, 0, -.35], [.5, 0, -.35], [.5, 0, .35], [-.5, 0, .35]]) * size
    add("Eye", (p, [np.array([[0, 1, 2, 3]])]), uvs=[np.array([(0, 0), (1, 0), (1, 1), (0, 1)])])
    put("Eye", "Eye", "Sky", (-math.sin(az) * math.cos(el) * e, math.cos(az) * math.cos(el) * e, math.sin(el) * e), (el, 0, az), shadow=False)


def add_void():
    rng = np.random.default_rng(21)
    slabs = []
    y = -1.5
    while y < 82:       # broken causeway
        length = rng.uniform(1.6, 2.6)
        t = rng.uniform(.5, 1.6)
        m = gm.box(4.1 + rng.uniform(-.3, .7), length - .10, t)
        slope = math.atan(float(void_ground(y + length) - void_ground(y)) / length)
        slabs.append(gm.move(m, (rng.uniform(-.15, .15), y + length / 2, float(void_ground(y + length / 2)) - t / 2),
                             gm.rot("x", slope) @ gm.rot("z", rng.normal(0, .012))))
        y += length
    gy = VOID_GATE_Y
    slabs.append(gm.box(300, 17, 1.0, (0, gy - 8.5, -.52)))         # the plaza
    add("VoidPath", gm.join(slabs))
    put("VoidPath", "Ash", "Void", (0, 0, 0))

    def rise(v):
        return v + np.stack([0 * v[:, 0], 0 * v[:, 0], maze_rise(v[:, 1])], 1)
    a, b = np.meshgrid(np.linspace(0, 300, 40), np.linspace(-150, 150, 3), indexing="ij")
    floor = rise(np.stack([b.ravel(), a.ravel(), 0 * a.ravel() - .02], 1))
    add("MazeFloor", (floor, [gm.grid_faces(40, 3)]))
    put("MazeFloor", "Pit", "Void", (0, gy, 0), shadow=False)
    v, f = gm.maze(rng)
    add("Maze", (rise(v), f))
    put("Maze", "Ash", "Void", (0, gy, 0))
    gate = [gm.box(3.4, 4.2, 25, (s * 5.0, 0, 12.5), .88) for s in (-1, 1)]
    gate += [gm.box(17, 4.8, 3.6, (0, 0, 26.4)), gm.box(20, 3.6, 1.5, (0, 0, 29.2)), gm.box(6.8, 3.0, 2.4, (0, .4, 21.0))]
    add("MazeGate", gm.join(gate))
    put("MazeGate", "Ash", "Void", (0, gy - 1.2, 0))
    for k in range(3):
        add(f"Drift_{k}", gm.rock(rng))
    for i in range(64):
        s = rng.choice((-1, 1))
        put(f"Drift_{i % 3}", "Ash", "Void", (s * rng.uniform(11, 75), rng.uniform(6, 92), rng.uniform(-8, 50)),
            tuple(rng.uniform(0, 6, 3)), rng.uniform(.35, 2.1))


if __name__ == "__main__":
    bpy.ops.wm.read_factory_settings(use_empty=True)
    lamps, marks, trees, rocks = make_layout()
    rng = np.random.default_rng(SEED)
    add_ground()
    add_plants_and_stones(rng, trees, rocks)
    add_landmarks(rng, marks)
    add_door(rng)
    add_hole(rng)
    export("Field.fbx")
    add_scours()
    export("Scours.fbx")
    add_sky()
    export("Sky.fbx")
    add_void()
    export("Void.fbx")

    for x, y in lamps:
        solids.append((x, y, .30))
    field = dict(lamps=[dict(x=round(x, 3), y=round(y, 3)) for x, y in lamps],
                 solids=[dict(x=round(float(x), 3), y=round(float(y), 3), z=round(float(r), 3)) for x, y, r in solids],
                 things=things)
    with open(os.path.join(kit.art_folder("Watcher"), "Field.json"), "w", newline="\n") as out:
        lines = ['"%s": [\n%s\n]' % (k, ",\n".join(json.dumps(e) for e in v)) for k, v in field.items()]
        out.write("{\n%s\n}\n" % ",\n".join(lines))
    print("Field.json:", len(things), "things,", len(solids), "solids")
