# -*- coding: utf-8 -*-
"""KHUNG TỜ A3 – mỗi hình một tờ: khung tên, tỷ lệ in, ô ký. Hình trong Model giữ nguyên 1:1; tờ in nằm ở các Layout (viewport đúng tỷ lệ, in màu đen).
PDF dựng từ cùng một danh sách tờ nên giống Layout trong DXF."""
import re, math

W, H = 420.0, 297.0
X0, Y0, X1, Y1, YT = 7.0, 7.0, 413.0, 290.0, 31.0          # khung ngoài và mép trên khung tên
KS = (1, 2, 5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 60, 70, 75, 80, 90, 100, 125, 150, 200, 250, 300, 400, 500)
PROJECT = ""                                               # tên dự án QC đặt trong app (app.py gán trước khi dựng)
_VN = (("MAT CAT NOZZLE-GOI VANH", "MẶT CẮT NOZZLE/GỐI VÀNH"), ("MAT CAT", "MẶT CẮT"), ("HINH CHIEU DUNG", "HÌNH CHIẾU ĐỨNG"), ("HINH CHIEU BANG", "HÌNH CHIẾU BẰNG"),
       ("NHIN CANH", "NHÌN CẠNH"), ("CAO DO", "CAO ĐỘ"), ("GOI", "GỐI"))

def viet(s):
    for a, b in _VN: s = re.sub(rf"\b{re.escape(a)}\b", b, s)
    return s

def sheets(figs, codes="", views="", ok=True):
    """figs [(tên, x0, y0, x1, y1)] mm 1:1 → danh sách tờ. Tỷ lệ in là tỷ lệ chẵn nhỏ nhất chứa đủ hình."""
    out = []; n = len(figs)
    for i, (name, x0, y0, x1, y1) in enumerate(figs):
        p = [q.strip() for q in name.split(" - ")]; sec, title, sub = p[0], (p[1] if len(p) > 1 else name), " · ".join(p[2:])
        w, h = x1 - x0, y1 - y0; need = max(w / (X1 - X0 - 4), h / (Y1 - YT - 4)); k = next((q for q in KS if q >= need), math.ceil(need / 100) * 100)
        out.append(dict(i=i + 1, n=n, sec=sec, title=viet(title), sub=viet(sub), box=(x0, y0, x1, y1), k=k, vw=w / k, vh=h / k, cx=(X0 + X1) / 2, cy=(YT + Y1) / 2, codes=codes, views=views, ok=ok))
    return out

MA = re.compile(r"[0X\d]*[A-Z]{2,4}\d{3,5}")

def _marks(doc):
    """hộp bao các chữ mã tấm và ghi chú O.D. trong Model (không tính hình Tekla gốc tham chiếu)"""
    for e in doc.modelspace().query("TEXT"):
        t = e.dxf.text.strip().upper()
        if e.dxf.layer != "SKETCH-QC" or not (MA.fullmatch(t) or t.startswith("O.D")): continue
        r = math.radians(e.dxf.rotation); w, h, x, y = len(t) * e.dxf.height * 0.8 + 60, e.dxf.height * 1.8, e.dxf.insert.x, e.dxf.insert.y
        P = [(x + a * math.cos(r) - b * math.sin(r), y + a * math.sin(r) + b * math.cos(r)) for a in (-60, w) for b in (-0.6 * e.dxf.height, h)]
        yield t, min(p[0] for p in P), min(p[1] for p in P), max(p[0] for p in P), max(p[1] for p in P)

def noi(doc, figs):
    """nới vùng từng hình để không cắt mất mã tấm nằm ở mép → (figs mới, [mã vẫn bị cắt])"""
    B = [list(f[1:]) for f in figs]; cut = []
    for t, x0, y0, x1, y1 in _marks(doc):
        if any(b[0] <= x0 and b[1] <= y0 and b[2] >= x1 and b[3] >= y1 for b in B): continue
        def far(b): return max(b[0] - x1, x0 - b[2], b[1] - y1, y0 - b[3], 0)
        i = min(range(len(B)), key=lambda q: far(B[q])); b = B[i]
        if far(b) > 0.3 * max(b[2] - b[0], b[3] - b[1]): continue      # chữ không thuộc hình nào (ngoài mọi tờ)
        B[i] = [min(b[0], x0 - 60), min(b[1], y0 - 60), max(b[2], x1 + 60), max(b[3], y1 + 60)]
    for t, x0, y0, x1, y1 in _marks(doc):
        hit = [b for b in B if not (x1 < b[0] or x0 > b[2] or y1 < b[1] or y0 > b[3])]
        if hit and not any(b[0] <= x0 and b[1] <= y0 and b[2] >= x1 and b[3] >= y1 for b in hit): cut.append(t)
    return [(f[0], *b) for f, b in zip(figs, B)], cut

