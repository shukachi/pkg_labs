from core import Mat4, Vec3


def _P(v):
    return (v[0], v[1], v[2])


def Euler(mesh):
    edges = set()
    for a, b, c in mesh.Triangles:
        for u, v in ((a, b), (b, c), (c, a)):
            edges.add((u, v) if u < v else (v, u))
    V, E, F = len(mesh.Vertices), len(edges), len(mesh.Triangles)
    return V, E, F, V - E + F


def ExpectedCounts(params):
    s = 2 * params.n + params.m
    L = params.layers
    return (L + 1) * s, 3 * (L + 1) * s, 2 * (L + 1) * s


def IsClosedManifold(mesh):
    und, dire = {}, {}
    for a, b, c in mesh.Triangles:
        for u, v in ((a, b), (b, c), (c, a)):
            key = (u, v) if u < v else (v, u)
            und[key] = und.get(key, 0) + 1
            dire[(u, v)] = dire.get((u, v), 0) + 1
    bad = [e for e, n in und.items() if n != 2]
    if bad:
        return False, f"рёбер не с двумя гранями: {len(bad)}"
    bad = [e for e, n in dire.items() if n != 1]
    if bad:
        return False, f"направленных рёбер, встречающихся не один раз: {len(bad)}"
    return True, "ok"


def UnusedVertices(mesh):
    used = set()
    for t in mesh.Triangles:
        used.update(t)
    return [i for i in range(len(mesh.Vertices)) if i not in used]


def DuplicateVertices(mesh, eps=1e-9):
    seen, dup = {}, 0
    for v in mesh.Vertices:
        key = (round(v[0] / eps), round(v[1] / eps), round(v[2] / eps))
        if key in seen:
            dup += 1
        seen[key] = True
    return dup


def SignedVolume(mesh, M=None):
    verts = _Transformed(mesh, M)
    vol = 0.0
    for a, b, c in mesh.Triangles:
        vol += Vec3.Dot(verts[a], Vec3.Cross(verts[b], verts[c]))
    return vol / 6.0


def _Transformed(mesh, M):
    if M is None:
        return [_P(v) for v in mesh.Vertices]
    return [_P(Mat4.MulVec4(M, v)) for v in mesh.Vertices]


def CenterOfMass(mesh, M=None):
    verts = _Transformed(mesh, M)
    n = len(verts)
    return (sum(v[0] for v in verts) / n, sum(v[1] for v in verts) / n, sum(v[2] for v in verts) / n)


def SurfaceArea(mesh, M=None):
    verts = _Transformed(mesh, M)
    s = 0.0
    for a, b, c in mesh.Triangles:
        s += Vec3.Length(Vec3.Cross(Vec3.Sub(verts[b], verts[a]), Vec3.Sub(verts[c], verts[a]))) / 2.0
    return s


def Report(mesh, M=None):
    V, E, F, chi = Euler(mesh)
    return {
        "V": V, "E": E, "F": F, "chi": chi,
        "ok": chi == 0,
        "center": CenterOfMass(mesh, M),
        "area": SurfaceArea(mesh, M),
    }
