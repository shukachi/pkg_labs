import math

from core import Mat4


def ClipSegmentNear(a, b):
    da, db = a[2] + a[3], b[2] + b[3]
    if da < 0 and db < 0:
        return None
    if da >= 0 and db >= 0:
        return a, b
    t = da / (da - db)
    p = tuple(a[k] + t * (b[k] - a[k]) for k in range(4))
    return (a, p) if da >= 0 else (p, b)


def ToPixel(c, w_px, h_px):
    w = c[3]
    return ((c[0] / w + 1.0) * 0.5 * w_px, (1.0 - c[1] / w) * 0.5 * h_px)


def ProjectSegment(PV, p, q, w_px, h_px):
    a = Mat4.MulVec4(PV, (p[0], p[1], p[2], 1.0))
    b = Mat4.MulVec4(PV, (q[0], q[1], q[2], 1.0))
    r = ClipSegmentNear(a, b)
    if r is None:
        return None
    return ToPixel(r[0], w_px, h_px), ToPixel(r[1], w_px, h_px)


def Dashes(p, q, dash=8.0, gap=5.0):
    dx, dy = q[0] - p[0], q[1] - p[1]
    L = math.hypot(dx, dy)
    if L < 1e-9 or L > 1e6:
        return []
    ux, uy = dx / L, dy / L
    out, s = [], 0.0
    while s < L:
        e = min(s + dash, L)
        out.append(((p[0] + ux * s, p[1] + uy * s), (p[0] + ux * e, p[1] + uy * e)))
        s += dash + gap
    return out


def VisibleEdges(triangles, front_mask):
    s = set()
    for (a, b, c), f in zip(triangles, front_mask):
        if f:
            for u, v in ((a, b), (b, c), (c, a)):
                s.add((u, v) if u < v else (v, u))
    return s
