# -*- coding: utf-8 -*-
"""SUY LUẬN THEO GIẢ THUYẾT – khi công thức chọn theo mã không dựng được.
App không đoán: mỗi giả thuyết (ống nghiêng, côn không ghi chú, ống có nhánh, đầu cắt xiên…) được ĐO thử trên bản vẽ; chỉ nhận khi các số đo tự khớp với nguồn thứ hai
(tổng cao tấm, khối lượng trong checklist, dim ghi trên hình). Không giả thuyết nào khớp thì mới dùng mẫu tổng quát."""
import re, math
from collections import defaultdict
from . import core

def so_ted(items): return {int(re.sub(r"\D", "", core.norm_code(str(i["code"])))) for i in items if re.search(r"TED\d", str(i["code"]).upper())}

def goc_nghieng(ga, items):
    """góc của trục ống so với phương ngang/đứng quanh các mũi tên nhãn: phương (mod 90°) chiếm nhiều chiều dài nét nhất"""
    nums = so_ted(items); T = [t for (p, a, b), t in (ga.get("tips") or {}).items() if set(range(a, b + 1)) & nums]
    if not T: return None
    sc = ga.get("scale") or 100; R_ = 4500 / sc; w = defaultdict(float)
    for q in ga["geo"].segs:
        if q[0] != "Part": continue
        L = math.dist(q[1:3], q[3:5]); mx, my = (q[1] + q[3]) / 2, (q[2] + q[4]) / 2
        if L * sc < 800 or not any(math.hypot(mx - x, my - y) < R_ for x, y in T): continue
        w[round(math.degrees(math.atan2(q[4] - q[2], q[3] - q[1])) % 90, 1) % 90] += L
    if not w: return None
    g = max(w, key=w.get); return g if 1 < g < 89 and w[g] > 0.4 * sum(w.values()) else None

def chieu_tang(ga, items, huong):
    """xếp các hướng xoay: hướng làm số vành TĂNG dần từ đáy lên đứng trước. Trên cả tuyến ống, landing bar của mỗi section nằm ở đầu có số vành nhỏ."""
    nums = so_ted(items); T = [((a + b) / 2, t) for (p, a, b), t in (ga.get("tips") or {}).items() if p == "TED"]; m = [q for q in T if any(abs(q[0] - n) <= 2 for n in nums)]
    if not m: return huong
    c = m[0][1]; T = sorted(T, key=lambda q: math.dist(q[1], c))[:7]; n0 = sum(q[0] for q in T) / len(T); x0 = sum(q[1][0] for q in T) / len(T); y0 = sum(q[1][1] for q in T) / len(T)
    def diem(deg): r = math.radians(deg); return sum((q[0] - n0) * ((q[1][0] - x0) * math.sin(r) + (q[1][1] - y0) * math.cos(r)) for q in T)
    return sorted(huong, key=lambda h: -diem(h))

def con_hinh_hoc(items, sec_docs):
    """đoạn côn không có ghi chú Ø(AxB): trên mặt cắt có hai vỏ khác đường kính, cùng bề dày tấm, và CẢ HAI đường kính đều được bản vẽ ghi dim → [(tên mặt cắt, nhỏ, lớn, dày)]"""
    from .tongquat import doc_dim
    ma = {core.norm_code(str(i["code"])) for i in items if re.search(r"TED\d", str(i["code"]).upper())}
    thk = next((float(m.group(1)) for i in items if re.search(r"TED\d", str(i["code"]).upper()) for m in [re.match(r"PL\s*(\d+(?:\.\d+)?)\s*X", str(i.get("profile") or "").upper())] if m), None); ra = []
    if not thk: return ra
    for d in sec_docs:
        for vid, ins in core.group_views(d).items():
            if not {core.norm_code(k) for k in core.view_marks(d, ins)} & ma: continue
            t = core.view_title(d, ins); S = t[2]
            if not S: continue
            g = core.cung_gay(core.walk_view(d, ins, kinds=("Part",)), S); r = [x["r"] for x in core.ring_radii(g, S)]; D = {z[4] for z in doc_dim(d, ins, S)[0]}
            od = sorted({round(2 * a) for a in r if any(abs(2 * a - v) <= 1.5 for v in D) and any(abs(a - b - thk) <= 1.2 for b in r)}); gop = [o for i, o in enumerate(od) if i == 0 or o - od[i - 1] > 20]
            if len(gop) == 2 and gop[1] - gop[0] > 100: ra.append((str(t[1]), float(gop[0]), float(gop[1]), thk))
    return ra

def cac_gia_thuyet(key, pkl, sec_docs, ga, out_dir, log, tpl_dir=None):
    """[(tên, hàm dựng)] theo thứ tự nên thử"""
    items = pkl[key]; ra = []
    def ong(huong):
        m = core.build_model(key, pkl, sec_docs, ga, log=log, huong=huong); m.sec_docs = sec_docs
        core.note("3 mặt cắt", "; ".join(f"vành {r.codes[0]}~{r.codes[-1][-4:]} → mặt cắt {r.view_num}" for r in m.rings)); return core.draw_section(m, out_dir, log=log, tpl_dir=tpl_dir)
    g = goc_nghieng(ga, items)
    if g: ra.append((f"ống nằm nghiêng {g:g}° trên GA", lambda: ong(chieu_tang(ga, items, [90 - g, 180 - g, 270 - g, 360 - g]))))
    nums = so_ted(items); T = [(p, a, b) for p, a, b in (ga.get("tips") or {}) if set(range(a, b + 1)) & nums]
    if T and not g: ra.append(("thân ống thẳng, đọc theo mũi tên nhãn (bỏ tấm nhánh, vòng khớp giãn nở ở cạnh)", lambda: ong(chieu_tang(ga, items, [0, 90, 180, 270]))))
    co = con_hinh_hoc(items, sec_docs)
    if len(co) == 1:
        def con():
            from . import cone; return cone.build_cone(key, items, sec_docs, ga, out_dir, log=log, note=core.note, cones=co)
        ra.append((f"đoạn côn Ø{co[0][1]:g}→Ø{co[0][2]:g} không có ghi chú Tekla", con))
    return ra

def thu(key, pkl, sec_docs, ga, out_dir, vi_sao, log=print, tpl_dir=None):
    """thử từng giả thuyết; trả (kết quả, None) hoặc (None, lý do từng giả thuyết trượt)"""
    D = list(sec_docs) if isinstance(sec_docs, (list, tuple)) else [sec_docs]; loi = []
    for ten, ham in cac_gia_thuyet(key, pkl, D, ga, out_dir, log, tpl_dir):
        try:
            d = ham(); core.note("4 suy luận", f"công thức thường không khớp ({vi_sao[:120]}) → giả thuyết “{ten}”: đo được và khớp, nhận"); d["gia_thuyet"] = ten; return d, None
        except (ValueError, TypeError, KeyError, IndexError, ZeroDivisionError) as ex: loi.append(f"{ten}: {ex}"); core.note("4 suy luận", f"giả thuyết “{ten}” trượt: {str(ex)[:160]}")
    return None, "; ".join(loi)
