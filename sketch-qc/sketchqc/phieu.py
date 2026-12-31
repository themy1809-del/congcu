# -*- coding: utf-8 -*-
"""PHIẾU KIỂM SOÁT KÍCH THƯỚC + BẢNG CHECK VẬT TƯ, lập tự động sau khi dựng sketch.
Số thiết kế lấy ĐÚNG số đang hiện trên sketch (đọc từ scene.json), không làm tròn lại. Dung sai: ISO 13920-B / G là ĐỀ XUẤT, có file DUNG_SAI_DU_AN.xlsx thì dùng số trong đó.
Ra 2 file: QC_KICH_THUOC_<section>.pdf (in A3) và .xlsx (gõ số đo, tự báo ĐẠT / KHÔNG)."""
import json, math, os, re
from collections import Counter, OrderedDict

B_DAI = ((30, 1), (120, 2), (400, 2), (1000, 3), (2000, 4), (4000, 6), (8000, 8), (12000, 10), (16000, 12), (20000, 14), (1e12, 16))       # ISO 13920 bảng 1, cấp B
G_HINH = ((120, 1.5), (400, 3), (1000, 5.5), (2000, 9), (4000, 11), (8000, 16), (12000, 20), (16000, 22), (1e12, 25))                      # ISO 13920 bảng 3, cấp G
iso_b = lambda v: next(t for l, t in B_DAI if v <= l)
iso_g = lambda v: next(t for l, t in G_HINH if v <= l)

NHOM = OrderedDict([     # mã: (tên nhóm, công đoạn, cách đo)
    ("ID", ("Đường kính trong (landing bar)", 1, "Thước thép kéo căng qua tâm, đo mép trong đến mép trong")),
    ("OD", ("Đường kính ngoài vỏ", 1, "Thước thép kéo căng, hai ke áp mép ngoài vỏ")),
    ("CHU_VI", ("Chu vi", 1, "Thước quấn sát vỏ, vuông góc trục ống, đọc hai lần")),
    ("CAO", ("Chiều cao / chiều dài tổng", 2, "Đo tổng một lần từ mặt dưới landing bar lên mép đỉnh, không cộng từng vành")),
    ("CHEO", ("Đường chéo", 2, "Từ mép TRONG landing bar lên mép NGOÀI đỉnh đối diện")),
    ("PLUMB", ("Độ thẳng đứng", 2, "Dọi hoặc laser: đo gần đỉnh và gần đáy cùng đường sinh, lấy hiệu số")),
    ("LEVEL", ("Độ bằng mặt đỉnh", 2, "Máy thuỷ bình hoặc nivô ống, lấy điểm cao nhất trừ thấp nhất")),
    ("CAO_DO", ("Cao độ nozzle, gối", 3, "Từ MẶT DƯỚI landing bar đáy lên tim hoặc mép")),
    ("CUNG", ("Cung trên mặt ngoài vỏ", 3, "Thước lá ôm sát vỏ từ đường góc đã đột dấu, đo cung không đo dây cung")),
    ("TIM", ("Từ tim ống ra mặt bích, mặt gối", 3, "Căng dây tim, đo vuông góc ra; mặt bích đo 4 điểm")),
    ("RONG", ("Đường kính, bề rộng nozzle, gối", 3, "Thước cặp hoặc thước quấn")),
    ("LECH", ("Lệch tim", 3, "Từ đường góc sang tim nozzle, gối")),
    ("KHAC", ("Kích thước khác", 3, "Theo vị trí trên sketch"))])

def nhom(ma, mo_ta):
    t = re.sub(r"^[a-z]{1,2}\d+[a-z]?: ", "", mo_ta.lower())
    if ma.startswith("P"): return "PLUMB"
    if ma.startswith("L"): return "LEVEL"
    if "cung trên" in t: return "CUNG"
    if "chu vi" in t: return "CHU_VI"
    if "chéo" in t: return "CHEO"
    if "lệch" in t[:12]: return "LECH"
    if re.match(r"(cao tổng|dài tổng|dài ngang tổng|chiều cao tổng|cao vỏ)", t): return "CAO"
    if t.startswith("cao"): return "CAO_DO"
    if re.match(r"id\b", t): return "ID"
    if re.match(r"od\b", t): return "OD"
    if re.match(r"(bề rộng|bề dày|đường kính)", t): return "RONG"
    if "tim" in t[:30]: return "TIM"
    return "KHAC"

