"""Benchmark demonstration window: explanation, progress, live charts and raster preview."""
import queue
import threading
import tkinter as tk
from tkinter import ttk
import numpy as np

from VirtualGrid import VirtualGrid
from benchmark.Benchmark import Benchmark

COLORS = {"DDA": "#d62728", "Step": "#8c564b", "Bresenham": "#1f77b4", "Wu": "#2ca02c",
          "Circle": "#ff7f0e", "CastlePitway": "#9467bd"}

EXPLAIN = (
    "Что происходит в стресс-тесте\n\n"
    "Для каждого алгоритма генерируется набор случайных примитивов "
    "(отрезки во всех 8 октантах, окружности, эллипсы) и замеряется, за сколько "
    "они растеризуются в виртуальную сетку 500x500 (perf_counter). Отрисовка на "
    "экране в замер НЕ входит.\n\n"
    "График 1: время от числа примитивов. Отрезки: Пошаговый, DDA, Брезенхем, Ву "
    "(5k/10k/15k/20k); кривые: окружность Брезенхема и эллипс Касла-Питвея "
    "(2.5k/5k/7.5k/10k). По оси X - доля от максимума для данной серии. "
    "Рост линейный: время ~ числу примитивов.\n\n"
    "График 2: время от длины отрезка (3000 отрезков фиксированной длины "
    "50...450 px). Число пикселей на отрезок пропорционально длине, поэтому "
    "время тоже растёт линейно.\n\n"
    "Как читать: чем ниже линия, тем быстрее алгоритм. Брезенхем работает только "
    "с целыми числами (сложения и сравнения), DDA и Пошаговый используют float и "
    "округление на каждом шаге, Ву рисует по 2 пикселя с яркостью на шаг и "
    "обычно самый медленный.\n\n"
    "Справа - превью растра последнего замера. Итоги дублируются в консоль."
)


