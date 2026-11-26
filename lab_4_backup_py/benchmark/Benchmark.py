"""
Benchmark - Stress testing module for raster algorithms.

Generates random segments (all 8 octants) and circles/ellipses, measures virtual
raster generation time (no UI involved) and exports performance data.

Two kinds of measurements:
  * time vs. number of primitives (random segments / circles / ellipses);
  * time vs. segment length (fixed number of segments of a given length).
"""
import math
import random
import time
from typing import List, Tuple, Dict, Any
from algorithms.RasterEngine import RasterEngine
from algorithms.CastlePitway import CastlePitway
from VirtualGrid import VirtualGrid, BenchmarkStats


class Benchmark:
    """Stress testing and performance measurement for raster algorithms."""

    # (algorithm, max_n, step) plan of the "number of primitives" measurements
    PLAN = [("DDA", 20000, 5000), ("Step", 20000, 5000), ("Bresenham", 20000, 5000),
            ("Wu", 20000, 5000), ("Circle", 10000, 2500), ("CastlePitway", 10000, 2500)]

    # "time vs. length" measurements: fixed number of segments, growing length (pixels)
    LENGTH_ALGOS = ["DDA", "Step", "Bresenham", "Wu"]
    LENGTHS = [50, 150, 250, 350, 450]
    LENGTH_N = 3000

    def __init__(self, grid: VirtualGrid):
        self.grid = grid
        self.stats = BenchmarkStats()
        self.results: Dict[str, List[Tuple[int, float]]] = {}
        self.length_results: Dict[str, List[Tuple[int, float]]] = {}
        self.cancelled = False

    @staticmethod
    def _line_func(algorithm: str):
        return {"DDA": RasterEngine.DDALine, "Step": RasterEngine.StepLine,
                "Bresenham": RasterEngine.BresenhamLine, "Wu": RasterEngine.WuLine}[algorithm]

    def RunSegmentBenchmark(self, n_segments: int = 100000,
                            max_coord: int = 500, algorithm: str = "Bresenham") -> float:
        """Generate n_segments random lines and measure time."""
        self.grid.Reset()
        segments: List[Tuple[int, int, int, int]] = []
        for _ in range(n_segments):
            segments.append((random.randint(0, max_coord - 1), random.randint(0, max_coord - 1),
                             random.randint(0, max_coord - 1), random.randint(0, max_coord - 1)))

        func = self._line_func(algorithm)
        grid = self.grid
        start = time.perf_counter()
        for x0, y0, x1, y1 in segments:
            func(grid, x0, y0, x1, y1)
        elapsed = time.perf_counter() - start

        self.stats.RecordRun(n_segments, elapsed, self.grid.GetPixelCount())
        self.results.setdefault(algorithm, []).append((n_segments, elapsed))
        return elapsed

    def RunLengthBenchmark(self, length: int, n_segments: int = 3000,
                           max_coord: int = 500, algorithm: str = "Bresenham") -> float:
        """n_segments random segments, all of (about) the same length, random directions
        (all 8 octants). Measures how the time depends on the line length."""
        self.grid.Reset()
        length = max(1, min(length, max_coord - 1))
        segments: List[Tuple[int, int, int, int]] = []
        for _ in range(n_segments):
            ang = random.uniform(0, 2 * math.pi)
            dx = int(round(length * math.cos(ang)))
            dy = int(round(length * math.sin(ang)))
            x0 = random.randint(max(0, -dx), min(max_coord - 1, max_coord - 1 - dx))
            y0 = random.randint(max(0, -dy), min(max_coord - 1, max_coord - 1 - dy))
            segments.append((x0, y0, x0 + dx, y0 + dy))

        func = self._line_func(algorithm)
        grid = self.grid
        start = time.perf_counter()
        for x0, y0, x1, y1 in segments:
            func(grid, x0, y0, x1, y1)
        elapsed = time.perf_counter() - start

        self.length_results.setdefault(algorithm, []).append((length, elapsed))
        return elapsed

    def RunCircleBenchmark(self, n_circles: int = 50000,
                           max_radius: int = 200, max_coord: int = 500) -> float:
        """Generate n_circles random circles (Bresenham) and measure time."""
        return self._RunCurveBenchmark("Circle", n_circles, max_radius, max_coord)

    def RunCastlePitwayBenchmark(self, n_curves: int = 10000,
                                 max_radius: int = 200, max_coord: int = 500) -> float:
        """Generate n_curves random ellipses (Castle-Pitteway) and measure time."""
        return self._RunCurveBenchmark("CastlePitway", n_curves, max_radius, max_coord)

    def _RunCurveBenchmark(self, name: str, n: int, max_radius: int, max_coord: int) -> float:
        self.grid.Reset()
        max_radius = max(1, min(max_radius, (max_coord - 1) // 2))
        items = []
        for _ in range(n):
            xc = random.randint(max_radius, max_coord - max_radius - 1)
            yc = random.randint(max_radius, max_coord - max_radius - 1)
            items.append((xc, yc, random.randint(1, max_radius), random.randint(1, max_radius)))

        grid = self.grid
        start = time.perf_counter()
        if name == "Circle":
            for xc, yc, rx, _ in items:
                RasterEngine.BresenhamCircle(grid, xc, yc, rx)
        else:  # ellipses: the Castle-Pitteway algorithm handles rx != ry
            for xc, yc, rx, ry in items:
                CastlePitway.DrawEllipseInt(grid, xc, yc, rx, ry)
        elapsed = time.perf_counter() - start

        self.stats.RecordRun(n, elapsed, self.grid.GetPixelCount())
        self.results.setdefault(name, []).append((n, elapsed))
        return elapsed

    def RunProgressiveBenchmark(self, max_n: int = 100000, step: int = 10000,
                                algorithm: str = "Bresenham", on_step=None) -> List[Tuple[int, float]]:
        """Run with increasing primitive counts. on_step(algorithm, n, elapsed) after each run."""
        self.results[algorithm] = []
        for n in range(step, max_n + 1, step):
            if self.cancelled:
                break
            if algorithm == "Circle":
                elapsed = self.RunCircleBenchmark(n)
            elif algorithm == "CastlePitway":
                elapsed = self.RunCastlePitwayBenchmark(n)
            else:
                elapsed = self.RunSegmentBenchmark(n, algorithm=algorithm)
            if on_step:
                on_step(algorithm, n, elapsed)
        return self.results[algorithm]

    def RunLengthSeries(self, on_length_step=None) -> Dict[str, List[Tuple[int, float]]]:
        """Time vs. segment length for every line algorithm."""
        self.length_results.clear()
        for algo in self.LENGTH_ALGOS:
            for length in self.LENGTHS:
                if self.cancelled:
                    return self.length_results
                elapsed = self.RunLengthBenchmark(length, self.LENGTH_N, algorithm=algo)
                if on_length_step:
                    on_length_step(algo, length, elapsed)
        return self.length_results

    def TotalSteps(self) -> int:
        return (sum(m // st for _, m, st in self.PLAN)
                + len(self.LENGTH_ALGOS) * len(self.LENGTHS))

    def RunFullBenchmark(self, on_step=None, on_length_step=None) -> Dict[str, Any]:
        """Run full suite: lines (DDA, Step, Bresenham, Wu), curves, then time vs. length."""
        print("Running full benchmark suite...", flush=True)
        self.results.clear()
        self.cancelled = False
        for algo, max_n, step in self.PLAN:
            print(f"  Testing {algo}...", flush=True)
            self.RunProgressiveBenchmark(max_n=max_n, step=step, algorithm=algo, on_step=on_step)
        print("  Testing time vs. line length...", flush=True)
        self.RunLengthSeries(on_length_step)
        self.PrintSummary()
        return self.results

    def ExportCSV(self, filename: str = "benchmark_results.csv"):
        """Export all results to CSV."""
        with open(filename, 'w') as f:
            f.write("series,algorithm,x,seconds\n")
            for algo, points in self.results.items():
                for n, t in points:
                    f.write(f"primitives,{algo},{n},{t:.6f}\n")
            for algo, points in self.length_results.items():
                for length, t in points:
                    f.write(f"length(n={self.LENGTH_N}),{algo},{length},{t:.6f}\n")
        print(f"Results exported to {filename}", flush=True)

    def PrintSummary(self):
        """Print benchmark summary."""
        print("\n=== Benchmark Summary: time vs. number of primitives ===", flush=True)
        for algo, points in self.results.items():
            print(f"\n{algo}:")
            for n, t in points:
                print(f"  {n:>8} primitives: {t:.6f}s")
        if self.length_results:
            print(f"\n=== Time vs. line length ({self.LENGTH_N} segments each) ===")
            for algo, points in self.length_results.items():
                print(f"\n{algo}:")
                for length, t in points:
                    print(f"  length {length:>4} px: {t:.6f}s")
        print(flush=True)


def GenerateSunPattern(grid: VirtualGrid, n_rays: int = 100, center_x: int = 250,
                        center_y: int = 250, max_radius: int = 200):
    """Generate a 'sun' pattern - rays from center to points on a circle."""
    for i in range(n_rays):
        angle = 2 * math.pi * i / n_rays
        x1 = int(center_x + max_radius * math.cos(angle))
        y1 = int(center_y + max_radius * math.sin(angle))
        RasterEngine.BresenhamLine(grid, center_x, center_y, x1, y1)


def GenerateSpiderPattern(grid: VirtualGrid, n_segments: int = 100000,
                          max_coord: int = 500):
    """Generate random segments in all 8 octants (spider/fan pattern)."""
    for _ in range(n_segments):
        x0 = random.randint(0, max_coord - 1)
        y0 = random.randint(0, max_coord - 1)
        angle = random.uniform(0, 2 * math.pi)
        length = random.randint(1, max_coord // 4)
        x1 = max(0, min(max_coord - 1, int(x0 + length * math.cos(angle))))
        y1 = max(0, min(max_coord - 1, int(y0 + length * math.sin(angle))))
        RasterEngine.BresenhamLine(grid, x0, y0, x1, y1)
