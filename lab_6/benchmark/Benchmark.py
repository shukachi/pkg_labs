import json
import os
import statistics
import sys
import time

from core import Mat4
from ui.PerspectiveView import RenderFrame
from ui.Scene import Scene

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REP = os.path.join(HERE, "report")


class _Headless(Scene):
    pass


def Median(fn, reps):
    ts = []
    for _ in range(reps):
        t = time.perf_counter()
        fn()
        ts.append((time.perf_counter() - t) * 1000.0)
    return statistics.median(ts)


def Main(quick=False):
    reps = 3 if quick else 7
    sc = _Headless()
    out = {"layers": [], "resolution": [], "mode": [], "note": "медиана по %d кадрам, мс" % reps}

    for L in ((1, 5) if quick else (1, 2, 5, 10, 20, 40)):
        sc.Generate(7, L)
        sc.mode = "solid"
        out["layers"].append({"layers": L, "triangles": len(sc.mesh.Triangles),
                              "ms": round(Median(lambda: RenderFrame(sc, 640, 480), reps), 1)})

    sc.Generate(7, 5)
    for w, h in (((320, 240), (640, 480)) if quick else ((320, 240), (640, 480), (960, 720), (1280, 960))):
        out["resolution"].append({"w": w, "h": h, "ms": round(Median(lambda: RenderFrame(sc, w, h), reps), 1)})

    for mode in ("wire", "bfc", "solid"):
        sc.mode = mode
        out["mode"].append({"mode": mode, "ms": round(Median(lambda: RenderFrame(sc, 640, 480), reps), 1)})

    sc.mode = "solid"
    sc.Generate(7, 5)
    out["drag_half_res_ms"] = round(Median(lambda: RenderFrame(sc, 640, 480, 2), reps), 1)
    out["full_res_ms"] = round(Median(lambda: RenderFrame(sc, 640, 480, 1), reps), 1)

    os.makedirs(REP, exist_ok=True)
    with open(os.path.join(REP, "data.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print(json.dumps(out, ensure_ascii=True, indent=2))


if __name__ == "__main__":
    Main("--quick" in sys.argv)
