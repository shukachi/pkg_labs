"""Алгоритм Уайлера–Атертона: отсечение многоугольников (вогнутых, с дырами, самопересекающихся).

Входная область — набор колец с правилом чётности (even-odd): внешний контур, дыры,
самопересечения и вложенность задаются единообразно. Отсекатель — выпуклый многоугольник
(окно). Результат — набор колец той же семантики (even-odd), число частей и дыры возникают
сами (один многоугольник может распасться на несколько).

Шаги:
 1. Вершины субъекта и отсекателя регистрируются как узлы (слияние ближе ε).
 2. Все пересечения рёбер субъекта с рёбрами отсекателя вставляются в ОБА списка вершин
    (по параметру вдоль ребра) — общие узлы связывают списки между собой.
    Касание в вершине, вершина на ребре и коллинеарное наложение дают те же узлы.
 3. Классификация кусков между соседними узлами:
      * кусок субъекта: вне окна -> отбрасывается; внутри -> берётся; лежит на границе окна ->
        берётся, только если область субъекта примыкает к нему со стороны окна;
      * кусок отсекателя: берётся, если лежит внутри области субъекта (even-odd); если он
        совпадает с границей субъекта, решение уже принято по куску субъекта.
 4. Взятые куски (чётные дубликаты взаимно гасятся) сшиваются в замкнутые контуры обходом
    графа; контуры, самокасающиеся в узле, расцепляются на простые кольца.
"""
import math
from typing import Dict, List, Tuple

from algorithms.CyrusBeck import ConvexClipper
from core.Eps import EPS
from core.Polygon import DedupRing, PointInRing, SignedArea

Point = Tuple[float, float]
Ring = List[Point]


class _Nodes:
    """Реестр узлов с слиянием точек ближе ε (пространственная хеш-сетка)."""

    def __init__(self, tol: float):
        self.tol = tol
        self.cell = tol * 4.0
        self.pts: List[Point] = []
        self.grid: Dict[Tuple[int, int], List[int]] = {}

    def Get(self, x: float, y: float) -> int:
        cx, cy = int(math.floor(x / self.cell)), int(math.floor(y / self.cell))
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for i in self.grid.get((cx + dx, cy + dy), ()):
                    px, py = self.pts[i]
                    if abs(px - x) <= self.tol and abs(py - y) <= self.tol:
                        return i
        i = len(self.pts)
        self.pts.append((x, y))
        self.grid.setdefault((cx, cy), []).append(i)
        return i


def _Intersect(p: Point, q: Point, a: Point, b: Point, tol: float):
    """Пересечения отрезков pq и ab: список (t, u, точка), t/u — параметры на pq и ab."""
    d1x, d1y = q[0] - p[0], q[1] - p[1]
    d2x, d2y = b[0] - a[0], b[1] - a[1]
    l1 = math.hypot(d1x, d1y)
    l2 = math.hypot(d2x, d2y)
    if l1 == 0.0 or l2 == 0.0:
        return []
    apx, apy = a[0] - p[0], a[1] - p[1]
    den = d1x * d2y - d1y * d2x
    if abs(den) <= 1e-12 * l1 * l2:                     # параллельны
        if abs(apx * d1y - apy * d1x) / l1 > tol:       # не на одной прямой
            return []
        out = []
        for pt, u in ((a, 0.0), (b, 1.0)):              # концы ab на pq
            t = ((pt[0] - p[0]) * d1x + (pt[1] - p[1]) * d1y) / (l1 * l1)
            if -tol / l1 <= t <= 1.0 + tol / l1:
                out.append((min(max(t, 0.0), 1.0), u, pt))
        for pt, t in ((p, 0.0), (q, 1.0)):              # концы pq на ab
            u = ((pt[0] - a[0]) * d2x + (pt[1] - a[1]) * d2y) / (l2 * l2)
            if -tol / l2 <= u <= 1.0 + tol / l2:
                out.append((t, min(max(u, 0.0), 1.0), pt))
        return out
    t = (apx * d2y - apy * d2x) / den
    u = (apx * d1y - apy * d1x) / den
    tt, tu = tol / l1, tol / l2
    if t < -tt or t > 1.0 + tt or u < -tu or u > 1.0 + tu:
        return []
    tc, uc = min(max(t, 0.0), 1.0), min(max(u, 0.0), 1.0)
    if t <= tt:
        return [(0.0, uc, p)]
    if t >= 1.0 - tt:
        return [(1.0, uc, q)]
    if u <= tu:
        return [(tc, 0.0, a)]
    if u >= 1.0 - tu:
        return [(tc, 1.0, b)]
    return [(tc, uc, (p[0] + t * d1x, p[1] + t * d1y))]


