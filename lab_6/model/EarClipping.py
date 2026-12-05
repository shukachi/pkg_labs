import math

from model.Contours import PointInPolygon, SegmentsIntersect, SegmentDistToPoint

EPS = 1e-9


def _Cross(o, a, b):
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])


def _FindBridge(pts, outer_idx, hole_idx):
    outer = [pts[i] for i in outer_idx]
    hole = [pts[i] for i in hole_idx]
    cands = sorted(((math.dist(pts[h], pts[o]), hi, oi)
                    for hi, h in enumerate(hole_idx) for oi, o in enumerate(outer_idx)))
    for _, hi, oi in cands:
        a, b = hole[hi], outer[oi]
        ok = True
        for k in range(len(outer)):
            c, d = outer[k], outer[(k + 1) % len(outer)]
            if k == oi or (k + 1) % len(outer) == oi:
                continue
            if SegmentsIntersect(a, b, c, d):
                ok = False
                break
        if ok:
            for k in range(len(hole)):
                c, d = hole[k], hole[(k + 1) % len(hole)]
                if k == hi or (k + 1) % len(hole) == hi:
                    continue
                if SegmentsIntersect(a, b, c, d):
                    ok = False
                    break
        if ok:
            for p in outer + hole:
                if p != a and p != b and SegmentDistToPoint(p, a, b) < 1e-7:
                    ok = False
                    break
        if ok:
            mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
            if not PointInPolygon(mid, outer) or PointInPolygon(mid, hole):
                ok = False
        if ok:
            return hi, oi
    raise RuntimeError("не найден мост между отверстием и внешним контуром")


def _InTriangle(p, a, b, c):
    d1, d2, d3 = _Cross(a, b, p), _Cross(b, c, p), _Cross(c, a, p)
    return d1 >= -EPS and d2 >= -EPS and d3 >= -EPS


def TriangulateWithHole(outer, hole):
    n_out, n_hole = len(outer), len(hole)
    pts = list(outer) + list(hole)
    outer_idx = list(range(n_out))
    hole_idx = list(range(n_out + n_hole - 1, n_out - 1, -1))

    hi, oi = _FindBridge(pts, outer_idx, hole_idx)
    poly = (outer_idx[:oi + 1] + hole_idx[hi:] + hole_idx[:hi + 1]
            + [outer_idx[oi]] + outer_idx[oi + 1:])

    tris = []
    guard = 0
    while len(poly) > 3:
        guard += 1
        if guard > 10 * (n_out + n_hole) ** 2:
            raise RuntimeError("отрезание ушей зациклилось")
        n = len(poly)
        found = False
        for k in range(n):
            ia, ib, ic = poly[k - 1], poly[k], poly[(k + 1) % n]
            a, b, c = pts[ia], pts[ib], pts[ic]
            if _Cross(a, b, c) <= EPS:
                continue
            bad = False
            for j in range(n):
                ij = poly[j]
                if ij in (ia, ib, ic):
                    continue
                p = pts[ij]
                if p == a or p == b or p == c:
                    continue
                if _InTriangle(p, a, b, c):
                    bad = True
                    break
            if bad:
                continue
            tris.append((ia, ib, ic))
            del poly[k]
            found = True
            break
        if not found:
            raise RuntimeError("не найдено ни одного «уха»: многоугольник вырожден")
    ia, ib, ic = poly
    if _Cross(pts[ia], pts[ib], pts[ic]) > EPS:
        tris.append((ia, ib, ic))
    return tris
