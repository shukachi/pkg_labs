import math


def Add(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def Sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def Scale(a, k):
    return (a[0] * k, a[1] * k, a[2] * k)


def Dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def Cross(a, b):
    return (a[1] * b[2] - a[2] * b[1],
            a[2] * b[0] - a[0] * b[2],
            a[0] * b[1] - a[1] * b[0])


def Length(a):
    return math.sqrt(a[0] * a[0] + a[1] * a[1] + a[2] * a[2])


def Normalize(a):
    n = Length(a)
    if n < 1e-12:
        raise ValueError("нельзя нормализовать нулевой вектор")
    return (a[0] / n, a[1] / n, a[2] / n)