def _cells(s):
    from .tienganh import en      # khung tên trên DXF và PDF cùng lấy ở đây nên dịch tại đây
    return [(x, y, en(str(t)) if t else t, *r) for x, y, t, *r in _cells_goc(s)]

def _cells_goc(s):
    """[(x, y, chữ, cao mm, đậm, canh giữa)] của khung tên"""
    c = []
    def two(x, y, cap, v, b=False, h=2.8): c.append((x, y + 3.6, cap, 1.9, False, False)); c.append((x, y - 1.4, v, h, b, False))
    two(9, 25, "DỰ ÁN", PROJECT or "", True); two(9, 13, "CẤU KIỆN", s["sec"] + (f": {s['codes']}" if s["codes"] else ""), True, 2.5)
    c += [(155, 25.2, s["title"], 4.0, True, True), (155, 19.0, s["sub"], 2.4, False, True), (155, 11.5, "SKETCH ĐO NGHIỆM THU QC" + ("" if s["ok"] else " – CẦN SOÁT"), 2.8, not s["ok"], True)]
    two(217, 25, "MẶT CẮT GỐC", s["views"], h=2.4); two(217, 13, "QUY ƯỚC", "0° ở đỉnh hình, ngược chiều kim đồng hồ", h=2.2)
    two(302, 25, "NGƯỜI ĐO", ""); two(302, 13, "QC KIỂM", ""); two(367, 25, "NGÀY", ""); two(367, 13, "NGÀY", "")
    two(391, 25, "TỶ LỆ IN A3", f"1:{s['k']}", h=2.6); two(391, 13, "TỜ", f"{s['i']}/{s['n']}", True)
    return c

LINES = [((X0, YT), (X1, YT))] + [((x, Y0), (x, YT)) for x in (95, 215, 300, 365, 389)] + [((X0, 19), (95, 19)), ((215, 19), (X1, 19))]

def _fit(t, h, w, k=0.62):   # co chữ cho vừa ô (bề rộng trung bình một chữ ≈ 0.62 × cao chữ hoa Arial)
    need = len(t) * h * k * 1.25
    return h if need <= w else max(1.4, h * w / need)

def _width(x, center): return 116 if center else {9: 84, 217: 81, 302: 61, 367: 20, 391: 21}.get(int(x), 60)

def layouts(doc, shs):
    """thêm Layout A3 cho từng tờ vào DXF: khung tên trong Paper space, viewport đúng tỷ lệ nhìn vào hình 1:1 ở Model"""
    from ezdxf.enums import TextEntityAlignment as TA
    for ly, lw in (("KHUNG", 50), ("KHUNG-MANH", 18), ("KHUNG-CUA-SO", 0)):
        if ly not in doc.layers: doc.layers.add(ly, color=7, lineweight=lw)
    doc.layers.get("KHUNG-CUA-SO").dxf.plot = 0
    used = set()
    for s in shs:
        nm = re.sub(r'[<>/\\":;?*|,=`]', "-", f"{s['i']:02d} {s['title']}")[:60]
        while nm in used or nm in doc.layout_names(): nm += "."
        used.add(nm); L = doc.layouts.new(nm); L.page_setup(size=(420, 297), margins=(0, 0, 0, 0), units="mm")
        L.dxf_layout.dxf.current_style_sheet = "monochrome.ctb"
        for vp in list(L.query("VIEWPORT")):
            if vp.dxf.get("id", 0) != 1: L.delete_entity(vp)
        L.add_lwpolyline([(X0, Y0), (X1, Y0), (X1, Y1), (X0, Y1)], close=True, dxfattribs={"layer": "KHUNG"})
        for a, b in LINES: L.add_line(a, b, dxfattribs={"layer": "KHUNG" if a[1] == b[1] == YT else "KHUNG-MANH"})
        for x, y, t, h, b, ce in _cells(s):
            if t: L.add_text(t, height=_fit(t, h, _width(x, ce)), dxfattribs={"layer": "KHUNG-MANH", "style": "ARIAL-BOLD" if b else "ARIAL-QC"}).set_placement((x, y), align=TA.MIDDLE_CENTER if ce else TA.MIDDLE_LEFT)
        x0, y0, x1, y1 = s["box"]
        v = L.add_viewport(center=(s["cx"], s["cy"]), size=(s["vw"], s["vh"]), view_center_point=((x0 + x1) / 2, (y0 + y1) / 2), view_height=y1 - y0, status=2, dxfattribs={"layer": "KHUNG-CUA-SO"})
        v.frozen_layers = ["TEKLA-GOC"]; v.dxf.flags = v.dxf.get("flags", 0) | 16384      # khoá viewport để không lỡ zoom sai tỷ lệ
    if "Layout1" in doc.layout_names() and len(doc.layout_names()) > 2:
        doc.layouts.delete("Layout1")

