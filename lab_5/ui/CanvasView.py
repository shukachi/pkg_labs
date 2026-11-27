"""Система координат: преобразование мир <-> экран, сетка, оси, подписи."""
import math


class View:
    MIN_SCALE, MAX_SCALE = 1e-4, 1e7

    def __init__(self):
        self.scale = 30.0       # пикселей на единицу мира
        self.ox = 100.0         # экранные координаты начала мира (0, 0)
        self.oy = 500.0
        self.w = 800
        self.h = 600

    def W2S(self, x: float, y: float):
        return self.ox + x * self.scale, self.oy - y * self.scale

    def S2W(self, sx: float, sy: float):
        return (sx - self.ox) / self.scale, (self.oy - sy) / self.scale

    def Resize(self, w: int, h: int):
        self.w, self.h = max(w, 50), max(h, 50)

    def Pan(self, dx: float, dy: float):
        self.ox += dx
        self.oy += dy

    def ZoomAt(self, sx: float, sy: float, factor: float):
        wx, wy = self.S2W(sx, sy)
        self.scale = min(max(self.scale * factor, self.MIN_SCALE), self.MAX_SCALE)
        self.ox = sx - wx * self.scale
        self.oy = sy + wy * self.scale

    def Fit(self, xmin, ymin, xmax, ymax, margin: float = 0.12):
        w = max(xmax - xmin, 1e-6)
        h = max(ymax - ymin, 1e-6)
        self.scale = min(self.w * (1 - 2 * margin) / w, self.h * (1 - 2 * margin) / h)
        self.scale = min(max(self.scale, self.MIN_SCALE), self.MAX_SCALE)
        cx, cy = (xmin + xmax) / 2, (ymin + ymax) / 2
        self.ox = self.w / 2 - cx * self.scale
        self.oy = self.h / 2 + cy * self.scale

    def Step(self) -> float:
        """«Красивый» шаг сетки 1-2-5 × 10^n, около 80 px."""
        raw = 80.0 / self.scale
        mag = 10 ** math.floor(math.log10(raw))
        for m in (1, 2, 5, 10):
            if raw <= m * mag:
                return m * mag
        return 10 * mag

    def VisibleWorld(self):
        x0, y1 = self.S2W(0, 0)
        x1, y0 = self.S2W(self.w, self.h)
        return x0, y0, x1, y1

    @staticmethod
    def Fmt(v: float, step: float) -> str:
        if abs(v) < step * 1e-6:
            return "0"
        decimals = max(0, -int(math.floor(math.log10(step))))
        if abs(v) >= 1e6 or (abs(v) < 1e-3):
            return f"{v:.3g}"
        return f"{v:.{decimals}f}"

    def DrawGrid(self, c, colors):
        w, h = self.w, self.h
        step = self.Step()
        x0, y0, x1, y1 = self.VisibleWorld()
        i0, i1 = math.floor(x0 / step), math.ceil(x1 / step)
        j0, j1 = math.floor(y0 / step), math.ceil(y1 / step)
        for i in range(i0, i1 + 1):
            sx = self.W2S(i * step, 0)[0]
            c.create_line(sx, 0, sx, h, fill=colors["grid"], tags="grid")
        for j in range(j0, j1 + 1):
            sy = self.W2S(0, j * step)[1]
            c.create_line(0, sy, w, sy, fill=colors["grid"], tags="grid")

        axis_y = min(max(self.oy, 0), h)         # ось X (экранная y), прижатая к краю, если ушла
        axis_x = min(max(self.ox, 0), w)
        c.create_line(0, self.oy, w, self.oy, fill=colors["axis"], width=2, arrow="last", tags="axis")
        c.create_line(self.ox, h, self.ox, 0, fill=colors["axis"], width=2, arrow="last", tags="axis")
        ty = min(max(self.oy + 12, 12), h - 10)
        tx = min(max(self.ox - 5, 38), w - 4)
        for i in range(i0, i1 + 1):
            if i == 0 and 0 <= self.ox <= w and 0 <= self.oy <= h:
                continue
            sx = self.W2S(i * step, 0)[0]
            c.create_text(sx, ty, text=self.Fmt(i * step, step), fill=colors["text"],
                          font=("Segoe UI", 8), tags="axis")
            c.create_line(sx, axis_y - 3, sx, axis_y + 3, fill=colors["axis"], tags="axis")
        for j in range(j0, j1 + 1):
            if j == 0 and 0 <= self.ox <= w and 0 <= self.oy <= h:
                continue
            sy = self.W2S(0, j * step)[1]
            c.create_text(tx, sy, text=self.Fmt(j * step, step), fill=colors["text"],
                          anchor="e", font=("Segoe UI", 8), tags="axis")
            c.create_line(axis_x - 3, sy, axis_x + 3, sy, fill=colors["axis"], tags="axis")
        c.create_text(self.ox - 5, self.oy + 12, text="0", fill=colors["text"],
                      anchor="e", font=("Segoe UI", 8), tags="axis")
        c.create_text(w - 10, min(max(self.oy - 12, 10), h - 24), text="X", fill=colors["axis"],
                      font=("Segoe UI", 10, "bold"), tags="axis")
        c.create_text(min(max(self.ox + 12, 10), w - 10), 10, text="Y", fill=colors["axis"],
                      font=("Segoe UI", 10, "bold"), tags="axis")
        c.create_text(w - 6, h - 6, anchor="se", fill=colors["text"], font=("Segoe UI", 8),
                      text=f"шаг сетки = {self.Fmt(step, step)}  |  масштаб: {self.scale:.4g} px/ед.",
                      tags="axis")
