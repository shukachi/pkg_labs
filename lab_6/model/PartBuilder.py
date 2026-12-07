import math

from core import Mat4
from model import Contours
from model.EarClipping import TriangulateWithHole
from model.Mesh import Mesh


def Build(p):
    outer = Contours.OuterStar(p.n, p.r_out, p.r_in)
    hole = Contours.HolePolygon(p.m, p.r_hole, p.dx, p.dy, p.hole_phase)
    return BuildExtrusion(outer, hole, p)


def BuildExtrusion(outer, hole, p):
    n2, m = len(outer), len(hole)
    S = n2 + m
    L = p.layers
    base = outer + hole

    mesh = Mesh(ring_size=S, params=p)
    for k in range(L + 1):
        z = p.height * k / L
        s, a = p.LayerTransform(k)
        c, sn = math.cos(a) * s, math.sin(a) * s
        for (x, y) in base:
            mesh.Vertices.append([c * x - sn * y, sn * x + c * y, z, 1.0])

    def idx(k, i):
        return k * S + i

    tris = mesh.Triangles
    for k in range(L):
        for i in range(n2):
            j = (i + 1) % n2
            f0, f1, b0, b1 = idx(k, i), idx(k, j), idx(k + 1, i), idx(k + 1, j)
            tris.append((f0, f1, b1))
            tris.append((f0, b1, b0))
        for i in range(m):
            j = (i + 1) % m
            f0, f1 = idx(k, n2 + i), idx(k, n2 + j)
            b0, b1 = idx(k + 1, n2 + i), idx(k + 1, n2 + j)
            tris.append((f0, b1, f1))
            tris.append((f0, b0, b1))

    cap = TriangulateWithHole(outer, hole)
    for a, b, c in cap:
        tris.append((idx(L, a), idx(L, b), idx(L, c)))
        tris.append((idx(0, a), idx(0, c), idx(0, b)))

    mesh.BuildEdges()
    return mesh


def TransformedVertices(mesh, M):
    return [Mat4.MulVec4(M, v) for v in mesh.Vertices]
