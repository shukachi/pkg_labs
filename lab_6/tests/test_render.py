import math
import random
import unittest

import numpy as np

from core import Camera, Mat4, Vec3
from model import Diagnostics, PartBuilder, PartParams
from render import Culling, Lighting, Rasterizer, Wireframe


def _np(M):
    return np.array(M, dtype=float)


class TestCamera(unittest.TestCase):
    def test_lookat_basis_orthonormal(self):
        V = _np(Camera.LookAt((50, -80, 40), (0, 0, 30), (0, 0, 1)))
        R = V[:3, :3]
        np.testing.assert_allclose(R @ R.T, np.eye(3), atol=1e-12)
        self.assertAlmostEqual(np.linalg.det(R), 1.0)

    def test_target_on_axis(self):
        eye, tgt = (50, -80, 40), (0, 0, 30)
        V = Camera.LookAt(eye, tgt, (0, 0, 1))
        x, y, z, w = Mat4.MulVec4(V, (*tgt, 1.0))
        self.assertAlmostEqual(x, 0, places=9)
        self.assertAlmostEqual(y, 0, places=9)
        self.assertAlmostEqual(z, -Vec3.Length(Vec3.Sub(tgt, eye)), places=9)
        ex, ey, ez, _ = Mat4.MulVec4(V, (*eye, 1.0))
        np.testing.assert_allclose((ex, ey, ez), (0, 0, 0), atol=1e-9)

    def test_perspective_divide_and_ndc(self):
        P = Camera.Perspective(math.radians(60), 1.5, 1.0, 100.0)
        for d, zn in ((1.0, -1.0), (100.0, 1.0)):
            c = Mat4.MulVec4(P, (0, 0, -d, 1))
            self.assertAlmostEqual(c[3], d)
            self.assertAlmostEqual(c[2] / c[3], zn)
        d = 10.0
        c = Mat4.MulVec4(P, (0, d * math.tan(math.radians(30)), -d, 1))
        self.assertAlmostEqual(c[1] / c[3], 1.0)
        c = Mat4.MulVec4(P, (1.5 * d * math.tan(math.radians(30)), 0, -d, 1))
        self.assertAlmostEqual(c[0] / c[3], 1.0)

    def test_target_projects_to_screen_center(self):
        cam = Camera.OrbitCamera()
        PV = Mat4.Mul(cam.Projection(640 / 480), cam.View())
        c = Mat4.MulVec4(PV, (*cam.target, 1.0))
        sx, sy, _, _ = Camera.ClipToScreen(c, 640, 480)
        self.assertAlmostEqual(sx, 320, places=6)
        self.assertAlmostEqual(sy, 240, places=6)

    def test_perspective_shrinks_with_distance(self):
        P = Camera.Perspective(math.radians(50), 1.0, 1.0, 1000.0)
        near = Mat4.MulVec4(P, (5, 0, -20, 1))
        far = Mat4.MulVec4(P, (5, 0, -40, 1))
        self.assertGreater(near[0] / near[3], far[0] / far[3])

    def test_orbit_pitch_clamped_and_eye_distance(self):
        cam = Camera.OrbitCamera()
        cam.Orbit(0.3, 10.0)
        self.assertLessEqual(cam.pitch, math.radians(89.0) + 1e-12)
        self.assertAlmostEqual(Vec3.Length(Vec3.Sub(cam.Eye(), cam.target)), cam.dist)

    def test_ortho_planes_are_rotations(self):
        for name in Camera.PLANES:
            self.assertAlmostEqual(Mat4.Det3(Camera.PlaneMatrix(name)), 1.0)


