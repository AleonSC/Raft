"""Geometry for the Watcher's field, numpy only. Every function returns (verts, [face arrays]).

From the first Escape The Watcher, which ran inside Blender (tools/etw_meshes.py in its repository).
"""
import math

import numpy as np

V = lambda *a: np.array(a, float)


# ---------------------------------------------------------------- basics
def join(parts):
    vs, fs, n = [], [], 0
    for v, f in parts:
        vs.append(v)
        fs += [a + n for a in f if len(a)]
        n += len(v)
    by = {}
    for a in fs:
        by.setdefault(a.shape[1], []).append(a)
    return np.concatenate(vs), [np.concatenate(a) for a in by.values()]


def move(m, loc=(0, 0, 0), rot=None, scale=1.0):
    v = m[0] * np.asarray(scale, float)
    if rot is not None:
        v = v @ np.asarray(rot).T
    return v + np.asarray(loc, float), m[1]


def rot(axis, a):
    c, s = math.cos(a), math.sin(a)
    return np.array({"x": [[1, 0, 0], [0, c, -s], [0, s, c]], "y": [[c, 0, s], [0, 1, 0], [-s, 0, c]],
                     "z": [[c, -s, 0], [s, c, 0], [0, 0, 1]]}[axis])


def box(sx, sy, sz, loc=(0, 0, 0), taper=1.0):
    v = np.array([[x, y, z] for z in (-.5, .5) for x, y in ((-.5, -.5), (.5, -.5), (.5, .5), (-.5, .5))])
    v[4:, :2] *= taper
    f = np.array([[3, 2, 1, 0], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]])
    return v * (sx, sy, sz) + np.asarray(loc, float), [f]


def grid_faces(n, m, wrap_m=False):
    """Quads for an n x m grid of vertices (row-major)."""
    i, j = np.meshgrid(np.arange(n - 1), np.arange(m if wrap_m else m - 1), indexing="ij")
    i, j = i.ravel(), j.ravel()
    k = (j + 1) % m
    return np.stack([i * m + j, i * m + k, (i + 1) * m + k, (i + 1) * m + j], 1)


def lathe(profile, sides=12):
    a = np.arange(sides) / sides * 2 * np.pi
    v = np.array([[r * c, r * s, z] for r, z in profile for c, s in zip(np.cos(a), np.sin(a))])
    f = [grid_faces(len(profile), sides, True)]
    for row, flip in ((0, True), (len(profile) - 1, False)):
        if profile[row][0] > 1e-4:
            ring = row * sides + np.arange(sides)
            f.append((ring[::-1] if flip else ring)[None])
    return v, f


def frames(p):
    """Parallel-transported normals along a polyline."""
    t = np.gradient(p, axis=0)
    t /= np.linalg.norm(t, axis=1)[:, None] + 1e-9
    n = np.zeros_like(p)
    a = V(0, 0, 1) if abs(t[0, 2]) < .9 else V(1, 0, 0)
    n[0] = np.cross(t[0], a)
    n[0] /= np.linalg.norm(n[0])
    for i in range(1, len(p)):
        q = n[i - 1] - t[i] * (n[i - 1] @ t[i])
        n[i] = q / (np.linalg.norm(q) + 1e-9)
    return n, np.cross(t, n)


def tube(p, r, sides=6, closed=False):
    p = np.asarray(p, float)
    r = np.broadcast_to(np.asarray(r, float), (len(p),))
    n, b = frames(p)
    a = np.arange(sides) / sides * 2 * np.pi
    v = p[:, None] + r[:, None, None] * (np.cos(a)[None, :, None] * n[:, None] + np.sin(a)[None, :, None] * b[:, None])
    f = grid_faces(len(p), sides, True)
    if closed:
        L = (len(p) - 1) * sides
        j = np.arange(sides)
        k = (j + 1) % sides
        f = np.concatenate([f, np.stack([L + j, L + k, k, j], 1)])
    return v.reshape(-1, 3), [f]


def sphere(n=16, m=24, r=1.0):
    prof = [(max(1e-5, r * math.sin(math.pi * i / n)), -r * math.cos(math.pi * i / n)) for i in range(n + 1)]
    v, f = lathe(prof, m)
    return v, f[:1]


# ---------------------------------------------------------------- props
def link(L, W, r, seg=14, sides=5):
    """One chain link, long axis Z, centred."""
    h, w = L / 2 - W / 2, W / 2 - r
    k = seg // 2
    a = np.linspace(0, np.pi, k)
    top = np.stack([w * np.cos(a), 0 * a, h + w * np.sin(a)], 1)
    bot = np.stack([-w * np.cos(a), 0 * a, -h - w * np.sin(a)], 1)
    p = np.concatenate([top, bot])
    # closed loop: tangents by hand so the seam is clean
    t = np.roll(p, -1, 0) - np.roll(p, 1, 0)
    t /= np.linalg.norm(t, axis=1)[:, None]
    b = np.tile(V(0, 1, 0), (len(p), 1))
    n = np.cross(b, t)
    s = np.arange(sides) / sides * 2 * np.pi
    v = p[:, None] + r * (np.cos(s)[None, :, None] * n[:, None] + np.sin(s)[None, :, None] * b[:, None])
    f = grid_faces(len(p), sides, True)
    q = (len(p) - 1) * sides
    j = np.arange(sides)
    k = (j + 1) % sides
    return v.reshape(-1, 3), [np.concatenate([f, np.stack([q + j, q + k, k, j], 1)])]