def _span(e):
    """hộp bao nhanh (x0,y0,x1,y1) của một nét để biết nét thuộc tờ nào; None = luôn vẽ"""
    t = e.dxftype(); d = e.dxf
    if t == "LINE": P = [d.start, d.end]
    elif t in ("CIRCLE", "ARC"): return d.center.x - d.radius, d.center.y - d.radius, d.center.x + d.radius, d.center.y + d.radius
    elif t == "LWPOLYLINE": P = [(p[0], p[1]) for p in e]; return min(p[0] for p in P), min(p[1] for p in P), max(p[0] for p in P), max(p[1] for p in P)
    elif t == "TEXT":
        w = len(d.text) * d.height; return d.insert.x - w, d.insert.y - w, d.insert.x + w, d.insert.y + w
    elif t == "DIMENSION": P = [d.get(k) for k in ("defpoint", "defpoint2", "defpoint3", "text_midpoint") if d.get(k) is not None]
    else: return None
    m = 400 if t == "DIMENSION" else 0
    return min(p.x for p in P) - m, min(p.y for p in P) - m, max(p.x for p in P) + m, max(p.y for p in P) + m

def pdf(doc, path, shs):
    """PDF A3 ngang, mỗi tờ một trang, toàn bộ màu đen"""
    import json, os
    json.dump([{**s, "box": list(s["box"])} for s in shs], open(os.path.splitext(path)[0] + ".to.json", "w", encoding="utf-8"), ensure_ascii=False)      # danh sách tờ, để giao diện xem và sửa
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    from matplotlib.backends.backend_pdf import PdfPages
    from ezdxf.addons.drawing import Frontend, RenderContext, config
    from ezdxf.addons.drawing.matplotlib import MatplotlibBackend
    m = doc.modelspace(); E = [(e, _span(e)) for e in m if e.dxf.layer != "TEKLA-GOC"]
    cfg = config.Configuration(background_policy=config.BackgroundPolicy.WHITE, color_policy=config.ColorPolicy.BLACK, min_lineweight=0.05, lineweight_scaling=1.6)
    from matplotlib import font_manager as fm; have = {x.name for x in fm.fontManager.ttflist}
    fam = [x for x in ("Arial", "Liberation Sans", "DejaVu Sans") if x in have][:1] or ["sans-serif"]; pt = 72 / 25.4 / 0.716      # cao chữ hoa (mm) → cỡ chữ (pt)
    with PdfPages(path) as out:
        for s in shs:
            x0, y0, x1, y1 = s["box"]; fig = plt.figure(figsize=(W / 25.4, H / 25.4), facecolor="white")
            ax = fig.add_axes([(s["cx"] - s["vw"] / 2) / W, (s["cy"] - s["vh"] / 2) / H, s["vw"] / W, s["vh"] / H])
            ctx = RenderContext(doc); ctx.set_current_layout(m); be = MatplotlibBackend(ax); fr = Frontend(ctx, be, config=cfg); be.set_background("#ffffff")
            fr.draw_entities([e for e, b in E if b is None or not (b[2] < x0 or b[0] > x1 or b[3] < y0 or b[1] > y1)])
            ax.set_xlim(x0, x1); ax.set_ylim(y0, y1); ax.set_aspect("auto"); ax.axis("off")
            fa = fig.add_axes([0, 0, 1, 1]); fa.set_xlim(0, W); fa.set_ylim(0, H); fa.axis("off"); fa.patch.set_alpha(0)
            fa.plot([X0, X1, X1, X0, X0], [Y0, Y0, Y1, Y1, Y0], color="black", lw=1.1)
            for a, b in LINES: fa.plot([a[0], b[0]], [a[1], b[1]], color="black", lw=1.1 if a[1] == b[1] == YT else 0.5)
            for x, y, t, h, b, ce in _cells(s):
                if t: fa.text(x, y, t, fontsize=_fit(t, h, _width(x, ce)) * pt, family=fam, weight="bold" if b else "normal", ha="center" if ce else "left", va="center", color="black")
            out.savefig(fig); plt.close(fig)