def so_hien(d, scene):
    """{nhãn: số đang hiện trên sketch}"""
    ra = {o["name"]: o["v"] for o in scene if o.get("t") == "dim" and o.get("v") is not None}
    chu = [o["s"] for o in scene if o.get("t") == "text"]
    for t in chu:
        if (g := re.match(r"(A9|A10) .*= (\d+)", t)): ra[g.group(1)] = int(g.group(2))
    cung = {g.group(1): int(g.group(2)) for t in chu if (g := re.match(r"([A-Z]\d+[A-Z]?)  .*ARC .* = (\d+)$", t))}
    tho = {r[0]: r[2] for r in d["rows"] if len(r) > 2}
    for ma, mt, *_ in d["rows"]:
        if (g := re.match(r"([A-Z]\d+[A-Z]?): cung", mt)) and g.group(1) in cung: ra[ma] = cung[g.group(1)]
    for a, b in (("A12", "A11"), ("A14", "A13"), ("A16", "A15"), ("A18", "A17")):       # 1 hình chiếu đứng: hai hướng dùng chung một dim
        if a not in ra and b in ra and isinstance(tho.get(a), (int, float)) and tho.get(a) == tho.get(b): ra[a] = ra[b]
    return ra

def _so(v): return f"{v:g}" if isinstance(v, (int, float)) else str(v)

def diem_do(d, scene, ds=None):
    """[(nhãn, nội dung, thiết kế, dung sai ±, kiểu 'pm' | 'max', nhóm, nguồn dung sai)]"""
    H = so_hien(d, scene); ds = ds or {}; ra = []
    for r in d["rows"]:
        ma, mt, v = r[0], r[1], (r[2] if len(r) > 2 else "")
        n = nhom(ma, mt); mt = re.sub(r"^tim →", "Tim ống →", mt)
        if n in ("PLUMB", "LEVEL"):
            kc = d.get("H") if n == "PLUMB" else d.get("OD_top") or d.get("OD"); t = ds.get(n) if ds.get(n) is not None else (iso_g(kc) if kc else None)
            ra.append((ma, mt, 0, t, "max", n, "dự án" if ds.get(n) is not None else "ISO 13920-G")); continue
        if not isinstance(v, (int, float)): continue
        tk = H.get(ma)
        if tk is None: tk = v if abs(abs(v) % 1 - 0.5) < 1e-6 else math.floor(v + 0.5)       # số đã làm tròn 0,1 mà đứng đúng .5 thì không làm tròn lần hai
        t = ds.get(n); ra.append((ma, mt, tk, t if t is not None else iso_b(abs(tk)), "pm", n, "dự án" if t is not None else "ISO 13920-B"))
    return ra

# ----------------------------------------------------------------------------- file dung sai của dự án
def doc_dung_sai(out_dir):
    p = os.path.join(out_dir, "DUNG_SAI_DU_AN.xlsx"); import openpyxl
    if not os.path.exists(p):
        wb = openpyxl.Workbook(); ws = wb.active; ws.title = "DUNG SAI"; ws.append(["MÃ", "NHÓM KÍCH THƯỚC", "DUNG SAI ± (mm)", "GHI CHÚ"])
        for k, (ten, _, _) in NHOM.items(): ws.append([k, ten, None, "độ lệch lớn nhất cho phép" if k in ("PLUMB", "LEVEL") else None])
        ws.append([]); ws.append([None, "Điền dung sai của dự án vào ô vàng ở cột C (ví dụ: 5 nghĩa là ±5 mm) rồi xuất lại sketch. Ô nào để trống thì phiếu dùng ISO 13920 cấp B / G và ghi là đề xuất."])
        from openpyxl.styles import Font, PatternFill
        for r in ws.iter_rows():
            for c in r: c.font = Font(name="Arial", size=10, bold=c.row == 1)
        for i in range(2, 2 + len(NHOM)): ws.cell(i, 3).fill = PatternFill("solid", fgColor="FFFF00")
        for c, w in zip("ABCD", (12, 44, 18, 36)): ws.column_dimensions[c].width = w
        try: wb.save(p)
        except OSError: pass
        return {}
    ra = {}
    for r in openpyxl.load_workbook(p, data_only=True).active.iter_rows(min_row=2, values_only=True):
        if r and r[0] in NHOM and r[2] not in (None, ""):
            try: v = float(str(r[2]).replace("±", "").replace(",", ".").strip())
            except ValueError: raise ValueError(f"DUNG_SAI_DU_AN.xlsx: dòng {r[0]} có '{r[2]}' không phải số")
            if v <= 0: raise ValueError(f"DUNG_SAI_DU_AN.xlsx: dòng {r[0]} phải lớn hơn 0")
            ra[r[0]] = v
    return ra

