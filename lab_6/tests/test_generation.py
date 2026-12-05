import math
import unittest

from core import Mat4, Vec3
from model import Contours, Diagnostics, PartBuilder, PartParams
from model.EarClipping import TriangulateWithHole

SEEDS = list(range(0, 1500)) + [-1, -12345, 2 ** 31, 2 ** 40 + 7, 987654321]


class TestParams(unittest.TestCase):
    def test_ranges_and_determinism(self):
        for s in SEEDS:
            p = PartParams.FromSeed(s)
            self.assertIn(p.n, (5, 6, 7, 8))
            self.assertIn(p.m, (3, 4, 5, 6))
            self.assertEqual(p.r_out, 100.0)
            self.assertTrue(55.0 <= p.r_in <= 75.0)
            self.assertLess(p.r_in, p.r_out)
            self.assertLess(p.r_hole, 0.6 * p.r_in)
            self.assertTrue(40.0 <= p.height <= 80.0)
            self.assertTrue(math.radians(15) - 1e-12 <= p.twist <= math.radians(45) + 1e-12)
            self.assertTrue(0.75 <= p.taper <= 0.95)
            self.assertEqual(p, PartParams.FromSeed(s))

    def test_seed_changes_parameters(self):
        keys = {(p.n, p.m, round(p.r_in, 3)) for p in (PartParams.FromSeed(s) for s in range(50))}
        self.assertGreater(len(keys), 30)
        self.assertEqual({PartParams.FromSeed(s).n for s in range(300)}, {5, 6, 7, 8})
        self.assertEqual({PartParams.FromSeed(s).m for s in range(300)}, {3, 4, 5, 6})

    def test_hole_inside_on_all_layers(self):
        for s in SEEDS[:600]:
            for L in (1, 4):
                p = PartParams.FromSeed(s, layers=L)
                for k in range(L + 1):
                    sc, a = p.LayerTransform(k)
                    star = [_Rot(q, a, sc) for q in Contours.OuterStar(p.n, p.r_out, p.r_in)]
                    hole = [_Rot(q, a, sc) for q in Contours.HolePolygon(p.m, p.r_hole, p.dx, p.dy, p.hole_phase)]
                    self.assertTrue(all(Contours.PointInPolygon(q, star) for q in hole), (s, L, k))
                    self.assertTrue(PartParams.HoleInside(star, hole, 1.0), (s, L, k))


def _Rot(q, a, s):
    c, sn = math.cos(a) * s, math.sin(a) * s
    return (c * q[0] - sn * q[1], sn * q[0] + c * q[1])


