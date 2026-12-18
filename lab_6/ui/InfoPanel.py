import tkinter as tk
from tkinter import ttk


class InfoPanel(ttk.LabelFrame):
    def __init__(self, master, scene):
        super().__init__(master, text="Сетка и самодиагностика")
        self.scene = scene
        self.txt = tk.Text(self, height=16, width=44, font=("Consolas", 9), relief="flat",
                           bg=self.winfo_toplevel().cget("bg"), state="disabled", wrap="word")
        self.txt.pack(fill="both", expand=True, padx=4, pady=4)
        self.txt.tag_configure("ok", foreground="#1e8449", font=("Consolas", 9, "bold"))
        self.txt.tag_configure("bad", foreground="#c0392b", font=("Consolas", 9, "bold"))
        scene.Subscribe(lambda fast=False: None if fast else self.Refresh())
        self.Refresh()

    def Refresh(self):
        sc = self.scene
        p, r = sc.params, sc.Report()
        ev, ee, ef = r["expected"]
        t = self.txt
        t.configure(state="normal")
        t.delete("1.0", "end")
        t.insert("end", f"Объект: {sc.active.name}\n")
        if getattr(p, "kind", "gear") == "letter":
            t.insert("end", f"Буква D: контур {2 * p.n} вершин, отверстие {p.m}\n")
            t.insert("end", f"H = {p.height:.1f}\n\n")
        else:
            t.insert("end", f"Seed = {p.seed}   слоёв по Z: {p.layers}\n")
            t.insert("end", f"N = {p.n} зубьев   M = {p.m} углов отверстия\n")
            t.insert("end", f"Rout = {p.r_out:g}   Rin = {p.r_in:.1f}   rhole = {p.r_hole:.1f}\n")
            t.insert("end", f"Δ = ({p.dx:.1f}; {p.dy:.1f})   H = {p.height:.1f}\n")
            t.insert("end", f"αtwist = {p.twist * 57.29578:.1f}°   ktaper = {p.taper:.3f}\n\n")
        t.insert("end", f"V = {r['V']}   E = {r['E']}   F = {r['F']}\n")
        t.insert("end", f"(ожидалось V={ev}, E={ee}, F={ef})\n")
        t.insert("end", f"V − E + F = {r['V']} − {r['E']} + {r['F']} = {r['chi']}  ")
        t.insert("end", "ВЕРНО (g = 1)\n" if r["ok"] else "ОШИБКА\n", "ok" if r["ok"] else "bad")
        t.insert("end", "замкнутая, согласованная ориентация: " + ("да\n" if r["manifold"] else "НЕТ\n"))
        c = r["center"]
        t.insert("end", f"\nЦентр масс: ({c[0]:.3f}; {c[1]:.3f}; {c[2]:.3f})\n")
        t.insert("end", f"Площадь поверхности: {r['area']:.3f}\n")
        t.insert("end", f"det(M₃ₓ₃) = {sc.MirrorDet():+.3f}" + ("  (зеркало)" if sc.MirrorDet() < 0 else ""))
        t.configure(state="disabled")
