"""Mẫu đo VÀNH RISER (vành RSD + đai SLR, không có tấm TED).
Số đo lấy từ hình học Tekla: mặt cắt bằng (vd 2B) cho ID/OD, mặt cắt đứng (vd 2-2) cho chiều cao vành và vị trí SLR."""
import os, json, math, re
from . import core
from .core import Sketch, ang_pt

def code_core(s):
    m = re.search(r"[A-Z]{2,4}\d{3,5}", str(s).upper()); return m.group(0) if m else str(s).upper().strip()

def is_ring_section(items):
    codes = {code_core(i["code"]) for i in items}
    return not any(c.startswith("TED") for c in codes) and any(c.startswith("RSD") for c in codes)

def find_views(sec_docs, rsd, tat_ca=()):
    """Tìm trên mọi tờ: mặt cắt bằng (nhiều cung lớn) và mặt cắt đứng (nhiều Part nhất) có mark của vành."""
    plan = elev = None; best = 0
    for di, d in enumerate(sec_docs):
        for vid, ins in core.group_views(d).items():
            marks = {code_core(k) for k in core.view_marks(d, ins)}
            if rsd not in marks: continue
            t = core.view_title(d, ins); s = t[2] or 50
            g = core.walk_view(d, ins, kinds=("Part",))
            nbig = sum(1 for a in g.arcs if a[3] * s > 500)
            if any(c_.startswith("TED") for c_ in marks) and nbig >= 20 and not set(tat_ca) - marks == set() : continue      # mặt cắt của thân ống chính, không phải mặt cắt bằng của riser
            if nbig >= 20 and len(g.segs) < 1500 and not any(c_.startswith("TED") for c_ in marks):
                if plan is None or nbig > plan[4]: plan = (d, ins, s, t[1] or vid, nbig)
            elif len(g.segs) > best and set(tat_ca) <= marks:
                best = len(g.segs); elev = (d, ins, s, t[1] or vid)
    return plan, elev

