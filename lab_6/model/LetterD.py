import math
from dataclasses import dataclass

from model import PartBuilder

OFFSET_X = 220.0


@dataclass
class LetterDParams:
    n: int
    m: int
    height: float
    layers: int = 1
    seed: int = 0
    kind: str = "letter"

    def LayerTransform(self, k):
        return 1.0, 0.0


def _DContour(x0, r, steps):
    pts = [(x0, -r)]
    for i in range(steps + 1):
        a = -math.pi / 2 + math.pi * i / steps
        pts.append((r * math.cos(a), r * math.sin(a)))
    pts.append((x0, r))
    return pts


def Contours(offset_x=OFFSET_X):
    outer = _DContour(-50.0, 60.0, 9)
    hole = _DContour(-30.0, 36.0, 5)
    shift = lambda poly: [(x + offset_x, y) for x, y in poly]
    return shift(outer), shift(hole)


def Build(height=60.0, offset_x=OFFSET_X):
    outer, hole = Contours(offset_x)
    p = LetterDParams(n=len(outer) // 2, m=len(hole), height=height)
    return PartBuilder.BuildExtrusion(outer, hole, p), p
