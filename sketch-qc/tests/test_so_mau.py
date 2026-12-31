# -*- coding: utf-8 -*-
"""So kết quả app với SỐ TRONG SKETCH MẪU của QC (nguồn độc lập, không phải số app tự sinh).
File số mẫu và bản vẽ là tài liệu mật, chỉ nằm trên máy: đặt biến SQC_SO_MAU trỏ tới file json. Không có biến → bỏ qua.
Kiểm ở cửa ngoài cùng: core.run_section → dữ liệu của sketch. Lệch từ 1 mm (chu vi: 3 mm) là TRƯỢT."""
import os, sys, json, glob, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

def so_tren_sketch(p, mau):
    """số QC đọc được trên file sketch: _dim = các dim phải có (đủ số lần), _so = cung của từng nozzle"""
    import ezdxf, re, math
    from collections import Counter
    if not ("_dim" in mau or "_so" in mau): return []
    m = ezdxf.readfile(p).modelspace()
    co = Counter(int(e.dxf.text) if e.dxf.text.isdigit() else math.floor(e.get_measurement() + 0.5) for e in m.query("DIMENSION"))
    lech = [f"thiếu dim {v}" for v, n in Counter(mau.get("_dim", [])).items() if co[v] < n]
    chu = {g.group(1): int(g.group(2)) for e in m.query("TEXT") if (g := re.match(r"(N\d+)  .*ARC .* = (\d+)$", e.dxf.text))}
    return lech + [f"cung {t} app {chu.get(t)} – mẫu {v}" for t, v in mau.get("_so", {}).items() if chu.get(t) != v]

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
            lech = [f"{n} app {d.get(n)} – mẫu {v}" for n, v in da["mau"].get(k, {}).items() if n[0] != "_" and (d.get(n) is None or abs(d[n] - v) >= (3 if n.startswith("circ") else 1))]
            lech += so_tren_sketch(os.path.join(out, "SKETCH_" + k.replace(" ", "_") + ".dxf"), da["mau"].get(k, {}))
            print(("TRUOT " if lech else "DAT   ") + f"{ten} {k} " + "; ".join(lech)); bad += bool(lech)
    return bad

def test_so_mau(): assert run() == 0

if __name__ == "__main__": sys.exit(1 if run() else 0)
