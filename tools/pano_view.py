"""Perspective view out of an equirectangular pano, to compare tour renders with the delivered photos.

Usage: python3 tools/pano_view.py PANO.jpg OUT.jpg --yaw DEG [--pitch DEG] [--fov 90] [--size 960 540]
Yaw 0 = pano centre (+y on the plan), positive = clockwise (east).
"""
import argparse
import math

import numpy as np
from PIL import Image


def view(pano: Image.Image, yaw: float, pitch: float = 0.0, fov: float = 90.0, size=(960, 540)) -> Image.Image:
    src = np.asarray(pano.convert("RGB"))
    H, W = src.shape[:2]
    w, h = size
    f = (w / 2) / math.tan(math.radians(fov) / 2)
    xs, ys = np.meshgrid(np.arange(w) - w / 2, np.arange(h) - h / 2)
    d = np.stack([xs, -ys, np.full_like(xs, f, dtype=float)], -1)
    d /= np.linalg.norm(d, axis=-1, keepdims=True)
    p, y = math.radians(pitch), math.radians(yaw)
    rx = np.array([[1, 0, 0], [0, math.cos(p), math.sin(p)], [0, -math.sin(p), math.cos(p)]])
    ry = np.array([[math.cos(y), 0, math.sin(y)], [0, 1, 0], [-math.sin(y), 0, math.cos(y)]])
    with np.errstate(all="ignore"):  # spurious BLAS warnings on macOS; results are finite
        d = d @ rx.T @ ry.T
    lon = np.arctan2(d[..., 0], d[..., 2])
    lat = np.arcsin(np.clip(d[..., 1], -1, 1))
    u = ((lon / (2 * math.pi) + 0.5) * W).astype(int) % W
    v = ((0.5 - lat / math.pi) * H).astype(int).clip(0, H - 1)
    return Image.fromarray(src[v, u])


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("pano"); a.add_argument("out")
    a.add_argument("--yaw", type=float, required=True); a.add_argument("--pitch", type=float, default=0)
    a.add_argument("--fov", type=float, default=90); a.add_argument("--size", type=int, nargs=2, default=(960, 540))
    o = a.parse_args()
    view(Image.open(o.pano), o.yaw, o.pitch, o.fov, tuple(o.size)).save(o.out, quality=85)