class TestMesh(unittest.TestCase):
    def test_topology_many_seeds(self):
        for s in SEEDS:
            p = PartParams.FromSeed(s)
            mesh = PartBuilder.Build(p)
            V, E, F, chi = Diagnostics.Euler(mesh)
            self.assertEqual(chi, 0, f"seed {s}: V={V} E={E} F={F}")
            self.assertEqual((V, E, F), Diagnostics.ExpectedCounts(p), f"seed {s}")
            ok, msg = Diagnostics.IsClosedManifold(mesh)
            self.assertTrue(ok, f"seed {s}: {msg}")
            self.assertEqual(Diagnostics.UnusedVertices(mesh), [], f"seed {s}")
            self.assertEqual(Diagnostics.DuplicateVertices(mesh), 0, f"seed {s}")
            self.assertEqual(len(mesh.Edges), E)
            for t in mesh.Triangles:
                self.assertEqual(len(set(t)), 3)

    def test_orientation_outward(self):
        for s in SEEDS[:800]:
            mesh = PartBuilder.Build(PartParams.FromSeed(s))
            self.assertGreater(Diagnostics.SignedVolume(mesh), 0, f"seed {s}")

    def test_layers(self):
        for L in (1, 2, 5, 12):
            p = PartParams.FromSeed(42, layers=L)
            mesh = PartBuilder.Build(p)
            self.assertEqual(Diagnostics.Euler(mesh)[3], 0)
            self.assertTrue(Diagnostics.IsClosedManifold(mesh)[0])
            self.assertGreater(Diagnostics.SignedVolume(mesh), 0)
            self.assertEqual(len(mesh.Vertices), (L + 1) * (2 * p.n + p.m))

    def test_back_face_twist_and_taper(self):
        p = PartParams.FromSeed(5)
        mesh = PartBuilder.Build(p)
        S = mesh.ring_size
        v0, v1 = mesh.Vertices[0], mesh.Vertices[S]
        self.assertAlmostEqual(v0[2], 0.0)
        self.assertAlmostEqual(v1[2], p.height)
        self.assertAlmostEqual(math.hypot(v1[0], v1[1]), p.taper * math.hypot(v0[0], v0[1]))
        ang = math.atan2(v1[1], v1[0]) - math.atan2(v0[1], v0[0])
        self.assertAlmostEqual(math.remainder(ang - p.twist, 2 * math.pi), 0.0, places=9)

    def test_homogeneous_coords(self):
        mesh = PartBuilder.Build(PartParams.FromSeed(3))
        self.assertTrue(all(len(v) == 4 and v[3] == 1.0 for v in mesh.Vertices))

    def test_normals_of_walls(self):
        p = PartParams.FromSeed(11)
        mesh = PartBuilder.Build(p)
        S, n2 = mesh.ring_size, 2 * p.n
        cx, cy = p.dx, p.dy
        for a, b, c in mesh.Triangles:
            if a % S < n2 and b % S < n2 and c % S < n2 and len({a // S, b // S, c // S}) == 2:
                pa, pb, pc = (mesh.Vertices[i][:3] for i in (a, b, c))
                nrm = Vec3.Cross(Vec3.Sub(pb, pa), Vec3.Sub(pc, pa))
                mid = ((pa[0] + pb[0] + pc[0]) / 3, (pa[1] + pb[1] + pc[1]) / 3)
                self.assertGreater(nrm[0] * mid[0] + nrm[1] * mid[1], -1e-9)
            elif a % S >= n2 and b % S >= n2 and c % S >= n2 and len({a // S, b // S, c // S}) == 2:
                pa, pb, pc = (mesh.Vertices[i][:3] for i in (a, b, c))
                nrm = Vec3.Cross(Vec3.Sub(pb, pa), Vec3.Sub(pc, pa))
                mid = ((pa[0] + pb[0] + pc[0]) / 3 - cx, (pa[1] + pb[1] + pc[1]) / 3 - cy)
                self.assertLess(nrm[0] * mid[0] + nrm[1] * mid[1], 1e-6)


class TestEarClipping(unittest.TestCase):
    def test_area_and_orientation(self):
        for s in range(400):
            p = PartParams.FromSeed(s)
            outer = Contours.OuterStar(p.n, p.r_out, p.r_in)
            hole = Contours.HolePolygon(p.m, p.r_hole, p.dx, p.dy, p.hole_phase)
            tris = TriangulateWithHole(outer, hole)
            pts = outer + hole
            total = 0.0
            for a, b, c in tris:
                ar = Contours.SignedArea([pts[a], pts[b], pts[c]])
                self.assertGreater(ar, 0)
                total += ar
            expected = Contours.SignedArea(outer) - abs(Contours.SignedArea(hole))
            self.assertAlmostEqual(total, expected, places=6, msg=f"seed {s}")
            self.assertEqual(len(tris), len(outer) + len(hole))

    def test_no_triangle_inside_hole(self):
        for s in range(200):
            p = PartParams.FromSeed(s)
            outer = Contours.OuterStar(p.n, p.r_out, p.r_in)
            hole = Contours.HolePolygon(p.m, p.r_hole, p.dx, p.dy, p.hole_phase)
            pts = outer + hole
            for a, b, c in TriangulateWithHole(outer, hole):
                cx = (pts[a][0] + pts[b][0] + pts[c][0]) / 3
                cy = (pts[a][1] + pts[b][1] + pts[c][1]) / 3
                self.assertFalse(Contours.PointInPolygon((cx, cy), hole))
                self.assertTrue(Contours.PointInPolygon((cx, cy), outer))


class TestTransformedMesh(unittest.TestCase):
    def test_center_and_area_follow_matrix(self):
        mesh = PartBuilder.Build(PartParams.FromSeed(9))
        c0 = Diagnostics.CenterOfMass(mesh)
        M = Mat4.Translation(10, -5, 3)
        c1 = Diagnostics.CenterOfMass(mesh, M)
        for a, b, d in zip(c0, c1, (10, -5, 3)):
            self.assertAlmostEqual(b - a, d)
        self.assertAlmostEqual(Diagnostics.SurfaceArea(mesh), Diagnostics.SurfaceArea(mesh, M))
        M2 = Mat4.Scaling(2, 2, 2)
        self.assertAlmostEqual(Diagnostics.SurfaceArea(mesh, M2), 4 * Diagnostics.SurfaceArea(mesh))


if __name__ == "__main__":
    unittest.main()