# ----------------------------------------------------------------------------- vật tư
def doc_nozzle(path):
    """nozzle schedule (xlsx): tự dò hàng tiêu đề có 'NOZ' → {tên: {mota, co, vl, noi, tc, od, t, tin, ghi}}"""
    import openpyxl
    for ws in openpyxl.load_workbook(path, data_only=True, read_only=True):
        R = [list(r) for r in ws.iter_rows(values_only=True)]
        i = next((i for i, r in enumerate(R) if any(re.match(r"\s*NOZ", str(c or ""), re.I) for c in r) and sum(c is not None for c in r) >= 4), None)
        if i is None: continue
        h = [" ".join(str(c or "").upper().split()) for c in R[i]]
        cot = lambda *k: next((j for j, t in enumerate(h) if any(re.search(q, t) for q in k)), None)
        C = {"ten": cot(r"^NOZ"), "mota": cot("DESCR", "MÔ TẢ"), "co": cot("SIZE", "QUY CÁCH"), "vl": cot("MATERIAL", "VẬT LIỆU"), "noi": cot(r"^CON"), "tc": cot("TIÊU CHUẨN", "STANDARD"), "od": cot(r"^OD"),
             "t": cot(r"DÀY DANH NGHĨA", r"(THK|THICK|DÀY).*MM"), "tin": cot(r"(DÀY|THK|THICK).*INCH"), "ghi": cot("GHI CHÚ", "REMARK")}
        ra = {}
        for r in R[i + 1:]:
            g = lambda k: r[C[k]] if C[k] is not None and C[k] < len(r) else None
            ten = str(g("ten") or "").strip().upper()
            if not re.fullmatch(r"[A-Z]{1,2}\d{1,3}[A-Z]?", ten): continue
            f = lambda v: float(v) if re.fullmatch(r"\d+(\.\d+)?", str(v if v is not None else "").strip()) else None
            ra[ten] = {k: (f(g(k)) if k in ("od", "t", "tin") else str(g(k) if g(k) is not None else "").strip()) for k in C if k != "ten"}
        if ra: return ra
    raise ValueError("không thấy bảng nozzle schedule (hàng tiêu đề có 'NOZ. NO.')")

def _in(v, k=3): return f"{v / 25.4:.{k}f}".rstrip("0").rstrip(".") + '"'
TEN_MA = (("TED", "Tấm vỏ"), ("RSD", "Riser"), ("SLR", "Vòng khớp trượt"), ("DRP", "Drain pot"), ("FLB", "Flash bell"), ("RPD", "Đĩa rupture disc"), ("PCL", "Nắp bịt ống"), ("PSS", "Gối đỡ"), ("PPT", "Ống"), ("LIL", "Móc cẩu"))

