# -*- coding: utf-8 -*-
"""Mẫu đo ĐOẠN CÔN ĐỒNG TÂM – theo sketch mẫu của người dùng.
Quy tắc: A1–A4 ID trong landing bar ở đầu NHỎ (đáy); A5–A8 OD đầu LỚN (đỉnh); A9 chu vi đáy đo cách đáy côn 20 mm, A10 chu vi đỉnh;
A11–A14 cao theo trục từ mặt trên landing bar tới đỉnh; A15–A18 chéo từ góc trong mặt dưới landing bar lên góc ngoài đỉnh đối diện;
A19–A22 khoảng lệch ngang giữa mép ngoài đỉnh và mép ngoài landing bar. 1 hình chiếu đứng, nhãn gộp 2 góc."""
import os, re, json, math
from . import core
from .core import Sketch, ang_pt

OFFSET_C9 = 20.0   # mm – chu vi đáy đo cách đáy côn 20 mm (ghi trên sketch mẫu)

def _view_of(sec_docs, title):
    for d in (sec_docs if isinstance(sec_docs, (list, tuple)) else [sec_docs]):
        for vid, ins in core.group_views(d).items():
            if str(core.view_title(d, ins)[1]) == str(title): return d, ins, core.view_title(d, ins)[2] or 50
    return None

def _near(vals, target, tol):
    c = [v for v in vals if abs(v - target) <= tol]
    return min(c, key=lambda v: abs(v - target)) if c else None

def _levels(gr, sc, tx, ty, min_w):
    """các đường vòng vẽ SUỐT bề rộng ống quanh mũi tên nhãn (tx, ty) trên GA đã xoay trục ống thành phương y → [(y, bề rộng mm)]"""
    rows = {}
    for kd, x1, y1, x2, y2, *_ in gr["geo"].segs:
        if kd in ("Part", "EdgeChamfer") and abs(y1 - y2) < 2e-3 and abs(ty - y1) < 6000 / sc:
            a, b = min(x1, x2), max(x1, x2)
            if b - a >= 0.1: rows.setdefault(round(y1, 3), []).append((a, b))
    merged = {}   # gộp các đường cách nhau < 0,002 đơn vị (cùng 1 đường, lệch do làm tròn)
    for y in sorted(rows):
        k0 = next((m_ for m_ in merged if abs(m_ - y) <= 0.002), None)
        merged.setdefault(y if k0 is None else k0, []).extend(rows[y])
    lev = []
    for y, ss in merged.items():
        lo = min(a for a, b in ss); hi = max(b for a, b in ss); tot = sum(b - a for a, b in ss)
        if lo - 0.5 <= tx <= hi + 0.5 and (hi - lo) * sc >= min_w and tot >= 0.9 * (hi - lo): lev.append((y, (hi - lo) * sc))
    return sorted(lev)

def _nums_in_view(items, sec_docs, vt):
    v = _view_of(sec_docs, vt)
    marks = {core.norm_code(k) for k in core.view_marks(v[0], v[1])} if v else set()
    return {int(re.sub(r"\D", "", core.norm_code(i["code"]))) for i in items if re.search(r"TED\d", str(i["code"]).upper()) and core.norm_code(str(i["code"])) in marks}

LECH_MIN = 3.0   # mm – tâm hai đầu cách nhau quá mức này là côn lệch tâm

def _lech_tam(geo, s, r_small, c_big):
    """→ ((dx, dy) mm từ tâm đầu nhỏ tới tâm đầu lớn, tâm đầu nhỏ theo đơn vị bản vẽ)"""
    q = [a for a in geo.arcs if abs(a[3] * s - r_small) <= 0.6]
    if not q: q = [a for a in core.cung_gay(geo, s).arcs if abs(a[3] * s - r_small) <= 0.6]
    if not q: raise ValueError("mặt cắt côn: không thấy cung đầu nhỏ để kiểm tâm")
    c = (sum(a[1] for a in q) / len(q), sum(a[2] for a in q) / len(q))
    return ((c_big[0] - c[0]) * s, (c_big[1] - c[1]) * s), c

def lech_tam(r_s, r_b, r_li, r_lo, H, t, ecc):
    """Các số khác nhau theo từng phía của côn lệch tâm (0° = đỉnh hình, ngược chiều kim đồng hồ).
    lech[a]: từ mép ngoài landing bar tại vạch a° ra mép ngoài đỉnh, đo theo tia qua TÂM ĐẦU NHỎ (dây dọi tại vạch a°).
    cheo[a]: từ góc trong landing bar phía đối diện lên góc ngoài đỉnh phía a°, trên hình chiếu đứng; thuoc[a]: chiều dài thước kéo thật giữa vạch đối diện ở đáy và vạch a° ở đỉnh."""
    lech, cheo, thuoc = {}, {}, {}
    for a in (0, 90, 180, 270):
        ux, uy = ang_pt((0, 0), 1, a); doc = ecc[0] * ux + ecc[1] * uy; ngang = ecc[1] * ux - ecc[0] * uy
        lech[a] = doc + math.sqrt(r_b ** 2 - ngang ** 2) - r_lo
        cheo[a] = math.hypot(r_li + r_b + doc, H + t); thuoc[a] = math.hypot(cheo[a], ngang)
    return {"lech": lech, "cheo": cheo, "thuoc": thuoc}

