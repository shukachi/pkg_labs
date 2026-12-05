import math

import numpy as np

EPS = 1e-9


def ClipNear(poly):
    out = []
    n = len(poly)
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        da, db = a[2] + a[3], b[2] + b[3]
        if da >= 0:
            out.append(a)
        if (da >= 0) != (db >= 0):
            t = da / (da - db)
            out.append(tuple(a[k] + t * (b[k] - a[k]) for k in range(4)))
    return out


def ToScreen(c, w_px, h_px):
    w = c[3]
    return ((c[0] / w + 1.0) * 0.5 * w_px, (1.0 - c[1] / w) * 0.5 * h_px, c[2] / w)


class Rasterizer:
    def __init__(self, width, height, background=(238, 240, 244)):
        self.W, self.H = int(width), int(height)
        self.background = background
        self.Clear()

    def Clear(self):
        self.zbuf = np.full((self.H, self.W), np.inf, dtype=np.float64)
        self.color = np.empty((self.H, self.W, 3), dtype=np.uint8)
        self.color[:] = self.background

    def Coverage(self):
        return np.isfinite(self.zbuf)

    def DrawTriangle(self, c0, c1, c2, rgb):
        poly = ClipNear([tuple(c0), tuple(c1), tuple(c2)])
        if len(poly) < 3:
            return
        pts = [ToScreen(c, self.W, self.H) for c in poly]
        for i in range(1, len(pts) - 1):
            self._Fill(pts[0], pts[i], pts[i + 1], rgb)

    def _Fill(self, p0, p1, p2, rgb):
        x0, y0, z0 = p0
        x1, y1, z1 = p1
        x2, y2, z2 = p2
        area = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
        if abs(area) < 1e-12:
            return
        minx = max(0, int(math.floor(min(x0, x1, x2))))
        maxx = min(self.W - 1, int(math.ceil(max(x0, x1, x2))))
        miny = max(0, int(math.floor(min(y0, y1, y2))))
        maxy = min(self.H - 1, int(math.ceil(max(y0, y1, y2))))
        if minx > maxx or miny > maxy:
            return
        xs = np.arange(minx, maxx + 1) + 0.5
        ys = np.arange(miny, maxy + 1) + 0.5
        X, Y = np.meshgrid(xs, ys)
        w0 = ((x1 - X) * (y2 - Y) - (x2 - X) * (y1 - Y)) / area
        w1 = ((x2 - X) * (y0 - Y) - (x0 - X) * (y2 - Y)) / area
        w2 = 1.0 - w0 - w1
        z = w0 * z0 + w1 * z1 + w2 * z2
        zb = self.zbuf[miny:maxy + 1, minx:maxx + 1]
        m = (w0 >= -EPS) & (w1 >= -EPS) & (w2 >= -EPS) & (z >= -1.0) & (z <= 1.0) & (z < zb)
        if not m.any():
            return
        zb[m] = z[m]
        self.color[miny:maxy + 1, minx:maxx + 1][m] = rgb


def ReferenceRender(clip, triangles, colors, width, height, background=(238, 240, 244)):
    zb = [[math.inf] * width for _ in range(height)]
    img = [[background] * width for _ in range(height)]
    for (ia, ib, ic), rgb in zip(triangles, colors):
        poly = ClipNear([tuple(clip[ia]), tuple(clip[ib]), tuple(clip[ic])])
        if len(poly) < 3:
            continue
        pts = [ToScreen(c, width, height) for c in poly]
        for i in range(1, len(pts) - 1):
            (x0, y0, z0), (x1, y1, z1), (x2, y2, z2) = pts[0], pts[i], pts[i + 1]
            area = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
            if abs(area) < 1e-12:
                continue
            for py in range(height):
                for px in range(width):
                    X, Y = px + 0.5, py + 0.5
                    w0 = ((x1 - X) * (y2 - Y) - (x2 - X) * (y1 - Y)) / area
                    w1 = ((x2 - X) * (y0 - Y) - (x0 - X) * (y2 - Y)) / area
                    w2 = 1.0 - w0 - w1
                    if w0 < -EPS or w1 < -EPS or w2 < -EPS:
                        continue
                    z = w0 * z0 + w1 * z1 + w2 * z2
                    if -1.0 <= z <= 1.0 and z < zb[py][px]:
                        zb[py][px] = z
                        img[py][px] = rgb
    return img, zb
