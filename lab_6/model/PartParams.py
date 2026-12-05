import math
import random
from dataclasses import dataclass

from model import Contours


@dataclass
class PartParams:
    seed: int
    n: int
    m: int
    r_out: float
    r_in: float
    r_hole: float
    dx: float
    dy: float
    hole_phase: float
    height: float
    twist: float
    taper: float
    layers: int = 1

    def LayerTransform(self, k):
        t = k / self.layers
        return 1.0 + (self.taper - 1.0) * t, self.twist * t


def _StarClearance(star):
    n = len(star)
    return min(Contours.SegmentDistToPoint((0.0, 0.0), star[i], star[(i + 1) % n]) for i in range(n))


def FromSeed(seed, layers=1):
    rng = random.Random(seed)
    n = rng.randint(5, 8)
    m = rng.randint(3, 6)
    r_out = 100.0
    r_in = rng.uniform(55.0, 75.0)
    height = rng.uniform(40.0, 80.0)
    twist = math.radians(rng.uniform(15.0, 45.0))
    taper = rng.uniform(0.75, 0.95)
    hole_frac = rng.uniform(0.3, 0.6)
    shift_dir = rng.uniform(0.0, 2.0 * math.pi)
    shift_frac = rng.uniform(0.4, 1.0)
    phase = rng.uniform(0.0, 2.0 * math.pi / m)

    star = Contours.OuterStar(n, r_out, r_in)
    clearance = _StarClearance(star)
    r_hole = min(hole_frac * r_in, 0.6 * clearance)
    margin = 3.0
    shift = shift_frac * max(0.0, clearance - r_hole - margin)
    dx, dy = shift * math.cos(shift_dir), shift * math.sin(shift_dir)

    for _ in range(20):
        hole = Contours.HolePolygon(m, r_hole, dx, dy, phase)
        if HoleInside(star, hole, margin):
            break
        dx, dy = dx * 0.8, dy * 0.8
    else:
        raise RuntimeError(f"Seed {seed}: не удалось разместить отверстие")
    return PartParams(seed, n, m, r_out, r_in, r_hole, dx, dy, phase, height, twist, taper, layers)


def HoleInside(star, hole, margin):
    ns, nh = len(star), len(hole)
    for p in hole:
        if not Contours.PointInPolygon(p, star):
            return False
        if min(Contours.SegmentDistToPoint(p, star[i], star[(i + 1) % ns]) for i in range(ns)) < margin:
            return False
    for q in star:
        if min(Contours.SegmentDistToPoint(q, hole[j], hole[(j + 1) % nh]) for j in range(nh)) < margin:
            return False
    return True
