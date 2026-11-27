"""Quadtree на массивах (без объектов-узлов), сортировка по кривой Мортона.

Построение
  * Корень — квадрат, накрывающий все данные. Отрезок кладётся в САМЫЙ ГЛУБОКИЙ узел
    (глубина <= max_depth), целиком содержащий его габарит; дублей нет.
  * Ключ отрезка = morton(начало ячейки) * 16 + глубина. Сортировка по ключу даёт обход
    в прямом порядке: поддерево любого узла — непрерывный диапазон индексов, его границы
    находятся двоичным поиском (searchsorted).
Запрос окна (по уровням, векторно)
  * ячейка вне окна — пропуск (всё поддерево);
  * ячейка целиком внутри окна — весь диапазон поддерева принимается без отсечения (O(1) на кластер);
  * ячейка пересекает границу — её собственные отрезки идут на AABB-префильтр + Лианг–Барски,
    а в детей спускаемся только если в их поддеревьях есть отрезки.
Динамика: Update() переносит изменённые отрезки в небольшой буфер «дельта» (старые помечаются
мёртвыми); буфер отсекается перебором, при переполнении — Rebuild().
"""
import time
from typing import Dict, Optional

import numpy as np

from algorithms.AabbPrefilter import ClipAll
from core.Eps import EPS
from core.Geometry import Rect

MAX_DEPTH_LIMIT = 15


def _Spread(v: np.ndarray) -> np.ndarray:
    v = v.astype(np.uint64)
    v = (v | (v << np.uint64(16))) & np.uint64(0x0000FFFF0000FFFF)
    v = (v | (v << np.uint64(8))) & np.uint64(0x00FF00FF00FF00FF)
    v = (v | (v << np.uint64(4))) & np.uint64(0x0F0F0F0F0F0F0F0F)
    v = (v | (v << np.uint64(2))) & np.uint64(0x3333333333333333)
    v = (v | (v << np.uint64(1))) & np.uint64(0x5555555555555555)
    return v


def _Morton(cx: np.ndarray, cy: np.ndarray) -> np.ndarray:
    return (_Spread(cx) | (_Spread(cy) << np.uint64(1))).astype(np.int64)


def RangesToIndex(lo: np.ndarray, hi: np.ndarray) -> np.ndarray:
    ln = hi - lo
    tot = int(ln.sum())
    if tot == 0:
        return np.empty(0, dtype=np.int64)
    starts = np.cumsum(ln) - ln
    return np.arange(tot, dtype=np.int64) + np.repeat(lo - starts, ln)


def _MergeRanges(lo: np.ndarray, hi: np.ndarray):
    if lo.size <= 1:
        return lo, hi
    o = np.argsort(lo, kind="stable")
    lo, hi = lo[o], hi[o]
    starts = np.flatnonzero(np.r_[True, lo[1:] != hi[:-1]])
    ends = np.r_[starts[1:] - 1, lo.size - 1]
    return lo[starts], hi[ends]


