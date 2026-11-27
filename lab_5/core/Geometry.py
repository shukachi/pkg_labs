from dataclasses import dataclass
from typing import Tuple

from core.Eps import Ge, Le

Segment = Tuple[float, float, float, float]


@dataclass(frozen=True)
class Rect:
    """Отсекающее окно. Замкнутое: точки на границе (с точностью ε) считаются внутренними."""
    xmin: float
    ymin: float
    xmax: float
    ymax: float

    @staticmethod
    def Normalized(x_a: float, y_a: float, x_b: float, y_b: float) -> "Rect":
        """Окно с произвольным порядком углов -> xmin<=xmax, ymin<=ymax."""
        return Rect(min(x_a, x_b), min(y_a, y_b), max(x_a, x_b), max(y_a, y_b))

    @property
    def Width(self) -> float:
        return self.xmax - self.xmin

    @property
    def Height(self) -> float:
        return self.ymax - self.ymin

    def Clamp(self, x: float, y: float) -> Tuple[float, float]:
        """Снап точки, попавшей в ε-окрестность границы, строго внутрь окна."""
        return (min(max(x, self.xmin), self.xmax), min(max(y, self.ymin), self.ymax))

    def ClampSegment(self, x1: float, y1: float, x2: float, y2: float) -> Segment:
        a = self.Clamp(x1, y1)
        b = self.Clamp(x2, y2)
        return (a[0], a[1], b[0], b[1])

    def Contains(self, x: float, y: float) -> bool:
        return (Ge(x, self.xmin) and Le(x, self.xmax) and
                Ge(y, self.ymin) and Le(y, self.ymax))
