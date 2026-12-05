from core import Vec3


def FaceNormal(a, b, c):
    return Vec3.Cross(Vec3.Sub(b, a), Vec3.Sub(c, a))


def MirrorSign(det3):
    return -1.0 if det3 < 0 else 1.0


def ViewVector(view, point):
    kind, v = view
    if kind == "point":
        return Vec3.Sub(v, point)
    return v


def IsFront(normal, point, view):
    return Vec3.Dot(normal, ViewVector(view, point)) > 0.0


def Centroid(a, b, c):
    return ((a[0] + b[0] + c[0]) / 3.0, (a[1] + b[1] + c[1]) / 3.0, (a[2] + b[2] + c[2]) / 3.0)


def Analyze(world, triangles, det3, view):
    sign = MirrorSign(det3)
    out = []
    for a, b, c in triangles:
        pa, pb, pc = world[a], world[b], world[c]
        n = Vec3.Scale(FaceNormal(pa, pb, pc), sign)
        cen = Centroid(pa, pb, pc)
        out.append((n, cen, IsFront(n, cen, view)))
    return out
