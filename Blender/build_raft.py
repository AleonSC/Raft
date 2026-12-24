"""Builds the wooden raft, bakes its textures and exports it for Unity.

    pip install bpy==5.3.1 numpy pillow
    python Blender/build_raft.py [--res 4096] [--preview out.png]

or, with a normal Blender install:

    blender -b -P Blender/build_raft.py -- --res 4096

Blender axes: X = width, Y = length, Z = up.  Z = 0 is the waterline.
"""
import argparse
import math
import os
import random
import sys

import bpy
import numpy as np
from mathutils import Vector, noise

HERE = os.path.dirname(os.path.abspath(__file__))
ART = os.path.join(HERE, "..", "Assets", "Raft", "Art", "Raft")

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
ap = argparse.ArgumentParser()
ap.add_argument("--res", type=int, default=4096)
ap.add_argument("--ao-samples", type=int, default=24)
ap.add_argument("--preview", default="")
args = ap.parse_args(argv)

random.seed(11)
PLANK, LOG, ROPE, NAIL = 0.0, 1.0, 2.0, 3.0

# --- Raft dimensions (metres) -------------------------------------------------
LOG_COUNT, LOG_SPACING, LOG_RADIUS, LOG_LENGTH = 8, 0.5, 0.235, 5.6
LOG_Z = 0.08
DECK_LENGTH = 4.5
PLANK_COUNT, PLANK_THICK = 24, 0.045
BEAM_Y, BEAM_RADIUS = 2.47, 0.075


class MeshData:
    """Accumulates geometry plus the per-corner data the material needs."""

    def __init__(self):
        self.verts, self.faces = [], []
        self.uv, self.grain, self.info = [], [], []

    def face(self, idx, uv, grain, info):
        self.faces.append(idx)
        self.uv += uv
        self.grain += grain
        self.info += [info] * len(idx)


M = MeshData()


