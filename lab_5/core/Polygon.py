"""Базовые операции над кольцами (многоугольниками).

Кольцо — список вершин [(x, y), ...] без повтора первой вершины в конце.
"""
import math
from typing import List, Tuple

Point = Tuple[float, float]
Ring = List[Point]


def SignedArea(ring: Ring) -> float:
    """Знаковая площадь: > 0 для обхода против часовой стрелки (CCW)."""
    s = 0.0
    n = len(ring)
    for i in range(n):
        x1, y1 = ring[i]
        x2, y2 = ring[(i + 1) % n]
        s += x1 * y2 - x2 * y1
    return s * 0.5


def DedupRing(ring, eps: float = 1e-9) -> Ring:
    """Убирает подряд идущие одинаковые вершины (и последнюю, если она равна первой)."""
    out: Ring = []
    for p in ring:
        if not out or abs(p[0] - out[-1][0]) > eps or abs(p[1] - out[-1][1]) > eps:
            out.append((p[0], p[1]))
    while len(out) > 1 and abs(out[0][0] - out[-1][0]) <= eps and abs(out[0][1] - out[-1][1]) <= eps:
        out.pop()
    return out


def OrientCCW(ring: Ring) -> Ring:
    return ring if SignedArea(ring) >= 0 else ring[::-1]


def IsConvex(ring: Ring, eps: float = 1e-9) -> bool:
    """Выпуклость (коллинеарные вершины допускаются). Самопересекающееся кольцо -> False."""
    n = len(ring)
    if n < 3:
        return False
    sign = 0
    total_turn = 0.0
    for i in range(n):
        x0, y0 = ring[i]
        x1, y1 = ring[(i + 1) % n]
        x2, y2 = ring[(i + 2) % n]
        cr = (x1 - x0) * (y2 - y1) - (y1 - y0) * (x2 - x1)
        if abs(cr) <= eps:
            continue
        s = 1 if cr > 0 else -1
        if sign == 0:
            sign = s
        elif s != sign:
            return False
        total_turn += math.atan2(cr, (x1 - x0) * (x2 - x1) + (y1 - y0) * (y2 - y1))
    return sign != 0 and abs(abs(total_turn) - 2 * math.pi) < 1e-6


def PointInRing(x: float, y: float, ring: Ring) -> bool:
    """Чётно-нечётное правило (ray casting) для одного кольца."""
    inside = False
    n = len(ring)
    for i in range(n):
        x1, y1 = ring[i]
        x2, y2 = ring[(i + 1) % n]
        if (y1 > y) != (y2 > y):
            if x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
                inside = not inside
    return inside


def PointsInRingsEvenOdd(xs, ys, rings):
    """Векторная проверка принадлежности точек области, заданной набором колец (even-odd).
    Область = XOR областей отдельных колец, поэтому дыры, самопересечения и вложенность
    обрабатываются единообразно."""
    import numpy as np
    inside = np.zeros(np.shape(xs), dtype=bool)
    for ring in rings:
        n = len(ring)
        for i in range(n):
            x1, y1 = ring[i]
            x2, y2 = ring[(i + 1) % n]
            if y1 == y2:
                continue
            cond = (y1 > ys) != (y2 > ys)
            xint = x1 + (ys - y1) * (x2 - x1) / (y2 - y1)
            inside ^= cond & (xs < xint)
    return inside