def chain(count, L, W, r, seg=14, sides=5):
    """Hanging chain, lowest point at z=0."""
    one = link(L, W, r, seg, sides)
    pitch = L - 2 * r
    return join([move(one, (0, 0, L / 2 + i * pitch), rot("z", (i % 2) * math.pi / 2)) for i in range(count)])


def tree(rng):
    parts = []

    def grow(p, d, length, r, depth):
        n = 6 if depth == 0 else 5 if depth == 1 else 4
        pts, dirs = [p], []
        for i in range(n):
            d = d + rng.normal(0, .16 + .09 * depth, 3) + V(0, 0, .05 if depth < 2 else -.03)
            d /= np.linalg.norm(d)
            pts.append(pts[-1] + d * length / n)
            dirs.append(d)
        rad = r * np.linspace(1, .42 if depth < 3 else .1, n + 1)
        if depth == 0:
            rad[0] *= 1.7
        parts.append(tube(pts, rad, (8, 6, 4, 3)[depth]))
        if depth == 3:
            return
        for k in range((5, 4, 3)[depth]):
            i = rng.integers(2 if depth == 0 else 1, n + 1)
            side = np.cross(dirs[i - 1], rng.normal(0, 1, 3))
            side /= np.linalg.norm(side) + 1e-6
            nd = dirs[i - 1] * rng.uniform(.25, .8) + side * rng.uniform(.6, 1.0)
            grow(pts[i], nd / np.linalg.norm(nd), length * rng.uniform(.42, .68), rad[i] * .72, depth + 1)

    grow(V(0, 0, -.25), V(0, 0, 1), rng.uniform(4.2, 6.2), rng.uniform(.17, .25), 0)
    return join(parts)


def rock(rng, n=9):
    """A sphere cut down by random planes: chunky, faceted stone. About 1 m radius."""
    g = np.linspace(-1, 1, n)
    vs, fs = [], []
    for ax in range(3):
        for s in (-1, 1):
            u, w = np.meshgrid(g, g, indexing="ij")
            p = np.zeros((n * n, 3))
            p[:, ax], p[:, (ax + 1) % 3], p[:, (ax + 2) % 3] = s, u.ravel() * s, w.ravel()
            fs.append(grid_faces(n, n) + len(vs) * n * n)
            vs.append(p)
    v = np.concatenate(vs)
    v /= np.linalg.norm(v, axis=1)[:, None]
    nrm = rng.normal(0, 1, (15, 3))
    nrm /= np.linalg.norm(nrm, axis=1)[:, None]
    h = rng.uniform(.55, .95, 15)
    dots = np.maximum(v @ nrm.T, 1e-3)
    r = np.minimum((h / dots).min(1), 1.05)
    v = v * r[:, None] * (1.05, .95, .72)
    f = np.concatenate(fs)
    # weld the cube seams
    key = np.round(v, 5)
    _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    f = inv.reshape(-1)[f]
    a, b, c, d = v[first][f].transpose(1, 0, 2)
    flip = np.einsum("ij,ij->i", np.cross(c - a, d - b), a + b + c + d) < 0
    f[flip] = f[flip][:, ::-1]
    return v[first] + (0, 0, .25), [f]


def grass_patch(rng, tufts=150, radius=7.0):
    v = []
    for _ in range(tufts):
        a, r = rng.uniform(0, 2 * np.pi), radius * math.sqrt(rng.random())
        c = V(r * math.cos(a), r * math.sin(a), -.08)
        tall = rng.uniform(.25, .8) * (1.1 - .6 * r / radius)
        for _ in range(6):
            b = rng.uniform(0, 2 * np.pi)
            side = V(math.cos(b), math.sin(b), 0) * rng.uniform(.012, .024)
            lean = np.append(rng.normal(0, .22, 2), 1) * tall * rng.uniform(.6, 1.1)
            o = c + np.append(rng.normal(0, .06, 2), 0)
            v += [o - side, o + side, o + lean]
    v = np.array(v)
    return v, [np.arange(len(v)).reshape(-1, 3)]


def lamp_post():
    pole = lathe([(.24, -.4), (.24, .12), (.19, .16), (.17, .42), (.11, .5), (.085, .62), (.075, .9), (.095, .95),
                  (.06, 1.02), (.05, 2.2), (.07, 2.24), (.05, 2.3), (.042, 3.3), (.075, 3.36), (.05, 3.42), (.16, 3.52),
                  (.18, 3.56), (.0001, 3.565)], 12)
    parts = [pole]
    for s in (-1, 1):       # ladder bar and scroll
        parts.append(tube([(0, 0, 3.12), (s * .2, 0, 3.13), (s * .36, 0, 3.12)], .018, 6))
        a = np.linspace(0, 4.4, 14)
        parts.append(tube(np.stack([s * (.05 + .13 * np.sin(a) * (1 - a / 7) + .06), 0 * a, 3.3 - .10 + .11 * np.cos(a) * (1 - a / 7)], 1), .013, 5))
    for a in range(4):      # lantern cage
        t = math.pi / 4 + a * math.pi / 2
        c, s = math.cos(t), math.sin(t)
        parts.append(tube([(.15 * c, .15 * s, 3.55), (.25 * c, .25 * s, 4.08)], .013, 5))
    roof = lathe([(.29, 4.06), (.30, 4.10), (.12, 4.30), (.07, 4.33), (.07, 4.39), (.03, 4.42), (.035, 4.47), (.0001, 4.56)], 4)
    parts.append(move(roof, rot=rot("z", math.pi / 4)))
    return join(parts)