def sweep(centers, frames, profile, kind, grain_fn, uv_split, caps=True, closed=False,
          cap_weight=0.6):
    """Sweeps a cross-section along a path.

    profile(ring, seg) -> (a, b) offsets in the frame's two axes.
    uv_split: list of (first_seg, last_seg, texel_weight); each becomes one UV island.
    """
    rnd = (random.random(), random.random(), kind)
    n = len(centers)
    segs = uv_split[-1][1]
    base = len(M.verts)
    prof = [[profile(i, s) for s in range(segs)] for i in range(n)]
    for i in range(n):
        ax, ay = frames[i]
        for s in range(segs):
            a, b = prof[i][s]
            M.verts.append(tuple(centers[i] + ax * a + ay * b))
    along = [0.0]
    for i in range(1, n + (1 if closed else 0)):
        along.append(along[-1] + (centers[i % n] - centers[i - 1]).length)
    girth = [0.0]
    for s in range(segs):
        p, q = prof[n // 2][s], prof[n // 2][(s + 1) % segs]
        girth.append(girth[-1] + math.hypot(q[0] - p[0], q[1] - p[1]))

    for first, last, w in uv_split:
        for i in range(n if closed else n - 1):
            j = (i + 1) % n
            for s in range(first, last):
                t = (s + 1) % segs
                idx = [base + i * segs + s, base + i * segs + t,
                       base + j * segs + t, base + j * segs + s]
                uv = [(along[i] * w, girth[s] * w), (along[i] * w, girth[s + 1] * w),
                      (along[i + 1] * w, girth[s + 1] * w), (along[i + 1] * w, girth[s] * w)]
                gr = [grain_fn(along[i], prof[i][s], s / segs),
                      grain_fn(along[i], prof[i][t], (s + 1) / segs),
                      grain_fn(along[i + 1], prof[j][t], (s + 1) / segs),
                      grain_fn(along[i + 1], prof[j][s], s / segs)]
                M.face(idx, uv, gr, rnd)
    if caps and not closed:
        for i, order in ((0, range(segs - 1, -1, -1)), (n - 1, range(segs))):
            order = list(order)
            idx = [base + i * segs + s for s in order]
            uv = [(prof[i][s][0] * cap_weight, prof[i][s][1] * cap_weight) for s in order]
            gr = [grain_fn(along[i], prof[i][s], s / segs) for s in order]
            M.face(idx, uv, gr, rnd)


def add_log(x, length, radius, z, axis="Y", y0=0.0, segs=24, rings=30, top_w=0.6, low_w=0.2):
    seed = random.uniform(0, 100)
    bend = random.uniform(-0.02, 0.02)
    taper = random.uniform(-0.07, 0.07)
    centers, frames = [], []
    for i in range(rings):
        t = i / (rings - 1)
        s = (t - 0.5) * length
        off = bend * (1 - (2 * t - 1) ** 2) + 0.008 * noise.noise((s * 0.9, seed, 0))
        if axis == "Y":
            centers.append(Vector((x + off, y0 + s, z)))
            frames.append((Vector((1, 0, 0)), Vector((0, 0, 1))))
        else:
            centers.append(Vector((s, y0 + off, z)))
            frames.append((Vector((0, -1, 0)), Vector((0, 0, 1))))

    def profile(i, s):
        t = i / (rings - 1)
        # Segment 0 starts at the left waterline so the UV seam is never on top.
        a = -s / segs * 2 * math.pi + math.pi
        lump = noise.noise((math.cos(a) * 1.3 + seed, math.sin(a) * 1.3, t * length * 0.8))
        r = radius * (1 + taper * (t - 0.5) + 0.07 * lump)
        end = min(t, 1 - t) * length
        if end < 0.02:
            r *= 0.93                                   # worn, rounded-off saw cut
        return r * math.cos(a), r * math.sin(a)

    pith = (random.uniform(-.2, .2) * radius, random.uniform(-.2, .2) * radius)
    sweep(centers, frames, profile, LOG,
          lambda l, p, _: (l, p[0] - pith[0], p[1] - pith[1]),
          [(0, segs // 2, top_w), (segs // 2, segs, low_w)])


def add_plank(y, width, length, z):
    thick = PLANK_THICK * random.uniform(0.9, 1.1)
    b = 0.007
    hw, ht = width / 2, thick / 2
    # Clockwise seen from +X, starting bottom-left: side, bevel, top, bevel, side, bottom.
    outline = [(-hw, -ht + b), (-hw, ht - b), (-hw + b, ht)]
    outline += [(-hw + b + (width - 2 * b) * k / 4, ht) for k in range(1, 4)]
    outline += [(hw - b, ht), (hw, ht - b), (hw, -ht + b), (hw - b, -ht), (-hw + b, -ht)]
    rings, seed = 18, random.uniform(0, 100)
    yaw, roll = random.uniform(-0.006, 0.006), random.uniform(-0.012, 0.012)
    cx = random.uniform(-0.035, 0.035)
    centers, frames = [], []
    for i in range(rings):
        s = (i / (rings - 1) - 0.5) * length
        sag = 0.004 * noise.noise((s * 0.8, seed, 1))
        centers.append(Vector((cx + s, y + yaw * s, z + sag)))
        frames.append((Vector((0, 1, roll)), Vector((0, -roll, 1))))

    def profile(i, k):
        a, c = outline[k]
        s = i / (rings - 1) * length
        side = 1 if a > 0 else -1
        chip = max(0.0, noise.noise((s * 3.1, seed + side * 7, 2)) - 0.25) * 0.02
        cup = 0.002 * noise.noise((s * 1.7, a * 9 + seed, 3)) if c > 0 else 0
        a -= side * chip * min(1, abs(a) / hw)
        return a, c + cup

    pith = (random.uniform(-0.12, 0.12), -random.uniform(0.02, 0.16))
    sweep(centers, frames, profile, PLANK,
          lambda l, p, _: (l, p[0] - pith[0], p[1] - pith[1]),
          [(0, 8, 1.0), (8, 11, 0.12)])
    return cx, yaw, roll


def add_nail(x, y, z):
    segs, r = 8, random.uniform(0.0075, 0.009)
    centers = [Vector((x, y, z - 0.004)), Vector((x, y, z + 0.0015)), Vector((x, y, z + 0.0028))]
    frames = [(Vector((1, 0, 0)), Vector((0, 1, 0)))] * 3
    rad = [r, r, r * 0.7]
    sweep(centers, frames,
          lambda i, s: (rad[i] * math.cos(s / segs * 2 * math.pi),
                        rad[i] * math.sin(s / segs * 2 * math.pi)),
          NAIL, lambda l, p, _: (l, p[0], p[1]), [(0, segs, 0.6)], cap_weight=1.0)


def add_rope_loop(points, radius=0.017, count=44, segs=7):
    """Closed rope through the given points (Catmull-Rom, evenly resampled)."""
    pts = [Vector(p) for p in points]
    dense = []
    for i in range(len(pts)):
        p0, p1, p2, p3 = (pts[(i + k) % len(pts)] for k in (-1, 0, 1, 2))
        for k in range(12):
            t = k / 12
            dense.append(0.5 * ((2 * p1) + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                                + (3 * p1 - p0 - 3 * p2 + p3) * t ** 3))
    dist = [0.0]
    for i in range(len(dense)):
        dist.append(dist[-1] + (dense[(i + 1) % len(dense)] - dense[i]).length)
    centers, k = [], 0
    for i in range(count):
        d = dist[-1] * i / count
        while dist[k + 1] < d:
            k += 1
        f = (d - dist[k]) / max(dist[k + 1] - dist[k], 1e-9)
        centers.append(dense[k].lerp(dense[(k + 1) % len(dense)], f))
    mid = sum(centers, Vector()) / count
    frames = []
    for i in range(count):
        tan = (centers[(i + 1) % count] - centers[i - 1]).normalized()
        out = centers[i] - mid
        out = (out - tan * out.dot(tan)).normalized()
        frames.append((out, tan.cross(out)))
    # A whole number of twists keeps the strands continuous across the seam.
    pitch = dist[-1] / max(1, round(dist[-1] / 0.075))
    sweep(centers, frames,
          lambda i, s: (radius * math.cos(-s / segs * 2 * math.pi + math.pi),
                        radius * math.sin(-s / segs * 2 * math.pi + math.pi)),
          ROPE, lambda l, p, turn: (l / pitch, turn, 0.0), [(0, segs, 0.55)],
          caps=False, closed=True)


def add_lashing(x, y, log_r, beam_z):
    """Two crossed pairs of rope tying one log to the beam lying across it."""
    r = 0.017
    for direction in (1, -1):
        for strand in (-1, 1):
            shift = strand * r * 1.02
            lift = r * (1.0 if direction > 0 else 2.7)
            reach = BEAM_RADIUS + r
            pts = []
            for k in (-0.75, -0.35, 0.0, 0.35, 0.75):       # over the beam, corner to corner
                dy = direction * k * BEAM_RADIUS * 1.25
                h = math.sqrt(max(0.0, BEAM_RADIUS ** 2 - min(abs(dy), BEAM_RADIUS * .93) ** 2))
                pts.append((x + k * log_r * 1.05, y + dy + shift, beam_z + h + lift))
            for deg in (18, -20, -55, -90, -125, -160, -198):  # down and under the log
                a = math.radians(deg)
                blend = (18 - deg) / 216
                dy = direction * reach * (1 - 2 * blend) * 1.05
                pts.append((x + (log_r + r) * math.cos(a), y + dy + shift,
                            LOG_Z + (log_r + r) * math.sin(a)))
            add_rope_loop(pts, r)


def build_geometry():
    beam_z = LOG_Z + LOG_RADIUS + BEAM_RADIUS * 0.9
    for i in range(LOG_COUNT):
        x = (i - (LOG_COUNT - 1) / 2) * LOG_SPACING
        r = LOG_RADIUS * random.uniform(0.95, 1.03)
        add_log(x, LOG_LENGTH + random.uniform(-0.3, 0.3), r, LOG_Z, y0=random.uniform(-.06, .06))
        for sy in (-1, 1):
            add_lashing(x, sy * BEAM_Y, r, beam_z)
    for sy in (-1, 1):
        add_log(0, LOG_COUNT * LOG_SPACING + 0.25, BEAM_RADIUS, beam_z, axis="X",
                y0=sy * BEAM_Y, segs=14, rings=22, top_w=0.8, low_w=0.3)

    pitch = DECK_LENGTH / PLANK_COUNT
    deck_z = LOG_Z + LOG_RADIUS + PLANK_THICK / 2
    for i in range(PLANK_COUNT):
        y = (i + 0.5) * pitch - DECK_LENGTH / 2
        z = deck_z + random.uniform(-0.004, 0.004)
        width = pitch - random.uniform(0.008, 0.02)
        length = LOG_COUNT * LOG_SPACING + random.uniform(-0.04, 0.1)
        cx, yaw, roll = add_plank(y, width, length, z)
        for x in (-1.75, -0.25, 1.25) if i % 2 else (-1.25, 0.25, 1.75):
            for side in (-1, 1):
                dy = side * width * 0.27
                nx = x + random.uniform(-0.03, 0.03)
                add_nail(nx, y + dy + yaw * (nx - cx), z + PLANK_THICK / 2 + roll * dy)
    print(f"deck top z = {deck_z + PLANK_THICK / 2:.3f} m")


def face_kinds():
    corner = 0
    for f in M.faces:
        yield M.info[corner][2]
        corner += len(f)


def make_object():
    mesh = bpy.data.meshes.new("Raft")
    mesh.from_pydata(M.verts, [], M.faces)
    uv = mesh.uv_layers.new(name="UVMap")
    uv.data.foreach_set("uv", np.array(M.uv, np.float32).ravel())
    for name, data in (("grain", M.grain), ("info", M.info)):
        att = mesh.attributes.new(name, "FLOAT_VECTOR", "CORNER")
        att.data.foreach_set("vector", np.array(data, np.float32).ravel())
    mesh.validate()
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    mesh.set_sharp_from_angle(angle=math.radians(40))
    rope_edges = {tuple(sorted(e)) for f, i in zip(M.faces, face_kinds()) if i == ROPE
                  for e in zip(f, f[1:] + f[:1])}
    for e in mesh.edges:
        if tuple(sorted(e.vertices)) in rope_edges:
            e.use_edge_sharp = False
    ob = bpy.data.objects.new("Raft", mesh)
    bpy.context.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)

    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.mesh.quads_convert_to_tris(quad_method="FIXED", ngon_method="BEAUTY")
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.pack_islands(rotate=True, rotate_method="AXIS_ALIGNED", scale=True,
                            margin_method="FRACTION", margin=3.0 / 4096, shape_method="CONCAVE")
    bpy.ops.object.mode_set(mode="OBJECT")
    return ob


class Nodes:
    """Tiny helper so the wood shader reads like maths instead of node plumbing."""

    def __init__(self, tree):
        self.t = tree

    def add(self, kind, **props):
        n = self.t.nodes.new(kind)
        for k, v in props.items():
            setattr(n, k, v)
        return n

    def put(self, socket, v):
        if isinstance(v, bpy.types.NodeSocket):
            self.t.links.new(v, socket)
        else:
            socket.default_value = v

    def math(self, op, a, b=0.0, c=0.0):
        n = self.add("ShaderNodeMath", operation=op)
        for s, v in zip(n.inputs, (a, b, c)):
            self.put(s, v)
        return n.outputs[0]

    def vec(self, x, y, z):
        n = self.add("ShaderNodeCombineXYZ")
        for s, v in zip(n.inputs, (x, y, z)):
            self.put(s, v)
        return n.outputs[0]

    def smooth(self, v, lo, hi, a=0.0, b=1.0):
        n = self.add("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP")
        for s, x in zip(n.inputs, (v, lo, hi, a, b)):
            self.put(s, x)
        return n.outputs[0]

    def noise(self, p, detail=3.0, rough=0.55):
        n = self.add("ShaderNodeTexNoise")
        self.put(n.inputs["Vector"], p)
        n.inputs["Scale"].default_value = 1.0
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = rough
        return n.outputs[0]

    def mix(self, f, a, b, mode="MIX"):
        n = self.add("ShaderNodeMix", data_type="RGBA", blend_type=mode)
        self.put(n.inputs["Factor"], f)
        self.put([s for s in n.inputs if s.name == "A" and s.type == "RGBA"][0], a)
        self.put([s for s in n.inputs if s.name == "B" and s.type == "RGBA"][0], b)
        return [s for s in n.outputs if s.type == "RGBA"][0]


def make_material(ob):
    mat = bpy.data.materials.new("Raft_Procedural")
    mat.use_nodes = True
    tree = mat.node_tree
    tree.nodes.clear()
    N = Nodes(tree)
    m = N.math

    def split(sock):
        s = N.add("ShaderNodeSeparateXYZ")
        N.put(s.inputs[0], sock)
        return s.outputs

    g = split(N.add("ShaderNodeAttribute", attribute_name="grain").outputs["Vector"])
    info = split(N.add("ShaderNodeAttribute", attribute_name="info").outputs["Vector"])
    pos = N.add("ShaderNodeNewGeometry").outputs["Position"]
    height_z = split(pos)[2]
    tint, tone, kind = info
    is_log = m("COMPARE", kind, LOG, 0.1)
    is_rope = m("COMPARE", kind, ROPE, 0.1)
    is_nail = m("COMPARE", kind, NAIL, 0.1)
    x = m("ADD", g[0], m("MULTIPLY", tint, 61.0))
    y, z = g[1], g[2]

    # --- solid wood: x runs along the grain, y/z are the cross-section ---
    knot_v = N.add("ShaderNodeTexVoronoi")
    N.put(knot_v.inputs["Vector"], N.vec(m("MULTIPLY", x, 1.5), m("MULTIPLY", y, 5), m("MULTIPLY", z, 5)))
    knot_v.inputs["Scale"].default_value = 1.0
    knot = N.smooth(knot_v.outputs["Distance"], 0.04, 0.26, 1.0, 0.0)
    warp = N.noise(N.vec(m("MULTIPLY", x, 0.9), m("MULTIPLY", y, 5), m("MULTIPLY", z, 5)), 2)
    radius = m("SQRT", m("ADD", m("MULTIPLY", y, y), m("MULTIPLY", z, z)))
    radius = m("ADD", radius, m("ADD", m("MULTIPLY", warp, 0.045), m("MULTIPLY", knot, 0.035)))
    ring = m("PINGPONG", m("MULTIPLY", radius, 75.0), 1.0)
    ring = m("POWER", ring, 1.8)
    fibre = N.noise(N.vec(m("MULTIPLY", x, 4.0), m("MULTIPLY", y, 260), m("MULTIPLY", z, 260)), 3)
    streak = N.noise(N.vec(m("MULTIPLY", x, 0.8), m("MULTIPLY", y, 38), m("MULTIPLY", z, 38)), 3)
    blotch = N.noise(N.vec(m("MULTIPLY", x, 1.3), m("MULTIPLY", y, 6), m("MULTIPLY", z, 6)), 3)
    crack_n = N.noise(N.vec(m("MULTIPLY", x, 0.45), m("MULTIPLY", y, 26), m("MULTIPLY", z, 26)), 1.5)
    crack = N.smooth(m("ABSOLUTE", m("SUBTRACT", crack_n, 0.5)), 0.002, 0.012, 1.0, 0.0)
    crack = m("MULTIPLY", crack, N.smooth(blotch, 0.50, 0.60))

    grain = m("ADD", m("MULTIPLY", ring, 0.34),
              m("ADD", m("MULTIPLY", fibre, 0.36), m("MULTIPLY", streak, 0.44)))
    dark = N.mix(tone, (0.105, 0.058, 0.030, 1), (0.120, 0.082, 0.054, 1))
    light = N.mix(tone, (0.360, 0.200, 0.094, 1), (0.375, 0.262, 0.158, 1))
    wood = N.mix(N.smooth(grain, 0.28, 0.88), light, dark)
    grey = N.mix(fibre, (0.140, 0.120, 0.098, 1), (0.340, 0.300, 0.250, 1))
    wood = N.mix(m("MULTIPLY", N.smooth(blotch, 0.40, 0.68), m("ADD", 0.15, m("MULTIPLY", tone, 0.35))),
                 wood, grey)
    wood = N.mix(m("MULTIPLY", knot, 0.75), wood, (0.045, 0.022, 0.012, 1))
    wood = N.mix(m("MULTIPLY", crack, 0.85), wood, (0.018, 0.011, 0.007, 1))
    value = m("ADD", 0.78, m("MULTIPLY", tint, 0.42))
    wood = N.mix(1.0, wood, N.vec(value, value, value), "MULTIPLY")
    wood_h = m("SUBTRACT", m("ADD", m("MULTIPLY", fibre, 0.45), m("MULTIPLY", ring, -0.22)),
               m("ADD", m("MULTIPLY", crack, 1.5), m("MULTIPLY", knot, 0.2)))

    # --- rope: x counts twists, y is the turn around the rope ---
    strand = m("ABSOLUTE", m("SINE", m("MULTIPLY", m("ADD", m("MULTIPLY", g[0], 3.0), g[1]), math.pi)))
    fuzz = N.noise(N.vec(m("MULTIPLY", x, 26), m("MULTIPLY", g[1], 9), 0.0), 3)
    rope = N.mix(m("MULTIPLY", m("POWER", strand, 0.6), m("ADD", 0.55, m("MULTIPLY", fuzz, 0.7))),
                 (0.085, 0.052, 0.026, 1), (0.56, 0.42, 0.25, 1))
    rope_h = m("ADD", m("MULTIPLY", strand, 1.7), m("MULTIPLY", fuzz, 0.35))

    rust = N.noise(N.vec(m("MULTIPLY", g[1], 300), m("MULTIPLY", g[2], 300), tint), 2)
    nail = N.mix(rust, (0.035, 0.030, 0.028, 1), (0.13, 0.055, 0.025, 1))

    # --- wet, algae-stained band around the waterline (logs only) ---
    wobble = N.noise(pos, 3)
    level = m("ADD", height_z, m("MULTIPLY", m("SUBTRACT", wobble, 0.5), 0.16))
    wet = m("MULTIPLY", N.smooth(level, 0.05, 0.17, 1.0, 0.0), m("GREATER_THAN", kind, 0.5))
    algae = m("MULTIPLY", m("MULTIPLY", N.smooth(level, -0.12, 0.11, 1.0, 0.0), is_log), 0.55)

    color = N.mix(is_rope, wood, rope)
    color = N.mix(is_nail, color, nail)
    color = N.mix(algae, color, (0.040, 0.058, 0.022, 1))
    color = N.mix(m("MULTIPLY", wet, 0.55), color, (0.018, 0.014, 0.010, 1))
    rough = m("ADD", 0.72, m("MULTIPLY", fibre, 0.22))
    rough = m("SUBTRACT", rough, m("MULTIPLY", is_nail, 0.25))
    rough = m("SUBTRACT", rough, m("MULTIPLY", wet, 0.45))
    height = m("ADD", m("MULTIPLY", wood_h, m("SUBTRACT", 1.0, m("MAXIMUM", is_rope, is_nail))),
               m("MULTIPLY", rope_h, is_rope))

    bump = N.add("ShaderNodeBump")
    N.put(bump.inputs["Height"], height)
    bump.inputs["Strength"].default_value = 1.0
    bump.inputs["Distance"].default_value = 0.0035
    bsdf = N.add("ShaderNodeBsdfPrincipled")
    N.put(bsdf.inputs["Base Color"], color)
    N.put(bsdf.inputs["Roughness"], rough)
    N.put(bsdf.inputs["Normal"], bump.outputs[0])
    emit = N.add("ShaderNodeEmission")
    out = N.add("ShaderNodeOutputMaterial")
    target = N.add("ShaderNodeTexImage")
    tree.nodes.active = target
    ob.data.materials.append(mat)
    return tree, dict(color=color, rough=rough, emit=emit, bsdf=bsdf, out=out, target=target)


def bake_all(tree, n):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.use_denoising = False
    sc.render.bake.margin = max(4, args.res // 256)
    if sc.world is None:
        sc.world = bpy.data.worlds.new("World")

    def bake(kind, source=None, samples=1, res=args.res, space="Non-Color"):
        img = bpy.data.images.new(kind, res, res, alpha=False, float_buffer=False)
        img.colorspace_settings.name = space
        n["target"].image = img
        if source is not None:
            tree.links.new(source, n["emit"].inputs["Color"])
            tree.links.new(n["emit"].outputs[0], n["out"].inputs["Surface"])
        else:
            tree.links.new(n["bsdf"].outputs[0], n["out"].inputs["Surface"])
        sc.cycles.samples = samples
        bpy.ops.object.bake(type=kind)
        px = np.empty(res * res * 4, np.float32)
        img.pixels.foreach_get(px)
        print("baked", kind, res, flush=True)
        return px.reshape(res, res, 4)[::-1, :, :3]

    half = args.res // 2
    albedo = bake("EMIT", n["color"], space="sRGB")
    normal = bake("NORMAL", samples=4)
    rough = bake("EMIT", n["rough"], res=half)[..., 0]
    ao = bake("AO", samples=args.ao_samples, res=half)[..., 0]
    return albedo, normal, rough, ao


def save_textures(albedo, normal, rough, ao):
    from PIL import Image, ImageFilter
    os.makedirs(ART, exist_ok=True)
    ao8 = Image.fromarray((np.clip(ao, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1))
    big = np.asarray(ao8.resize(albedo.shape[:2], Image.BILINEAR), np.float32)[..., None] / 255
    # A little baked cavity shading: gaps between planks stay dark in direct sun too.
    a = albedo * (0.55 + 0.45 * np.clip(big * 1.25, 0, 1))
    to8 = lambda v: (np.clip(v, 0, 1) * 255 + 0.5).astype(np.uint8)
    Image.fromarray(to8(a)).save(os.path.join(ART, "Raft_Albedo.png"), optimize=True)
    Image.fromarray(to8(normal)).save(os.path.join(ART, "Raft_Normal.png"), optimize=True)
    # URP Lit layout: R = metallic, G = occlusion, A = smoothness.
    zero = np.zeros_like(rough)
    mask = np.dstack([zero, np.asarray(ao8, np.float32) / 255, zero, 1 - rough])
    Image.fromarray(to8(mask), "RGBA").save(os.path.join(ART, "Raft_Mask.png"), optimize=True)


def use_baked_material(ob):
    """Swap in the baked textures so the .blend and preview match what Unity shows."""
    mat = bpy.data.materials.new("Raft")
    mat.use_nodes = True
    t = mat.node_tree
    bsdf = next(x for x in t.nodes if x.type == "BSDF_PRINCIPLED")
    uv = t.nodes.new("ShaderNodeUVMap")
    uv.uv_map = "UVMap"

    def tex(name, space):
        node = t.nodes.new("ShaderNodeTexImage")
        node.image = bpy.data.images.load(os.path.join(ART, name))
        node.image.colorspace_settings.name = space
        t.links.new(uv.outputs[0], node.inputs[0])
        return node

    t.links.new(tex("Raft_Albedo.png", "sRGB").outputs[0], bsdf.inputs["Base Color"])
    nm = t.nodes.new("ShaderNodeNormalMap")
    t.links.new(tex("Raft_Normal.png", "Non-Color").outputs[0], nm.inputs["Color"])
    t.links.new(nm.outputs[0], bsdf.inputs["Normal"])
    inv = t.nodes.new("ShaderNodeMath")
    inv.operation = "SUBTRACT"
    inv.inputs[0].default_value = 1.0
    t.links.new(tex("Raft_Mask.png", "Non-Color").outputs[1], inv.inputs[1])
    t.links.new(inv.outputs[0], bsdf.inputs["Roughness"])
    ob.data.materials.clear()
    ob.data.materials.append(mat)


def export(ob):
    for name in ("grain", "info"):
        ob.data.attributes.remove(ob.data.attributes[name])
    bpy.ops.export_scene.fbx(
        filepath=os.path.join(ART, "Raft.fbx"), use_selection=True, object_types={"MESH"},
        apply_scale_options="FBX_SCALE_UNITS", bake_space_transform=True,
        axis_forward="-Z", axis_up="Y", mesh_smooth_type="FACE", use_tspace=False,
        bake_anim=False, path_mode="STRIP")
    for img in list(bpy.data.images):
        if img.users == 0:
            bpy.data.images.remove(img)
    for mat in list(bpy.data.materials):
        if mat.users == 0:
            bpy.data.materials.remove(mat)
    blend = os.path.join(HERE, "raft.blend")
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=blend, compress=True)
    bpy.ops.file.make_paths_relative()
    bpy.ops.wm.save_mainfile(compress=True)


def render_previews(path):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 40
    sc.cycles.use_denoising = False
    sc.render.resolution_x, sc.render.resolution_y = 1280, 720
    sc.view_settings.view_transform = "AgX"
    sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
    sun.data.energy = 4.0
    sun.data.angle = 0.01
    sun.rotation_euler = (math.radians(48), 0, math.radians(40))
    sc.collection.objects.link(sun)
    sc.world.use_nodes = True
    sc.world.node_tree.nodes["Background"].inputs[0].default_value = (0.45, 0.62, 0.85, 1)
    cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    root, ext = os.path.splitext(path)
    for tag, loc, look, lens in (("hero", (5.2, -5.6, 3.2), (0, 0, 0.1), 38),
                                 ("deck", (0.4, -1.2, 2.0), (0.2, 1.6, 0.36), 24),
                                 ("rope", (1.3, -3.6, 1.1), (0.9, -2.45, 0.35), 40)):
        cam.location = loc
        cam.rotation_euler = (Vector(look) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        cam.data.lens = lens
        sc.render.filepath = f"{root}_{tag}{ext}"
        bpy.ops.render.render(write_still=True)


bpy.ops.wm.read_factory_settings(use_empty=True)
build_geometry()
raft = make_object()
print(f"triangles = {len(raft.data.polygons)}, size = {tuple(round(d, 2) for d in raft.dimensions)}")
tree, nodes = make_material(raft)
save_textures(*bake_all(tree, nodes))
use_baked_material(raft)
export(raft)
if args.preview:
    render_previews(args.preview)
