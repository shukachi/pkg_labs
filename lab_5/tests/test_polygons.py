import math
import os
import random
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from algorithms import CyrusBeck, SutherlandHodgman, WeilerAtherton
from algorithms.CyrusBeck import ConvexClipper
from core.Geometry import Rect
from core.Polygon import PointsInRingsEvenOdd, SignedArea

WIN = ConvexClipper.FromRect(Rect(0, 0, 10, 10))


def Square(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def GridArea(rings, rect, n=600):
    """Эталон: площадь области rings (even-odd) внутри rect по сетке точек."""
    xs = rect.xmin + (np.arange(n) + 0.5) / n * rect.Width
    ys = rect.ymin + (np.arange(n) + 0.5) / n * rect.Height
    X, Y = np.meshgrid(xs, ys)
    if not rings:
        return 0.0
    ins = PointsInRingsEvenOdd(X, Y, rings)
    return ins.mean() * rect.Width * rect.Height


def EvenOddArea(rings, bounds, n=600):
    return GridArea(rings, bounds, n)


class TestSegmentsConvex(unittest.TestCase):
    def test_rect_equivalent(self):
        r = CyrusBeck.Clip((-5, 5, 15, 5), WIN)
        self.assertEqual(tuple(round(v, 9) for v in r), (0, 5, 10, 5))
        self.assertIsNone(CyrusBeck.Clip((-5, 11, 15, 11), WIN))

    def test_on_border_and_points(self):
        for seg in [(0, 0, 10, 0), (10, 0, 10, 10), (0, 10, 10, 10)]:
            r = CyrusBeck.Clip(seg, WIN)
            self.assertIsNotNone(r)
            self.assertAlmostEqual(math.hypot(r[2] - r[0], r[3] - r[1]), 10.0, places=6)
        for x, y in [(0, 0), (10, 10), (0, 10), (10, 0)]:
            self.assertIsNotNone(CyrusBeck.Clip((x, y, x, y), WIN))
        self.assertIsNone(CyrusBeck.Clip((-1e-4, 0, -1e-4, 0), WIN))

    def test_triangle(self):
        tri = ConvexClipper([(0, 0), (10, 0), (0, 10)])
        r = CyrusBeck.Clip((-5, 5, 15, 5), tri)
        self.assertAlmostEqual(r[0], 0, places=6)
        self.assertAlmostEqual(r[2], 5, places=6)
        self.assertIsNone(CyrusBeck.Clip((6, 6, 9, 9), tri))

    def test_cw_input_is_oriented(self):
        tri = ConvexClipper([(0, 10), (10, 0), (0, 0)])         # по часовой
        self.assertIsNotNone(CyrusBeck.Clip((1, 1, 2, 2), tri))

    def test_concave_clipper_rejected(self):
        with self.assertRaises(ValueError):
            ConvexClipper([(0, 0), (10, 0), (5, 2), (10, 10), (0, 10)])

    def test_random_vs_rect_algorithms(self):
        from algorithms import LiangBarsky
        rnd = random.Random(3)
        rect = Rect(0, 0, 10, 10)
        for _ in range(5000):
            seg = tuple(rnd.uniform(-15, 25) for _ in range(4))
            a = CyrusBeck.Clip(seg, WIN)
            b = LiangBarsky.Clip(seg, rect)
            self.assertEqual(a is None, b is None, seg)
            if a is not None:
                self.assertTrue(all(abs(u - v) < 1e-5 for u, v in zip(a, b)), (seg, a, b))


class TestSutherlandHodgman(unittest.TestCase):
    def test_overlap_square(self):
        r = SutherlandHodgman.Clip(Square(5, 5, 15, 15), WIN)
        self.assertAlmostEqual(abs(SignedArea(r)), 25.0, places=6)

    def test_inside_outside(self):
        self.assertAlmostEqual(abs(SignedArea(SutherlandHodgman.Clip(Square(2, 2, 4, 4), WIN))), 4.0)
        self.assertEqual(SutherlandHodgman.Clip(Square(20, 20, 30, 30), WIN), [])

    def test_triangle_through_corner(self):
        tri = [(-5, 5), (5, -5), (5, 5)]            # ребро проходит через вершину (0, 0)
        r = SutherlandHodgman.Clip(tri, WIN)
        self.assertAlmostEqual(abs(SignedArea(r)), 25.0, places=5)

    def test_window_inside_polygon(self):
        r = SutherlandHodgman.Clip(Square(-5, -5, 15, 15), WIN)
        self.assertAlmostEqual(abs(SignedArea(r)), 100.0, places=6)


class TestWeilerAtherton(unittest.TestCase):
    def Area(self, rings):
        """Площадь области результата по правилу чётности (кольца результата не пересекаются)."""
        return GridArea(rings, Rect(-1, -1, 11, 11), 800) if rings else 0.0

    def test_simple_overlap(self):
        r = WeilerAtherton.Clip([Square(5, 5, 15, 15)], WIN)
        self.assertEqual(len(r), 1)
        self.assertAlmostEqual(abs(SignedArea(r[0])), 25.0, places=6)

    def test_trivial_branches(self):
        self.assertEqual(WeilerAtherton.Clip([Square(20, 20, 30, 30)], WIN), [])           # снаружи
        r = WeilerAtherton.Clip([Square(2, 2, 4, 4)], WIN)                                  # внутри
        self.assertAlmostEqual(abs(SignedArea(r[0])), 4.0, places=6)
        r = WeilerAtherton.Clip([Square(-5, -5, 15, 15)], WIN)                              # окно внутри
        self.assertEqual(len(r), 1)
        self.assertAlmostEqual(abs(SignedArea(r[0])), 100.0, places=6)

    def test_concave_splits_into_two(self):
        """«П»-образная фигура, окно срезает перемычку -> две изолированные части."""
        u = [(1, 1), (9, 1), (9, 9), (7, 9), (7, 3), (3, 3), (3, 9), (1, 9)]
        win = ConvexClipper.FromRect(Rect(0, 5, 10, 10))
        r = WeilerAtherton.Clip([u], win)
        self.assertEqual(len(r), 2)
        self.assertAlmostEqual(sum(abs(SignedArea(x)) for x in r), 2 * 2 * 4, places=5)   # две ножки 2x4

    def test_sh_gives_bridge_on_same_input(self):
        """Демонстрация ограничения Сазерленда–Ходжмана: на той же фигуре он даёт одно кольцо."""
        u = [(1, 1), (9, 1), (9, 9), (7, 9), (7, 3), (3, 3), (3, 9), (1, 9)]
        win = ConvexClipper.FromRect(Rect(0, 5, 10, 10))
        self.assertEqual(len(WeilerAtherton.Clip([u], win)), 2)
        self.assertEqual(len([SutherlandHodgman.Clip(u, win)]), 1)

    def test_polygon_with_hole(self):
        outer = Square(-5, -5, 15, 15)
        hole = Square(3, 3, 7, 7)
        r = WeilerAtherton.Clip([outer, hole], WIN)
        self.assertAlmostEqual(self.Area(r), 100 - 16, delta=0.5)
        self.assertEqual(len(r), 2)                          # внешний контур окна + дыра

    def test_hole_partially_outside_window(self):
        outer = Square(-5, -5, 15, 15)
        hole = Square(7, 3, 13, 7)                           # дыра частично за правой границей
        r = WeilerAtherton.Clip([outer, hole], WIN)
        self.assertAlmostEqual(self.Area(r), 100 - 3 * 4, delta=0.5)
        self.assertEqual(len(r), 1)                          # дыра «вскрывается» в границу окна

    def test_hole_fully_outside_window(self):
        r = WeilerAtherton.Clip([Square(-50, -50, 50, 50), Square(20, 20, 30, 30)], WIN)
        self.assertEqual(len(r), 1)
        self.assertAlmostEqual(abs(SignedArea(r[0])), 100.0, places=6)

    def test_edge_through_window_vertex(self):
        tri = [(-5, 5), (5, -5), (5, 5)]
        r = WeilerAtherton.Clip([tri], WIN)
        self.assertEqual(len(r), 1)
        self.assertAlmostEqual(abs(SignedArea(r[0])), 25.0, places=5)

    def test_edge_exactly_through_two_vertices(self):
        tri = [(-5, -5), (15, 15), (-5, 15)]                 # диагональ окна
        r = WeilerAtherton.Clip([tri], WIN)
        self.assertEqual(len(r), 1)
        self.assertAlmostEqual(abs(SignedArea(r[0])), 50.0, places=5)

    def test_vertex_on_window_edge(self):
        poly = [(5, 0), (12, 5), (5, 10), (-2, 5)]           # вершины (5,0) и (5,10) на границе
        r = WeilerAtherton.Clip([poly], WIN)
        self.assertEqual(len(r), 1)
        ref = GridArea([poly], Rect(0, 0, 10, 10))
        self.assertAlmostEqual(abs(SignedArea(r[0])), ref, delta=0.3)

    def test_edge_along_window_border(self):
        """Многоугольник касается границы окна изнутри и снаружи."""
        inner = Square(0, 0, 5, 5)                           # два ребра на границе окна
        r = WeilerAtherton.Clip([inner], WIN)
        self.assertEqual(len(r), 1)
        self.assertAlmostEqual(abs(SignedArea(r[0])), 25.0, places=6)
        outer = Square(10, 0, 15, 5)                         # только касается по ребру x=10
        self.assertEqual(WeilerAtherton.Clip([outer], WIN), [])

    def test_polygon_equals_window(self):
        r = WeilerAtherton.Clip([Square(0, 0, 10, 10)], WIN)
        self.assertEqual(len(r), 1)
        self.assertAlmostEqual(abs(SignedArea(r[0])), 100.0, places=6)

    def test_self_intersecting_bowtie(self):
        bow = [(2, 2), (8, 8), (8, 2), (2, 8)]               # «бабочка»: две части по even-odd
        r = WeilerAtherton.Clip([bow], WIN)
        self.assertAlmostEqual(self.Area(r), GridArea([bow], Rect(0, 0, 10, 10)), delta=0.5)
        self.assertEqual(len(r), 2)

    def test_self_intersecting_star(self):
        pts = []
        for k in range(5):
            a = math.pi / 2 + k * 4 * math.pi / 5
            pts.append((5 + 8 * math.cos(a), 5 + 8 * math.sin(a)))     # пентаграмма {5/2}
        r = WeilerAtherton.Clip([pts], WIN)
        ref = GridArea([pts], Rect(0, 0, 10, 10))
        self.assertAlmostEqual(self.Area(r), ref, delta=0.6)

    def test_zero_area_window_rejected(self):
        with self.assertRaises(ValueError):
            ConvexClipper.FromRect(Rect(0, 0, 0, 10))

    def test_nonrect_convex_clipper(self):
        hexa = ConvexClipper([(5 + 5 * math.cos(k * math.pi / 3), 5 + 5 * math.sin(k * math.pi / 3))
                              for k in range(6)])
        r = WeilerAtherton.Clip([Square(0, 0, 10, 10)], hexa)
        self.assertEqual(len(r), 1)
        self.assertAlmostEqual(abs(SignedArea(r[0])), 3 * math.sqrt(3) / 2 * 25, places=5)


class TestWeilerAthertonRandom(unittest.TestCase):
    def test_random_polygons_vs_raster(self):
        rnd = random.Random(2024)
        rect = Rect(0, 0, 10, 10)
        for case in range(60):
            n = rnd.randint(3, 9)
            rings = []
            for _ in range(rnd.randint(1, 3)):
                cx, cy = rnd.uniform(-2, 12), rnd.uniform(-2, 12)
                pts = sorted(((rnd.uniform(0, 2 * math.pi), rnd.uniform(1, 7)) for _ in range(n)))
                rings.append([(cx + r * math.cos(a), cy + r * math.sin(a)) for a, r in pts])
            res = WeilerAtherton.Clip(rings, WIN)
            region = PointsInRingsEvenOdd
            n_pts = 500
            xs = (np.arange(n_pts) + 0.5) / n_pts * 10
            X, Y = np.meshgrid(xs, xs)
            expected = region(X, Y, rings)
            got = region(X, Y, res) if res else np.zeros_like(expected)
            mismatch = (expected != got).mean() * 100.0
            self.assertLess(mismatch, 0.1, f"case {case}: расхождение {mismatch:.3f}% площади окна")


if __name__ == "__main__":
    unittest.main()
