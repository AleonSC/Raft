"""Builds the shaft under the chest and the ladder in it, bakes textures and exports for Unity.

    python Blender/build_chute.py [--res 2048] [--preview out.png]

Writes ChuteTop.fbx (the boards between the chest and the shaft, and the top of the ladder; origin at
the chest's) and ChutePiece.fbx, one length of shaft that Unity stacks (origin at the middle of the
chest, level with the piece's top). Turned upside down it still fits, rung for rung: Chute.cs does that
halfway down. Laid out like build_chest.py, but standing upright: only the boards at the top lean with
the chest.
"""
import math
import os
import random
import sys

import bpy
import bmesh                            # only importable once bpy is loaded
from mathutils import Matrix, Vector, noise

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_chest as box
import kit
from build_chest import DEPTH, HEIGHT, PITCH, ROLL, WALL, WIDTH, U, way
from kit import GLOW, IRON, PLANK, STONE, M, sweep

random.seed(23)

# Chute.cs and RaftSceneBuilder know these too.
RADIUS, AXIS = 0.62, -0.22              # of the shaft; its middle is a little in front of the chest's
CEILING = 0.34                          # how far below the chest the first piece starts
PIECE = 3.6
LAMP = (-0.46, -0.90, AXIS)             # the flame

LADDER, SPREAD, RUNG = 0.16, 0.19, 0.30
PIECE_AT, TOP_AT = Vector((0, 0, 0)), Vector((0, 0, 20))

stone_verts = set()


def around(a, r, y):
    return U(r * math.cos(a), y, AXIS + r * math.sin(a))


# --- One length of shaft ------------------------------------------------------

def add_stone(a0, a1, y0, y1):
    """The face of one stone, its edges bent back into the joint."""
    seed, lies = random.uniform(0, 90), random.uniform(-0.014, 0.010)
    lean = random.uniform(-0.010, 0.010), random.uniform(-0.007, 0.007)
    off = Vector([random.uniform(0, 40) for _ in range(3)])
    first = len(M.verts)
    spans = (0.0, 0.10, 0.90, 1.0), (0.0, 0.15, 0.85, 1.0)
    uv, grain = [], []
    for j, fy in enumerate(spans[1]):
        for i, fa in enumerate(spans[0]):
            rim = (i in (0, 3)) + (j in (0, 3))
            pull = 0.0 if rim else 0.10
            a = a0 + (a1 - a0) * (fa + (random.uniform(-0.05, 0.05) if not rim else 0))
            y = y0 + (y1 - y0) * (fy + (random.uniform(-0.05, 0.05) if not rim else 0))
            r = RADIUS + lies + lean[0] * (fa - 0.5) * 2 + lean[1] * (fy - 0.5) * 2 + 0.008 * noise.noise((a * 5, y * 7, seed)) - pull * 0.05
            r += (0.0, 0.026, 0.034)[rim]
            M.verts.append(tuple(around(a, r, y)))
            uv.append((a * RADIUS, y))
            grain.append(tuple(Vector((a * RADIUS, y, r)) * 1.2 + off))
    stone_verts.update(range(first, len(M.verts)))
    info = (random.random(), random.random(), STONE)
    for j in range(3):
        for i in range(3):
            ring = [j * 4 + i, j * 4 + i + 1, j * 4 + i + 5, j * 4 + i + 4]
            M.face([first + k for k in ring], [uv[k] for k in ring], [grain[k] for k in ring], info)


def add_wall():
    courses = 15
    cuts = [0.0]
    for _ in range(courses):
        cuts.append(cuts[-1] + random.uniform(0.82, 1.18))
    cuts = [-PIECE * c / cuts[-1] for c in cuts]
    joint = 0.005
    turn = 0.0
    for top, bottom in zip(cuts, cuts[1:]):
        n = random.choice((10, 11, 12))
        turn += random.uniform(0.35, 0.65) * math.tau / n
        ends = [turn + (k + random.uniform(-0.16, 0.16)) * math.tau / n for k in range(n)]
        for a0, a1 in zip(ends, ends[1:] + [ends[0] + math.tau]):
            add_stone(a0 + joint / RADIUS, a1 - joint / RADIUS, bottom + joint, top - joint)
    # Nothing but dark behind the joints.
    n, r = 14, RADIUS + 0.045
    for k in range(n):
        a = k / n * math.tau
        out = way(-math.cos(a), 0, -math.sin(a))
        half = r * math.tan(math.pi / n) + 0.01
        slab = [(-half, -0.02), (-half, 0.0), (half, 0.0), (half, -0.02)]
        ends = [around(a, r, 0.0), around(a, r, -PIECE)]
        sweep(ends, [((ends[1] - ends[0]).normalized().cross(out), out)] * 2, lambda i, s: slab[s], IRON,
              lambda l, p, _: (l, p[0], k), [(0, 4, 0.02)], cap_weight=0.02, tone=1.0)


