# -*- coding: utf-8 -*-
"""Chạy cả dự án, báo cáo theo nhóm nguyên nhân, và BỘ ĐỀ (số đã duyệt) để bản mới không làm sai section đã đúng.
Số đã duyệt lưu ở <thư mục kết quả>/_da_duyet/ trên máy QC — không đưa lên GitHub."""
import os, re, json, time
from collections import defaultdict

TOL = 0.5   # mm – lệch từ mức này so với số đã duyệt là TRƯỢT

def status_of(data):
    ev = (data or {}).get("evidence")
    if ev is None: return "ĐÃ DỰNG"
    return "CẦN SOÁT" if any(e.get("ok") is False for e in ev) else "ĐẠT"

def cause_of(msg: str) -> str:
    """gom lỗi theo nhóm nguyên nhân (bỏ số, mã cấu kiện)"""
    m = msg or ""
    for pat, name in ((r"côn nối tiếp", "2 đoạn côn nối tiếp – hình vẽ và ghi chú Tekla không khớp"), (r"cần đúng 1 mã RSD", "Vành riser nhiều mã RSD – mẫu mới nhận 1 mã"),
                      (r"chưa có mẫu đo", "Loại cấu kiện chưa có mẫu đo"), (r"không tìm thấy mặt cắt có mark", "Không thấy mặt cắt có mark của vành (thiếu tờ SECTIONS?)"),
                      (r"Không nhận ra vỏ", "Không nhận ra vỏ trên mặt cắt"), (r"đỉnh tấm vành cuối|biên vỏ|chiều cao trên GA|chiều dài đo", "Không xác định được 2 đầu section trên GA"),
                      (r"cần file GA", "Thiếu file GA"), (r"TỰ KIỂM|tự kiểm", "Tự kiểm bản vẽ không đạt")):
        if re.search(pat, m): return name
    return "Khác: " + re.sub(r"\d+", "#", m)[:70]

def run_all(keys, pkl, sec_docs, ga_get, out_dir, runner, log=print, on_row=None):
    """runner = core.run_section. Trả về {key: {"status","msg","data"}}"""
    rows = {}
    for k in keys:
        try:
            d = runner(k, pkl, sec_docs, ga_get, out_dir, log=log)
            rows[k] = {"status": status_of(d), "msg": "; ".join(f"{e['name']}" for e in (d or {}).get("evidence", []) if e.get("ok") is False), "data": d}
        except Exception as ex:
            log(f"✗ {k}: {ex}"); rows[k] = {"status": "DỪNG", "msg": str(ex), "data": None}
        if on_row: on_row(k, rows[k])
    return rows

def write_report(rows: dict, out_dir: str, version: str, project: str = "") -> str:
    """BAO_CAO_DU_AN.txt: tổng hợp + section dừng gom theo nguyên nhân + section cần soát"""
    os.makedirs(out_dir, exist_ok=True); p = os.path.join(out_dir, "BAO_CAO_DU_AN.txt")
    n = len(rows); cnt = defaultdict(int)
    for r in rows.values(): cnt[r["status"]] += 1
    short = lambda k: k.replace("SECTION ", "")
    L = [f"BÁO CÁO CHẠY DỰ ÁN {project} – Sketch QC {version} – {time.strftime('%d/%m/%Y %H:%M')}", "",
         f"Tổng {n} section: {cnt['ĐẠT']} đạt · {cnt['CẦN SOÁT']} cần soát · {cnt['DỪNG']} dừng" + (f" · {cnt['chưa dựng']} chưa dựng" if cnt.get("chưa dựng") else ""),
         f"App tự dựng được {(cnt['ĐẠT'] + cnt['CẦN SOÁT']) * 100 // max(n, 1)}% số section.", ""]
    grp = defaultdict(list)
    for k, r in rows.items():
        if r["status"] == "DỪNG": grp[cause_of(r["msg"])].append(k)
    if grp:
        L.append("SECTION DỪNG – theo nhóm nguyên nhân (nhóm nhiều section nhất ở trên):")
        for c, ks in sorted(grp.items(), key=lambda x: -len(x[1])):
            L.append(f"  [{len(ks)}] {c}: " + ", ".join(short(k) for k in ks))
            L.append(f"        ví dụ {short(ks[0])}: {rows[ks[0]]['msg'][:200]}")
        L.append("")
    warn = [k for k, r in rows.items() if r["status"] == "CẦN SOÁT"]
    if warn:
        L.append("SECTION CẦN SOÁT (đã xuất sketch, có mục kiểm chứng lệch):")
        for k in warn: L.append(f"  {short(k)}: {rows[k]['msg'][:160]}")
        L.append("")
    ok = [short(k) for k, r in rows.items() if r["status"] == "ĐẠT"]
    if ok: L.append("SECTION ĐẠT: " + ", ".join(ok))
    open(p, "w", encoding="utf-8").write("\n".join(L) + "\n"); return p

