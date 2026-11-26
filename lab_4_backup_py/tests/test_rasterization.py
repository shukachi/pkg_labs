"""
Test file for rasterization algorithms.

Tests DDA, Bresenham line/circle, and Wu algorithms for correctness.
"""
import unittest
from unittest.mock import MagicMock
from algorithms.RasterEngine import RasterEngine, IRasterTarget


class MockTarget(IRasterTarget):
    """Test target that records pixel draws."""
    def __init__(self):
        self.pixels = []  # list of (x, y, intensity)
    def SetPixel(self, x: int, y: int, intensity: float) -> None:
        self.pixels.append((x, y, intensity))
    def Clear(self):
        self.pixels = []
    def CountPixels(self) -> int:
        return len(self.pixels)


class TestDDALine(unittest.TestCase):
    def setUp(self):
        self.target = MockTarget()
    
    def test_horizontal_line(self):
        RasterEngine.DDALine(self.target, 0, 10, 100, 10)
        self.assertGreater(self.target.CountPixels(), 0)
        # Verify all pixels at y=10
        for x, y, _ in self.target.pixels:
            self.assertEqual(y, 10)
    
    def test_vertical_line(self):
        RasterEngine.DDALine(self.target, 10, 0, 10, 100)
        self.assertGreater(self.target.CountPixels(), 0)
        for x, y, _ in self.target.pixels:
            self.assertEqual(x, 10)
    
    def test_single_point(self):
        RasterEngine.DDALine(self.target, 50, 50, 50, 50)
        self.assertEqual(self.target.CountPixels(), 1)
        self.assertEqual(self.target.pixels[0], (50, 50, 1.0))


class TestStepLine(unittest.TestCase):
    def setUp(self):
        self.target = MockTarget()

    def test_all_octants_reach_endpoints(self):
        import random
        for _ in range(500):
            x0, y0, x1, y1 = [random.randint(-40, 40) for _ in range(4)]
            t = MockTarget()
            RasterEngine.StepLine(t, x0, y0, x1, y1)
            pts = {(x, y) for x, y, _ in t.pixels}
            self.assertIn((x0, y0), pts)
            self.assertIn((x1, y1), pts)
            self.assertEqual(len(pts), max(abs(x1 - x0), abs(y1 - y0)) + 1)

    def test_single_point(self):
        RasterEngine.StepLine(self.target, 5, 5, 5, 5)
        self.assertEqual(self.target.pixels, [(5, 5, 1.0)])


class TestBresenhamLine(unittest.TestCase):
    def setUp(self):
        self.target = MockTarget()
    
    def test_horizontal_line(self):
        RasterEngine.BresenhamLine(self.target, 0, 10, 100, 10)
        self.assertGreater(self.target.CountPixels(), 0)
        for x, y, _ in self.target.pixels:
            self.assertEqual(y, 10)
    
    def test_diagonal_line(self):
        RasterEngine.BresenhamLine(self.target, 0, 0, 100, 100)
        # Should end at (100, 100)
        last_pixel = self.target.pixels[-1]
        self.assertEqual((last_pixel[0], last_pixel[1]), (100, 100))
    
    def test_steep_line(self):
        RasterEngine.BresenhamLine(self.target, 0, 0, 10, 100)
        self.assertGreater(self.target.CountPixels(), 0)
        last_pixel = self.target.pixels[-1]
        self.assertEqual((last_pixel[0], last_pixel[1]), (10, 100))
    
    def test_negative_slope(self):
        RasterEngine.BresenhamLine(self.target, 0, 100, 100, 0)
        last_pixel = self.target.pixels[-1]
        self.assertEqual((last_pixel[0], last_pixel[1]), (100, 0))


class TestBresenhamCircle(unittest.TestCase):
    def setUp(self):
        self.target = MockTarget()
    
    def test_unit_circle(self):
        RasterEngine.BresenhamCircle(self.target, 0, 0, 1)
        # Unit circle should have at least 4 pixels (cardinal points)
        self.assertGreater(self.target.CountPixels(), 0)
        # Center pixel should be empty (hollow circle)
        center_pixels = [(x, y) for x, y, _ in self.target.pixels if x == 0 and y == 0]
        self.assertEqual(len(center_pixels), 0)
    
    def test_larger_circle(self):
        RasterEngine.BresenhamCircle(self.target, 0, 0, 10)
        # All pixels should be at distance ~10 from origin
        self.assertGreater(self.target.CountPixels(), 20)