def add_rails(y0, y1, rings):
    c, w, d = 0.006, 0.023, 0.016
    section = [(-w, -d + c), (-w, d - c), (-w + c, d), (w - c, d), (w, d - c), (w, -d + c), (w - c, -d), (-w + c, -d)]
    for side in (-1, 1):
        seed, pith = random.uniform(0, 90), random.uniform(-0.05, 0.05)

        def profile(i, s):
            worn = 0 if i in (0, rings - 1) else 0.0025 * noise.noise((i * 0.9, s * 0.7, seed))
            return section[s][0] + worn, section[s][1] + worn

        centers = [U(side * SPREAD, y0 + (y1 - y0) * i / (rings - 1), LADDER) for i in range(rings)]
        sweep(centers, [(way(0, 0, 1), way(1, 0, 0))] * rings, profile, PLANK,
              lambda l, p, _: (l, p[0] - pith, p[1] + 0.05), [(0, 8, 1.3)], tone=random.uniform(0.2, 0.6))


def add_rung(y):
    seed, n = random.uniform(0, 90), 8
    y += random.uniform(-0.006, 0.006)
    ends = SPREAD + 0.012
    # Trodden thinner in the middle.
    xs = (-ends, -SPREAD * 0.75, 0.0, SPREAD * 0.75, ends)
    thin = (1.0, 1.0, 0.86, 1.0, 1.0)
    sweep([U(x, y, LADDER) for x in xs], [(way(0, 1, 0), way(0, 0, 1))] * 5,
          lambda i, s: (0.0165 * thin[i] * math.sin(s / n * math.tau) + 0.001 * noise.noise((i, s * 0.8, seed)),
                        0.0165 * math.cos(s / n * math.tau)),
          PLANK, lambda l, p, _: (l, p[0], p[1] + 0.02), [(0, n, 1.5)], tone=random.uniform(0.0, 0.5))


def add_bar(points, half, across):
    """A square iron bar through the points."""
    square = [(-half, -half), (-half, half), (half, half), (half, -half)]
    frames = []
    for i in range(len(points)):
        along = (points[min(i + 1, len(points) - 1)] - points[max(i - 1, 0)]).normalized()
        frames.append((across, along.cross(across).normalized()))
    sweep(points, frames, lambda i, s: square[s], IRON, lambda l, p, _: (l, p[0], p[1]), [(0, 4, 0.8)], tone=0.0)


def add_brackets():
    """Iron that holds the ladder to the wall and covers the joint between two pieces."""
    for side in (-1, 1):
        x = side * SPREAD
        half = 0.030, 0.021
        collar = [(-half[0], -half[1]), (-half[0], half[1]), (half[0], half[1]), (half[0], -half[1])]
        sweep([U(x, 0.028, LADDER), U(x, -0.028, LADDER)], [(way(0, 0, 1), way(1, 0, 0))] * 2, lambda i, s: collar[s], IRON,
              lambda l, p, _: (l, p[0], p[1]), [(0, 4, 1.0)], tone=0.0)
        wall = AXIS + math.sqrt(RADIUS ** 2 - x ** 2)
        add_bar([U(x, 0, LADDER + 0.02), U(x, 0, wall + 0.05)], 0.010, way(1, 0, 0))


def add_lathe(middle, line, kind, n=12, grain=None):
    """Turns a (height, radius) line around the upright through the middle."""
    sweep([middle + way(0, h, 0) for h, _ in line], [(way(1, 0, 0), way(0, 0, 1))] * len(line),
          lambda i, s: (max(line[i][1], 0.001) * math.cos(s / n * math.tau), max(line[i][1], 0.001) * math.sin(s / n * math.tau)),
          kind, grain or (lambda l, p, _: (l, p[0], p[1])), [(0, n, 1.0)], tone=0.0)


def add_lamp():
    x, y, z = LAMP
    flame = U(x, y, z)
    # The glass is wider than what holds it, so that the lamps far below and above still show.
    glass = [(0.052 * math.sin(a), 0.050 * math.cos(a)) for a in (-1.0, -0.7, -0.35, 0.0, 0.35, 0.7, 1.0)]
    add_lathe(flame, glass, GLOW, grain=lambda l, p, _: (l / 0.055 - 1, 0.0, 0.0))
    add_lathe(flame, [(-0.066, 0.022), (-0.062, 0.032), (-0.044, 0.032), (-0.038, 0.024)], IRON)
    add_lathe(flame, [(0.038, 0.024), (0.042, 0.034), (0.050, 0.034), (0.074, 0.018), (0.076, 0.012), (0.096, 0.010), (0.098, 0.004)], IRON)
    for k in range(4):
        a = (k + 0.5) * math.tau / 4
        side = way(math.cos(a), 0, math.sin(a))
        add_bar([flame + side * r + way(0, h, 0) for h, r in ((-0.052, 0.030), (-0.030, 0.049), (0.0, 0.056), (0.030, 0.049), (0.046, 0.032))], 0.0026, way(-math.sin(a), 0, math.cos(a)))
    wall = -math.sqrt(RADIUS ** 2 - (z - AXIS) ** 2)
    add_bar([U(wall - 0.03, y + 0.135, z), U(x - 0.02, y + 0.135, z), U(x, y + 0.127, z), U(x, y + 0.094, z)], 0.0055, way(0, 0, 1))
    add_bar([U(wall - 0.03, y + 0.030, z), U(wall + 0.035, y + 0.075, z), U(x - 0.045, y + 0.132, z)], 0.0045, way(0, 0, 1))


