"""Режим больших данных: 500 000+ отрезков, окно движется по базе, отсечение в реальном времени."""
import time
import tkinter as tk
from tkinter import ttk

import numpy as np
from PIL import Image, ImageTk

from algorithms.AabbPrefilter import ClipAll
from algorithms.Quadtree import Quadtree
from benchmark.DataGenerator import Generate, RandomCoords
from core.Geometry import Rect
from ui.BigRaster import Paint, Rasterize, Transform

BG = (255, 255, 255)
ORIG = (205, 222, 240)
RES = (30, 150, 40)
WIN = (214, 39, 40)
SIZE = 1000.0
MODES = ("Quadtree + AABB", "Только AABB-префильтр", "Полный перебор (Лианг–Барски)")


class BigDataWindow:
    def __init__(self, parent):
        self.top = tk.Toplevel(parent)
        self.top.title("Большие данные — отсечение в реальном времени")
        self.top.geometry("1250x800")
        self.top.protocol("WM_DELETE_WINDOW", self.Close)

        self.n = tk.IntVar(value=500000)
        self.kind = tk.StringVar(value="clustered")
        self.depth = tk.IntVar(value=8)
        self.mode = tk.StringVar(value=MODES[0])
        self.win_size = tk.DoubleVar(value=120.0)
        self.animate = tk.BooleanVar(value=True)
        self.dynamic = tk.IntVar(value=0)
        self.show_bg = tk.BooleanVar(value=True)
        self.lod = tk.BooleanVar(value=True)

        self.tree = None
        self.data = None
        self.rng = np.random.default_rng(1)
        self.rect = Rect(400, 400, 520, 520)
        self.phase = 0.0
        self.drag = False
        self.tf = None
        self.bg = None
        self.photo = None
        self.frames = []                      # времена кадров для FPS
        self.last_t = time.perf_counter()
        self.running = True
        self.stat_cache = ""
        self.rebuilds = 0

        self.Build()
        self.top.after(100, self.Generate)

    # ---------------------------------------------------------------- UI
    def Build(self):
        p = ttk.Frame(self.top, padding=8, width=300)
        p.pack(side=tk.LEFT, fill=tk.Y)
        p.pack_propagate(False)

        ttk.Label(p, text="Число отрезков").pack(anchor="w")
        ttk.Combobox(p, textvariable=self.n, values=[10000, 100000, 500000, 1000000],
                     width=12).pack(anchor="w")
        ttk.Label(p, text="Распределение").pack(anchor="w", pady=(6, 0))
        ttk.Combobox(p, textvariable=self.kind, values=["uniform", "clustered"], state="readonly",
                     width=12).pack(anchor="w")
        ttk.Button(p, text="Сгенерировать и построить дерево", command=self.Generate).pack(fill=tk.X, pady=6)

        ttk.Label(p, text="Глубина дерева").pack(anchor="w")
        self.depth_scale = tk.Scale(p, from_=0, to=14, orient=tk.HORIZONTAL, variable=self.depth,
                                    command=lambda v: None)
        self.depth_scale.pack(fill=tk.X)
        self.depth_scale.bind("<ButtonRelease-1>", lambda e: self.RebuildTree())

        ttk.Label(p, text="Способ отсечения").pack(anchor="w", pady=(6, 0))
        for m in MODES:
            ttk.Radiobutton(p, text=m, variable=self.mode, value=m).pack(anchor="w")

        ttk.Label(p, text="Размер окна").pack(anchor="w", pady=(6, 0))
        tk.Scale(p, from_=5, to=900, orient=tk.HORIZONTAL, variable=self.win_size, resolution=5,
                 command=self.OnWinSize).pack(fill=tk.X)
        ttk.Label(p, text="Обновляемых отрезков за кадр\n(динамический поток)").pack(anchor="w", pady=(6, 0))
        tk.Scale(p, from_=0, to=5000, orient=tk.HORIZONTAL, variable=self.dynamic, resolution=100).pack(fill=tk.X)

        ttk.Checkbutton(p, text="Окно движется само", variable=self.animate).pack(anchor="w", pady=(6, 0))
        ttk.Checkbutton(p, text="Показывать все отрезки (фон)", variable=self.show_bg,
                        command=self.RenderBackground).pack(anchor="w")
        ttk.Checkbutton(p, text="LOD: прореживать отрисовку (>250 тыс. пикс.)\nотсечение остаётся полным",
                        variable=self.lod).pack(anchor="w")
        ttk.Label(p, text="Окно можно перетащить мышью\n(автодвижение при этом приостанавливается).",
                  foreground="#666").pack(anchor="w", pady=4)

        self.info = tk.Text(p, height=18, font=("Consolas", 9), state="disabled", bg="#f7f7f7",
                            relief="flat", wrap="none")
        self.info.pack(fill=tk.BOTH, expand=True, pady=(6, 0))

        self.canvas = tk.Canvas(self.top, bg="white", highlightthickness=0)
        self.canvas.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)
        self.img_id = self.canvas.create_image(0, 0, anchor="nw")
        self.canvas.bind("<Configure>", lambda e: self.OnResize(e.width, e.height))
        self.canvas.bind("<ButtonPress-1>", self.OnDown)
        self.canvas.bind("<B1-Motion>", self.OnMove)
        self.canvas.bind("<ButtonRelease-1>", lambda e: setattr(self, "drag", False))

    def Close(self):
        self.running = False
        self.top.destroy()

    # ---------------------------------------------------------------- данные
    def Generate(self):
        try:
            n = int(self.n.get())
        except (ValueError, tk.TclError):
            n = 500000
        self.top.config(cursor="watch")
        self.top.update_idletasks()
        self.data = Generate(self.kind.get(), max(1, n), SIZE, seed=1)
        self.RebuildTree()
        self.top.config(cursor="")
        if self.frames == [] and not hasattr(self, "_loop"):
            self._loop = True
            self.Frame()

    def RebuildTree(self):
        if self.data is None:
            return
        if self.tree is not None and self.tree.dpos.size:
            self.tree = self.tree.Rebuild(int(self.depth.get()))
            self.data = (self.tree.x1, self.tree.y1, self.tree.x2, self.tree.y2)
        else:
            self.tree = Quadtree(*self.data, int(self.depth.get()))
        self.RenderBackground()

    def OnResize(self, w, h):
        w, h = max(w, 100), max(h, 100)
        self.tf = Transform(0, 0, SIZE, SIZE, w, h)
        self.RenderBackground()

    def RenderBackground(self):
        if self.tf is None:
            return
        tf = self.tf
        self.bg = np.empty((tf.h, tf.w, 3), dtype=np.uint8)
        self.bg[:] = BG
        if self.data is not None and self.show_bg.get():
            x1, y1, x2, y2 = self.data
            idx = Rasterize(tf.X(x1), tf.Y(y1), tf.X(x2), tf.Y(y2), tf.w, tf.h)
            Paint(self.bg, idx, ORIG)

    # ---------------------------------------------------------------- мышь
    def OnWinSize(self, _):
        s = float(self.win_size.get())
        cx, cy = (self.rect.xmin + self.rect.xmax) / 2, (self.rect.ymin + self.rect.ymax) / 2
        self.rect = Rect(cx - s / 2, cy - s / 2, cx + s / 2, cy + s / 2)

    def OnDown(self, e):
        self.drag = True
        self.OnMove(e)

    def OnMove(self, e):
        if self.tf is None:
            return
        s = float(self.win_size.get())
        cx, cy = self.tf.InvX(e.x), self.tf.InvY(e.y)
        self.rect = Rect(cx - s / 2, cy - s / 2, cx + s / 2, cy + s / 2)

    # ---------------------------------------------------------------- кадр
    def Query(self, mode: str):
        r = self.rect
        if mode == MODES[0]:
            a, b, c, d, _, st = self.tree.Query(r)
            return a, b, c, d, st
        x1, y1, x2, y2 = self.data
        a, b, c, d, _, st = ClipAll(x1, y1, x2, y2, r, prefilter=(mode == MODES[1]))
        st = dict(st)
        st.update(visited_nodes=0, n_full=st.get("accepted", 0), n_candidates=st.get("rest", 0),
                  visible=a.shape[0])
        return a, b, c, d, st

    def Frame(self):
        if not self.running:
            return
        t_start = time.perf_counter()
        if self.tree is not None and self.tf is not None:
            if self.animate.get() and not self.drag:
                self.phase += 0.012
                s = float(self.win_size.get())
                m = SIZE / 2 - s / 2 - 5
                cx = SIZE / 2 + m * np.sin(self.phase * 1.0) * 0.95
                cy = SIZE / 2 + m * np.sin(self.phase * 1.37 + 1.0) * 0.95
                self.rect = Rect(cx - s / 2, cy - s / 2, cx + s / 2, cy + s / 2)

            k = int(self.dynamic.get())
            t_upd = 0.0
            if k and self.mode.get() == MODES[0]:
                t0 = time.perf_counter()
                pos = self.rng.choice(self.tree.n, min(k, self.tree.n), replace=False)
                self.tree.Update(pos, RandomCoords(pos.size, self.rng, SIZE))
                if self.tree.dpos.size > max(20000, self.tree.n // 25):
                    self.tree = self.tree.Rebuild()
                    self.rebuilds += 1
                t_upd = (time.perf_counter() - t0) * 1000

            t0 = time.perf_counter()
            a, b, c, d, st = self.Query(self.mode.get())
            t_q = (time.perf_counter() - t0) * 1000

            t0 = time.perf_counter()
            tf = self.tf
            buf = self.bg.copy() if not k else self._FreshBg()
            Paint(buf, Rasterize(tf.X(a), tf.Y(b), tf.X(c), tf.Y(d), tf.w, tf.h,
                                 250_000 if self.lod.get() else 6_000_000), RES)
            x0, y0, x1, y1 = (int(round(tf.X(self.rect.xmin))), int(round(tf.Y(self.rect.ymax))),
                              int(round(tf.X(self.rect.xmax))), int(round(tf.Y(self.rect.ymin))))
            for (xa, ya, xb, yb) in ((x0, y0, x1, y0), (x0, y1, x1, y1), (x0, y0, x0, y1), (x1, y0, x1, y1)):
                xa, xb = max(0, min(xa, xb)), min(tf.w - 1, max(xa, xb))
                ya, yb = max(0, min(ya, yb)), min(tf.h - 1, max(ya, yb))
                buf[ya:yb + 1, xa:xb + 1] = WIN
            t_r = (time.perf_counter() - t0) * 1000

            t0 = time.perf_counter()
            img = Image.fromarray(buf)
            if self.photo is None or self.photo.width() != tf.w or self.photo.height() != tf.h:
                self.photo = ImageTk.PhotoImage(img)
                self.canvas.itemconfig(self.img_id, image=self.photo)
            else:
                self.photo.paste(img)
            self.top.update_idletasks()
            t_show = (time.perf_counter() - t0) * 1000

            now = time.perf_counter()
            self.frames.append(now)
            self.frames = [t for t in self.frames if now - t < 1.0]
            fps = len(self.frames)
            self.ShowInfo(fps, t_q, t_r, t_show, t_upd, st)
        self.top.after(1, self.Frame)

    def _FreshBg(self):
        buf = np.empty((self.tf.h, self.tf.w, 3), dtype=np.uint8)
        buf[:] = BG
        return buf

    def ShowInfo(self, fps, t_q, t_r, t_show, t_upd, st):
        n = self.tree.n
        lines = [f"FPS: {fps}",
                 f"Кадр: {t_q + t_r + t_show + t_upd:.1f} мс",
                 f"  запрос/отсечение: {t_q:.2f} мс",
                 f"  растеризация:     {t_r:.2f} мс",
                 f"  вывод на экран:   {t_show:.2f} мс"]
        if t_upd:
            lines.append(f"  обновление:       {t_upd:.2f} мс")
        lines += ["", f"Отрезков: {n:,}".replace(",", " "),
                  f"Видимых:  {st.get('visible', 0):,}".replace(",", " "),
                  f"Принято целыми узлами: {st.get('n_full', 0):,}".replace(",", " "),
                  f"Проверено отрезков:    {st.get('n_candidates', 0):,}".replace(",", " "),
                  f"Узлов обойдено: {st.get('visited_nodes', 0)}",
                  f"Глубина: {self.tree.D}   построение: {self.tree.build_ms:.0f} мс"]
        if self.tree.dpos.size:
            lines.append(f"В буфере обновлений: {self.tree.dpos.size}   перестроек: {self.rebuilds}")
        text = "\n".join(lines)
        if text != self.stat_cache:
            self.stat_cache = text
            self.info.config(state="normal")
            self.info.delete("1.0", tk.END)
            self.info.insert("1.0", text)
            self.info.config(state="disabled")
