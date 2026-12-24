"""Generates the tileable water textures (ripple normals, foam/cloud noise).

    python Blender/make_water_textures.py
"""
import os
import numpy as np
from PIL import Image

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Assets", "Raft", "Art", "Water")
N = 512
rng = np.random.default_rng(4)
k1 = np.fft.fftfreq(N, 1 / N)
kx, ky = np.meshgrid(k1, k1)
k = np.hypot(kx, ky)
k[0, 0] = 1e9


def field(spectrum):
    noise = np.fft.fft2(rng.standard_normal((N, N)))
    return noise * spectrum


def uniform(h):
    """Remap to an even 0..1 spread so thresholds in the shader behave predictably."""
    rank = np.empty(h.size)
    rank[np.argsort(h.ravel())] = np.linspace(0, 1, h.size)
    return rank.reshape(h.shape)


def save(name, *channels):
    data = (np.clip(np.dstack(channels), 0, 1) * 255 + 0.5).astype(np.uint8)
    Image.fromarray(data).save(os.path.join(OUT, name), optimize=True)


os.makedirs(OUT, exist_ok=True)

# Ripples: a wind-driven spectrum, sharper along x than along y.
wind = np.abs(kx / k) ** 2 * 0.8 + 0.2
h = field(np.exp(-(3.0 / k) ** 2) * k ** -2.35 * np.exp(-(k / 110) ** 2) * wind)
sx = np.fft.ifft2(h * 1j * kx).real
sy = np.fft.ifft2(h * 1j * ky).real
scale = 0.20 / np.sqrt((sx ** 2 + sy ** 2).mean())
sx, sy = sx * scale, sy * scale
inv = 1 / np.sqrt(1 + sx ** 2 + sy ** 2)
# Image rows run top to bottom while V runs bottom to top, hence the +sy.
save("WaterRipples.png", -sx * inv * 0.5 + 0.5, sy * inv * 0.5 + 0.5, inv * 0.5 + 0.5)

# Foam: bubbly cells - bright walls around dark holes, at two sizes.
yy, xx = np.mgrid[0:N, 0:N] / N


def cells(count):
    pts = rng.random((count, 2))
    d1 = np.full((N, N), 9.0)
    d2 = d1.copy()
    for px, py in pts:
        dx = np.abs(xx - px)
        dy = np.abs(yy - py)
        d = np.hypot(np.minimum(dx, 1 - dx), np.minimum(dy, 1 - dy))
        d2 = np.minimum(d2, np.maximum(d1, d))
        d1 = np.minimum(d1, d)
    return np.exp(-(d2 - d1) * np.sqrt(count) * 5)


soft = np.fft.ifft2(field(k ** -1.6)).real
foam = uniform(cells(90) * 0.6 + cells(420) * 0.45 + 0.25 * soft / soft.std())
clouds = uniform(np.fft.ifft2(field(k ** -2.1)).real)
detail = uniform(np.fft.ifft2(field(k ** -1.7)).real)
save("WaterNoise.png", foam, clouds, detail)
print("wrote", os.path.normpath(OUT))
