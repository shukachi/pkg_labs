"""
VirtualGrid - stores a 2D pixel matrix and tracks benchmark statistics.

This module implements the virtual raster: a 2D int/double grid where algorithms
only set flags/intensities. UI rendering happens separately from GridPainter.
"""
from typing import List, Tuple
from algorithms.RasterEngine import IRasterTarget


class VirtualGrid(IRasterTarget):
    """2D pixel matrix - the virtual raster target for all raster algorithms."""

    def __init__(self, width: int, height: int):
        self.Width = width
        self.Height = height
        # int grid: 0 = empty, 1..255 = pixel filled with intensity level
        self.grid: List[List[int]] = [[0] * width for _ in range(height)]

    def SetPixel(self, x: int, y: int, intensity: float) -> None:
        """Set pixel intensity in the virtual raster (clamped 0..255)."""
        if 0 <= x < self.Width and 0 <= y < self.Height:
            value = int(round(intensity * 255))
            self.grid[y][x] = max(0, min(255, value))

    def GetPixel(self, x: int, y: int) -> int:
        """Read pixel value from virtual raster."""
        if 0 <= x < self.Width and 0 <= y < self.Height:
            return self.grid[y][x]
        return 0

    def Reset(self) -> None:
        """Clear the entire virtual raster."""
        for y in range(self.Height):
            row = self.grid[y]
            for x in range(self.Width):
                row[x] = 0

    def IsPixelSet(self, x: int, y: int) -> bool:
        """Check whether a pixel is set (non-zero)."""
        if 0 <= x < self.Width and 0 <= y < self.Height:
            return self.grid[y][x] > 0
        return False

    def GetPixelCount(self) -> int:
        """Count non-zero pixels - useful for benchmark stats."""
        count = 0
        for y in range(self.Height):
            row = self.grid[y]
            for x in range(self.Width):
                if row[x] > 0:
                    count += 1
        return count


class BenchmarkStats:
    """Tracks timing statistics for stress tests."""

    def __init__(self):
        self.total_time: float = 0.0
        self.primitive_count: int = 0
        self.primitive_type: str = ""
        self.pixel_count: int = 0
        self.data_points: List[Tuple[int, float]] = []  # (n_primitives, seconds)

    def RecordRun(self, n_primitives: int, elapsed: float, pixel_count: int = 0):
        self.total_time = elapsed
        self.primitive_count = n_primitives
        self.pixel_count = pixel_count
        self.data_points.append((n_primitives, elapsed))

    def Clear(self):
        self.total_time = 0.0
        self.primitive_count = 0
        self.pixel_count = 0
        self.data_points = []

    def ToCSV(self) -> str:
        lines = ["n_primitives,seconds,pixel_count"]
        for n, t in self.data_points:
            lines.append(f"{n},{t:.6f},{self.pixel_count}")
        return "\n".join(lines)