"""Растровая отрисовка областей с дырами (tk create_polygon дыры не умеет)."""
from typing import List, Tuple

from PIL import Image, ImageChops, ImageDraw


def HexToRgb(color: str) -> Tuple[int, int, int]:
    color = color.lstrip("#")
    return int(color[0:2], 16), int(color[2:4], 16), int(color[4:6], 16)


def FillRings(rings: List[list], view, color: str, alpha: int, size: Tuple[int, int]):
    """RGBA-слой размера size: область колец по правилу чётности (XOR масок колец) цветом color."""
    w, h = size
    mask = Image.new("1", (w, h), 0)
    for ring in rings:
        if len(ring) < 3:
            continue
        layer = Image.new("1", (w, h), 0)
        pts = [view.W2S(x, y) for x, y in ring]
        ImageDraw.Draw(layer).polygon(pts, fill=1)
        mask = ImageChops.logical_xor(mask, layer)
    r, g, b = HexToRgb(color)
    out = Image.new("RGBA", (w, h), (r, g, b, 0))
    out.paste(Image.new("RGBA", (w, h), (r, g, b, alpha)), (0, 0), mask)
    return out