def vat_tu(d, items, lich=None, bo=("TJS",)):
    """[(vị trí, tên, mã, quy cách, vật liệu, dài, SL, OD, ID, T, ghi chú)]; dòng chỉ có 1 phần tử = tiêu đề nhóm"""
    vanh = {c: f"Vành {i + 1}" for i, r in enumerate(d.get("rings") or []) for c in r.get("codes", [])}
    gop = OrderedDict()
    for i in items:
        ma = re.sub(r"^(0+|X+)", "", str(i["code"]).strip().upper())
        if ma.startswith(tuple(bo)): continue
        k = (ma, str(i.get("profile") or "").upper().replace(" ", ""), i.get("length")); gop[k] = gop.get(k, 0) + 1
    ra = [("CHI TIẾT TRONG CHECKLIST",)]
    for (ma, pf, L), n in sorted(gop.items(), key=lambda t: (not t[0][0].startswith("TED"), t[0][0])):
        od = t = idd = None; ten = next((v for k, v in TEN_MA if ma.startswith(k)), "Chi tiết"); ghi = ""
        if (g := re.fullmatch(r"PL(\d+(?:\.\d+)?)X(\d+(?:\.\d+)?)", pf)): t = float(g.group(1))
        elif (g := re.fullmatch(r"PD(\d+(?:\.\d+)?)X(\d+(?:\.\d+)?)", pf)): od, t = float(g.group(1)), float(g.group(2)); idd = od - 2 * t
        if ma.startswith(("DRP", "FLB")): ghi = "Cụm: kiểm theo bản vẽ chế tạo riêng"
        if ma.startswith("RPD"): ghi = "Lắp sau, không đo trên sketch"
        ra.append((vanh.get(ma, "-"), ten, ma, pf or "-", "theo MTC", f"{L:.0f}" if L else "-", str(n), od, idd, t, ghi))
    nz = d.get("nozzles") or []
    if nz:
        ra.append(("NOZZLE" + ("" if lich else " (CHƯA NẠP NOZZLE SCHEDULE: chỉ có số đo trên hình)"),))
        for q in sorted(nz, key=lambda q: (re.sub(r"\d", "", q["ten"]), int(re.sub(r"\D", "", q["ten"])))):
            l = (lich or {}).get(q["ten"]); vt = f"{q['goc']:g}°" if q.get("goc") is not None else "-"
            if not l: ra.append((q["ten"], "Nozzle", vt, "-", "-", "-", "1", round(q["od"], 1) if q.get("od") else None, None, None, "Không có trong nozzle schedule" if lich else "")); continue
            ghi = ""; khop = "SW" in l["tc"].upper() or "B16.11" in l["co"].upper(); od, t = l["od"], l["t"]
            if od and not khop: ghi = "Khớp hình vẽ" if any(abs(w - od) <= 2 for w in q["rong"]) else f"LỆCH: hình vẽ không có OD {od:g}, QC hỏi lại"
            elif khop: ghi = f"Khớp nối: OD ống nối {od:g}; OD thân đo trên hình {q['od']:.1f}; T là thành ổ cắm" if od and q.get("od") else "Khớp nối"
            elif not od: ghi = "Xem bản vẽ riêng"
            ra.append((q["ten"], l["mota"], vt, l["co"], l["vl"] or "-", "-", "1", None if khop else od, None if khop or not (od and t) else od - 2 * t, t, ghi))
    return ra

# ----------------------------------------------------------------------------- xuất
KE_HOACH = [("1", "Tổ hợp vành với landing bar, trước hàn", (1,), "Thước thép, thước quấn"), ("2", "Ghép vành, trước hàn mối vòng", (2,), "Thước thép, dọi hoặc laser, máy thuỷ bình"), ("3", "Sau hàn mối vòng, đo lại", (1, 2), "Như bước 1 và 2"),
            ("4", "Lấy dấu lỗ, trước khi cắt", (31,), "Thước quấn, thước lá, laser, mũi đột"), ("5", "Gá nozzle, gối; đo lại sau hàn", (32,), "Dây tim hoặc laser, ke, thước cặp"), ("6", "Kiểm cuối trước khi giao: đo lại vì nhiệt hàn nozzle làm méo thân", (1, 2, 31, 32), "Như các bước trên")]
NGUYEN_TAC = ["Mốc cao độ là MẶT DƯỚI landing bar đáy. Mốc góc là bốn đường 0/90/180/270° đột dấu chìm ở cả đáy và đỉnh, giữ dấu đến khi bàn giao.", "Đo trước và sau hàn tại đúng điểm cũ, cùng dụng cụ, khi vật đã nguội.",
              "Không đọc thước từ đầu móc: kẹp ở vạch 100 rồi trừ 100. Dụng cụ phải còn hạn hiệu chuẩn.", "Lấy dấu lỗ xong phải có người thứ hai đo lại rồi mới cho cắt.", "Một điểm vượt dung sai: đo lại lần hai, vẫn vượt thì dừng và báo kỹ thuật, không tự nắn."]

def _gon(L):
    """A1, A2, A3, A5 → A1~A3, A5"""
    ra = []; 
    for a in L:
        m = re.fullmatch(r"([A-Z]+)(\d+)", a)
        if m and ra and ra[-1][0] == m.group(1) and ra[-1][2] == int(m.group(2)) - 1: ra[-1][2] += 1
        elif m: ra.append([m.group(1), int(m.group(2)), int(m.group(2))])
        elif a not in [q[0] for q in ra]: ra.append([a, None, None])
    return ", ".join(q[0] if q[1] is None else f"{q[0]}{q[1]}" + (f"~{q[0]}{q[2]}" if q[2] > q[1] else "") for q in ra)

