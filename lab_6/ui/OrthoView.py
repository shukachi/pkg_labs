import math
import tkinter as tk

from core import Camera, Mat4, Vec3
from render import Culling, Wireframe

TITLES = {"xy": "Спереди (Oxy)", "xz": "Сверху (Oxz)", "yz": "Сбоку (Oyz)"}
LABELS = {"xy": ("X", "Y"), "xz": ("X", "Z"), "yz": ("Y", "Z")}
TO_VIEWER = {"xy": (0.0, 0.0, 1.0), "xz": (0.0, -1.0, 0.0), "yz": (1.0, 0.0, 0.0)}


def NiceStep(span, target=6):
    raw = span / target
    p = 10 ** math.floor(math.log10(raw))
    for m in (1, 2, 5, 10):
        if raw <= m * p:
            return m * p
    return 10 * p


class OrthoView(tk.Canvas):
    def __init__(self, master, scene, plane, **kw):
        super().__init__(master, bg="#ffffff", highlightthickness=1, highlightbackground="#bbbbbb", **kw)
        self.scene = scene
        self.plane = plane
        self.P = Camera.PlaneMatrix(plane)
        self.bind("<Configure>", lambda e: self.Redraw())
        scene.Subscribe(lambda fast=False: None if fast else self.Redraw())

    def Project(self, p):
        q = Mat4.MulVec4(self.P, (p[0], p[1], p[2], 1.0))
        return q[0], q[1]

    def Redraw(self):
        w, h = max(self.winfo_width(), 50), max(self.winfo_height(), 50)
        self.delete("all")
        sc = self.scene
        worlds = [it.World() for it in sc.items]
        projs = [[self.Project(p) for p in w_] for w_ in worlds]
        pts = [p for pr in projs for p in pr]
        extra = [self.Project((0, 0, 0)), self.Project(sc.axis_p1), self.Project(sc.axis_p2)] if sc.show_axis \
            else [self.Project((0, 0, 0))]
        allp = pts + extra
        minx, maxx = min(p[0] for p in allp), max(p[0] for p in allp)
        miny, maxy = min(p[1] for p in allp), max(p[1] for p in allp)
        pad = 34
        sx = max(w - 2 * pad, 10) / max(maxx - minx, 1e-6)
        sy = max(h - 2 * pad - 14, 10) / max(maxy - miny, 1e-6)
        s = max(min(sx, sy), 1e-6)
        cx, cy = (minx + maxx) / 2, (miny + maxy) / 2
        ox, oy = w / 2 - cx * s, h / 2 + 7 + cy * s

        def scr(p):
            return ox + p[0] * s, oy - p[1] * s

        self._Grid(w, h, ox, oy, s)
        self._Axes(w, h, ox, oy, s)
        for it, world, pr in zip(sc.items, worlds, projs):
            tris = it.mesh.Triangles
            res = Culling.Analyze(world, tris, Mat4.Det3(it.M), ("dir", TO_VIEWER[self.plane]))
            front_edges = Wireframe.VisibleEdges(tris, [r[2] for r in res])
            dark = "#1f3b73" if it.name == "Шестерёнка" else "#a4501a"
            light = "#c9d3e6" if it.name == "Шестерёнка" else "#e8d3c4"
            for (a, b) in it.mesh.Edges:
                fa, fb = scr(pr[a]), scr(pr[b])
                self.create_line(*fa, *fb, fill=dark if (a, b) in front_edges else light, width=1)
        if sc.show_axis:
            p, q = scr(self.Project(sc.axis_p1)), scr(self.Project(sc.axis_p2))
            for d0, d1 in Wireframe.Dashes(p, q, 8, 5):
                self.create_line(*d0, *d1, fill="#d62728", width=2)
            self.create_oval(p[0] - 3, p[1] - 3, p[0] + 3, p[1] + 3, fill="#d62728", outline="")
            self.create_oval(q[0] - 3, q[1] - 3, q[0] + 3, q[1] + 3, fill="#d62728", outline="")
        self.create_text(8, 6, anchor="nw", text=TITLES[self.plane], font=("Segoe UI", 10, "bold"), fill="#333")

    def _Grid(self, w, h, ox, oy, s):
        step = NiceStep(max(w, h) / s)
        x0, x1 = (0 - ox) / s, (w - ox) / s
        y1, y0 = (oy - 0) / s, (oy - h) / s
        k = math.ceil(x0 / step)
        while k * step <= x1:
            x = ox + k * step * s
            self.create_line(x, 0, x, h, fill="#ececec")
            k += 1
        k = math.ceil(y0 / step)
        while k * step <= y1:
            y = oy - k * step * s
            self.create_line(0, y, w, y, fill="#ececec")
            k += 1
        self.create_text(w - 6, h - 4, anchor="se", text=f"шаг сетки: {step:g}", fill="#777", font=("Segoe UI", 8))
        self._step = step

    def _Axes(self, w, h, ox, oy, s):
        lu, lv = LABELS[self.plane]
        self.create_line(0, oy, w, oy, fill="#c0392b", width=1.5, arrow=tk.LAST)
        self.create_line(ox, h, ox, 0, fill="#1e8449", width=1.5, arrow=tk.LAST)
        self.create_text(w - 10, oy - 10, text=lu, fill="#c0392b", font=("Segoe UI", 10, "bold"))
        self.create_text(ox + 10, 10, text=lv, fill="#1e8449", font=("Segoe UI", 10, "bold"))
        step = getattr(self, "_step", 10)
        k = math.ceil((0 - ox) / s / step)
        while ox + k * step * s <= w:
            if k != 0:
                x = ox + k * step * s
                self.create_line(x, oy - 3, x, oy + 3, fill="#c0392b")
                self.create_text(x, oy + 12, text=f"{k * step:g}", fill="#555", font=("Segoe UI", 7))
            k += 1
        k = math.ceil((oy - h) / s / step)
        while oy - k * step * s >= 0:
            if k != 0:
                y = oy - k * step * s
                self.create_line(ox - 3, y, ox + 3, y, fill="#1e8449")
                self.create_text(ox - 6, y, anchor="e", text=f"{k * step:g}", fill="#555", font=("Segoe UI", 7))
            k += 1
