"""Shared modelling, material and baking code for the raft, the derelict boat, the island, the chest
and the chute under it.

Everything is built from swept shapes that carry a "grain" coordinate, textured with one
procedural material, then baked down to three textures that Unity's URP Lit shader reads.
Blender axes: Z = up, Z = 0 is the waterline.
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
AGE = 0.0                               # 1 = out in the weather for many years. Set before finish().
PLANK, LOG, ROPE, NAIL, PAINT, CLOTH, LEAF, BARK, STONE, OAK, IRON, GLOW = (float(k) for k in range(12))


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    ap = argparse.ArgumentParser()
    ap.add_argument("--res", type=int, default=4096)
    ap.add_argument("--ao-samples", type=int, default=24)
    ap.add_argument("--preview", default="", help="also render preview images to this path")
    ap.add_argument("--geometry-only", action="store_true", help="export the FBX without baking")
    return ap.parse_args(argv)


def art_folder(name):
    path = os.path.join(HERE, "..", "Assets", "Raft", "Art", name)
    os.makedirs(path, exist_ok=True)
    return path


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
          cap_weight=0.6, tone=None):
    """Sweeps a cross-section along a path.

    profile(ring, seg) -> (a, b) offsets in the frame's two axes.
    kind: a material kind, or kind(seg) when it differs around the cross-section.
    tone: 0..1 colour choice within the material; random when left out.
    uv_split: list of (first_seg, last_seg, texel_weight); each becomes one UV island.
    """
    tint, pick = random.random(), random.random()
    tone = pick if tone is None else tone
    kind_of = kind if callable(kind) else lambda seg: kind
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
                M.face(idx, uv, gr, (tint, tone, kind_of(s)))
    if caps and not closed:
        for i, order in ((0, range(segs - 1, -1, -1)), (n - 1, range(segs))):
            order = list(order)
            idx = [base + i * segs + s for s in order]
            uv = [(prof[i][s][0] * cap_weight, prof[i][s][1] * cap_weight) for s in order]
            gr = [grain_fn(along[i], prof[i][s], s / segs) for s in order]
            M.face(idx, uv, gr, (tint, tone, kind_of(0)))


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


def face_kinds():
    corner = 0
    for f in M.faces:
        yield M.info[corner][2]
        corner += len(f)


def make_object(name):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(M.verts, [], M.faces)
    uv = mesh.uv_layers.new(name="UVMap")
    uv.data.foreach_set("uv", np.array(M.uv, np.float32).ravel())
    for layer, data in (("grain", M.grain), ("info", M.info)):
        att = mesh.attributes.new(layer, "FLOAT_VECTOR", "CORNER")
        att.data.foreach_set("vector", np.array(data, np.float32).ravel())
    mesh.validate()
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    mesh.set_sharp_from_angle(angle=math.radians(40))
    rope_edges = {tuple(sorted(e)) for f, i in zip(M.faces, face_kinds()) if i == ROPE
                  for e in zip(f, f[1:] + f[:1])}
    for e in mesh.edges:
        if tuple(sorted(e.vertices)) in rope_edges:
            e.use_edge_sharp = False
    ob = bpy.data.objects.new(name, mesh)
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
    mat = bpy.data.materials.new("Procedural")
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
    is_paint = m("COMPARE", kind, PAINT, 0.1)
    is_cloth = m("COMPARE", kind, CLOTH, 0.1)
    is_leaf = m("COMPARE", kind, LEAF, 0.1)
    is_bark = m("COMPARE", kind, BARK, 0.1)
    is_stone = m("COMPARE", kind, STONE, 0.1)
    is_oak = m("COMPARE", kind, OAK, 0.1)               # wood like any other, only darker
    is_iron = m("COMPARE", kind, IRON, 0.1)
    is_glow = m("COMPARE", kind, GLOW, 0.1)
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
    if AGE:
        # Bleached to silver, with the soft wood washed out from between the rings, and black where water stood.
        silver = N.mix(N.smooth(grain, 0.25, 0.80), (0.330, 0.312, 0.280, 1), (0.105, 0.094, 0.080, 1))
        wood = N.mix(m("MULTIPLY", AGE, N.smooth(streak, 0.25, 0.60, 0.55, 0.92)), wood, silver)
        rot = N.smooth(N.noise(N.vec(m("MULTIPLY", x, 0.9), m("MULTIPLY", y, 7), m("MULTIPLY", z, 7)), 4, 0.6), 0.53, 0.68)
        wood = N.mix(m("MULTIPLY", rot, 0.72 * AGE), wood, (0.030, 0.025, 0.019, 1))
        wood = N.mix(m("MULTIPLY", crack, 0.9), wood, (0.012, 0.009, 0.007, 1))
        wood_h = m("ADD", wood_h, m("ADD", m("MULTIPLY", streak, 0.9 * AGE), m("MULTIPLY", rot, -0.5 * AGE)))

    # --- rope: x counts twists, y is the turn around the rope ---
    strand = m("ABSOLUTE", m("SINE", m("MULTIPLY", m("ADD", m("MULTIPLY", g[0], 3.0), g[1]), math.pi)))
    fuzz = N.noise(N.vec(m("MULTIPLY", x, 26), m("MULTIPLY", g[1], 9), 0.0), 3)
    rope = N.mix(m("MULTIPLY", m("POWER", strand, 0.6), m("ADD", 0.55, m("MULTIPLY", fuzz, 0.7))),
                 (0.085, 0.052, 0.026, 1), (0.56, 0.42, 0.25, 1))
    rope_h = m("ADD", m("MULTIPLY", strand, 1.7), m("MULTIPLY", fuzz, 0.35))

    rust = N.noise(N.vec(m("MULTIPLY", g[1], 300), m("MULTIPLY", g[2], 300), tint), 2)
    nail = N.mix(rust, (0.035, 0.030, 0.028, 1), (0.13, 0.055, 0.025, 1))

    # --- old paint flaking off the wood; red-brown below the waterline ---
    flake = m("ADD", m("MULTIPLY", N.noise(N.vec(m("MULTIPLY", x, 3.2), m("MULTIPLY", y, 22), m("MULTIPLY", z, 22)), 4, 0.62), 0.62),
              m("MULTIPLY", N.noise(N.vec(m("MULTIPLY", x, 0.7), m("MULTIPLY", y, 3), m("MULTIPLY", z, 3)), 2), 0.38))
    coat = N.smooth(flake, 0.468 + 0.030 * AGE, 0.492 + 0.030 * AGE)
    fade = N.noise(N.vec(m("MULTIPLY", x, 1.6), m("MULTIPLY", y, 9), tint), 3)
    top = N.mix(m("GREATER_THAN", tone, 0.5), (0.065, 0.190, 0.215, 1), (0.560, 0.500, 0.385, 1))
    top = N.mix(m("MULTIPLY", fade, 0.55), top, (0.330, 0.375, 0.355, 1))
    coat_color = N.mix(N.smooth(height_z, 0.035, 0.050, 1.0, 0.0), top, (0.170, 0.038, 0.026, 1))
    grime = m("MULTIPLY", N.smooth(blotch, 0.48, 0.72), 0.5)
    if AGE:
        # Chalky, with dirt that rain has washed down it.
        coat_color = N.mix(0.42 * AGE, coat_color, (0.300, 0.300, 0.270, 1))
        place = split(pos)
        drip = N.noise(N.vec(m("MULTIPLY", place[0], 24), m("MULTIPLY", place[1], 24), m("MULTIPLY", place[2], 1.6)), 3)
        grime = m("MAXIMUM", grime, m("MULTIPLY", N.smooth(drip, 0.48, 0.66), 0.62 * AGE))
    coat_color = N.mix(grime, coat_color, (0.060, 0.050, 0.038, 1))
    painted = N.mix(coat, N.mix(0.45, wood, (0.075, 0.062, 0.050, 1)), coat_color)
    paint_h = m("ADD", m("MULTIPLY", coat, 0.9), m("MULTIPLY", wood_h, m("SUBTRACT", 1.0, m("MULTIPLY", coat, 0.75))))

    # --- sailcloth: x/y are metres across the sail ---
    weave = m("MULTIPLY", m("SINE", m("MULTIPLY", g[0], 1500.0)), m("SINE", m("MULTIPLY", g[1], 1500.0)))
    stain = N.noise(N.vec(m("MULTIPLY", g[0], 2.6), m("MULTIPLY", g[1], 1.7), 3.0), 4)
    folds = N.noise(N.vec(m("MULTIPLY", g[0], 9.0), m("MULTIPLY", g[1], 2.0), 9.0), 3)
    cloth = N.mix(N.smooth(stain, 0.34, 0.68), (0.500, 0.440, 0.330, 1), (0.200, 0.165, 0.115, 1))
    seam = N.smooth(m("PINGPONG", g[0], 0.31), 0.0, 0.006, 1.0, 0.0)
    cloth = N.mix(m("MULTIPLY", seam, 0.5), cloth, (0.10, 0.08, 0.055, 1))
    cloth_h = m("ADD", m("MULTIPLY", weave, 0.10), m("ADD", m("MULTIPLY", folds, 3.0), m("MULTIPLY", seam, 0.5)))

    # --- leaves: x runs from stem (0) to tip (1), y across (-1 to 1); tone goes from green to dead ---
    vein = N.smooth(m("ABSOLUTE", g[1]), 0.02, 0.16, 1.0, 0.0)
    ribs = m("PINGPONG", m("MULTIPLY", g[1], 9.0), 1.0)
    patch = N.noise(N.vec(m("MULTIPLY", x, 3.0), m("MULTIPLY", g[1], 1.5), tint), 3)
    green = N.mix(m("ADD", m("MULTIPLY", g[0], 0.55), m("MULTIPLY", patch, 0.45)),
                  (0.060, 0.135, 0.026, 1), (0.215, 0.290, 0.062, 1))
    green = N.mix(m("MULTIPLY", N.smooth(m("ADD", g[0], m("MULTIPLY", patch, 0.3)), 0.85, 1.25), 0.7), green, (0.36, 0.27, 0.10, 1))
    leaf = N.mix(tone, green, N.mix(patch, (0.150, 0.085, 0.036, 1), (0.420, 0.290, 0.140, 1)))
    leaf = N.mix(m("MULTIPLY", vein, 0.45), leaf, (0.36, 0.38, 0.13, 1))
    leaf_h = m("ADD", m("MULTIPLY", ribs, 0.25), m("MULTIPLY", vein, 0.5))

    # --- palm bark: x is metres up the trunk, y/z the cross-section ---
    bark_n = N.noise(N.vec(m("MULTIPLY", g[0], 5.0), m("MULTIPLY", g[1], 26), m("MULTIPLY", g[2], 26)), 4)
    scar = m("PINGPONG", m("ADD", m("MULTIPLY", g[0], 8.5), m("MULTIPLY", warp, 0.8)), 1.0)
    bark = N.mix(N.smooth(bark_n, 0.32, 0.70), (0.120, 0.092, 0.066, 1), (0.330, 0.285, 0.225, 1))
    bark = N.mix(m("MULTIPLY", N.smooth(scar, 0.0, 0.22, 1.0, 0.0), 0.75), bark, (0.060, 0.044, 0.030, 1))
    bark_h = m("ADD", m("MULTIPLY", N.smooth(scar, 0.0, 0.30), 2.6), m("MULTIPLY", bark_n, 1.8))

    # --- stone: grain is simply the position in metres ---
    stone_p = N.vec(g[0], g[1], g[2])
    stone_a = N.noise(stone_p, 6, 0.62)
    stone_b = N.noise(N.vec(m("MULTIPLY", g[0], 7), m("MULTIPLY", g[1], 7), m("MULTIPLY", g[2], 11)), 5, 0.65)
    split_n = N.noise(N.vec(m("MULTIPLY", g[0], 1.3), m("MULTIPLY", g[1], 1.3), m("MULTIPLY", g[2], 2.6)), 4)
    split_l = N.smooth(m("ABSOLUTE", m("SUBTRACT", split_n, 0.5)), 0.002, 0.020, 1.0, 0.0)
    stone = N.mix(N.smooth(stone_a, 0.32, 0.68), (0.120, 0.108, 0.094, 1), (0.330, 0.300, 0.255, 1))
    stone = N.mix(m("MULTIPLY", N.smooth(stone_b, 0.52, 0.72), 0.5), stone, (0.42, 0.40, 0.34, 1))
    stone = N.mix(m("MULTIPLY", split_l, 0.8), stone, (0.045, 0.038, 0.032, 1))
    stone_h = m("ADD", m("ADD", m("MULTIPLY", stone_a, 9.0), m("MULTIPLY", stone_b, 5.0)), m("MULTIPLY", split_l, -5.0))

    # --- rusted iron: grain is the position in metres ---
    pit = N.noise(N.vec(m("MULTIPLY", g[0], 55), m("MULTIPLY", g[1], 55), m("MULTIPLY", g[2], 55)), 4, 0.6)
    scale = N.noise(N.vec(m("MULTIPLY", g[0], 13), m("MULTIPLY", g[1], 13), m("ADD", m("MULTIPLY", g[2], 13), tint)), 3)
    iron = N.mix(N.smooth(m("ADD", m("MULTIPLY", scale, 0.6), m("MULTIPLY", pit, 0.4)), 0.42, 0.60),
                 (0.060, 0.056, 0.054, 1), (0.200, 0.078, 0.030, 1))
    iron = N.mix(tone, iron, (0.004, 0.003, 0.003, 1))  # tone 1 is the dark of a hole
    iron_h = m("ADD", m("MULTIPLY", pit, 1.5), m("MULTIPLY", scale, 0.8))

    # --- lamp glass: x runs from -1 to 1 up the glass, brightest around the flame ---
    glow = N.mix(N.smooth(m("ABSOLUTE", m("ADD", g[0], 0.25)), 0.10, 0.95), (1.000, 0.780, 0.420, 1), (0.900, 0.330, 0.070, 1))

    # --- wet, algae-stained band around the waterline (logs only) ---
    wobble = N.noise(pos, 3)
    level = m("ADD", height_z, m("MULTIPLY", m("SUBTRACT", wobble, 0.5), 0.16))
    wet = m("MULTIPLY", N.smooth(level, 0.05, 0.17, 1.0, 0.0), m("GREATER_THAN", kind, 0.5))
    algae = m("MULTIPLY", m("MULTIPLY", N.smooth(level, -0.12, 0.11, 1.0, 0.0),
                              m("ADD", is_log, m("MULTIPLY", is_paint, 0.8))), 0.55)

    color = N.mix(is_rope, wood, rope)
    color = N.mix(is_nail, color, nail)
    color = N.mix(is_paint, color, painted)
    color = N.mix(is_cloth, color, cloth)
    color = N.mix(is_leaf, color, leaf)
    color = N.mix(is_bark, color, bark)
    color = N.mix(is_stone, color, stone)
    color = N.mix(is_oak, color, N.mix(1.0, wood, (0.56, 0.43, 0.36, 1), "MULTIPLY"))
    color = N.mix(is_iron, color, iron)
    color = N.mix(is_glow, color, glow)
    color = N.mix(algae, color, (0.040, 0.058, 0.022, 1))
    color = N.mix(m("MULTIPLY", wet, 0.55), color, (0.018, 0.014, 0.010, 1))
    rough = m("ADD", 0.72, m("MULTIPLY", fibre, 0.22))
    rough = m("SUBTRACT", rough, m("MULTIPLY", is_nail, 0.25))
    rough = m("SUBTRACT", rough, m("MULTIPLY", wet, 0.45))
    rough = m("SUBTRACT", rough, m("MULTIPLY", is_leaf, 0.22))
    rough = m("SUBTRACT", rough, m("MULTIPLY", is_glow, 0.62))
    # Barnacles crowd the painted planks below the waterline.
    shell_v = N.add("ShaderNodeTexVoronoi")
    N.put(shell_v.inputs["Vector"], pos)
    shell_v.inputs["Scale"].default_value = 62.0
    crowd = m("MULTIPLY", m("MULTIPLY", N.smooth(level, -0.05, 0.10, 1.0, 0.0), is_paint),
              N.smooth(N.noise(N.vec(m("MULTIPLY", x, 4.0), m("MULTIPLY", y, 9), m("MULTIPLY", z, 9)), 3), 0.46, 0.60))
    shell = m("MULTIPLY", N.smooth(shell_v.outputs["Distance"], 0.20, 0.42, 1.0, 0.0), crowd)
    color = N.mix(m("MULTIPLY", shell, 0.9), color, (0.42, 0.40, 0.34, 1))
    rough = m("ADD", rough, m("MULTIPLY", shell, 0.3))

    bare = m("SUBTRACT", 1.0, m("MAXIMUM", m("MAXIMUM", is_rope, is_nail), m("MAXIMUM", is_paint, is_cloth)))
    bare = m("SUBTRACT", bare, m("ADD", is_leaf, m("ADD", is_bark, is_stone)))
    bare = m("SUBTRACT", bare, m("ADD", is_iron, is_glow))
    height = m("ADD", m("MULTIPLY", wood_h, bare), m("MULTIPLY", rope_h, is_rope))
    height = m("ADD", height, m("ADD", m("MULTIPLY", paint_h, is_paint), m("MULTIPLY", cloth_h, is_cloth)))
    height = m("ADD", height, m("ADD", m("MULTIPLY", leaf_h, is_leaf),
                                m("ADD", m("MULTIPLY", bark_h, is_bark), m("MULTIPLY", stone_h, is_stone))))
    height = m("ADD", height, m("MULTIPLY", iron_h, is_iron))
    height = m("ADD", height, m("MULTIPLY", shell, 1.6))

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
    # Barely a metal: Unity's scene has no sky reflections, and pure metal would be black without them.
    # Lamp glass is marked in the same channel; only Chute.shader looks for it.
    metal = m("ADD", is_glow, m("MULTIPLY", is_iron, 0.3))
    return tree, dict(color=color, rough=rough, metal=metal, emit=emit, bsdf=bsdf, out=out, target=target)


def bake_all(tree, n, size, ao_samples, with_metal=False):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.use_denoising = False
    sc.render.bake.margin = max(4, size // 256)
    if sc.world is None:
        sc.world = bpy.data.worlds.new("World")

    def bake(kind, source=None, samples=1, res=size, space="Non-Color"):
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

    half = size // 2
    albedo = bake("EMIT", n["color"], space="sRGB")
    normal = bake("NORMAL", samples=4)
    rough = bake("EMIT", n["rough"], res=half)[..., 0]
    ao = bake("AO", samples=ao_samples, res=half)[..., 0]
    if not with_metal:
        return albedo, normal, rough, ao
    return albedo, normal, rough, ao, bake("EMIT", n["metal"], res=half)[..., 0]


def save_textures(name, folder, albedo, normal, rough, ao, metal=None):
    from PIL import Image, ImageFilter
    ao8 = Image.fromarray((np.clip(ao, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1))
    big = np.asarray(ao8.resize(albedo.shape[:2], Image.BILINEAR), np.float32)[..., None] / 255
    # A little baked cavity shading: gaps between planks stay dark in direct sun too.
    a = albedo * (0.55 + 0.45 * np.clip(big * 1.25, 0, 1))
    to8 = lambda v: (np.clip(v, 0, 1) * 255 + 0.5).astype(np.uint8)
    Image.fromarray(to8(a)).save(os.path.join(folder, name + "_Albedo.png"), optimize=True)
    Image.fromarray(to8(normal)).save(os.path.join(folder, name + "_Normal.png"), optimize=True)
    # URP Lit layout: R = metallic, G = occlusion, A = smoothness.
    zero = np.zeros_like(rough)
    mask = np.dstack([zero if metal is None else metal, np.asarray(ao8, np.float32) / 255, zero, 1 - rough])
    Image.fromarray(to8(mask), "RGBA").save(os.path.join(folder, name + "_Mask.png"), optimize=True)


def use_baked_material(ob, name, folder):
    """Swap in the baked textures so the .blend and preview match what Unity shows."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    t = mat.node_tree
    bsdf = next(x for x in t.nodes if x.type == "BSDF_PRINCIPLED")
    uv = t.nodes.new("ShaderNodeUVMap")
    uv.uv_map = "UVMap"

    def tex(suffix, space):
        node = t.nodes.new("ShaderNodeTexImage")
        node.image = bpy.data.images.load(os.path.join(folder, name + suffix))
        node.image.colorspace_settings.name = space
        t.links.new(uv.outputs[0], node.inputs[0])
        return node

    t.links.new(tex("_Albedo.png", "sRGB").outputs[0], bsdf.inputs["Base Color"])
    nm = t.nodes.new("ShaderNodeNormalMap")
    t.links.new(tex("_Normal.png", "Non-Color").outputs[0], nm.inputs["Color"])
    t.links.new(nm.outputs[0], bsdf.inputs["Normal"])
    inv = t.nodes.new("ShaderNodeMath")
    inv.operation = "SUBTRACT"
    inv.inputs[0].default_value = 1.0
    t.links.new(tex("_Mask.png", "Non-Color").outputs[1], inv.inputs[1])
    t.links.new(inv.outputs[0], bsdf.inputs["Roughness"])
    ob.data.materials.clear()
    ob.data.materials.append(mat)


