import tkinter as tk
from tkinter import ttk, messagebox


def _Num(var, name, lo=None, hi=None):
    try:
        v = float(str(var.get()).replace(",", "."))
    except ValueError:
        raise ValueError(f"поле «{name}»: введите число")
    if v != v or v in (float("inf"), float("-inf")):
        raise ValueError(f"поле «{name}»: недопустимое значение")
    if lo is not None and v < lo or hi is not None and v > hi:
        raise ValueError(f"поле «{name}»: допустимо от {lo} до {hi}")
    return v


class ControlPanel(ttk.Frame):
    def __init__(self, master, scene):
        super().__init__(master)
        self.scene = scene
        sel = ttk.LabelFrame(self, text="Активный объект (к нему применяются преобразования)")
        sel.pack(fill="x", pady=(0, 4))
        self.obj = tk.IntVar(value=scene.active_index)
        for i, it in enumerate(scene.items):
            ttk.Radiobutton(sel, text=it.name, value=i, variable=self.obj,
                            command=lambda: self.scene.SelectObject(self.obj.get())).pack(side="left", padx=8, pady=2)
        nb = ttk.Notebook(self)
        nb.pack(fill="x")
        self._PartTab(nb)
        self._TransformTab(nb)
        self._ViewTab(nb)

    def _Row(self, parent, label, vars_, width=7, r=0):
        ttk.Label(parent, text=label).grid(row=r, column=0, sticky="w", padx=2, pady=2)
        for i, v in enumerate(vars_):
            ttk.Entry(parent, textvariable=v, width=width).grid(row=r, column=i + 1, padx=2, pady=2)

    def _Safe(self, fn):
        def run():
            try:
                fn()
            except ValueError as e:
                messagebox.showerror("Ошибка ввода", str(e))
        return run

    def _PartTab(self, nb):
        f = ttk.Frame(nb, padding=6)
        nb.add(f, text="Деталь")
        self.seed = tk.StringVar(value="1")
        self.layers = tk.StringVar(value="1")
        self._Row(f, "Seed (целое)", [self.seed], 14, 0)
        self._Row(f, "Слоёв по Z", [self.layers], 14, 1)
        ttk.Button(f, text="Сгенерировать", command=self._Safe(self._Generate)).grid(
            row=2, column=0, columnspan=2, sticky="we", pady=4)
        ttk.Button(f, text="Случайный Seed", command=self._RandomSeed).grid(
            row=2, column=2, columnspan=2, sticky="we", pady=4, padx=2)
        ttk.Label(f, text="1 слой — как в ТЗ (одна закрутка);\nбольше — винтовая поверхность.",
                  foreground="#555").grid(row=3, column=0, columnspan=4, sticky="w")

    def _Generate(self):
        try:
            seed = int(str(self.seed.get()).strip())
        except ValueError:
            raise ValueError("Seed должен быть целым числом")
        layers = int(_Num(self.layers, "слоёв", 1, 60))
        self.scene.Generate(seed, layers)

    def _RandomSeed(self):
        import random
        self.seed.set(str(random.randrange(0, 10 ** 6)))
        self._Safe(self._Generate)()

    def _TransformTab(self, nb):
        f = ttk.Frame(nb, padding=6)
        nb.add(f, text="Преобразования")
        self.t = [tk.StringVar(value=v) for v in ("20", "0", "0")]
        self.s = [tk.StringVar(value=v) for v in ("1", "1", "1")]
        self.ang = tk.StringVar(value="30")
        self.p1 = [tk.StringVar(value=v) for v in ("60", "0", "0")]
        self.p2 = [tk.StringVar(value=v) for v in ("60", "0", "80")]
        self.theta = tk.StringVar(value="45")

        self._Row(f, "Перенос Δx Δy Δz", self.t, 6, 0)
        ttk.Button(f, text="Применить", command=self._Safe(self._DoTranslate)).grid(row=0, column=4, padx=2)
        self._Row(f, "Масштаб Sx Sy Sz", self.s, 6, 1)
        ttk.Button(f, text="Применить", command=self._Safe(self._DoScale)).grid(row=1, column=4, padx=2)
        ttk.Label(f, text="(отрицательные — зеркало)", foreground="#555").grid(row=2, column=0, columnspan=4, sticky="w")

        self._Row(f, "Угол, °", [self.ang], 6, 3)
        for i, ax in enumerate("xyz"):
            ttk.Button(f, text=f"Ox"[:1] + ax, width=4, command=self._Safe(lambda a=ax: self._DoRot(a))).grid(
                row=3, column=2 + i if i else 2, padx=1)
        ttk.Separator(f).grid(row=4, column=0, columnspan=5, sticky="we", pady=6)

        ttk.Label(f, text="Ось вращения P1P2", font=("Segoe UI", 9, "bold")).grid(row=5, column=0, columnspan=4, sticky="w")
        self._Row(f, "P1 (x, y, z)", self.p1, 6, 6)
        self._Row(f, "P2 (x, y, z)", self.p2, 6, 7)
        ttk.Button(f, text="Задать ось", command=self._Safe(self._SetAxis)).grid(row=6, column=4, rowspan=2, padx=2)
        self._Row(f, "Угол θ, °", [self.theta], 6, 8)
        ttk.Button(f, text="Повернуть вокруг P1P2", command=self._Safe(self._DoAround)).grid(
            row=8, column=2, columnspan=3, sticky="we", padx=2)
        self.show_axis = tk.BooleanVar(value=True)
        ttk.Checkbutton(f, text="Показывать ось", variable=self.show_axis, command=self._ToggleAxis).grid(
            row=9, column=0, columnspan=3, sticky="w")

        ttk.Separator(f).grid(row=10, column=0, columnspan=5, sticky="we", pady=6)
        ttk.Button(f, text="Сброс преобразований (активного)", command=self.scene.Reset).grid(row=11, column=0, columnspan=3, sticky="we")
        ttk.Button(f, text="Проверить некоммутативность", command=self._Noncomm).grid(
            row=11, column=3, columnspan=2, sticky="we", padx=2)

    def _DoTranslate(self):
        self.scene.Translate(*(_Num(v, n) for v, n in zip(self.t, ("Δx", "Δy", "Δz"))))

    def _DoScale(self):
        sx, sy, sz = (_Num(v, n) for v, n in zip(self.s, ("Sx", "Sy", "Sz")))
        if 0 in (sx, sy, sz):
            raise ValueError("коэффициент масштаба не может быть равен 0")
        self.scene.Scale(sx, sy, sz)

    def _DoRot(self, axis):
        self.scene.RotateAxis(axis, _Num(self.ang, "угол"))

    def _ReadAxis(self):
        p1 = tuple(_Num(v, f"P1.{c}") for v, c in zip(self.p1, "xyz"))
        p2 = tuple(_Num(v, f"P2.{c}") for v, c in zip(self.p2, "xyz"))
        return p1, p2

    def _SetAxis(self):
        self.scene.SetAxis(*self._ReadAxis())

    def _DoAround(self):
        self.scene.SetAxis(*self._ReadAxis())
        self.scene.RotateAround(_Num(self.theta, "θ"))

    def _ToggleAxis(self):
        self.scene.show_axis = self.show_axis.get()
        self.scene.Notify()

    def _Noncomm(self):
        r = self.scene.NonCommutativity()
        if r is None:
            messagebox.showinfo("Некоммутативность", "Нужно применить минимум две операции.")
            return
        c1, c2 = r["center_a_then_b"], r["center_b_then_a"]
        msg = (f"Операции: A = «{r['first']}», B = «{r['second']}».\n\n"
               f"‖B·A − A·B‖ = {r['diff']:.4f}\n"
               f"Центр масс при «A, затем B»: ({c1[0]:.2f}; {c1[1]:.2f}; {c1[2]:.2f})\n"
               f"Центр масс при «B, затем A»: ({c2[0]:.2f}; {c2[1]:.2f}; {c2[2]:.2f})\n\n"
               + ("Матрицы коммутируют." if r["commute"] else "Матрицы НЕ коммутируют: порядок важен."))
        messagebox.showinfo("Некоммутативность", msg)

    def _ViewTab(self, nb):
        f = ttk.Frame(nb, padding=6)
        nb.add(f, text="Вид и свет")
        self.mode = tk.StringVar(value=self.scene.mode)
        ttk.Label(f, text="Режим:", font=("Segoe UI", 9, "bold")).grid(row=0, column=0, sticky="w")
        for i, (v, t) in enumerate((("wire", "Каркас"), ("bfc", "Каркас + Back-Face Culling"),
                                    ("solid", "Тело: Z-буфер + Ламберт"))):
            ttk.Radiobutton(f, text=t, value=v, variable=self.mode, command=self._SetMode).grid(
                row=1 + i, column=0, columnspan=4, sticky="w")
        ttk.Separator(f).grid(row=4, column=0, columnspan=5, sticky="we", pady=6)

        self.light_kind = tk.StringVar(value=self.scene.light_kind)
        ttk.Label(f, text="Источник света:", font=("Segoe UI", 9, "bold")).grid(row=5, column=0, sticky="w")
        ttk.Radiobutton(f, text="направленный", value="dir", variable=self.light_kind, command=self._Light).grid(
            row=6, column=0, columnspan=2, sticky="w")
        ttk.Radiobutton(f, text="точечный", value="point", variable=self.light_kind, command=self._Light).grid(
            row=6, column=2, columnspan=2, sticky="w")
        self.lp = [tk.StringVar(value=f"{c:g}") for c in self.scene.light_pos]
        self._Row(f, "Положение (x, y, z)", self.lp, 6, 7)
        ttk.Button(f, text="Применить", command=self._Safe(self._Light)).grid(row=7, column=4, padx=2)
        ttk.Label(f, text="Направленный: вектор на источник;\nточечный: положение = значения × 100.",
                  foreground="#555").grid(row=8, column=0, columnspan=5, sticky="w")
        self.amb = tk.DoubleVar(value=self.scene.ambient)
        ttk.Label(f, text="Фоновая подсветка").grid(row=9, column=0, sticky="w")
        ttk.Scale(f, from_=0.0, to=0.5, variable=self.amb, command=lambda v: self._Amb()).grid(
            row=9, column=1, columnspan=4, sticky="we")
        ttk.Separator(f).grid(row=10, column=0, columnspan=5, sticky="we", pady=6)
        ttk.Button(f, text="Сброс камеры", command=self._ResetCamera).grid(row=11, column=0, columnspan=3, sticky="we")
        ttk.Label(f, text="ЛКМ — орбита, колесо — угол обзора,\nПКМ вверх/вниз — приближение.",
                  foreground="#555").grid(row=12, column=0, columnspan=5, sticky="w", pady=(4, 0))

    def _SetMode(self):
        self.scene.mode = self.mode.get()
        self.scene.Notify()

    def _Light(self):
        self.scene.light_kind = self.light_kind.get()
        pos = tuple(_Num(v, "свет") for v in self.lp)
        if all(c == 0 for c in pos):
            raise ValueError("положение источника не может быть нулевым вектором")
        self.scene.light_pos = pos
        self.scene.Notify()

    def _Amb(self):
        self.scene.ambient = float(self.amb.get())
        self.scene.Notify(True)

    def _ResetCamera(self):
        self.scene.ResetCamera()
        self.scene.Notify()
