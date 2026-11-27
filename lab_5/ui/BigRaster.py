"""Векторная растеризация множества отрезков в numpy-буфер (без циклов по отрезкам)."""
import numpy as np


class Transform:
    """Мир -> пиксели: px = (x - wx0) * k, py = h - (y - wy0) * k (ось Y вверх)."""

    def __init__(self, wx0, wy0, wx1, wy1, width, height, margin=10):
        self.w, self.h = width, height
        self.k = min((width - 2 * margin) / max(wx1 - wx0, 1e-9), (height - 2 * margin) / max(wy1 - wy0, 1e-9))
        self.ox = margin - wx0 * self.k
        self.oy = height - margin + wy0 * self.k

    def X(self, x):
        return x * self.k + self.ox

    def Y(self, y):
        return self.oy - y * self.k

    def InvX(self, px):
        return (px - self.ox) / self.k

    def InvY(self, py):
        return (self.oy - py) / self.k


def Rasterize(px1, py1, px2, py2, width, height, max_pixels=6_000_000):
    """Индексы пикселей (плоские, y*width+x) всех отрезков; точки вне буфера отбрасываются.
    Число шагов отрезка = max(|dx|,|dy|)+1 (DDA). float32 и минимум временных массивов:
    на 600 тыс. пикселей это ~30% быстрее варианта на float64.
    При total > max_pixels набор равномерно прореживается (LOD) — это влияет только на отрисовку."""
    n = px1.shape[0]
    if n == 0:
        return np.empty(0, dtype=np.int64)
    px1 = px1.astype(np.float32)
    py1 = py1.astype(np.float32)
    dx = px2.astype(np.float32) - px1
    dy = py2.astype(np.float32) - py1
    steps = (np.maximum(np.abs(dx), np.abs(dy)) + 1).astype(np.int32)
    total = int(steps.sum(dtype=np.int64))
    if total > max_pixels:
        keep = max(1, int(n * max_pixels / total))
        sel = np.linspace(0, n - 1, keep).astype(np.int64)
        px1, py1, dx, dy, steps = px1[sel], py1[sel], dx[sel], dy[sel], steps[sel]
        total = int(steps.sum(dtype=np.int64))
    inv = (1.0 / np.maximum(steps - 1, 1)).astype(np.float32)
    start = np.cumsum(steps, dtype=np.int64) - steps
    k = np.arange(total, dtype=np.float32)
    k -= np.repeat(start.astype(np.float32), steps)          # номер шага внутри отрезка
    k *= np.repeat(inv, steps)                               # параметр t в [0, 1]
    x = np.repeat(px1, steps)
    x += k * np.repeat(dx, steps)
    y = np.repeat(py1, steps)
    y += k * np.repeat(dy, steps)
    np.rint(x, out=x)
    np.rint(y, out=y)
    xi = x.astype(np.int32)
    yi = y.astype(np.int32)
    ok = (xi >= 0) & (xi < width) & (yi >= 0) & (yi < height)
    return yi[ok].astype(np.int64) * width + xi[ok]


def Paint(buf: np.ndarray, flat_idx: np.ndarray, rgb) -> None:
    buf.reshape(-1, 3)[flat_idx] = rgb