def can_chot(d, D):
    ra = [f"{e['name']}: {e.get('source')} = {e.get('value')}, {e.get('check')} = {e.get('check_value')}." for e in d.get("evidence") or [] if e.get("ok") is False]
    ra += [re.sub(r"^CẦN SOÁT – ", "", w) for w in d.get("warnings") or [] if not w.startswith("QC VẼ THÊM")]
    if any(q[6].startswith("ISO") for q in D): ra.append("Dung sai trên phiếu là ĐỀ XUẤT theo ISO 13920 cấp B (kích thước) và G (thẳng đứng, bằng mặt), chưa phải dung sai dự án. Kỹ thuật xác nhận, hoặc điền vào DUNG_SAI_DU_AN.xlsx rồi xuất lại.")
    return ra

def _pdf(path, sec, D, VT, chot, H):
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    from matplotlib.backends.backend_pdf import PdfPages
    from matplotlib import font_manager as fm
    from matplotlib.textpath import TextPath
    from . import khung as K
    have = {x.name for x in fm.fontManager.ttflist}; fam = [x for x in ("Arial", "Liberation Sans", "DejaVu Sans") if x in have][0]; pt = 72 / 25.4 / 0.716
    fp = {b: fm.FontProperties(family=fam, weight="bold" if b else "normal") for b in (0, 1)}; _w = {}
    def rong(t, h, b=0):
        if (t, b) not in _w: _w[(t, b)] = TextPath((0, 0), t, size=10, prop=fp[b]).get_extents().width if t.strip() else 0
        return _w[(t, b)] / 10 * h * pt * 25.4 / 72
    def xuong(t, w, h, b=0):
        ra = [""]
        for q in str(t).split(" "):
            if ra[-1] and rong(ra[-1] + " " + q, h, b) > w: ra.append(q)
            else: ra[-1] = (ra[-1] + " " + q).strip()
        return ra
    T = []      # tờ: (tiêu đề, phụ đề, [lệnh vẽ])
    def to(td, pd): T.append((td, pd, [])); return T[-1][2]
    CAO_DAY = K.YT + 4
    def bang(td, pd, cot, rows, y=None, h=2.3, ve=None):
        """bảng tự sang tờ; cot [(tên, rộng mm)] cộng lại = 406"""
        k = (K.X1 - K.X0) / sum(c[1] for c in cot); cot = [(t, w * k) for t, w in cot]; xs = [K.X0]
        for _, w in cot: xs.append(xs[-1] + w)
        L = ve if ve is not None else to(td, pd); y = y or K.Y1
        def dau(L, y):
            hang = [xuong(t, w - 2, h, 1) for t, w in cot]; cao = max(map(len, hang)) * h * 1.55 + 2.6
            L.append(("o", K.X0, y - cao, K.X1, y))
            for (t, w), q, x in zip(cot, hang, xs):
                for i, s in enumerate(q): L.append(("t", x + w / 2, y - cao / 2 + (len(q) / 2 - i - 0.5) * h * 1.55, s, h, 1, "center"))
            return y - cao, y
        y, tren = dau(L, y)
        def cot_doc(L, tren, day, bo=()):
            for x in xs[1:-1]: L.append(("l", x, day, x, tren, bo))
        nh = []
        for r in rows:
            if len(r) == 1:
                cao = h * 1.55 + 2.2
                if y - cao - 8 < CAO_DAY: cot_doc(L, tren, y, nh); L.append(("l", K.X0, y, K.X1, y, ())); L = to(td, pd + " (tiếp)"); nh = []; y, tren = dau(L, K.Y1)
                L += [("o", K.X0, y - cao, K.X1, y), ("t", K.X0 + 2, y - cao / 2, r[0], h, 1, "left")]; nh.append((y - cao, y)); y -= cao; continue
            hang = [xuong(c if c is not None else "-", w - 2.4, h) for c, (_, w) in zip(r, cot)]; cao = max(max(map(len, hang)) * h * 1.5 + 2.2, 6.2)
            if y - cao < CAO_DAY: cot_doc(L, tren, y, nh); L = to(td, pd + " (tiếp)"); nh = []; y, tren = dau(L, K.Y1)
            for q, (_, w), x in zip(hang, cot, xs):
                giua = w < 40
                for i, s in enumerate(q): L.append(("t", x + (w / 2 if giua else 1.2), y - cao / 2 + (len(q) / 2 - i - 0.5) * h * 1.5, s, h, 0, "center" if giua else "left"))
            y -= cao; L.append(("l", K.X0, y, K.X1, y, ()))
        cot_doc(L, tren, y, nh); return L, y
    def doan(L, y, td, ds, td2=""):
        L.append(("t", K.X0 + 3, y - 4, td, 2.9, 1, "left")); y -= 9
        for i, s in enumerate(ds):
            for j, q in enumerate(xuong(f"{i + 1}. {s}", K.X1 - K.X0 - 10, 2.4)):
                if y < CAO_DAY: L = to(td, td2 or "tiếp"); y = K.Y1 - 6
                L.append(("t", K.X0 + (3 if j == 0 else 7), y, q, 2.4, 0, "left")); y -= 4.4
            y -= 1.2
        return L, y
    nh2 = {}
    for q in D: nh2.setdefault(q[5], []).append(q[0])
    cd = {1: [n for n in NHOM if NHOM[n][1] == 1], 2: [n for n in NHOM if NHOM[n][1] == 2], 31: ["CAO_DO", "CUNG", "LECH"], 32: ["CAO_DO", "TIM", "RONG", "LECH", "KHAC"]}
    R = []
    for so, ten, g, dc in KE_HOACH:
        ns = list(dict.fromkeys(n for i in g for n in cd[i] if n in nh2))
        if ns: R.append((str(len(R) + 1), ten, "; ".join(NHOM[n][0] for n in ns), dc, "; ".join(_gon(nh2[n]) for n in ns), "□", "□", ""))
    L, y = bang("KẾ HOẠCH ĐO THEO CÔNG ĐOẠN", "Đo đúng thời điểm, chưa đạt thì không chuyển bước", [("BƯỚC", 13), ("CÔNG ĐOẠN", 72), ("KÍCH THƯỚC PHẢI ĐO", 96), ("DỤNG CỤ", 60), ("ĐIỂM TRÊN SKETCH", 74), ("ĐẠT", 13), ("KHÔNG", 17), ("QC / NGÀY", 60)], R, h=2.4)
    doan(L, y - 4, "NGUYÊN TẮC ĐO", NGUYEN_TAC)
    R = []
    for n in NHOM:
        qs = [q for q in D if q[5] == n]
        if not qs: continue
        R.append((f"{NHOM[n][0].upper()}   |   Cách đo: {NHOM[n][2]}",))
        for q in qs: R.append((q[0], q[1], _so(q[2]) if q[4] == "pm" else "0", (f"±{_so(q[3])}" if q[4] == "pm" else f"≤ {_so(q[3])}") + ("" if q[6] == "dự án" else " *") if q[3] is not None else "-", "", "", "", "□", "□", ""))
    L, y = bang("BẢNG ĐIỂM ĐO", "(*) dung sai đề xuất theo ISO 13920, chờ kỹ thuật chốt" if any(q[6] != "dự án" for q in D) else "Dung sai theo dự án", [("ĐIỂM", 18), ("KÍCH THƯỚC", 128), ("THIẾT KẾ", 24), ("DUNG SAI", 24), ("TRƯỚC HÀN", 32), ("SAU HÀN", 32), ("CHÊNH", 24), ("ĐẠT", 13), ("KHÔNG", 17), ("GHI CHÚ", 60)], R)
    f1 = lambda v: "-" if v is None else f"{v:g}\n".strip() + f" ({_in(v)})"
    bang("BẢNG CHECK VẬT TƯ", "QC tick ĐẠT hoặc KHÔNG cho từng chi tiết. OD, ID, T: mm (inch)", [("VỊ TRÍ", 20), ("TÊN CHI TIẾT", 60), ("MÃ / GÓC", 24), ("QUY CÁCH", 46), ("VẬT LIỆU", 24), ("DÀI", 16), ("SL", 10), ("OD", 32), ("ID", 32), ("T", 28), ("ĐẠT", 13), ("KHÔNG", 17), ("GHI CHÚ", 76)],
         [r if len(r) == 1 else (*r[:7], f1(r[7]), f1(r[8]), f1(r[9]), "□", "□", r[10]) for r in VT], h=2.1)
    if chot: bang("ĐIỂM CẦN KỸ THUẬT CHỐT", "Chốt trước khi cắt lỗ và trước khi phát hành", [("STT", 12), ("NỘI DUNG", 230), ("KỸ THUẬT TRẢ LỜI", 160)], [(str(i + 1), t, "") for i, t in enumerate(chot)], h=2.4)
    with PdfPages(path) as out:
        for i, (td, pd, L) in enumerate(T):
            fig = plt.figure(figsize=(K.W / 25.4, K.H / 25.4), facecolor="white"); a = fig.add_axes([0, 0, 1, 1]); a.set_xlim(0, K.W); a.set_ylim(0, K.H); a.axis("off")
            a.plot([K.X0, K.X1, K.X1, K.X0, K.X0], [K.Y0, K.Y0, K.Y1, K.Y1, K.Y0], color="black", lw=1.1)
            for p, q in K.LINES: a.plot([p[0], q[0]], [p[1], q[1]], color="black", lw=1.1 if p[1] == q[1] == K.YT else 0.5)
            s = dict(i=i + 1, n=len(T), sec=sec, title=td, sub=pd, codes="", views="Sketch " + sec + " và checklist", k="-", ok=True)
            for x, y, t, h, b, ce in K._cells_goc(s):
                t = {"MẶT CẮT GỐC": "THEO", "SKETCH ĐO NGHIỆM THU QC": "PHIẾU KIỂM SOÁT KÍCH THƯỚC", "TỶ LỆ IN A3": "", "1:-": ""}.get(t, t)
                if t: a.text(x, y, t, fontsize=K._fit(t, h, K._width(x, ce)) * pt, fontproperties=None, family=fam, weight="bold" if b else "normal", ha="center" if ce else "left", va="center", color="black")
            for q in L:
                if q[0] == "t": a.text(q[1], q[2], q[3], fontsize=q[4] * pt, family="DejaVu Sans" if q[3] == "□" else fam, weight="bold" if q[5] else "normal", ha=q[6], va="center", color="black")
                elif q[0] == "o": a.plot([q[1], q[3], q[3], q[1], q[1]], [q[2], q[2], q[4], q[4], q[2]], color="black", lw=0.8)
                else:       # đường cột: ngắt ở hàng tiêu đề nhóm
                    y0 = q[2]; y1 = q[4]
                    for d0, d1 in sorted(q[5]): 
                        if q[1] == q[3]: a.plot([q[1], q[1]], [y0, d0], color="black", lw=0.35); y0 = d1
                    a.plot([q[1], q[3]], [y0, y1] if q[1] == q[3] else [q[2], q[4]], color="black", lw=0.35)
            out.savefig(fig); plt.close(fig)
    return len(T)

