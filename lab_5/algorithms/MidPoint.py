from typing import Optional

from algorithms.CohenSutherland import Outcode
from core.Geometry import Rect, Segment
from core.OpCounter import OpCounter

MIN_LEN = 1e-9
BISECT_EPS = MIN_LEN
_MIN_LEN2 = MIN_LEN * MIN_LEN


def Clip(seg: Segment, rect: Rect, ops: Optional[OpCounter] = None) -> Optional[Segment]:
    x1, y1, x2, y2 = seg
    first = None
    last = None
    stack = [(x1, y1, x2, y2)]
    while stack:
        ax, ay, bx, by = stack.pop()
        ca = Outcode(ax, ay, rect, ops, BISECT_EPS)
        cb = Outcode(bx, by, rect, ops, BISECT_EPS)
        if ca & cb:
            continue
        if not (ca | cb):
            if first is None:
                first = (ax, ay)
            last = (bx, by)
            continue
        if (bx - ax) ** 2 + (by - ay) ** 2 <= _MIN_LEN2:
            mx, my = (ax + bx) * 0.5, (ay + by) * 0.5
            if not Outcode(mx, my, rect, ops, BISECT_EPS):
                if first is None:
                    first = (mx, my)
                last = (mx, my)
            continue
        mx, my = (ax + bx) * 0.5, (ay + by) * 0.5
        if ops is not None:
            ops.Add(add=2, mul=2)
        stack.append((mx, my, bx, by))
        stack.append((ax, ay, mx, my))
    if first is None:
        return None
    return rect.ClampSegment(first[0], first[1], last[0], last[1])
