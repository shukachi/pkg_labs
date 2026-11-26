# Rasterization Algorithms Library
# Core algorithms: DDA, Bresenham, Wu, Bresenham Circle - all with 8 octant support

from typing import Tuple, List, Optional
import math

class IRasterTarget:
    """Interface for raster operations - fills a virtual grid"""
    def SetPixel(self, x: int, y: int, intensity: float) -> None:
        raise NotImplementedError("Must implement")

class GridTarget(IRasterTarget):
    """Virtual grid target that stores pixel intensities"""
    def __init__(self, width: int, height: int):
        self.Width = width
        self.Height = height
        self.intensity_grid = [[0.0] * width for _ in range(height)]
    
    def SetPixel(self, x: int, y: int, intensity: float) -> None:
        if 0 <= x < self.Width and 0 <= y < self.Height:
            self.intensity_grid[y][x] = intensity

class RasterEngine:
    """Static library of rasterization algorithms"""

    @staticmethod
    def DDALine(target: IRasterTarget, x0: int, y0: int, x1: int, y1: int) -> None:
        """Digital Differential Analyzer line algorithm (all octants)."""
        dx = x1 - x0
        dy = y1 - y0
        steps = max(abs(dx), abs(dy))
        if steps == 0:
            target.SetPixel(x0, y0, 1.0)
            return
        x_inc = dx / steps
        y_inc = dy / steps
        x = float(x0)
        y = float(y0)
        for _ in range(steps + 1):
            target.SetPixel(int(math.floor(x + 0.5)), int(math.floor(y + 0.5)), 1.0)
            x += x_inc
            y += y_inc

    @staticmethod
    def StepLine(target: IRasterTarget, x0: int, y0: int, x1: int, y1: int) -> None:
        """Step-by-step (incremental) algorithm: y = k*x + b, evaluated at every integer x.
        For steep lines the roles of x and y are swapped (x = k*y + b), so all 8 octants work.
        Each step needs a multiplication, an addition and a rounding."""
        dx = x1 - x0
        dy = y1 - y0
        if dx == 0 and dy == 0:
            target.SetPixel(x0, y0, 1.0)
            return
        if abs(dx) >= abs(dy):
            k = dy / dx
            b = y0 - k * x0
            step = 1 if dx > 0 else -1
            for x in range(x0, x1 + step, step):
                target.SetPixel(x, int(math.floor(k * x + b + 0.5)), 1.0)
        else:
            k = dx / dy
            b = x0 - k * y0
            step = 1 if dy > 0 else -1
            for y in range(y0, y1 + step, step):
                target.SetPixel(int(math.floor(k * y + b + 0.5)), y, 1.0)

    @staticmethod
    def BresenhamLine(target: IRasterTarget, x0: int, y0: int, x1: int, y1: int) -> None:
        """Bresenham's line algorithm - integer only, all 8 octants"""
        dx = abs(x1 - x0)
        dy = abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx - dy

        while True:
            target.SetPixel(x0, y0, 1.0)
            if x0 == x1 and y0 == y1:
                break
            e2 = 2 * err
            if e2 > -dy:
                err -= dy
                x0 += sx
            if e2 < dx:
                err += dx
                y0 += sy

    @staticmethod
    def WuLine(target: IRasterTarget, x0: int, y0: int, x1: int, y1: int) -> None:
        """Wu's anti-aliasing line algorithm (all octants)."""
        steep = abs(y1 - y0) > abs(x1 - x0)
        if steep:
            x0, y0 = y0, x0
            x1, y1 = y1, x1
        if x0 > x1:
            x0, x1 = x1, x0
            y0, y1 = y1, y0

        def plot(a: int, b: int, c: float) -> None:
            if c <= 0.0:
                return
            if steep:
                target.SetPixel(b, a, c)
            else:
                target.SetPixel(a, b, c)

        dx = x1 - x0
        dy = y1 - y0
        if dx == 0:
            plot(x0, y0, 1.0)
            return
        gradient = dy / dx
        y = float(y0)
        for x in range(x0, x1 + 1):
            yi = int(math.floor(y))
            f = y - yi
            plot(x, yi, 1.0 - f)
            plot(x, yi + 1, f)
            y += gradient

    @staticmethod
    def BresenhamCircle(target: IRasterTarget, xc: int, yc: int, r: int) -> None:
        """Midpoint/Bresenham circle - all octants via symmetry"""
        if r < 0:
            return
        x = 0
        y = r
        d = 1 - r
        while x <= y:
            target.SetPixel(xc + x, yc + y, 1.0)
            target.SetPixel(xc - x, yc + y, 1.0)
            target.SetPixel(xc + x, yc - y, 1.0)
            target.SetPixel(xc - x, yc - y, 1.0)
            target.SetPixel(xc + y, yc + x, 1.0)
            target.SetPixel(xc - y, yc + x, 1.0)
            target.SetPixel(xc + y, yc - x, 1.0)
            target.SetPixel(xc - y, yc - x, 1.0)
            if d < 0:
                d += 2 * x + 3
            else:
                d += 2 * (x - y) + 5
                y -= 1
            x += 1
