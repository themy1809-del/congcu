"""Máy tính sketch chạy ngầm cho giao diện mới: nhận lệnh JSON từng dòng ở stdin, trả JSON từng dòng ở stdout.
Lệnh {id, lenh, ...} → {id, ok, kq} hoặc {id, ok: false, loi}; trong lúc chạy có thêm {su_kien: 'nhat_ky' | 'section', ...}."""
import json, os, sys, time, traceback

class May:
    def __init__(self, ra): self.ra = ra; self.cache = {}; self.da = {}; self.pkl = {}
    def gui(self, **k): self.ra.write(json.dumps(k, ensure_ascii=False) + "\n"); self.ra.flush()
    def noi(self, s): self.gui(su_kien="nhat_ky", chu=str(s))

    def chao(self, **_): from . import __version__; return {"ban": __version__}
    def nap(self, ten="", pkl="", ga="", mat_cat=(), nozzle="", ket_qua="", **_):
        """nạp dự án: chỉ đọc checklist, bản vẽ đọc khi dựng"""
        from . import core
        if not pkl or not os.path.exists(pkl): raise ValueError("chưa chọn checklist (xlsx)")
        if not ket_qua: raise ValueError("chưa chọn thư mục kết quả")
        os.makedirs(ket_qua, exist_ok=True); self.pkl = core.load_pkl(pkl); self.da = dict(ten=ten, pkl=pkl, ga=ga, mat_cat=list(mat_cat), nozzle=nozzle, ket_qua=ket_qua); self._noz()
        return {"section": [self.dong(k) for k in sorted(self.pkl, key=lambda k: (len(k), k))]}
    def _noz(self):
        from . import core, phieu, khung, rules
        core.NOZ = None; khung.PROJECT = self.da["ten"]; core.RULES = rules.load(self.da["ket_qua"])
        if self.da["nozzle"]:
            try: core.NOZ = phieu.doc_nozzle(self.da["nozzle"])
            except Exception as ex: self.noi(f"! Không đọc được nozzle schedule: {ex}")
    def dong(self, k, loi=None):
        from . import sua
        r = {"ten": k, "so_ma": len(self.pkl.get(k, [])), "tt": "chua", "loai": "", "cao": None, "od": None, "loi": loi or "", "luc": None}; p = sua.goc(self.da["ket_qua"], k) + ".json"
        if loi: return {**r, "tt": "dung"}
        if os.path.exists(p):
            try: d = json.load(open(p, encoding="utf-8"))
            except Exception: return r
            ev = d.get("evidence"); lech = [e["name"] for e in ev or [] if e.get("ok") is False]
            r.update(tt="soat" if ev is None or lech else "dat", loai=LOAI.get(d.get("template") or "", "Thân ống" if not d.get("template") else d["template"]), cao=d.get("H"), od=d.get("OD_top", d.get("OD")), loi="; ".join(lech), luc=os.path.getmtime(p), co_ao=bool(d.get("co_ao")))
        return r
    def _doc(self, p):
        from . import core
        k = (p, os.path.getmtime(p))
        if k not in self.cache: t = time.time(); self.noi(f"Đang đọc {os.path.basename(p)}"); self.cache[k] = core.read_any(p, self.noi); self.noi(f"Đọc xong {os.path.basename(p)} ({time.time() - t:.0f} giây)")
        return self.cache[k]
    def dung(self, section=(), **_):
        from . import core, sua, qa, __version__
        if not self.da.get("mat_cat"): raise ValueError("chưa chọn tờ mặt cắt (DXF hoặc DWG)")
        docs = [self._doc(p) for p in self.da["mat_cat"]]; out = self.da["ket_qua"]; g = {}; self._noz()
        def ga():
            if not self.da["ga"]: raise ValueError("section thân ống cần bản vẽ GA")
            if "g" not in g: g["g"] = core.ga_cached(self.da["ga"], os.path.join(os.path.expanduser("~"), ".sketchqc", "cache"), log=self.noi)
            return g["g"]
        for i, k in enumerate(section):
            self.gui(su_kien="section", ten=k, tt="dang", thu=i + 1, tong=len(section)); loi = None
            try: core.run_section(k, self.pkl, docs, ga, out, log=self.noi); sua.ap_lai(out, k, self.noi); self._phieu(k, True)
            except Exception as ex: loi = str(ex); self.noi(f"{k} dừng: {ex}")
            self.gui(su_kien="section", thu=i + 1, tong=len(section), **self.dong(k, loi))
        try: qa.write_report({r["ten"]: {"status": TT[r["tt"]], "msg": r["loi"]} for r in map(self.dong, self.pkl)}, out, __version__, self.da["ten"])
        except Exception as ex: self.noi(f"! Chưa ghi được báo cáo dự án: {ex}")
        return {}
    def _phieu(self, k, chi_khi_sua=False):
        """phiếu kiểm soát theo đúng số điểm sau khi sửa"""
        from . import core, phieu, sua
        out = self.da["ket_qua"]
        if chi_khi_sua and not os.path.exists(sua._nho(out, k)): return
        try: phieu.lap(k, self.pkl.get(k, []), json.load(open(sua.goc(out, k) + ".json", encoding="utf-8")), out, core.NOZ, tuple(core.SKIP_PREFIX), self.noi)
        except PermissionError as ex: self.noi(f"! Phiếu kiểm soát đang mở nên chưa ghi lại được, đóng file rồi sửa lại: {os.path.basename(str(ex.filename or ''))}")
    def xem(self, section, **_):
        from . import sua
        return sua.xem(self.da["ket_qua"], section)
    def sua(self, section, xoa=(), them=(), **_):
        from . import sua
        doi, moi = sua.ap_dung(self.da["ket_qua"], section, xoa, them); self._phieu(section); return {"doi": doi, "moi": moi, **sua.xem(self.da["ket_qua"], section)}
    def hoan_tac(self, section, **_):
        from . import sua
        sua.hoan_tac(self.da["ket_qua"], section); self._phieu(section); return sua.xem(self.da["ket_qua"], section)

TT = {"chua": "Chưa dựng", "dat": "Đạt", "soat": "Cần soát", "dung": "Dừng"}
LOAI = {"con-dong-tam": "Côn đồng tâm", "con-lech-tam": "Côn lệch tâm", "ong-cat-xien": "Ống cắt xiên", "tong-quat": "Tổng quát", "vanh-riser": "Vành riser"}
LENH = ("chao", "nap", "dung", "xem", "sua", "hoan_tac")

def chay(vao=None, ra=None):
    vao = vao or open(0, encoding="utf-8", closefd=False); ra = ra or open(os.dup(1), "w", encoding="utf-8", newline="\n"); m = May(ra)
    sys.stdout = sys.stderr      # thư viện nào lỡ in ra thì không lẫn vào kênh trả lời
    for dong in vao:
        if not dong.strip(): continue
        q = {}
        try:
            q = json.loads(dong); lenh = q.pop("lenh")
            if lenh == "thoat": break
            if lenh not in LENH: raise ValueError(f"không có lệnh {lenh}")
            i = q.pop("id", None); m.gui(id=i, ok=True, kq=getattr(m, lenh)(**q))
        except Exception as ex:
            if not isinstance(ex, (ValueError, OSError)): m.noi(traceback.format_exc())
            m.gui(id=q.get("id", locals().get("i")), ok=False, loi=str(ex) or type(ex).__name__)

if __name__ == "__main__": chay()
