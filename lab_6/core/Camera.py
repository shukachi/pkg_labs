import math

from core import Mat4, Vec3


def LookAt(eye, target, up):
    f = Vec3.Normalize(Vec3.Sub(target, eye))
    r = Vec3.Normalize(Vec3.Cross(f, up))
    u = Vec3.Cross(r, f)
    m = Mat4.Identity()
    m[0][0], m[0][1], m[0][2], m[0][3] = r[0], r[1], r[2], -Vec3.Dot(r, eye)
    m[1][0], m[1][1], m[1][2], m[1][3] = u[0], u[1], u[2], -Vec3.Dot(u, eye)
    m[2][0], m[2][1], m[2][2], m[2][3] = -f[0], -f[1], -f[2], Vec3.Dot(f, eye)
    return m


def Perspective(fov_y, aspect, near, far):
    f = 1.0 / math.tan(fov_y / 2.0)
    m = [[0.0] * 4 for _ in range(4)]
    m[0][0] = f / aspect
    m[1][1] = f
    m[2][2] = (far + near) / (near - far)
    m[2][3] = 2.0 * far * near / (near - far)
    m[3][2] = -1.0
    return m


def Orthographic(l, r, b, t, n, f):
    m = Mat4.Identity()
    m[0][0], m[0][3] = 2.0 / (r - l), -(r + l) / (r - l)
    m[1][1], m[1][3] = 2.0 / (t - b), -(t + b) / (t - b)
    m[2][2], m[2][3] = -2.0 / (f - n), -(f + n) / (f - n)
    return m


PLANES = {
    "xy": ([[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]], ("x", "y")),
    "xz": ([[1, 0, 0, 0], [0, 0, 1, 0], [0, -1, 0, 0], [0, 0, 0, 1]], ("x", "z")),
    "yz": ([[0, 1, 0, 0], [0, 0, 1, 0], [1, 0, 0, 0], [0, 0, 0, 1]], ("y", "z")),
}


def PlaneMatrix(name):
    return [[float(x) for x in row] for row in PLANES[name][0]]


def ClipToScreen(c, w_px, h_px):
    w = c[3]
    x, y, z = c[0] / w, c[1] / w, c[2] / w
    return ((x + 1.0) * 0.5 * w_px, (1.0 - y) * 0.5 * h_px, z, w)


class OrbitCamera:

    def __init__(self):
        self.target = (0.0, 0.0, 30.0)
        self.yaw = math.radians(-60.0)
        self.pitch = math.radians(25.0)
        self.dist = 380.0
        self.fov = math.radians(45.0)
        self.near = 5.0
        self.far = 3000.0
        self.up = (0.0, 0.0, 1.0)

    def Eye(self):
        cp = math.cos(self.pitch)
        return (self.target[0] + self.dist * cp * math.cos(self.yaw),
                self.target[1] + self.dist * cp * math.sin(self.yaw),
                self.target[2] + self.dist * math.sin(self.pitch))

    def Orbit(self, dyaw, dpitch):
        self.yaw += dyaw
        lim = math.radians(89.0)
        self.pitch = max(-lim, min(lim, self.pitch + dpitch))

    def Zoom(self, factor):
        self.fov = max(math.radians(8.0), min(math.radians(110.0), self.fov * factor))

    def Dolly(self, factor):
        self.dist = max(20.0, min(2000.0, self.dist * factor))

    def View(self):
        return LookAt(self.Eye(), self.target, self.up)

    def Projection(self, aspect):
        return Perspective(self.fov, aspect, self.near, self.far)
