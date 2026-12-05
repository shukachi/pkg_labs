import math
import random
import unittest

import numpy as np

from core import Mat4, Vec3


def _np(M):
    return np.array(M, dtype=float)


class TestMat4(unittest.TestCase):
    def test_identity_and_mul(self):
        rng = random.Random(1)
        A = [[rng.uniform(-3, 3) for _ in range(4)] for _ in range(4)]
        B = [[rng.uniform(-3, 3) for _ in range(4)] for _ in range(4)]
        np.testing.assert_allclose(_np(Mat4.Mul(A, B)), _np(A) @ _np(B), atol=1e-12)
        np.testing.assert_allclose(_np(Mat4.Mul(A, Mat4.Identity())), _np(A), atol=1e-12)

    def test_mul_vec(self):
        M = Mat4.MulChain(Mat4.Translation(1, 2, 3), Mat4.RotationZ(0.7), Mat4.Scaling(2, 3, 4))
        v = (1.5, -2.0, 0.5, 1.0)
        np.testing.assert_allclose(Mat4.MulVec4(M, v), _np(M) @ np.array(v), atol=1e-12)

    def test_rotations_orthonormal_and_inverse(self):
        for f in (Mat4.RotationX, Mat4.RotationY, Mat4.RotationZ):
            R = f(0.83)
            np.testing.assert_allclose(_np(Mat4.Mul(R, Mat4.Transpose(R))), np.eye(4), atol=1e-12)
            np.testing.assert_allclose(_np(Mat4.Mul(f(0.83), f(-0.83))), np.eye(4), atol=1e-12)
            self.assertAlmostEqual(Mat4.Det3(R), 1.0)

    def test_rotation_z_direction(self):
        p = Mat4.TransformPoint(Mat4.RotationZ(math.pi / 2), (1, 0, 0))
        np.testing.assert_allclose(p, (0, 1, 0), atol=1e-12)

    def test_det3_mirror(self):
        self.assertLess(Mat4.Det3(Mat4.Scaling(-1, 1, 1)), 0)
        self.assertGreater(Mat4.Det3(Mat4.Scaling(-1, -1, 1)), 0)
        self.assertAlmostEqual(Mat4.Det3(Mat4.Scaling(2, 3, 4)), 24.0)

    def test_non_commutative(self):
        A = Mat4.Translation(5, 0, 0)
        B = Mat4.RotationZ(math.pi / 2)
        self.assertGreater(Mat4.FrobeniusNorm(Mat4.Sub(Mat4.Mul(A, B), Mat4.Mul(B, A))), 1.0)

    def test_vec3(self):
        self.assertEqual(Vec3.Cross((1, 0, 0), (0, 1, 0)), (0, 0, 1))
        self.assertEqual(Vec3.Dot((1, 2, 3), (4, 5, 6)), 32)
        self.assertAlmostEqual(Vec3.Length(Vec3.Normalize((3, 4, 12))), 1.0)
        with self.assertRaises(ValueError):
            Vec3.Normalize((0, 0, 0))


class TestAxisRotation(unittest.TestCase):
    P1 = (10.0, -20.0, 5.0)
    P2 = (40.0, 15.0, -25.0)

    def test_points_on_axis_fixed(self):
        d = Vec3.Sub(self.P2, self.P1)
        for impl in (Mat4.RotationAxisRodrigues, Mat4.RotationAxisComposite):
            M = impl(self.P1, self.P2, 1.234)
            for t in (-1.5, 0.0, 0.3, 1.0, 2.7):
                p = Vec3.Add(self.P1, Vec3.Scale(d, t))
                np.testing.assert_allclose(Mat4.TransformPoint(M, p), p, atol=1e-9)

    def test_rodrigues_equals_composite(self):
        rng = random.Random(7)
        for _ in range(200):
            p1 = tuple(rng.uniform(-50, 50) for _ in range(3))
            p2 = tuple(rng.uniform(-50, 50) for _ in range(3))
            th = rng.uniform(-7, 7)
            np.testing.assert_allclose(_np(Mat4.RotationAxisRodrigues(p1, p2, th)),
                                       _np(Mat4.RotationAxisComposite(p1, p2, th)), atol=1e-9)

    def test_special_axes(self):
        for p2 in ((1, 0, 0), (0, 1, 0), (0, 0, 1), (-1, 0, 0), (0, 0, -1)):
            np.testing.assert_allclose(
                _np(Mat4.RotationAxisRodrigues((0, 0, 0), p2, 0.9)),
                _np(Mat4.RotationAxisComposite((0, 0, 0), p2, 0.9)), atol=1e-12)

    def test_matches_axis_rotation_about_z(self):
        np.testing.assert_allclose(
            _np(Mat4.RotationAxisRodrigues((0, 0, 0), (0, 0, 5), 0.6)),
            _np(Mat4.RotationZ(0.6)), atol=1e-12)

    def test_full_turn_is_identity_and_rigid(self):
        M = Mat4.RotationAxisRodrigues(self.P1, self.P2, 2 * math.pi)
        np.testing.assert_allclose(_np(M), np.eye(4), atol=1e-9)
        R = Mat4.RotationAxisRodrigues(self.P1, self.P2, 0.77)
        self.assertAlmostEqual(Mat4.Det3(R), 1.0)

    def test_equal_points_raise(self):
        with self.assertRaises(ValueError):
            Mat4.RotationAxisRodrigues((1, 2, 3), (1, 2, 3), 1.0)
        with self.assertRaises(ValueError):
            Mat4.RotationAxisComposite((1, 2, 3), (1, 2, 3), 1.0)


if __name__ == "__main__":
    unittest.main()
