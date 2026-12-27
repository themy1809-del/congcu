# -*- coding: utf-8 -*-
"""Sketch QC – giao diện Windows (tkinter). Chạy: python -m sketchqc.app  |  đóng gói: xem build.yml"""
import os, sys, threading, time, json, webbrowser, subprocess, traceback
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from . import core

APP = "Sketch QC"
CFG = os.path.join(os.path.expanduser("~"), ".sketchqc.json")

def res_path(name):
    base = getattr(sys, "_MEIPASS", os.path.join(os.path.dirname(__file__), "..", ".."))
    for p in (os.path.join(base, name), os.path.join(base, "cong-cu", name), os.path.join(os.path.dirname(__file__), name)):
        if os.path.exists(p): return p
    return None

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(f"{APP} – dựng sketch đo nghiệm thu từ PKL + GA + SECTIONS"); self.geometry("900x640"); self.minsize(820, 560)
        self.cache = {}; self.pkl = None
        cfg = json.load(open(CFG, encoding="utf-8")) if os.path.exists(CFG) else {}
        self.v_pkl = tk.StringVar(value=cfg.get("pkl", "")); self.v_ga = tk.StringVar(value=cfg.get("ga", ""))
        self.v_sec = tk.StringVar(value=cfg.get("sections", "")); self.v_out = tk.StringVar(value=cfg.get("out", os.path.join(os.getcwd(), "out")))
        self.v_tpl = tk.StringVar(value=cfg.get("templates", os.path.join(os.getcwd(), "templates")))
        self._ui()
        if self.v_pkl.get(): self.after(300, self.load_pkl)

    def _row(self, parent, r, label, var, cmd, multi=False):
        ttk.Label(parent, text=label).grid(row=r, column=0, sticky="w", padx=6, pady=4)
        ttk.Entry(parent, textvariable=var).grid(row=r, column=1, sticky="ew", padx=4)
        ttk.Button(parent, text="Chọn…", command=cmd).grid(row=r, column=2, padx=4)

    def _ui(self):
        f = ttk.Frame(self, padding=8); f.pack(fill="x"); f.columnconfigure(1, weight=1)
        self._row(f, 0, "PKL (xlsx)", self.v_pkl, lambda: self.pick(self.v_pkl, [("Excel", "*.xlsx")], after=self.load_pkl))
        self._row(f, 1, "GA – hình chiếu đứng (DXF/DWG)", self.v_ga, lambda: self.pick(self.v_ga, [("DXF/DWG", "*.dxf *.dwg")]))
        self._row(f, 2, "SECTIONS – mặt cắt (1 hay nhiều tờ)", self.v_sec, lambda: self.pick(self.v_sec, [("DXF/DWG", "*.dxf *.dwg")], multi=True))
        self._row(f, 3, "Thư mục kết quả", self.v_out, lambda: self.pickdir(self.v_out))
        self._row(f, 4, "Thư mục mẫu (templates)", self.v_tpl, lambda: self.pickdir(self.v_tpl))
        m = ttk.Frame(self, padding=(8, 0)); m.pack(fill="both", expand=True); m.columnconfigure(1, weight=1); m.rowconfigure(1, weight=1)
        ttk.Label(m, text="Section (Ctrl/Shift để chọn nhiều)").grid(row=0, column=0, sticky="w")
        ttk.Label(m, text="Nhật ký").grid(row=0, column=1, sticky="w")
        self.lst = tk.Listbox(m, selectmode="extended", width=22, exportselection=False); self.lst.grid(row=1, column=0, sticky="ns", pady=4)
        self.log = tk.Text(m, wrap="word", state="disabled", font=("Consolas", 9)); self.log.grid(row=1, column=1, sticky="nsew", padx=(8, 0), pady=4)
        b = ttk.Frame(self, padding=8); b.pack(fill="x")
        self.btn = ttk.Button(b, text="▶ Chạy – dựng sketch", command=self.run); self.btn.pack(side="left")
        ttk.Button(b, text="Mở thư mục kết quả", command=lambda: self.open_path(self.v_out.get())).pack(side="left", padx=6)
        ttk.Button(b, text="Mở trình xem / chỉnh (web)", command=self.open_web).pack(side="left", padx=6)
        ttk.Button(b, text="Hướng dẫn", command=self.help).pack(side="left", padx=6)
        self.prog = ttk.Progressbar(b, mode="indeterminate", length=160); self.prog.pack(side="right")
        self.say(f"{APP} {core.__doc__.splitlines()[1].strip() if core.__doc__ else ''}\n"
                 "1) Chọn PKL → danh sách section hiện bên trái. 2) Chọn GA và SECTIONS (DXF; DWG cần 'pip install ezdwg').\n"
                 "3) Chọn section → Chạy. Kết quả: SKETCH_SECTION_xx.dxf/.json/.scene.json/.png trong thư mục kết quả.\n"
                 "4) Mở web, kéo .scene.json + .json vào để chỉnh nhãn / thêm điểm đo / ghi số đo; lưu .adjust.json vào thư mục kết quả rồi Chạy lại.")

    def pick(self, var, types, multi=False, after=None):
        if multi:
            ps = filedialog.askopenfilenames(filetypes=types)
            if ps: var.set(";".join(ps))
        else:
            p = filedialog.askopenfilename(filetypes=types)
            if p: var.set(p)
        if after and var.get(): after()
    def pickdir(self, var):
        p = filedialog.askdirectory()
        if p: var.set(p)
    def say(self, s):
        self.log.configure(state="normal"); self.log.insert("end", s + "\n"); self.log.see("end"); self.log.configure(state="disabled"); self.update_idletasks()
    def save_cfg(self):
        json.dump({"pkl": self.v_pkl.get(), "ga": self.v_ga.get(), "sections": self.v_sec.get(), "out": self.v_out.get(), "templates": self.v_tpl.get()}, open(CFG, "w", encoding="utf-8"), ensure_ascii=False)

    def load_pkl(self):
        try:
            self.pkl = core.load_pkl(self.v_pkl.get()); self.lst.delete(0, "end")
            keys = sorted(self.pkl, key=lambda k: (len(k), k))
            for k in keys:
                n_ted = sum(1 for i in self.pkl[k] if i["code"].upper().startswith("TED"))
                others = sorted({i["code"] for i in self.pkl[k] if not i["code"].upper().startswith(("TED", "TJS"))})
                self.lst.insert("end", f"{k}  ({n_ted} tấm{', +' + str(len(others)) + ' chi tiết' if others else ''})")
            self.say(f"PKL: {len(keys)} section.")
        except Exception as ex:
            messagebox.showerror(APP, f"Không đọc được PKL:\n{ex}")

    def docs(self, path):
        """đọc DXF/DWG 1 lần, dùng lại cho các lần chạy sau"""
        key = (path, os.path.getmtime(path))
        if key not in self.cache:
            t = time.time(); self.say(f"Đang đọc {os.path.basename(path)} …"); self.cache[key] = core.read_any(path); self.say(f"  xong ({time.time()-t:.0f}s)")
        return self.cache[key]

    def run(self):
        if not self.pkl: return messagebox.showwarning(APP, "Chọn file PKL trước.")
        sel = [self.lst.get(i).split("  (")[0] for i in self.lst.curselection()]
        if not sel: return messagebox.showwarning(APP, "Chọn ít nhất 1 section trong danh sách.")
        if not (self.v_ga.get() and self.v_sec.get()): return messagebox.showwarning(APP, "Chọn file GA và SECTIONS.")
        self.save_cfg(); self.btn.configure(state="disabled"); self.prog.start(12)
        threading.Thread(target=self._work, args=(sel,), daemon=True).start()

    def _work(self, sel):
        try:
            ga = self.docs(self.v_ga.get()); secs = [self.docs(p) for p in self.v_sec.get().split(";") if p.strip()]
            os.makedirs(self.v_out.get(), exist_ok=True); tpl = self.v_tpl.get() or None
            for k in sel:
                try:
                    m = core.build_model(k, self.pkl, secs, ga, log=self.say)
                    core.draw_section(m, self.v_out.get(), log=self.say, tpl_dir=tpl)
                    for w in m.warnings: self.say("   ! " + w)
                except Exception as ex:
                    self.say(f"✗ {k}: {ex}")
            self.say("Hoàn tất. Mở DXF bằng AutoCAD; mở web để chỉnh/ghi số đo.")
        except Exception:
            self.say(traceback.format_exc())
        finally:
            self.after(0, lambda: (self.prog.stop(), self.btn.configure(state="normal")))

    def open_path(self, p):
        if not os.path.isdir(p): return messagebox.showinfo(APP, "Chưa có thư mục kết quả.")
        if sys.platform.startswith("win"): os.startfile(p)
        else: subprocess.Popen(["xdg-open", p])
    def open_web(self):
        p = res_path("sketch-qc.html")
        if p: webbrowser.open("file:///" + os.path.abspath(p).replace("\\", "/"))
        else: webbrowser.open("https://github.com/themy1809-del/congcu/blob/main/cong-cu/sketch-qc.html")
    def help(self):
        p = res_path("README.md")
        messagebox.showinfo(APP, open(p, encoding="utf-8").read()[:3000] if p else "Xem README.md trong thư mục sketch-qc.")

def main():
    App().mainloop()

if __name__ == "__main__":
    main()
