"""Алгоритм Сазерленда–Ходжмана: отсечение многоугольника выпуклым отсекателем.

Подходит для выпуклых (и простых вогнутых) многоугольников, но для вогнутых результат
может содержать «мостики» вдоль границы — ограничение алгоритма. Для вогнутых фигур,
дыр и распада на части используется Уайлер–Атертон.
"""
from typing import List, Tuple

from algorithms.CyrusBeck import ConvexClipper
from core.Eps import EPS
from core.Polygon import DedupRing

Point = Tuple[float, float]


def Clip(ring: List[Point], clipper: ConvexClipper) -> List[Point]:
    out = DedupRing(ring)
    for i in range(len(clipper)):
        inp, out = out, []
        if not inp:
            break
        s = inp[-1]
        ds = clipper.Dist(i, s[0], s[1])
        for e in inp:
            de = clipper.Dist(i, e[0], e[1])
            e_in, s_in = de >= -EPS, ds >= -EPS
            if e_in:
                if not s_in:
                    out.append(_Cross(s, e, ds, de))
                out.append(e)
            elif s_in:
                out.append(_Cross(s, e, ds, de))
            s, ds = e, de
    out = DedupRing(out)
    return out if len(out) >= 3 else []


def _Cross(s: Point, e: Point, ds: float, de: float) -> Point:
    den = ds - de
    t = ds / den if den != 0.0 else 0.0
    t = min(max(t, 0.0), 1.0)
    return (s[0] + t * (e[0] - s[0]), s[1] + t * (e[1] - s[1]))
