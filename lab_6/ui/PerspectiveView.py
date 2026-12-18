import time
import tkinter as tk

from PIL import Image, ImageTk

from core import Camera, Mat4, Vec3
from render import Culling, Lighting, Rasterizer, Wireframe

BASE_COLOR = (92, 140, 214)
COLORS = {"Шестерёнка": BASE_COLOR, "D": (222, 138, 70)}
WIRE_COLORS = {"Шестерёнка": "#1f3b73", "D": "#a4501a"}
MODE_TITLES = {"wire": "каркас", "bfc": "каркас + Back-Face Culling", "solid": "тело: Z-буфер + Ламберт"}


class PerspectiveView(tk.Canvas):
    def __init__(self, master, scene, **kw):
        super().__init__(master, bg="#eef0f4", highlightthickness=1, highlightbackground="#bbbbbb", **kw)
        self.scene = scene
        self.photo = None
        self.last_ms = 0.0
        self.drag = None
        self.after_id = None
        self.fast = False
        self.pending = False
        self.bind("<Configure>", lambda e: self.Redraw(False))
        self.bind("<ButtonPress-1>", self._Down)
        self.bind("<B1-Motion>", self._Orbit)
        self.bind("<ButtonRelease-1>", self._Up)
        self.bind("<ButtonPress-3>", self._Down)
        self.bind("<B3-Motion>", self._Dolly)
        self.bind("<ButtonRelease-3>", self._Up)
        self.bind("<MouseWheel>", self._Wheel)
        self.bind("<Button-4>", lambda e: self._ZoomBy(0.92))
        self.bind("<Button-5>", lambda e: self._ZoomBy(1.08))
        scene.Subscribe(self.Redraw)

    def _Down(self, e):
        self.drag = (e.x, e.y)
        self.focus_set()

    def _Up(self, e):
        self.drag = None
        self.Redraw(False)

    def _Orbit(self, e):
        if self.drag is None:
            return
        dx, dy = e.x - self.drag[0], e.y - self.drag[1]
        self.drag = (e.x, e.y)
        self.scene.camera.Orbit(-dx * 0.008, dy * 0.008)
        self.scene.Notify(True)

    def _Dolly(self, e):
        if self.drag is None:
            return
        dy = e.y - self.drag[1]
        self.drag = (e.x, e.y)
        self.scene.camera.Dolly(1.0 + dy * 0.005)
        self.scene.Notify(True)

    def _Wheel(self, e):
        self._ZoomBy(0.92 if e.delta > 0 else 1.08)

    def _ZoomBy(self, f):
        self.scene.camera.Zoom(f)
        self.scene.Notify(True)

    def Redraw(self, fast=False):
        if fast:
            self.fast = True
            if self.after_id:
                self.after_cancel(self.after_id)
            self.after_id = self.after(150, lambda: self._Settle())
        else:
            self.fast = False
        # события мыши приходят чаще, чем рисуется кадр: объединяем их в один кадр
        if not self.pending:
            self.pending = True
            self.after_idle(self._RenderPending)

    def _RenderPending(self):
        self.pending = False
        self._Render()

    def _Settle(self):
        self.after_id = None
        self.fast = False
        self._Render()

    def Frame(self, w, h, scale=1):
        return RenderFrame(self.scene, w, h, scale)

    def _Render(self):
        W, H = max(self.winfo_width(), 80), max(self.winfo_height(), 80)
        t0 = time.perf_counter()
        scale = 2 if (self.fast and self.scene.mode == "solid") else 1
        if self.fast and self.scene.mode == "solid" and W * H > 600 * 500:
            scale = 3
        img, info = RenderFrame(self.scene, W, H, scale)
        self.last_ms = (time.perf_counter() - t0) * 1000.0
        self.delete("all")
        self.photo = ImageTk.PhotoImage(img)
        self.create_image(0, 0, anchor="nw", image=self.photo)
        for seg in info["segments"]:
            self.create_line(*seg["p"], *seg["q"], fill=seg["color"], width=seg.get("width", 1))
        for lab in info["labels"]:
            self.create_text(*lab["pos"], text=lab["text"], fill=lab["color"], font=("Segoe UI", 9, "bold"))
        self.create_text(8, 6, anchor="nw", fill="#333", font=("Segoe UI", 10, "bold"),
                         text=f"Перспектива — {MODE_TITLES[self.scene.mode]}")
        self.create_text(8, H - 6, anchor="sw", fill="#555", font=("Segoe UI", 8),
                         text=f"FOV {self.scene.camera.fov * 57.2958:.0f}°   кадр {self.last_ms:.0f} мс"
                              f"   видимых граней: {info['front']}/{info['total']}")


