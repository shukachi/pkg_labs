"""Сравнение структурного (Сазерленд–Коэн) и параметрического (Лианг–Барски) подходов
по числу арифметических операций на отрезок."""
import random
from typing import Dict, List

from algorithms import CohenSutherland, LiangBarsky
from core.Geometry import Rect, Segment
from core.OpCounter import OpCounter

R = Rect(0.0, 0.0, 100.0, 100.0)


def _Gen(kind: str, n: int, rnd: random.Random) -> List[Segment]:
    def P(lo, hi):
        return rnd.uniform(lo, hi)
    out = []
    for _ in range(n):
        if kind == "random":            # по всей плоскости вокруг окна
            out.append((P(-150, 250), P(-150, 250), P(-150, 250), P(-150, 250)))
        elif kind == "inside":          # почти все внутри -> тривиальное принятие
            out.append((P(5, 95), P(5, 95), P(5, 95), P(5, 95)))
        elif kind == "outside":         # почти все снаружи -> тривиальный отказ
            out.append((P(-200, -10), P(-200, 300), P(-200, -10), P(-200, 300)))
        elif kind == "crossing":        # один конец внутри, другой снаружи
            out.append((P(5, 95), P(5, 95), P(-150, 250), P(-150, 250)))
        elif kind == "corners":         # пересекают углы окна по диагонали
            d = P(10, 80)
            out.append((-d, -d, 100 + d, 100 + d))
    return out


KINDS = ["random", "inside", "outside", "crossing", "corners"]


def Run(n: int = 20000, seed: int = 1) -> Dict[str, Dict[str, float]]:
    """kind -> {SC_muldiv, LB_muldiv, SC_mul, SC_div, LB_mul, LB_div, ...} в среднем на отрезок."""
    rnd = random.Random(seed)
    result = {}
    for kind in KINDS:
        segs = _Gen(kind, n, rnd)
        sc, lb = OpCounter(), OpCounter()
        for s in segs:
            CohenSutherland.Clip(s, R, sc)
            LiangBarsky.Clip(s, R, lb)
        result[kind] = {
            "SC_mul": sc.mul / n, "SC_div": sc.div / n, "SC_muldiv": sc.MulDiv / n, "SC_cmp": sc.cmp / n,
            "LB_mul": lb.mul / n, "LB_div": lb.div / n, "LB_muldiv": lb.MulDiv / n, "LB_cmp": lb.cmp / n,
        }
    return result


if __name__ == "__main__":
    print(f"{'набор':10s} | {'SC mul':>7s} {'SC div':>7s} {'SC m+d':>7s} | {'LB mul':>7s} {'LB div':>7s} {'LB m+d':>7s}")
    for kind, r in Run().items():
        print(f"{kind:10s} | {r['SC_mul']:7.2f} {r['SC_div']:7.2f} {r['SC_muldiv']:7.2f} | "
              f"{r['LB_mul']:7.2f} {r['LB_div']:7.2f} {r['LB_muldiv']:7.2f}")
