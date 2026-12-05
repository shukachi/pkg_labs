import math

from core import Vec3


def Identity():
    return [[1.0 if i == j else 0.0 for j in range(4)] for i in range(4)]


def Mul(A, B):
    return [[A[i][0] * B[0][j] + A[i][1] * B[1][j] + A[i][2] * B[2][j] + A[i][3] * B[3][j]
             for j in range(4)] for i in range(4)]


def MulChain(*mats):
    r = mats[0]
    for m in mats[1:]:
        r = Mul(r, m)
    return r


def MulVec4(M, v):
    x, y, z, w = v
    return (M[0][0] * x + M[0][1] * y + M[0][2] * z + M[0][3] * w,
            M[1][0] * x + M[1][1] * y + M[1][2] * z + M[1][3] * w,
            M[2][0] * x + M[2][1] * y + M[2][2] * z + M[2][3] * w,
            M[3][0] * x + M[3][1] * y + M[3][2] * z + M[3][3] * w)


def TransformPoint(M, p):
    x, y, z, w = MulVec4(M, (p[0], p[1], p[2], 1.0))
    if abs(w - 1.0) > 1e-12 and abs(w) > 1e-12:
        return (x / w, y / w, z / w)
    return (x, y, z)


def Transpose(M):
    return [[M[j][i] for j in range(4)] for i in range(4)]


def Sub(A, B):
    return [[A[i][j] - B[i][j] for j in range(4)] for i in range(4)]


def FrobeniusNorm(A):
    return math.sqrt(sum(A[i][j] * A[i][j] for i in range(4) for j in range(4)))


def Det3(M):
    return (M[0][0] * (M[1][1] * M[2][2] - M[1][2] * M[2][1])
            - M[0][1] * (M[1][0] * M[2][2] - M[1][2] * M[2][0])
            + M[0][2] * (M[1][0] * M[2][1] - M[1][1] * M[2][0]))


def Translation(dx, dy, dz):
    m = Identity()
    m[0][3], m[1][3], m[2][3] = dx, dy, dz
    return m


def Scaling(sx, sy, sz):
    m = Identity()
    m[0][0], m[1][1], m[2][2] = sx, sy, sz
    return m


def _RotX(c, s):
    m = Identity()
    m[1][1], m[1][2], m[2][1], m[2][2] = c, -s, s, c
    return m


def _RotY(c, s):
    m = Identity()
    m[0][0], m[0][2], m[2][0], m[2][2] = c, s, -s, c
    return m


def _RotZ(c, s):
    m = Identity()
    m[0][0], m[0][1], m[1][0], m[1][1] = c, -s, s, c
    return m


def RotationX(theta):
    return _RotX(math.cos(theta), math.sin(theta))


def RotationY(theta):
    return _RotY(math.cos(theta), math.sin(theta))


def RotationZ(theta):
    return _RotZ(math.cos(theta), math.sin(theta))


def _AxisDirection(p1, p2):
    d = Vec3.Sub(p2, p1)
    if Vec3.Length(d) < 1e-9:
        raise ValueError("точки P1 и P2 совпадают: ось вращения не определена")
    return Vec3.Normalize(d)


def RotationAxisRodrigues(p1, p2, theta):
    ux, uy, uz = _AxisDirection(p1, p2)
    c, s = math.cos(theta), math.sin(theta)
    t = 1.0 - c
    R = Identity()
    R[0][0], R[0][1], R[0][2] = c + ux * ux * t, ux * uy * t - uz * s, ux * uz * t + uy * s
    R[1][0], R[1][1], R[1][2] = uy * ux * t + uz * s, c + uy * uy * t, uy * uz * t - ux * s
    R[2][0], R[2][1], R[2][2] = uz * ux * t - uy * s, uz * uy * t + ux * s, c + uz * uz * t
    return MulChain(Translation(*p1), R, Translation(-p1[0], -p1[1], -p1[2]))


def RotationAxisComposite(p1, p2, theta):
    a, b, c = _AxisDirection(p1, p2)
    d = math.sqrt(b * b + c * c)
    if d < 1e-12:
        cx, sx = 1.0, 0.0
    else:
        cx, sx = c / d, b / d
    Rx = _RotX(cx, sx)
    Ry = _RotY(d, -a)
    Rz = RotationZ(theta)
    return MulChain(Translation(*p1),
                    Transpose(Rx), Transpose(Ry),
                    Rz,
                    Ry, Rx,
                    Translation(-p1[0], -p1[1], -p1[2]))