def _xlsx(path, sec, D, VT, chot):
    import openpyxl
    from openpyxl.styles import Font, Alignment, Border, Side, PatternFill
    from openpyxl.formatting.rule import CellIsRule
    from openpyxl.worksheet.datavalidation import DataValidation
    wb = openpyxl.Workbook(); v = Side(style="thin", color="999999"); O = Border(v, v, v, v); dam = Font(bold=True, name="Arial", size=10); th = Font(name="Arial", size=10); xam = PatternFill("solid", fgColor="E7E6E6"); nhap = PatternFill("solid", fgColor="FFF9DB")
    def trang(ws, td, cot):
        ws["A1"] = f"{td} – {sec}"; ws["A1"].font = Font(bold=True, name="Arial", size=13); ws["A2"] = "Chỉ nhập vào ô vàng. Số đo ghi mm, ví dụ 3559 hoặc 3559.5; KẾT QUẢ tự tính." if td.startswith("BẢNG ĐIỂM") else "Chỉ nhập vào ô vàng." if td.startswith("BẢNG") else None; ws["A2"].font = Font(name="Arial", size=9, italic=True)
        for j, (t, w) in enumerate(cot, 1):
            c = ws.cell(3, j, t); c.font = dam; c.fill = xam; c.border = O; c.alignment = Alignment(wrap_text=True, vertical="center", horizontal="center"); ws.column_dimensions[c.column_letter].width = w
        ws.freeze_panes = "A4"; ws.page_setup.orientation = "landscape"; ws.page_setup.paperSize = 8; ws.page_setup.fitToWidth = 1; ws.page_setup.fitToHeight = 0; ws.sheet_properties.pageSetUpPr = openpyxl.worksheet.properties.PageSetupProperties(fitToPage=True); ws.print_title_rows = "3:3"
    def hang(ws, i, ds):
        for j, x in enumerate(ds, 1): c = ws.cell(i, j, x); c.font = th; c.border = O; c.alignment = Alignment(wrap_text=True, vertical="center")
    ws = wb.active; ws.title = "ĐIỂM ĐO"; trang(ws, "BẢNG ĐIỂM ĐO", [("ĐIỂM", 9), ("KÍCH THƯỚC", 58), ("THIẾT KẾ", 11), ("DUNG SAI ±", 11), ("NGUỒN DUNG SAI", 16), ("TRƯỚC HÀN", 13), ("SAU HÀN", 13), ("CHÊNH (sau hàn)", 13), ("KẾT QUẢ trước hàn", 13), ("KẾT QUẢ sau hàn", 13), ("GHI CHÚ", 30)])
    for i, q in enumerate(D, 4):
        kq = lambda c: f'=IF({c}{i}="","",IF(ABS({c}{i}-C{i})<=D{i}+0.000001,"ĐẠT","KHÔNG"))'
        hang(ws, i, [q[0], q[1], q[2], q[3], q[6] if q[6] == "dự án" else q[6] + " (đề xuất)", None, None, f'=IF(G{i}="","",G{i}-C{i})', kq("F"), kq("G"), "ghi độ lệch lớn nhất đo được" if q[4] == "max" else None])
        for c in "FG": ws[f"{c}{i}"].fill = nhap
    n = 3 + len(D)
    for r in (f"I4:J{n}",):
        ws.conditional_formatting.add(r, CellIsRule(operator="equal", formula=['"ĐẠT"'], fill=PatternFill("solid", bgColor="C6EFCE"))); ws.conditional_formatting.add(r, CellIsRule(operator="equal", formula=['"KHÔNG"'], fill=PatternFill("solid", bgColor="FFC7CE")))
    ws["G1"] = "Đạt / tổng (sau hàn):"; ws["G1"].font = dam; ws["J1"] = f'=COUNTIF(J4:J{n},"ĐẠT")&" / {len(D)}"'; ws["J1"].font = dam
    ws = wb.create_sheet("VẬT TƯ"); trang(ws, "BẢNG CHECK VẬT TƯ", [("VỊ TRÍ", 10), ("TÊN CHI TIẾT", 34), ("MÃ / GÓC", 12), ("QUY CÁCH", 26), ("VẬT LIỆU", 13), ("DÀI (mm)", 10), ("SL", 6), ("OD (mm)", 10), ("ID (mm)", 10), ("T (mm)", 9), ("OD (inch)", 10), ("ID (inch)", 10), ("T (inch)", 9), ("KẾT QUẢ", 11), ("SỐ MTC / HEAT", 18), ("GHI CHÚ", 48)])
    dv = DataValidation(type="list", formula1='"ĐẠT,KHÔNG"', allow_blank=True); ws.add_data_validation(dv); i = 4
    for r in VT:
        if len(r) == 1: c = ws.cell(i, 1, r[0]); c.font = dam; c.fill = xam; ws.merge_cells(start_row=i, end_row=i, start_column=1, end_column=16)
        else:
            so = lambda x: float(x) if isinstance(x, str) and re.fullmatch(r"\d+(\.\d+)?", x) else x
            hang(ws, i, [*r[:5], so(r[5]), so(r[6]), *(round(x, 2) if x is not None else "-" for x in r[7:10]), *(round(x / 25.4, 3) if x is not None else "-" for x in r[7:10]), None, None, r[10]]); dv.add(f"N{i}"); ws[f"N{i}"].fill = nhap; ws[f"O{i}"].fill = nhap
        i += 1
    ws = wb.create_sheet("CẦN CHỐT"); trang(ws, "ĐIỂM CẦN KỸ THUẬT CHỐT", [("STT", 7), ("NỘI DUNG", 110), ("KỸ THUẬT TRẢ LỜI", 60)])
    for i, t in enumerate(chot, 1): hang(ws, 3 + i, [i, t, None])
    wb.save(path)

def lap(key, items, d, out_dir, lich=None, bo=("TJS",), log=print):
    """gọi sau khi dựng sketch xong; lỗi ở đây không làm hỏng sketch"""
    ten = key.replace(" ", "_"); p = os.path.join(out_dir, f"SKETCH_{ten}.scene.json")
    scene = json.load(open(p, encoding="utf-8"))["scene"] if os.path.exists(p) else []
    D = diem_do(d, scene, doc_dung_sai(out_dir)); VT = vat_tu(d, items, lich, bo); chot = can_chot(d, D)
    b = os.path.join(out_dir, f"QC_KICH_THUOC_{ten}"); n = _pdf(b + ".pdf", key, D, VT, chot, d.get("H")); _xlsx(b + ".xlsx", key, D, VT, chot)
    log(f"  phiếu kiểm soát: {len(D)} điểm đo, {sum(len(r) > 1 for r in VT)} dòng vật tư, {n} tờ → {b}.pdf / .xlsx")
    return D, VT, chot