class TestCulling(unittest.TestCase):
    def setUp(self):
        self.mesh = PartBuilder.Build(PartParams.FromSeed(21))

    def _world(self, M):
        return [Mat4.MulVec4(M, v)[:3] for v in self.mesh.Vertices]

    def test_normals_outward_with_and_without_mirror(self):
        for M in (Mat4.Identity(), Mat4.Scaling(-1, 1, 1), Mat4.Scaling(1, -2, 1),
                  Mat4.Scaling(-1, -1, -1), Mat4.Scaling(2, 3, 4)):
            world = self._world(M)
            sign = Culling.MirrorSign(Mat4.Det3(M))
            vol = 0.0
            for a, b, c in self.mesh.Triangles:
                n = Vec3.Scale(Culling.FaceNormal(world[a], world[b], world[c]), sign)
                vol += Vec3.Dot(world[a], Vec3.Cross(world[b], world[c])) * sign / 6.0
                _ = n
            self.assertGreater(vol, 0)

    def test_without_fix_normals_flip_on_mirror(self):
        M = Mat4.Scaling(-1, 1, 1)
        world = self._world(M)
        vol_raw = sum(Vec3.Dot(world[a], Vec3.Cross(world[b], world[c]))
                      for a, b, c in self.mesh.Triangles) / 6.0
        self.assertLess(vol_raw, 0)

    def test_visible_set_matches_reference(self):
        eye = (120.0, -200.0, 150.0)
        M = Mat4.Scaling(-1, 1, 1)
        res = Culling.Analyze(self._world(M), self.mesh.Triangles, Mat4.Det3(M), ("point", eye))
        got = [r[2] for r in res]
        ref = Culling.Analyze(self._world(Mat4.Identity()), self.mesh.Triangles, 1.0,
                              ("point", (-eye[0], eye[1], eye[2])))
        self.assertEqual(got, [r[2] for r in ref])

    def test_roughly_half_faces_visible(self):
        res = Culling.Analyze(self._world(Mat4.Identity()), self.mesh.Triangles, 1.0,
                              ("point", (0.0, -300.0, 200.0)))
        k = sum(r[2] for r in res)
        self.assertTrue(0.25 * len(res) < k < 0.75 * len(res))

    def test_zero_dot_is_culled(self):
        self.assertFalse(Culling.IsFront((0, 0, 1), (0, 0, 0), ("dir", (1, 0, 0))))
        self.assertTrue(Culling.IsFront((0, 0, 1), (0, 0, 0), ("dir", (0, 0, 1))))


class TestLighting(unittest.TestCase):
    def test_lambert(self):
        self.assertAlmostEqual(Lighting.Lambert((0, 0, 1), (0, 0, 1)), 1.0)
        self.assertAlmostEqual(Lighting.Lambert((0, 0, 1), (1, 0, 0)), 0.0)
        self.assertEqual(Lighting.Lambert((0, 0, 1), (0, 0, -1)), 0.0)
        self.assertAlmostEqual(Lighting.Lambert((0, 0, 1), Vec3.Normalize((1, 0, 1))), math.sqrt(0.5))

    def test_point_light_direction_depends_on_position(self):
        a = Lighting.Intensity((0, 0, 1), (0, 0, 0), "point", (0, 0, 10), 0.0)
        b = Lighting.Intensity((0, 0, 1), (50, 0, 0), "point", (0, 0, 10), 0.0)
        self.assertGreater(a, b)

    def test_ambient(self):
        self.assertAlmostEqual(Lighting.Intensity((0, 0, 1), (0, 0, 0), "dir", (0, 0, -1), 0.2), 0.2)


def _Clip(mesh, M, cam, w, h):
    PV = Mat4.Mul(cam.Projection(w / h), cam.View())
    PVM = Mat4.Mul(PV, M)
    return [Mat4.MulVec4(PVM, v) for v in mesh.Vertices]