class TestCastlePitway(unittest.TestCase):
    def setUp(self):
        self.target = MockTarget()

    def test_circle_matches_radius(self):
        from algorithms.CastlePitway import CastlePitway
        import math
        CastlePitway.DrawEllipseInt(self.target, 0, 0, 20, 20)
        for x, y, _ in self.target.pixels:
            self.assertLess(abs(math.hypot(x, y) - 20), 0.75)

    def test_ellipse_extremes(self):
        from algorithms.CastlePitway import CastlePitway
        CastlePitway.DrawEllipseInt(self.target, 0, 0, 30, 10)
        pts = {(x, y) for x, y, _ in self.target.pixels}
        for p in [(30, 0), (-30, 0), (0, 10), (0, -10)]:
            self.assertIn(p, pts)

    def test_arc_quarter(self):
        from algorithms.CastlePitway import CastlePitway
        import math
        CastlePitway.DrawArcInt(self.target, 0, 0, 20, 10, 0, math.pi / 2)
        self.assertGreater(self.target.CountPixels(), 0)
        for x, y, _ in self.target.pixels:
            self.assertGreaterEqual(x, 0)
            self.assertGreaterEqual(y, 0)


class TestWuLine(unittest.TestCase):
    def setUp(self):
        self.target = MockTarget()
    
    def test_wu_line(self):
        RasterEngine.WuLine(self.target, 0, 0, 100, 50)
        self.assertGreater(self.target.CountPixels(), 0)
        # Check intensities are between 0 and 1
        for _, _, intensity in self.target.pixels:
            self.assertGreaterEqual(intensity, 0.0)
            self.assertLessEqual(intensity, 1.0)


class TestVirtualGrid(unittest.TestCase):
    def setUp(self):
        from VirtualGrid import VirtualGrid
        self.grid = VirtualGrid(100, 100)
    
    def test_set_get_pixel(self):
        self.grid.SetPixel(50, 50, 0.5)
        self.assertEqual(self.grid.GetPixel(50, 50), 128)  # 0.5 * 255 ≈ 128
    
    def test_reset(self):
        self.grid.SetPixel(10, 10, 1.0)
        self.assertEqual(self.grid.GetPixel(10, 10), 255)
        self.grid.Reset()
        self.assertEqual(self.grid.GetPixel(10, 10), 0)
    
    def test_out_of_bounds(self):
        self.grid.SetPixel(-1, 0, 1.0)  # Should not crash
        self.grid.SetPixel(1000, 1000, 1.0)  # Should not crash
        self.assertEqual(self.grid.GetPixel(-1, 0), 0)
        self.assertEqual(self.grid.GetPixel(1000, 1000), 0)


class TestBenchmark(unittest.TestCase):
    def setUp(self):
        from VirtualGrid import VirtualGrid
        from benchmark.Benchmark import Benchmark
        self.grid = VirtualGrid(500, 500)
        self.bench = Benchmark(self.grid)
    
    def test_segment_benchmark(self):
        elapsed = self.bench.RunSegmentBenchmark(n_segments=100, max_coord=100, algorithm="Bresenham")
        self.assertGreaterEqual(elapsed, 0)
    
    def test_length_benchmark(self):
        for algo in ("DDA", "Step", "Bresenham", "Wu"):
            elapsed = self.bench.RunLengthBenchmark(100, n_segments=50, max_coord=200, algorithm=algo)
            self.assertGreaterEqual(elapsed, 0)
        self.assertEqual(len(self.bench.length_results["Step"]), 1)

    def test_castle_pitway_benchmark(self):
        elapsed = self.bench.RunCastlePitwayBenchmark(n_curves=100, max_radius=50, max_coord=100)
        self.assertGreaterEqual(elapsed, 0)

    def test_circle_benchmark(self):
        elapsed = self.bench.RunCircleBenchmark(n_circles=100, max_radius=50, max_coord=100)
        self.assertGreaterEqual(elapsed, 0)


if __name__ == "__main__":
    unittest.main()
