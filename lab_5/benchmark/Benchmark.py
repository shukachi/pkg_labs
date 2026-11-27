"""Замеры для отчёта: время запроса от глубины дерева, плотности данных и числа отрезков,
сравнение SC и LB по операциям. Результат — report/data.json и benchmark_results.csv.

Запуск:  python -m benchmark.Benchmark          (около 2–3 минут)
         python -m benchmark.Benchmark --quick  (быстрый прогон для проверки)
"""
import csv
import json
import os
import statistics
import sys
import time

import numpy as np

from algorithms.AabbPrefilter import ClipAll
from algorithms.Quadtree import Quadtree
from benchmark import OpStats
from benchmark.DataGenerator import Generate
from core.Geometry import Rect

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REP = os.path.join(HERE, "report")
SIZE = 1000.0


def Windows(k: int, side: float, seed: int):
    """k окон заданной стороны со случайным положением внутри области данных."""
    rng = np.random.default_rng(seed)
    xs = rng.uniform(0, SIZE - side, k)
    ys = rng.uniform(0, SIZE - side, k)
    return [Rect(x, y, x + side, y + side) for x, y in zip(xs, ys)]


def MedianMs(fn, windows, repeat=1):
    ts = []
    for w in windows:
        best = 1e9
        for _ in range(repeat):
            t = time.perf_counter()
            fn(w)
            best = min(best, time.perf_counter() - t)
        ts.append(best * 1000.0)
    return statistics.median(ts)


def RunDepth(n, kinds, depths, side, k):
    out = {}
    for kind in kinds:
        data = Generate(kind, n, SIZE, seed=1)
        wins = Windows(k, side, 7)
        brute = MedianMs(lambda w: ClipAll(*data, w, prefilter=False), wins[:5])
        aabb = MedianMs(lambda w: ClipAll(*data, w, prefilter=True), wins[:10])
        rows = []
        for d in depths:
            t0 = time.perf_counter()
            tree = Quadtree(*data, d)
            build = (time.perf_counter() - t0) * 1000.0
            q = MedianMs(lambda w: tree.Query(w), wins)
            stats = [tree.Query(w)[5] for w in wins[:10]]
            rows.append({"depth": d, "build_ms": build, "query_ms": q,
                         "candidates": statistics.median(s["n_candidates"] for s in stats),
                         "full": statistics.median(s["n_full"] for s in stats),
                         "nodes": statistics.median(s["visited_nodes"] for s in stats),
                         "visible": statistics.median(s["visible"] for s in stats)})
            print(f"  depth: {kind} d={d:2d} build={build:6.0f} ms  query={q:6.2f} ms", flush=True)
        out[kind] = {"brute_ms": brute, "aabb_ms": aabb, "rows": rows}
    return out


def RunN(sizes, kind, depth, side, k):
    rows = []
    for n in sizes:
        data = Generate(kind, n, SIZE, seed=2)
        wins = Windows(k, side, 9)
        tree = Quadtree(*data, depth)
        rows.append({"n": n,
                     "brute_ms": MedianMs(lambda w: ClipAll(*data, w, prefilter=False), wins[:6]),
                     "aabb_ms": MedianMs(lambda w: ClipAll(*data, w, prefilter=True), wins[:10]),
                     "tree_ms": MedianMs(lambda w: tree.Query(w), wins),
                     "build_ms": tree.build_ms})
        print(f"  N: n={n:8d} brute={rows[-1]['brute_ms']:7.2f} aabb={rows[-1]['aabb_ms']:6.2f} "
              f"tree={rows[-1]['tree_ms']:5.2f} ms", flush=True)
    return rows


