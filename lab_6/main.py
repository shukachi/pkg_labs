import tkinter as tk
from tkinter import ttk

from ui.ControlPanel import ControlPanel
from ui.InfoPanel import InfoPanel
from ui.MatrixTable import MatrixTable
from ui.OrthoView import OrthoView
from ui.PerspectiveView import PerspectiveView
from ui.Scene import Scene


class App:
    def __init__(self, root):
        root.title("Лабораторная 6 — процедурная 3D-деталь")
        root.geometry("1500x900")
        self.scene = Scene()

        side = ttk.Frame(root, padding=4)
        side.pack(side="right", fill="y")
        ControlPanel(side, self.scene).pack(fill="x")
        InfoPanel(side, self.scene).pack(fill="x", pady=4)
        MatrixTable(side, self.scene).pack(fill="x")

        area = ttk.Frame(root)
        area.pack(side="left", fill="both", expand=True)
        for c in (0, 1):
            area.columnconfigure(c, weight=1, uniform="v")
            area.rowconfigure(c, weight=1, uniform="v")
        PerspectiveView(area, self.scene).grid(row=0, column=0, sticky="nsew", padx=2, pady=2)
        OrthoView(area, self.scene, "xy").grid(row=0, column=1, sticky="nsew", padx=2, pady=2)
        OrthoView(area, self.scene, "xz").grid(row=1, column=0, sticky="nsew", padx=2, pady=2)
        OrthoView(area, self.scene, "yz").grid(row=1, column=1, sticky="nsew", padx=2, pady=2)


if __name__ == "__main__":
    root = tk.Tk()
    App(root)
    root.mainloop()