# ----------------------------------------------------------------------------- bộ đề: số đã duyệt
def _store(out_dir): return os.path.join(out_dir, "_da_duyet")
def _fname(key): return key.replace(" ", "_") + ".json"

def snapshot(data: dict) -> dict:
    """phần cần khoá của 1 sketch: mọi số đo theo thứ tự + chiều cao + đường kính + số hình"""
    return {"section": data.get("section"), "H": data.get("H"), "OD": data.get("OD_top", data.get("OD")),
            "dims": [[d.get("name"), round(float(d["value"]), 1)] for d in data.get("dims", []) if isinstance(d.get("value"), (int, float))],
            "figs": len(data.get("figs", data.get("figures", []))) or None}

def approve(key: str, data: dict, out_dir: str, version: str, who: str = "") -> str:
    os.makedirs(_store(out_dir), exist_ok=True); p = os.path.join(_store(out_dir), _fname(key))
    s = snapshot(data); s.update({"key": key, "approved_at": time.strftime("%Y-%m-%d %H:%M"), "approved_with": version, "approved_by": who})
    json.dump(s, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1); return p

def approved(out_dir: str) -> dict:
    out = {}; d = _store(out_dir)
    if os.path.isdir(d):
        for f in sorted(os.listdir(d)):
            if f.endswith(".json"):
                try: s = json.load(open(os.path.join(d, f), encoding="utf-8")); out[s.get("key") or f[:-5].replace("_", " ")] = s
                except Exception: pass
    return out

def unapprove(key: str, out_dir: str):
    p = os.path.join(_store(out_dir), _fname(key))
    if os.path.exists(p): os.replace(p, p + ".bo")   # không xoá hẳn

def compare(base: dict, data: dict) -> list:
    """so sketch mới với số đã duyệt → danh sách khác biệt (rỗng = khớp)"""
    if data is None: return ["bản này KHÔNG dựng được section đã duyệt"]
    new = snapshot(data); diff = []
    for nm in ("H", "OD"):
        a, b = base.get(nm), new.get(nm)
        if isinstance(a, (int, float)) and isinstance(b, (int, float)) and abs(a - b) >= TOL: diff.append(f"{nm}: đã duyệt {a:g} → nay {b:g}")
    bd, nd = base.get("dims", []), new.get("dims", [])
    if len(bd) != len(nd): diff.append(f"số điểm đo: đã duyệt {len(bd)} → nay {len(nd)}")
    for i, (a, b) in enumerate(zip(bd, nd)):
        if a[0] != b[0]: diff.append(f"điểm thứ {i + 1}: tên {a[0]} → {b[0]}")
        elif abs(a[1] - b[1]) >= TOL: diff.append(f"{a[0]}: đã duyệt {a[1]:g} → nay {b[1]:g}")
    return diff

def run_baseline(pkl, sec_docs, ga_get, out_dir, runner, log=print) -> dict:
    """dựng lại mọi section đã duyệt vào thư mục tạm, so với số đã duyệt. Trả {key: [khác biệt]}"""
    import tempfile
    base = approved(out_dir); res = {}
    tmp = tempfile.mkdtemp(prefix="sketchqc_bode_")
    for k, b in base.items():
        try: d = runner(k, pkl, sec_docs, ga_get, tmp, log=lambda s: None)
        except Exception as ex: d = None; log(f"  bộ đề ✗ {k}: {ex}")
        res[k] = compare(b, d)
        log(f"  bộ đề {'✓' if not res[k] else '✗ TRƯỢT'} {k}" + ("" if not res[k] else ": " + "; ".join(res[k][:4])))
    return res
