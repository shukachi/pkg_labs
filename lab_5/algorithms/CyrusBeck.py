"""Алгоритм Сайруса–Бека: отсечение отрезка выпуклым многоугольником (параметрический).

Для ребра i с внутренней единичной нормалью n_i условие: n_i·(P(t) - A_i) >= 0.
Здесь же класс ConvexClipper — подготовленный выпуклый отсекатель (CCW, нормали, периметр),
общий для Сайруса–Бека, Сазерленда–Ходжмана и Уайлера–Атертона.
"""
import math
from typing import List, Optional, Tuple

from core.Eps import EPS
from core.Geometry import Rect, Segment
from core.OpCounter import OpCounter
from core.Polygon import DedupRing, IsConvex, OrientCCW, SignedArea


class ConvexClipper:
    def __init__(self, poly, validate: bool = True):
        ring = DedupRing(poly)
        if validate:
            if len(ring) < 3 or abs(SignedArea(ring)) <= EPS:
                raise ValueError("Отсекатель вырожден (нулевая площадь или меньше 3 вершин)")
            if not IsConvex(ring):
                raise ValueError("Отсекатель должен быть выпуклым многоугольником")
        self.V: List[Tuple[float, float]] = OrientCCW(ring)
        n = len(self.V)
        self.N: List[Tuple[float, float]] = []       # внутренние единичные нормали
        self.cum: List[float] = []                   # длина периметра до начала ребра i
        self.L: List[float] = []                     # длины рёбер
        acc = 0.0
        for i in range(n):
            ax, ay = self.V[i]
            bx, by = self.V[(i + 1) % n]
            ex, ey = bx - ax, by - ay
            ln = math.hypot(ex, ey) or 1.0
            self.N.append((-ey / ln, ex / ln))
            self.cum.append(acc)
            self.L.append(ln)
            acc += ln
        self.perimeter = acc
        xs = [p[0] for p in self.V]
        ys = [p[1] for p in self.V]
        self.scale = max(max(xs) - min(xs), max(ys) - min(ys), 1.0)

    def Expanded(self, deltas) -> "ConvexClipper":
        """Отсекатель, у которого ребро i сдвинуто наружу на deltas[i]."""
        n = len(self.V)
        c = [self.N[i][0] * self.V[i][0] + self.N[i][1] * self.V[i][1] - deltas[i] for i in range(n)]
        out = []
        for i in range(n):
            n0, n1 = self.N[i - 1], self.N[i]
            det = n0[0] * n1[1] - n0[1] * n1[0]
            if abs(det) < 1e-12:                 # соседние рёбра коллинеарны
                out.append((self.V[i][0] - deltas[i] * n1[0], self.V[i][1] - deltas[i] * n1[1]))
            else:
                out.append(((c[i - 1] * n1[1] - n0[1] * c[i]) / det,
                            (n0[0] * c[i] - c[i - 1] * n1[0]) / det))
        return ConvexClipper(out, validate=False)

    @staticmethod
    def FromRect(r: Rect) -> "ConvexClipper":
        return ConvexClipper([(r.xmin, r.ymin), (r.xmax, r.ymin), (r.xmax, r.ymax), (r.xmin, r.ymax)])

    def __len__(self):
        return len(self.V)

    def Dist(self, i: int, x: float, y: float) -> float:
        """Расстояние со знаком до прямой ребра i (> 0 внутри)."""
        nx, ny = self.N[i]
        ax, ay = self.V[i]
        return nx * (x - ax) + ny * (y - ay)

    def Contains(self, x: float, y: float, eps: float = EPS) -> bool:
        return all(self.Dist(i, x, y) >= -eps for i in range(len(self.V)))

    def Push(self, x: float, y: float) -> Tuple[float, float]:
        """Прижимает точку, оказавшуюся чуть снаружи, к границе (проекция по нормалям)."""
        for _ in range(4):
            moved = False
            for i in range(len(self.V)):
                d = self.Dist(i, x, y)
                if d < 0.0:
                    x -= d * self.N[i][0]
                    y -= d * self.N[i][1]
                    moved = True
            if not moved:
                break
        return x, y


def ClipParams(x1: float, y1: float, x2: float, y2: float, clipper: ConvexClipper,
               eps: float = EPS, ops: Optional[OpCounter] = None):
    """(t0, t1, e0, e1) или None. e0/e1 — индексы рёбер входа/выхода (-1, если конец внутри).
    eps — допуск: отсекатель считается замкнутым и «утолщённым» наружу на eps."""
    dx, dy = x2 - x1, y2 - y1
    t0, t1 = 0.0, 1.0
    e0 = e1 = -1
    V, N = clipper.V, clipper.N
    for i in range(len(V)):
        nx, ny = N[i]
        ax, ay = V[i]
        num = nx * (x1 - ax) + ny * (y1 - ay) + eps
        den = nx * dx + ny * dy
        if ops is not None:
            ops.Add(mul=4, add=5, cmp=2)
        if abs(den) <= 1e-12 * (abs(dx) + abs(dy)):   # параллельно ребру (допуск относительный)
            if num < 0.0:
                return None
            continue
        t = -num / den
        if ops is not None:
            ops.Add(div=1, cmp=1)
        if den > 0.0:                       # входим в полуплоскость
            if t > t0:
                t0, e0 = t, i
        else:                               # выходим
            if t < t1:
                t1, e1 = t, i
        if t0 > t1:
            return None
    return t0, t1, e0, e1


def Clip(seg: Segment, clipper: ConvexClipper, ops: Optional[OpCounter] = None) -> Optional[Segment]:
    x1, y1, x2, y2 = seg
    r = ClipParams(x1, y1, x2, y2, clipper, EPS, ops)
    if r is None:
        return None
    t0, t1, _, _ = r
    dx, dy = x2 - x1, y2 - y1
    if ops is not None:
        ops.Add(mul=4, add=6)
    ax, ay = clipper.Push(x1 + t0 * dx, y1 + t0 * dy)
    bx, by = clipper.Push(x1 + t1 * dx, y1 + t1 * dy)
    return (ax, ay, bx, by)