def RenderFrame(scene, W, H, scale=1):
    cam = scene.camera
    w, h = max(1, W // scale), max(1, H // scale)
    V = cam.View()
    P = cam.Projection(W / H)
    PV = Mat4.Mul(P, V)
    eye = cam.Eye()
    segments, labels = [], []
    mode = scene.mode
    ras = Rasterizer.Rasterizer(w, h) if mode == "solid" else None
    n_front = n_total = 0

    for item in scene.items:
        mesh = item.mesh
        world = item.World()
        analysis = Culling.Analyze(world, mesh.Triangles, Mat4.Det3(item.M), ("point", eye))
        front = [a[2] for a in analysis]
        n_front += sum(front)
        n_total += len(front)
        PVM = Mat4.Mul(PV, item.M)
        clip = [Mat4.MulVec4(PVM, v) for v in mesh.Vertices]
        if mode == "solid":
            base = COLORS[item.name]
            for (a, b, c), (n, cen, is_front) in zip(mesh.Triangles, analysis):
                if not is_front:
                    continue
                k = Lighting.Intensity(n, cen, scene.light_kind, _LightPos(scene), scene.ambient)
                rgb = tuple(int(max(0, min(255, round(ch * k)))) for ch in base)
                ras.DrawTriangle(clip[a], clip[b], clip[c], rgb)
        else:
            edges = Wireframe.VisibleEdges(mesh.Triangles, front) if mode == "bfc" else set(mesh.Edges)
            for (a, b) in edges:
                r = Wireframe.ClipSegmentNear(clip[a], clip[b])
                if r is None:
                    continue
                segments.append({"p": Wireframe.ToPixel(r[0], W, H), "q": Wireframe.ToPixel(r[1], W, H),
                                 "color": WIRE_COLORS[item.name]})

    if mode == "solid":
        img = Image.fromarray(ras.color)
        if scale != 1:
            img = img.resize((W, H), Image.NEAREST)
    else:
        img = Image.new("RGB", (W, H), (238, 240, 244))

    if scene.show_axis:
        _AxisOverlay(scene, PV, W, H, segments, labels)
    if scene.light_kind == "point" and mode == "solid":
        c = Mat4.MulVec4(PV, (*_LightPos(scene), 1.0))
        if c[3] > 1e-6:
            x, y = Wireframe.ToPixel(c, W, H)
            segments.append({"p": (x - 6, y), "q": (x + 6, y), "color": "#e6a700", "width": 2})
            segments.append({"p": (x, y - 6), "q": (x, y + 6), "color": "#e6a700", "width": 2})
    info = {"segments": segments, "labels": labels, "front": n_front, "total": n_total}
    return img, info


def _LightPos(scene):
    if scene.light_kind == "point":
        return tuple(c * 100.0 for c in scene.light_pos)
    return scene.light_pos


def _AxisOverlay(scene, PV, W, H, segments, labels):
    p1, p2 = scene.axis_p1, scene.axis_p2
    d = Vec3.Sub(p2, p1)
    ext = 0.6
    a = Vec3.Sub(p1, Vec3.Scale(d, ext))
    b = Vec3.Add(p2, Vec3.Scale(d, ext))
    seg = Wireframe.ProjectSegment(PV, a, b, W, H)
    if seg:
        for d0, d1 in Wireframe.Dashes(seg[0], seg[1], 9, 6):
            segments.append({"p": d0, "q": d1, "color": "#d62728", "width": 2})
    for name, p in (("P1", p1), ("P2", p2)):
        c = Mat4.MulVec4(PV, (p[0], p[1], p[2], 1.0))
        if c[3] > 1e-6:
            x, y = Wireframe.ToPixel(c, W, H)
            labels.append({"pos": (x + 12, y - 9), "text": name, "color": "#d62728"})
            segments.append({"p": (x - 3, y), "q": (x + 3, y), "color": "#d62728", "width": 4})
