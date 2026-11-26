# main.py - Lab 4: Rasterization Algorithms Application

import sys
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog
import numpy as np
import math
from algorithms.RasterEngine import RasterEngine, IRasterTarget
from algorithms.CastlePitway import CastlePitway
from VirtualGrid import VirtualGrid
from benchmark.Benchmark import Benchmark, GenerateSunPattern
from ui.GridPainter import GridPainter

class RasterizationApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Rasterization Algorithms Lab 4")
        self.root.geometry("1400x900")

        # Grid parameters
        self.grid_width = 500
        self.grid_height = 500
        self.pixel_size = 4  # 500 * 4 = 2000px canvas (scrollable)

        # Current grid
        self.grid = VirtualGrid(self.grid_width, self.grid_height)

        # Algorithm selection
        self.algorithm = tk.StringVar(value="Bresenham")

        # UI components
        self.grid_painter = None
        self.current_target = None
        self.benchmark = None

        self.create_menu()
        self.create_toolbar()
        self.create_main_panel()
        self.create_status_bar()

        # Initialize benchmark
        self.benchmark = Benchmark(self.grid)

        # Initial draw
        self.refresh_grid()

    def create_menu(self):
        menubar = tk.Menu(self.root)
        self.root.config(menu=menubar)

        file_menu = tk.Menu(menubar, tearoff=0)
        file_menu.add_command(label="Load Grid Image...", command=self.load_grid_image)
        file_menu.add_command(label="Clear Grid", command=self.clear_grid)
        file_menu.add_command(label="Save Grid Image...", command=self.save_grid_image)
        menubar.add_cascade(label="File", menu=file_menu)

        help_menu = tk.Menu(menubar, tearoff=0)
        help_menu.add_command(label="About", command=self.show_about)
        menubar.add_cascade(label="Help", menu=help_menu)

    def create_toolbar(self):
        toolbar = ttk.Frame(self.root)
        toolbar.pack(fill=tk.X, padx=10, pady=5)

        ttk.Label(toolbar, text="Algorithm:").pack(side=tk.LEFT, padx=5)

        algorithms = ["Step", "DDA", "Bresenham", "Wu"]
        for algo in algorithms:
            ttk.Radiobutton(toolbar, text=algo, variable=self.algorithm,
                            value=algo, command=self.on_algorithm_change).pack(side=tk.LEFT)

        ttk.Button(toolbar, text="Draw Line", command=self.draw_line).pack(side=tk.LEFT, padx=10)
        ttk.Button(toolbar, text="Draw Circle", command=self.draw_circle).pack(side=tk.LEFT, padx=5)
        ttk.Button(toolbar, text="Draw Sun Pattern", command=self.draw_sun).pack(side=tk.LEFT, padx=5)
        ttk.Button(toolbar, text="Run Stress Test", command=self.run_benchmark).pack(side=tk.LEFT, padx=5)
        ttk.Button(toolbar, text="Clear", command=self.clear_grid).pack(side=tk.LEFT, padx=5)

        ttk.Label(toolbar, text="Scale:").pack(side=tk.RIGHT, padx=10)
        self.scale_var = tk.DoubleVar(value=self.pixel_size)
        self._scale_job = None
        ttk.Scale(toolbar, from_=1, to=32, variable=self.scale_var, orient=tk.HORIZONTAL,
                  command=lambda v: self.update_scale(v)).pack(side=tk.RIGHT, fill=tk.X, expand=True, padx=10)

    def create_main_panel(self):
        main_frame = ttk.Frame(self.root)
        main_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)

        # Left: grid display
        left_frame = ttk.LabelFrame(main_frame, text="Virtual Grid (Raster)")
        left_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=5)

        # GridPainter: draws the virtual raster (read-only) with rulers
        self.grid_painter = GridPainter(left_frame, self.grid, self.pixel_size, on_hover=self.on_hover)
        self.canvas = self.grid_painter.canvas

        # Right: controls panel
        right_frame = ttk.Frame(main_frame)
        right_frame.pack(side=tk.RIGHT, fill=tk.Y, padx=5)

        # Line controls
        line_frame = ttk.LabelFrame(right_frame, text="Line Drawing")
        line_frame.pack(fill=tk.X, pady=5)

        ttk.Label(line_frame, text="Line Start (x, y):").pack(anchor=tk.W)
        self.line_start_var = tk.StringVar(value="10, 10")
        ttk.Entry(line_frame, textvariable=self.line_start_var, width=10).pack(anchor=tk.W)

        ttk.Label(line_frame, text="Line End (x, y):").pack(anchor=tk.W)
        self.line_end_var = tk.StringVar(value="100, 100")
        ttk.Entry(line_frame, textvariable=self.line_end_var, width=10).pack(anchor=tk.W)

        ttk.Button(line_frame, text="Draw Line", command=self.draw_line).pack(pady=5)

        # Circle controls
        circle_frame = ttk.LabelFrame(right_frame, text="Circle Drawing")
        circle_frame.pack(fill=tk.X, pady=5)

        ttk.Label(circle_frame, text="Center (x, y):").pack(anchor=tk.W)
        self.circle_center_var = tk.StringVar(value="250, 250")
        ttk.Entry(circle_frame, textvariable=self.circle_center_var, width=10).pack(anchor=tk.W)

        ttk.Label(circle_frame, text="Radius:").pack(anchor=tk.W)
        self.circle_radius_var = tk.IntVar(value=50)
        ttk.Spinbox(circle_frame, from_=1, to=500, textvariable=self.circle_radius_var, width=10).pack(anchor=tk.W)

        ttk.Button(circle_frame, text="Draw Circle", command=self.draw_circle).pack(pady=5)

        # Castle-Pitteway (ellipse / arc) controls
        cp_frame = ttk.LabelFrame(right_frame, text="Castle-Pitteway (ellipse / arc)")
        cp_frame.pack(fill=tk.X, pady=5)
        ttk.Label(cp_frame, text="Center (x, y):").pack(anchor=tk.W)
        self.cp_center_var = tk.StringVar(value="250, 250")
        ttk.Entry(cp_frame, textvariable=self.cp_center_var, width=10).pack(anchor=tk.W)
        ttk.Label(cp_frame, text="Radii (rx, ry):").pack(anchor=tk.W)
        self.cp_radii_var = tk.StringVar(value="120, 60")
        ttk.Entry(cp_frame, textvariable=self.cp_radii_var, width=10).pack(anchor=tk.W)
        ttk.Label(cp_frame, text="Arc angles, deg (start, end):").pack(anchor=tk.W)
        self.cp_angles_var = tk.StringVar(value="0, 360")
        ttk.Entry(cp_frame, textvariable=self.cp_angles_var, width=10).pack(anchor=tk.W)
        ttk.Button(cp_frame, text="Draw Ellipse / Arc", command=self.draw_castle_pitway).pack(pady=5)

        # Info panel: how integer coordinates map to the discrete grid
        info_frame = ttk.LabelFrame(right_frame, text="Grid Info")
        info_frame.pack(fill=tk.X, pady=5)
        self.info_label = ttk.Label(info_frame, text="Grid: 500x500 pixels", font=("Arial", 9))
        self.info_label.pack(anchor=tk.W)
        self.cursor_label = ttk.Label(info_frame, text="Cursor: -", font=("Arial", 9, "bold"))
        self.cursor_label.pack(anchor=tk.W)
        ttk.Button(info_frame, text="Grid lines on/off", command=self.toggle_grid_lines).pack(fill=tk.X, pady=2)
        ttk.Label(info_frame, justify=tk.LEFT, wraplength=210, font=("Arial", 8), text=(
            "Привязка к сетке: целочисленная точка (x, y) - это клетка "
            "[x, x+1) x [y, y+1). Начало (0, 0) в левом верхнем углу, X вправо, "
            "Y вниз (как индексы grid[y][x]). Подпись на линейке стоит у левой/верхней "
            "границы клетки. Сетка линий видна при масштабе от 6.")).pack(anchor=tk.W)

        # Benchmark controls
        bench_frame = ttk.LabelFrame(right_frame, text="Benchmark")
        bench_frame.pack(fill=tk.X, pady=5)

        ttk.Button(bench_frame, text="Run Full Benchmark", command=self.run_benchmark).pack(fill=tk.X, pady=2)
        ttk.Button(bench_frame, text="Export Results", command=self.export_benchmark).pack(fill=tk.X, pady=2)
        ttk.Button(bench_frame, text="Print Summary", command=self.print_benchmark).pack(fill=tk.X, pady=2)

    def create_status_bar(self):
        status_frame = ttk.Frame(self.root)
        status_frame.pack(fill=tk.X, pady=(0, 10))

        self.status_bar = ttk.Label(status_frame, text="Ready", relief=tk.SUNKEN, anchor=tk.W)
        self.status_bar.pack(side=tk.LEFT, fill=tk.X, expand=True)

        self.progress_bar = ttk.Progressbar(status_frame, mode="indeterminate", length=150)
        self.progress_bar.pack(side=tk.RIGHT, padx=(5, 0))

        self.progress_label = ttk.Label(status_frame, text="", width=40)
        self.progress_label.pack(side=tk.RIGHT, padx=5)

    def update_scale(self, value):
        # Debounced; do not set scale_var here (would re-trigger the command)
        self.pixel_size = max(1, int(round(float(value))))
        if self._scale_job is not None:
            self.root.after_cancel(self._scale_job)
        self._scale_job = self.root.after(150, self._apply_scale)

    def _apply_scale(self):
        self._scale_job = None
        self.refresh_grid()

    def on_algorithm_change(self):
        self.algorithm.set(self.algorithm.get())

    def refresh_grid(self):
        """Redraw the raster from VirtualGrid via GridPainter."""
        self.grid_painter.set_scale(self.pixel_size)

    def toggle_grid_lines(self):
        self.grid_painter.toggle_grid_lines()

    def on_hover(self, x, y, value):
        if x is None:
            self.cursor_label.config(text="Cursor: -")
        else:
            self.cursor_label.config(text=f"Cursor: x={x}, y={y}, value={value}")

    def draw_line(self):
        try:
            x0, y0 = map(int, self.line_start_var.get().split(','))
            x1, y1 = map(int, self.line_end_var.get().split(','))
        except:
            messagebox.showerror("Error", "Invalid line coordinates. Use format: x, y")
            return

        if self.algorithm.get() == "Step":
            RasterEngine.StepLine(self.grid, x0, y0, x1, y1)
        elif self.algorithm.get() == "DDA":
            RasterEngine.DDALine(self.grid, x0, y0, x1, y1)
        elif self.algorithm.get() == "Bresenham":
            RasterEngine.BresenhamLine(self.grid, x0, y0, x1, y1)
        elif self.algorithm.get() == "Wu":
            RasterEngine.WuLine(self.grid, x0, y0, x1, y1)

        self.refresh_grid()
        self.status_bar.config(text=f"Drew {self.algorithm.get()} line from ({x0}, {y0}) to ({x1}, {y1})")

    def draw_circle(self):
        try:
            cx, cy = map(int, self.circle_center_var.get().split(','))
            r = self.circle_radius_var.get()
        except:
            messagebox.showerror("Error", "Invalid circle parameters")
            return

        RasterEngine.BresenhamCircle(self.grid, cx, cy, r)
        self.refresh_grid()
        self.status_bar.config(text=f"Drew Bresenham circle at ({cx}, {cy}) radius {r}")

    def draw_castle_pitway(self):
        try:
            cx, cy = map(int, self.cp_center_var.get().split(','))
            rx, ry = map(int, self.cp_radii_var.get().split(','))
            a0, a1 = map(float, self.cp_angles_var.get().split(','))
        except Exception:
            messagebox.showerror("Error", "Invalid Castle-Pitteway parameters")
            return
        if (a1 - a0) % 360 == 0:
            CastlePitway.DrawEllipseInt(self.grid, cx, cy, rx, ry)
            kind = "ellipse"
        else:
            CastlePitway.DrawArcInt(self.grid, cx, cy, rx, ry, math.radians(a0), math.radians(a1))
            kind = f"arc {a0:g}..{a1:g} deg"
        self.refresh_grid()
        self.status_bar.config(text=f"Drew Castle-Pitteway {kind} at ({cx}, {cy}), radii ({rx}, {ry})")

    def draw_sun(self):
        """Draw sun pattern - rays from center."""
        self.grid.Reset()
        GenerateSunPattern(self.grid, n_rays=100)
        self.refresh_grid()
        self.status_bar.config(text="Drew sun pattern")

    def clear_grid(self):
        self.grid.Reset()
        self.refresh_grid()

    def load_grid_image(self):
        file_path = filedialog.askopenfilename(
            filetypes=[("PNG files", "*.png"), ("Image files", "*.jpg;*.jpeg;*.bmp")]
        )
        if file_path:
            try:
                from PIL import Image
                img = Image.open(file_path)
                # Load as grid intensities
                arr = np.array(img)
                # Downscale to grid size
                arr = np.array(Image.fromarray(arr).resize((self.grid_width, self.grid_height), Image.Resampling.LANCZOS))
                for y in range(self.grid_height):
                    for x in range(self.grid_width):
                        val = arr[y, x]
                        intensity = (0.299*val[0] + 0.587*val[1] + 0.114*val[2]) / 255.0
                        self.grid.grid[y][x] = int(intensity * 255)
                self.refresh_grid()
            except Exception as e:
                messagebox.showerror("Error", f"Failed to load image: {e}")

    def save_grid_image(self):
        try:
            from PIL import Image
            arr = np.array(self.grid.grid, dtype=np.uint8)
            img = Image.fromarray(arr)
            file_path = filedialog.asksaveasfilename(defaultextension=".png", filetypes=[("PNG", "*.png")])
            if file_path:
                img.save(file_path)
        except Exception as e:
            messagebox.showerror("Error", f"Failed to save: {e}")

    def run_benchmark(self):
        from ui.BenchmarkWindow import BenchmarkWindow
        win = BenchmarkWindow(self.root)
        self.benchmark = win.bench  # Export / Print Summary use these results
        self.status_bar.config(text="Стресс-тест запущен в отдельном окне")

    def benchmark_done(self):
        self.progress_bar.stop()
        self.progress_label.config(text="Complete")
        self.status_bar.config(text="Benchmark completed")
        messagebox.showinfo("Benchmark", "Benchmark completed successfully!\nCheck console for results.")

    def benchmark_error(self, error):
        self.progress_bar.stop()
        self.progress_label.config(text="Error")
        self.status_bar.config(text="Error")
        messagebox.showerror("Benchmark Error", str(error))

    def export_benchmark(self):
        try:
            self.benchmark.ExportCSV("benchmark_results.csv")
            messagebox.showinfo("Export", "Benchmark results exported to benchmark_results.csv")
        except Exception as e:
            messagebox.showerror("Error", f"Export failed: {e}")

    def print_benchmark(self):
        self.benchmark.PrintSummary()

    def show_about(self):
        messagebox.showinfo("About", "Lab 4: Rasterization Algorithms\n\nImplements DDA, Bresenham, Wu's anti-aliasing, Bresenham Circle and the Castle-Pitteway integer conic algorithm.")

    def update_info(self):
        self.info_label.config(text=f"Grid: {self.grid_width}x{self.grid_height} pixels")


def main():
    root = tk.Tk()
    app = RasterizationApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()