# -*- coding: utf-8 -*-
"""Dự án GIẢ (số tự đặt, không lấy từ dự án nào) để thử app: python tests/du_an_gia.py <thư mục>"""
import json, math, os, sys
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")]

def tao(d):
    import openpyxl
    from sketchqc import core
    from sketchqc.core import ang_pt
    ra = os.path.join(d, "ket_qua"); os.makedirs(ra, exist_ok=True); wb = openpyxl.Workbook(); ws = wb.active; ws.title = "PKL"
    ws.append(["Member No", "Type", "Section", "Phase", "Weight [kg]", "Length [mm]", "Note6"])
    import tekla_gia
    for r in tekla_gia.dong_checklist(): ws.append(r)
    tekla_gia.tao(os.path.join(d, "ban_ve"))      # GA, mặt cắt, tờ flash bell giả: SECTION 3, 4 dựng được từ đầu
    for s in [1, 2, *range(5, 13)]:
        for i in range(3): ws.append([f"TED{9000 + s * 10 + i}", "TẤM", "PL12X1500", "TED", 900, 4200, f"SECTION {s}"])
    pkl = os.path.join(d, "checklist_gia.xlsx"); wb.save(pkl)
    for sec, D, H, loi in (("SECTION 1", 4000, 3000, False), ("SECTION 2", 3600, 2500, True)):
        R, ri, t = D / 2, D / 2 - 26, 12; sk = core.Sketch({}); g = 2 * R + 5000; Cb, Ct, Cp, Cl = (0, 0), (g, 0), (2 * g, 0), (3 * g, 0); rows = []
        for C, rr in ((Cb, R), (Cb, R - t), (Cb, ri), (Cb, R + 90), (Ct, R), (Ct, R - t)): sk.circle(C, rr)
        for C, r_, n0, tit in ((Cb, ri, 1, "BOTTOM SECTION 1-1 - LANDING BAR ID A1~A4"), (Ct, R, 5, "TOP SECTION 2-2 - OD A5~A8")):
            for a in range(0, 360, 45): sk.text(ang_pt(C, R + 380, a), f"{a}°", 125)
            for i, a in enumerate((0, 45, 90, 135)):
                tp = ang_pt(C, r_ * 0.6, a); sk.dim_al(ang_pt(C, r_, a + 180), ang_pt(C, r_, a), C, f"A{n0 + i}", tp); w = math.radians(a + 90); sk.label((tp[0] - math.sin(w) * 300, tp[1] + math.cos(w) * 300), f"A{n0 + i}"); rows.append([f"A{n0 + i}", ("ID landing bar" if n0 == 1 else "OD đỉnh") + f", {a}°", 2 * r_])
            sk.text((C[0], -R - 1000), tit, 160, 1); sk.text((C[0], -R - 1300), f"A{9 if n0 == 1 else 10} CIRCUMFERENCE (OD {D}) = {math.pi * D:.0f}", 130); rows.append([f"A{9 if n0 == 1 else 10}", "Chu vi", round(math.pi * D, 1)])
        x, y0 = g / 2, R + 3500; y1 = y0 + H
        for s in (-1, 1): sk.line((x + s * R, y0), (x + s * R, y1)); sk.line((x + s * (R + 90), y0), (x + s * ri, y0)); sk.line((x + s * (R + 90), y0 + 20), (x + s * ri, y0 + 20))
        sk.line((x - R, y1), (x + R, y1)); sk.line((x - ri, y0), (x + ri, y0)); sk.line((x, y0 - 300), (x, y1 + 300), color=8)
        for s, n in ((-1, ((11, 0), (12, 90))), (1, ((13, 180), (14, 270)))):
            sk.dim_lin((x + s * R, y0), (x + s * R, y1), (x + s * (R + 900), y0), 90, f"A{n[0][0]}"); sk.stack((x + s * (R + 1700), (y0 + y1) / 2), [(f"A{k}", a) for k, a in n]); p0, p1 = (x - s * ri, y0), (x + s * R, y1)
            sk.dim_al(p0, p1, p1, f"A{n[0][0] + 4}", (p1[0] + (p0[0] - p1[0]) * 0.25, p1[1] + (p0[1] - p1[1]) * 0.25)); sk.stack((x + s * (R - 300), y1 + 450), [(f"A{k + 4}", a) for k, a in n])
        rows += [[f"A{11 + i}", f"Cao tổng tại {a}°", H] for i, a in enumerate((0, 90, 180, 270))] + [[f"A{15 + i}", f"Đường chéo, {a}°", round(math.hypot(ri + R, H), 1)] for i, a in enumerate((0, 90, 180, 270))]
        for k, (dx, z) in enumerate(((-800, 900), (700, 1700))):      # hai nozzle
            sk.circle((x + dx, y0 + z), 250); sk.circle((x + dx, y0 + z), 240); sk.dim_lin((x, y0 + z), (x + dx, y0 + z), (x, y0 + z + 480), 0, f"A{19 + 2 * k}"); sk.label((x + dx / 2, y0 + z + 800), f"A{19 + 2 * k}"); q = x + dx + (-420 if dx < 0 else 420)
            sk.dim_lin((x + dx, y0), (x + dx, y0 + z), (q, y0), 90, f"A{20 + 2 * k}"); sk.label((q + (-360 if dx < 0 else 360), y0 + z / 2), f"A{20 + 2 * k}"); rows += [[f"A{19 + 2 * k}", f"Lệch tim nozzle N{k + 1}", abs(dx)], [f"A{20 + 2 * k}", f"Cao tim nozzle N{k + 1} từ đáy landing bar", z]]
        sk.text((x, y0 - 800), "ELEVATION", 200, 1)
        for C, c, n in ((Cp, "P", 4), (Cl, "L", 8)):
            sk.circle(C, R)
            for i in range(n): a = i * 360 // n; sk.line(ang_pt(C, R - 150, a), ang_pt(C, R, a)); sk.text(ang_pt(C, R - 320, a), f"{c}{i + 1}", 110, 7); sk.text(ang_pt(C, R + 330, a), f"{a}°", 125); rows.append([f"{c}{i + 1}", ("PLUMB" if c == "P" else "LEVEL") + f" {a}°", ""])
            sk.text((C[0], -R - 800), "PLUMB" if c == "P" else "LEVEL", 220, 7)
        kh = lambda n, C: (f"{sec} - {n}", C[0] - R - 2000, -R - 1600, C[0] + R + 2000, R + 900)
        figs = [kh("SECTION 1 BOTTOM - ID A1~A4", Cb), kh("SECTION 2 TOP - OD A5~A8", Ct), (f"{sec} - ELEVATION", x - R - 2300, y0 - 1100, x + R + 2300, y1 + 900), (f"{sec} - PLUMB / LEVEL", Cp[0] - R - 1500, -R - 1200, Cl[0] + R + 1500, R + 900)]
        b = os.path.join(ra, "SKETCH_" + sec.replace(" ", "_")); core.sheet_layouts(sk.doc, figs, ["TED9010", "TED9012"], "Mặt cắt 1, 2 và GA", not loi, lambda s: None); sk.doc.saveas(b + ".dxf")
        ev = [{"name": "OD vỏ", "value": D, "source": "cung tròn trên mặt cắt", "check": "ghi chú O.D. trên bản vẽ", "check_value": D, "ok": True, "note": ""}, {"name": "Chiều cao section", "value": H, "source": "hai đường vòng trên GA", "check": "tổng cao tấm và landing bar", "check_value": H + (10 if loi else 0), "ok": not loi, "note": "QC chốt chiều cao" if loi else ""}, {"name": "Khối lượng vỏ", "value": 2700, "source": "checklist", "check": "", "check_value": None, "ok": None, "note": ""}]
        json.dump({"section": sec, "H": H, "OD_top": D, "ID_bot_lb": 2 * ri, "rows": rows, "dims": sk.json["dims"], "points": sk.json["points"], "evidence": ev, "verified": not loi, "warnings": [], "trace": ["1 checklist · 3 dòng", "5 đo · H từ hai đường vòng trên GA"]}, open(b + ".json", "w", encoding="utf-8"), ensure_ascii=False)
        json.dump({"section": sec, "scene": sk.scene}, open(b + ".scene.json", "w", encoding="utf-8"), ensure_ascii=False); core.pdf_export(sk.doc, b + ".pdf", figs)
    return pkl, ra

if __name__ == "__main__": print(*tao(sys.argv[1]), sep="\n")