def export_fbx(obs, path):
    """Writes one object, or a list of them, to a file."""
    obs = obs if isinstance(obs, list) else [obs]
    for other in bpy.context.selected_objects:
        other.select_set(False)
    for ob in obs:
        for name in ("grain", "info"):
            if name in ob.data.attributes:
                ob.data.attributes.remove(ob.data.attributes[name])
        ob.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]
    bpy.ops.export_scene.fbx(
        filepath=path, use_selection=True, object_types={"MESH"},
        apply_scale_options="FBX_SCALE_UNITS", bake_space_transform=True,
        axis_forward="-Z", axis_up="Y", mesh_smooth_type="FACE", use_tspace=False,
        bake_anim=False, path_mode="STRIP")


def save_blend(filename):
    for img in list(bpy.data.images):
        if img.users == 0:
            bpy.data.images.remove(img)
    for mat in list(bpy.data.materials):
        if mat.users == 0:
            bpy.data.materials.remove(mat)
    blend = os.path.join(HERE, filename)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=blend, compress=True)
    bpy.ops.file.make_paths_relative()
    bpy.ops.wm.save_mainfile(compress=True)


def finish(ob, name, args, with_metal=False):
    """Bakes the object's textures and swaps them in."""
    folder = art_folder(name)
    tree, nodes = make_material(ob)
    save_textures(name, folder, *bake_all(tree, nodes, args.res, args.ao_samples, with_metal))
    use_baked_material(ob, name, folder)


def render_previews(path, shots):
    """shots: (name, camera position, look-at point, focal length)"""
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
    for tag, loc, look, lens in shots:
        cam.location = loc
        cam.rotation_euler = (Vector(look) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        cam.data.lens = lens
        sc.render.filepath = f"{root}_{tag}{ext}"
        bpy.ops.render.render(write_still=True)
