import tkinter as tk
from tkinter import ttk


class MatrixTable(ttk.LabelFrame):
    def __init__(self, master, scene):
        super().__init__(master, text="Результирующая матрица (активный объект) M = Opₖ·…·Op₁")
        self.scene = scene
        grid = ttk.Frame(self)
        grid.pack(padx=6, pady=4)
        self.cells = [[None] * 4 for _ in range(4)]
        for i in range(4):
            for j in range(4):
                lab = tk.Label(grid, text="", width=9, font=("Consolas", 10), relief="solid", bd=1,
                               bg="#ffffff", anchor="e")
                lab.grid(row=i, column=j, padx=1, pady=1)
                self.cells[i][j] = lab
        self.chain = tk.Label(self, text="", font=("Segoe UI", 8), justify="left", anchor="w",
                              fg="#444", wraplength=330)
        self.chain.pack(fill="x", padx=6, pady=(0, 4))
        scene.Subscribe(lambda fast=False: None if fast else self.Refresh())
        self.Refresh()

    def Refresh(self):
        M = self.scene.M
        for i in range(4):
            for j in range(4):
                v = M[i][j]
                if abs(v) < 5e-10:
                    v = 0.0
                self.cells[i][j].configure(text=f"{v:.4f}",
                                           bg="#fff6d6" if (i < 3 and j == 3 and v != 0) else "#ffffff")
        ch = self.scene.chain
        if not ch:
            self.chain.configure(text="Цепочка пуста: M = E (единичная матрица)")
        else:
            names = "  →  ".join(f"{k + 1}. {n}" for k, (n, _) in enumerate(ch[-6:], start=max(0, len(ch) - 6)))
            self.chain.configure(text=("… " if len(ch) > 6 else "") + names)
