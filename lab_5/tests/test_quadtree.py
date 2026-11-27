import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from algorithms import LiangBarsky
from algorithms.AabbPrefilter import ClipAll, ClipLB, Classify, Outcodes
from algorithms.Quadtree import Quadtree
from benchmark.DataGenerator import Generate, RandomCoords
from core.Geometry import Rect


def Canon(x1, y1, x2, y2, ids):
    """Результат -> словарь id -> (4 числа), для сравнения независимо от порядка."""
    return {int(i): (a, b, c, d) for i, a, b, c, d in zip(ids, x1, y1, x2, y2)}


def Brute(x1, y1, x2, y2, rect):
    """Эталон: скалярный Лианг–Барски по каждому отрезку."""
    out = {}
    for i in range(len(x1)):
        r = LiangBarsky.Clip((x1[i], y1[i], x2[i], y2[i]), rect)
        if r is not None:
            out[i] = r
    return out


def SameResults(a, b, tol=1e-6):
    if a.keys() != b.keys():
        return False
    return all(max(abs(u - v) for u, v in zip(a[k], b[k])) <= tol for k in a)


class TestVectorClip(unittest.TestCase):
    def test_outcodes_match_scalar_semantics(self):
        r = Rect(0, 0, 10, 10)
        x = np.array([-1.0, 0.0, 10.0, 10.0 + 5e-8, 10.0 + 5e-7, 5.0])
        y = np.array([5.0, 0.0, 10.0, 5.0, 5.0, 11.0])
        c = Outcodes(x, y, r)
        self.assertEqual(list(c), [1, 0, 0, 0, 2, 8])

    def test_vector_lb_equals_scalar(self):
        rng = np.random.default_rng(1)
        n = 20000
        r = Rect(0, 0, 10, 10)
        a = rng.uniform(-15, 25, (4, n))
        ok, cx1, cy1, cx2, cy2 = ClipLB(*a, r)
        ref = Brute(*a, r)
        self.assertEqual(set(np.flatnonzero(ok).tolist()), set(ref))
        for i in np.flatnonzero(ok)[:3000]:
            self.assertTrue(max(abs(u - v) for u, v in zip((cx1[i], cy1[i], cx2[i], cy2[i]), ref[i])) < 1e-6)

    def test_degenerate_vectors(self):
        r = Rect(0, 0, 10, 10)
        segs = np.array([[0, 0, 10, 0], [0, 10, 10, 10], [0, 0, 0, 0], [10, 10, 10, 10], [-1e-5, -1e-5, -1e-5, -1e-5],
                         [-5, 0, 15, 0], [-5, 11, 15, 11], [-5, -5, 15, 15]], dtype=float).T
        ok = ClipLB(*segs, r)[0]
        self.assertEqual(list(ok), [True, True, True, True, False, True, False, True])

    def test_prefilter_equals_no_prefilter(self):
        rng = np.random.default_rng(2)
        r = Rect(2, 3, 9, 8)
        a = rng.uniform(-5, 15, (4, 30000))
        *p, sel_p, st = ClipAll(*a, r, prefilter=True)
        *q, sel_q, _ = ClipAll(*a, r, prefilter=False)
        self.assertEqual(set(sel_p.tolist()), set(sel_q.tolist()))
        self.assertEqual(st["accepted"] + st["rejected"] + st["rest"], 30000)
        self.assertGreater(st["rejected"], 0)
        self.assertGreater(st["accepted"], 0)


