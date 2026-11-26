import math


class CastlePitway:

    @staticmethod
    def _trace(rx: int, ry: int):
        rx2 = rx * rx
        ry2 = ry * ry
        x = 0
        y = ry
        px = 0
        py = 2 * rx2 * y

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
        for tx in range(last_x + 1, rx + 1):
            yield tx, 0

    @staticmethod
    def DrawEllipseInt(target, xc: int, yc: int, rx: int, ry: int) -> None:
        if rx < 0 or ry < 0:
            return
        if rx == 0 or ry == 0:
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
        if rx <= 0 or ry <= 0:
            return
        two_pi = 2 * math.pi
        span = (end_angle - start_angle) % two_pi
        if span == 0 and end_angle != start_angle:
            span = two_pi
        a0 = start_angle % two_pi
        SetPixel = target.SetPixel

        def inside(dx: int, dy: int) -> bool:
            ang = math.atan2(dy * rx, dx * ry) % two_pi
            return (ang - a0) % two_pi <= span + 1e-9

        for x, y in CastlePitway._trace(rx, ry):
            for dx, dy in {(x, y), (-x, y), (x, -y), (-x, -y)}:
                if inside(dx, dy):
                    SetPixel(xc + dx, yc + dy, 1.0)
