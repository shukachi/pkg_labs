from dataclasses import dataclass, field
from typing import List, Tuple


@dataclass
class Mesh:
    Vertices: List[List[float]] = field(default_factory=list)
    Triangles: List[Tuple[int, int, int]] = field(default_factory=list)
    Edges: List[Tuple[int, int]] = field(default_factory=list)
    ring_size: int = 0
    params: object = None

    def BuildEdges(self):
        s = set()
        for a, b, c in self.Triangles:
            for u, v in ((a, b), (b, c), (c, a)):
                s.add((u, v) if u < v else (v, u))
        self.Edges = sorted(s)
        return self.Edges
