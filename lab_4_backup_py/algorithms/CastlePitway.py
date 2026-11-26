"""
Castle-Pitteway algorithm - integer-only generation of conic sections (ellipse,
circle) and their arcs.

Idea: the curve  F(x, y) = ry^2 * x^2 + rx^2 * y^2 - rx^2 * ry^2 = 0  is traced
incrementally. At every step only one of two neighbouring pixels is chosen using
the sign of an integer decision variable, which is updated with additions only
(no multiplications by non-constants, no square roots, no floating point).

The first quadrant is split into two regions by the point where the slope is -1:
  region 1 (|slope| < 1): x is the driving axis, y decreases occasionally;
  region 2 (|slope| > 1): y is the driving axis, x increases occasionally.
The other three quadrants are obtained by symmetry. All decision variables are
scaled by 4 to avoid the fraction 1/4 of the half-pixel midpoint.
"""
import math


class CastlePitway:
    """Integer algorithm for generating curves (conic sections/arcs)."""

    @staticmethod
    def _trace(rx: int, ry: int):
        """Yield the (x, y) points of the first quadrant of the ellipse, x,y >= 0."""
        rx2 = rx * rx
        ry2 = ry * ry
        x = 0
        y = ry
        px = 0                  # 2 * ry^2 * x
        py = 2 * rx2 * y        # 2 * rx^2 * y

        # Region 1 (x is the driving axis)
        d = 4 * ry2 - 4 * rx2 * ry + rx2
        while px < py:
            yield x, y
            x += 1
            px += 2 * ry2
            if d < 0:
                d += 4 * (px + ry2)
            else:
                y -= 1
                py -= 2 * rx2
                d += 4 * (px - py + ry2)

        # Region 2 (y is the driving axis)
        d = ry2 * (2 * x + 1) ** 2 + 4 * rx2 * (y - 1) ** 2 - 4 * rx2 * ry2
        last_x = x
        while y >= 0:
            yield x, y
            last_x = x
            y -= 1
            py -= 2 * rx2
            if d > 0:
                d += 4 * (rx2 - py)
            else:
                x += 1
                px += 2 * ry2
                d += 4 * (rx2 - py + px)
        # very flat ellipses: finish the horizontal tail up to (rx, 0)
        for tx in range(last_x + 1, rx + 1):
            yield tx, 0

    @staticmethod
    def DrawEllipseInt(target, xc: int, yc: int, rx: int, ry: int) -> None:
        """Castle-Pitteway integer ellipse (rx == ry gives a circle)."""
        if rx < 0 or ry < 0:
            return
        if rx == 0 or ry == 0:  # degenerate ellipse: a segment
            for i in range(-rx, rx + 1):
                target.SetPixel(xc + i, yc, 1.0)
            for j in range(-ry, ry + 1):
                target.SetPixel(xc, yc + j, 1.0)
            return
        SetPixel = target.SetPixel
        for x, y in CastlePitway._trace(rx, ry):
            SetPixel(xc + x, yc + y, 1.0)
            SetPixel(xc - x, yc + y, 1.0)
            SetPixel(xc + x, yc - y, 1.0)
            SetPixel(xc - x, yc - y, 1.0)

    @staticmethod
    def DrawArcInt(target, xc: int, yc: int, rx: int, ry: int,
                   start_angle: float, end_angle: float) -> None:
        """Arc of an ellipse between two angles (radians). The angle grows from the +X
        axis towards the +Y axis; since Y points down on the screen this is clockwise. The curve itself is generated with integers;
        the angle is only used to select which generated pixels belong to the arc."""
        if rx <= 0 or ry <= 0:
            return
        two_pi = 2 * math.pi
        span = (end_angle - start_angle) % two_pi
        if span == 0 and end_angle != start_angle:
            span = two_pi
        a0 = start_angle % two_pi
        SetPixel = target.SetPixel

        def inside(dx: int, dy: int) -> bool:
            # angle of the pixel in parametric ellipse space
            ang = math.atan2(dy * rx, dx * ry) % two_pi
            return (ang - a0) % two_pi <= span + 1e-9

        for x, y in CastlePitway._trace(rx, ry):
            for dx, dy in {(x, y), (-x, y), (x, -y), (-x, -y)}:
                if inside(dx, dy):
                    SetPixel(xc + dx, yc + dy, 1.0)
