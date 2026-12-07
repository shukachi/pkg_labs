import math

from core import Mat4
from core.Camera import OrbitCamera
from model import Diagnostics, LetterD, PartBuilder, PartParams

MODES = ("wire", "bfc", "solid")


class Item:
    def __init__(self, name, mesh, params):
        self.name = name
        self.mesh = mesh
        self.params = params
        self.M = Mat4.Identity()
        self.chain = []
        self._world = None

    def World(self):
        if self._world is None:
            self._world = [Mat4.MulVec4(self.M, v)[:3] for v in self.mesh.Vertices]
        return self._world


class Scene:
    @property
    def active(self):
        return self.items[self.active_index]

    mesh = property(lambda self: self.active.mesh)
    params = property(lambda self: self.active.params)
    M = property(lambda self: self.active.M)
    chain = property(lambda self: self.active.chain)

    def __init__(self):
        self.listeners = []
        self.camera = OrbitCamera()
        self.mode = "solid"
        self.light_kind = "dir"
        self.light_pos = (-0.6, -0.5, 0.8)
        self.ambient = 0.12
        self.axis_p1 = (60.0, 0.0, 0.0)
        self.axis_p2 = (60.0, 0.0, 80.0)
        self.show_axis = True
        letter_mesh, letter_params = LetterD.Build()
        self.items = [Item("Шестерёнка", None, None), Item("D", letter_mesh, letter_params)]
        self.active_index = 0
        self.Generate(1)
        self.ResetCamera()

    def SelectObject(self, i):
        self.active_index = i
        self.Notify()

    def ResetCamera(self):
        cam = OrbitCamera()
        cam.target = (LetterD.OFFSET_X / 2.0, 0.0, self.items[0].params.height / 2.0)
        cam.dist = 560.0
        self.camera = cam

    def Subscribe(self, fn):
        self.listeners.append(fn)

    def Notify(self, fast=False):
        for fn in self.listeners:
            fn(fast)

    def Generate(self, seed, layers=1):
        params = PartParams.FromSeed(int(seed), int(layers))
        self.items[0] = Item("Шестерёнка", PartBuilder.Build(params), params)
        self.camera.target = (LetterD.OFFSET_X / 2.0, 0.0, params.height / 2.0)
        self.Notify()

    def Apply(self, name, op):
        it = self.active
        it.M = Mat4.Mul(op, it.M)
        it.chain.append((name, op))
        it._world = None
        self.Notify()

    def Reset(self):
        it = self.active
        it.M = Mat4.Identity()
        it.chain = []
        it._world = None
        self.Notify()

    def Translate(self, dx, dy, dz):
        self.Apply(f"Перенос ({dx:g}, {dy:g}, {dz:g})", Mat4.Translation(dx, dy, dz))

    def Scale(self, sx, sy, sz):
        self.Apply(f"Масштаб ({sx:g}, {sy:g}, {sz:g})", Mat4.Scaling(sx, sy, sz))

    def RotateAxis(self, axis, deg):
        f = {"x": Mat4.RotationX, "y": Mat4.RotationY, "z": Mat4.RotationZ}[axis]
        self.Apply(f"Поворот O{axis} на {deg:g}°", f(math.radians(deg)))

    def RotateAround(self, deg):
        op = Mat4.RotationAxisRodrigues(self.axis_p1, self.axis_p2, math.radians(deg))
        self.Apply(f"Поворот вокруг P1P2 на {deg:g}°", op)

    def SetAxis(self, p1, p2):
        if math.dist(p1, p2) < 1e-9:
            raise ValueError("точки P1 и P2 совпадают")
        self.axis_p1, self.axis_p2 = tuple(p1), tuple(p2)
        self.Notify()

    def World(self):
        return self.active.World()

    def Report(self):
        r = Diagnostics.Report(self.mesh, self.M)
        r["expected"] = Diagnostics.ExpectedCounts(self.params)
        r["manifold"] = Diagnostics.IsClosedManifold(self.mesh)[0]
        return r

    def MirrorDet(self):
        return Mat4.Det3(self.M)

    def NonCommutativity(self):
        if len(self.chain) < 2:
            return None
        (na, A), (nb, B) = self.chain[-2], self.chain[-1]
        a_then_b = Mat4.Mul(B, A)
        b_then_a = Mat4.Mul(A, B)
        diff = Mat4.FrobeniusNorm(Mat4.Sub(a_then_b, b_then_a))
        cm = Diagnostics.CenterOfMass(self.mesh)
        return {"first": na, "second": nb, "a_then_b": a_then_b, "b_then_a": b_then_a, "diff": diff,
                "center_a_then_b": Mat4.TransformPoint(a_then_b, cm),
                "center_b_then_a": Mat4.TransformPoint(b_then_a, cm),
                "commute": diff < 1e-9}
