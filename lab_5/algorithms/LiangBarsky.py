"""Алгоритм Лианга–Барски (параметрический подход).

Отрезок P(t) = P1 + t*(P2 - P1), t in [0, 1]. Для каждой границы p*t <= q.
|p| <= ε означает параллельность границе: тогда q < -ε -> отрезок снаружи.
Окно замкнутое: отрезок на границе виден.
"""
from typing import Optional

from core.Eps import EPS, IsZero, Gt, Lt
from core.Geometry import Rect, Segment
from core.OpCounter import OpCounter


def Clip(seg: Segment, rect: Rect, ops: Optional[OpCounter] = None) -> Optional[Segment]:
    x1, y1, x2, y2 = seg
    dx, dy = x2 - x1, y2 - y1
    t0, t1 = 0.0, 1.0
    n_div = 0
    n_cmp = 0

    for p, q in ((-dx, x1 - rect.xmin), (dx, rect.xmax - x1),
                 (-dy, y1 - rect.ymin), (dy, rect.ymax - y1)):
        n_cmp += 1
        if IsZero(p):
            if q < -EPS:                # параллельно границе и снаружи
                if ops is not None:
                    ops.Add(add=6, cmp=n_cmp, div=n_div)
                return None
            continue
        r = q / p
        n_div += 1
        n_cmp += 2
        if p < 0:                       # вход в полуплоскость
            if Gt(r, t1):
                if ops is not None:
                    ops.Add(add=6, cmp=n_cmp, div=n_div)
                return None
            if r > t0:
                t0 = r
        else:                           # выход из полуплоскости
            if Lt(r, t0):
                if ops is not None:
                    ops.Add(add=6, cmp=n_cmp, div=n_div)
                return None
            if r < t1:
                t1 = r

    if t1 < t0:                         # t0 > t1 в пределах ε: отрезок вырождается в точку касания
        t1 = t0

    n_mul = 0
    n_add = 6                           # dx, dy и 4 значения q
    nx1, ny1, nx2, ny2 = x1, y1, x2, y2
    if t0 > 0.0:
        nx1, ny1 = x1 + t0 * dx, y1 + t0 * dy
        n_mul += 2
        n_add += 2
    if t1 < 1.0:
        nx2, ny2 = x1 + t1 * dx, y1 + t1 * dy
        n_mul += 2
        n_add += 2
    if ops is not None:
        ops.Add(mul=n_mul, div=n_div, add=n_add, cmp=n_cmp)
    return rect.ClampSegment(nx1, ny1, nx2, ny2)