# --- What joins it to the chest -----------------------------------------------

lie = Matrix.Rotation(math.radians(PITCH), 3, "X") @ Matrix.Rotation(math.radians(ROLL), 3, "Z")


def add_top():
    first = len(M.verts)
    box.add_walls(3, -HEIGHT)
    for i in range(first, len(M.verts)):                    # leaning like the chest above
        b = Vector(M.verts[i]) - box.at
        p = lie @ Vector((-b.x, b.z, -b.y))
        M.verts[i] = tuple(U(*p))

    # A ceiling of boards, let into those walls all round.
    y, thick, far = -CEILING + 0.005, 0.05, RADIUS + 0.12

    def edge(x, z):
        """Where the walls' middle line crosses the ceiling."""
        p = lie @ Vector((x * (WIDTH - WALL) / 2, 0, z * (DEPTH - WALL) / 2))
        down = lie @ Vector((0, 1, 0))
        return p + down * ((y - p.y) / down.y)

    def boards(z0, z1, count, x0, x1):
        w = (z1 - z0) / count
        for k in range(count):
            z = z0 + (k + 0.5) * w
            box.add_plank(U(x0, y, z), U(x1, y, z), way(0, -1, 0), w + 0.004, thick)

    front, back, left, right = edge(0, -1).z, edge(0, 1).z, edge(-1, 0).x, edge(1, 0).x
    boards(AXIS - far, front, 4, -far, far)
    boards(back, AXIS + far, 2, -far, far)
    boards(front, back, 4, -far, left)
    boards(front, back, 4, right, far)

    add_rails(HEIGHT + 0.02, -CEILING, 4)
    for k in (1, 0):
        add_rung(-CEILING + (k + 0.5) * RUNG)


# --- Everything together ------------------------------------------------------

def face_inwards(ob):
    """The wall is seen from the inside, which Blender cannot know."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.verts.ensure_lookup_table()
    middle = -AXIS
    wrong = [f for f in bm.faces if f.verts[0].index in stone_verts and
             f.normal.dot(Vector((0, middle, 0)) - Vector((f.calc_center_median().x, f.calc_center_median().y, 0))) < 0]
    bmesh.ops.reverse_faces(bm, faces=wrong)
    bm.to_mesh(ob.data)
    bm.free()


def split_top(ob):
    top = ob.copy()
    top.data = ob.data.copy()
    top.name = top.data.name = "ChuteTop"
    bpy.context.collection.objects.link(top)
    for target, keep_top, moved in ((ob, False, PIECE_AT), (top, True, TOP_AT)):
        bm = bmesh.new()
        bm.from_mesh(target.data)
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if (v.co.z > 10) != keep_top], context="VERTS")
        bmesh.ops.translate(bm, verts=bm.verts, vec=-moved)
        bm.to_mesh(target.data)
        bm.free()
    return top


if __name__ == "__main__":
    args = kit.parse_args()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    folder = kit.art_folder("Chute")
    box.at = PIECE_AT
    add_wall()
    add_rails(0.0, -PIECE, 9)
    for k in range(round(PIECE / RUNG)):
        add_rung(-(k + 0.5) * RUNG)
    add_brackets()
    add_lamp()
    box.at = TOP_AT
    add_top()
    piece = kit.make_object("ChutePiece")
    face_inwards(piece)
    if not args.geometry_only:
        args.res = min(args.res, 2048)
        # Shade it as part of an endless shaft, but only by what is close: the shader does the rest.
        bpy.context.scene.world = bpy.data.worlds.new("World")
        bpy.context.scene.world.light_settings.distance = 0.35
        more = [piece.copy() for _ in range(2)]
        for ob, y in zip(more, (PIECE, -PIECE)):
            bpy.context.collection.objects.link(ob)
            ob.data = piece.data.copy()
            ob.location.z = y
            ob.select_set(False)
        kit.finish(piece, "Chute", args, with_metal=True)
        for ob in more:
            bpy.data.objects.remove(ob)
    top = split_top(piece)
    for ob in (piece, top):
        print(ob.name, "triangles:", sum(len(p.vertices) - 2 for p in ob.data.polygons))
        kit.export_fbx(ob, os.path.join(folder, ob.name + ".fbx"))
    top.location.z = CEILING
    if not args.geometry_only:
        kit.save_blend("chute.blend")
