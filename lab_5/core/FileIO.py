"""Формат входного файла из ТЗ:

    n
    X1_1 Y1_1 X2_1 Y2_1
    ...
    X1_n Y1_n X2_n Y2_n
    Xmin Ymin Xmax Ymax
"""
from typing import List, Tuple

from core.Geometry import Rect, Segment


def ParseText(text: str) -> Tuple[List[Segment], Rect]:
    tokens = text.replace(",", " ").split()
    if not tokens:
        raise ValueError("Файл пуст")
    try:
        n = int(tokens[0])
    except ValueError:
        raise ValueError(f"Первая строка должна содержать число отрезков, получено '{tokens[0]}'")
    if n < 0:
        raise ValueError("Число отрезков не может быть отрицательным")
    need = 1 + 4 * n + 4
    if len(tokens) < need:
        raise ValueError(f"Ожидалось {need} значений (n={n}), найдено {len(tokens)}")
    try:
        nums = [float(t) for t in tokens[1:need]]
    except ValueError as e:
        raise ValueError(f"Некорректное число в файле: {e}")
    segments = [tuple(nums[4 * i:4 * i + 4]) for i in range(n)]
    xa, ya, xb, yb = nums[4 * n:4 * n + 4]
    return segments, Rect.Normalized(xa, ya, xb, yb)


def LoadFile(path: str) -> Tuple[List[Segment], Rect]:
    with open(path, "r", encoding="utf-8") as f:
        return ParseText(f.read())


def FormatText(segments, rect: Rect) -> str:
    lines = [str(len(segments))]
    for s in segments:
        lines.append(" ".join(repr(float(v)) for v in s))
    lines.append(" ".join(repr(float(v)) for v in (rect.xmin, rect.ymin, rect.xmax, rect.ymax)))
    return "\n".join(lines) + "\n"


def SaveFile(path: str, segments, rect: Rect) -> None:
    with open(path, "w", encoding="utf-8") as f:
        f.write(FormatText(segments, rect))


# ---------- формат для многоугольников (расширение формата ТЗ) ----------
#   polygons k
#   n x1 y1 x2 y2 ... xn yn      (k строк — кольца: внешний контур, дыры, ...)
#   Xmin Ymin Xmax Ymax
def ParsePolygons(text: str):
    tokens = text.replace(",", " ").split()
    if len(tokens) < 2 or tokens[0].lower() != "polygons":
        raise ValueError("Файл многоугольников должен начинаться со слова 'polygons' и числа колец")
    try:
        k = int(tokens[1])
        pos = 2
        rings = []
        for _ in range(k):
            n = int(tokens[pos])
            pos += 1
            nums = [float(t) for t in tokens[pos:pos + 2 * n]]
            if len(nums) < 2 * n:
                raise ValueError("Не хватает координат кольца")
            rings.append([(nums[2 * i], nums[2 * i + 1]) for i in range(n)])
            pos += 2 * n
        w = [float(t) for t in tokens[pos:pos + 4]]
        if len(w) < 4:
            raise ValueError("Не хватает координат окна")
    except (ValueError, IndexError) as e:
        raise ValueError(f"Ошибка формата многоугольников: {e}")
    return rings, Rect.Normalized(*w)


def FormatPolygons(rings, rect: Rect) -> str:
    lines = ["polygons %d" % len(rings)]
    for r in rings:
        lines.append(str(len(r)) + " " + " ".join(f"{repr(float(x))} {repr(float(y))}" for x, y in r))
    lines.append(" ".join(repr(float(v)) for v in (rect.xmin, rect.ymin, rect.xmax, rect.ymax)))
    return "\n".join(lines) + "\n"


def LoadAny(path: str):
    """('segments', segs, rect) или ('polygons', rings, rect) — по первому слову файла."""
    with open(path, "r", encoding="utf-8") as f:
        text = f.read()
    if text.lstrip().lower().startswith("polygons"):
        rings, rect = ParsePolygons(text)
        return "polygons", rings, rect
    segs, rect = ParseText(text)
    return "segments", segs, rect