def build_ring(sec_name, items, sec_docs, out_dir, log=print):
    rsds = sorted({code_core(i["code"]) for i in items if code_core(i["code"]).startswith("RSD")})
    if not 1 <= len(rsds) <= 3: raise ValueError(f"mẫu vành riser nhận 1–3 đoạn ống RSD chồng nhau, section có: {rsds}")
    pl = el = None
    for rsd in rsds:                       # nhiều đoạn chồng nhau: mặt cắt đứng phải thấy đủ mọi đoạn, mặt cắt bằng chỉ cần thấy một đoạn
        pl, el = find_views(sec_docs, rsd, rsds)
        if pl and el: break
    if not pl or not el: raise ValueError(f"không tìm thấy đủ mặt cắt bằng và mặt cắt đứng có mark {rsd} trong các tờ đã nạp")
    d, plan_ins, s, plan_name, _ = pl; de, elev_ins, se, elev_name = el
    plan = (None, plan_ins, s); riser = plan_name; sheet = ""
    others = sorted({code_core(i["code"]) for i in items} - {rsd})
    # ---------- mặt cắt nB: bán kính vỏ
    gp_parts = core.walk_view(d, plan_ins, kinds=("Part",))
    big = [a for a in gp_parts.arcs if a[3] * s > 500]
    radii = sorted({round(a[3] * s, 2) for a in big})
    r_in, r_out = radii[0], radii[-1]
    # cung lớn nhất có thể là ĐAI ôm ngoài vỏ: vỏ là bán kính có tấm rộng đúng bằng đường kính đó trên mặt cắt đứng
    wid = [b[2] - b[0] for b in core.part_boxes(core.walk_view(de, elev_ins, kinds=("Part",)), se, (0, 0)).values()]
    if not any(abs(w_ - 2 * r_out) <= 1.5 for w_ in wid):
        fit = [r for r in radii if any(abs(w_ - 2 * r) <= 1.5 for w_ in wid)]
        if not fit: raise ValueError(f"không có tấm nào trên mặt cắt đứng {elev_name} rộng đúng bằng đường kính vỏ trên mặt cắt {plan_name} (bán kính có: {radii})")
        r_out = max(fit)
        thk_ = next((float(g.group(1)) for i in items if code_core(i["code"]) == rsd for g in [re.search(r"PL\s*(\d+)", i.get("profile") or "")] if g), 10.0)
        r_in = min(radii, key=lambda r: abs(r - (r_out - thk_)))
    cx = sorted(a[1] for a in big)[len(big) // 2]; cy = sorted(a[2] for a in big)[len(big) // 2]
    pb = core.part_boxes(gp_parts, s, (cx * s, cy * s))
    slr_tops = {k for k, b in pb.items() if max(abs(b[0]), abs(b[1]), abs(b[2]), abs(b[3])) > r_out + 3}
    r_slr = max(max(abs(b[0]), abs(b[1]), abs(b[2]), abs(b[3])) for k, b in pb.items() if k in slr_tops) if slr_tops else None
    marks = core.view_marks(d, plan_ins)
    slr_marks = {e.dxf.name for k, es in marks.items() for e in es if "SLR" in k.upper()}
    gp = core.walk_view(d, plan_ins, kinds=("Part", "Mark"))
    # ---------- mặt cắt n-n: vành RSD ở đáy + SLR
    ge = core.walk_view(de, elev_ins, kinds=("Part",))
    eb = core.part_boxes(ge, se, (0, 0))
    OD = 2 * r_out
    cand = [(b[1], k) for k, b in eb.items() if abs((b[2] - b[0]) - OD) <= 1.5]
    ring_k = min(cand)[1]; rb = list(eb[ring_k]); noi = []; doan = [ring_k]
    while len(doan) < len(rsds):            # nối các đoạn chồng lên nhau, khe giữa hai đoạn (tấm vành nối) không quá 15 mm
        k_ = next((k for y, k in sorted(cand) if k not in doan and -2 <= y - rb[3] <= 15), None)
        if k_ is None: raise ValueError(f"mặt cắt {elev_name} chỉ thấy {len(doan)}/{len(rsds)} đoạn ống Ø{OD:.0f} chồng liền nhau")
        noi.append(eb[k_][1] - rb[1]); rb[3] = eb[k_][3]; doan.append(k_)
    H = rb[3] - rb[1]
    slr_e = [k for k, b in eb.items() if OD + 2 <= (b[2] - b[0]) <= OD + 30 and b[3] - b[1] < 400 and b[1] < rb[3] + 5 and b[3] > rb[1]]
    slr_lo = min(eb[k][1] for k in slr_e) - rb[1]; slr_hi = max(eb[k][3] for k in slr_e) - rb[1]
    ex0, ex1 = min(eb[k][0] for k in slr_e), max(eb[k][2] for k in slr_e)
    OD_slr = ex1 - ex0
    keep = {k for k, b in eb.items() if b[1] >= rb[1] - 250 and b[3] <= rb[1] + slr_hi + 2 and b[0] >= rb[0] - 450 and b[2] <= rb[2] + 450}
    keep |= set(doan) | set(slr_e)
    diag = math.hypot(r_in + r_out, H)
    # ---------- vẽ
    sk = Sketch({}); R = r_out
    gap = 9000
    Cb = (0.0, 0.0); Ct = (gap, 0.0)
    src = (cx, cy)
    sk.copy_geo(gp, s, src, Cb, "SKETCH-QC", None, ("Part", "Mark"))
    sk.copy_geo(gp, s, src, Ct, "SKETCH-QC", None, ("Part", "Mark"), skip_tops=slr_tops | slr_marks)
    for C in (Cb, Ct):
        for a in range(0, 360, 45): sk.text(ang_pt(C, R + 330, a), f"{a}°", 125)
    sk.text((Cb[0], -R - 900), f"MẶT CẮT BOTTOM (mặt cắt {plan_name}) – ĐO ID VỎ {rsd} A1~A4 – 1:1", 160, 1)
    sk.text((Ct[0], -R - 900), f"MẶT CẮT TOP (mặt cắt {plan_name}, bỏ SLR) – ĐO OD VỎ A5~A8 – 1:1", 160, 1)
    for C, rr, n0 in ((Cb, r_in, 1), (Ct, r_out, 5)):
        for i, a in enumerate((0, 45, 90, 135)):
            p1 = ang_pt(C, rr, a + 180); p2 = ang_pt(C, rr, a); tp = ang_pt(C, rr * 0.6, a)
            sk.dim_al(p1, p2, C, f"A{i+n0}", tp)
            m = math.radians(a + 90); px, py = -math.sin(m), math.cos(m)
            sk.label((tp[0] + px * 300, tp[1] + py * 300), f"A{i+n0}")
    C9 = math.pi * OD
    sk.text((Cb[0], -R - 1200), f"A9 – BOTTOM OD CIRCUMFERENCE (OD {OD:.1f}) = {C9:.0f} mm", 130)
    sk.text((Ct[0], -R - 1200), f"A10 – TOP OD CIRCUMFERENCE (OD {OD:.1f}) = {C9:.0f} mm", 130)
    sk.json["dims"] += [{"name": "A9", "value": round(C9, 1)}, {"name": "A10", "value": round(C9, 1)}]
    # hình chiếu đứng (cắt từ mặt cắt n-n, chỉ vành RSD + SLR)
    X0 = (Cb[0] + Ct[0]) / 2 - R; Y0 = R + 2600
    T = lambda x, y: (X0 + (x * se - rb[0]), Y0 + (y * se - rb[1]))
    for kind, x1, y1, x2, y2, col, top in ge.segs:
        if top in keep: sk.line(T(x1, y1), T(x2, y2))
    for kind, ax, ay, ar, a0, a1, full, top in ge.arcs:
        if top in keep:
            c = T(ax, ay)
            sk.circle(c, ar * se) if full else sk.arc(c, ar * se, a0, a1)
    vl, vr = X0, X0 + OD; y0, y2 = Y0, Y0 + H; vcx = (vl + vr) / 2
    sk.dim_lin((vl, y0), (vl, y2), (vl - 900, y0), 90, "A11"); sk.dim_lin((vr, y0), (vr, y2), (vr + 900, y0), 90, "A13")
    sk.stack((vl - 900 - 300, y0 - 420), [("A11", 0), ("A12", 90)]); sk.stack((vr + 900 + 300, y0 - 420), [("A13", 180), ("A14", 270)])
    q = lambda p, qq, t: (p[0] + (qq[0] - p[0]) * t, p[1] + (qq[1] - p[1]) * t)
    dL = ((vcx + r_in, y0), (vl, y2)); dR = ((vcx - r_in, y0), (vr, y2))
    tL = q(dL[1], dL[0], 0.3); tR = q(dR[1], dR[0], 0.3)
    sk.dim_al(dL[0], dL[1], dL[1], "A15", tL); sk.dim_al(dR[0], dR[1], dR[1], "A17", tR)
    sk.stack((tL[0] + 150, y2 + slr_hi - H + 450), [("A15", 0), ("A16", 90)]); sk.stack((tR[0] - 150, y2 + slr_hi - H + 450), [("A17", 180), ("A18", 270)])
    sk.line((vcx, y0 - 300), (vcx, y0 + max(slr_hi, H) + 300), color=8)      # đường tim
    # SLR: cao mép dưới / mép trên từ đáy vỏ, OD ngoài SLR
    xs = vl - (ex0 - rb[0]) * 0 - (rb[0] - ex0)
    sk.dim_lin((xs, y0), (xs, y0 + slr_lo), (vl - 1700, y0), 90, "A19"); sk.label((vl - 1700, y0 - 300), "A19")
    sk.dim_lin((xs, y0), (xs, y0 + slr_hi), (vl - 2400, y0), 90, "A20"); sk.label((vl - 2400, y0 - 300), "A20")
    sk.dim_lin((vl - (rb[0] - ex0), y0 + slr_hi), (vr + (ex1 - rb[2]), y0 + slr_hi), (vcx, y0 + slr_hi + 1000), 0, "A21"); sk.label((vcx + 600, y0 + slr_hi + 1000 + 220), "A21")
    for i_, h_ in enumerate(noi):
        sk.dim_lin((vl, y0), (vl, y0 + h_), (vl - 3100 - 700 * i_, y0), 90, f"A{22 + i_}"); sk.label((vl - 3100 - 700 * i_, y0 - 300), f"A{22 + i_}")
    sk.text((vcx, y0 - 1000), f"HÌNH CHIẾU ĐỨNG (cắt từ mặt cắt {elev_name}-{elev_name})", 160, 1)
    # PLUMB / LEVEL
    def circ_fig(c, title, pts, sub):
        sk.arc(c, R, 45, 135, color=1); sk.arc(c, R, 135, 270, color=6); sk.arc(c, R, 270, 45, color=4)
        for nm, a in pts:
            sk.line(c, ang_pt(c, R - 300 - 150, a)); sk.line(ang_pt(c, R - 300 + 150, a), ang_pt(c, R, a)); sk.text(ang_pt(c, R + 330, a), f"{a}°", 125); sk.text(ang_pt(c, R - 300, a), nm, 110, 7)
            sk.json["points"].append({"name": nm, "angle": a, "fig": title})
        sk.text((c[0], c[1] - R - 800), title, 220, 7); sk.text((c[0], c[1] + R + 750), sub, 150, 1)
    Cp = (Ct[0] + gap, 0.0); Cl = (Cp[0] + gap, 0.0)
    circ_fig(Cp, "PLUMB", [("P1", 0), ("P2", 90), ("P3", 180), ("P4", 270)], f"{sec_name} – PLUMB P1~P4 trên H = {H:.0f}")
    circ_fig(Cl, "LEVEL", [(f"L{i+1}", i * 45) for i in range(8)], f"{sec_name} – LEVEL L1~L8, đỉnh vỏ {rsd}")
    title = (f"{sec_name} = {rsd} + {', '.join(others) or 'SLR'} | mặt cắt {plan_name} + {elev_name}-{elev_name} | TỈ LỆ 1:1 | "
             f"A1~A4 ID vỏ ({2*r_in:.1f}), A5~A8 OD vỏ ({OD:.1f}), A9/A10 chu vi, A11~A14 cao vỏ {H:.0f} tại 0/90/180/270°, A15~A18 chéo {diag:.0f}, "
             f"A19/A20 cao mép dưới/trên SLR, A21 OD ngoài SLR | 0° = đỉnh hình, ngược chiều kim đồng hồ")
    sk.msp.add_mtext(title, dxfattribs={"layer": "SKETCH-QC", "color": 1, "char_height": 130, "width": 3 * gap, "style": "ARIAL-BOLD"}).set_location((Cb[0] - R, Y0 + slr_hi + 2400))
    rows = []
    for i, a in enumerate((0, 45, 90, 135)): rows.append([f"A{i+1}", f"ID vỏ {rsd} (bottom), {a}°", round(2 * r_in, 1)])
    for i, a in enumerate((0, 45, 90, 135)): rows.append([f"A{i+5}", f"OD vỏ {rsd} (top), {a}°", round(OD, 1)])
    rows += [["A9", "Chu vi bottom (OD)", round(C9, 1)], ["A10", "Chu vi top (OD)", round(C9, 1)]]
    for i, a in enumerate((0, 90, 180, 270)): rows.append([f"A{i+11}", f"Cao vỏ tại {a}°", round(H, 1)])
    for i, a in enumerate((0, 90, 180, 270)): rows.append([f"A{i+15}", f"Chéo mép trong đáy → mép ngoài đỉnh đối diện, {a}°", round(diag, 1)])
    rows += [["A19", "Cao mép dưới SLR từ đáy vỏ", round(slr_lo, 1)], ["A20", "Cao mép trên SLR từ đáy vỏ", round(slr_hi, 1)], ["A21", "OD ngoài SLR", round(OD_slr, 1)]] + [[f"A{22 + i_}", f"Từ đáy vỏ đến mối nối đoạn {i_ + 1} – {i_ + 2}", round(h_, 1)] for i_, h_ in enumerate(noi)]
    for i in range(4): rows.append([f"P{i+1}", f"PLUMB {i*90}°", ""])
    for i in range(8): rows.append([f"L{i+1}", f"LEVEL {i*45}°", ""])
    figs = [(f"{sec_name} - MAT CAT BOTTOM ({plan_name}) - ID A1~A4", Cb[0] - R - 2300, -R - 1500, Cb[0] + R + 2300, R + 900),
            (f"{sec_name} - MAT CAT TOP ({plan_name}) - OD A5~A8", Ct[0] - R - 2300, -R - 1500, Ct[0] + R + 2300, R + 900),
            (f"{sec_name} - HINH CHIEU DUNG - A11~A21", vl - 3200 - 700 * len(noi), y0 - 1300, vr + 2200, y0 + slr_hi + 1700),
            (f"{sec_name} - PLUMB / LEVEL", Cp[0] - R - 2600, -R - 1200, Cl[0] + R + 2600, R + 1100)]
    os.makedirs(out_dir, exist_ok=True)
    base = os.path.join(out_dir, f"SKETCH_{sec_name.replace(' ', '_')}")
    core.sheet_layouts(sk.doc, figs, [i["code"] for i in items], str(plan_name), True, log)
    sk.doc.saveas(base + ".dxf")
    data = {"section": sec_name, "template": "vanh-riser", "views": [plan_name, f"{elev_name}-{elev_name}"], "member": rsd,
            "ID": round(2 * r_in, 2), "OD": round(OD, 2), "H": round(H, 1), "diag": round(diag, 1), "circ": round(C9, 1),
            "slr_lo": round(slr_lo, 1), "slr_hi": round(slr_hi, 1), "OD_slr": round(OD_slr, 1), "rows": rows, "dims": sk.json["dims"]}
    json.dump(data, open(base + ".json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    json.dump({"section": sec_name, "units": "mm", "scene": sk.scene, "snap": []}, open(base + ".scene.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    core.pdf_export(sk.doc, base + ".pdf", figs)
    # kiểm chứng chéo khối lượng: vành tính từ hình học so với checklist
    ws_ = [i.get("weight") for i in items if code_core(i["code"]) in rsds and i.get("weight")]; w_pkl = sum(ws_) if len(ws_) == len(rsds) else None; rsd = "+".join(rsds)
    w_calc = math.pi * (OD - (r_out - r_in)) * (r_out - r_in) * H * core.RHO
    ev = [{"name": f"Khối lượng {rsd} (kg)", "value": None if w_pkl is None else round(w_pkl, 1), "source": "checklist (cột Weight)", "check": "vành tính từ hình học",
           "check_value": round(w_calc, 1), "ok": None if w_pkl is None else (0.85 * w_calc <= w_pkl <= 1.25 * w_calc), "note": ""}]
    data["evidence"] = ev; data["verified"] = ev[0]["ok"] is not False
    json.dump(data, open(base + ".json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    if ev[0]["ok"] is False:
        log(f"  kiểm chéo ✗ LỆCH khối lượng {rsd}: checklist {w_pkl:.0f} kg ↔ vành tính từ hình học {w_calc:.0f} kg")
        log(f"  ! CẦN SOÁT – {rsd} trong checklist nặng gấp {w_pkl / w_calc:.1f} lần vành app nhận được: có thể {rsd} còn chi tiết khác chưa có trong sketch")
    elif ev[0]["ok"]: log(f"  kiểm chéo ✓ khối lượng {rsd}: checklist {w_pkl:.0f} kg ↔ hình học {w_calc:.0f} kg")
    log(f"✓ {sec_name} (mẫu vành riser, {rsd}): ID={2*r_in:.1f} OD={OD:.1f} H={H:.1f} chéo={diag:.0f} SLR {slr_lo:.0f}~{slr_hi:.0f} → {base}.dxf / .pdf / .json")
    if abs(H - round(H)) > 0.05: log(f"  ! Cao vành đo từ hình học Tekla = {H:.1f} mm (ghi tròn {H:.0f}) — QC đối chiếu bản vẽ chi tiết")
    return data