class TestQuadtree(unittest.TestCase):
    def Check(self, depth, kind, rects, n=6000, seed=0):
        x1, y1, x2, y2 = Generate(kind, n, 100.0, seed, mean_len=4.0, long_frac=0.03)
        tree = Quadtree(x1, y1, x2, y2, depth)
        for rect in rects:
            *c, ids, st = tree.Query(rect, want_ids=True)
            got = Canon(*c, ids)
            ref = Brute(x1, y1, x2, y2, rect)
            self.assertTrue(SameResults(got, ref), f"depth={depth} {kind} {rect}: {len(got)} vs {len(ref)}")
            self.assertEqual(len(set(ids.tolist())), ids.size, "дубли в результате")

    def Rects(self):
        rng = np.random.default_rng(5)
        out = [Rect(0, 0, 100, 100), Rect(-50, -50, 150, 150), Rect(40, 40, 40.0, 60), Rect(10, 10, 10, 10),
               Rect(500, 500, 600, 600), Rect(0, 0, 50, 50), Rect(50, 50, 100, 100), Rect(25, 25, 75, 75)]
        for _ in range(12):
            x, y = rng.uniform(-10, 100, 2)
            w, h = rng.uniform(1, 60, 2)
            out.append(Rect(x, y, x + w, y + h))
        return out

    def test_uniform_various_depths(self):
        for d in (0, 1, 3, 6, 9):
            self.Check(d, "uniform", self.Rects())

    def test_clustered_various_depths(self):
        for d in (2, 5, 8, 12):
            self.Check(d, "clustered", self.Rects(), seed=3)

    def test_window_on_cell_borders(self):
        """Границы окна совпадают с границами ячеек дерева (ε-граничные случаи)."""
        x1, y1, x2, y2 = Generate("uniform", 5000, 100.0, 4, mean_len=3.0)
        tree = Quadtree(x1, y1, x2, y2, 5)
        s = tree.S / 8
        for k in range(8):
            rect = Rect(tree.X0 + k * s, tree.Y0 + k * s, tree.X0 + (k + 2) * s, tree.Y0 + (k + 3) * s)
            *c, ids, _ = tree.Query(rect, want_ids=True)
            self.assertTrue(SameResults(Canon(*c, ids), Brute(x1, y1, x2, y2, rect)), f"k={k}")

    def test_stats_show_pruning(self):
        x1, y1, x2, y2 = Generate("uniform", 50000, 1000.0, 7)
        tree = Quadtree(x1, y1, x2, y2, 8)
        *_, st = tree.Query(Rect(400, 400, 440, 440))
        self.assertLess(st["n_candidates"], 50000 * 0.2)
        self.assertGreater(st["n_full"] + st["n_candidates"] + 1, 0)

    def test_empty_and_tiny(self):
        e = np.empty(0)
        tree = Quadtree(e, e, e, e, 4)
        *_, st = tree.Query(Rect(0, 0, 1, 1))
        self.assertEqual(st["visible"], 0)
        one = [np.array([5.0])] * 4
        tree = Quadtree(*one, 4)
        self.assertEqual(tree.Query(Rect(0, 0, 10, 10))[4 - 1].shape[0], 1)

    def test_identical_points(self):
        z = np.full(100, 3.0)
        tree = Quadtree(z, z, z, z, 6)
        self.assertEqual(tree.Query(Rect(0, 0, 10, 10))[0].shape[0], 100)
        self.assertEqual(tree.Query(Rect(5, 5, 10, 10))[0].shape[0], 0)

    def test_updates_then_rebuild(self):
        rng = np.random.default_rng(11)
        x1, y1, x2, y2 = Generate("clustered", 8000, 100.0, 6, mean_len=3.0)
        tree = Quadtree(x1, y1, x2, y2, 6)
        cur = np.vstack([tree.x1, tree.y1, tree.x2, tree.y2]).copy()         # координаты в порядке дерева
        for step in range(3):
            pos = rng.choice(8000, 400, replace=False)
            new = RandomCoords(400, rng, 100.0, 3.0)
            tree.Update(pos, new)
            cur[:, pos] = new
            # допускаются повторные обновления одних и тех же позиций
            pos2 = pos[:50]
            new2 = RandomCoords(50, rng, 100.0, 3.0)
            tree.Update(pos2, new2)
            cur[:, pos2] = new2
            rect = Rect(20, 20, 70, 70)
            *c, ids, _ = tree.Query(rect, want_ids=True)
            ref = {}
            for j in range(8000):
                r = LiangBarsky.Clip(tuple(cur[:, j]), rect)
                if r is not None:
                    ref[int(tree.ids[j])] = r
            self.assertTrue(SameResults(Canon(*c, ids), ref), f"update step {step}")
        t2 = tree.Rebuild()
        *c, ids, _ = t2.Query(Rect(20, 20, 70, 70), want_ids=True)
        self.assertTrue(SameResults(Canon(*c, ids), ref))
        self.assertEqual(t2.n_dead, 0)


if __name__ == "__main__":
    unittest.main()
