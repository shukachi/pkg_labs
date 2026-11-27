"""Модель сцены: данные + вычисление отсечения выбранным алгоритмом."""
import math
import random
import time
from dataclasses import dataclass, field
from typing import List, Optional

from algorithms import CohenSutherland, CyrusBeck, LiangBarsky, MidPoint, SutherlandHodgman, WeilerAtherton
from algorithms.CyrusBeck import ConvexClipper
from core.Geometry import Rect
from core.OpCounter import OpCounter
from core.Polygon import DedupRing, SignedArea

# (название, вид, функция). Виды: seg_rect — отрезки/окно, seg_poly — отрезки/выпуклый
# многоугольник, poly — многоугольник/выпуклый отсекатель.
ALGORITHMS = [
    ("Сазерленд–Коэн (отрезки)", "seg_rect"),
    ("Лианг–Барски (отрезки)", "seg_rect"),
    ("Средней точки (отрезки)", "seg_rect"),
    ("Сайрус–Бек (отрезки, выпуклый многоугольник)", "seg_poly"),
    ("Сазерленд–Ходжман (многоугольник)", "poly"),
    ("Уайлер–Атертон (многоугольник)", "poly"),
]
SEG_FUNCS = {0: CohenSutherland.Clip, 1: LiangBarsky.Clip, 2: MidPoint.Clip}
OPS_LIMIT = 20000          # для статистики операций берём не более стольких отрезков


@dataclass
class Result:
    segs: List = field(default_factory=list)       # [(индекс исходного отрезка, (x1,y1,x2,y2))]
    rings: List = field(default_factory=list)      # кольца результата (для многоугольников)
    ms: float = 0.0
    error: str = ""
    info: dict = field(default_factory=dict)


class Scene:
    def __init__(self):
        self.segments: List[list] = []
        self.rings: List[list] = []                # кольца: [[x, y], ...]
        self.rect = Rect(0.0, 0.0, 10.0, 10.0)
        self.clip_poly: List[list] = [[2.0, 1.0], [9.0, 2.0], [8.0, 8.0], [3.0, 9.0], [0.5, 5.0]]

    # ---------- вычисление ----------
    def Clipper(self, use_poly: bool) -> ConvexClipper:
        if use_poly:
            return ConvexClipper([tuple(p) for p in self.clip_poly])
        return ConvexClipper.FromRect(self.rect)

    def Compute(self, algo: int, use_poly: bool) -> Result:
        kind = ALGORITHMS[algo][1]
        res = Result()
        t0 = time.perf_counter()
        try:
            if kind == "seg_rect":
                f = SEG_FUNCS[algo]
                for i, s in enumerate(self.segments):
                    r = f(tuple(s), self.rect)
                    if r is not None:
                        res.segs.append((i, r))
                res.info.update(self._OpsInfo())
            elif kind == "seg_poly":
                clipper = self.Clipper(True)
                for i, s in enumerate(self.segments):
                    r = CyrusBeck.Clip(tuple(s), clipper)
                    if r is not None:
                        res.segs.append((i, r))
            else:
                clipper = self.Clipper(use_poly)
                rings = [[tuple(p) for p in r] for r in self.rings if len(r) >= 3]
                if algo == 4:
                    for r in rings:
                        out = SutherlandHodgman.Clip(r, clipper)
                        if out:
                            res.rings.append(out)
                else:
                    res.rings, st = WeilerAtherton.ClipEx(rings, clipper)
                    res.info.update(st)
        except ValueError as e:
            res.error = str(e)
        res.ms = (time.perf_counter() - t0) * 1000.0
        return res

    def _OpsInfo(self) -> dict:
        segs = self.segments[:OPS_LIMIT]
        if not segs:
            return {}
        sc, lb = OpCounter(), OpCounter()
        for s in segs:
            CohenSutherland.Clip(tuple(s), self.rect, sc)
            LiangBarsky.Clip(tuple(s), self.rect, lb)
        n = len(segs)
        return {"ops_n": n, "sc_mul": sc.mul, "sc_div": sc.div, "lb_mul": lb.mul, "lb_div": lb.div}

    # ---------- данные ----------
    def Clear(self):
        self.segments.clear()
        self.rings.clear()

    def SetSegments(self, segs):
        self.segments = [list(map(float, s)) for s in segs]
        self.rings = []

    def SetRings(self, rings):
        self.rings = [[list(map(float, p)) for p in r] for r in rings]
        self.segments = []

    def Bounds(self):
        xs, ys = [self.rect.xmin, self.rect.xmax], [self.rect.ymin, self.rect.ymax]
        for s in self.segments:
            xs += [s[0], s[2]]
            ys += [s[1], s[3]]
        for r in self.rings:
            for p in r:
                xs.append(p[0])
                ys.append(p[1])
        return min(xs), min(ys), max(xs), max(ys)

    def RandomSegments(self, n: int, seed: Optional[int] = None):
        rnd = random.Random(seed)
        r = self.rect
        w, h = max(r.Width, 1.0), max(r.Height, 1.0)
        self.segments = [[rnd.uniform(r.xmin - w, r.xmax + w), rnd.uniform(r.ymin - h, r.ymax + h),
                          rnd.uniform(r.xmin - w, r.xmax + w), rnd.uniform(r.ymin - h, r.ymax + h)]
                         for _ in range(n)]
        self.rings = []


