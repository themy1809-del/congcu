# -*- coding: utf-8 -*-
"""Sketch QC – giao diện Windows (tkinter). Chạy: python -m sketchqc.app  |  đóng gói: xem build.yml
Giao diện 0.13: thanh bên theo trình tự làm việc, bảng kết quả từng section (ĐẠT / CẦN SOÁT / DỪNG), khung chi tiết kiểm chứng."""
import os, sys, threading, time, json, webbrowser, subprocess, traceback
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from . import core, qa, rules, __version__

APP = "Sketch QC"
HOME = os.path.join(os.path.expanduser("~"), ".sketchqc"); os.makedirs(HOME, exist_ok=True)
CFG = os.path.join(HOME, "projects.json")   # {"last": tên, "projects": {tên: {pkl, ga, sections, out, templates}}}
SIDE, SIDE2, BG, CARD, LINE = "#17212B", "#223140", "#F3F5F8", "#FFFFFF", "#E3E7ED"
INK, MUTE, BLUE, GREEN, AMBER, RED = "#17212B", "#4A5868", "#0B5CAD", "#1B5E2B", "#8A4B00", "#A12020"
F = "Segoe UI"
ST_OK, ST_WARN, ST_STOP, ST_NONE, ST_OLD = "ĐẠT", "CẦN SOÁT", "DỪNG", "chưa dựng", "đã dựng (bản cũ)"

def res_path(name):
    base = getattr(sys, "_MEIPASS", os.path.join(os.path.dirname(__file__), "..", ".."))
    for p in (os.path.join(base, name), os.path.join(base, "cong-cu", name), os.path.join(os.path.dirname(__file__), name)):
        if os.path.exists(p): return p
    return None

def fmt(v, nd=1):
    if v is None: return ""
    s = f"{v:.{nd}f}".rstrip("0").rstrip(".") if isinstance(v, float) else str(v)
    return s.replace(".", ",")

