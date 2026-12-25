"""Builds the wooden raft, bakes its textures and exports it for Unity.

    pip install bpy==5.3.1 numpy pillow
    python Blender/build_raft.py [--res 4096] [--preview out.png]

or, with a normal Blender install:

    blender -b -P Blender/build_raft.py -- --res 4096

Blender axes: X = width, Y = length, Z = up.  Z = 0 is the waterline.
"""
import math
import os
import random
import sys

import bpy
from mathutils import Vector, noise

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit
from kit import LOG, NAIL, PLANK, add_rope_loop, sweep

random.seed(11)

# --- Raft dimensions (metres) -------------------------------------------------
LOG_COUNT, LOG_SPACING, LOG_RADIUS, LOG_LENGTH = 8, 0.5, 0.235, 5.6
LOG_Z = 0.08
DECK_LENGTH = 4.5
PLANK_COUNT, PLANK_THICK = 24, 0.045
BEAM_Y, BEAM_RADIUS = 2.47, 0.075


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


args = kit.parse_args()
bpy.ops.wm.read_factory_settings(use_empty=True)
build_geometry()
raft = kit.make_object("Raft")
print(f"triangles = {len(raft.data.polygons)}, size = {tuple(round(d, 2) for d in raft.dimensions)}")
if not args.geometry_only:
    kit.finish(raft, "Raft", args)
kit.export_fbx(raft, os.path.join(kit.art_folder("Raft"), "Raft.fbx"))
if not args.geometry_only:
    kit.save_blend("raft.blend")
if args.preview:
    kit.render_previews(args.preview, (
        ("hero", (5.2, -5.6, 3.2), (0, 0, 0.1), 38),
        ("deck", (0.4, -1.2, 2.0), (0.2, 1.6, 0.36), 24),
        ("rope", (1.3, -3.6, 1.1), (0.9, -2.45, 0.35), 40)))