def measure(key, items, sec_docs, ga, note=lambda *a: None, cone=None, nums=None, big_tol=3):
    cones = [cone] if cone else core.cone_notes(items, sec_docs)
    if len(cones) != 1: raise ValueError(f"mẫu côn đồng tâm nhận 1 đoạn côn mỗi section; section này có {len(cones)} đoạn ({'; '.join(f'Ø{a:g}→Ø{b:g}' for _, a, b, _ in cones)}) – chưa có mẫu cho côn nối tiếp")
    vt, small, big, thk = cones[0]
    v = _view_of(sec_docs, vt)
    if not v: raise ValueError(f"không mở được mặt cắt {vt}")
    d, ins, s = v
    geo = core.walk_view(d, ins, kinds=("Part",))
    radii = sorted({round(x["r"], 2) for x in core.ring_radii(geo, s)})
    r_big = _near(radii, big / 2, big_tol); r_small = _near(radii, small / 2, 3)
    if r_big is None or r_small is None:      # vỏ có thể bị Tekla xuất thành đoạn thẳng ngắn
        geo = core.cung_gay(geo, s); radii = sorted({round(x["r"], 2) for x in core.ring_radii(geo, s)}); r_big = _near(radii, big / 2, big_tol); r_small = _near(radii, small / 2, 3)
    if r_big is None or r_small is None: raise ValueError(f"mặt cắt {vt}: không thấy cung Ø{small:g} hoặc Ø{big:g} như ghi chú Tekla (bán kính có: {radii})")
    r_small_in = _near(radii, r_small - thk, 2) or (r_small - thk)
    lb_in = [r for r in radii if r_small_in - 60 <= r < r_small_in - 3]
    lb_out = [r for r in radii if r_small + 40 <= r <= r_small + 400 and abs(r - r_big) > 3 and abs(r - (r_big - thk)) > 3]
    if not lb_in or not lb_out: raise ValueError(f"mặt cắt {vt}: không thấy landing bar ở đầu nhỏ Ø{small:g} (bán kính có: {radii})")
    r_lb_in, r_lb_out = min(lb_in), max(lb_out)
    bc = [a for a in geo.arcs if abs(a[3] * s - r_big) <= 0.6]
    center = (sum(a[1] for a in bc) / len(bc), sum(a[2] for a in bc) / len(bc))
    # côn LỆCH TÂM: tâm đầu lớn khác tâm đầu nhỏ → landing bar phải đo từ tâm đầu nhỏ, và 4 phía không bằng nhau
    ecc, tam_nho = _lech_tam(geo, s, r_small, center)
    if math.hypot(*ecc) > LECH_MIN: center = tam_nho
    else: ecc = None
    r_lb_in, r_lb_out = core.true_r(geo, s, r_lb_in, center), core.true_r(geo, s, r_lb_out, center)
    note("3 mặt cắt", f"mặt cắt {vt} cho cả 2 đầu côn: đầu nhỏ OD {2*r_small:.1f}, đầu lớn OD {2*r_big:.1f}, landing bar ID {2*r_lb_in:.1f} / OD {2*r_lb_out:.1f}")
    from .tongquat import doc_dim
    ghi_ = {z[4] for z in doc_dim(d, ins, s)[0]} | {small, big}      # kích thước và ghi chú O.D. trên bản vẽ
    if ecc:
        e = math.hypot(*ecc); note("4 ghi chú", f"côn LỆCH TÂM: tâm đầu lớn lệch {e:.1f} so với tâm đầu nhỏ; bản vẽ ghi {min(ghi_, key=lambda v_: abs(v_ - e), default='không có')}")
    def theo_ban_ve(r):      # đường kính có ghi dim trên bản vẽ mà cung lệch dưới 1,2 mm → hiện đúng số bản vẽ
        g = min(ghi_, key=lambda v_: abs(v_ - 2 * r), default=None); return g / 2 if g and abs(g - 2 * r) <= 1.2 and math.floor(2 * r + 0.5) != math.floor(g + 0.5) else r
    r_big, r_small = theo_ban_ve(r_big), theo_ban_ve(r_small)
    # ---- chiều dài theo trục trên GA: đi theo mũi tên nhãn tới tấm côn, lấy các đường vòng vẽ suốt bề rộng ở 2 phía
    nums = nums or {int(re.sub(r"\D", "", core.norm_code(i["code"]))) for i in items if re.search(r"TED\d", str(i["code"]).upper())}
    best = None
    for k in (1, 2, 0, 3):
        gr = core.ga_rot(ga, k) if k else ga
        sc = gr.get("scale") or 100
        tips = [v_ for kk, v_ in (gr.get("tips") or {}).items() if set(range(kk[1], kk[2] + 1)) & nums]
        if not tips: continue
        tx, ty = tips[0]
        lev = _levels(gr, sc, tx, ty, 0.6 * small)
        below = [l for l in lev if l[0] < ty]; above = [l for l in lev if l[0] > ty]
        if len(below) < 2 or not above: continue
        # landing bar = 2 đường sát nhau (≤ 40 mm) ngay dưới tấm côn, rộng ≈ OD ngoài landing bar; đỉnh = đường suốt đầu tiên phía trên
        for lo_side, hi_side, sign in ((below, above, 1), ([(-y, w) for y, w in reversed(above)], [(-y, w) for y, w in reversed(below)], -1)):
            if len(lo_side) < 2 or not hi_side: continue
            (y0, w0), (y1, w1) = lo_side[-2], lo_side[-1]
            t_lb = (y1 - y0) * sc
            if not (5 <= t_lb <= 40) or min(abs(w0 - 2 * r_lb_out), abs(w1 - 2 * r_lb_out)) > 12: continue
            yt = hi_side[0][0]; H = (yt - y1) * sc
            if H <= 100: continue
            best = (H, t_lb, sc, k, sign, y1, yt); break
        if best: break
    if not best: raise ValueError("GA: không xác định được 2 đầu đoạn côn (không thấy cặp đường landing bar ở đầu nhỏ quanh mũi tên nhãn)")
    H, t_lb, sc, k, sign, ys1, yst = best
    note("2 GA", f"mũi tên nhãn chỉ vào tấm côn; landing bar dày {t_lb:.1f} ở đầu nhỏ, đỉnh côn cách mặt trên landing bar {H:.1f} (tỷ lệ GA 1:{sc:g})")
    slope = (r_big - r_small) / H
    m = {"view": vt, "small": 2 * r_small, "big": 2 * r_big, "thk": thk, "note_small": small, "note_big": big, "ID_lb": 2 * r_lb_in, "OD_lb": 2 * r_lb_out,
         "H": H, "t_lb": t_lb, "diag": math.hypot(r_lb_in + r_big, H + t_lb), "offset": abs(r_big - r_lb_out), "lb_wider": r_lb_out > r_big,
         "OD9": small + 2 * OFFSET_C9 * (big - small) / 2 / H, "scale_ga": sc, "doc": d, "ins": ins, "s": s, "geo": geo, "_ax": (k, sign, ys1, yst), "segs": [(2 * r_small, 2 * r_big, H, thk, vt)]}
    if ecc:
        e = math.hypot(*ecc); g = min(ghi_, key=lambda v_: abs(v_ - e), default=None); ok = g is not None and abs(g - e) < 1
        if ok: ecc = (ecc[0] * g / e, ecc[1] * g / e); e = g       # hiện đúng số ghi trên bản vẽ
        m["ecc"] = e; m["ecc_vec"] = ecc; m["tam_nho"] = tam_nho
        m["extra_ev"] = [{"name": "Độ lệch tâm hai đầu côn", "value": round(math.hypot(*ecc), 1), "source": f"tâm các cung trên mặt cắt {vt}", "check": "kích thước ghi trên bản vẽ", "check_value": g if ok else "không có", "ok": ok,
                          "note": "" if ok else "bản vẽ không ghi kích thước lệch tâm trùng số đo"}]
        m.update(lech_tam(r_small, r_big, r_lb_in, r_lb_out, H, t_lb, ecc))
    for ten_, r_, n_ in (("đầu lớn", r_big, big), ("đầu nhỏ", r_small, small)):      # kích thước và ghi chú trên cùng bản vẽ khác nhau → QC phải biết
        g = min(ghi_ - {small, big}, key=lambda v_: abs(v_ - 2 * r_), default=None)
        if g and abs(g - 2 * r_) <= 1.2 and abs(g - n_) >= 1:
            m.setdefault("extra_ev", []).append({"name": f"OD {ten_}: kích thước và ghi chú trên bản vẽ khác nhau", "value": g, "source": f"kích thước ghi trên mặt cắt {vt}", "check": "ghi chú O.D. / profile checklist", "check_value": n_, "ok": False, "note": "sketch hiện theo kích thước ghi trên mặt cắt; kỹ thuật chốt số nào đúng"})
    m["OD9"] = float(round(m["OD9"]))   # sketch mẫu ghi OD tại điểm đo làm tròn mm rồi mới nhân π
    m["C9"] = math.pi * m["OD9"]; m["C10"] = math.pi * m["big"]
    note("5 đo", f"ID landing bar {m['ID_lb']:.1f}; OD đỉnh {m['big']:.1f}; cao {H:.1f}; chéo {m['diag']:.1f}; lệch ngang {m['offset']:.1f}; chu vi đáy {m['C9']:.0f} (OD {m['OD9']:.0f})")
    return m