class BenchmarkWindow:
    def __init__(self, root):
        self.root = root
        self.q = queue.Queue()
        self.bench = Benchmark(VirtualGrid(500, 500))  # own grid: main grid stays untouched
        self.total = self.bench.TotalSteps()
        self.done_steps = 0
        self.data = {}
        self.length_data = {}
        self._img = None

        self.win = tk.Toplevel(root)
        self.win.title("Стресс-тест растеризации")
        self.win.geometry("1380x760")
        self.win.protocol("WM_DELETE_WINDOW", self.close)

        left = ttk.Frame(self.win)
        left.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=8, pady=8)
        txt = tk.Text(left, wrap="word", width=46, height=22, font=("Arial", 9))
        txt.insert("1.0", EXPLAIN)
        txt.config(state="disabled")
        txt.pack(fill=tk.X)
        self.status = ttk.Label(left, text="Запуск...", font=("Arial", 10, "bold"), wraplength=380)
        self.status.pack(anchor=tk.W, pady=(8, 2))
        self.progress = ttk.Progressbar(left, maximum=self.total, length=300)
        self.progress.pack(fill=tk.X)
        self.table = tk.Text(left, height=10, font=("Consolas", 9))
        self.table.pack(fill=tk.BOTH, expand=True, pady=(8, 0))

        mid = ttk.Frame(self.win)
        mid.pack(side=tk.LEFT, fill=tk.BOTH, padx=4, pady=8)
        self.chart = tk.Canvas(mid, width=540, height=340, bg="white", highlightthickness=1)
        self.chart.pack()
        self.chart2 = tk.Canvas(mid, width=540, height=340, bg="white", highlightthickness=1)
        self.chart2.pack(pady=(8, 0))

        right = ttk.Frame(self.win)
        right.pack(side=tk.LEFT, fill=tk.BOTH, padx=8, pady=8)
        ttk.Label(right, text="Растр последнего замера").pack()
        self.preview = tk.Canvas(right, width=270, height=270, bg="white", highlightthickness=1)
        self.preview.pack()

        self.draw_charts()
        threading.Thread(target=self.worker, daemon=True).start()
        self.win.after(100, self.poll)

    def worker(self):
        def snap():
            return np.array(self.bench.grid.grid, dtype=np.uint8)

        def on_step(algo, n, elapsed):
            self.q.put(("step", algo, n, elapsed, snap()))

        def on_length_step(algo, length, elapsed):
            self.q.put(("length", algo, length, elapsed, snap()))
        try:
            self.bench.RunFullBenchmark(on_step=on_step, on_length_step=on_length_step)
            self.q.put(("done",))
        except Exception as e:
            self.q.put(("error", str(e)))

    def poll(self):
        try:
            while True:
                msg = self.q.get_nowait()
                if msg[0] in ("step", "length"):
                    kind, algo, x, elapsed, snap = msg
                    self.done_steps += 1
                    self.progress["value"] = self.done_steps
                    if kind == "step":
                        self.data.setdefault(algo, []).append((x, elapsed))
                        what = f"{x} примитивов"
                        row = f"{algo:<12} {x:>7} шт  {elapsed:8.3f} c\n"
                    else:
                        self.length_data.setdefault(algo, []).append((x, elapsed))
                        what = f"длина {x} px"
                        row = f"{algo:<12} L={x:>4} px  {elapsed:8.3f} c\n"
                    self.status.config(text=f"Готово {self.done_steps}/{self.total}: {algo}, {what} - {elapsed:.2f} c")
                    self.table.insert("end", row)
                    self.table.see("end")
                    self.draw_charts()
                    self.draw_preview(snap)
                elif msg[0] == "done":
                    self.status.config(text="Бенчмарк завершён. Итоги выведены и в консоль.")
                    return
                elif msg[0] == "error":
                    self.status.config(text=f"Ошибка: {msg[1]}")
                    return
        except queue.Empty:
            pass
        if self.win.winfo_exists():
            self.win.after(100, self.poll)

    def draw_charts(self):
        def frac1(algo, x):
            return x / (10000 if algo in ("Circle", "CastlePitway") else 20000)
        ticks1 = [(i / 4, f"{25 * i}%") for i in range(5)]
        self._draw_chart(self.chart, self.data, frac1, ticks1,
                         "время от числа примитивов (% от максимума серии: 20k отрезков / 10k кривых)")
        ticks2 = [(v / 500, str(v)) for v in range(0, 501, 100)]
        self._draw_chart(self.chart2, self.length_data, lambda a, x: x / 500, ticks2,
                         f"время от длины отрезка, px ({Benchmark.LENGTH_N} отрезков)")

    def _draw_chart(self, c, data, xfrac, ticks, xlabel):
        c.delete("all")
        L, R, T, B = 55, 520, 40, 280
        c.create_line(L, T, L, B, R, B)
        max_t = max([t for pts in data.values() for _, t in pts] + [0.5]) * 1.1
        for i in range(5):
            y = B - (B - T) * i / 4
            c.create_text(L - 5, y, text=f"{max_t * i / 4:.1f}", anchor="e", font=("Arial", 8))
            c.create_line(L, y, R, y, fill="#eee")
        for f, label in ticks:
            x = L + (R - L) * f
            c.create_text(x, B + 10, text=label, font=("Arial", 8))
        c.create_text((L + R) / 2, B + 28, text=xlabel, font=("Arial", 8))
        c.create_text(20, (T + B) / 2, text="сек", font=("Arial", 9))
        for algo, pts in data.items():
            col = COLORS.get(algo, "black")
            xy = []
            for x, t in pts:
                xy += [L + (R - L) * xfrac(algo, x), B - (B - T) * t / max_t]
            for i in range(0, len(xy), 2):
                c.create_oval(xy[i] - 3, xy[i + 1] - 3, xy[i] + 3, xy[i + 1] + 3, fill=col, outline=col)
            if len(xy) >= 4:
                c.create_line(*xy, fill=col, width=2)
        # legend: two rows
        names = [a for a in COLORS if a in data or c is self.chart]
        for i, algo in enumerate(names):
            col = COLORS[algo]
            lx = 8 + (i % 3) * 170
            ly = 8 + (i // 3) * 14
            c.create_rectangle(lx, ly, lx + 10, ly + 10, fill=col, outline=col)
            c.create_text(lx + 14, ly + 5, text=algo, anchor="w", font=("Arial", 8))

    def draw_preview(self, arr):
        inv = (255 - arr).astype(np.uint8)
        ppm = b"P5 500 500 255\n" + inv.tobytes()
        self._img = tk.PhotoImage(data=ppm, format="PPM").subsample(2, 2)  # 250x250
        self.preview.delete("all")
        self.preview.create_image(10, 10, image=self._img, anchor="nw")

    def close(self):
        self.bench.cancelled = True
        self.win.destroy()