def lamp_glass():
    v, f = lathe([(.135, 3.57), (.235, 4.06)], 4)
    return v @ rot("z", math.pi / 4).T, f


GLYPHS = [      # strokes on a -1..1 square; one rune per lamp
    [[(0, -1), (0, 1)], [(-.6, .5), (0, 1), (.6, .5)], [(-.4, -.4), (.4, -.4)]],
    [[(-.6, -1), (-.6, 1), (.6, .2), (-.6, -.3)], [(.1, -.2), (.6, -1)]],
    [[(-.7, 0), (0, .8), (.7, 0), (0, -.8), (-.7, 0)], [(0, .8), (0, -.8)]],
    [[(-.6, 1), (0, 0), (.6, 1)], [(0, 0), (0, -1)], [(-.5, -.5), (.5, -.5)]],
    [[(-.6, -1), (-.6, 1), (.6, -1), (.6, 1)]],
    [[(-.8, -.1), (-.4, .5), (.4, .5), (.8, -.1), (.4, -.6), (-.4, -.6), (-.8, -.1)], [(0, .2), (0, -.3)]],
    [[(0, 1), (0, -1)], [(0, .9), (.6, .4), (0, 0), (.6, -.5), (0, -.9)]],
    [[(-.7, .8), (.7, .8), (-.7, -.8), (.7, -.8)], [(-.3, 0), (.3, 0)]],
    [[(-.6, .9), (-.6, .1), (.6, .1), (.6, .9)], [(0, .1), (0, -1)], [(-.35, -.7), (0, -1), (.35, -.7)]],
    [[(0, 1), (-.7, -.6), (.7, -.6), (0, 1)], [(-.8, .3), (.8, .3)], [(0, -.6), (0, -1)]],
]


def glyph(i, size=.27, w=.026, depth=.02):
    parts = []
    for stroke in GLYPHS[i]:
        for (x0, z0), (x1, z1) in zip(stroke, stroke[1:]):
            a, b = V(x0, z0) * size, V(x1, z1) * size
            L = np.linalg.norm(b - a) + w
            t = math.atan2(b[1] - a[1], b[0] - a[0])
            parts.append(move(box(L, depth, w), ((a[0] + b[0]) / 2, 0, (a[1] + b[1]) / 2), rot("y", -t)))
    return join(parts)