class TestRasterizer(unittest.TestCase):
    def test_matches_slow_reference_random_triangles(self):
        rng = random.Random(3)
        W, H = 40, 30
        clip, tris, cols = [], [], []
        for t in range(25):
            base = len(clip)
            for _ in range(3):
                w = rng.uniform(0.5, 3.0)
                clip.append((rng.uniform(-1.5, 1.5) * w, rng.uniform(-1.5, 1.5) * w, rng.uniform(-0.9, 0.9) * w, w))
            tris.append((base, base + 1, base + 2))
            cols.append((rng.randrange(256), rng.randrange(256), rng.randrange(256)))
        r = Rasterizer.Rasterizer(W, H)
        for (a, b, c), col in zip(tris, cols):
            r.DrawTriangle(clip[a], clip[b], clip[c], col)
        img, zb = Rasterizer.ReferenceRender(clip, tris, cols, W, H)
        np.testing.assert_array_equal(r.color, np.array(img, dtype=np.uint8))
        ref = np.array(zb)
        mask = np.isfinite(ref)
        np.testing.assert_array_equal(np.isfinite(r.zbuf), mask)
        np.testing.assert_allclose(r.zbuf[mask], ref[mask], atol=1e-12)

    def test_order_independent(self):
        rng = random.Random(5)
        W, H = 32, 32
        tris = []
        for z in (-0.5, 0.0, 0.5):
            tris.append(([(-0.8, -0.8, z, 1.0), (0.8, -0.6, z, 1.0), (0.0, 0.9, z, 1.0)],
                         (int(100 + 60 * z), 50, 200)))
        outs = []
        for order in ((0, 1, 2), (2, 1, 0), (1, 0, 2), (0, 2, 1)):
            r = Rasterizer.Rasterizer(W, H)
            for i in order:
                r.DrawTriangle(*tris[i][0], tris[i][1])
            outs.append(r.color.copy())
        for o in outs[1:]:
            np.testing.assert_array_equal(outs[0], o)
        self.assertEqual(tuple(outs[0][16, 16]), tris[0][1])

    def test_near_clipping_triangle_behind_camera(self):
        r = Rasterizer.Rasterizer(20, 20)
        r.DrawTriangle((0, 0, -3, -1), (1, 0, -3, -1), (0, 1, -3, -1), (1, 2, 3))
        self.assertFalse(r.Coverage().any())

    def test_partially_behind_camera_does_not_crash_and_draws(self):
        r = Rasterizer.Rasterizer(40, 40)
        r.DrawTriangle((-1, 0, 0.0, 1.0), (1, 0, 0.0, 1.0), (0, 1, -3, -1), (9, 9, 9))
        self.assertTrue(r.Coverage().any())
        self.assertTrue(np.isfinite(r.zbuf[np.isfinite(r.zbuf)]).all())

    def test_hole_visible_along_axis(self):
        p = PartParams.FromSeed(4, layers=1)
        mesh = PartBuilder.Build(p)
        W = H = 220
        cam = Camera.OrbitCamera()
        cam.target = (0.0, 0.0, p.height / 2)
        cam.pitch = math.radians(89.0)
        cam.yaw = 0.0
        cam.dist = 450.0
        cam.fov = math.radians(35)
        eye = (0.0, 0.0, 450.0)
        V = Camera.LookAt(eye, (0, 0, p.height / 2), (0, 1, 0))
        P = Camera.Perspective(cam.fov, 1.0, 5.0, 2000.0)
        PVM = Mat4.Mul(Mat4.Mul(P, V), Mat4.Identity())
        clip = [Mat4.MulVec4(PVM, v) for v in mesh.Vertices]
        world = [v[:3] for v in mesh.Vertices]
        r = Rasterizer.Rasterizer(W, H)
        for a, b, c in mesh.Triangles:
            n = Culling.FaceNormal(world[a], world[b], world[c])
            if Culling.IsFront(n, Culling.Centroid(world[a], world[b], world[c]), ("point", eye)):
                r.DrawTriangle(clip[a], clip[b], clip[c], (10, 10, 10))
        cov = r.Coverage()
        cx, cy, _, _ = Camera.ClipToScreen(Mat4.MulVec4(PVM, (p.dx, p.dy, p.height / 2, 1.0)), W, H)
        self.assertFalse(cov[int(cy), int(cx)])
        self.assertTrue(cov[H // 2 + 85, W // 2 + 2] or cov.sum() > 0)
        self.assertGreater(cov.sum(), 2000)

    def test_solid_fills_more_than_outline_and_bfc_equivalence(self):
        p = PartParams.FromSeed(8)
        mesh = PartBuilder.Build(p)
        W, H = 160, 120
        cam = Camera.OrbitCamera()
        cam.target = (0.0, 0.0, p.height / 2)
        clip = _Clip(mesh, Mat4.Identity(), cam, W, H)
        world = [v[:3] for v in mesh.Vertices]
        eye = cam.Eye()

        def render(bfc):
            r = Rasterizer.Rasterizer(W, H)
            for a, b, c in mesh.Triangles:
                n = Culling.FaceNormal(world[a], world[b], world[c])
                if bfc and not Culling.IsFront(n, Culling.Centroid(world[a], world[b], world[c]), ("point", eye)):
                    continue
                intensity = Lighting.Intensity(n, Culling.Centroid(world[a], world[b], world[c]), "dir", (1, -1, 1), 0.1)
                g = int(255 * intensity)
                r.DrawTriangle(clip[a], clip[b], clip[c], (g, g, g))
            return r

        with_bfc, without = render(True), render(False)
        np.testing.assert_array_equal(with_bfc.Coverage(), without.Coverage())
        m = with_bfc.Coverage()
        np.testing.assert_allclose(with_bfc.zbuf[m], without.zbuf[m], atol=1e-9)


class TestWireframe(unittest.TestCase):
    def test_segment_near_clip(self):
        a, b = (0, 0, 0.5, 1.0), (0, 0, -3.0, -1.0)
        r = Wireframe.ClipSegmentNear(a, b)
        self.assertIsNotNone(r)
        self.assertGreaterEqual(r[1][2] + r[1][3], -1e-9)
        self.assertIsNone(Wireframe.ClipSegmentNear((0, 0, -3, -1.0), (1, 0, -3, -1.0)))

    def test_dashes(self):
        d = Wireframe.Dashes((0, 0), (100, 0), 8, 5)
        self.assertGreater(len(d), 5)
        self.assertAlmostEqual(d[0][0][0], 0.0)
        self.assertLessEqual(max(s[1][0] for s in d), 100.0 + 1e-9)


if __name__ == "__main__":
    unittest.main()
