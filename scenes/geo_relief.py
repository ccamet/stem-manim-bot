"""Real terrain for the globe scenes: NASA Blue Marble colour + GEBCO-based topography (public domain).

Geographic frame -> scene frame: a point (lat, lon) has the unit vector (cos lat cos lon, cos lat sin lon, sin lat)
(Blender's UV sphere uses the same mapping). `frame(lat0, lon0, bearing)` returns a 3x3 matrix whose rows send
that geographic vector to the scene, with (lat0, lon0) straight up (+z) and the bearing direction along +x.
"""
import math
from pathlib import Path

import numpy as np

TEX = Path(__file__).resolve().parent.parent / "assets" / "textures"
CROP = (55.0, 105.0, 10.0, 45.0)  # lon0, lon1, lat0, lat1 of asia_color.jpg / asia_elev.png
ELEV_MAX_M = 6400.0                # white in the topography map (set from the data in load_elev)


def geo_vec(lat, lon):
    la, lo = np.radians(lat), np.radians(lon)
    return np.stack([np.cos(la) * np.cos(lo), np.cos(la) * np.sin(lo), np.sin(la)], -1)


def vec_geo(v):
    v = v / np.linalg.norm(v, axis=-1, keepdims=True)
    return np.degrees(np.arcsin(np.clip(v[..., 2], -1, 1))), np.degrees(np.arctan2(v[..., 1], v[..., 0]))


def frame(lat0, lon0, bearing):
    e = geo_vec(lat0, lon0)
    north = np.array([0.0, 0.0, 1.0]) - e * e[2]
    north /= np.linalg.norm(north)
    east = np.cross(north, e)
    b = math.radians(bearing)
    t = north * math.cos(b) + east * math.sin(b)
    return np.stack([t, np.cross(e, t), e])  # rows: scene x, y, z


class Elev:
    def __init__(self):
        from PIL import Image
        Image.MAX_IMAGE_PIXELS = None
        p = TEX / "asia_elev.png"
        self.ok = p.exists()
        if self.ok:
            self.a = np.asarray(Image.open(p).convert("L"), dtype=np.float32) / 255.0 * ELEV_MAX_M
            self.h, self.w = self.a.shape

    def __call__(self, lat, lon):
        """metres above sea level (bilinear); 0 outside the crop or without data."""
        lat, lon = np.asarray(lat, float), np.asarray(lon, float)
        if not self.ok:
            return np.zeros_like(lat)
        lon0, lon1, lat0, lat1 = CROP
        x = (lon - lon0) / (lon1 - lon0) * (self.w - 1)
        y = (lat1 - lat) / (lat1 - lat0) * (self.h - 1)
        inside = (x >= 0) & (x <= self.w - 1) & (y >= 0) & (y <= self.h - 1)
        x, y = np.clip(x, 0, self.w - 1.001), np.clip(y, 0, self.h - 1.001)
        x0, y0 = x.astype(int), y.astype(int)
        fx, fy = x - x0, y - y0
        a = self.a
        v = (a[y0, x0] * (1 - fx) * (1 - fy) + a[y0, x0 + 1] * fx * (1 - fy) + a[y0 + 1, x0] * (1 - fx) * fy
             + a[y0 + 1, x0 + 1] * fx * fy)
        return np.where(inside, v, 0.0)


def crop_uv(lat, lon):
    lon0, lon1, lat0, lat1 = CROP
    return (lon - lon0) / (lon1 - lon0), (lat - lat0) / (lat1 - lat0)