def maze_cells(n, rng):
    """Depth-first maze. Returns (vertical, horizontal) wall masks."""
    vw, hw = np.ones((n + 1, n), bool), np.ones((n, n + 1), bool)
    seen = np.zeros((n, n), bool)
    st = [(n // 2, 0)]
    seen[st[0]] = True
    while st:
        x, y = st[-1]
        o = [(a, b) for a, b in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1))
             if 0 <= a < n and 0 <= b < n and not seen[a, b]]
        if not o:
            st.pop()
            continue
        a, b = o[rng.integers(len(o))]
        if a != x:
            vw[max(a, x), y] = False
        else:
            hw[x, max(b, y)] = False
        seen[a, b] = True
        st.append((a, b))
    hw[n // 2, 0] = False
    return vw, hw


def maze(rng, n=41, pitch=7.0, h=11.0, t=1.2):
    """Maze with its entrance centred on x=0, y=0, stretching along +Y."""
    vw, hw = maze_cells(n, rng)
    x0 = -(n // 2) * pitch - pitch / 2
    parts = []
    for (x, y), on in np.ndenumerate(vw):
        if on:
            parts.append(box(t, pitch + t, h * rng.uniform(.9, 1.12), (x0 + x * pitch, (y + .5) * pitch, 0)))
    for (x, y), on in np.ndenumerate(hw):
        if on:
            parts.append(box(pitch + t, t, h * rng.uniform(.9, 1.12), (x0 + (x + .5) * pitch, y * pitch, 0)))
    parts = [(v + (0, 0, h / 2), f) for v, f in parts]
    return join(parts)


# ---------------------------------------------------------------- signed distance sculpting
class Clay:
    """A voxel grid you add soft capsules and ellipsoids to; mesh() pulls out a surface."""

    def __init__(self, lo, hi, h):
        self.lo, self.h = np.asarray(lo, float), h
        self.n = np.ceil((np.asarray(hi, float) - self.lo) / h).astype(int) + 1
        self.d = np.full(self.n, 1e3, np.float32)

    def region(self, lo, hi):
        a = np.clip(np.floor((lo - self.lo) / self.h).astype(int), 0, self.n)
        b = np.clip(np.ceil((hi - self.lo) / self.h).astype(int) + 1, 0, self.n)
        s = tuple(slice(i, j) for i, j in zip(a, b))
        g = [np.arange(i, j, dtype=np.float32) * self.h + o for i, j, o in zip(a, b, self.lo)]
        return s, np.meshgrid(*g, indexing="ij", sparse=True)

    def _mix(self, s, e, k, cut):
        d = self.d[s]
        if cut:                                 # smooth subtraction
            q = np.clip(.5 - .5 * (d + e) / k, 0, 1)
            self.d[s] = d * (1 - q) - e * q + k * q * (1 - q)
        else:                                   # smooth union
            q = np.clip(.5 + .5 * (np.minimum(d, 1e2) - e) / k, 0, 1)
            self.d[s] = d * (1 - q) + e * q - k * q * (1 - q)

    def limb(self, a, b, ra, rb, k=.03, cut=False):
        a, b = np.asarray(a, float), np.asarray(b, float)
        m = max(ra, rb) + 4 * k + 3 * self.h
        s, (x, y, z) = self.region(np.minimum(a, b) - m, np.maximum(a, b) + m)
        ab = b - a
        t = np.clip(((x - a[0]) * ab[0] + (y - a[1]) * ab[1] + (z - a[2]) * ab[2]) / max(ab @ ab, 1e-9), 0, 1)
        e = np.sqrt((x - a[0] - t * ab[0]) ** 2 + (y - a[1] - t * ab[1]) ** 2 + (z - a[2] - t * ab[2]) ** 2) - (ra + (rb - ra) * t)
        self._mix(s, e, k, cut)

    def path(self, pts, radii, k=.03):
        for (a, b), (ra, rb) in zip(zip(pts, pts[1:]), zip(radii, radii[1:])):
            self.limb(a, b, ra, rb, k)

    def blob(self, c, r, k=.03, R=None, cut=False):
        """Ellipsoid with semi-axes r, optionally rotated by matrix R."""
        c, r = np.asarray(c, float), np.asarray(r, float)
        m = r.max() + 4 * k + 3 * self.h
        s, (x, y, z) = self.region(c - m, c + m)
        p = [x - c[0], y - c[1], z - c[2]]
        if R is not None:
            p = [R[0, i] * p[0] + R[1, i] * p[1] + R[2, i] * p[2] for i in range(3)]
        q = np.sqrt(sum((u / w) ** 2 for u, w in zip(p, r)))
        g = np.sqrt(sum((u / w ** 2) ** 2 for u, w in zip(p, r))) + 1e-9
        self._mix(s, q * (q - 1) / g, k, cut)

    def rough(self, amp, freq, rng, octaves=3):
        g = [np.arange(n, dtype=np.float32) * self.h + o for n, o in zip(self.n, self.lo)]
        x, y, z = np.meshgrid(*g, indexing="ij", sparse=True)
        for o in range(octaves):
            for _ in range(3):
                w = rng.normal(0, 1, 3) * freq * 2 ** o
                p = rng.uniform(0, 6.28, 3)
                self.d += amp / 2 ** o * np.sin(w[0] * x + p[0] + 1.3 * np.sin(w[1] * y)) * np.sin(w[1] * y + w[2] * z + p[1])

    def mesh(self):
        """Naive surface nets."""
        d, n = self.d, self.n
        s = d < 0
        corner = [(i, j, k) for i in (0, 1) for j in (0, 1) for k in (0, 1)]
        cut = lambda c, a: a[c[0]:n[0] - 1 + c[0], c[1]:n[1] - 1 + c[1], c[2]:n[2] - 1 + c[2]]
        cnt = sum(cut(c, s).astype(np.int8) for c in corner)
        cells = np.argwhere((cnt > 0) & (cnt < 8))
        index = np.full(n - 1, -1, np.int64)
        index[tuple(cells.T)] = np.arange(len(cells))
        acc, num = np.zeros((len(cells), 3)), np.zeros(len(cells))
        for a in corner:
            for ax in range(3):
                if a[ax]:
                    continue
                b = list(a)
                b[ax] = 1
                va = d[tuple((cells + a).T)].astype(float)
                vb = d[tuple((cells + b).T)].astype(float)
                hit = (va < 0) != (vb < 0)
                t = np.where(hit, va / np.where(hit, va - vb, 1), 0)
                p = np.asarray(a, float) + t[:, None] * np.eye(3)[ax]
                acc += p * hit[:, None]
                num += hit
        v = (cells + acc / num[:, None]) * self.h + self.lo
        faces = []
        for ax in range(3):
            u, w = (ax + 1) % 3, (ax + 2) % 3
            lo = [slice(1, -1)] * 3
            hi = [slice(1, -1)] * 3
            lo[ax], hi[ax] = slice(0, -1), slice(1, None)
            A, B = s[tuple(lo)], s[tuple(hi)]
            for inside, flip in ((A & ~B, False), (~A & B, True)):
                e = np.argwhere(inside) + 1
                e[:, ax] -= 1
                if not len(e):
                    continue
                q = []
                for du, dw in ((1, 1), (0, 1), (0, 0), (1, 0)):
                    c = e.copy()
                    c[:, u] -= du
                    c[:, w] -= dw
                    q.append(index[tuple(c.T)])
                q = np.stack(q, 1)
                faces.append(q[:, ::-1] if flip else q)
        return v, [np.concatenate(faces)]


# ---------------------------------------------------------------- the Scours
def _hand(c, wrist, d, palm_n, size, spread, curl, k=.012):
    """Four long claws and a thumb. d = direction the hand points, palm_n = palm normal."""
    d = d / np.linalg.norm(d)
    side = np.cross(d, palm_n)
    side /= np.linalg.norm(side)
    pal = wrist + d * .085 * size
    c.limb(wrist, pal, .026 * size, .036 * size, k)
    for i, o in enumerate((-1.2, -.42, .42, 1.2)):
        base = pal + side * o * .026 * size
        dd = d + side * o * spread
        dd /= np.linalg.norm(dd)
        L = (.12, .145, .14, .115)[i] * size
        p1 = base + dd * L * .8
        d2 = dd + palm_n * curl
        p2 = p1 + d2 / np.linalg.norm(d2) * L * .75
        d3 = dd + palm_n * curl * 2.1
        p3 = p2 + d3 / np.linalg.norm(d3) * L * .85
        c.path([base, p1, p2, p3], [.0135 * size, .0105 * size, .0095 * size, .003], .006)
    t = pal - d * .05 * size - side * .03 * size
    c.path([t, t - side * .06 * size + d * .05 * size, t - side * .07 * size + d * .13 * size], [.014, .010, .003], .008)


POSES = {
    # joint positions in metres; the creature faces -Y. Heights run to about 2.7 m.
    "stand": dict(pelvis=(0, .04, 1.18), chest=(0, .02, 1.88), neck=(.01, -.06, 2.16), head=(.07, -.13, 2.42),
                  tilt=(.12, .42), sh=((-.24, .02, 2.03), (.24, .03, 2.02)), el=((-.33, .09, 1.44), (.34, .08, 1.45)),
                  wr=((-.31, -.05, .87), (.33, -.03, .85)), hd=((.02, -.12, -1), (-.03, -.1, -1)),
                  kn=((-.13, -.06, .62), (.14, -.02, .63)), an=((-.13, .08, .07), (.15, .1, .07)), jaw=.6),
    "reach": dict(pelvis=(0, .16, 1.10), chest=(.02, -.12, 1.72), neck=(.02, -.31, 1.93), head=(-.03, -.50, 2.08),
                  tilt=(-.05, -.32), sh=((-.23, -.12, 1.88), (.25, -.08, 1.84)), el=((-.36, -.55, 1.72), (.40, .06, 1.28)),
                  wr=((-.27, -1.07, 1.80), (.36, -.22, .82)), hd=((.12, -1, .12), (-.05, -.35, -1)),
                  kn=((-.15, -.30, .66), (.16, .14, .58)), an=((-.15, -.26, .07), (.17, .52, .10)), jaw=.75),
    "crouch": dict(pelvis=(0, .46, .82), chest=(.02, -.10, 1.10), neck=(.02, -.36, 1.20), head=(.05, -.58, 1.22),
                   tilt=(-.15, .62), sh=((-.24, -.12, 1.16), (.25, -.10, 1.14)), el=((-.60, -.24, .92), (.62, -.12, .88)),
                   wr=((-.47, -.56, .20), (.53, -.46, .20)), hd=((-.05, -.8, -.45), (.1, -.8, -.45)),
                   kn=((-.42, .08, .92), (.44, .16, .90)), an=((-.33, .50, .07), (.35, .60, .07)), jaw=.8),
    "lunge": dict(pelvis=(0, .30, 1.12), chest=(0, -.06, 1.76), neck=(0, -.26, 1.98), head=(0, -.45, 2.12),
                  tilt=(-.28, .10), sh=((-.25, -.08, 1.93), (.25, -.08, 1.93)), el=((-.62, -.30, 2.02), (.62, -.32, 1.98)),
                  wr=((-.60, -.80, 2.24), (.60, -.82, 2.18)), hd=((.25, -1, .1), (-.25, -1, .1)),
                  kn=((-.16, -.22, .72), (.17, .30, .60)), an=((-.17, -.10, .07), (.18, .72, .12)), jaw=1.35),
}


def scour(pose, h=.0125, seed=3):
    """Returns (verts, faces, pale 0..1 per vertex, [two eye positions])."""
    P = {k: (np.array(v, float) if k not in ("jaw", "tilt") else v) for k, v in POSES[pose].items()}
    rng = np.random.default_rng(seed)
    allp = np.concatenate([np.atleast_2d(P[k]) for k in ("pelvis", "chest", "neck", "head", "sh", "el", "wr", "kn", "an")])
    c = Clay(allp.min(0) - (.42, .62, .12), allp.max(0) + (.42, .35, .36), h)
    pel, che, nec, hea = P["pelvis"], P["chest"], P["neck"], P["head"]
    up = che - pel
    up /= np.linalg.norm(up)
    front = np.cross(V(1, 0, 0), up)            # chest forward (-Y when upright)
    front *= -np.sign(front[1]) if abs(front[1]) > .05 else 1

    # trunk: starved waist, keel of ribs, knuckled spine
    wai = pel * .55 + che * .45 - front * .01
    for sx in (-1, 1):      # hip bones
        c.path([pel + V(sx * .03, 0, -.06), pel + V(sx * .10, 0, -.01), pel + up * .075 + V(sx * .125, 0, 0) + front * .03], [.052, .046, .020], .03)
    c.path([pel, wai, che], [.058, .046, .07], .05)
    R = np.stack([V(1, 0, 0), -front, up], 1)
    c.blob(che + up * .06, (.135, .088, .20), .05, R)
    c.blob(che - up * .17 + front * .085, (.075, .055, .085), .03, R, cut=True)     # starved belly
    for s in (0, 1):        # collar bones, shoulder blades
        c.limb(che + up * .20 + front * .06, P["sh"][s] * .92 + che * .08 + up * .05, .019, .024, .02)
        c.limb(P["sh"][s] * .8 + che * .2, P["sh"][s] * .35 + che * .65 - up * .10 - front * .07, .040, .014, .03)
    for i in range(7):
        q = che + up * (.17 - i * .062)
        w = .142 * (1 - .035 * i) * (1 if i else .8)
        a = np.linspace(-1.9, 1.9, 9)
        pts = [q + V(1, 0, 0) * w * math.sin(t) * 1.04 + front * (.098 * math.cos(t) - .012) - up * (.035 * math.cos(t)) for t in a]
        c.path(pts, [.0125] * 9, .007)
    for i in range(13):
        t = i / 12
        q = pel * (1 - t) + nec * t if t < 0 else (pel + (che - pel) * t * 1.35 if t < .74 else che + (nec - che) * (t - .74) / .26)
        c.limb(q - front * (.085 + .03 * math.sin(t * 3)), q - front * (.112 + .035 * math.sin(t * 3)), .016, .010, .014)

    # limbs, too long
    for s in (0, 1):
        sx = -1 if s == 0 else 1
        hip = pel + V(sx * .095, 0, -.03)
        sh, el, wr, kn, an = P["sh"][s], P["el"][s], P["wr"][s], P["kn"][s], P["an"][s]
        c.blob(sh, (.050, .050, .048), .03)
        c.path([sh, sh * .6 + el * .4, el], [.036, .029, .021], .025)
        c.blob(el, (.034, .036, .034), .015)
        c.path([el, el * .65 + wr * .35, wr], [.023, .027, .016], .02)
        d = P["hd"][s]
        pn = np.cross(d, V(sx, 0, 0))
        pn = pn / np.linalg.norm(pn)
        pn = pn if (pn @ V(0, -.4, -1)) > 0 else -pn
        _hand(c, wr, d, pn, 1.45, .30 if pose != "lunge" else .55, .16 if pose == "stand" else .42)
        c.path([hip, hip * .5 + kn * .5, kn], [.052, .040, .028], .03)
        c.blob(kn, (.043, .047, .046), .015)
        c.path([kn, kn * .7 + an * .3, an], [.029, .030, .018], .02)
        toe = an + V(sx * .03, -.21, -.045)
        c.path([an, an + V(0, -.08, -.03), toe], [.026, .026, .012], .02)
        for o in (-.035, 0, .035):
            c.limb(toe + (o, .03, 0), toe + (o * 1.8, -.06, -.008), .011, .004, .012)

    # neck and head: long skull, sunken sockets, jaw hanging far too low
    c.path([che + up * .16, nec, hea - V(0, 0, .06)], [.058, .038, .040], .04)
    for o in (-.03, .03):
        c.limb(che + up * .15 + V(o * 2, 0, 0) + front * .04, hea + V(o, 0, -.07), .010, .009, .012)
    pitch, roll = P["tilt"]
    H = rot("y", roll) @ rot("x", pitch)
    w = lambda x, y, z: hea + H @ V(x, y, z)
    c.blob(w(0, .025, .055), (.088, .112, .125), .03, H)
    c.blob(w(0, -.035, -.02), (.066, .075, .11), .03, H)
    open_ = .075 * P["jaw"]
    c.path([w(-.058, .0, -.05), w(-.036, -.062, -.13 - open_), w(.036, -.062, -.13 - open_), w(.058, .0, -.05)],
           [.017, .016, .016, .017], .012)
    c.blob(w(0, -.055, -.145 - open_), (.030, .022, .020), .015, H)
    c.limb(w(-.056, -.055, .008), w(-.030, -.085, .022), .013, .010, .012)       # brow / cheek
    c.limb(w(.056, -.055, .008), w(.030, -.085, .022), .013, .010, .012)
    for sx in (-1, 1):
        c.blob(w(sx * .036, -.098, -.012), (.024, .036, .019), .010, H, cut=True)
    c.blob(w(0, -.095, -.105 - open_ * .55), (.034, .070, .036 + open_ * .55), .012, H, cut=True)
    c.blob(w(0, -.112, -.045), (.010, .02, .016), .008, H, cut=True)
    for i in range(7):      # needle teeth, top and bottom
        x = (i - 3) * .0095
        c.limb(w(x, -.082 + abs(x) * .7, -.068), w(x * .9, -.090 + abs(x) * .7, -.068 - rng.uniform(.018, .034)), .0045, .0018, .003)
        c.limb(w(x * .8, -.066 + abs(x) * .5, -.128 - open_), w(x * .8, -.076 + abs(x) * .5, -.128 - open_ + rng.uniform(.014, .03)), .0045, .0018, .003)
    # wet strips hanging off the shoulders, arms and jaw
    def strip(p, L, r):
        q = [p]
        n = 5
        for i in range(n):
            z = max(.03, q[-1][2] - L / n)
            q.append(np.array([q[-1][0] + rng.normal(0, .012), q[-1][1] + rng.normal(0, .012), z]))
        c.path(q, np.linspace(r, .0065, n + 1), .012)

    for s in (0, 1):
        sh, el, wr = P["sh"][s], P["el"][s], P["wr"][s]
        for t in rng.uniform(.05, 1, 7):
            strip(sh * (1 - t) + el * t + V(0, .012, 0), rng.uniform(.12, .5), .013)
        for t in rng.uniform(.0, .8, 6):
            strip(el * (1 - t) + wr * t + V(0, .008, 0), rng.uniform(.08, .32), .011)
    for a in np.linspace(-1.25, 1.25, 13):
        strip(che + up * .17 - front * .075 * math.cos(a) + V(.17 * math.sin(a), 0, 0), rng.uniform(.45, 1.15), .017)
    for a in np.linspace(0, 2 * np.pi, 13)[:-1]:
        strip(pel + V(.10 * math.cos(a), .06 * math.sin(a), 0), rng.uniform(.15, .55), .015)
    c.rough(.0022, 11, rng)
    v, f = c.mesh()
    q = (v - hea) @ H
    face = np.exp(-((q[:, 0] / .10) ** 2 + (q[:, 2] / .20) ** 2)) * np.clip((-.02 - q[:, 1]) / .06, 0, 1)
    hands = np.zeros(len(v))
    for s in (0, 1):
        hands = np.maximum(hands, np.clip(1.25 - np.linalg.norm(v - P["wr"][s] - P["hd"][s] * .2, axis=1) / .26, 0, 1))
    pale = np.clip(np.maximum(face, hands * .55), 0, 1)
    pale *= 1 - .85 * np.exp(-((q[:, 0] / .034) ** 2 + ((q[:, 2] + .105 + open_ * .55) / (.045 + open_ * .5)) ** 2)) * (np.abs(q[:, 1] + .05) < .06)
    eyes = [w(-.036, -.082, -.012), w(.036, -.082, -.012)]
    return v, f, pale, eyes


# ---------------------------------------------------------------- the colossus
BONES = {       # name: (parent, head, tail), metres. Faces -Y, feet at z=0.
    "root": (None, (0, 0, 118), (0, 0, 134)),
    "spine": ("root", (0, 0, 134), (0, 3, 162)),
    "chest": ("spine", (0, 3, 162), (0, 2, 200)),
    "neck": ("chest", (0, 2, 200), (0, -3, 215)),
    "head": ("neck", (0, -3, 215), (0, -5, 248)),
    "chain1": ("neck", (0, 9, 212), (0, 9, 252)),
    "chain2": ("chain1", (0, 9, 252), (0, 9, 296)),
}
for _s, _n in ((-1, "L"), (1, "R")):
    BONES.update({
        f"arm.{_n}": ("chest", (_s * 36, 4, 193), (_s * 49, 6, 140)),
        f"fore.{_n}": (f"arm.{_n}", (_s * 49, 6, 140), (_s * 54, 0, 86)),
        f"hand.{_n}": (f"fore.{_n}", (_s * 54, 0, 86), (_s * 55, -4, 50)),
        f"thigh.{_n}": ("root", (_s * 13, 0, 116), (_s * 16, -3, 62)),
        f"shin.{_n}": (f"thigh.{_n}", (_s * 16, -3, 62), (_s * 16, 3, 9)),
        f"foot.{_n}": (f"shin.{_n}", (_s * 16, 3, 9), (_s * 18, -21, 3)),
    })
NAPE = (0, 9, 212)          # where the chain takes the weight


def colossus(h=1.75):
    """Returns (verts, faces, bone names, weights)."""
    rng = np.random.default_rng(8)
    c = Clay((-92, -46, -6), (92, 46, 262), h)
    bone_of = []            # (bone, a, b) used for skin weights

    def limb(bone, a, b, ra, rb, k=4):
        c.limb(a, b, ra, rb, k)
        bone_of.append((bone, np.array(a, float), np.array(b, float), max(ra, rb)))

    limb("root", (-10, 0, 117), (10, 0, 117), 8, 8)
    limb("root", (0, 0, 116), (0, 0, 134), 10, 8, 6)
    limb("spine", (0, 0, 134), (0, 3, 162), 7.5, 10, 6)
    c.blob((0, 3, 178), (21, 12, 24), 6)
    limb("chest", (0, 3, 160), (0, 2, 197), 11, 9, 6)
    limb("chest", (-34, 4, 192), (0, 2, 200), 6.5, 7, 7)
    limb("chest", (34, 4, 192), (0, 2, 200), 6.5, 7, 7)
    limb("neck", (0, 2, 198), (0, -3, 217), 5.5, 4.2, 4)
    c.blob((0, -4, 235), (10, 12.5, 15.5), 3)
    limb("head", (0, -3, 219), (0, -5, 238), 6, 9, 3)
    limb("head", (0, -10, 224), (0, -11, 208), 5, 2.8, 3)
    for s, n in ((-1, "L"), (1, "R")):
        J = {k: BONES[f"{k}.{n}"] for k in ("arm", "fore", "hand", "thigh", "shin", "foot")}
        limb(f"arm.{n}", J["arm"][1], J["arm"][2], 6.6, 4.2, 3)
        limb(f"fore.{n}", J["fore"][1], J["fore"][2], 4.9, 2.9, 3)
        w = np.array(J["hand"][1], float)
        limb(f"hand.{n}", w, w + (s * .5, -1, -10), 3.0, 4.4, 2)
        for i in range(4):
            a = w + (s * .5 + (i - 1.5) * 2.0, -1 + (i - 1.5) * 1.6, -11)
            m = a + (s * .5 + (i - 1.5) * 1.6, -1.5, -14)
            e = m + ((i - 1.5) * .4, -3.0, -14 - (i in (1, 2)) * 5)
            limb(f"hand.{n}", a, m, 1.6, 1.3, 1)
            limb(f"hand.{n}", m, e, 1.3, .7, 1)
        limb(f"thigh.{n}", J["thigh"][1], J["thigh"][2], 8.2, 5.0, 4)
        limb(f"shin.{n}", J["shin"][1], J["shin"][2], 5.6, 3.3, 3)
        limb(f"foot.{n}", (s * 16, 5, 7), (s * 18, -21, 3), 4.0, 2.2, 3)
        for t in np.linspace(.08, .95, 9):          # rags off the arms
            for bone in ("arm", "fore"):
                a = np.array(J[bone][1], float) * (1 - t) + np.array(J[bone][2], float) * t
                L = rng.uniform(10, 46) * (1 if bone == "arm" else .8)
                limb(f"{bone}.{n}", a, a + (s * rng.uniform(-1, 3), rng.uniform(-2, 4), -L), 2.0, .7, 1.5)
    for a in np.linspace(0, 2 * np.pi, 21)[:-1]:    # shroud round the hips, torn at every length
        p = V(11 * math.cos(a), 7 * math.sin(a), 120)
        limb("root", p, p + (7 * math.cos(a), 5 * math.sin(a), -rng.uniform(16, 78)), 3.6, .8, 3)
    for a in np.linspace(0, 2 * np.pi, 23)[:-1]:    # and off the shoulders
        p = V(27 * math.cos(a), 3 + 8 * math.sin(a), 193 - 4 * abs(math.cos(a)))
        limb("chest", p, p + (1.5 * math.cos(a), 2 * math.sin(a), -rng.uniform(22, 84)), 2.8, .7, 2.5)
    for a in np.linspace(-.7, 3.84, 15):            # lank hair
        p = V(8.5 * math.cos(a), 3 + 6.5 * math.sin(a), 239)
        limb("head", p, p + (2.5 * math.cos(a), 2.5 * math.sin(a), -rng.uniform(24, 62)), 2.0, .6, 1.5)
    c.rough(.30, .16, rng, 2)
    v, f = c.mesh()
    names = list(BONES)
    W = np.zeros((len(v), len(names)))
    for bone, a, b, r in bone_of:
        ab = b - a
        t = np.clip((v - a) @ ab / max(ab @ ab, 1e-9), 0, 1)
        d = np.linalg.norm(v - a - t[:, None] * ab, axis=1) - r * .8
        i = names.index(bone)
        W[:, i] = np.maximum(W[:, i], np.exp(-np.maximum(d, 0) / 1.6))
    W[W < .06 * W.max(1)[:, None]] = 0
    W /= W.sum(1)[:, None]

    # collar and the length of chain that comes down with it
    a = np.linspace(0, 2 * np.pi, 25)[:-1]
    collar = tube(np.stack([9.5 * np.cos(a), .5 + 9.5 * np.sin(a), 208 + 3.5 * np.sin(a)], 1), 2.4, 6, closed=True)
    parts, idx = [(v, f), collar], [None, "neck"]
    one = link(26, 14, 2.7)
    for i in range(4):
        z = 212 + 10 + i * 20.6
        parts.append(move(one, (0, 9, z), rot("z", (i % 2) * math.pi / 2)))
        idx.append("chain1" if i < 2 else "chain2")
    for p, bone in zip(parts[1:], idx[1:]):
        w = np.zeros((len(p[0]), len(names)))
        w[:, names.index(bone)] = 1
        W = np.concatenate([W, w])
    v, f = join(parts)
    return v, f, names, W


CHAIN_TOP = 212 + 10 + 3 * 20.6 + 13        # where the falling part ends
