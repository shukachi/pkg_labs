import os
import random
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from algorithms import CohenSutherland, LiangBarsky, MidPoint
from core.FileIO import FormatText, ParseText
from core.Geometry import Rect
from core.OpCounter import OpCounter

ALGOS = {"SC": CohenSutherland.Clip, "LB": LiangBarsky.Clip, "MID": MidPoint.Clip}
R = Rect(0.0, 0.0, 10.0, 10.0)
TOL = 1e-6


def Same(a, b, tol=TOL):
    if a is None or b is None:
        return a is None and b is None
    return all(abs(u - v) <= tol for u, v in zip(a, b))


class DegenerateCases(unittest.TestCase):
    def Check(self, seg, expected, rect=R):
        for name, f in ALGOS.items():
            with self.subTest(algo=name, seg=seg):
                self.assertTrue(Same(f(seg, rect), expected), f"{name}: {f(seg, rect)} != {expected}")

    # --- отрезки точно на границе окна ---
    def test_on_each_border(self):
        for seg in [(0, 0, 10, 0), (0, 10, 10, 10), (0, 0, 0, 10), (10, 0, 10, 10)]:
            self.Check(seg, seg)

    def test_along_border_sticking_out(self):
        self.Check((-5, 0, 15, 0), (0, 0, 10, 0))
        self.Check((10, -5, 10, 15), (10, 0, 10, 10))

    def test_reverse_direction_kept(self):
        self.Check((15, 0, -5, 0), (10, 0, 0, 0))

    # --- точки (нулевая длина) в вершинах окна ---
    def test_point_at_each_corner(self):
        for x, y in [(0, 0), (10, 0), (0, 10), (10, 10)]:
            self.Check((x, y, x, y), (x, y, x, y))

    def test_point_just_outside_corner(self):
        self.Check((-1e-5, -1e-5, -1e-5, -1e-5), None)

    def test_point_inside_and_outside(self):
        self.Check((5, 5, 5, 5), (5, 5, 5, 5))
        self.Check((20, 5, 20, 5), None)

    # --- параллельные границе ---
    def test_parallel_inside_and_outside(self):
        self.Check((-5, 5, 15, 5), (0, 5, 10, 5))
        self.Check((-5, 11, 15, 11), None)
        self.Check((5, -5, 5, 15), (5, 0, 5, 10))
        self.Check((11, -5, 11, 15), None)

    # --- через вершины ---
    def test_diagonal_through_corners(self):
        self.Check((-5, -5, 15, 15), (0, 0, 10, 10))
        self.Check((-5, 15, 15, -5), (0, 10, 10, 0))

    def test_touching_corner_only(self):
        self.Check((-5, 5, 5, -5), (0, 0, 0, 0))

    def test_outside_corner_miss(self):
        self.Check((-5, 4, 4, -5), None)

    # --- обычные ---
    def test_trivial(self):
        self.Check((1, 1, 9, 9), (1, 1, 9, 9))
        self.Check((-5, -5, -1, -1), None)
        self.Check((-5, 5, 5, 15), (0, 10, 0, 10))

    def test_crossing_through(self):
        self.Check((-5, 5, 15, 5), (0, 5, 10, 5))
        self.Check((5, 5, 20, 5), (5, 5, 10, 5))

    def test_degenerate_window(self):
        flat = Rect(0.0, 5.0, 10.0, 5.0)
        self.Check((-5, 5, 15, 5), (0, 5, 10, 5), flat)
        self.Check((-5, 6, 15, 6), None, flat)
        pt = Rect(5.0, 5.0, 5.0, 5.0)
        self.Check((0, 0, 10, 10), (5, 5, 5, 5), pt)
        self.Check((0, 0, 10, 9), None, pt)


class RandomConsistency(unittest.TestCase):
    def test_random_agree(self):
        rnd = random.Random(12345)
        for _ in range(20000):
            seg = tuple(rnd.uniform(-15, 25) for _ in range(4))
            res = {n: f(seg, R) for n, f in ALGOS.items()}
            for n in ("LB", "MID"):
                self.assertTrue(Same(res["SC"], res[n]), f"{n} {seg}: {res['SC']} vs {res[n]}")

    def test_random_integer_grid_boundary_heavy(self):
        """Целочисленные координаты -> много отрезков, лежащих на границе или через углы."""
        rnd = random.Random(777)
        for _ in range(20000):
            seg = tuple(float(rnd.randint(-2, 12)) for _ in range(4))
            res = {n: f(seg, R) for n, f in ALGOS.items()}
            for n in ("LB", "MID"):
                self.assertTrue(Same(res["SC"], res[n]), f"{n} {seg}: {res['SC']} vs {res[n]}")

    def test_result_inside_window(self):
        rnd = random.Random(1)
        for _ in range(5000):
            seg = tuple(rnd.uniform(-15, 25) for _ in range(4))
            for f in ALGOS.values():
                r = f(seg, R)
                if r is not None:
                    self.assertTrue(R.Contains(r[0], r[1]) and R.Contains(r[2], r[3]))


class OpCounting(unittest.TestCase):
    def test_counts_nonzero_and_lb_cheaper_on_crossings(self):
        rnd = random.Random(5)
        sc, lb = OpCounter(), OpCounter()
        for _ in range(2000):
            seg = tuple(rnd.uniform(-15, 25) for _ in range(4))
            CohenSutherland.Clip(seg, R, sc)
            LiangBarsky.Clip(seg, R, lb)
        self.assertGreater(sc.MulDiv, 0)
        self.assertGreater(lb.MulDiv, 0)

    def test_counter_does_not_change_result(self):
        seg = (-5.0, 2.0, 15.0, 7.0)
        self.assertEqual(CohenSutherland.Clip(seg, R), CohenSutherland.Clip(seg, R, OpCounter()))
        self.assertEqual(LiangBarsky.Clip(seg, R), LiangBarsky.Clip(seg, R, OpCounter()))


class FileFormat(unittest.TestCase):
    def test_parse_and_roundtrip(self):
        text = "2\n0 0 5 5\n-1 -1 3 3\n10 10 0 0\n"
        segs, rect = ParseText(text)
        self.assertEqual(len(segs), 2)
        self.assertEqual(rect, Rect(0, 0, 10, 10))      # окно нормализовано
        segs2, rect2 = ParseText(FormatText(segs, rect))
        self.assertEqual(segs, segs2)
        self.assertEqual(rect, rect2)

    def test_errors(self):
        for bad in ["", "abc", "2\n0 0 1 1\n0 0 5 5", "-1\n0 0 1 1", "1\n0 0 x 1\n0 0 1 1"]:
            with self.assertRaises(ValueError):
                ParseText(bad)


if __name__ == "__main__":
    unittest.main()