def _DistToSegment(x: float, y: float, p: Point, q: Point) -> float:
    dx, dy = q[0] - p[0], q[1] - p[1]
    l2 = dx * dx + dy * dy
    if l2 == 0.0:
        return math.hypot(x - p[0], y - p[1])
    t = min(max(((x - p[0]) * dx + (y - p[1]) * dy) / l2, 0.0), 1.0)
    return math.hypot(x - (p[0] + t * dx), y - (p[1] + t * dy))


def _Pieces(seq: List[int]) -> List[Tuple[int, int]]:
    """Список узлов кольца -> куски (a, b); подряд идущие одинаковые узлы схлопываются."""
    s: List[int] = []
    for k in seq:
        if not s or s[-1] != k:
            s.append(k)
    while len(s) > 1 and s[0] == s[-1]:
        s.pop()
    if len(s) < 2:
        return []
    return [(s[i], s[(i + 1) % len(s)]) for i in range(len(s))]


def _SplitSimple(path: List[int]) -> List[List[int]]:
    """Замкнутый маршрут -> простые кольца (расцепление в узлах, посещённых повторно)."""
    loops: List[List[int]] = []
    stack: List[int] = []
    pos: Dict[int, int] = {}
    for v in path:
        if v in pos:
            k = pos[v]
            loop = stack[k:]
            for w in stack[k + 1:]:
                del pos[w]
            del stack[k + 1:]
            if len(loop) >= 3:
                loops.append(loop)
        else:
            pos[v] = len(stack)
            stack.append(v)
    if len(stack) >= 3:
        loops.append(stack)
    return loops


