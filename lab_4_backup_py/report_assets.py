"""Collects measurements, charts and screenshots for the Lab 4 report (report/ folder)."""
import json
import math
import os
import random
import statistics
import time

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image

from algorithms.RasterEngine import RasterEngine
from algorithms.CastlePitway import CastlePitway
from VirtualGrid import VirtualGrid
from benchmark.Benchmark import Benchmark

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "report")
os.makedirs(OUT, exist_ok=True)
COL = {"DDA": "#d62728", "Step": "#8c564b", "Bresenham": "#1f77b4", "Wu": "#2ca02c",
       "Circle": "#ff7f0e", "CastlePitway": "#9467bd"}
NAME = {"Step": "Пошаговый", "DDA": "ЦДА", "Bresenham": "Брезенхем", "Wu": "Ву",
        "Circle": "Окружность Брезенхема", "CastlePitway": "Эллипс Касла-Питвея"}


def run_benchmark():
    random.seed(42)
    b = Benchmark(VirtualGrid(500, 500))
    b.RunFullBenchmark()
    return b


def charts(b):
    fig, ax = plt.subplots(1, 2, figsize=(11, 4))
    for a in ("Step", "DDA", "Bresenham", "Wu"):
        xs, ys = zip(*b.results[a])
        ax[0].plot(xs, ys, "o-", color=COL[a], label=NAME[a])
    ax[0].set_xlabel("число отрезков"); ax[0].set_ylabel("время, с")
    ax[0].set_title("Отрезки: время от числа примитивов"); ax[0].grid(alpha=.3); ax[0].legend()
    for a in ("Circle", "CastlePitway"):
        xs, ys = zip(*b.results[a])
        ax[1].plot(xs, ys, "o-", color=COL[a], label=NAME[a])
    ax[1].set_xlabel("число кривых"); ax[1].set_ylabel("время, с")
    ax[1].set_title("Кривые: время от числа примитивов"); ax[1].grid(alpha=.3); ax[1].legend()
    fig.tight_layout(); fig.savefig(os.path.join(OUT, "bench_count.png"), dpi=130); plt.close(fig)

    fig, ax = plt.subplots(figsize=(6, 4))
    for a in ("Step", "DDA", "Bresenham", "Wu"):
        xs, ys = zip(*b.length_results[a])
        ax.plot(xs, ys, "o-", color=COL[a], label=NAME[a])
    ax.set_xlabel("длина отрезка, px"); ax.set_ylabel(f"время на {b.LENGTH_N} отрезков, с")
    ax.set_title("Время от длины отрезка"); ax.grid(alpha=.3); ax.legend()
    fig.tight_layout(); fig.savefig(os.path.join(OUT, "bench_length.png"), dpi=130); plt.close(fig)


def per_op_timing():
    """Median of 5 runs on 5000 random segments, with a null target (no memory writes)."""
    random.seed(1)
    segs = [tuple(random.randint(0, 499) for _ in range(4)) for _ in range(5000)]

    class Null:
        def SetPixel(self, x, y, i):
            pass
    res = {}
    for name, f in (("Step", RasterEngine.StepLine), ("DDA", RasterEngine.DDALine),
                    ("Bresenham", RasterEngine.BresenhamLine), ("Wu", RasterEngine.WuLine)):
        ts = []
        for _ in range(5):
            t = Null(); a = time.perf_counter()
            for s in segs:
                f(t, *s)
            ts.append(time.perf_counter() - a)
        res[name] = statistics.median(ts)
    return res


def raster_pictures():
    """Rendering of the virtual raster (white background, black pixels), as in the app."""
    def save(grid, name, crop=None, zoom=1):
        arr = 255 - np.array(grid.grid, dtype=np.uint8)
        if crop:
            x0, y0, x1, y1 = crop
            arr = arr[y0:y1, x0:x1]
        im = Image.fromarray(arr).resize((arr.shape[1] * zoom, arr.shape[0] * zoom), Image.NEAREST)
        im.save(os.path.join(OUT, name))

    g = VirtualGrid(500, 500)
    for i in range(48):
        ang = 2 * math.pi * i / 48
        RasterEngine.BresenhamLine(g, 250, 250, int(250 + 200 * math.cos(ang)), int(250 + 200 * math.sin(ang)))
    save(g, "sun.png")

    # same short segment by all algorithms, zoomed; each in its own raster
    for name, f in (("Step", RasterEngine.StepLine), ("DDA", RasterEngine.DDALine),
                    ("Bresenham", RasterEngine.BresenhamLine), ("Wu", RasterEngine.WuLine)):
        g = VirtualGrid(24, 14)
        f(g, 1, 1, 21, 9)
        save(g, f"line_{name}.png", zoom=14)

    g = VirtualGrid(60, 60)
    RasterEngine.BresenhamCircle(g, 30, 30, 22)
    save(g, "circle.png", zoom=8)
    g = VirtualGrid(60, 60)
    CastlePitway.DrawEllipseInt(g, 30, 30, 26, 14)
    save(g, "ellipse.png", zoom=8)
    g = VirtualGrid(60, 60)
    CastlePitway.DrawArcInt(g, 30, 30, 26, 18, 0, math.pi * 1.5)
    save(g, "arc.png", zoom=8)


def worked_example():
    """Hand-checkable example: Bresenham for (0,0)->(8,3) and circle r=5, as a table."""
    x0, y0, x1, y1 = 0, 0, 8, 3
    dx, dy = abs(x1 - x0), abs(y1 - y0)
    sx = 1 if x0 < x1 else -1
    sy = 1 if y0 < y1 else -1
    err = dx - dy
    rows = []
    while True:
        rows.append((x0, y0, err))
        if x0 == x1 and y0 == y1:
            break
        e2 = 2 * err
        if e2 > -dy:
            err -= dy; x0 += sx
        if e2 < dx:
            err += dx; y0 += sy
    circ = []
    x, y, d = 0, 5, 1 - 5
    while x <= y:
        circ.append((x, y, d))
        d = d + 2 * x + 3 if d < 0 else d + 2 * (x - y) + 5
        if d >= 0 and False:
            pass
        x += 1
        # y update happens inside the branch above; recompute faithfully below
    # faithful trace (same as RasterEngine.BresenhamCircle)
    circ = []
    x, y, d = 0, 5, -4
    while x <= y:
        circ.append((x, y, d))
        if d < 0:
            d += 2 * x + 3
        else:
            d += 2 * (x - y) + 5
            y -= 1
        x += 1
    return rows, circ


def main():
    b = run_benchmark()
    charts(b)
    raster_pictures()
    ops = per_op_timing()
    rows, circ = worked_example()
    data = {"results": b.results, "length": b.length_results, "per_op": ops,
            "bresenham_trace": rows, "circle_trace": circ, "length_n": b.LENGTH_N}
    with open(os.path.join(OUT, "data.json"), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    print(json.dumps(ops, indent=1)); print(rows); print(circ)


if __name__ == "__main__":
    main()
