"""ε-арифметика. Все геометрические сравнения float делаются только через эти функции."""

EPS = 1e-7


def Eq(a: float, b: float) -> bool:
    return abs(a - b) <= EPS


def Lt(a: float, b: float) -> bool:
    """a строго меньше b (с учётом погрешности)."""
    return a < b - EPS


def Gt(a: float, b: float) -> bool:
    return a > b + EPS


def Le(a: float, b: float) -> bool:
    return a <= b + EPS


def Ge(a: float, b: float) -> bool:
    return a >= b - EPS


def IsZero(a: float) -> bool:
    return abs(a) <= EPS


def Sign(a: float) -> int:
    if a > EPS:
        return 1
    if a < -EPS:
        return -1
    return 0