def measure2(key, items, sec_docs, ga, note=lambda *a: None):
    """2 đoạn côn nối tiếp: đoạn A có landing bar ở đầu nhỏ, đoạn B nối tiếp lên đầu lớn của A. CHƯA có sketch mẫu của người dùng cho loại này."""
    cones = sorted(core.cone_notes(items, sec_docs), key=lambda c: c[1])
    if len(cones) != 2: raise ValueError(f"mẫu côn nhận 1 hoặc 2 đoạn côn mỗi section; section này có {len(cones)}")
    cA, cB = cones
    m = measure(key, items, sec_docs, ga, note, cone=cA, nums=_nums_in_view(items, sec_docs, cA[0]) or None, big_tol=10)
    if m.get("ecc"): raise ValueError(f"đoạn côn thứ nhất lệch tâm {m['ecc']:.0f} mm: chưa có mẫu cho 2 đoạn côn nối tiếp có đoạn lệch tâm")
    k, sign, ys1, ytA = m["_ax"]; sc = m["scale_ga"]
    vB = _view_of(sec_docs, cB[0]); geoB = core.walk_view(vB[0], vB[1], kinds=("Part",))
    radB = sorted({round(x["r"], 2) for x in core.ring_radii(geoB, vB[2])})
    rB_big = _near(radB, cB[2] / 2, 3); rB_small = _near(radB, cB[1] / 2, 3)
    radA_ = None
    gr = core.ga_rot(ga, k) if k else ga
    numsB = _nums_in_view(items, sec_docs, cB[0])
    tipsB = [v_ for kk, v_ in (gr.get("tips") or {}).items() if set(range(kk[1], kk[2] + 1)) & numsB]
    if not tipsB: raise ValueError(f"GA: không thấy nhãn/mũi tên của đoạn côn thứ hai (mặt cắt {cB[0]})")
    tx, ty = tipsB[0]
    lev = [(sign * y, w) for y, w in _levels(gr, sc, tx, ty, 0.6 * cB[1])]; lev.sort(); tys = sign * ty
    above = [y for y, w in lev if y > max(tys, ytA + 100 / sc)]
    if not above: raise ValueError("GA: không thấy đường đỉnh của đoạn côn thứ hai")
    ytB = above[0]
    if not (ytA - 60 / sc <= tys): raise ValueError("GA: đoạn côn thứ hai không nằm tiếp sau đoạn thứ nhất")
    # Đường kính tại mối nối và tại đỉnh: nếu cung trên mặt cắt KHÁC ghi chú Tekla thì đối chiếu thêm biên dạng côn trên GA (nguồn hình học thứ hai, độc lập)
    def outline(y_signed):
        ys = sign * y_signed; xs = []
        for kd, x1, y1, x2, y2, *_ in gr["geo"].segs:
            if kd in ("Part", "EdgeChamfer") and abs(y2 - y1) > 2 and abs(x2 - x1) > 0.2 and abs(min(x1, x2) - tx) < 9000 / sc:
                for x, y in ((x1, y1), (x2, y2)):
                    if abs(y - ys) <= 0.012: xs.append(x)
        return (max(xs) - min(xs)) * sc if len(xs) >= 2 else None
    def settle(name, view, note_val, radii):
        near = sorted((2 * r for r in radii if abs(2 * r - note_val) <= 30), reverse=True)
        if any(abs(v_ - note_val) <= 2 for v_ in near): return min(near, key=lambda v_: abs(v_ - note_val)), None
        g = outline(ytA if name == "mối nối" else ytB)
        hit = next((v_ for v_ in near if g is not None and abs(v_ - g) <= 3), None)
        if hit is None:
            raise ValueError(f"2 đoạn côn nối tiếp – OD {name}: các cung trên mặt cắt {view} = {', '.join(f'{v_:.1f}' for v_ in near) or 'không có'}, ghi chú Tekla = {note_val:g}, biên dạng trên GA = "
                             + (f"{g:.1f}" if g else "không đo được") + " → ba nguồn không khớp nhau, app dừng. QC xem bản vẽ chi tiết rồi cho biết số nào đúng")
        note("4 ghi chú", f"OD {name}: cung trên mặt cắt {view} = {hit:.1f} khớp biên dạng trên GA {g:.1f}; ghi chú Tekla ghi {note_val:g} (lệch {abs(hit - note_val):.1f}) → lấy theo hình vẽ, đánh dấu CẦN SOÁT")
        return hit, {"name": f"OD {name} – ghi chú Tekla", "value": round(hit, 1), "source": f"cung trên mặt cắt {view}, khớp biên dạng GA {g:.1f}", "check": "ghi chú Tekla O.D.", "check_value": note_val, "ok": False,
                     "note": "2 nguồn hình học (mặt cắt và GA) khớp nhau, ghi chú Tekla khác – sketch lấy theo hình vẽ; QC xác nhận"}
    vA = _view_of(sec_docs, cA[0]); radA = sorted({round(x["r"], 2) for x in core.ring_radii(core.walk_view(vA[0], vA[1], kinds=("Part",)), vA[2])})
    jo, evJ = settle("mối nối", cA[0], cA[2], radA)
    to, evT = settle("đỉnh", cB[0], cB[2], radB)
    m["extra_ev"] = [e for e in (evJ, evT) if e]
    m["big"] = jo; rB_big = to / 2
    H1 = m["H"]; H2 = (ytB - ytA) * sc; r_big = rB_big
    note("2 GA", f"đoạn côn thứ hai (mặt cắt {cB[0]}) nối tiếp: mối nối cách mặt trên landing bar {H1:.1f}, đỉnh cách mối nối {H2:.1f}")
    m["joint_OD"] = m["big"]; m["H1"] = H1; m["H2"] = H2
    # landing bar thứ hai ở mối nối: lấy từ mặt cắt đoạn trên + bề dày giữa 2 đường suốt trên GA → chỉ dùng để kiểm khối lượng
    lo2 = [r for r in radB if jo / 2 + 40 <= r <= jo / 2 + 400 and abs(r - r_big) > 3 and abs(r - (r_big - cB[3])) > 3]
    li2 = [r for r in radB if jo / 2 - 60 <= r <= jo / 2]
    t2 = next(((y - ytA) * sc for y, w in lev if 5 <= (y - ytA) * sc <= 40), None)
    if lo2 and li2 and t2: m["w_lb2"] = math.pi * (max(lo2) ** 2 - min(li2) ** 2) * t2 * core.RHO
    m["segs"] = [m["segs"][0], (2 * (rB_small or m["big"] / 2), 2 * r_big, H2, cB[3], cB[0])]
    m["H"] = H1 + H2; m["big"] = 2 * r_big; m["note_big"] = cB[2] if not evT else None; m["view2"] = cB[0]
    m["diag"] = math.hypot(m["ID_lb"] / 2 + r_big, m["H"] + m["t_lb"]); m["offset"] = abs(r_big - m["OD_lb"] / 2)
    m["C10"] = math.pi * m["big"]; m["unapproved"] = True
    note("5 đo", f"2 đoạn: ID landing bar {m['ID_lb']:.1f}; OD đỉnh {m['big']:.1f}; cao tổng {m['H']:.1f} ({H1:.1f} + {H2:.1f}); chéo {m['diag']:.1f}; OD mối nối {m['joint_OD']:.1f}")
    return m

