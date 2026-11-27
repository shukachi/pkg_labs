"""Генераторы больших наборов отрезков. Область данных — квадрат [0, size]^2."""
from typing import Tuple

import numpy as np

Arrays = Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]


def _FromStartsAndVectors(x, y, length, ang, size):
    x2 = np.clip(x + length * np.cos(ang), 0.0, size)
    y2 = np.clip(y + length * np.sin(ang), 0.0, size)
    return x, y, x2, y2


def Uniform(n: int, size: float = 1000.0, mean_len: float = 8.0, long_frac: float = 0.01,
            seed: int = 0) -> Arrays:
    """Равномерно по области; доля long_frac отрезков в ~30 раз длиннее (они живут в верхних узлах дерева)."""
    rng = np.random.default_rng(seed)
    x = rng.uniform(0, size, n)
    y = rng.uniform(0, size, n)
    length = rng.exponential(mean_len, n)
    long = rng.random(n) < long_frac
    length[long] *= 30.0
    return _FromStartsAndVectors(x, y, length, rng.uniform(0, 2 * np.pi, n), size)


def Clustered(n: int, size: float = 1000.0, clusters: int = 40, sigma_frac: float = 0.03,
              mean_len: float = 8.0, long_frac: float = 0.01, seed: int = 0) -> Arrays:
    """Гауссовы кластеры: плотность сильно неравномерна (пустые области + очень плотные пятна)."""
    rng = np.random.default_rng(seed)
    centers = rng.uniform(0.05 * size, 0.95 * size, (clusters, 2))
    which = rng.integers(0, clusters, n)
    x = np.clip(centers[which, 0] + rng.normal(0, sigma_frac * size, n), 0, size)
    y = np.clip(centers[which, 1] + rng.normal(0, sigma_frac * size, n), 0, size)
    length = rng.exponential(mean_len, n)
    long = rng.random(n) < long_frac
    length[long] *= 30.0
    return _FromStartsAndVectors(x, y, length, rng.uniform(0, 2 * np.pi, n), size)


def Generate(kind: str, n: int, size: float = 1000.0, seed: int = 0, **kw) -> Arrays:
    if kind == "uniform":
        return Uniform(n, size, seed=seed, **kw)
    if kind == "clustered":
        return Clustered(n, size, seed=seed, **kw)
    raise ValueError(f"Неизвестный тип данных: {kind}")


def RandomCoords(k: int, rng: np.random.Generator, size: float = 1000.0, mean_len: float = 8.0):
    """k новых случайных отрезков как массив 4 x k (для имитации потока обновлений)."""
    x = rng.uniform(0, size, k)
    y = rng.uniform(0, size, k)
    a = _FromStartsAndVectors(x, y, rng.exponential(mean_len, k), rng.uniform(0, 2 * np.pi, k), size)
    return np.vstack(a)
