"""Draws the map found on the derelict boat and builds the curled sheet it is on.

    python Blender/build_map.py [--res 2048] [--preview out.png]

The coast, hills, palms and skyline on it are those of the real island (island_shape.py), drawn as
seen from the wreck: up on the map is straight towards the island.
Blender axes: the sheet lies on Z = 0 facing up, with the top of the drawing towards -Y.
"""
import math
import os
import random
import sys

import bpy
import numpy as np
from mathutils import noise
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import island_shape as shape
import kit
from kit import M

random.seed(12)
WIDTH, HEIGHT = 0.42, 0.30              # size of the sheet in metres
FRONT = HEIGHT / WIDTH                  # the drawing fills this much of the square texture

# Layout of the drawing, in 0..1 across the width; y runs down from the top edge.
ISLAND_AT, ISLAND_SCALE = (0.525, 0.235), 0.00325       # centre, and widths per metre
WRECK_AT = (0.44, 0.600)
LANDING = (10.0, -36.0)                 # where the cross goes, in island metres
INK, RED = (0.030, 0.017, 0.009), (0.300, 0.026, 0.014)


def on_map(u, v):
    return ISLAND_AT[0] + u * ISLAND_SCALE, ISLAND_AT[1] - v * ISLAND_SCALE


class Pen:
    """A slightly unsteady hand. Coordinates are fractions of the sheet's width."""

    def __init__(self, size):
        self.over = 2
        self.size = size * self.over
        self.image = Image.new("L", (self.size, self.size), 0)
        self.draw = ImageDraw.Draw(self.image)

    def stroke(self, points, width=0.0022, wobble=0.0010, strength=235, closed=False):
        pts = [*points, points[0]] if closed else list(points)
        seed, path, travelled = random.uniform(0, 99), [], 0.0
        for a, b in zip(pts, pts[1:]):
            length = math.hypot(b[0] - a[0], b[1] - a[1])
            n = max(1, int(length / 0.0012))
            for i in range(n):
                f = i / n
                t = (travelled + length * f) * 55
                path.append((a[0] + (b[0] - a[0]) * f + wobble * noise.noise((t, seed, 0)),
                             a[1] + (b[1] - a[1]) * f + wobble * noise.noise((t, seed, 7)), t))
            travelled += length
        path.append((*pts[-1], travelled * 55))
        for (ax, ay, t), (bx, by, _) in zip(path, path[1:]):
            r = width / 2 * (0.92 + 0.45 * noise.noise((t * 0.6, seed, 3))) * self.size
            ax, ay, bx, by = (k * self.size for k in (ax, ay, bx, by))
            self.draw.line((ax, ay, bx, by), fill=strength, width=max(1, round(r * 2)))
            self.draw.ellipse((bx - r, by - r, bx + r, by + r), fill=strength)

    def clear(self, points):
        """Leaves room for something that stands in front."""
        self.draw.polygon([(x * self.size, y * self.size) for x, y in points], fill=0)

    def result(self):
        small = self.image.resize((self.size // self.over,) * 2, Image.LANCZOS)
        return np.asarray(small, np.float32) / 255


def curve(points, steps=24):
    out = []
    for i in range(len(points) - 1):
        p0, p1, p2, p3 = (np.array(points[min(max(i + k, 0), len(points) - 1)], float) for k in (-1, 0, 1, 2))
        for k in range(steps):
            t = k / steps
            out.append(tuple(0.5 * (2 * p1 + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                                    + (3 * p1 - p0 - 3 * p2 + p3) * t ** 3)))
    return [*out, tuple(points[-1])]


def draw_coast(size):
    """Ink along the waterline, then fainter lines further and further out."""
    n = int(size * FRONT)
    x, y = np.meshgrid((np.arange(size) + 0.5) / size, (np.arange(n) + 0.5) / size)
    u, v = (x - ISLAND_AT[0]) / ISLAND_SCALE, (ISLAND_AT[1] - y) / ISLAND_SCALE
    d = shape.inland(u, v)
    gy, gx = np.gradient(d)
    pixels = d / np.maximum(np.hypot(gx, gy), 1e-4)                # distance from the coast
    ink = np.zeros((size, size), np.float32)
    k = size / 2048
    uneven = 1 + 0.5 * shape.fbm(u / 9, v / 9, 2, 200)
    line = np.clip(2.9 * k * uneven + 0.5 - np.abs(pixels), 0, 1) * 0.95
    for i, offset in enumerate((9, 21, 36, 54)):
        line = np.maximum(line, np.clip(1.0 * k * uneven + 0.5 - np.abs(pixels + offset * k), 0, 1) * (0.62 - 0.13 * i))
    line = np.maximum(line, step_hatch(x, y, pixels, k))
    ink[:n] = line
    return ink


def step_hatch(x, y, pixels, k):
    """Short slanted strokes that shade the sea along the coast."""
    stripes = np.abs(((x * 0.35 + y) * 2048 / 9) % 1 - 0.5)
    near = np.where(pixels < 0, np.exp((pixels + 4 * k) / (22 * k)), 0)
    return np.clip((0.17 - stripes) * 9, 0, 1) * np.clip(near, 0, 1) * 0.42


def draw_peak(pen, x, y, width, tall, notch=0.0):
    """A hill as mapmakers drew them: an outline with one side shaded."""
    left = [(x - width / 2, y), (x - width * 0.33, y - tall * 0.35), (x - width * 0.17, y - tall * 0.80), (x - width * 0.05, y - tall)]
    right = [(x - width * 0.05, y - tall), (x + width * 0.05, y - tall * (0.93 - notch)), (x + width * 0.13, y - tall * 0.92),
             (x + width * 0.28, y - tall * 0.42), (x + width / 2, y)]
    pen.clear([*curve(left, 10), *curve(right, 10)])
    pen.stroke(curve(left, 10), 0.0026, 0.0016)
    pen.stroke(curve(right, 10), 0.0032, 0.0016)
    ridge = curve(right, 10)
    for i in range(3, len(ridge) - 3, 2):
        a = ridge[i]
        drop = tall * random.uniform(0.18, 0.40) * (1 - i / len(ridge) * 0.6)
        pen.stroke([(a[0] - 0.001, a[1] + 0.002), (a[0] - drop * 0.30, a[1] + drop)], 0.0013, 0.0008, 190)


def draw_palm(pen, x, y, size, strength=235):
    top = (x + size * 0.18, y - size)
    pen.stroke(curve([(x, y), (x + size * 0.04, y - size * 0.5), top], 8), 0.0019, 0.0006, strength)
    for a in (-2.9, -2.2, -1.45, -0.75, -0.15, 0.35, 2.85):
        reach = size * random.uniform(0.48, 0.62)
        end = (top[0] + math.cos(a) * reach, top[1] + math.sin(a) * reach * 0.62 + reach * 0.32)
        mid = (top[0] + math.cos(a) * reach * 0.55, top[1] + math.sin(a) * reach * 0.62 - reach * 0.10)
        pen.stroke(curve([top, mid, end], 6), 0.0015, 0.0005, strength)


def draw_wreck(pen, x, y, s):
    sheer = [(-1.0, -0.20), (-0.5, 0.02), (0.1, 0.05), (0.6, -0.10), (1.05, -0.42)]
    keel = [(-0.86, 0.26), (-0.3, 0.44), (0.35, 0.42), (0.80, 0.20), (1.05, -0.42)]
    at = lambda px, py: (x + px * s * 0.985 + py * s * 0.17, y + py * s * 0.985 - px * s * 0.17 * -0.5)
    pen.stroke([at(*p) for p in curve(sheer, 10)], 0.0028, 0.0008)
    pen.stroke([at(*p) for p in curve(keel, 10)], 0.0030, 0.0008)
    pen.stroke([at(-1.0, -0.20), at(-0.86, 0.26)], 0.0028, 0.0008)
    for f in (0.35, 0.68):
        pen.stroke([at(a[0] * (1 - f) + b[0] * f, a[1] * (1 - f) + b[1] * f) for a, b in zip(curve(sheer, 10), curve(keel, 10))],
                   0.0014, 0.0008, 190)
    pen.stroke([at(0.18, 0.04), at(0.26, -0.80), at(0.22, -1.42), at(0.30, -1.52)], 0.0032, 0.0008)
    pen.stroke([at(-0.62, -1.42), at(0.82, -0.98)], 0.0024, 0.0008)
    pen.stroke([at(*p) for p in ((-0.60, -1.40), (-0.55, -0.78), (-0.40, -0.92), (-0.28, -0.66), (-0.08, -0.88), (0.06, -0.62),
                                 (0.30, -0.80), (0.46, -0.58), (0.62, -0.76), (0.78, -0.98))], 0.0017, 0.0012)
    pen.stroke([at(0.22, -1.40), at(1.03, -0.42)], 0.0011, 0.0006, 200)
    for row in range(3):
        for k in range(5 - row):
            wx, wy = x + (k - (4 - row) / 2) * s * 0.62, y + s * (0.56 + row * 0.20)
            pen.stroke(curve([(wx - s * 0.22, wy), (wx - s * 0.08, wy - s * 0.07), (wx + s * 0.06, wy + s * 0.02), (wx + s * 0.22, wy - s * 0.04)], 6),
                       0.0014, 0.0006, 190)


def draw_compass(pen, x, y, r):
    ring = lambda rad: [(x + rad * math.cos(a), y + rad * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 49)[:-1]]
    pen.stroke(ring(r * 0.62), 0.0016, 0.0006, closed=True)
    pen.stroke(ring(r * 0.56), 0.0011, 0.0006, closed=True)
    for k in range(8):
        a = k * math.pi / 4 - math.pi / 2
        reach = r if k % 2 == 0 else r * 0.60
        tip = (x + reach * math.cos(a), y + reach * math.sin(a))
        for side in (-1, 1):
            b = a + side * math.pi / 8
            waist = (x + r * 0.20 * math.cos(b), y + r * 0.20 * math.sin(b))
            pen.stroke([tip, waist, (x, y), tip], 0.0015, 0.0004)
            if side > 0:                                # one half of every point is filled in
                for f in np.linspace(0.08, 0.92, 16 if k % 2 == 0 else 8):
                    p = (x + (tip[0] - x) * f, y + (tip[1] - y) * f)
                    e = (waist[0] + (tip[0] - waist[0]) * f, waist[1] + (tip[1] - waist[1]) * f)
                    pen.stroke([p, e], 0.0019, 0.0002)
    n = r * 0.20
    cx, cy = x, y - r * 1.27
    pen.stroke([(cx - n * 0.7, cy + n), (cx - n * 0.7, cy - n), (cx + n * 0.7, cy + n), (cx + n * 0.7, cy - n)], 0.0028, 0.0005)


def draw_skyline(pen, x, y, width):
    """The island's outline as it looks from the wreck, so it can be recognised."""
    distance, angles = 300.0, np.linspace(-0.300, 0.265, 150)
    top = np.full(len(angles), 0.0)
    for r in np.arange(distance - 60, distance + 62, 1.0):
        top = np.maximum(top, (shape.height(np.sin(angles) * r, np.cos(angles) * r - distance) - 0.4) / r)
    line = [(x + (a - angles[0]) / (angles[-1] - angles[0]) * width, y - t * width * 2.0) for a, t in zip(angles, top)]
    pen.stroke(line, 0.0024, 0.0006)
    pen.stroke([(x - width * 0.07, y), (x + width * 1.07, y)], 0.0017, 0.0006)
    for i in range(6, len(line) - 6, 5):
        fall = (y - line[i][1])
        if fall > width * 0.03:
            pen.stroke([(line[i][0], line[i][1] + 0.002), (line[i][0] - fall * 0.16, line[i][1] + fall * random.uniform(0.35, 0.62))],
                       0.0010, 0.0006, 165)
    for f in (0.17, 0.22, 0.68, 0.73, 0.79, 0.84):
        draw_palm(pen, x + width * f, y - 0.001, 0.015, 215)
    for row in range(2):
        for k in range(4):
            wx = x + width * (0.10 + 0.25 * k + 0.1 * row)
            pen.stroke([(wx, y + 0.008 + 0.007 * row), (wx + width * 0.10, y + 0.008 + 0.007 * row)], 0.0011, 0.0010, 150)


def parchment(size):
    """Bare old paper, in linear colour, and how worn it is."""
    x, y = np.meshgrid((np.arange(size) + 0.5) / size, (np.arange(size) + 0.5) / size)
    f = shape.fbm
    cloud, spots, fibre = f(x * 5, y * 5, 5, 300), f(x * 22, y * 22, 4, 310), f(x * 60, y * 320, 2, 320) + f(x * 320, y * 60, 2, 330)
    mix = lambda a, b, t: a + (np.asarray(b, np.float32) - a) * np.clip(t, 0, 1)[..., None]
    paper = mix(np.full((size, size, 3), (0.560, 0.405, 0.215), np.float32), (0.365, 0.225, 0.095), 0.45 + 1.1 * cloud)
    paper = paper * (1 + 0.07 * fibre + 0.14 * spots)[..., None]
    edge = np.minimum(np.minimum(x, 1 - x), np.minimum(y % FRONT, FRONT - y % FRONT)) + 0.018 * cloud
    paper = mix(paper, (0.095, 0.045, 0.016), 0.92 * np.exp(-np.maximum(edge, 0) / 0.021))
    # A mug was once put down on it, and seawater got to one corner.
    ring = np.hypot(x - 0.155, y - 0.150) + 0.004 * spots
    paper = mix(paper, (0.170, 0.085, 0.030), 0.55 * np.exp(-((ring - 0.066) / 0.0040) ** 2) * (0.55 + 1.2 * cloud + 0.4))
    damp = np.hypot((x - 1.02) * 0.9, y - 0.02) + 0.05 * cloud
    paper = mix(paper, (0.250, 0.150, 0.060), 0.55 * shape.step(-damp, -0.24, -0.20))
    paper = mix(paper, (0.120, 0.060, 0.022), 0.60 * np.exp(-((damp - 0.225) / 0.006) ** 2))
    return paper, x, y, cloud, spots, fibre


def creases(x, y, cloud):
    """The sheet has been folded in three across and in half down."""
    lines = np.zeros_like(x)
    for at in (1 / 3, 2 / 3):
        lines = np.maximum(lines, np.exp(-np.abs(x - at - 0.004 * cloud) / 0.0022))
    return np.maximum(lines, np.exp(-np.abs(y % FRONT - FRONT / 2 - 0.004 * cloud) / 0.0022))


def paint(folder, size):
    pen, red = Pen(size), Pen(size)
    hill = lambda u, v, w, h, notch=0.0: draw_peak(pen, *on_map(u, v), w * ISLAND_SCALE, h * ISLAND_SCALE, notch)
    hill(21, 2, 34, 21)
    hill(-47, -4, 18, 11)
    hill(-19, -4, 50, 42, 0.10)
    for u, v in ((-40, -21), (-30, -27), (-8, -22), (2, -17), (15, -14), (27, -12), (37, -4), (45, 4), (52, -3), (-60, 0), (43, 17), (-45, 20)):
        draw_palm(pen, *on_map(u, v), 0.029)
    draw_wreck(pen, *WRECK_AT, 0.046)
    draw_compass(pen, 0.850, 0.560, 0.074)
    draw_skyline(pen, 0.075, 0.590, 0.215)
    inset = 0.028
    for off, w in ((0, 0.0024), (0.008, 0.0011)):
        a, b = inset + off, FRONT - inset - off
        pen.stroke([(a, a), (1 - a, a), (1 - a, b), (a, b)], w, 0.0012, 205, closed=True)

    cross = on_map(*LANDING)
    way = curve([(WRECK_AT[0] + 0.012, WRECK_AT[1] - 0.088), (0.475, 0.470), (0.535, 0.430), (cross[0] + 0.004, cross[1] + 0.028)], 60)
    walked, last = 0.0, way[0]
    dash = [way[0]]
    for p in way[1:]:
        walked += math.hypot(p[0] - last[0], p[1] - last[1])
        last = p
        if walked % 0.017 < 0.0095:
            dash.append(p)
        elif len(dash) > 1:
            red.stroke(dash, 0.0034, 0.0008)
            dash = []
    s = 0.0135
    for sx in (-1, 1):
        red.stroke([(cross[0] - s * sx, cross[1] - s), (cross[0] + s * sx, cross[1] + s)], 0.0068, 0.0016, 250)

    paper, x, y, cloud, spots, fibre = parchment(size)
    fold = creases(x, y, cloud)
    worn = np.clip(1 - 0.65 * fold - 0.35 * shape.step(spots, 0.18, 0.60), 0, 1)
    ink = np.maximum(pen.result(), draw_coast(size))
    paper = paper * (1 + 0.42 * (fold - 0.25 * np.roll(fold, 6, 0)))[..., None]
    for amount, tint in ((ink * worn * (1.0 + 0.2 * fibre), INK), (red.result() * worn * 0.92, RED)):
        paper = paper + (np.array(tint, np.float32) - paper) * np.clip(amount, 0, 1)[..., None]

    paper = np.clip(paper, 0, 1)
    srgb = np.where(paper <= 0.0031308, paper * 12.92, 1.055 * paper ** (1 / 2.4) - 0.055)
    to8 = lambda a: (np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8)
    Image.fromarray(to8(srgb)).save(os.path.join(folder, "Map_Albedo.png"), optimize=True)

    crumple = shape.ridged(x * 7, y * 7, 3, 340)
    relief = (0.0011 * crumple + 0.00010 * fibre + 0.0010 * fold) * size
    gy, gx = np.gradient(relief)
    n = np.stack([-gx * 2.2, gy * 2.2, np.ones_like(gx)], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    Image.fromarray(to8(n * 0.5 + 0.5)).save(os.path.join(folder, "Map_Normal.png"), optimize=True)
    zero = np.zeros_like(x)
    mask = Image.fromarray(to8(np.stack([zero, 1 - 0.25 * fold, zero, 0.16 + 0.05 * cloud], -1)))
    mask.resize((size // 2,) * 2, Image.BOX).save(os.path.join(folder, "Map_Mask.png"), optimize=True)


def build_sheet():
    """A thin closed sheet: the drawing on top, bare paper underneath, corners curling up."""
    cols, rows, thick = 54, 38, 0.0007

    def place(i, j):
        s, t = i / cols, j / rows
        ragged = 0.0032 * noise.noise((s * 13, t * 13, 1)) + 0.0016 * noise.noise((s * 41, t * 41, 2))
        x = (s - 0.5) * WIDTH + (ragged if i in (0, cols) else 0)
        y = (t - 0.5) * HEIGHT + (ragged if j in (0, rows) else 0)
        a, b = abs(2 * s - 1), abs(2 * t - 1)
        z = 0.034 * a ** 5 * (0.35 + 0.65 * b ** 2) + 0.010 * b ** 6
        z += 0.0045 * noise.noise((s * 3.1, t * 2.7, 5))
        fold = min(abs(s - 1 / 3), abs(s - 2 / 3)) * WIDTH
        z += 0.0030 * max(0.0, 1 - fold / 0.030) - 0.0022 * max(0.0, 1 - abs(t - 0.5) * HEIGHT / 0.030)
        return x * (1 - 0.05 * a ** 4), y, z

    first = len(M.verts)
    for off in (thick / 2, -thick / 2):
        for j in range(rows + 1):
            for i in range(cols + 1):
                x, y, z = place(i, j)
                M.verts.append((-x, y, z + off))        # +x on the map is Blender's -X; y runs down the map
    index = lambda i, j, side: first + side * (rows + 1) * (cols + 1) + j * (cols + 1) + i

    def add_quad(idx, uv):
        for tri in ((0, 1, 2), (0, 2, 3)):
            M.face([idx[k] for k in tri], [uv[k] for k in tri], [(0, 0, 0)] * 3, (0, 0, 0))

    for j in range(rows):
        for i in range(cols):
            ring = [(i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j)]
            for side, order in ((0, ring), (1, ring[::-1])):
                # The underside uses the strip of bare paper below the drawing.
                uv = [(a / cols, 1 - b / rows * FRONT) if side == 0 else (a / cols, (1 - FRONT) * 0.96 * (1 - b / rows)) for a, b in order]
                add_quad([index(a, b, side) for a, b in order], uv)
    rim = [(i, 0) for i in range(cols)] + [(cols, j) for j in range(rows)]
    rim += [(i, rows) for i in range(cols, 0, -1)] + [(0, j) for j in range(rows, 0, -1)]
    for a, b in zip(rim, rim[1:] + rim[:1]):
        uv = [(k[0] / cols, 1 - k[1] / rows * FRONT) for k in (a, b, b, a)]
        add_quad([index(*a, 0), index(*b, 0), index(*b, 1), index(*a, 1)], uv)

    mesh = bpy.data.meshes.new("Map")
    mesh.from_pydata(M.verts, [], M.faces)
    mesh.uv_layers.new(name="UVMap").data.foreach_set("uv", np.array(M.uv, np.float32).ravel())
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    mesh.set_sharp_from_angle(angle=math.radians(50))
    ob = bpy.data.objects.new("Map", mesh)
    bpy.context.collection.objects.link(ob)
    return ob


if __name__ == "__main__":
    args = kit.parse_args()
    size = min(args.res, 2048)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    folder = kit.art_folder("Map")
    if not args.geometry_only:
        paint(folder, size)
    sheet = build_sheet()
    kit.export_fbx(sheet, os.path.join(folder, "Map.fbx"))
    if not args.geometry_only:
        kit.use_baked_material(sheet, "Map", folder)
        kit.save_blend("map.blend")
    if args.preview:
        bpy.context.scene.world = bpy.data.worlds.new("World")
        kit.render_previews(args.preview, (("sheet", (0.02, 0.34, 0.42), (0, 0.0, 0), 45),))