def evidence(m, items):
    ev = []
    def add(name, val, src, chk, cv, ok, nt=""): ev.append({"name": name, "value": val, "source": src, "check": chk, "check_value": cv, "ok": ok, "note": nt})
    if m["note_big"] is not None: add("OD đầu lớn (đỉnh)", round(m["big"], 1), f"cung trên mặt cắt {m['view']}", "ghi chú Tekla O.D.", m["note_big"], abs(m["big"] - m["note_big"]) <= 2)
    add("OD đầu nhỏ (đáy)", round(m["small"], 1), f"cung trên mặt cắt {m['view']}", "ghi chú Tekla O.D.", m["note_small"], abs(m["small"] - m["note_small"]) <= 2)
    thk_pkl = next((int(g.group(1)) for i in items for g in [re.search(r"PL\s*(\d+)\s*[xX]", i.get("profile") or "")] if g and re.search(r"TED\d", str(i["code"]).upper())), None)
    add("Bề dày vỏ", m["thk"], "ghi chú Tekla", "profile PL trong checklist", thk_pkl, None if thk_pkl is None else abs(thk_pkl - m["thk"]) <= 1)
    # khối lượng: tấm côn + landing bar tính từ hình học ↔ tổng khối lượng tấm TED trong checklist → kiểm luôn chiều cao đo trên GA
    w = [i.get("weight") for i in items if re.search(r"TED\d", str(i["code"]).upper()) and i.get("weight")]
    if w:
        w_cone = sum(math.pi * ((a - tk) + (b - tk)) / 2 * math.hypot(h, (b - a) / 2) * tk * core.RHO for a, b, h, tk, _ in m["segs"])
        w_lb = math.pi * (m["ID_lb"] + m["OD_lb"]) / 2 * (m["OD_lb"] - m["ID_lb"]) / 2 * m["t_lb"] * core.RHO
        w_lb += m.get("w_lb2", 0)
        tot = sum(w); calc = w_cone + w_lb
        add("Khối lượng tấm côn + landing bar (kg)", round(tot, 1), "checklist (cột Weight)", "thép tính từ hình học (cao đo trên GA)", round(calc, 1), 0.97 * calc <= tot <= 1.03 * calc,
            f"côn {w_cone:.0f} + landing bar {w_lb:.0f}; khớp trong ±3% nghĩa là chiều cao {m['H']:.0f} đo trên GA phù hợp")
    else:
        add("Chiều cao theo trục", round(m["H"], 1), "GA", "nguồn thứ hai", None, None)
    ev += m.get("extra_ev", [])
    if m.get("unapproved"):
        add("Mẫu đo côn 2 đoạn nối tiếp", "chưa duyệt", "suy ra từ mẫu côn 1 đoạn", "sketch mẫu của người dùng", "chưa có", False,
            "A1–A22 đo như côn 1 đoạn trên cả 2 đoạn; thêm A23 OD mối nối, A24 cao tới mối nối. QC xác nhận cách đo rồi mới dùng")
    return ev