def Square(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def _Star():
    return [(5 + 8 * math.cos(math.pi / 2 + k * 4 * math.pi / 5),
             5 + 8 * math.sin(math.pi / 2 + k * 4 * math.pi / 5)) for k in range(5)]


# название -> (вид данных, данные, окно, рекомендуемый алгоритм)
EXAMPLES = {
    "Отрезки: общий пример": ("seg", [
        (1, 1, 9, 9), (-3, 5, 13, 5), (5, -3, 5, 13), (-2, -2, -1, 12), (2, 8, 14, 11),
        (-4, 3, 4, 14), (6, 6, 15, 2), (12, 1, 12, 9), (3, 3, 4, 4), (-5, 9, 5, -1)],
        Rect(0, 0, 10, 10), 0),
    "Отрезки: границы и вершины (вырожденные)": ("seg", [
        (0, 0, 10, 0), (0, 10, 10, 10), (0, 0, 0, 10), (10, 0, 10, 10),            # на сторонах окна
        (-5, 0, 15, 0), (10, -5, 10, 15),                                            # вдоль границы, шире окна
        (0, 0, 0, 0), (10, 0, 10, 0), (0, 10, 0, 10), (10, 10, 10, 10),            # точки в вершинах
        (-1e-5, -1e-5, -1e-5, -1e-5),                                                # точка у вершины снаружи
        (-5, -5, 15, 15), (-5, 15, 15, -5),                                          # диагонали через вершины
        (-5, 5, 5, -5), (-5, 4, 4, -5),                                              # касание угла / промах
        (-5, 5, 15, 5), (5, -5, 5, 15), (-5, 11, 15, 11)],                           # параллельные границам
        Rect(0, 0, 10, 10), 0),
    "Многоугольник: вогнутый, распад на части": ("poly", [
        [(1, 1), (9, 1), (9, 9), (7, 9), (7, 3), (3, 3), (3, 9), (1, 9)]], Rect(0, 5, 10, 10), 5),
    "Многоугольник: с дырой (дыра частично за окном)": ("poly", [
        Square(-5, -5, 15, 15), Square(7, 3, 13, 7), Square(1, 1, 4, 4)], Rect(0, 0, 10, 10), 5),
    "Многоугольник: рёбра через вершины окна": ("poly", [
        [(-5, 5), (5, -5), (5, 5)], [(-5, -5), (-5, 15), (15, 15)]], Rect(0, 0, 10, 10), 5),
    "Многоугольник: самопересечения (бабочка)": ("poly", [
        [(2, 2), (8, 8), (8, 2), (2, 8)]], Rect(0, 0, 10, 10), 5),
    "Многоугольник: звезда {5/2}": ("poly", [_Star()], Rect(0, 0, 10, 10), 5),
}
