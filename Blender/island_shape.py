"""The shape of the island, shared by the terrain model and the map that is drawn of it.

u runs to the right and v away from you, in metres, as seen from the wreck; (0, 0) is the middle
of the island. In Unity that is the island's local X and Z.
"""
import numpy as np

HALF_U, HALF_V = 108.0, 88.0            # half the size of the modelled sea floor
LANDING = (10.0, -36.0)                 # the cross on the map, where the chest is
SHAFT = (28.0, 0.465, 0.305)            # the hole under the chest: turned by, half its width, half its depth

_perm = np.random.default_rng(7).permutation(256)
_perm = np.concatenate([_perm, _perm, _perm]).astype(np.int32)
_angles = np.random.default_rng(8).uniform(0, 2 * np.pi, 256)
_grad = np.stack([np.cos(_angles), np.sin(_angles)], 1).astype(np.float32)


def noise(x, y, seed=0):
    """Smooth gradient noise, about -0.7 to 0.7."""
    x, y = np.asarray(x, np.float32) + seed * 17.31, np.asarray(y, np.float32) - seed * 9.17
    xi, yi = np.floor(x).astype(np.int32), np.floor(y).astype(np.int32)
    fx, fy = x - xi, y - yi
    xi, yi = xi & 255, yi & 255
    sx, sy = fx * fx * fx * (fx * (fx * 6 - 15) + 10), fy * fy * fy * (fy * (fy * 6 - 15) + 10)

    def corner(dx, dy):
        g = _grad[_perm[_perm[xi + dx] + yi + dy]]
        return g[..., 0] * (fx - dx) + g[..., 1] * (fy - dy)

    a = corner(0, 0) + sx * (corner(1, 0) - corner(0, 0))
    b = corner(0, 1) + sx * (corner(1, 1) - corner(0, 1))
    return a + sy * (b - a)


def fbm(x, y, octaves=4, seed=0, gain=0.5):
    total, amp = 0.0, 1.0
    for i in range(octaves):
        total = total + amp * noise(x * 2 ** i, y * 2 ** i, seed + i)
        amp *= gain
    return total


def ridged(x, y, octaves=4, seed=0):
    """Sharp crests, 0 to about 1."""
    total, amp, norm = 0.0, 1.0, 0.0
    for i in range(octaves):
        total = total + amp * (1 - np.abs(noise(x * 2 ** i, y * 2 ** i, seed + i)) * 2) ** 2
        norm += amp
        amp *= 0.5
    return total / norm


def step(x, lo, hi):
    t = np.clip((x - lo) / (hi - lo), 0, 1)
    return t * t * (3 - 2 * t)


def inland(u, v):
    """Roughly how many metres inside the coast a point is; negative out at sea."""
    d = (1 - np.sqrt((u / 68) ** 2 + (v / 47) ** 2)) * 47
    d = d + 15 * noise(u / 37, v / 37, 3) + 5 * noise(u / 14, v / 14, 5)
    d = d - 17 * np.exp(-(((u - 27) / 15) ** 2 + ((v + 45) / 13) ** 2))      # the bay facing the wreck
    return d + 9 * np.exp(-(((u + 66) / 13) ** 2 + ((v + 8) / 8) ** 2))      # a point on the left


def height(u, v):
    """Height above the calm sea, in metres."""
    u, v = np.asarray(u, np.float32), np.asarray(v, np.float32)
    d = inland(u, v)
    sea = np.where(d > -13, d * 0.155, -2.0 - (-13 - d) * 0.42)
    beach = d * 0.125
    dune = 1.15 + 1.5 * step(d, 9, 19) + 0.6 * noise(u / 11, v / 11, 9) * step(d, 9, 16)
    land = np.where(d < 9.2, beach, dune)
    land = land + (beach - land) * (1 - step(d, 7, 11.5))

    def hill(cu, cv, ru, rv, power):
        return np.exp(-(np.sqrt(((u - cu) / ru) ** 2 + ((v - cv) / rv) ** 2)) ** power)

    lump = 31 * hill(-20, 7, 21, 16, 1.25) + 13.5 * hill(21, 9, 17, 12, 1.5) + 6 * hill(-47, 2, 9, 8, 1.8)
    crags = ridged(u / 30, v / 30, 2, 21) - 0.45 + 0.10 * noise(u / 5, v / 5, 40)
    lump = lump * (1 + 0.42 * crags * step(lump, 3, 14))
    land = land + lump * step(d, 7, 24)
    return np.maximum(np.where(d < 0, sea, land), -9.5)