def build_cone(sec_name, items, sec_docs, ga, out_dir, log=print, note=lambda *a: None, cones=None):
    m = measure(sec_name, items, sec_docs, ga, note, cone=cones[0]) if cones else measure(sec_name, items, sec_docs, ga, note) if len(core.cone_notes(items, sec_docs)) == 1 else measure2(sec_name, items, sec_docs, ga, note)
    r_s, r_b, r_li, r_lo, H, t, thk = m["small"] / 2, m["big"] / 2, m["ID_lb"] / 2, m["OD_lb"] / 2, m["H"], m["t_lb"], m["thk"]
    codes = sorted({core.norm_code(str(i["code"])) for i in items if re.search(r"TED\d", str(i["code"]).upper())})
    sk = Sketch({}); R = r_b; gap = 2 * R + 5200
    Cb = (0.0, 0.0); Ct = (gap, 0.0)
    # ---- BOTTOM: mặt cắt Tekla gốc (thấy cả 2 đầu), đo ID landing bar
    big_arcs = [a for a in m["geo"].arcs if a[3] * m["s"] > 500]
    if m.get("ecc"): return _dung_lech_tam(sec_name, items, m, codes, out_dir, log)
    cx = sorted(a[1] for a in big_arcs)[len(big_arcs) // 2]; cy = sorted(a[2] for a in big_arcs)[len(big_arcs) // 2]
    gp = core.walk_view(m["doc"], m["ins"], kinds=("Part", "Mark"))
    od_marks = {e.dxf.name for k, es in core.view_marks(m["doc"], m["ins"]).items() for e in es if "O.D" in k.upper() or "THK" in k.upper()}
    sk.copy_geo(gp, m["s"], (cx, cy), Cb, "SKETCH-QC", None, ("Part", "Mark"), skip_tops=od_marks)   # ghi chú O.D. của Tekla nằm xa hình, ghi lại ở tiêu đề
    # ---- TOP: chỉ vỏ đầu lớn
    sk.circle(Ct, r_b); sk.circle(Ct, r_b - thk)
    for C in (Cb, Ct):
        for a in range(0, 360, 45): sk.text(ang_pt(C, R + 330, a), f"{a}°", 125)
    sk.text((Cb[0], -R - 1700), f"MẶT CẮT BOTTOM (mặt cắt {m['view']}, đầu nhỏ) – ĐO ID LANDING BAR A1~A4 – 1:1", 160, 1)
    sk.text((Ct[0], -R - 1700), f"MẶT CẮT TOP (đầu lớn, chỉ vỏ) – ĐO OD A5~A8 – 1:1", 160, 1)
    for C, rr, n0 in ((Cb, r_li, 1), (Ct, r_b, 5)):
        for i, a in enumerate((0, 45, 90, 135)):
            p1 = ang_pt(C, rr, a + 180); p2 = ang_pt(C, rr, a); tp = ang_pt(C, rr * 0.6, a)
            sk.dim_al(p1, p2, C, f"A{i+n0}", tp)
            mm = math.radians(a + 90); px, py = -math.sin(mm), math.cos(mm)
            sk.label((tp[0] + px * 300, tp[1] + py * 300), f"A{i+n0}")
    sk.text((Cb[0], -R - 2000), f"A9 – CIRCUMFERENCE (BOTTOM OD) = {m['C9']:.0f} mm, đo cách đáy côn {OFFSET_C9:.0f} mm (OD tại đó = {m['OD9']:.0f})", 130)
    sk.text((Ct[0], -R - 2000), f"A10 – CIRCUMFERENCE (TOP OD {m['big']:.1f}) = {m['C10']:.0f} mm", 130)
    sk.json["dims"] += [{"name": "A9", "value": round(m["C9"], 1)}, {"name": "A10", "value": round(m["C10"], 1)}]
    # ---- HÌNH CHIẾU ĐỨNG: dựng từ số đo (đáy = mặt dưới landing bar)
    ex = (Cb[0] + Ct[0]) / 2; y0 = R + 3200; y1 = y0 + t; y2 = y1 + H
    P = lambda x, y: (ex + x, y)
    for sg in (-1, 1):
        sk.line(P(sg * r_lo, y0), P(sg * r_li, y0)); sk.line(P(sg * r_lo, y1), P(sg * r_li, y1))
        sk.line(P(sg * r_lo, y0), P(sg * r_lo, y1)); sk.line(P(sg * r_li, y0), P(sg * r_li, y1))
        yy = y1
        for a_, b_, h_, tk_, _v in m["segs"]:
            sk.line(P(sg * a_ / 2, yy), P(sg * b_ / 2, yy + h_)); sk.line(P(sg * (a_ / 2 - tk_), yy), P(sg * (b_ / 2 - tk_), yy + h_)); yy += h_
    sk.line(P(-r_b, y2), P(r_b, y2)); sk.line(P(-r_li, y1), P(r_li, y1))
    if len(m["segs"]) == 2:   # mối nối giữa 2 đoạn côn: A23 OD mối nối, A24 cao tới mối nối
        yj = y1 + m["H1"]; rj = m["joint_OD"] / 2
        sk.line(P(-rj, yj), P(rj, yj))
        sk.dim_lin(P(-rj, yj), P(rj, yj), P(0, yj + 350), 0, "A23"); sk.label(P(600, yj + 650), "A23")
        sk.dim_lin(P(rj, y1), P(rj, yj), (ex + rj + 500, y1), 90, "A24"); sk.label((ex + rj + 500, y1 - 300), "A24")
    vl, vr = ex - r_b, ex + r_b
    sk.dim_lin((vl, y1), (vl, y2), (vl - 900, y1), 90, "A11"); sk.dim_lin((vr, y1), (vr, y2), (vr + 900, y1), 90, "A13")
    sk.stack((vl - 900 - 1150, (y1 + y2) / 2), [("A11", 0), ("A12", 90)]); sk.stack((vr + 900 + 750, (y1 + y2) / 2), [("A13", 180), ("A14", 270)])
    q = lambda p, qq, tt: (p[0] + (qq[0] - p[0]) * tt, p[1] + (qq[1] - p[1]) * tt)
    dL = (P(r_li, y0), P(-r_b, y2)); dR = (P(-r_li, y0), P(r_b, y2))
    tL = q(dL[1], dL[0], 0.3); tR = q(dR[1], dR[0], 0.3)
    sk.dim_al(dL[0], dL[1], dL[1], "A15", tL); sk.dim_al(dR[0], dR[1], dR[1], "A17", tR)
    sk.stack((vl - 900, y2 + 700), [("A15", 0), ("A16", 90)]); sk.stack((vr + 300, y2 + 700), [("A17", 180), ("A18", 270)])
    sk.line((vl, y2), (vl, y0 - 500)); sk.line((vr, y2), (vr, y0 - 500))   # đường gióng mép ngoài đỉnh xuống đáy
    xl = sorted((vl, ex - r_lo)); xr = sorted((ex + r_lo, vr))   # landing bar có thể rộng hơn hoặc hẹp hơn mép đỉnh
    sk.dim_lin((xl[0], y0), (xl[1], y0), (xl[0], y0 - 450), 0, "A19"); sk.dim_lin((xr[0], y0), (xr[1], y0), (xr[1], y0 - 450), 0, "A20")
    sk.stack((vl - 900, y0 - 1100), [("A19", 0), ("A21", 180)]); sk.stack((vr + 300, y0 - 1100), [("A20", 90), ("A22", 270)])
    sk.text((ex, y0 - 1700), f"HÌNH CHIẾU ĐỨNG (cao theo GA, đường kính theo mặt cắt {m['view']}-{m['view']})", 150, 1); sk.line((ex, y0 - 350), (ex, y2 + 350), color=8)
    # ---- PLUMB / LEVEL
    def circ_fig(c, title, pts, sub):
        sk.arc(c, R, 45, 135, color=1); sk.arc(c, R, 135, 270, color=6); sk.arc(c, R, 270, 45, color=4)
        for nm, a in pts:
            sk.line(c, ang_pt(c, R - 300 - 150, a)); sk.line(ang_pt(c, R - 300 + 150, a), ang_pt(c, R, a)); sk.text(ang_pt(c, R + 330, a), f"{a}°", 125); sk.text(ang_pt(c, R - 300, a), nm, 110, 7)
            sk.json["points"].append({"name": nm, "angle": a, "fig": title})
        sk.text((c[0], c[1] - R - 800), title, 220, 7); sk.text((c[0], c[1] + R + 750), sub, 150, 1)
    Cp = (Ct[0] + gap, 0.0); Cl = (Cp[0] + gap, 0.0)
    circ_fig(Cp, "PLUMB", [("P1", 0), ("P2", 90), ("P3", 180), ("P4", 270)], f"{sec_name} – PLUMB P1~P4 trên H = {H:.0f}")
    circ_fig(Cl, "LEVEL", [(f"L{i+1}", i * 45) for i in range(8)], f"{sec_name} – LEVEL L1~L8, đỉnh côn")
    ev = evidence(m, items); bad = [e for e in ev if e["ok"] is False]
    title = (("CẦN SOÁT (kiểm chứng chéo lệch) | " if bad else "") + f"{sec_name} = {'2 ĐOẠN CÔN NỐI TIẾP (mẫu CHƯA được duyệt) ' if len(m['segs']) == 2 else 'ĐOẠN CÔN ĐỒNG TÂM '}{codes[0]}~{codes[-1][-4:]} Ø{m['small']:.0f}→Ø{m['big']:.0f} dày {thk:g} | mặt cắt {m['view']} + GA | TỈ LỆ 1:1 | Sketch QC v{core._ver()} | "
             f"A1~A4 ID landing bar đáy ({m['ID_lb']:.1f}), A5~A8 OD đỉnh ({m['big']:.1f}), A9/A10 chu vi, A11~A14 cao {H:.1f} tại 0/90/180/270°, A15~A18 chéo {m['diag']:.1f}, "
             f"A19~A22 lệch ngang mép đỉnh – mép landing bar {m['offset']:.1f} | 0° = đỉnh hình, ngược chiều kim đồng hồ")
    sk.msp.add_mtext(title, dxfattribs={"layer": "SKETCH-QC", "color": 1, "char_height": 130, "width": 3 * gap, "style": "ARIAL-BOLD"}).set_location((Cb[0] - R, y2 + 2600))
    rows = []
    for i, a in enumerate((0, 45, 90, 135)): rows.append([f"A{i+1}", f"ID landing bar đầu nhỏ (bottom), {a}°", round(m["ID_lb"], 1)])
    for i, a in enumerate((0, 45, 90, 135)): rows.append([f"A{i+5}", f"OD đầu lớn (top), {a}°", round(m["big"], 1)])
    rows += [["A9", f"Chu vi bottom, cách đáy côn {OFFSET_C9:.0f} mm (OD {m['OD9']:.0f})", round(m["C9"], 1)], ["A10", "Chu vi top (OD)", round(m["C10"], 1)]]
    for i, a in enumerate((0, 90, 180, 270)): rows.append([f"A{i+11}", f"Cao theo trục tại {a}°", round(H, 1)])
    for i, a in enumerate((0, 90, 180, 270)): rows.append([f"A{i+15}", f"Chéo góc trong landing bar đáy → góc ngoài đỉnh đối diện, {a}°", round(m["diag"], 1)])
    for nm, a in (("A19", 0), ("A20", 90), ("A21", 180), ("A22", 270)): rows.append([nm, f"Lệch ngang mép ngoài đỉnh – mép ngoài landing bar, {a}°", round(m["offset"], 1)])
    if len(m["segs"]) == 2: rows += [["A23", "OD tại mối nối 2 đoạn côn", round(m["joint_OD"], 1)], ["A24", "Cao từ mặt trên landing bar tới mối nối", round(m["H1"], 1)]]
    for i in range(4): rows.append([f"P{i+1}", f"PLUMB {i*90}°", ""])
    for i in range(8): rows.append([f"L{i+1}", f"LEVEL {i*45}°", ""])
    figs = [(f"{sec_name} - MAT CAT BOTTOM ({m['view']}) - ID A1~A4", Cb[0] - R - 2300, -R - 2300, Cb[0] + R + 2300, R + 900),
            (f"{sec_name} - MAT CAT TOP - OD A5~A8", Ct[0] - R - 2300, -R - 2300, Ct[0] + R + 2300, R + 900),
            (f"{sec_name} - HINH CHIEU DUNG - A11~A22", vl - 2700, y0 - 2000, vr + 2700, y2 + 1500),
            (f"{sec_name} - PLUMB / LEVEL", Cp[0] - R - 2600, -R - 1200, Cl[0] + R + 2600, R + 1100)]
    os.makedirs(out_dir, exist_ok=True)
    base = os.path.join(out_dir, f"SKETCH_{sec_name.replace(' ', '_')}")
    core.sheet_layouts(sk.doc, figs, codes, f"Mặt cắt {m['view']} và GA", not bad, log)
    sk.doc.saveas(base + ".dxf")
    data = {"section": sec_name, "template": "con-dong-tam", "views": [m["view"]], "H": round(H, 1), "OD_top": round(m["big"], 2), "OD_bot": round(m["small"], 2),
            "ID_bot_lb": round(m["ID_lb"], 2), "OD_lb": round(m["OD_lb"], 2), "t_lb": round(t, 1), "diag": round(m["diag"], 1), "offset": round(m["offset"], 1),
            "circ_bot": round(m["C9"], 1), "circ_top": round(m["C10"], 1), "rows": rows, "dims": sk.json["dims"], "evidence": ev, "verified": not bad,
            "warnings": ["Hình chiếu đứng dựng từ số đo, không chép nét Tekla – QC đối chiếu GA nếu cần xem chi tiết gân/tai cẩu"]}
    json.dump(data, open(base + ".json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    json.dump({"section": sec_name, "units": "mm", "scene": sk.scene, "snap": []}, open(base + ".scene.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    core.pdf_export(sk.doc, base + ".pdf", figs)
    for e in ev:
        if e["check_value"] is not None: log(f"  kiểm chéo {'✓' if e['ok'] else '✗ LỆCH'} {e['name']}: {e['value']} ↔ {e['check']} {e['check_value']}")
    if bad: log("  ! CẦN SOÁT – " + "; ".join(e["name"] for e in bad))
    log(f"✓ {sec_name} (mẫu côn đồng tâm Ø{m['small']:.0f}→Ø{m['big']:.0f}): IDlb={m['ID_lb']:.1f} OD={m['big']:.1f} H={H:.1f} chéo={m['diag']:.1f} lệch={m['offset']:.1f} → {base}.dxf / .pdf / .json")
    return data


def _dung_lech_tam(sec_name, items, m, codes, out_dir, log):
    """CÔN LỆCH TÂM theo sketch mẫu của người dùng: như côn đồng tâm nhưng BẮT BUỘC 2 hình chiếu đứng (180°–0° và 90°–270°) vì bốn phía khác nhau;
    thêm hình nhìn từ trên thấy hai tâm, đo A19~A22 (lệch ngang tại 4 vạch) và A23 (độ lệch tâm)."""
    r_b, r_s, r_li, r_lo, H, t, thk = m["big"] / 2, m["small"] / 2, m["ID_lb"] / 2, m["OD_lb"] / 2, m["H"], m["t_lb"], m["thk"]
    sk = Sketch({}); R = max(r_b + m["ecc"], r_lo); gap = 2 * R + 5200; ex, ey = m["ecc_vec"]
    Cb, Ct, Cn = (0.0, 0.0), (gap, 0.0), (2 * gap, 0.0); s = m["s"]
    # BOTTOM: mặt cắt Tekla gốc quanh tâm đầu nhỏ
    gp = core.walk_view(m["doc"], m["ins"], kinds=("Part", "Mark"))
    od_marks = {e.dxf.name for k, es in core.view_marks(m["doc"], m["ins"]).items() for e in es if "O.D" in k.upper() or "THK" in k.upper()}
    sk.copy_geo(gp, s, m["tam_nho"], Cb, "SKETCH-QC", None, ("Part", "Mark"), skip_tops=od_marks)
    sk.circle(Ct, r_b); sk.circle(Ct, r_b - thk)
    for C in (Cb, Ct, Cn):
        for a in range(0, 360, 45): sk.text(ang_pt(C, R + 330, a), f"{a}°", 125)
    v = m["view"]
    sk.text((Cb[0], -R - 1000), f"SECTION {v}-{v} BOTTOM - LANDING BAR ID A1~A4", 160, 1)
    sk.text((Ct[0], -R - 1000), f"SECTION {v}-{v} TOP - SHELL OD A5~A8", 160, 1)
    sk.text((Cb[0], -R - 1300), f"A9 CIRCUMFERENCE (BOTTOM OD {m['OD9']:.0f}) = {m['C9']:.0f} - MEASURED {OFFSET_C9:.0f} FROM TOB", 130)
    sk.text((Ct[0], -R - 1300), f"A10 CIRCUMFERENCE (TOP OD {m['big']:.0f}) = {m['C10']:.0f}", 130)
    for C, rr, n0 in ((Cb, r_li, 1), (Ct, r_b, 5)):
        for i, a in enumerate((0, 45, 90, 135)):
            p1 = ang_pt(C, rr, a + 180); p2 = ang_pt(C, rr, a); tp = ang_pt(C, rr * 0.6, a)
            sk.dim_al(p1, p2, C, f"A{i+n0}", tp); w = math.radians(a + 90)
            sk.label((tp[0] - math.sin(w) * 300, tp[1] + math.cos(w) * 300), f"A{i+n0}")
    sk.json["dims"] += [{"name": "A9", "value": round(m["C9"], 1)}, {"name": "A10", "value": round(m["C10"], 1)}]
    # HÌNH NHÌN TỪ TRÊN: hai tâm, bốn khoảng lệch theo tia qua tâm landing bar
    Cx = (Cn[0] + ex, Cn[1] + ey)
    for r_ in (r_lo, r_li): sk.circle(Cn, r_)
    sk.circle(Cx, r_b); sk.circle(Cx, r_b - thk)
    ten = {0: "A19", 90: "A20", 180: "A21", 270: "A22"}
    for a, nm in ten.items():
        q1 = ang_pt(Cn, r_lo, a); q2 = ang_pt(Cn, r_lo + m["lech"][a], a); ux, uy = ang_pt((0, 0), 1, a)
        sk.line(Cn, ang_pt(Cn, R + 150, a), color=8)
        sk.dim_al(q1, q2, q1, nm, (q2[0] + ux * 330 - uy * 420, q2[1] + uy * 330 + ux * 420)); sk.label((q2[0] + ux * 330 - uy * 950, q2[1] + uy * 330 + ux * 950), nm)
    w = (-ey / m["ecc"], ex / m["ecc"]); xa = 700
    for C in (Cn, Cx): sk.line((C[0] - w[0] * 250, C[1] - w[1] * 250), (C[0] + w[0] * (xa + 60), C[1] + w[1] * (xa + 60)), color=8)
    b = (Cn[0] + w[0] * xa, Cn[1] + w[1] * xa); u = (ex / m["ecc"], ey / m["ecc"])
    tp = (b[0] + u[0] * (m["ecc"] + 260), b[1] + u[1] * (m["ecc"] + 260))
    sk.dim_al(Cn, Cx, b, "A23", tp); sk.label((tp[0] + w[0] * 480, tp[1] + w[1] * 480), "A23")
    sk.text((Cn[0], -R - 1000), "PLAN VIEW - ECCENTRICITY A19~A23", 160, 1)
    sk.text((Cn[0], -R - 1300), "A19~A22 ON RAYS THROUGH LANDING BAR CENTER", 130)
    # HAI HÌNH CHIẾU ĐỨNG: bên trái / bên phải = 180°/0° và 90°/270° như sketch mẫu
    y0 = R + 3200; y1 = y0 + t; y2 = y1 + H; hinh = []
    for X, (al, ar) in ((0.35 * gap, (180, 0)), (1.65 * gap, (90, 270))):
        ur = ang_pt((0, 0), 1, ar); dx = ex * ur[0] + ey * ur[1]        # tâm đỉnh dời sang phải bao nhiêu trên hình này
        P = lambda x, y: (X + x, y)
        for sg in (-1, 1):
            for a_, b_, yy in ((r_lo, r_li, y0), (r_lo, r_li, y1)): sk.line(P(sg * a_, yy), P(sg * b_, yy))
            sk.line(P(sg * r_lo, y0), P(sg * r_lo, y1)); sk.line(P(sg * r_li, y0), P(sg * r_li, y1))
            sk.line(P(sg * r_s, y1), P(dx + sg * r_b, y2)); sk.line(P(sg * (r_s - thk), y1), P(dx + sg * (r_b - thk), y2))
        sk.line(P(dx - r_b, y2), P(dx + r_b, y2)); sk.line(P(-r_li, y0), P(r_li, y0)); sk.line(P(-r_li, y1), P(r_li, y1))
        sk.line(P(0, y0 - 300), P(0, y1 + 0.45 * H), color=8); sk.line(P(dx, y1 + 0.55 * H), P(dx, y2 + 300), color=8)
        vl, vr = X + min(dx - r_b, -r_lo), X + max(dx + r_b, r_lo); so = {0: ("A11", "A15"), 90: ("A12", "A16"), 180: ("A13", "A17"), 270: ("A14", "A18")}
        for sg, a, xv in ((-1, al, vl), (1, ar, vr)):
            h_, c_ = so[a]; xt = X + dx + sg * r_b
            sk.dim_lin((X + sg * r_lo, y1), (xt, y2), (xv + sg * 900, y1), 90, h_); sk.stack((xv + sg * 900 + (-1150 if sg < 0 else 750), (y1 + y2) / 2), [(h_, a)])
            p0, p1 = (X - sg * r_li, y0), (xt, y2)
            sk.dim_al(p0, p1, p1, c_, (p1[0] + (p0[0] - p1[0]) * 0.3, p1[1] + (p0[1] - p1[1]) * 0.3)); sk.stack((xt - 200, y2 + 700), [(c_, a)])
        sk.text((X, y0 - 700), f"ELEVATION {al}° - {ar}°", 160, 1); hinh.append((f"{sec_name} - ELEVATION {al}-{ar} DEG", vl - 2700, y0 - 1000, vr + 2700, y2 + 1500))
    # PLUMB / LEVEL
    Cp = (3 * gap, 0.0); Cl = (4 * gap, 0.0)
    for c, tit, pts, sub in ((Cp, "PLUMB", [(f"P{i+1}", i * 90) for i in range(4)], f"{sec_name} - PLUMB P1~P4 ON H = {H:.0f}"), (Cl, "LEVEL", [(f"L{i+1}", i * 45) for i in range(8)], f"{sec_name} - LEVEL L1~L8, TOP OF CONE")):
        sk.arc(c, r_b, 45, 135, color=1); sk.arc(c, r_b, 135, 270, color=6); sk.arc(c, r_b, 270, 45, color=4)
        for nm, a in pts:
            sk.line(c, ang_pt(c, r_b - 450, a)); sk.line(ang_pt(c, r_b - 150, a), ang_pt(c, r_b, a)); sk.text(ang_pt(c, r_b + 330, a), f"{a}°", 125); sk.text(ang_pt(c, r_b - 300, a), nm, 110, 7)
            sk.json["points"].append({"name": nm, "angle": a, "fig": tit})
        sk.text((c[0], c[1] - r_b - 800), tit, 220, 7); sk.text((c[0], c[1] + r_b + 750), sub, 150, 1)
    ev = evidence(m, items); bad = [e for e in ev if e["ok"] is False]; so4 = lambda d: "/".join(f"{d[a]:.0f}" for a in (0, 90, 180, 270))
    sk.msp.add_mtext((("TO BE REVIEWED | " if bad else "") + f"{sec_name} = ECCENTRIC CONE {codes[0]}~{codes[-1][-4:]} OD {m['small']:.0f} -> {m['big']:.0f}, THK {thk:g}, ECCENTRICITY {m['ecc']:.0f} | SCALE 1:1 mm"),
                     dxfattribs={"layer": "SKETCH-QC", "color": 1, "char_height": 130, "width": 3 * gap, "style": "ARIAL-BOLD"}).set_location((Cb[0] - R, y2 + 2600))
    rows = [[f"A{i+1}", f"ID landing bar đầu nhỏ (bottom), {a}°", round(m["ID_lb"], 1)] for i, a in enumerate((0, 45, 90, 135))]
    rows += [[f"A{i+5}", f"OD đầu lớn (top), {a}°", round(m["big"], 1)] for i, a in enumerate((0, 45, 90, 135))]
    rows += [["A9", f"Chu vi bottom, cách đáy côn {OFFSET_C9:.0f} mm (OD {m['OD9']:.0f})", round(m["C9"], 1)], ["A10", "Chu vi top (OD)", round(m["C10"], 1)]]
    rows += [[f"A{i+11}", f"Cao theo trục tại {a}°", round(H, 1)] for i, a in enumerate((0, 90, 180, 270))]
    for i, a in enumerate((0, 90, 180, 270)):
        th = m["thuoc"][a]; rows.append([f"A{i+15}", f"Chéo góc trong landing bar phía đối diện → góc ngoài đỉnh {a}°" + (f" (thước kéo thật giữa hai vạch: {th:.0f})" if th - m["cheo"][a] >= 1 else ""), round(m["cheo"][a], 1)])
    rows += [[nm, f"Lệch ngang mép ngoài landing bar → mép ngoài đỉnh tại vạch {a}° của landing bar", round(m["lech"][a], 1)] for a, nm in ten.items()]
    rows.append(["A23", "Độ lệch tâm: tâm đầu nhỏ → tâm đầu lớn", round(m["ecc"], 1)])
    rows += [[f"P{i+1}", f"PLUMB {i*90}°", ""] for i in range(4)] + [[f"L{i+1}", f"LEVEL {i*45}°", ""] for i in range(8)]
    kh = lambda ten_, C: (f"{sec_name} - {ten_}", C[0] - R - 2300, -R - 1600, C[0] + R + 2300, R + 900)
    figs = [kh(f"SECTION {v} BOTTOM - ID A1~A4", Cb), kh(f"SECTION {v} TOP - OD A5~A8", Ct), kh("PLAN VIEW - ECCENTRICITY A19~A23", Cn), *hinh,
            (f"{sec_name} - PLUMB / LEVEL", Cp[0] - R - 2600, -R - 1200, Cl[0] + R + 2600, R + 1100)]
    os.makedirs(out_dir, exist_ok=True); base = os.path.join(out_dir, f"SKETCH_{sec_name.replace(' ', '_')}")
    core.sheet_layouts(sk.doc, figs, codes, f"Mặt cắt {v} và GA", not bad, log); sk.doc.saveas(base + ".dxf")
    data = {"section": sec_name, "template": "con-lech-tam", "views": [v], "H": round(H, 1), "OD_top": round(m["big"], 2), "OD_bot": round(m["small"], 2), "ID_bot_lb": round(m["ID_lb"], 2), "OD_lb": round(m["OD_lb"], 2),
            "t_lb": round(t, 1), "ecc": round(m["ecc"], 1), "cheo": {str(a): round(x, 1) for a, x in m["cheo"].items()}, "lech": {str(a): round(x, 1) for a, x in m["lech"].items()},
            "circ_bot": round(m["C9"], 1), "circ_top": round(m["C10"], 1), "rows": rows, "dims": sk.json["dims"], "evidence": ev, "verified": not bad,
            "warnings": ["Hình chiếu đứng dựng từ số đo, không chép nét Tekla – QC đối chiếu GA nếu cần xem chi tiết gân/tai cẩu"]}
    json.dump(data, open(base + ".json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    json.dump({"section": sec_name, "units": "mm", "scene": sk.scene, "snap": []}, open(base + ".scene.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    core.pdf_export(sk.doc, base + ".pdf", figs)
    for e in ev:
        if e["check_value"] is not None: log(f"  kiểm chéo {'✓' if e['ok'] else '✗ LỆCH'} {e['name']}: {e['value']} ↔ {e['check']} {e['check_value']}")
    if bad: log("  ! CẦN SOÁT – " + "; ".join(e["name"] for e in bad))
    log(f"✓ {sec_name} (mẫu côn LỆCH TÂM {m['ecc']:.0f}): IDlb={m['ID_lb']:.1f} OD={m['big']:.1f} H={H:.1f} chéo 0/90/180/270={so4(m['cheo'])} lệch ngang={so4(m['lech'])} → {base}.dxf / .pdf / .json")
    return data