def ClipEx(rings: List[Ring], clipper: ConvexClipper):
    """Возвращает (кольца результата, статистика)."""
    tol = EPS
    clean = [r for r in (DedupRing(r) for r in rings) if len(r) >= 3]
    stats = {"intersections": 0, "nodes": 0, "subject_pieces": 0, "clip_pieces": 0, "rings": 0}
    if not clean:
        return [], stats

    V = clipper.V
    m = len(V)
    nodes = _Nodes(tol)
    cid = [nodes.Get(*v) for v in V]
    sid = [[nodes.Get(*v) for v in r] for r in clean]
    cx0 = min(v[0] for v in V) - tol
    cx1 = max(v[0] for v in V) + tol
    cy0 = min(v[1] for v in V) - tol
    cy1 = max(v[1] for v in V) + tol

    s_ins: Dict[Tuple[int, int], List[Tuple[float, int]]] = {}
    c_ins: List[List[Tuple[float, int]]] = [[] for _ in range(m)]
    n_inter = 0
    for ri, r in enumerate(clean):
        n = len(r)
        for i in range(n):
            p, q = r[i], r[(i + 1) % n]
            if (max(p[0], q[0]) < cx0 or min(p[0], q[0]) > cx1 or
                    max(p[1], q[1]) < cy0 or min(p[1], q[1]) > cy1):
                continue
            for j in range(m):
                for t, u, pt in _Intersect(p, q, V[j], V[(j + 1) % m], tol):
                    k = nodes.Get(*pt)
                    s_ins.setdefault((ri, i), []).append((t, k))
                    c_ins[j].append((u, k))
                    n_inter += 1

    # самопересечения субъекта (и пересечения разных колец между собой): общие узлы на обоих рёбрах
    cand = []
    for ri, r in enumerate(clean):
        n = len(r)
        for i in range(n):
            p, q = r[i], r[(i + 1) % n]
            if (max(p[0], q[0]) < cx0 or min(p[0], q[0]) > cx1 or
                    max(p[1], q[1]) < cy0 or min(p[1], q[1]) > cy1):
                continue                                # вне окна — на результат не влияет
            cand.append((ri, i, n, p, q))
    for a in range(len(cand)):
        ri, i, n, p, q = cand[a]
        for b in range(a + 1, len(cand)):
            rj, j, m2, a2, b2 = cand[b]
            if ri == rj and (j == i + 1 or (i == 0 and j == n - 1)):
                continue                                # соседние рёбра: общая вершина уже узел
            if (max(p[0], q[0]) < min(a2[0], b2[0]) - tol or min(p[0], q[0]) > max(a2[0], b2[0]) + tol or
                    max(p[1], q[1]) < min(a2[1], b2[1]) - tol or min(p[1], q[1]) > max(a2[1], b2[1]) + tol):
                continue
            for t, u, pt in _Intersect(p, q, a2, b2, tol):
                k = nodes.Get(*pt)
                s_ins.setdefault((ri, i), []).append((t, k))
                s_ins.setdefault((rj, j), []).append((u, k))
                n_inter += 1
    stats["intersections"] = n_inter

    def InRegion(x: float, y: float) -> bool:
        inside = False
        for r in clean:
            if PointInRing(x, y, r):
                inside = not inside
        return inside

    pts = nodes.pts
    delta = max(1e-6 * clipper.scale, 10.0 * tol)
    kept: Dict[Tuple[int, int], int] = {}           # ребро -> чётность числа вхождений

    def Keep(a: int, b: int):
        key = (a, b) if a < b else (b, a)
        kept[key] = kept.get(key, 0) ^ 1

    # --- куски субъекта ---
    for ri, r in enumerate(clean):
        seq: List[int] = []
        for i in range(len(r)):
            seq.append(sid[ri][i])
            for _, k in sorted(s_ins.get((ri, i), [])):
                seq.append(k)
        for a, b in _Pieces(seq):
            mx, my = (pts[a][0] + pts[b][0]) * 0.5, (pts[a][1] + pts[b][1]) * 0.5
            if not clipper.Contains(mx, my, tol):
                continue
            dists = [abs(clipper.Dist(i, mx, my)) for i in range(m)]
            i_min = min(range(m), key=dists.__getitem__)
            if dists[i_min] <= tol:                 # лежит на границе окна
                nx, ny = clipper.N[i_min]
                if not InRegion(mx + nx * delta, my + ny * delta):
                    continue
            Keep(a, b)
            stats["subject_pieces"] += 1

    # --- куски отсекателя ---
    all_edges = [(r[i], r[(i + 1) % len(r)]) for r in clean for i in range(len(r))]
    seq = []
    for j in range(m):
        seq.append(cid[j])
        for _, k in sorted(c_ins[j]):
            seq.append(k)
    for a, b in _Pieces(seq):
        mx, my = (pts[a][0] + pts[b][0]) * 0.5, (pts[a][1] + pts[b][1]) * 0.5
        if any(_DistToSegment(mx, my, p, q) <= tol for p, q in all_edges):
            continue                                # совпадает с границей субъекта
        if InRegion(mx, my):
            Keep(a, b)
            stats["clip_pieces"] += 1

    # --- сшивание кусков в контуры ---
    adj: Dict[int, List[int]] = {}
    for (a, b), parity in kept.items():
        if parity:
            adj.setdefault(a, []).append(b)
            adj.setdefault(b, []).append(a)
    used = set()

    def EdgeKey(a, b):
        return (a, b) if a < b else (b, a)

    out: List[Ring] = []
    min_area = 1e-9 * max(clipper.scale, 1.0) ** 2
    for start in list(adj):
        while True:
            nxt = next((w for w in adj[start] if EdgeKey(start, w) not in used), None)
            if nxt is None:
                break
            path = [start, nxt]
            used.add(EdgeKey(start, nxt))
            prev, cur = start, nxt
            while cur != start:
                px, py = pts[prev]
                cx, cy = pts[cur]
                ix, iy = cx - px, cy - py
                best, best_ang = None, -10.0
                for w in adj[cur]:
                    if EdgeKey(cur, w) in used:
                        continue
                    ox, oy = pts[w][0] - cx, pts[w][1] - cy
                    ang = math.atan2(ix * oy - iy * ox, ix * ox + iy * oy)
                    if ang > best_ang:
                        best, best_ang = w, ang
                if best is None:
                    break
                used.add(EdgeKey(cur, best))
                path.append(best)
                prev, cur = cur, best
            if cur != start:
                continue                            # разомкнутая цепочка (численный артефакт) — отбрасываем
            for loop in _SplitSimple(path[:-1]):
                ring = [pts[k] for k in loop]
                if abs(SignedArea(ring)) > min_area:
                    out.append(ring)
    stats["nodes"] = len(pts)
    stats["rings"] = len(out)
    return out, stats


def Clip(rings: List[Ring], clipper: ConvexClipper) -> List[Ring]:
    return ClipEx(rings, clipper)[0]