def summarize(data):
    """dòng bảng kết quả từ file .json của 1 section"""
    ev = data.get("evidence")
    if ev is None: st = ST_OLD
    else: st = ST_WARN if any(e.get("ok") is False for e in ev) else ST_OK
    kind = {"vanh-riser": "Vành riser", "con-dong-tam": "Côn đồng tâm"}.get(data.get("template"), "Vành riser") if data.get("template") else ("Thân ống có nozzle/gối" if data.get("appendage_dims") else "Thân ống thẳng")
    od = data.get("OD_top", data.get("OD"))
    return {"kind": kind, "H": fmt(data.get("H")), "OD": fmt(od), "n": len(data.get("dims", [])), "status": st, "evidence": ev or [], "msg": "", "trace": data.get("trace", [])}

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(f"{APP} {__version__} – dựng sketch đo nghiệm thu"); self.geometry("1240x760"); self.minsize(1040, 640); self.configure(bg=BG)
        self.cache = {}; self.pkl = None; self.rows = {}; self.base = {}; self._ai_key = ""; self._last_evidence = []
        self.store = json.load(open(CFG, encoding="utf-8")) if os.path.exists(CFG) else {"last": "", "projects": {}}
        cfg = self.store["projects"].get(self.store.get("last", ""), {})
        self.v_prj = tk.StringVar(value=self.store.get("last", "")); self.v_secs = tk.StringVar()
        self.v_pkl = tk.StringVar(value=cfg.get("pkl", "")); self.v_ga = tk.StringVar(value=cfg.get("ga", ""))
        self.v_sec = tk.StringVar(value=cfg.get("sections", "")); self.v_out = tk.StringVar(value=cfg.get("out", os.path.join(os.getcwd(), "out")))
        self.v_noz = tk.StringVar(value=cfg.get("nozzles", ""))
        self.v_tpl = tk.StringVar(value=cfg.get("templates", os.path.join(os.getcwd(), "templates")))
        self._style(); self._ui()
        for v in (self.v_pkl, self.v_ga, self.v_sec): v.trace_add("write", lambda *a: self._chips())
        self._chips(); self.show("run" if self.v_pkl.get() and self.v_sec.get() else "load")
        if self.v_pkl.get(): self.after(300, self.load_pkl)

    # ------------------------------------------------------------------ giao diện
    def _style(self):
        s = ttk.Style(self)
        try: s.theme_use("clam")
        except tk.TclError: pass
        s.configure("Treeview", font=(F, 10), rowheight=30, background=CARD, fieldbackground=CARD, foreground=INK, borderwidth=0)
        s.configure("Treeview.Heading", font=(F, 9, "bold"), background=CARD, foreground=MUTE, relief="flat")
        s.map("Treeview", background=[("selected", "#EAF2FB")], foreground=[("selected", "#08457F")])
        s.configure("TCombobox", padding=4); s.configure("TProgressbar", troughcolor=LINE, background=BLUE)

    def _btn(self, parent, text, cmd, kind="plain", **kw):
        col = {"primary": (BLUE, "#FFFFFF", "#08457F"), "plain": (CARD, INK, "#EEF1F5"), "side": (SIDE, "#DCE3EA", SIDE2), "ok": (GREEN, "#FFFFFF", "#134A20")}[kind]
        b = tk.Button(parent, text=text, command=cmd, bg=col[0], fg=col[1], activebackground=col[2], activeforeground=col[1], relief="flat", bd=0,
                      font=(F, 10, "bold" if kind != "side" else "normal"), cursor="hand2", padx=14, pady=8,
                      highlightthickness=1 if kind == "plain" else 0, highlightbackground="#B9C3CF", **kw)
        return b

    def _card(self, parent, **kw):
        return tk.Frame(parent, bg=CARD, highlightthickness=1, highlightbackground=LINE, highlightcolor=LINE, **kw)

    def _ui(self):
        self.columnconfigure(1, weight=1); self.rowconfigure(0, weight=1)
        sb = tk.Frame(self, bg=SIDE, width=250); sb.grid(row=0, column=0, sticky="ns"); sb.grid_propagate(False); sb.pack_propagate(False)
        tk.Label(sb, text="Sketch QC", bg=SIDE, fg="#FFFFFF", font=(F, 15, "bold")).pack(anchor="w", padx=18, pady=(20, 0))
        tk.Label(sb, text=f"bản {__version__}", bg=SIDE, fg="#A9B6C3", font=(F, 9)).pack(anchor="w", padx=18)
        tk.Label(sb, text="DỰ ÁN", bg=SIDE, fg="#A9B6C3", font=(F, 8, "bold")).pack(anchor="w", padx=18, pady=(22, 4))
        self.cb = ttk.Combobox(sb, textvariable=self.v_prj, values=sorted(self.store["projects"])); self.cb.pack(fill="x", padx=16)
        self.cb.bind("<<ComboboxSelected>>", lambda e: self.load_project())
        self.nav = {}
        for key, text in (("load", "1 · Nạp bản vẽ"), ("run", "2 · Dựng sketch")):
            b = self._btn(sb, text, lambda k=key: self.show(k), "side", anchor="w"); b.pack(fill="x", padx=12, pady=(14 if key == "load" else 2, 0)); self.nav[key] = b
        self.b_base = self._btn(sb, "3 · Chạy bộ đề", self.run_baseline, "side", anchor="w"); self.b_base.pack(fill="x", padx=12, pady=2)
        tk.Label(sb, text="Lựa chọn đã nhớ – bản sau", bg=SIDE, fg="#8494A4", font=(F, 10), anchor="w").pack(fill="x", padx=26, pady=8)
        tk.Label(sb, text="Bản vẽ chỉ đọc, không rời máy.\nTrợ lý AI: tắt cho tới khi anh/chị bấm Hỏi AI.", bg=SIDE, fg="#A9B6C3", font=(F, 8), justify="left", wraplength=214).pack(side="bottom", anchor="w", padx=18, pady=16)
        for text, cmd in (("Quy tắc app đã học", self.show_rules), ("Hướng dẫn", self.help), ("Trình xem / chỉnh (web)", self.open_web), ("Mở thư mục kết quả", lambda: self.open_path(self.v_out.get()))):
            self._btn(sb, text, cmd, "side", anchor="w").pack(side="bottom", fill="x", padx=12, pady=1)

        main = tk.Frame(self, bg=BG); main.grid(row=0, column=1, sticky="nsew"); main.columnconfigure(0, weight=1); main.rowconfigure(1, weight=1)
        hd = tk.Frame(main, bg=BG); hd.grid(row=0, column=0, sticky="ew", padx=24, pady=(18, 8)); hd.columnconfigure(0, weight=1)
        self.h1 = tk.Label(hd, text="", bg=BG, fg=INK, font=(F, 18, "bold")); self.h1.grid(row=0, column=0, sticky="w")
        self.sub = tk.Label(hd, text="", bg=BG, fg=MUTE, font=(F, 10)); self.sub.grid(row=1, column=0, sticky="w")
        self.chipbar = tk.Frame(hd, bg=BG); self.chipbar.grid(row=0, column=1, rowspan=2, sticky="e")
        self.pages = {"load": self._page_load(main), "run": self._page_run(main)}

    def _chips(self):
        for w in self.chipbar.winfo_children(): w.destroy()
        n_sec = len([p for p in self.v_sec.get().split(";") if p.strip()])
        for text, ok in (("PKL · " + ("đã nạp" if self.v_pkl.get() else "chưa có"), bool(self.v_pkl.get())), ("GA · " + ("đã nạp" if self.v_ga.get() else "chưa có"), bool(self.v_ga.get())),
                         (f"Mặt cắt · {n_sec} tờ" if n_sec else "Mặt cắt · chưa có", n_sec > 0)):
            tk.Label(self.chipbar, text=text, bg="#E3F1E6" if ok else "#FBEBD3", fg=GREEN if ok else AMBER, font=(F, 9, "bold"), padx=10, pady=4).pack(side="left", padx=3)

    def show(self, key):
        for k, p in self.pages.items():
            if k == key: p.grid(row=1, column=0, sticky="nsew", padx=24, pady=(0, 18))
            else: p.grid_forget()
            self.nav[k].configure(bg=BLUE if k == key else SIDE, fg="#FFFFFF" if k == key else "#DCE3EA", font=(F, 10, "bold" if k == key else "normal"))
        self.h1.configure(text="Nạp bản vẽ của dự án" if key == "load" else "Dựng sketch đo nghiệm thu")
        self.sub.configure(text="Nạp một lần rồi bấm Lưu dự án. Lần sau chỉ cần chọn dự án và gõ số section." if key == "load"
                           else "Gõ số section, app tự tìm mặt cắt, dựng sketch và kiểm chứng từng số.")
        if key == "run": self.ent.focus_set()

    def _page_load(self, main):
        pg = tk.Frame(main, bg=BG); pg.columnconfigure(0, weight=1)
        c = self._card(pg); c.grid(row=0, column=0, sticky="ew"); c.columnconfigure(1, weight=1)
        rows = (("PKL / checklist (xlsx)", self.v_pkl, lambda: self.pick(self.v_pkl, [("Excel", "*.xlsx")], after=self.load_pkl), "Danh sách cấu kiện theo section"),
                ("GA – hình chiếu đứng (DXF/DWG)", self.v_ga, lambda: self.pick(self.v_ga, [("DXF/DWG", "*.dxf *.dwg")]), "Cần cho section thân ống; vành riser không cần"),
                ("SECTIONS – mặt cắt (1 hay nhiều tờ)", self.v_sec, lambda: self.pick(self.v_sec, [("DXF/DWG", "*.dxf *.dwg")], multi=True), "Chọn tất cả các tờ mặt cắt một lần"),
                ("Nozzle schedule (xlsx)", self.v_noz, lambda: self.pick(self.v_noz, [("Excel", "*.xlsx")]), "Không bắt buộc; có thì bảng vật tư tự điền OD, ID, T, vật liệu"),
                ("Thư mục kết quả", self.v_out, lambda: self.pickdir(self.v_out), "Nơi lưu DXF, PDF, JSON của từng section"),
                ("Thư mục mẫu (templates)", self.v_tpl, lambda: self.pickdir(self.v_tpl), "Không bắt buộc"))
        for r, (label, var, cmd, hint) in enumerate(rows):
            tk.Label(c, text=label, bg=CARD, fg=INK, font=(F, 10, "bold")).grid(row=2 * r, column=0, sticky="w", padx=16, pady=(14, 0))
            tk.Label(c, text=hint, bg=CARD, fg=MUTE, font=(F, 9)).grid(row=2 * r + 1, column=0, sticky="w", padx=16)
            tk.Entry(c, textvariable=var, font=(F, 10), relief="flat", highlightthickness=1, highlightbackground="#B9C3CF", highlightcolor=BLUE).grid(row=2 * r, column=1, rowspan=2, sticky="ew", padx=8, pady=(14, 0), ipady=5)
            self._btn(c, "Chọn…", cmd).grid(row=2 * r, column=2, rowspan=2, padx=(0, 16), pady=(14, 0))
        tk.Frame(c, bg=CARD, height=16).grid(row=2 * len(rows), column=0)
        bar = tk.Frame(pg, bg=BG); bar.grid(row=1, column=0, sticky="w", pady=14)
        self._btn(bar, "Lưu dự án", self.save_cfg, "primary").pack(side="left")
        self._btn(bar, "Sang bước 2 · Dựng sketch", lambda: self.show("run")).pack(side="left", padx=8)
        tk.Label(pg, text="File .DWG: app tự đọc, không cần AutoCAD (lần đầu mỗi tờ mất vài giây). File gốc chỉ đọc, app không sửa.", bg=BG, fg=MUTE, font=(F, 9), justify="left").grid(row=2, column=0, sticky="w")
        return pg

    def _page_run(self, main):
        pg = tk.Frame(main, bg=BG); pg.columnconfigure(0, weight=3, uniform="c"); pg.columnconfigure(1, weight=2, uniform="c"); pg.rowconfigure(1, weight=1)
        rc = self._card(pg); rc.grid(row=0, column=0, columnspan=2, sticky="ew"); rc.columnconfigure(0, weight=1)
        tk.Label(rc, text="SECTION CẦN DỰNG", bg=CARD, fg=MUTE, font=(F, 8, "bold")).grid(row=0, column=0, sticky="w", padx=16, pady=(12, 2))
        self.ent = tk.Entry(rc, textvariable=self.v_secs, font=(F, 16, "bold"), relief="flat", highlightthickness=2, highlightcolor=BLUE, highlightbackground="#B9C3CF")
        self.ent.grid(row=1, column=0, sticky="ew", padx=(16, 8), ipady=6); self.ent.bind("<Return>", lambda ev: self.run())
        self.btn = self._btn(rc, "Dựng sketch", self.run, "primary"); self.btn.grid(row=1, column=1, padx=4)
        self._btn(rc, "Dựng các section chưa làm", self.run_missing).grid(row=1, column=2, padx=(4, 16))
        tk.Label(rc, text="Gõ 30, hoặc 29,30, hoặc 27-31 rồi Enter. Để trống ô này thì app dựng các dòng đang chọn trong bảng.", bg=CARD, fg=MUTE, font=(F, 9)).grid(row=2, column=0, columnspan=3, sticky="w", padx=16, pady=(4, 2))
        self.prog = ttk.Progressbar(rc, mode="indeterminate"); self.prog.grid(row=3, column=0, columnspan=3, sticky="ew", padx=16, pady=(2, 12))

        tc = self._card(pg); tc.grid(row=1, column=0, sticky="nsew", pady=(14, 0), padx=(0, 7)); tc.columnconfigure(0, weight=1); tc.rowconfigure(1, weight=1)
        top = tk.Frame(tc, bg=CARD); top.grid(row=0, column=0, columnspan=2, sticky="ew", padx=14, pady=(10, 4)); top.columnconfigure(0, weight=1)
        tk.Label(top, text="Section của dự án", bg=CARD, fg=INK, font=(F, 12, "bold")).grid(row=0, column=0, sticky="w")
        self.count = tk.Label(top, text="", bg=CARD, fg=MUTE, font=(F, 9)); self.count.grid(row=1, column=0, sticky="w")
        cols = (("sec", "Section", 62), ("kind", "Loại cấu kiện", 170), ("H", "Cao", 58), ("OD", "OD", 70), ("n", "Số đo", 54), ("st", "Kiểm chứng", 120))
        self.tree = ttk.Treeview(tc, columns=[c[0] for c in cols], show="headings", selectmode="extended")
        for cid, text, w in cols:
            self.tree.heading(cid, text=text, anchor="w"); self.tree.column(cid, width=w, minwidth=40, anchor="w", stretch=cid in ("kind", "st"))
        for tag, col in ((ST_OK, GREEN), (ST_WARN, AMBER), (ST_STOP, RED), (ST_NONE, MUTE), (ST_OLD, MUTE)): self.tree.tag_configure(tag, foreground=col)
        self.tree.grid(row=1, column=0, sticky="nsew", padx=(8, 0), pady=(0, 4))
        vs = ttk.Scrollbar(tc, orient="vertical", command=self.tree.yview); vs.grid(row=1, column=1, sticky="ns", padx=(0, 6)); self.tree.configure(yscrollcommand=vs.set)
        self.tree.bind("<<TreeviewSelect>>", lambda e: self._detail())
        tk.Label(tc, text="ĐẠT: mọi số khớp nguồn thứ hai\nCẦN SOÁT: có số lệch, vẫn xuất kèm nhãn  ·  DỪNG: không xuất, app nói rõ thiếu gì", bg=CARD, fg=MUTE, font=(F, 8), justify="left").grid(row=2, column=0, columnspan=2, sticky="w", padx=14, pady=(0, 10))

        dc = self._card(pg); dc.grid(row=1, column=1, sticky="nsew", pady=(14, 0), padx=(7, 0)); dc.columnconfigure(0, weight=1); dc.rowconfigure(1, weight=1)
        dh = tk.Frame(dc, bg=CARD); dh.grid(row=0, column=0, sticky="ew", padx=16, pady=(12, 6)); dh.columnconfigure(0, weight=1)
        self.d_title = tk.Label(dh, text="Chọn một section trong bảng", bg=CARD, fg=INK, font=(F, 12, "bold")); self.d_title.grid(row=0, column=0, sticky="w")
        self.d_st = tk.Label(dh, text="", bg=CARD, font=(F, 9, "bold"), padx=8, pady=3); self.d_st.grid(row=0, column=1, sticky="e")
        self.d_txt = tk.Text(dc, wrap="word", font=(F, 10), bg=CARD, fg=INK, relief="flat", height=8, width=10, padx=16, pady=2, state="disabled", spacing3=6)
        self.d_txt.grid(row=1, column=0, sticky="nsew")
        for tag, col in (("ok", MUTE), ("warn", AMBER), ("bad", RED), ("name", INK)): self.d_txt.tag_configure(tag, foreground=col)
        self.d_txt.tag_configure("name", font=(F, 10, "bold"))
        db = tk.Frame(dc, bg=CARD); db.grid(row=2, column=0, sticky="ew", padx=12, pady=8); db.columnconfigure(0, weight=1); db.columnconfigure(1, weight=1)
        self._btn(db, "Mở PDF", lambda: self.open_result(".pdf")).grid(row=0, column=0, sticky="ew", padx=4, pady=3)
        self._btn(db, "Mở trong AutoCAD", lambda: self.open_result(".dxf")).grid(row=0, column=1, sticky="ew", padx=4, pady=3)
        self._btn(db, "Phiếu kiểm soát (PDF)", lambda: self.open_result(".pdf", "QC_KICH_THUOC")).grid(row=1, column=0, sticky="ew", padx=4, pady=3)
        self._btn(db, "Phiếu ghi số đo (Excel)", lambda: self.open_result(".xlsx", "QC_KICH_THUOC")).grid(row=1, column=1, sticky="ew", padx=4, pady=3)
        self.b_ok = self._btn(db, "Duyệt section này vào bộ đề", self.approve, "ok"); self.b_ok.grid(row=2, column=0, columnspan=2, sticky="ew", padx=4, pady=3)
        self._btn(db, "Dạy app: mã này là…", self.teach).grid(row=3, column=0, sticky="ew", padx=4, pady=3)
        self._btn(db, "Mở file quy tắc", self.open_rules).grid(row=3, column=1, sticky="ew", padx=4, pady=3)
        self._btn(db, "Hỏi AI về kết quả…", self.ask_ai).grid(row=5, column=0, sticky="ew", padx=4, pady=3)
        self._btn(db, "Sửa sketch bằng lời…", self.sua_bang_loi).grid(row=5, column=1, sticky="ew", padx=4, pady=3)
        self.b_log = self._btn(db, "▸ Nhật ký chi tiết", self.toggle_log); self.b_log.grid(row=6, column=0, columnspan=2, sticky="ew", padx=4, pady=3)

        self.logbox = tk.Frame(pg, bg=BG); self.logbox.columnconfigure(0, weight=1)
        self.log = tk.Text(self.logbox, wrap="word", state="disabled", font=("Consolas", 9), height=9, bg="#FFFFFF", fg=MUTE, relief="flat", highlightthickness=1, highlightbackground=LINE, padx=10, pady=6)
        self.log.grid(row=0, column=0, sticky="ew")
        self._log_open = False
        return pg

    def toggle_log(self):
        self._log_open = not self._log_open
        if self._log_open: self.logbox.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(12, 0))
        else: self.logbox.grid_forget()
        self.b_log.configure(text=("▾ " if self._log_open else "▸ ") + "Nhật ký chi tiết")

    # ------------------------------------------------------------------ bảng kết quả
    def _set_row(self, k, info):
        self.rows[k] = info
        vals = (k.replace("SECTION ", ""), info.get("kind", ""), info.get("H", ""), info.get("OD", ""), info.get("n", "") or "", info["status"] + (" · đã duyệt" if k in getattr(self, "base", {}) else ""))
        if self.tree.exists(k): self.tree.item(k, values=vals, tags=(info["status"],))
        else: self.tree.insert("", "end", iid=k, values=vals, tags=(info["status"],))
        c = {s: sum(1 for r in self.rows.values() if r["status"] == s) for s in (ST_OK, ST_WARN, ST_STOP, ST_NONE)}
        self.count.configure(text=f"{len(self.rows)} section · {c[ST_OK]} đạt · {c[ST_WARN]} cần soát · {c[ST_STOP]} dừng · {c[ST_NONE]} chưa dựng")

    def _result_file(self, k, ext, dau="SKETCH"):
        return os.path.join(self.v_out.get(), f"{dau}_{k.replace(' ', '_')}{ext}")

    def _detail(self):
        sel = self.tree.selection()
        if not sel: return
        k = sel[0]; info = self.rows.get(k, {}); st = info.get("status", ST_NONE)
        allc = sorted({str(i["code"]) for i in (self.pkl or {}).get(k, [])})
        codes = [c for c in allc if c.upper().startswith(("TED", "RSD"))] or allc
        self.d_title.configure(text=k.title() + (f" · {codes[0]}…{codes[-1]}" if len(codes) > 1 else (f" · {codes[0]}" if codes else "")))
        col = {ST_OK: ("#E3F1E6", GREEN), ST_WARN: ("#FBEBD3", AMBER), ST_STOP: ("#F9E1E1", RED)}.get(st, (LINE, MUTE))
        self.d_st.configure(text=st, bg=col[0], fg=col[1])
        self._last_evidence = info.get("evidence", [])
        t = self.d_txt; t.configure(state="normal"); t.delete("1.0", "end")
        if st == ST_STOP: t.insert("end", "App không dựng section này:\n", "name"); t.insert("end", info.get("msg", "") + "\n", "bad")
        elif st == ST_NONE: t.insert("end", "Chưa dựng. Bấm Dựng sketch để dựng section đang chọn.\n", "ok")
        elif st == ST_OLD: t.insert("end", "Sketch này dựng bằng bản app cũ, chưa có bảng kiểm chứng. Dựng lại để kiểm chứng.\n", "warn")
        for e in info.get("evidence", []):
            t.insert("end", f"{e['name']}: {fmt(e['value'])}\n", "name")
            if e.get("check_value") is None: t.insert("end", "    chưa có nguồn thứ hai\n", "warn")
            else:
                word, tag = (("khớp", "ok") if e["ok"] else ("LỆCH", "bad")) if e.get("ok") is not None else ("thông tin", "ok")
                t.insert("end", f"    {e['check']}: {fmt(e['check_value'])} · {word}\n", tag)
            if e.get("note"): t.insert("end", f"    {e['note']}\n", "ok")
        if info.get("trace"):
            t.insert("end", "\nCÁC BƯỚC SUY LUẬN CỦA APP\n", "name")
            for line in info["trace"]: t.insert("end", line + "\n", "bad" if line.startswith("7 dừng") else "ok")
        t.configure(state="disabled")

    def open_result(self, ext, dau="SKETCH"):
        sel = self.tree.selection()
        if not sel: return messagebox.showinfo(APP, "Chọn một section trong bảng trước.")
        p = self._result_file(sel[0], ext, dau)
        if not os.path.exists(p): return messagebox.showinfo(APP, f"{sel[0].title()} chưa có file {ext}. Dựng sketch trước.")
        if sys.platform.startswith("win"): os.startfile(p)
        else: subprocess.Popen(["xdg-open", p])

    # ------------------------------------------------------------------ dữ liệu dự án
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
        def put():
            self.log.configure(state="normal"); self.log.insert("end", s + "\n"); self.log.see("end"); self.log.configure(state="disabled")
        if threading.current_thread() is threading.main_thread(): put()
        else: self.after(0, put)
    def save_cfg(self):
        name = self.v_prj.get().strip() or os.path.splitext(os.path.basename(self.v_pkl.get()))[0] or "Du an"
        self.v_prj.set(name)
        self.store["projects"][name] = {"pkl": self.v_pkl.get(), "ga": self.v_ga.get(), "sections": self.v_sec.get(), "out": self.v_out.get(), "templates": self.v_tpl.get(), "nozzles": self.v_noz.get()}
        self.store["last"] = name
        json.dump(self.store, open(CFG, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        self.cb.configure(values=sorted(self.store["projects"])); self.say(f"Đã ghi nhớ dự án '{name}' – lần sau chỉ cần gõ số section.")
    def load_project(self):
        c = self.store["projects"].get(self.v_prj.get())
        if not c: return
        self.v_pkl.set(c.get("pkl", "")); self.v_ga.set(c.get("ga", "")); self.v_sec.set(c.get("sections", "")); self.v_out.set(c.get("out", "")); self.v_tpl.set(c.get("templates", "")); self.v_noz.set(c.get("nozzles", ""))
        self.store["last"] = self.v_prj.get(); self.cache.clear()
        if self.v_pkl.get(): self.load_pkl()

    def load_pkl(self):
        try:
            self.pkl = core.load_pkl(self.v_pkl.get())
        except Exception as ex:
            return messagebox.showerror(APP, f"Không đọc được PKL:\n{ex}")
        self.tree.delete(*self.tree.get_children()); self.rows = {}; self.base = qa.approved(self.v_out.get())
        new_ver = bool(self.base) and self.store.get("baseline_checked") != __version__
        self.b_base.configure(text="3 · Chạy bộ đề" + (f" ({len(self.base)})" if self.base else "") + (" – bản mới!" if new_ver else ""), fg="#FFB454" if new_ver else "#DCE3EA")
        for k in sorted(self.pkl, key=lambda k: (len(k), k)):
            info = {"kind": "", "H": "", "OD": "", "n": "", "status": ST_NONE, "evidence": [], "msg": ""}
            p = self._result_file(k, ".json")
            if os.path.exists(p):
                try: info = summarize(json.load(open(p, encoding="utf-8")))
                except Exception: pass
            self._set_row(k, info)
        self.say(f"PKL: {len(self.rows)} section.")

    def docs(self, path):
        """đọc DXF/DWG 1 lần, dùng lại cho các lần chạy sau"""
        key = (path, os.path.getmtime(path))
        if key not in self.cache:
            t = time.time(); self.say(f"Đang đọc {os.path.basename(path)} …"); self.cache[key] = core.read_any(path, self.say); self.say(f"  xong ({time.time()-t:.0f}s)")
        return self.cache[key]

    # ------------------------------------------------------------------ chạy
    def run_missing(self):
        if not self.pkl: return messagebox.showwarning(APP, "Nạp PKL trước (bước 1).")
        sel = [k for k, r in self.rows.items() if r["status"] in (ST_NONE, ST_OLD)]
        if not sel: return messagebox.showinfo(APP, "Mọi section đã được dựng.")
        if messagebox.askyesno(APP, f"Dựng {len(sel)} section chưa làm? Có thể mất nhiều phút."): self.v_secs.set(""); self._start(sel)

    def run(self):
        if not self.pkl: return messagebox.showwarning(APP, "Nạp PKL trước (bước 1).")
        sel = core.parse_sections(self.v_secs.get()) if self.v_secs.get().strip() else list(self.tree.selection())
        if not sel: return messagebox.showwarning(APP, "Gõ số section (vd 30) hoặc chọn dòng trong bảng.")
        miss = [k for k in sel if k not in self.pkl]
        if miss: return messagebox.showwarning(APP, "PKL không có section: " + ", ".join(miss))
        self._start(sel)

    def _start(self, sel):
        if not self.v_sec.get(): self.show("load"); return messagebox.showwarning(APP, "Chọn các tờ SECTIONS (.dxf hoặc .dwg). File GA chỉ cần cho section thân ống (TED).")
        dwg = [os.path.basename(p) for p in [self.v_ga.get()] + self.v_sec.get().split(";") if p.strip().lower().endswith(".dwg")]
        if dwg and not core.find_dwg2dxf() and not core.find_accoreconsole():
            return messagebox.showwarning(APP, "Máy này không có AutoCAD nên app không tự đổi được DWG:\n- " + "\n- ".join(dwg) + "\n\nXuất DXF (lệnh DXFOUT) trên máy có AutoCAD rồi chọn lại file .dxf.")
        self.save_cfg(); self.btn.configure(state="disabled"); self.prog.start(12)
        threading.Thread(target=self._work, args=(sel,), daemon=True).start()

    def _work(self, sel):
        try:
            secs = [self.docs(p) for p in self.v_sec.get().split(";") if p.strip()]
            os.makedirs(self.v_out.get(), exist_ok=True); tpl = self.v_tpl.get() or None
            core.RULES = rules.load(self.v_out.get())
            from . import phieu; core.NOZ = None
            if self.v_noz.get():
                try: core.NOZ = phieu.doc_nozzle(self.v_noz.get()); self.say(f"Nozzle schedule: {len(core.NOZ)} nozzle")
                except Exception as ex: self.say(f"! Không đọc được nozzle schedule: {ex}")
            from . import khung; khung.PROJECT = self.v_prj.get().strip()
            if core.RULES.get("_loi"): self.say("! " + core.RULES["_loi"])
            _ga = {}
            def ga_get():
                if not self.v_ga.get(): raise ValueError("section thân ống (TED) cần file GA — chọn file GA ở bước 1")
                if "g" not in _ga: _ga["g"] = core.ga_cached(self.v_ga.get(), os.path.join(HOME, "cache"), log=self.say)
                return _ga["g"]
            for k in sel:
                try:
                    d_ = core.run_section(k, self.pkl, secs, ga_get, self.v_out.get(), log=self.say, tpl_dir=tpl)
                    info = summarize(d_ or {})
                except Exception as ex:
                    self.say(f"✗ {k}: {ex}")
                    info = {"kind": "", "H": "", "OD": "", "n": "", "status": ST_STOP, "evidence": [], "msg": str(ex), "trace": getattr(ex, "trace", [])}
                self.after(0, lambda k=k, info=info: (self._set_row(k, info), self.tree.selection_set(k), self.tree.see(k)))
            rows = {k: {"status": r["status"], "msg": r.get("msg") or "; ".join(e["name"] for e in r.get("evidence", []) if e.get("ok") is False)} for k, r in self.rows.items()}
            rp = qa.write_report(rows, self.v_out.get(), __version__, self.v_prj.get())
            self.say(f"Hoàn tất. Báo cáo cả dự án: {rp}")
        except Exception:
            err = traceback.format_exc(); self.say(err)
            self.after(0, lambda: (self._log_open or self.toggle_log()))
        finally:
            self.after(0, lambda: (self.prog.stop(), self.btn.configure(state="normal")))

    # ------------------------------------------------------------------ quy tắc soi (QC dạy app)
    def show_rules(self):
        """sổ quy tắc: cái gì app tự kiểm, cái gì mới tự làm, cái gì chưa làm được"""
        w = tk.Toplevel(self); w.title(f"Quy tắc app đã học – bản {__version__}"); w.geometry("820x640"); w.configure(bg=CARD)
        t = tk.Text(w, wrap="word", font=(F, 10), bg=CARD, fg=INK, relief="flat", padx=22, pady=16, spacing3=5); sb = ttk.Scrollbar(w, command=t.yview); t.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y"); t.pack(fill="both", expand=True)
        for tag, col in (("khoa", GREEN), ("lam", BLUE), ("chua", RED)): t.tag_configure(tag, foreground=col, font=(F, 9, "bold"))
        t.tag_configure("h", font=(F, 12, "bold"), spacing1=12)
        word = {"khoa": "TỰ LÀM + TỰ KIỂM", "lam": "TỰ LÀM", "chua": "CHƯA LÀM ĐƯỢC"}; last = None
        for g, s, st in rules.SO_QUY_TAC:
            if g != last: t.insert("end", g + "\n", "h"); last = g
            t.insert("end", word[st] + "  ", st); t.insert("end", s + "\n")
        t.configure(state="disabled")

    def open_rules(self):
        p = rules.ensure_file(self.v_out.get())
        if sys.platform.startswith("win"): os.startfile(p)
        else: self.say(f"File quy tắc: {p}")

    def teach(self):
        """QC sửa cách app hiểu 1 mã: tấm nhánh / vành thân ống / bỏ khỏi sketch. Ghi vào quy_tac.json của dự án, áp dụng cho mọi lần dựng sau."""
        from tkinter import simpledialog
        code = simpledialog.askstring(APP, "Mã (hoặc dãy mã) cần dạy app, vd TED1009 hoặc TED1009-1010:")
        if not code: return
        r = simpledialog.askstring(APP, f"{code.strip().upper()} là gì? Gõ 1 chữ:\n  nhanh = tấm của nhánh, không phải vành thân ống\n  vanh  = vành thân ống\n  bo    = không đưa vào sketch")
        r = {"nhánh": "nhanh", "vành": "vanh", "bỏ": "bo"}.get((r or "").strip().lower(), (r or "").strip().lower())
        if r not in ("nhanh", "vanh", "bo"): return messagebox.showinfo(APP, "Chỉ nhận: nhanh, vanh hoặc bo.")
        rules.add_special(self.v_out.get(), code, r)
        self.say(f"Đã ghi quy tắc: {code.strip().upper()} = {r} (file quy_tac.json trong thư mục kết quả). Dựng lại section để áp dụng.")
        messagebox.showinfo(APP, f"Đã ghi: {code.strip().upper()} = {r}.\nDựng lại section để áp dụng. Quy tắc này dùng cho mọi lần dựng sau của dự án.")

    # ------------------------------------------------------------------ bộ đề (số đã duyệt)
    def approve(self):
        sel = self.tree.selection()
        if not sel: return messagebox.showinfo(APP, "Chọn một section trong bảng trước.")
        k = sel[0]; p = self._result_file(k, ".json"); st = self.rows.get(k, {}).get("status")
        if st not in (ST_OK, ST_WARN) or not os.path.exists(p): return messagebox.showinfo(APP, "Chỉ duyệt được section đã dựng bằng bản app này (ĐẠT hoặc CẦN SOÁT).")
        if k in self.base:
            if messagebox.askyesno(APP, f"{k.title()} đã duyệt ngày {self.base[k].get('approved_at', '')}. Bỏ duyệt?"):
                qa.unapprove(k, self.v_out.get()); self.base = qa.approved(self.v_out.get()); self._set_row(k, self.rows[k])
            return
        extra = "\n\nSection này đang CẦN SOÁT – chỉ duyệt khi anh/chị đã soát các mục lệch." if st == ST_WARN else ""
        if not messagebox.askyesno(APP, f"Duyệt {k.title()}?\nApp sẽ khoá toàn bộ số đo của sketch này làm số chuẩn; mỗi bản app mới phải dựng lại ra đúng các số đó." + extra): return
        qa.approve(k, json.load(open(p, encoding="utf-8")), self.v_out.get(), __version__, os.environ.get("USERNAME", ""))
        self.base = qa.approved(self.v_out.get()); self._set_row(k, self.rows[k]); self.say(f"Đã duyệt {k} vào bộ đề ({len(self.base)} section).")

    def run_baseline(self):
        if not self.pkl: return messagebox.showwarning(APP, "Nạp PKL trước (bước 1).")
        self.base = qa.approved(self.v_out.get())
        if not self.base: return messagebox.showinfo(APP, "Bộ đề chưa có section nào.\nDựng sketch, soát xong thì chọn section và bấm 'Duyệt section này vào bộ đề'.")
        self.btn.configure(state="disabled"); self.prog.start(12); self.say(f"Chạy bộ đề: dựng lại {len(self.base)} section đã duyệt bằng bản {__version__} …")
        def work():
            try:
                secs = [self.docs(p) for p in self.v_sec.get().split(";") if p.strip()]; _ga = {}; core.RULES = rules.load(self.v_out.get())
                def ga_get():
                    if "g" not in _ga: _ga["g"] = core.ga_cached(self.v_ga.get(), os.path.join(HOME, "cache"), log=self.say)
                    return _ga["g"]
                res = qa.run_baseline(self.pkl, secs, ga_get, self.v_out.get(), core.run_section, log=self.say)
                bad = {k: v for k, v in res.items() if v}
                msg = (f"Bộ đề: {len(res) - len(bad)}/{len(res)} section khớp số đã duyệt." if not bad else
                       f"Bộ đề TRƯỢT {len(bad)}/{len(res)} section – bản {__version__} ra số khác số đã duyệt:\n\n" + "\n".join(f"{k.title()}: " + "; ".join(v[:3]) for k, v in list(bad.items())[:8])
                       + "\n\nĐừng dùng bản này cho các section đó; quay lại bản trong thư mục _ban_cu và báo lại.")
                self.store["baseline_checked"] = __version__; json.dump(self.store, open(CFG, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
                self.after(0, lambda: (self.b_base.configure(text=f"3 · Chạy bộ đề ({len(self.base)})", fg="#DCE3EA"), (messagebox.showwarning if bad else messagebox.showinfo)(APP, msg)))
            except Exception:
                self.say(traceback.format_exc())
            finally:
                self.after(0, lambda: (self.prog.stop(), self.btn.configure(state="normal")))
        threading.Thread(target=work, daemon=True).start()

    # ------------------------------------------------------------------ khác
    def open_path(self, p):
        if not os.path.isdir(p): return messagebox.showinfo(APP, "Chưa có thư mục kết quả.")
        if sys.platform.startswith("win"): os.startfile(p)
        else: subprocess.Popen(["xdg-open", p])
    def open_web(self):
        p = res_path("sketch-qc.html")
        if p: webbrowser.open("file:///" + os.path.abspath(p).replace("\\", "/"))
        else: webbrowser.open("https://github.com/themy1809-del/congcu/blob/main/cong-cu/sketch-qc.html")
    def _xin_phep_ai(self):
        """hỏi đồng ý gửi chữ ra ngoài và khoá API (một lần mỗi phiên) → True nếu dùng được"""
        from tkinter import simpledialog
        if self._ai_key: return True
        if not messagebox.askyesno(APP, "App sẽ gửi ra ngoài (Anthropic) hồ sơ dạng CHỮ của section này: mã cấu kiện, tên mặt cắt, số đo, vị trí chi tiết. KHÔNG gửi file bản vẽ, PKL hay hình.\n\nBản vẽ khách hàng là thông tin mật — anh/chị có đồng ý gửi phần chữ này không?"): return False
        k = simpledialog.askstring(APP, "Nhập khoá API Anthropic (chỉ giữ trong phiên làm việc này, không lưu ra đĩa):", show="*")
        self._ai_key = (k or "").strip(); return bool(self._ai_key)

    def sua_bang_loi(self):
        """QC nói muốn sửa gì → AI phân tích hồ sơ chữ và trả lệnh → app đo lại, vẽ lại. Có thể dùng không cần khoá API: chép sang Claude rồi dán lệnh về."""
        from . import ai, prompt, tongquat
        sel = self.tree.selection()
        if not sel or not self.pkl: return messagebox.showinfo(APP, "Nạp dữ liệu và chọn một section trong bảng trước.")
        k = sel[0]; info = self.rows.get(k, {}); rieng = info.get("status") == ST_OK or (info.get("evidence") and not any(e["name"] == "Mẫu tổng quát" for e in info["evidence"]))
        ten = k + " CHINH" if rieng else k      # section đã có công thức: giữ sketch gốc A1~A18, bản sửa nằm ở file riêng
        w = tk.Toplevel(self); w.title(f"Sửa {k.title()} bằng lời"); w.geometry("820x680"); w.configure(bg=CARD)
        tk.Label(w, text="1 · Anh/chị muốn sửa gì?  (vd: bỏ manhole, thêm cao độ gối, tách nozzle ra hình riêng)", bg=CARD, anchor="w").pack(fill="x", padx=12, pady=(10, 2))
        yc = tk.Text(w, height=4, wrap="word"); yc.pack(fill="x", padx=12)
        r1 = tk.Frame(w, bg=CARD); r1.pack(fill="x", padx=8, pady=6)
        tk.Label(w, text="2 · Trả lời của AI (tự điền khi gửi; hoặc dán khối JSON chép từ Claude vào đây)", bg=CARD, anchor="w").pack(fill="x", padx=12)
        tl = tk.Text(w, wrap="word"); tl.pack(fill="both", expand=True, padx=12, pady=4)
        r2 = tk.Frame(w, bg=CARD); r2.pack(fill="x", padx=8, pady=8)
        tk.Label(w, text="AI chỉ chọn mặt cắt, chi tiết và dim. Mọi con số do app đo lại từ bản vẽ." + (" Sketch A1~A18 gốc được giữ nguyên, bản sửa lưu tên “… CHINH”." if rieng else ""), bg=CARD, fg=MUTE, anchor="w").pack(fill="x", padx=12, pady=(0, 8))
        def docs_(): core.RULES = rules.load(self.v_out.get()); return [self.docs(p) for p in self.v_sec.get().split(";") if p.strip()]
        def ho_so(n=60000): return tongquat.ho_so(k, self.pkl[k], docs_(), loi_noi[0], info.get("status", "") + " " + info.get("msg", ""), info.get("trace", []), toi_da=n)
        loi_noi = [""]
        def chay(f, xong):
            loi_noi[0] = yc.get("1.0", "end").strip(); self.prog.start(12)
            def th():
                try: kq, er = f(), None
                except Exception as ex: kq, er = None, str(ex)
                def ve():
                    self.prog.stop()
                    if er:
                        if "401" in er: self._ai_key = ""
                        self.say("✗ " + er); return messagebox.showwarning(APP, er, parent=w)
                    xong(kq)
                self.after(0, ve)
            threading.Thread(target=th, daemon=True).start()
        def dien(s): tl.delete("1.0", "end"); tl.insert("end", s)
        def gui():
            if self._xin_phep_ai(): chay(lambda: ai.goi(self._ai_key, prompt.SUY_LUAN, ho_so()), dien)
        def may():
            m = ai.may_models()
            if not m:
                if messagebox.askyesno(APP, ai.MAY_HUONG_DAN + "\n\nMở trang tải Ollama ngay?", parent=w): webbrowser.open("https://ollama.com/download")
                return
            self.say(f"AI trên máy ({m[0]}) đang phân tích, có thể mất vài phút…"); chay(lambda: ai.hoi_may(m[0], prompt.SUY_LUAN, ho_so(30000)), dien)
        def chep():
            def xong(s): self.clipboard_clear(); self.clipboard_append(prompt.SUY_LUAN + "\n\n" + s); messagebox.showinfo(APP, "Đã chép prompt và hồ sơ chữ. Dán vào Claude, rồi chép khối JSON trả lời dán vào ô 2.\nHồ sơ có mã cấu kiện và số đo của khách hàng: chỉ dán vào tài khoản được phép dùng.", parent=w)
            chay(ho_so, xong)
        def ap():
            try: j, bo = tongquat.doc_lenh(tl.get("1.0", "end"))
            except ValueError as ex: return messagebox.showwarning(APP, str(ex), parent=w)
            hoi = [c.get("cau", "") for c in j["lenh"] if c["l"] == "hoi"]; nho = [c for c in j["lenh"] if c["l"] == "ghi_nho" and c.get("vai_tro") in ("bo", "than", "riser", "dai", "manhole")]
            ke = "\n".join("• " + x for x in j["suy_luan"][:7]) + (("\n\nAI HỎI:\n" + "\n".join("? " + x for x in hoi)) if hoi else "") + (("\n\nĐÃ CHẶN:\n" + "\n".join(bo)) if bo else "")
            if not messagebox.askyesno(APP, f"Áp {len(j['lenh']) - len(hoi)} lệnh vào {ten.title()}?\n\n{ke}"[:1800], parent=w): return
            for c in nho:
                if messagebox.askyesno(APP, f"Nhớ cho CẢ DỰ ÁN: mã {c.get('ma')} = {c['vai_tro']}?", parent=w): rules.add_prefix(self.v_out.get(), str(c.get("ma", "")), c["vai_tro"])
            def lam():
                os.makedirs(self.v_out.get(), exist_ok=True); json.dump(j, open(tongquat.tep_lenh(self.v_out.get(), ten), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
                return tongquat.build(ten, self.pkl[k], docs_(), self.v_out.get(), "QC chỉnh bằng lời: " + (loi_noi[0] or "phân tích lại")[:120], log=self.say)
            def xong(d):
                if not rieng: self._set_row(k, summarize(d))
                if messagebox.askyesno(APP, "Sketch đúng ý rồi? Lưu làm MẪU để section cùng kiểu, kể cả dự án khác, tự làm theo.\n(Chỉ lưu cách chọn hình và điểm đo, không lưu số đo.)", parent=w): tongquat.hoc_mau(ten, self.pkl[k], docs_(), j["lenh"]); self.say(f"Đã học mẫu từ {ten.title()}.")
                messagebox.showinfo(APP, f"Đã dựng lại {ten.title()}: {len(d['rows'])} điểm đo." + ("\n\nQC tự kiểm:\n" + "\n".join("• " + x for x in j["con_lai"]) if j["con_lai"] else ""), parent=w)
            chay(lam, xong)
        def go():
            p = tongquat.tep_lenh(self.v_out.get(), ten)
            if os.path.exists(p) and messagebox.askyesno(APP, f"Bỏ mọi lệnh đã lưu của {ten.title()}? File cũ được đổi tên, không xoá.", parent=w): os.replace(p, p + ".cu"); messagebox.showinfo(APP, "Đã bỏ. Dựng lại section để về bản gốc.", parent=w)
        self._btn(r1, "AI trên máy (miễn phí)", may, "primary").pack(side="left", padx=4); self._btn(r1, "Gửi Claude (có khoá API)", gui).pack(side="left", padx=4); self._btn(r1, "Chép prompt + hồ sơ", chep).pack(side="left", padx=4)
        self._btn(r2, "Áp dụng và dựng lại", ap, "primary").pack(side="left", padx=4); self._btn(r2, "Bỏ lệnh đã lưu", go).pack(side="left", padx=4)

    def ask_ai(self):
        """Tuỳ chọn: gửi NHẬT KÝ + bảng kiểm chứng chéo (dạng chữ) cho AI để giải thích lỗi. Không gửi bản vẽ/PKL."""
        from tkinter import simpledialog
        from . import ai
        m_may = ai.may_models()
        if not m_may and not self._ai_key:
            if not messagebox.askyesno(APP, "Máy này chưa có AI miễn phí (bấm “Sửa sketch bằng lời…” để xem cách cài).\n\nTrợ lý AI sẽ gửi ra ngoài (Anthropic): nội dung Nhật ký và bảng kiểm chứng chéo dạng chữ "
                                            "(có tên file, mã cấu kiện, số đo). KHÔNG gửi file bản vẽ, PKL hay hình.\n\nBản vẽ khách hàng là thông tin mật — anh/chị có đồng ý gửi phần chữ này không?"):
                return
            k = simpledialog.askstring(APP, "Nhập khoá API Anthropic (chỉ giữ trong phiên làm việc này, không lưu ra đĩa):", show="*")
            if not k: return
            self._ai_key = k.strip()
        q = simpledialog.askstring(APP, "Câu hỏi cho AI (để trống = hỏi vì sao lỗi / cần soát và nên làm gì):") or ""
        log_text = self.log.get("1.0", "end"); ev = self._last_evidence
        self.say("AI: đang hỏi…"); self.prog.start(12)
        if not self._log_open: self.toggle_log()
        def work():
            try: ans = ai.hoi_may(m_may[0], ai.SYSTEM, ai.build_payload(q, log_text, ev)["messages"][0]["content"], la_json=False) if m_may else ai.ask(self._ai_key, q, log_text, ev)
            except Exception as ex:
                ans = f"✗ {ex}"
                if "401" in str(ex): self._ai_key = ""
            self.after(0, lambda: (self.prog.stop(), self.say("AI trả lời:\n" + ans + "\n(AI chỉ gợi ý; số đo trên sketch vẫn do app lấy từ bản vẽ và kiểm chứng chéo.)")))
        threading.Thread(target=work, daemon=True).start()

    def help(self):
        p = res_path("README.md")
        messagebox.showinfo(APP, open(p, encoding="utf-8").read()[:3000] if p else "Xem README.md trong thư mục sketch-qc.")

def main():
    from . import autocad_lenh
    a = App(); a.after(300, lambda: autocad_lenh.cai(a.say))      # lệnh dồn số có sẵn trong AutoCAD ngay khi mở app
    a.mainloop()

if __name__ == "__main__":
    main()
