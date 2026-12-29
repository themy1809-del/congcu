# -*- coding: utf-8 -*-
"""So kết quả app với SỐ TRONG SKETCH MẪU của QC (nguồn độc lập, không phải số app tự sinh).
File số mẫu và bản vẽ là tài liệu mật, chỉ nằm trên máy: đặt biến SQC_SO_MAU trỏ tới file json. Không có biến → bỏ qua.
Kiểm ở cửa ngoài cùng: core.run_section → dữ liệu của sketch. Lệch từ 1 mm (chu vi: 3 mm) là TRƯỢT."""
import os, sys, json, glob, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

def run():
    p = os.environ.get("SQC_SO_MAU")
    if not p or not os.path.exists(p): print("BO QUA test_so_mau: chưa đặt SQC_SO_MAU"); return 0
    import ezdxf
    from sketchqc import core
    bad = 0; out = tempfile.mkdtemp()
    for ten, da in json.load(open(p, encoding="utf-8"))["du_an"].items():
        pkl = core.load_pkl(da["pkl"]); ga = core.ga_cached(da["ga"], os.path.join(tempfile.gettempdir(), "sqc_ga"), log=lambda s: None)
        docs = [ezdxf.readfile(f) for f in sorted(glob.glob(da["sections_glob"])) if os.path.abspath(f) != os.path.abspath(da["ga"])]
        for k in list(da["mau"]) + da.get("phai_dung_duoc", []):
            try: d = core.run_section(k, pkl, docs, lambda: ga, out, log=lambda s: None)
            except Exception as ex: print(f"TRUOT {ten} {k}: {str(ex)[:160]}"); bad += 1; continue
            lech = [f"{n} app {d.get(n)} – mẫu {v}" for n, v in da["mau"].get(k, {}).items() if d.get(n) is None or abs(d[n] - v) >= (3 if n.startswith("circ") else 1)]
            print(("TRUOT " if lech else "DAT   ") + f"{ten} {k} " + "; ".join(lech)); bad += bool(lech)
    return bad

def test_so_mau(): assert run() == 0

if __name__ == "__main__": sys.exit(1 if run() else 0)
