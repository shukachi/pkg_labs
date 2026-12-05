from core import Vec3


def Lambert(normal_unit, l_unit):
    return max(0.0, Vec3.Dot(normal_unit, l_unit))


def LightVector(kind, pos, centroid):
    if kind == "point":
        d = Vec3.Sub(pos, centroid)
    else:
        d = pos
    if Vec3.Length(d) < 1e-12:
        return (0.0, 0.0, 1.0)
    return Vec3.Normalize(d)


def Intensity(normal, centroid, kind, pos, ambient=0.0):
    ln = Vec3.Length(normal)
    if ln < 1e-12:
        return ambient
    n = (normal[0] / ln, normal[1] / ln, normal[2] / ln)
    d = Lambert(n, LightVector(kind, pos, centroid))
    return ambient + (1.0 - ambient) * d
