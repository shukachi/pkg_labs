"""
GridPainter - UI component that renders VirtualGrid data as enlarged pixels on screen.

The painter only READS the virtual raster; algorithms never touch the canvas.
Only the visible part of the raster is rendered (one PhotoImage, zoomed by an integer
factor), so scales up to 32x stay fast. Rulers stay glued to the top and the left edge:
  * X axis is on TOP, Y axis on the LEFT, the origin (0, 0) is the top-left corner,
    Y grows downwards (as array indices grid[y][x]).
  * Pixel (x, y) is the square cell [x, x+1) x [y, y+1); tick labels sit at the
    left / top border of the cell. Hovering a cell highlights it.
White background, black pixels (grey levels are the intensities from the Wu algorithm).
"""
import tkinter as tk
from tkinter import ttk
import numpy as np
from VirtualGrid import VirtualGrid


class GridPainter:
    """Tkinter Canvas component that renders the virtual grid."""

    MARGIN = 30  # ruler thickness in screen pixels

    def __init__(self, parent: tk.Widget, grid: VirtualGrid, pixel_size: int = 2, on_hover=None):
        self.grid = grid
        self.pixel_size = max(1, int(pixel_size))
        self.on_hover = on_hover  # callback(x, y, value) or (None, None, None) on leave
        self.show_grid_lines = True
        self._img = None
        self._job = None
        self._region = None
        self._last_view = None

        self.frame = ttk.Frame(parent)
        self.frame.pack(fill=tk.BOTH, expand=True)
        self.canvas = tk.Canvas(self.frame, bg="white", highlightthickness=1,
                                highlightbackground="gray")
        self.vsb = ttk.Scrollbar(self.frame, orient=tk.VERTICAL, command=self.canvas.yview)
        self.hsb = ttk.Scrollbar(self.frame, orient=tk.HORIZONTAL, command=self.canvas.xview)
        self.canvas.configure(yscrollcommand=self._on_yscroll, xscrollcommand=self._on_xscroll)
        self.canvas.grid(row=0, column=0, sticky="nsew")
        self.vsb.grid(row=0, column=1, sticky="ns")
        self.hsb.grid(row=1, column=0, sticky="ew")
        self.frame.grid_rowconfigure(0, weight=1)
        self.frame.grid_columnconfigure(0, weight=1)

        self.canvas.bind("<Configure>", lambda e: self._schedule())
        self.canvas.bind("<Motion>", self._on_motion)
        self.canvas.bind("<Leave>", self._on_leave)
        self.canvas.bind("<MouseWheel>", self._on_wheel)
        self.canvas.bind("<Shift-MouseWheel>", self._on_shift_wheel)

        self.draw()

    # ---- public API -------------------------------------------------------
    def set_scale(self, pixel_size: int) -> None:
        self.pixel_size = max(1, int(pixel_size))
        self.draw()

    def toggle_grid_lines(self) -> None:
        self.show_grid_lines = not self.show_grid_lines
        self.draw()

    def cell_at(self, event):
        """Grid cell (x, y) under a mouse event, or None outside the raster."""
        s = self.pixel_size
        x = int((self.canvas.canvasx(event.x) - self.MARGIN) // s)
        y = int((self.canvas.canvasy(event.y) - self.MARGIN) // s)
        if 0 <= x < self.grid.Width and 0 <= y < self.grid.Height:
            return x, y
        return None

    # ---- scrolling / redraw scheduling -----------------------------------
    def _on_yscroll(self, lo, hi):
        self.vsb.set(lo, hi)
        self._schedule()

    def _on_xscroll(self, lo, hi):
        self.hsb.set(lo, hi)
        self._schedule()

    def _on_wheel(self, e):
        self.canvas.yview_scroll(-1 if e.delta > 0 else 1, "units")

    def _on_shift_wheel(self, e):
        self.canvas.xview_scroll(-1 if e.delta > 0 else 1, "units")

    def _schedule(self):
        if self._job is None:
            self._job = self.canvas.after_idle(self._maybe_draw)

    def _view(self):
        c = self.canvas
        return (round(c.canvasx(0)), round(c.canvasy(0)), c.winfo_width(), c.winfo_height())

    def _maybe_draw(self):
        self._job = None
        if self._view() != self._last_view:
            self.draw()

    # ---- hover ------------------------------------------------------------
    def _on_motion(self, event):
        cell = self.cell_at(event)
        self.canvas.delete("hover")
        if cell is None:
            if self.on_hover:
                self.on_hover(None, None, None)
            return
        x, y = cell
        s, M = self.pixel_size, self.MARGIN
        self.canvas.create_rectangle(M + x * s, M + y * s, M + (x + 1) * s, M + (y + 1) * s,
                                     outline="red", width=2, tags="hover")
        if self.on_hover:
            self.on_hover(x, y, self.grid.GetPixel(x, y))

    def _on_leave(self, event):
        self.canvas.delete("hover")
        if self.on_hover:
            self.on_hover(None, None, None)

    # ---- rendering --------------------------------------------------------
    @staticmethod
    def _tick_step(scale: int) -> int:
        for n in (1, 2, 5, 10, 20, 50, 100, 200, 500):
            if n * scale >= 36:
                return n
        return 500

    def draw(self) -> None:
        """Render the visible part of the virtual grid on the canvas."""
        c = self.canvas
        W, H = self.grid.Width, self.grid.Height
        s, M = self.pixel_size, self.MARGIN

        region = (0, 0, M + W * s + 10, M + H * s + 10)
        if region != self._region:
            c.configure(scrollregion=region)
            self._region = region
        c.delete("all")

        vx0, vy0, vw, vh = c.canvasx(0), c.canvasy(0), max(c.winfo_width(), 300), max(c.winfo_height(), 200)

        # visible cell range
        cx0 = max(0, int((vx0 - M) // s))
        cy0 = max(0, int((vy0 - M) // s))
        cx1 = min(W, int((vx0 + vw - M) // s) + 2)
        cy1 = min(H, int((vy0 + vh - M) // s) + 2)

        if cx1 > cx0 and cy1 > cy0:
            rows = [row[cx0:cx1] for row in self.grid.grid[cy0:cy1]]
            arr = np.ascontiguousarray(255 - np.array(rows, dtype=np.uint8))
            ppm = b"P5 %d %d 255\n" % (cx1 - cx0, cy1 - cy0) + arr.tobytes()
            self._img = tk.PhotoImage(data=ppm, format="PPM").zoom(s, s)
            c.create_image(M + cx0 * s, M + cy0 * s, image=self._img, anchor="nw", tags="pixels")

            if self.show_grid_lines and s >= 6:
                top, bottom = M + cy0 * s, M + cy1 * s
                left, right = M + cx0 * s, M + cx1 * s
                for x in range(cx0, cx1 + 1):
                    c.create_line(M + x * s, top, M + x * s, bottom, fill="#d8d8d8", tags="gridline")
                for y in range(cy0, cy1 + 1):
                    c.create_line(left, M + y * s, right, M + y * s, fill="#d8d8d8", tags="gridline")

        c.create_rectangle(M, M, M + W * s, M + H * s, outline="#808080", tags="frame")

        # rulers (always at the visible edges)
        c.create_rectangle(vx0, vy0, vx0 + vw, vy0 + M, fill="#f4f4f4", outline="", tags="ruler")
        c.create_rectangle(vx0, vy0, vx0 + M, vy0 + vh, fill="#f4f4f4", outline="", tags="ruler")
        step = self._tick_step(s)
        x = ((cx0 + step - 1) // step) * step
        while x <= min(cx1, W):
            xp = M + x * s
            if xp >= vx0 + M - 1:
                c.create_line(xp, vy0 + M - 6, xp, vy0 + M, fill="black", tags="ruler")
                c.create_text(xp + 2, vy0 + M - 15, text=str(x), anchor="w",
                              font=("Arial", 8), tags="ruler")
            x += step
        y = ((cy0 + step - 1) // step) * step
        while y <= min(cy1, H):
            yp = M + y * s
            if yp >= vy0 + M - 1:
                c.create_line(vx0 + M - 6, yp, vx0 + M, yp, fill="black", tags="ruler")
                c.create_text(vx0 + M - 8, yp + 2, text=str(y), anchor="ne",
                              font=("Arial", 8), tags="ruler")
            y += step
        c.create_rectangle(vx0, vy0, vx0 + M, vy0 + M, fill="#e6e6e6", outline="", tags="ruler")
        c.create_text(vx0 + M / 2, vy0 + M / 2, text="x→\ny↓", font=("Arial", 7), tags="ruler")
        c.create_line(vx0 + M, vy0 + M, vx0 + vw, vy0 + M, fill="#808080", tags="ruler")
        c.create_line(vx0 + M, vy0 + M, vx0 + M, vy0 + vh, fill="#808080", tags="ruler")

        self._last_view = self._view()