def RunDensity(n, sigmas, depth, side, k):
    """Плотность: чем меньше sigma, тем плотнее кластеры (и пустее остальное поле)."""
    rows = []
    for sf in sigmas:
        if sf is None:
            data = Generate("uniform", n, SIZE, seed=3)
            label = "равномерно"
            peak = n / SIZE ** 2
        else:
            data = Generate("clustered", n, SIZE, seed=3, sigma_frac=sf, clusters=40)
            label = f"σ={sf:g}"
        hist, _, _ = np.histogram2d(data[0], data[1], bins=50, range=[[0, SIZE], [0, SIZE]])
        peak = float(hist.max()) / (SIZE / 50) ** 2
        wins = Windows(k, side, 11)
        tree = Quadtree(*data, depth)
        stats = [tree.Query(w)[5] for w in wins[:10]]
        rows.append({"label": label, "sigma": sf, "peak_density": peak,
                     "tree_ms": MedianMs(lambda w: tree.Query(w), wins),
                     "aabb_ms": MedianMs(lambda w: ClipAll(*data, w, prefilter=True), wins[:10]),
                     "candidates": statistics.median(s["n_candidates"] for s in stats),
                     "visible": statistics.median(s["visible"] for s in stats)})
        print(f"  density: {label:12s} peak={peak:8.3f}/ед.²  tree={rows[-1]['tree_ms']:5.2f} ms  "
              f"aabb={rows[-1]['aabb_ms']:6.2f} ms", flush=True)
    return rows


def RunWindowSize(n, kind, depth, sides, k):
    data = Generate(kind, n, SIZE, seed=1)
    tree = Quadtree(*data, depth)
    rows = []
    for side in sides:
        wins = Windows(k, side, 13)
        stats = [tree.Query(w)[5] for w in wins[:10]]
        rows.append({"side": side, "tree_ms": MedianMs(lambda w: tree.Query(w), wins),
                     "aabb_ms": MedianMs(lambda w: ClipAll(*data, w, prefilter=True), wins[:10]),
                     "visible": statistics.median(s["visible"] for s in stats),
                     "full": statistics.median(s["n_full"] for s in stats)})
        print(f"  window: side={side:4d} tree={rows[-1]['tree_ms']:6.2f} ms", flush=True)
    return rows


def Main(quick=False):
    os.makedirs(REP, exist_ok=True)
    n = 100000 if quick else 500000
    k = 12 if quick else 40
    data = {"n": n, "size": SIZE, "window_side": 150, "queries_per_point": k}
    print("== глубина дерева", flush=True)
    data["depth"] = RunDepth(n, ["uniform", "clustered"], list(range(1, 13)), 150, k)
    print("== число отрезков", flush=True)
    data["by_n"] = RunN([10000, 50000, 100000] if quick else [10000, 50000, 100000, 250000, 500000, 1000000],
                        "clustered", 8, 150, k)
    print("== плотность данных", flush=True)
    data["density"] = RunDensity(n, [None, 0.12, 0.06, 0.03, 0.015, 0.0075], 8, 150, k)
    print("== размер окна", flush=True)
    data["window"] = RunWindowSize(n, "clustered", 8, [20, 60, 150, 300, 500, 800], k)
    print("== операции SC vs LB", flush=True)
    data["ops"] = OpStats.Run(20000 if not quick else 2000)

    with open(os.path.join(REP, "data.json"), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    with open(os.path.join(HERE, "benchmark_results.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["series", "kind", "x", "value_ms"])
        for kind, d in data["depth"].items():
            for r in d["rows"]:
                w.writerow(["depth_query", kind, r["depth"], f"{r['query_ms']:.4f}"])
                w.writerow(["depth_build", kind, r["depth"], f"{r['build_ms']:.2f}"])
        for r in data["by_n"]:
            for m in ("brute", "aabb", "tree"):
                w.writerow([f"n_{m}", "clustered", r["n"], f"{r[m + '_ms']:.4f}"])
        for r in data["density"]:
            w.writerow(["density_tree", r["label"], f"{r['peak_density']:.4f}", f"{r['tree_ms']:.4f}"])
            w.writerow(["density_aabb", r["label"], f"{r['peak_density']:.4f}", f"{r['aabb_ms']:.4f}"])
    print("saved", os.path.join(REP, "data.json"))


if __name__ == "__main__":
    Main(quick="--quick" in sys.argv)
