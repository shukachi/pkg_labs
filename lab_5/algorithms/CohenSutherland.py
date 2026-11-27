"""Алгоритм Сазерленда–Коэна (структурный подход).

Пересечения с границами окна находятся через явное уравнение прямой
y = y0 + k*(x - x0), k = dy/dx (для вертикальных — отдельная ветка).
Окно замкнутое: точки на границе (с точностью ε) считаются видимыми.
"""
from typing import Optional

from core.Eps import EPS, IsZero
from core.Geometry import Rect, Segment
from core.OpCounter import OpCounter

LEFT, RIGHT, BOTTOM, TOP = 1, 2, 4, 8


def Outcode(x: float, y: float, rect: Rect, ops: Optional[OpCounter] = None,
            eps: float = EPS) -> int:
    code = 0
    if x < rect.xmin - eps:
        code |= LEFT
    elif x > rect.xmax + eps:
        code |= RIGHT
    if y < rect.ymin - eps:
        code |= BOTTOM
    elif y > rect.ymax + eps:
        code |= TOP
    if ops is not None:
        ops.Add(add=4, cmp=4)
    return code


def Clip(seg: Segment, rect: Rect, ops: Optional[OpCounter] = None) -> Optional[Segment]:
    """Возвращает видимую часть отрезка (с сохранением направления) или None."""
    x1, y1, x2, y2 = seg
    x0, y0 = x1, y1                     # исходная прямая задаётся точкой (x0, y0) и наклоном k
    dx, dy = x2 - x1, y2 - y1
    if ops is not None:
        ops.Add(add=2)
    k = None                            # наклон считается лениво, один раз

    c1 = Outcode(x1, y1, rect, ops)
    c2 = Outcode(x2, y2, rect, ops)

    for _ in range(8):                  # каждый проход гасит хотя бы один бит; 8 — защитный предел
        if ops is not None:
            ops.Add(cmp=2)
        if not (c1 | c2):
            return rect.ClampSegment(x1, y1, x2, y2)
        if c1 & c2:
            return None

        c = c1 if c1 else c2
        if c & (TOP | BOTTOM):
            if IsZero(dy):              # почти горизонтальный отрезок вне полосы окна
                return None
            yb = rect.ymax if c & TOP else rect.ymin
            if IsZero(dx):
                xn = x0                 # вертикальная прямая
            else:
                if k is None:
                    k = dy / dx
                    if ops is not None:
                        ops.Add(div=1)
                xn = x0 + (yb - y0) / k
                if ops is not None:
                    ops.Add(div=1, add=2)
            yn = yb
        else:
            if IsZero(dx):              # почти вертикальный отрезок вне полосы окна
                return None
            xb = rect.xmax if c & RIGHT else rect.xmin
            if k is None:
                k = dy / dx
                if ops is not None:
                    ops.Add(div=1)
            yn = y0 + k * (xb - x0)
            if ops is not None:
                ops.Add(mul=1, add=2)
            xn = xb

        if c == c1:
            x1, y1 = xn, yn
            c1 = Outcode(x1, y1, rect, ops)
        else:
            x2, y2 = xn, yn
            c2 = Outcode(x2, y2, rect, ops)
    return None
