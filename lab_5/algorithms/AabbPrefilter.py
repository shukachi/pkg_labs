"""Векторное отсечение больших наборов отрезков (numpy).

* Outcodes / Classify — быстрая отбраковка по габаритам (AABB) на битовых масках uint8:
  отрезок целиком снаружи, если (c1 & c2) != 0; целиком внутри, если (c1 | c2) == 0.
  Обе проверки — только сравнения и битовые операции, без делений.
* ClipLB — векторный Лианг–Барски (та же ε-семантика, что и у скалярной версии).
* ClipAll — префильтр + Лианг–Барски только для «неясного» остатка.
"""
import numpy as np

from core.Eps import EPS
from core.Geometry import Rect


def Outcodes(x: np.ndarray, y: np.ndarray, rect: Rect) -> np.ndarray:
    c = (x < rect.xmin - EPS).astype(np.uint8)
    c |= (x > rect.xmax + EPS).astype(np.uint8) << 1
    c |= (y < rect.ymin - EPS).astype(np.uint8) << 2
    c |= (y > rect.ymax + EPS).astype(np.uint8) << 3
    return c


def Classify(x1, y1, x2, y2, rect: Rect):
    """(accept, reject, rest) — булевы маски."""
    c1 = Outcodes(x1, y1, rect)
    c2 = Outcodes(x2, y2, rect)
    accept = (c1 | c2) == 0
    reject = (c1 & c2) != 0
    return accept, reject, ~(accept | reject)


def ClipLB(x1, y1, x2, y2, rect: Rect):
    """Векторный Лианг–Барски. Возвращает (valid, cx1, cy1, cx2, cy2)."""
    dx, dy = x2 - x1, y2 - y1
    t0 = np.zeros_like(dx)
    t1 = np.ones_like(dx)
    ok = np.ones(dx.shape, dtype=bool)
    for p, q in ((-dx, x1 - rect.xmin), (dx, rect.xmax - x1),
                 (-dy, y1 - rect.ymin), (dy, rect.ymax - y1)):
        par = np.abs(p) <= EPS
        ok &= ~(par & (q < -EPS))
        r = q / np.where(par, 1.0, p)
        t0 = np.where(p < -EPS, np.maximum(t0, r), t0)
        t1 = np.where(p > EPS, np.minimum(t1, r), t1)
    ok &= t0 <= t1 + EPS
    t1 = np.maximum(t1, t0)
    cx1 = np.clip(x1 + t0 * dx, rect.xmin, rect.xmax)
    cy1 = np.clip(y1 + t0 * dy, rect.ymin, rect.ymax)
    cx2 = np.clip(x1 + t1 * dx, rect.xmin, rect.xmax)
    cy2 = np.clip(y1 + t1 * dy, rect.ymin, rect.ymax)
    return ok, cx1, cy1, cx2, cy2


def ClipAll(x1, y1, x2, y2, rect: Rect, prefilter: bool = True):
    """Отсекает весь набор. Возвращает (cx1, cy1, cx2, cy2, sel, stats), sel — индексы исходных
    отрезков, давших видимую часть. prefilter=False — «полный перебор»: Лианг–Барски для всех."""
    n = x1.shape[0]
    if not prefilter:
        ok, a, b, c, d = ClipLB(x1, y1, x2, y2, rect)
        sel = np.flatnonzero(ok)
        return a[sel], b[sel], c[sel], d[sel], sel, {"n": n, "accepted": 0, "rejected": 0, "rest": n}

    accept, reject, rest = Classify(x1, y1, x2, y2, rect)
    ia = np.flatnonzero(accept)
    ir = np.flatnonzero(rest)
    stats = {"n": n, "accepted": ia.size, "rejected": int(reject.sum()), "rest": ir.size}
    if ir.size:
        ok, a, b, c, d = ClipLB(x1[ir], y1[ir], x2[ir], y2[ir], rect)
        keep = np.flatnonzero(ok)
        ir = ir[keep]
        a, b, c, d = a[keep], b[keep], c[keep], d[keep]
    else:
        a = b = c = d = np.empty(0)
    sel = np.concatenate([ia, ir])
    return (np.concatenate([x1[ia], a]), np.concatenate([y1[ia], b]),
            np.concatenate([x2[ia], c]), np.concatenate([y2[ia], d]), sel, stats)
