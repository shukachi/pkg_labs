import math
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog

from PIL import ImageTk

from core import FileIO
from core.Geometry import Rect
from ui.BigDataWindow import BigDataWindow
from ui.CanvasView import View
from ui.Renderer import FillRings
from ui.Scene import ALGORITHMS, EXAMPLES, Scene

C = {
    "bg": "#ffffff", "grid": "#ececec", "axis": "#333333", "text": "#555555",
    "window": "#d62728",        # отсекающее окно — красный
    "orig": "#1f77b4",          # исходные отрезки/многоугольники — синий
    "result": "#2ca02c",        # видимые части — зелёный
    "hole": "#ff7f0e",
}
HIT = 8                         # радиус захвата мышью, px
MAX_DRAWN = 20000


class ClippingApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        root.title("Лабораторная 5 — Алгоритмы отсечения")
        root.geometry("1400x860")

        self.scene = Scene()
        self.view = View()
        self.result = None
        self.drag = None
        self.photo = None
        self.pending = []                      # вершины создаваемого кольца / первая точка отрезка
        self.redraw_job = None

        self.algo = tk.IntVar(value=0)
        self.use_poly = tk.BooleanVar(value=False)
        self.mode = tk.StringVar(value="move")
        self.show_orig = tk.BooleanVar(value=True)
        self.show_result = tk.BooleanVar(value=True)
        self.show_points = tk.BooleanVar(value=False)

        self.BuildMenu()
        self.BuildPanel()
        self.BuildCanvas()
        self.LoadExample("Отрезки: общий пример")

    # ------------------------------------------------------------------ UI
    def BuildMenu(self):
        mb = tk.Menu(self.root)
        self.root.config(menu=mb)
        fm = tk.Menu(mb, tearoff=0)
        fm.add_command(label="Открыть файл...", command=self.OpenFile)
        fm.add_command(label="Сохранить...", command=self.SaveFile)
        fm.add_separator()
        fm.add_command(label="Выход", command=self.root.destroy)
        mb.add_cascade(label="Файл", menu=fm)
        hm = tk.Menu(mb, tearoff=0)
        hm.add_command(label="Управление", command=self.ShowHelp)
        mb.add_cascade(label="Справка", menu=hm)

    def BuildPanel(self):
        p = ttk.Frame(self.root, padding=8, width=330)
        p.pack(side=tk.LEFT, fill=tk.Y)
        p.pack_propagate(False)

        ttk.Label(p, text="Пример").pack(anchor="w")
        self.example_cb = ttk.Combobox(p, state="readonly", values=list(EXAMPLES))
        self.example_cb.pack(fill=tk.X, pady=(0, 6))
        self.example_cb.bind("<<ComboboxSelected>>", lambda e: self.LoadExample(self.example_cb.get()))

        ttk.Label(p, text="Алгоритм").pack(anchor="w")
        for i, (name, _) in enumerate(ALGORITHMS):
            ttk.Radiobutton(p, text=name, variable=self.algo, value=i,
                            command=self.Recompute).pack(anchor="w")
        ttk.Checkbutton(p, text="Отсекатель — выпуклый многоугольник\n(для Сазерленда–Ходжмана и Уайлера–Атертона)",
                        variable=self.use_poly, command=self.Recompute).pack(anchor="w", pady=(4, 6))

        ttk.Separator(p).pack(fill=tk.X, pady=4)
        ttk.Label(p, text="Режим мыши").pack(anchor="w")
        for text, val in (("Перемещение / изменение", "move"), ("Добавить отрезок", "seg"),
                          ("Добавить кольцо (ПКМ/двойной клик — завершить)", "ring")):
            ttk.Radiobutton(p, text=text, variable=self.mode, value=val,
                            command=self.ResetPending).pack(anchor="w")

        ttk.Separator(p).pack(fill=tk.X, pady=4)
        for text, var in (("Исходные фигуры", self.show_orig), ("Результат отсечения", self.show_result),
                          ("Концы отрезков / вершины", self.show_points)):
            ttk.Checkbutton(p, text=text, variable=var, command=self.Redraw).pack(anchor="w")

        row = ttk.Frame(p)
        row.pack(fill=tk.X, pady=6)
        ttk.Button(row, text="Открыть", command=self.OpenFile).pack(side=tk.LEFT, expand=True, fill=tk.X)
        ttk.Button(row, text="Сохранить", command=self.SaveFile).pack(side=tk.LEFT, expand=True, fill=tk.X)
        row = ttk.Frame(p)
        row.pack(fill=tk.X)
        ttk.Button(row, text="Случайные N", command=self.RandomN).pack(side=tk.LEFT, expand=True, fill=tk.X)
        ttk.Button(row, text="Вписать", command=self.FitView).pack(side=tk.LEFT, expand=True, fill=tk.X)
        ttk.Button(row, text="Очистить", command=self.ClearAll).pack(side=tk.LEFT, expand=True, fill=tk.X)

        ttk.Button(p, text="Большие данные (500 000+ отрезков)...",
                   command=lambda: BigDataWindow(self.root)).pack(fill=tk.X, pady=(6, 0))

        ttk.Separator(p).pack(fill=tk.X, pady=6)
        ttk.Label(p, text="Окно и статистика").pack(anchor="w")
        self.stats = tk.Text(p, height=16, width=40, font=("Consolas", 9), state="disabled",
                             bg="#f7f7f7", relief="flat", wrap="word")
        self.stats.pack(fill=tk.BOTH, expand=True)

    def BuildCanvas(self):
        self.canvas = tk.Canvas(self.root, bg=C["bg"], highlightthickness=0, cursor="arrow")
        self.canvas.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)
        cv = self.canvas
        cv.bind("<Configure>", self.OnResize)
        cv.bind("<ButtonPress-1>", self.OnDown)
        cv.bind("<B1-Motion>", self.OnMove)
        cv.bind("<ButtonRelease-1>", self.OnUp)
        cv.bind("<Double-Button-1>", self.OnDouble)
        cv.bind("<Motion>", self.OnHover)
        cv.bind("<MouseWheel>", self.OnWheel)
        for b in (2, 3):
            cv.bind(f"<ButtonPress-{b}>", self.OnPanStart if b == 2 else self.OnRightDown)
            cv.bind(f"<B{b}-Motion>", self.OnPanMove)
        cv.bind("<Escape>", lambda e: self.ResetPending())
        self.root.bind("<Escape>", lambda e: self.ResetPending())

    # ------------------------------------------------------------------ данные / вычисление
    def LoadExample(self, name: str):
        kind, data, rect, algo = EXAMPLES[name]
        self.example_cb.set(name)
        self.scene.rect = rect
        if kind == "seg":
            self.scene.SetSegments(data)
        else:
            self.scene.SetRings(data)
        self.algo.set(algo)
        self.ResetPending()
        self.FitView(recompute=False)
        self.Recompute()

    def Recompute(self):
        kind = ALGORITHMS[self.algo.get()][1]
        self.result = self.scene.Compute(self.algo.get(), self.use_poly.get())
        self.UpdateStats()
        self.Redraw()

    def UsesPolyClip(self) -> bool:
        kind = ALGORITHMS[self.algo.get()][1]
        return kind == "seg_poly" or (kind == "poly" and self.use_poly.get())

    def FitView(self, recompute=True):
        xmin, ymin, xmax, ymax = self.scene.Bounds()
        if self.UsesPolyClip():
            for p in self.scene.clip_poly:
                xmin, xmax = min(xmin, p[0]), max(xmax, p[0])
                ymin, ymax = min(ymin, p[1]), max(ymax, p[1])
        pad = max(xmax - xmin, ymax - ymin, 1.0) * 0.02
        self.view.Resize(self.canvas.winfo_width(), self.canvas.winfo_height())
        self.view.Fit(xmin - pad, ymin - pad, xmax + pad, ymax + pad)
        if recompute:
            self.Redraw()

    def UpdateStats(self):
        r, sc = self.result, self.scene
        lines = []
        if self.UsesPolyClip():
            lines.append("Отсекатель: выпуклый многоугольник")
            lines.append(f"  вершин: {len(sc.clip_poly)}")
        else:
            lines.append(f"Окно: ({sc.rect.xmin:.4g}; {sc.rect.ymin:.4g}) – ({sc.rect.xmax:.4g}; {sc.rect.ymax:.4g})")
            lines.append(f"  {sc.rect.Width:.4g} × {sc.rect.Height:.4g}")
        lines.append("")
        if r.error:
            lines.append("ОШИБКА: " + r.error)
        elif sc.segments:
            lines.append(f"Отрезков: {len(sc.segments)}")
            lines.append(f"Видимых (хотя бы частично): {len(r.segs)}")
            lines.append(f"Скрытых полностью: {len(sc.segments) - len(r.segs)}")
        if sc.rings and not r.error:
            lines.append(f"Колец на входе: {len(sc.rings)}")
            lines.append(f"Колец в результате: {len(r.rings)}")
            if "intersections" in r.info:
                lines.append(f"Пересечений: {r.info['intersections']}, узлов: {r.info['nodes']}")
        lines.append(f"Время: {r.ms:.2f} мс")
        if "ops_n" in r.info:
            n = r.info["ops_n"]
            lines += ["", f"Умножения/деления на отрезок (n={n}):",
                      f"  Сазерленд–Коэн: {r.info['sc_mul'] / n:.2f} / {r.info['sc_div'] / n:.2f}"
                      f"  (сумма {(r.info['sc_mul'] + r.info['sc_div']) / n:.2f})",
                      f"  Лианг–Барски:   {r.info['lb_mul'] / n:.2f} / {r.info['lb_div'] / n:.2f}"
                      f"  (сумма {(r.info['lb_mul'] + r.info['lb_div']) / n:.2f})"]
        self.stats.config(state="normal")
        self.stats.delete("1.0", tk.END)
        self.stats.insert("1.0", "\n".join(lines))
        self.stats.config(state="disabled")

    # ------------------------------------------------------------------ отрисовка
    def OnResize(self, e):
        self.view.Resize(e.width, e.height)
        self.Redraw()

    def Redraw(self):
        cv, v = self.canvas, self.view
        cv.delete("all")
        v.DrawGrid(cv, C)
        sc, res = self.scene, self.result
        w, h = v.w, v.h
        many = len(sc.segments) > MAX_DRAWN

        # --- многоугольники: заливка с дырами через Pillow ---
        if sc.rings and self.show_orig.get():
            self.PaintLayer(FillRings(sc.rings, v, C["orig"], 55, (w, h)))
            for ring in sc.rings:
                pts = [c for p in ring for c in v.W2S(p[0], p[1])]
                if len(ring) >= 2:
                    cv.create_polygon(pts, outline=C["orig"], fill="", width=2, dash=(5, 3))
        if res and res.rings and self.show_result.get():
            self.PaintLayer(FillRings(res.rings, v, C["result"], 130, (w, h)), keep=True)
            for ring in res.rings:
                pts = [c for p in ring for c in v.W2S(p[0], p[1])]
                cv.create_polygon(pts, outline=C["result"], fill="", width=2)

        # --- отрезки ---
        if self.show_orig.get() and not many:
            for s in sc.segments:
                x1, y1 = v.W2S(s[0], s[1])
                x2, y2 = v.W2S(s[2], s[3])
                cv.create_line(x1, y1, x2, y2, fill=C["orig"], width=1, dash=(4, 3))
        if res and self.show_result.get() and not many:
            for _, s in res.segs:
                x1, y1 = v.W2S(s[0], s[1])
                x2, y2 = v.W2S(s[2], s[3])
                if abs(x1 - x2) < 1.0 and abs(y1 - y2) < 1.0:       # точка — рисуем маркером
                    cv.create_oval(x1 - 4, y1 - 4, x2 + 4, y2 + 4, fill=C["result"], outline="")
                else:
                    cv.create_line(x1, y1, x2, y2, fill=C["result"], width=3, capstyle="round")
        if many:
            cv.create_text(10, 10, anchor="nw", fill=C["text"], text=f"{len(sc.segments)} отрезков: "
                           "для них используйте окно «Большие данные»")

        # --- отсекатель ---
        if self.UsesPolyClip():
            pts = [c for p in sc.clip_poly for c in v.W2S(p[0], p[1])]
            cv.create_polygon(pts, outline=C["window"], fill="", width=3)
            for p in sc.clip_poly:
                x, y = v.W2S(p[0], p[1])
                cv.create_rectangle(x - 4, y - 4, x + 4, y + 4, fill=C["window"], outline="white")
        else:
            r = sc.rect
            x1, y1 = v.W2S(r.xmin, r.ymax)
            x2, y2 = v.W2S(r.xmax, r.ymin)
            cv.create_rectangle(x1, y1, x2, y2, outline=C["window"], width=3)
            for x, y in ((x1, y1), (x2, y1), (x2, y2), (x1, y2)):
                cv.create_rectangle(x - 4, y - 4, x + 4, y + 4, fill=C["window"], outline="white")

        # --- точки ---
        if self.show_points.get() and not many:
            for s in sc.segments:
                for (x, y) in ((s[0], s[1]), (s[2], s[3])):
                    px, py = v.W2S(x, y)
                    cv.create_oval(px - 3, py - 3, px + 3, py + 3, fill=C["orig"], outline="")
            for ring in sc.rings:
                for x, y in ring:
                    px, py = v.W2S(x, y)
                    cv.create_oval(px - 3, py - 3, px + 3, py + 3, fill=C["orig"], outline="")
        if res and res.error:
            cv.create_text(w / 2, 20, text=res.error, fill=C["window"], font=("Segoe UI", 11, "bold"))

        # --- создаваемая фигура ---
        if self.pending:
            pts = [v.W2S(*p) for p in self.pending]
            for (x, y) in pts:
                cv.create_oval(x - 4, y - 4, x + 4, y + 4, fill=C["hole"], outline="")
            if len(pts) > 1:
                cv.create_line([c for pt in pts for c in pt], fill=C["hole"], width=2)
        x = w - 8
        for label, col in (("видимые части", C["result"]), ("исходные", C["orig"]), ("окно", C["window"])):
            t = cv.create_text(x, 12, anchor="e", fill=C["text"], font=("Segoe UI", 9), text=label)
            x0 = cv.bbox(t)[0]
            cv.create_rectangle(x0 - 16, 7, x0 - 4, 17, fill=col, outline="")
            x = x0 - 28

    def PaintLayer(self, img, keep=False):
        photo = ImageTk.PhotoImage(img)
        if not hasattr(self, "_photos") or not keep:
            self._photos = []
        self._photos.append(photo)
        self.canvas.create_image(0, 0, anchor="nw", image=photo)

    # ------------------------------------------------------------------ мышь
    def HitTest(self, sx, sy):
        """Что под курсором: ('win', i) | ('wpoly', i) | ('segpt', i, k) | ('ringpt', i, j) | ('seg', i) | ..."""
        v, sc = self.view, self.scene
        if self.UsesPolyClip():
            for i, p in enumerate(sc.clip_poly):
                x, y = v.W2S(*p)
                if abs(x - sx) <= HIT and abs(y - sy) <= HIT:
                    return ("wpoly", i)
        else:
            r = sc.rect
            x1, y1 = v.W2S(r.xmin, r.ymax)
            x2, y2 = v.W2S(r.xmax, r.ymin)
            for name, (x, y) in (("tl", (x1, y1)), ("tr", (x2, y1)), ("br", (x2, y2)), ("bl", (x1, y2))):
                if abs(x - sx) <= HIT and abs(y - sy) <= HIT:
                    return ("wcorner", name)
        for i, s in enumerate(sc.segments[:MAX_DRAWN]):
            for k in (0, 2):
                x, y = v.W2S(s[k], s[k + 1])
                if abs(x - sx) <= HIT and abs(y - sy) <= HIT:
                    return ("segpt", i, k)
        for i, ring in enumerate(sc.rings):
            for j, p in enumerate(ring):
                x, y = v.W2S(*p)
                if abs(x - sx) <= HIT and abs(y - sy) <= HIT:
                    return ("ringpt", i, j)
        if not self.UsesPolyClip():
            r = sc.rect
            x1, y1 = v.W2S(r.xmin, r.ymax)
            x2, y2 = v.W2S(r.xmax, r.ymin)
            on_v = y1 - HIT <= sy <= y2 + HIT
            on_h = x1 - HIT <= sx <= x2 + HIT
            if on_v and abs(sx - x1) <= HIT:
                return ("wedge", "l")
            if on_v and abs(sx - x2) <= HIT:
                return ("wedge", "r")
            if on_h and abs(sy - y1) <= HIT:
                return ("wedge", "t")
            if on_h and abs(sy - y2) <= HIT:
                return ("wedge", "b")
            if x1 < sx < x2 and y1 < sy < y2:
                return ("wbody",)
        else:
            from core.Polygon import PointInRing
            wx, wy = v.S2W(sx, sy)
            if PointInRing(wx, wy, [tuple(p) for p in sc.clip_poly]):
                return ("wpbody",)
        for i, s in enumerate(sc.segments[:MAX_DRAWN]):
            x1, y1 = v.W2S(s[0], s[1])
            x2, y2 = v.W2S(s[2], s[3])
            if self.DistToSeg(sx, sy, x1, y1, x2, y2) <= HIT:
                return ("seg", i)
        for i, ring in enumerate(sc.rings):
            pts = [v.W2S(*p) for p in ring]
            for j in range(len(pts)):
                a, b = pts[j], pts[(j + 1) % len(pts)]
                if self.DistToSeg(sx, sy, a[0], a[1], b[0], b[1]) <= HIT:
                    return ("ringedge", i)
        return None

    @staticmethod
    def DistToSeg(px, py, x1, y1, x2, y2):
        dx, dy = x2 - x1, y2 - y1
        l2 = dx * dx + dy * dy
        if l2 == 0:
            return math.hypot(px - x1, py - y1)
        t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / l2))
        return math.hypot(px - (x1 + t * dx), py - (y1 + t * dy))

    def OnDown(self, e):
        self.canvas.focus_set()
        wx, wy = self.view.S2W(e.x, e.y)
        mode = self.mode.get()
        if mode == "seg":
            if not self.pending:
                self.pending = [(wx, wy)]
            else:
                x1, y1 = self.pending[0]
                self.scene.segments.append([x1, y1, wx, wy])
                self.pending = []
                self.Recompute()
                return
            self.Redraw()
            return
        if mode == "ring":
            self.pending.append((wx, wy))
            self.Redraw()
            return
        hit = self.HitTest(e.x, e.y)
        self.drag = {"hit": hit, "last": (wx, wy), "moved": False, "sx": e.x, "sy": e.y}
        if hit is None:
            self.drag = {"hit": ("pan",), "last": (e.x, e.y), "moved": False}

    def OnMove(self, e):
        d = self.drag
        if not d:
            return
        hit = d["hit"]
        if hit[0] == "pan":
            self.view.Pan(e.x - d["last"][0], e.y - d["last"][1])
            d["last"] = (e.x, e.y)
            self.Redraw()
            return
        wx, wy = self.view.S2W(e.x, e.y)
        dx, dy = wx - d["last"][0], wy - d["last"][1]
        d["last"] = (wx, wy)
        sc = self.scene
        kind = hit[0]
        if kind == "segpt":
            s = sc.segments[hit[1]]
            s[hit[2]], s[hit[2] + 1] = wx, wy
        elif kind == "ringpt":
            sc.rings[hit[1]][hit[2]] = [wx, wy]
        elif kind == "seg":
            s = sc.segments[hit[1]]
            s[0] += dx; s[1] += dy; s[2] += dx; s[3] += dy
        elif kind == "ringedge":
            for p in sc.rings[hit[1]]:
                p[0] += dx; p[1] += dy
        elif kind == "wbody":
            r = sc.rect
            sc.rect = Rect(r.xmin + dx, r.ymin + dy, r.xmax + dx, r.ymax + dy)
        elif kind == "wpbody":
            for p in sc.clip_poly:
                p[0] += dx; p[1] += dy
        elif kind == "wpoly":
            sc.clip_poly[hit[1]] = [wx, wy]
        elif kind in ("wcorner", "wedge"):
            r = sc.rect
            x0, y0, x1, y1 = r.xmin, r.ymin, r.xmax, r.ymax
            name = hit[1]
            if name in ("tl", "bl", "l"):
                x0 = wx
            if name in ("tr", "br", "r"):
                x1 = wx
            if name in ("tl", "tr", "t"):
                y1 = wy
            if name in ("bl", "br", "b"):
                y0 = wy
            sc.rect = Rect(x0, y0, x1, y1)           # можно «перевернуть» — нормализуем при отпускании
        d["moved"] = True
        self.Recompute()

    def OnUp(self, e):
        d = self.drag
        self.drag = None
        if d and d["hit"][0] in ("wcorner", "wedge"):
            r = self.scene.rect
            self.scene.rect = Rect.Normalized(r.xmin, r.ymin, r.xmax, r.ymax)
            self.Recompute()

    def OnDouble(self, e):
        if self.mode.get() == "ring":
            self.FinishRing()

    def OnRightDown(self, e):
        if self.mode.get() == "ring" and self.pending:
            self.FinishRing()
        else:
            self.OnPanStart(e)

    def OnPanStart(self, e):
        self.drag = {"hit": ("pan",), "last": (e.x, e.y), "moved": False}

    def OnPanMove(self, e):
        self.OnMove(e)

    def OnHover(self, e):
        if self.mode.get() != "move" or self.drag:
            self.canvas.config(cursor="crosshair" if self.mode.get() != "move" else "arrow")
            return
        hit = self.HitTest(e.x, e.y)
        cur = "arrow"
        if hit:
            cur = {"wcorner": "sizing", "wedge": "sb_h_double_arrow" if hit[1] in ("l", "r") else "sb_v_double_arrow",
                   "wbody": "fleur", "wpbody": "fleur", "segpt": "hand2", "ringpt": "hand2", "wpoly": "hand2",
                   "seg": "fleur", "ringedge": "fleur"}.get(hit[0], "arrow")
        self.canvas.config(cursor=cur)

    def OnWheel(self, e):
        self.view.ZoomAt(e.x, e.y, 1.15 if e.delta > 0 else 1 / 1.15)
        self.Redraw()

    def FinishRing(self):
        if len(self.pending) >= 3:
            self.scene.rings.append([list(p) for p in self.pending])
            self.pending = []
            self.Recompute()
        else:
            self.pending = []
            self.Redraw()

    def ResetPending(self):
        self.pending = []
        self.Redraw()

    # ------------------------------------------------------------------ команды
    def RandomN(self):
        n = simpledialog.askinteger("Случайные отрезки", f"Сколько отрезков (1…{MAX_DRAWN})?",
                                    initialvalue=200, minvalue=1, maxvalue=MAX_DRAWN, parent=self.root)
        if n:
            self.scene.RandomSegments(n)
            self.algo.set(min(self.algo.get(), 3) if self.algo.get() < 4 else 0)
            self.FitView(recompute=False)
            self.Recompute()

    def ClearAll(self):
        self.scene.Clear()
        self.ResetPending()
        self.Recompute()

    def OpenFile(self):
        path = filedialog.askopenfilename(filetypes=[("Текстовые файлы", "*.txt"), ("Все файлы", "*.*")])
        if not path:
            return
        try:
            kind, data, rect = FileIO.LoadAny(path)
        except (ValueError, OSError) as e:
            messagebox.showerror("Ошибка чтения файла", str(e))
            return
        self.scene.rect = rect
        if kind == "segments":
            self.scene.SetSegments(data)
            if ALGORITHMS[self.algo.get()][1] == "poly":
                self.algo.set(0)
        else:
            self.scene.SetRings(data)
            self.algo.set(5)
        self.FitView(recompute=False)
        self.Recompute()

    def SaveFile(self):
        path = filedialog.asksaveasfilename(defaultextension=".txt", filetypes=[("Текстовые файлы", "*.txt")])
        if not path:
            return
        try:
            if self.scene.rings:
                text = FileIO.FormatPolygons(self.scene.rings, self.scene.rect)
            else:
                text = FileIO.FormatText(self.scene.segments, self.scene.rect)
            with open(path, "w", encoding="utf-8") as f:
                f.write(text)
        except OSError as e:
            messagebox.showerror("Ошибка записи", str(e))

    def ShowHelp(self):
        messagebox.showinfo("Управление", (
            "Левая кнопка: перетаскивание окна (тело — перенос, углы/стороны — размер),\n"
            "концов отрезков, вершин многоугольников и самих фигур.\n"
            "Колесо — масштаб вокруг курсора. Правая/средняя кнопка — панорама.\n"
            "Режимы «Добавить отрезок» (два клика) и «Добавить кольцо»\n"
            "(клики по вершинам, ПКМ или двойной клик — завершить).\n"
            "Несколько колец = внешний контур + дыры (правило чётности)."))


def main():
    root = tk.Tk()
    ClippingApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