class Quadtree:
    def __init__(self, x1, y1, x2, y2, max_depth: int = 8, ids: Optional[np.ndarray] = None):
        self.D = int(min(max(max_depth, 0), MAX_DEPTH_LIMIT))
        n = x1.shape[0]
        t0 = time.perf_counter()
        bx0, bx1 = np.minimum(x1, x2), np.maximum(x1, x2)
        by0, by1 = np.minimum(y1, y2), np.maximum(y1, y2)
        if n:
            self.X0, self.Y0 = float(bx0.min()), float(by0.min())
            span = max(float(bx1.max()) - self.X0, float(by1.max()) - self.Y0, 1e-9)
        else:
            self.X0 = self.Y0 = 0.0
            span = 1.0
        self.S = span * (1.0 + 1e-9)

        depth = np.zeros(n, dtype=np.int64)
        cxs = np.zeros(n, dtype=np.int64)
        cys = np.zeros(n, dtype=np.int64)
        rem = np.arange(n)
        for d in range(self.D, -1, -1):
            if rem.size == 0:
                break
            ncell = 1 << d
            inv = ncell / self.S
            ix0 = np.clip(np.floor((bx0[rem] - self.X0) * inv), 0, ncell - 1).astype(np.int64)
            ix1 = np.clip(np.floor((bx1[rem] - self.X0) * inv), 0, ncell - 1).astype(np.int64)
            iy0 = np.clip(np.floor((by0[rem] - self.Y0) * inv), 0, ncell - 1).astype(np.int64)
            iy1 = np.clip(np.floor((by1[rem] - self.Y0) * inv), 0, ncell - 1).astype(np.int64)
            ok = (ix0 == ix1) & (iy0 == iy1)
            sel = rem[ok]
            depth[sel], cxs[sel], cys[sel] = d, ix0[ok], iy0[ok]
            rem = rem[~ok]

        sh = self.D - depth
        keys = _Morton(cxs << sh, cys << sh) * 16 + depth
        order = np.argsort(keys, kind="stable")
        self.ks = keys[order]
        self.x1, self.y1, self.x2, self.y2 = x1[order], y1[order], x2[order], y2[order]
        base = np.arange(n) if ids is None else ids
        self.ids = base[order]
        self.n = n
        self.dead = np.zeros(n, dtype=bool)
        self.n_dead = 0
        self.dslot = np.full(n, -1, dtype=np.int64)
        self.dpos = np.empty(0, dtype=np.int64)
        self.dcoord = np.empty((4, 0))
        self.build_ms = (time.perf_counter() - t0) * 1000.0

    # ---------------------------------------------------------------- обход
    def _Traverse(self, rect: Rect):
        D = self.D
        cx = np.zeros(1, dtype=np.int64)
        cy = np.zeros(1, dtype=np.int64)
        fl, fh, ol, oh = [], [], [], []
        visited = 0
        for d in range(D + 1):
            if cx.size == 0:
                break
            sh = D - d
            m0 = _Morton(cx << sh, cy << sh)
            span = np.int64(1) << (2 * sh)
            # поддерево ячейки глубины d: ключи [m0*16 + d, (m0+span)*16). Нижняя граница именно
            # m0*16 + d, иначе в диапазон попадут отрезки предков с тем же началом ячейки.
            lo = np.searchsorted(self.ks, m0 * 16 + d, "left")
            hi = np.searchsorted(self.ks, (m0 + span) * 16, "left")
            nz = hi > lo
            cx, cy, m0, lo, hi = cx[nz], cy[nz], m0[nz], lo[nz], hi[nz]
            if cx.size == 0:
                break
            s = self.S / (1 << d)
            x0 = self.X0 + cx * s
            y0 = self.Y0 + cy * s
            disjoint = ((x0 + s < rect.xmin - EPS) | (x0 > rect.xmax + EPS) |
                        (y0 + s < rect.ymin - EPS) | (y0 > rect.ymax + EPS))
            inside = ((x0 >= rect.xmin) & (x0 + s <= rect.xmax) &
                      (y0 >= rect.ymin) & (y0 + s <= rect.ymax))
            visited += cx.size
            full = inside & ~disjoint
            if full.any():
                fl.append(lo[full])
                fh.append(hi[full])
            part = ~(inside | disjoint)
            cx, cy, m0 = cx[part], cy[part], m0[part]
            if cx.size == 0:
                break
            key = m0 * 16 + d
            a = np.searchsorted(self.ks, key, "left")
            b = np.searchsorted(self.ks, key, "right")
            has = b > a
            if has.any():
                ol.append(a[has])
                oh.append(b[has])
            if d == D:
                break
            cx2, cy2 = cx * 2, cy * 2
            cx = np.concatenate([cx2, cx2 + 1, cx2, cx2 + 1])
            cy = np.concatenate([cy2, cy2, cy2 + 1, cy2 + 1])
        empty = np.empty(0, dtype=np.int64)
        cat = lambda L: np.concatenate(L) if L else empty
        return cat(fl), cat(fh), cat(ol), cat(oh), visited

    # ---------------------------------------------------------------- запрос
    def Query(self, rect: Rect, want_ids: bool = False):
        """Возвращает (cx1, cy1, cx2, cy2, ids|None, stats)."""
        t0 = time.perf_counter()
        fl, fh, ol, oh, visited = self._Traverse(rect)
        t1 = time.perf_counter()
        fl, fh = _MergeRanges(fl, fh)
        parts = []              # кортежи (x1, y1, x2, y2, ids|None)
        n_full = 0

        if fl.size:
            if self.n_dead == 0:
                arrs = [self.x1, self.y1, self.x2, self.y2]
                if fl.size == 1:
                    cols = [a[fl[0]:fh[0]] for a in arrs]
                    ids = self.ids[fl[0]:fh[0]] if want_ids else None
                else:
                    cols = [np.concatenate([a[l:h] for l, h in zip(fl, fh)]) for a in arrs]
                    ids = np.concatenate([self.ids[l:h] for l, h in zip(fl, fh)]) if want_ids else None
                n_full = cols[0].shape[0]
            else:
                idx = RangesToIndex(fl, fh)
                idx = idx[~self.dead[idx]]
                cols = [self.x1[idx], self.y1[idx], self.x2[idx], self.y2[idx]]
                ids = self.ids[idx] if want_ids else None
                n_full = idx.size
            parts.append((*cols, ids))

        n_cand = n_rest = 0
        if ol.size:
            idx = RangesToIndex(ol, oh)
            if self.n_dead:
                idx = idx[~self.dead[idx]]
            n_cand = idx.size
            if n_cand:
                a, b, c, d, sel, st = ClipAll(self.x1[idx], self.y1[idx], self.x2[idx], self.y2[idx], rect)
                n_rest = st["rest"]
                parts.append((a, b, c, d, self.ids[idx[sel]] if want_ids else None))

        n_delta = self.dcoord.shape[1]
        if n_delta:
            dc = self.dcoord
            a, b, c, d, sel, _ = ClipAll(dc[0], dc[1], dc[2], dc[3], rect)
            parts.append((a, b, c, d, self.ids[self.dpos[sel]] if want_ids else None))

        if parts:
            out = [np.concatenate([p[i] for p in parts]) for i in range(4)]
            ids = np.concatenate([p[4] for p in parts]) if want_ids else None
        else:
            out = [np.empty(0)] * 4
            ids = np.empty(0, dtype=np.int64) if want_ids else None
        t2 = time.perf_counter()
        stats: Dict[str, float] = {
            "visited_nodes": visited, "n_full": n_full, "n_candidates": n_cand, "n_rest": n_rest,
            "n_delta": n_delta, "visible": out[0].shape[0],
            "t_traverse_ms": (t1 - t0) * 1000.0, "t_clip_ms": (t2 - t1) * 1000.0,
        }
        return out[0], out[1], out[2], out[3], ids, stats

    # ---------------------------------------------------------------- динамика
    def Update(self, pos: np.ndarray, coords: np.ndarray) -> None:
        """Заменяет отрезки на отсортированных позициях pos (уникальные) значениями coords (4 x k)."""
        pos = np.asarray(pos, dtype=np.int64)
        slots = self.dslot[pos]
        new = slots < 0
        k_new = int(new.sum())
        if k_new:
            base = self.dpos.size
            self.dslot[pos[new]] = np.arange(base, base + k_new)
            self.dpos = np.concatenate([self.dpos, pos[new]])
            self.dcoord = np.concatenate([self.dcoord, np.zeros((4, k_new))], axis=1)
            self.dead[pos[new]] = True
            self.n_dead += k_new
            slots = self.dslot[pos]
        self.dcoord[:, slots] = coords

    def Rebuild(self, max_depth: Optional[int] = None) -> "Quadtree":
        x1, y1, x2, y2 = self.x1.copy(), self.y1.copy(), self.x2.copy(), self.y2.copy()
        if self.dpos.size:
            x1[self.dpos], y1[self.dpos] = self.dcoord[0], self.dcoord[1]
            x2[self.dpos], y2[self.dpos] = self.dcoord[2], self.dcoord[3]
        return Quadtree(x1, y1, x2, y2, self.D if max_depth is None else max_depth, ids=self.ids)
