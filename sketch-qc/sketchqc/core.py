# -*- coding: utf-8 -*-
"""
Sketch QC core — dựng sketch đo nghiệm thu QC cho section ống/duct thép từ:
  * PKL (xlsx)       : danh sách mã theo SECTION
  * GA (DXF)         : hình chiếu đứng (cao độ từng vành)
  * SECTIONS (DXF)   : các mặt cắt Tekla (đường kính, landing bar, mark)
Đầu ra: DXF sketch 1:1 (1 đơn vị = 1 mm), JSON số liệu, SVG xem nhanh.
Quy tắc nhãn (chốt 27/12/2026):
  A1–A4  ID landing bar vành đáy, 4 hướng 0/45/90/135°
  A5–A8  OD vỏ vành đỉnh, 4 hướng
  A9/A10 chu vi đáy/đỉnh
  A11–A14 cao tổng section tại 0/90/180/270°
  A15–A18 đường chéo (chữ X) từ góc mép trong landing bar lên góc ngoài đỉnh đối diện
  Góc: 0° = đỉnh hình, ngược chiều kim đồng hồ.
  Cấu kiện đơn giản (không nozzle/gối): 1 hình chiếu đứng, nhãn gộp 2 góc.
  LEVEL L1–L8, PLUMB P1–P4: sketch vòng tròn riêng. TJS bỏ. Mặt cắt Tekla gốc giữ layer TEKLA-GOC.
"""
from __future__ import annotations
import math, re, json, sys, os, time
from collections import defaultdict, Counter
from dataclasses import dataclass, field, asdict

import ezdxf
from ezdxf.math import Vec2

TOL_MM = 1.0           # sai số cho phép khi tự kiểm (mm)
SKIP_PREFIX = ("TJS",) # mã không lắp thử → bỏ khỏi sketch

# ----------------------------------------------------------------------------- PKL
def load_pkl(path: str) -> dict:
    """Trả về {section_key: [ {code, type, profile, desc} ]} ; section_key = 'SECTION 30'."""
    import openpyxl
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    ws = next((wb[n] for n in ("PKL", "Checklist") if n in wb.sheetnames), wb[wb.sheetnames[0]])
    rows = list(ws.iter_rows(values_only=True))
    # tự dò cột: hàng tiêu đề có 'Member No'; cột section là 'Note6' (PKL) hoặc tiêu đề bắt đầu bằng 'SECTION' (checklist)
    norm = lambda c: " ".join(str(c).split()) if c else ""
    hdr_i = next(i for i, r in enumerate(rows) if r and any(norm(c) == "Member No" for c in r if c))
    hdr = [norm(c) for c in rows[hdr_i]]
    def col(*names):
        for n in names:
            if n in hdr: return hdr.index(n)
        return None
    c_sec = col("Note6")
    if c_sec is None: c_sec = next((i for i, h in enumerate(hdr) if h.upper().startswith("SECTION")), None)
    c_code = col("Member No"); c_type = col("Type"); c_prof = col("Section"); rieng = None
    if c_sec is None or c_sec == c_prof and not any(r and c_sec < len(r) and re.match(r"\s*SECTION\s*\d", str(r[c_sec] or "").upper()) for r in rows[hdr_i + 1:]):      # checklist riêng của MỘT section: tên lấy từ tên file, rồi tên sheet
        g_ = next((g_ for t_ in (re.sub(r"^[0-9a-f]{8}-", "", os.path.splitext(os.path.basename(path))[0]), ws.title) if (g_ := re.search(r"SEC(?:TION)?[\s_.\-]*(\d+[A-Z]?)(?![A-Z0-9])", t_.upper()))), None)
        if not g_: raise ValueError("checklist không có cột section. Nếu file chỉ gồm một section thì đặt tên file có số section, ví dụ 'Section 22.xlsx'")
        rieng = f"SECTION {g_.group(1)}"
    c_mark = col("Ký hiệu", "Phase")
    c_w = col("Weight [kg]"); c_len = col("Length [mm]")
    def num(v):
        try: return float(v)
        except (TypeError, ValueError): return None
    g = lambda r, c: (r[c] if c is not None and c < len(r) else None)
    out = defaultdict(list)
    for r in rows[hdr_i + 1:]:
        if not r or not (rieng or g(r, c_sec)) or not g(r, c_code): continue
        if rieng and not re.match(r"[0X]*[A-Z]{2,4}\d{3,5}$", str(g(r, c_code)).strip().upper()): continue
        sec = rieng or " ".join(str(g(r, c_sec)).split()).upper()
        if not sec.startswith("SECTION"): continue
        code = str(g(r, c_code)).strip()
        out[sec].append({"code": code, "type": str(g(r, c_type) or ""), "prefix": re.sub(r"\d+$", "", code)[:3] if col("Ký hiệu") is None else str(g(r, c_mark) or "").strip(),
                         "profile": str(g(r, c_prof) or "").strip(), "weight": num(g(r, c_w)), "length": num(g(r, c_len))})
    return dict(out)

def plate_height(profile: str):
    m = re.search(r"PL\s*(\d+)\s*[xX]\s*(\d+)", profile or "")
    return int(m.group(2)) if m else None

# ----------------------------------------------------------------------------- DXF helpers
class Geo:
    """Hình học phẳng của 1 view Tekla (toạ độ bản vẽ, chưa nhân tỷ lệ)."""
    def __init__(self):
        self.segs = []   # (kind, x1,y1,x2,y2, color)
        self.arcs = []   # (kind, cx,cy,r,a0,a1,full)
        self.texts = []  # (kind, x,y,h,text,rot)

def _xform_chain(ins):
    """Ma trận INSERT (tịnh tiến, xoay, tỷ lệ)"""
    return ins.matrix44()

def walk_view(doc, inserts, kinds=None, exclude_names=(), depth_max=6) -> Geo:
    g = Geo()
    from ezdxf.math import Matrix44
    def walk(name, m: Matrix44, kind, depth, top):
        if depth > depth_max: return
        blk = doc.blocks.get(name)
        if blk is None: return
        ux, uy = m.transform_direction(Vec2(1, 0)), m.transform_direction(Vec2(0, 1)); da = math.degrees(math.atan2(ux.y, ux.x)); guong = ux.x * uy.y - ux.y * uy.x < 0
        for x in blk:
            t = x.dxftype()
            try:
                if t == "LINE":
                    a = m.transform(x.dxf.start); b = m.transform(x.dxf.end)
                    g.segs.append((kind, a.x, a.y, b.x, b.y, x.dxf.color, top))
                elif t == "LWPOLYLINE":
                    pts = [m.transform(Vec2(p[0], p[1])) for p in x.get_points("xy")]
                    if x.closed and len(pts) > 2: pts.append(pts[0])
                    for a, b in zip(pts, pts[1:]): g.segs.append((kind, a.x, a.y, b.x, b.y, x.dxf.color, top))
                elif t in ("ARC", "CIRCLE"):
                    c = m.transform(x.dxf.center); sc = m.transform_direction(Vec2(1, 0)).magnitude
                    r = x.dxf.radius * sc
                    if t == "CIRCLE": g.arcs.append((kind, c.x, c.y, r, 0.0, 360.0, True, top))
                    elif guong: g.arcs.append((kind, c.x, c.y, r, (da - x.dxf.end_angle) % 360, (da - x.dxf.start_angle) % 360, False, top))
                    elif abs(da) > 1e-9: g.arcs.append((kind, c.x, c.y, r, (x.dxf.start_angle + da) % 360, (x.dxf.end_angle + da) % 360, False, top))
                    else: g.arcs.append((kind, c.x, c.y, r, x.dxf.start_angle, x.dxf.end_angle, False, top))
                elif t == "TEXT":
                    p = m.transform(x.dxf.insert); g.texts.append((kind, p.x, p.y, x.dxf.height, x.dxf.text, x.dxf.rotation + da, top))
                elif t == "MTEXT":
                    p = m.transform(x.dxf.insert); g.texts.append((kind, p.x, p.y, x.dxf.char_height, x.text, x.dxf.rotation + da, top))
                elif t == "INSERT":
                    walk(x.dxf.name, x.matrix44() @ m, kind, depth + 1, top)
            except Exception:
                pass
    for ins in inserts:
        kind = ins.dxf.name.split("-")[0]
        if kinds and kind not in kinds: continue
        if ins.dxf.name in exclude_names: continue
        walk(ins.dxf.name, ins.matrix44(), kind, 0, ins.dxf.name)
    return g

def group_views(doc):
    """INSERT model space nhóm theo VIEWID cuối tên block."""
    views = defaultdict(list)
    for e in doc.modelspace():
        if e.dxftype() == "INSERT":
            m = re.search(r"- (\d+)$", e.dxf.name)
            if m: views[m.group(1)].append(e)
    return views

def view_title(doc, inserts):
    """('SECTION', '63', scale 50) từ block Unknown-"""
    title, num, scale = None, None, None
    for e in inserts:
        if e.dxf.name.startswith("Unknown"):
            ts = [x.dxf.text for x in doc.blocks[e.dxf.name] if x.dxftype() == "TEXT"]
            for i, t in enumerate(ts):
                q = re.fullmatch(r"\s*(SECTION|DETAIL)\s*:?\s*([A-Z0-9]+)(?:\s*-\s*[A-Z0-9]+)?\s*", t.upper())      # chữ gõ liền 'SECTION: 47-47'
                if q and title in (None, "SCALE"): title, num = q.group(1), q.group(2)
                if t.endswith(":") and i + 1 < len(ts) and title is None: title, num = t[:-1], ts[i + 1]
                m = re.fullmatch(r"1:(\d+)", t.strip())
                if m: scale = int(m.group(1))
    return title, num, scale

def view_marks(doc, inserts):
    """{code: insert} từ các block Mark- (TEXT bên trong)"""
    out = defaultdict(list)
    for e in inserts:
        if e.dxf.name.startswith("Mark"):
            for x in doc.blocks[e.dxf.name]:
                if x.dxftype() == "TEXT":
                    out[x.dxf.text.strip()].append(e)
    return dict(out)

def norm_code(s: str) -> str:
    """'00TED3214' / 'XXTJS3001' -> 'TED3214' / 'TJS3001'"""
    return re.sub(r"^(0+|X+)", "", s.strip().upper())

# ----------------------------------------------------------------------------- phân tích mặt cắt
def cung_gay(geo: Geo, scale: float) -> Geo:
    """Tekla xuất tấm vỏ có lỗ khoét thành chuỗi đoạn thẳng ngắn thay vì cung. Nối các đoạn liền nhau, khớp đường tròn qua các đỉnh (đỉnh nằm đúng trên cung thật)
    → bản sao geo có thêm các cung khớp trong 0,3 mm. Chỉ dùng để ĐO, hình vẽ vẫn giữ nét gốc."""
    import numpy as np
    g = Geo(); g.segs, g.texts = geo.segs, geo.texts; g.arcs = list(geo.arcs); by = defaultdict(list)
    for q in geo.segs:
        if q[0] == "Part": by[q[6]].append(q)
    def khop(P, top):
        if len(P) < 9: return
        A = np.array(P); c0 = A.mean(axis=0); B = A - c0; M = np.c_[2 * B, np.ones(len(B))]; so, *_ = np.linalg.lstsq(M, (B ** 2).sum(axis=1), rcond=None)
        r2 = so[2] + so[0] ** 2 + so[1] ** 2
        if r2 <= 0: return
        r = float(math.sqrt(r2)); cx, cy = float(so[0] + c0[0]), float(so[1] + c0[1])
        if r * scale < 300 or np.abs(np.hypot(A[:, 0] - cx, A[:, 1] - cy) - r).max() * scale > 0.3: return
        t = [math.degrees(math.atan2(y - cy, x - cx)) for x, y in P]; ccw = ((t[1] - t[0] + 540) % 360 - 180) > 0
        a0, a1 = (t[0], t[-1]) if ccw else (t[-1], t[0]); g.arcs.append(("Part", cx, cy, r, a0 % 360, a1 % 360, False, top))
    for top, S in by.items():
        nd = defaultdict(list); K = lambda x, y: (round(x, 3), round(y, 3))
        for i, q in enumerate(S): nd[K(q[1], q[2])].append(i); nd[K(q[3], q[4])].append(i)
        dung = set()
        for i, q in enumerate(S):
            if i in dung: continue
            dung.add(i); P = [(q[1], q[2]), (q[3], q[4])]
            for dau in (False, True):       # kéo dài về hai phía
                while True:
                    if dau: P.reverse()
                    (ax, ay), (bx, by_) = P[-2], P[-1]; nx = None
                    for j in nd[K(bx, by_)]:
                        if j in dung: continue
                        w = S[j]; e = (w[3], w[4]) if K(w[1], w[2]) == K(bx, by_) else (w[1], w[2])
                        t = (math.degrees(math.atan2(e[1] - by_, e[0] - bx) - math.atan2(by_ - ay, bx - ax)) + 540) % 360 - 180
                        if abs(t) <= 8 and 0.2 < math.dist(e, (bx, by_)) / max(1e-9, math.dist((ax, ay), (bx, by_))) < 5: nx = (j, e); break
                    if nx: dung.add(nx[0]); P.append(nx[1])
                    if dau: P.reverse()
                    if not nx: break
            khop(P, top)
    return g

def ring_radii(geo: Geo, scale: float):
    """Gom cung theo (tâm, bán kính) → [{r_mm, c:(x,y)mm, n}], sắp theo r"""
    groups = []
    for kind, cx, cy, r, a0, a1, full, *_ in geo.arcs:
        if kind not in ("Part",): continue
        rm = r * scale
        if rm < 300: continue
        for gph in groups:
            if abs(gph["r"] - rm) < 0.6 and abs(gph["cx"] - cx * scale) < 60 and abs(gph["cy"] - cy * scale) < 60:
                gph["n"] += 1; gph["cxs"].append(cx * scale); gph["cys"].append(cy * scale); break
        else:
            groups.append({"r": rm, "cx": cx * scale, "cy": cy * scale, "n": 1, "cxs": [cx * scale], "cys": [cy * scale]})
    for gph in groups:
        gph["cx"] = sum(gph["cxs"]) / len(gph["cxs"]); gph["cy"] = sum(gph["cys"]) / len(gph["cys"])
    return sorted(groups, key=lambda g: g["r"])

def true_r(geo, s, r_nom, center):
    """Bán kính thật tính từ TÂM ỐNG (center theo đơn vị bản vẽ), đo tại 4 hướng 0/90/180/270° như QC dim trên CAD.

    Tekla xuất cung landing bar với tâm lệch 0,2–17 mm nên bán kính ghi trong cung không dùng được, và mút cung xa tâm hơn giữa cung.
    Hướng nào không có cung cắt qua thì bỏ; không hướng nào có thì lấy trung vị các mút cung."""
    end, ray = [], {}
    for a in geo.arcs:
        if a[0] != "Part" or abs(a[3] * s - r_nom) > 0.6: continue
        dx, dy = a[1] - center[0], a[2] - center[1]
        for t in (a[4], a[5]):
            t = math.radians(t); end.append(math.hypot(dx + a[3] * math.cos(t), dy + a[3] * math.sin(t)) * s)
        for h, (ux, uy) in enumerate(((1, 0), (0, 1), (-1, 0), (0, -1))):
            b = ux * dx + uy * dy; q = b * b - (dx * dx + dy * dy - a[3] ** 2)
            if q < 0: continue
            r = b + math.sqrt(q); an = math.degrees(math.atan2(r * uy - dy, r * ux - dx))
            if a[6] or (an - a[4]) % 360 <= (a[5] - a[4]) % 360 + 1e-6: ray.setdefault(h, []).append(r * s)
    if ray and len(ray) < 4:      # một vòng gồm nhiều cung có tâm và bán kính lệch nhau chút ít: hướng nào thiếu thì lấy cung cùng vòng (lệch ≤ 3 mm)
        for a in geo.arcs:
            if a[0] != "Part" or not 0.6 < abs(a[3] * s - r_nom) <= 3: continue
            dx, dy = a[1] - center[0], a[2] - center[1]
            for h, (ux, uy) in enumerate(((1, 0), (0, 1), (-1, 0), (0, -1))):
                b = ux * dx + uy * dy; q = b * b - (dx * dx + dy * dy - a[3] ** 2)
                if h in ray and not isinstance(ray[h], tuple) or q < 0: continue
                r = b + math.sqrt(q); an = math.degrees(math.atan2(r * uy - dy, r * ux - dx))
                if a[6] or (an - a[4]) % 360 <= (a[5] - a[4]) % 360 + 1e-6: ray[h] = (min([r * s, *ray.get(h, ())]),)
        ray = {h: list(v) for h, v in ray.items()}
    # ghép 2 hướng đối diện = dim đường kính, sai số tâm tự triệt tiêu; cung nhỏ nhất ở mỗi hướng là mép đo được
    dia = [(min(ray[h]) + min(ray[h + 2])) / 2 for h in (0, 1) if h in ray and h + 2 in ray]
    if dia: return sum(dia) / len(dia)
    if not end: return r_nom
    end.sort(); return end[len(end) // 2]

def analyze_ring_view(geo: Geo, scale: float, thk_hint: float = None, od_hint: float = None, od_ghi=()) -> dict:
    """Nhận diện vỏ (cặp bán kính cách 5–40 mm) và landing bar (vòng VẮT QUA vỏ: mép trong nhỏ hơn mép trong vỏ, mép ngoài lớn hơn OD).

    Mép trong landing bar chỉ cách mép trong vỏ khoảng 6–12 mm nên dễ bị nhầm là vỏ: bán kính nào có vòng ngoài đi kèm thì là landing bar, không phải vỏ."""
    allg = ring_radii(geo, scale); gs = [g for g in allg if g["n"] >= 2]
    pairs = [(gs[j]["r"] - gs[i]["r"], gs[i], gs[j]) for i in range(len(gs)) for j in range(i + 1, len(gs))]
    dc = lambda p: math.hypot(p[1]["cx"] - p[2]["cx"], p[1]["cy"] - p[2]["cy"])
    same_c = lambda p: abs(p[1]["cx"] - p[2]["cx"]) < 3 and abs(p[1]["cy"] - p[2]["cy"]) < 3
    shell = [p for p in pairs if 5 <= p[0] <= 40 and same_c(p) and p[1]["n"] >= 3 and p[2]["n"] >= 3]
    if od_ghi and not od_hint and not any(abs(2 * p[2]["r"] - v) <= 1.5 for p in shell for v in od_ghi):      # vỏ bị lỗ nhánh cắt còn ít cung: nhận cặp ít cung hơn nếu OD trùng số ghi
        shell = [p for p in pairs if 5 <= p[0] <= 40 and same_c(p) and any(abs(2 * p[2]["r"] - v) <= 1.5 for v in od_ghi) and (not thk_hint or abs(p[0] - thk_hint) <= 1)] or shell
    if not shell: raise ValueError("Không nhận ra vỏ (cặp bán kính cách 5–40 mm)")
    if od_hint:
        cand = [p for p in shell if abs(2 * p[2]["r"] - od_hint) <= 2.0]
        if cand: shell = cand
    # vỏ = cặp có bề dày ≈ PKL (PLxx) nếu biết, không thì cặp dày nhất có nhiều cung
    if thk_hint:
        cand = [p for p in shell if abs(p[0] - thk_hint) <= 1.0]
        if cand: shell = cand
    else:   # không biết bề dày: loại cặp có mép trong là mép landing bar (có vòng ngoài cách 150–400 mm, vượt ra ngoài OD)
        def outer(q): return any(150 <= o["r"] - q["r"] <= 400 and o["r"] > (od_hint / 2 if od_hint else q["r"] + 45) + 50 for o in gs)
        def is_lb(p): return outer(p[1]) and not any(5 <= p[1]["r"] - q["r"] <= 25 and outer(q) and q["n"] >= 3 for q in gs)   # vòng nhỏ nhất có vòng ngoài đi kèm = mép trong landing bar
        cand = [p for p in shell if not is_lb(p)]
        if cand: shell = cand
    if od_ghi and not od_hint:      # bản vẽ có ghi dim OD: vỏ là cặp có đường kính ngoài trùng số ghi (loại tấm ốp ngoài, cung của lỗ người chui)
        cand = [p for p in shell if any(abs(2 * p[2]["r"] - v) <= 1.5 for v in od_ghi)]
        if cand: shell = cand
    # vỏ là tấm nằm TRONG CÙNG; tấm ốp/gia cường cùng bề dày nằm ngoài
    if thk_hint and all(abs(p[0] - thk_hint) <= 1.0 for p in shell):
        shell.sort(key=lambda p: p[1]["r"])
    else:
        shell.sort(key=lambda p: (-(p[1]["n"] + p[2]["n"]), -p[0]))
    sh = shell[0]; ri, ro = sh[1]["r"], sh[2]["r"]
    res = {"center": ((sh[1]["cx"] + sh[2]["cx"]) / 2, (sh[1]["cy"] + sh[2]["cy"]) / 2), "shell_in": ri, "shell_out": ro, "thk": sh[0]}
    c_ = (res["center"][0] / scale, res["center"][1] / scale)
    def straddle(src, tol):   # vòng vắt qua vỏ; Tekla xuất cung landing bar với tâm lệch tới 17 mm nên nới dung sai tâm
        return [(b["r"] - a["r"], a, b) for a in src for b in src if 150 <= b["r"] - a["r"] <= 400 and ri - 60 <= a["r"] <= ri - 1.5 and b["r"] >= ro + 50 and dc((0, a, b)) <= tol]
    lb = straddle(gs, 3) or straddle(gs, 30) or straddle(allg, 30)
    if not lb:   # landing bar không vắt qua vỏ (đai ngoài…): cách cũ
        lb = [p for p in pairs if 150 <= p[0] <= 400 and same_c(p)]
        own = [p for p in lb if all(abs(q["r"] - sh[k_]["r"]) > 0.6 for q in (p[1], p[2]) for k_ in (1, 2))]   # ưu tiên cặp không dùng bán kính của vỏ
        if own: lb = own
    if lb:
        lb.sort(key=lambda p: -(p[1]["n"] + p[2]["n"]))
        res["lb_in"], res["lb_out"] = lb[0][1]["r"], lb[0][2]["r"]
        for k_ in ("lb_in", "lb_out"):   # luôn lấy theo tâm ống (người dùng đồng ý 29/12)
            rt = true_r(geo, scale, res[k_], c_)
            if abs(rt - res[k_]) <= 20: res[k_] = rt
        top = lb[0][1]["n"] + lb[0][2]["n"]      # còn vòng khác cũng vắt qua vỏ, số cung gần bằng mà ID khác ≥ 1 mm → chưa chắc chọn đúng
        alt = {round(2 * true_r(geo, scale, p[1]["r"], c_), 1) for p in lb[1:] if p[1]["n"] + p[2]["n"] >= 0.6 * top and abs(p[1]["r"] - lb[0][1]["r"]) >= 1}
        res["lb_alt"] = sorted(v for v in alt if abs(v - 2 * res["lb_in"]) >= 1)
    return res

# ----------------------------------------------------------------------------- GA
def cut_marks(doc, inserts) -> list:
    """vết cắt trên một hình Tekla: [(tên, (xa, ya), (xb, yb), (ux, uy))] – hai đầu vết cắt và hướng nhìn, đọc từ block SectionMark"""
    out = []
    for e in inserts:
        if not e.dxf.name.startswith("SectionMark"): continue
        g = walk_view(doc, [e]); T = [t for t in g.texts if re.fullmatch(r"[A-Z0-9]{1,4}", t[4].strip().upper())]
        if len(T) == 1:      # ký hiệu cắt chỉ vẽ một đầu: hai cạnh vuông góc, cạnh có mũi tên là hướng nhìn
            D_ = Counter((round(x_, 2), round(y_, 2)) for q in g.segs for x_, y_ in ((q[1], q[2]), (q[3], q[4]))); dau = [p for p, n in D_.items() if n >= 3]
            if len(dau) != 1: continue
            dai = [((round(q[1], 2), round(q[2], 2)), (round(q[3], 2), round(q[4], 2))) for q in g.segs if math.hypot(q[3] - q[1], q[4] - q[2]) > 2]
            mt = [q if q[1] == dau[0] else q[::-1] for q in dai if dau[0] in q]
            if len(mt) != 1: continue
            goc_, L_ = mt[0][0], math.dist(*mt[0]); canh = [q if q[0] == goc_ else q[::-1] for q in dai if goc_ in q and dau[0] not in q]
            u_ = ((dau[0][0] - goc_[0]) / L_, (dau[0][1] - goc_[1]) / L_)
            if len(canh) != 1 or abs((canh[0][1][0] - goc_[0]) * u_[0] + (canh[0][1][1] - goc_[1]) * u_[1]) > 0.05: continue
            out.append((T[0][4].strip(), goc_, canh[0][1], tuple(float(round(v)) for v in u_))); continue
        if len(T) < 2 or T[0][4].strip() != T[-1][4].strip(): continue
        a, b = T[0], T[-1]; ngang = abs(a[1] - b[1]) > abs(a[2] - b[2])          # vết cắt nằm ngang hay đứng trên hình
        P = [((q[1], q[2]), (q[3], q[4])) if ngang else ((q[2], q[1]), (q[4], q[3])) for q in g.segs]
        H_ = [q for q in P if abs(q[0][1] - q[1][1]) < 1e-3 and abs(q[0][0] - q[1][0]) > 0.5]; V_ = [q for q in P if abs(q[0][0] - q[1][0]) < 1e-3 and abs(q[0][1] - q[1][1]) > 0.5]
        if not H_ or not V_: continue
        y = max({round(q[0][1], 3) for q in H_}, key=lambda v: sum(abs(q[0][0] - q[1][0]) for q in H_ if abs(q[0][1] - v) < 2e-3)); xs = [p[0] for q in H_ for p in q if abs(q[0][1] - y) < 2e-3]
        far = max((p[1] for q in V_ for p in q), key=lambda v: abs(v - y)); u = 1 if far > y else -1
        A, B_ = (min(xs), y), (max(xs), y)
        out.append((a[4].strip(), A if ngang else (y, A[0]), B_ if ngang else (y, B_[0]), (0, u) if ngang else (u, 0)))
    return out

def _ga_nhan(doc, ins) -> int:
    """số nhãn vành (TEDxxxx~TEDyyyy) của một hình"""
    return sum(1 for e in ins if e.dxf.name.startswith("Text") for x in doc.blocks[e.dxf.name] if x.dxftype() == "TEXT" and "~" in x.dxf.text)

def analyze_ga(doc, view_id=None):
    """hình GA có nhiều nhãn vành nhất; các hình khác cũng có nhãn (GA vẽ tuyến ống thành nhiều hình) nằm trong 'more'"""
    views = group_views(doc); more = []
    if view_id is None:
        dem = sorted(((_ga_nhan(doc, ins), vid) for vid, ins in views.items()), key=lambda q: -q[0])
        view_id = dem[0][1] if dem and dem[0][0] else None
        more = [vid for n, vid in dem[1:] if n >= 2]
    ga = _ga_view(doc, views[view_id], view_id); ga["more"] = [_ga_view(doc, views[v], v) for v in more]; return ga

def ga_chon(ga: dict, items) -> dict:
    """chọn hình GA có nhãn của nhiều mã vành trong section nhất; bằng nhau thì giữ hình chính"""
    if not isinstance(ga, dict) or not ga.get("more"): return ga
    nums = {int(re.sub(r"\D", "", norm_code(str(i["code"])))) for i in items if re.search(r"TED\d", str(i["code"]).upper())}
    phu = lambda g: len({n for _, a, b, *_r in g["labels"] for n in range(a, b + 1) if n in nums}); t = max([ga, *ga["more"]], key=phu)      # max giữ phần tử đầu khi bằng nhau
    if t is not ga: note("2 GA", f"dùng hình GA khác (view {t['view_id']}): có nhãn của {phu(t)}/{len(nums)} mã vành, hình chính chỉ có {phu(ga)}")
    return t

def ga_mat_cat(doc):
    """các MẶT CẮT vẽ chung trên tờ GA → bản vẽ nhỏ riêng (để dùng như một tờ SECTIONS); None nếu không có"""
    from ezdxf.addons.importer import Importer
    es = []
    for vid, ins in group_views(doc).items():
        if view_title(doc, ins)[0] != "SECTION" or _ga_nhan(doc, ins) or not any(re.search(r"TED\d", str(k).upper()) for k in view_marks(doc, ins)): continue
        es += ins
    if not es: return None
    d = ezdxf.new(doc.dxfversion, setup=False); im = Importer(doc, d); im.import_entities(es); im.finalize(); return d

def _ty_le_dim(doc, ins):
    """tỷ lệ hình suy từ các dim của chính nó (số ghi / độ dài đường dim); cần ≥ 3 dim cùng cho một tỷ lệ tròn"""
    c = Counter()
    for e in ins:
        if not e.dxf.name.startswith("StraightDimension"): continue
        g = walk_view(doc, [e]); T = [t[4].strip().strip("[]") for t in g.texts if re.fullmatch(r"\[\d+(\.\d+)?\]", t[4].strip())]; L = max((math.hypot(q[3] - q[1], q[4] - q[2]) for q in g.segs), default=0)
        if len(T) == 1 and L > 1:
            k = float(T[0]) / L
            if abs(k - round(k / 5) * 5) < 0.02 * k / 5 and round(k / 5): c[round(k / 5) * 5] += 1
    return c.most_common(1)[0][0] if c and c.most_common(1)[0][1] >= 3 else None

def _ga_view(doc, ins, view_id):
    labels = []   # (pre, a, b, y, x)
    tips = {}     # (pre, a, b) -> (x, y) đầu mũi tên dẫn của nhãn = điểm nằm trên chính tấm được ghi nhãn
    for e in ins:
        if e.dxf.name.startswith("Text"):
            ends = Counter()
            for x in doc.blocks[e.dxf.name]:
                if x.dxftype() == "LINE":
                    ends[(round(x.dxf.start.x, 3), round(x.dxf.start.y, 3))] += 1; ends[(round(x.dxf.end.x, 3), round(x.dxf.end.y, 3))] += 1
            tip = next((pt for pt, n in ends.most_common(1) if n >= 3), None)
            for x in doc.blocks[e.dxf.name]:
                if x.dxftype() == "TEXT":
                    m = re.fullmatch(r"\s*0*([A-Z]{2,4})(\d+)\s*(?:~\s*0*(?:[A-Z]{2,4})?(\d+))?\s*", x.dxf.text.upper())
                    if m and ("~" in x.dxf.text or m.group(1) == "TED"):
                        a = int(m.group(2)); b = int(m.group(3)) if m.group(3) else a
                        if b < a or b - a > 60:               # nhãn gõ nhầm (vd TED1242~TED12444): thử bỏ chữ số thừa ở cuối
                            b2 = int(str(b)[:len(str(a))])
                            if a <= b2 <= a + 60: b = b2
                            else: continue
                        labels.append((m.group(1), a, b, x.dxf.insert.y, x.dxf.insert.x))
                        if tip: tips[(m.group(1), a, b)] = tip
    geo = walk_view(doc, ins, kinds=("Part", "EdgeChamfer", "Connection", "Line"))
    try: sc = view_title(doc, ins)[2]
    except Exception: sc = None
    sc = sc or _ty_le_dim(doc, ins)
    return {"view_id": view_id, "labels": labels, "geo": geo, "scale": sc, "tips": tips, "cuts": cut_marks(doc, ins)}

def ga_cached(path: str, cache_dir: str = None, log=print) -> dict:
    """Phân tích GA 1 lần cho dự án, lưu cache (pickle) theo đường dẫn + ngày sửa file → lần sau mở trong vài giây."""
    import pickle, hashlib
    cache_dir = cache_dir or os.path.join(os.path.expanduser("~"), ".sketchqc", "cache")
    os.makedirs(cache_dir, exist_ok=True)
    key = hashlib.md5(f"{os.path.abspath(path)}|{os.path.getmtime(path)}|{os.path.getsize(path)}|v8".encode()).hexdigest()
    f = os.path.join(cache_dir, key + ".ga.pkl"); fc = os.path.join(cache_dir, key + ".cat.dxf")
    khoa = ("view_id", "labels", "scale", "tips", "cuts")
    def ra(d):
        g = Geo(); g.segs, g.arcs, g.texts = d["segs"], d["arcs"], d["texts"]; return {**{k: d.get(k) for k in khoa}, "geo": g}
    def vao(g): return {**{k: g.get(k) for k in khoa}, "segs": g["geo"].segs, "arcs": g["geo"].arcs, "texts": g["geo"].texts}
    if os.path.exists(f):
        try:
            d = pickle.load(open(f, "rb")); ga = ra(d); ga["more"] = [ra(x) for x in d["more"]]; ga["cat"] = fc if os.path.exists(fc) else None
            log(f"GA: dùng bản ghi nhớ ({os.path.basename(path)})"); return ga
        except Exception: pass
    t = time.time(); log(f"GA: đọc lần đầu {os.path.basename(path)} (lần sau sẽ nhanh)…")
    doc = read_any(path, log); ga = analyze_ga(doc); c = ga_mat_cat(doc)
    if c is not None: c.saveas(fc)
    ga["cat"] = fc if c is not None else None
    pickle.dump({**vao(ga), "more": [vao(x) for x in ga["more"]]}, open(f, "wb"))
    log(f"GA: xong ({time.time()-t:.0f}s), {1 + len(ga['more'])} hình có nhãn vành" + (", có mặt cắt vẽ chung trên GA" if c is not None else "") + ", đã ghi nhớ"); return ga

_CAT = {}
def them_mat_cat_ga(items, sec_docs, ga):
    """section có mã vành không thấy trên các tờ SECTIONS mà tờ GA có mặt cắt riêng → dùng thêm các mặt cắt đó"""
    D = list(sec_docs) if isinstance(sec_docs, (list, tuple)) else [sec_docs]; p = ga.get("cat") if isinstance(ga, dict) else None
    if not p: return D
    ma = {norm_code(str(i["code"])) for i in items if re.search(r"TED\d", str(i["code"]).upper())}
    co = {norm_code(k) for d in D for ins in group_views(d).values() for k in view_marks(d, ins)}
    if ma <= co: return D
    if p not in _CAT: _CAT[p] = ezdxf.readfile(p)
    c = _CAT[p]; them = {norm_code(k) for ins in group_views(c).values() for k in view_marks(c, ins)} & (ma - co)
    if them: note("3 mặt cắt", f"lấy thêm mặt cắt vẽ chung trên tờ GA (có mã {', '.join(sorted(them))})")
    return D + [c] if them else D

def ga_band(ga: dict, y: float, OD_mm: float = None, min_len: float = 0.5, x_hint: float = None, gan: float = None):
    """Cặp đường đứng (Part) đi qua cao độ y có khoảng cách ≈ OD/tỷ lệ → (xl, xr, scale). Không có OD: lấy min/max."""
    xs = sorted({round(x1, 4) for kind, x1, y1, x2, y2, col, *_ in ga["geo"].segs
                 if kind == "Part" and abs(x1 - x2) <= 2e-3 and min(y1, y2) <= y <= max(y1, y2) and abs(y2 - y1) >= min_len})
    if not xs: return None
    if OD_mm is None: return (xs[0], xs[-1], None)
    best = None
    for sc in ((ga["scale"],) if ga.get("scale") else (250, 200, 160, 150, 125, 100, 80, 75, 60, 50, 40, 25, 20, 10)):   # ưu tiên tỷ lệ ghi trên hình GA
        w = OD_mm / sc
        for i in range(len(xs)):
            for j in range(i + 1, len(xs)):
                err = abs((xs[j] - xs[i]) - w)
                if x_hint is not None and not (xs[i] - 0.3 <= x_hint <= xs[j] + 0.3): continue   # cặp mép vỏ phải chứa đầu mũi tên của nhãn
                xa = round(abs((xs[i] + xs[j]) / 2 - gan), 1) if gan is not None else 0      # hai ống cùng OD đứng cạnh nhau: lấy ống nhãn chỉ vào, không lấy ống gặp trước
                if err < w * 0.01 and (best is None or (round(err * sc / 3), xa, err) < best[4]): best = (err, xs[i], xs[j], sc, (round(err * sc / 3), xa, err))
        if best: break
    return (best[1], best[2], best[3]) if best else (xs[0], xs[-1], None)

def ga_levels(ga: dict, scale: float):
    """Cụm y của các đường ngang dài (mép tấm/landing bar) → list (y, [(xmin,xmax)])"""
    hz = defaultdict(list)
    for kind, x1, y1, x2, y2, col, *_ in ga["geo"].segs:
        if kind != "Part": continue
        if abs(y1 - y2) < 2e-3 and abs(x1 - x2) * scale > 2000:
            hz[round(y1, 3)].append((round(min(x1, x2), 3), round(max(x1, x2), 3)))
    return sorted(hz.items())

# ----------------------------------------------------------------------------- mô hình section
@dataclass
class Ring:
    codes: list
    view_id: str = ""
    view_num: str = ""
    label_y: float = 0.0
    y_bot: float = 0.0   # mm, đáy landing bar
    y_top: float = 0.0   # mm, đỉnh tấm
    parts: object = None
    apps: list = field(default_factory=list)
    geo: object = None
    r: dict = field(default_factory=dict)

@dataclass
class SectionModel:
    name: str
    rings: list
    others: list
    H: float = 0.0
    OD_top: float = 0.0
    ID_bot_lb: float = 0.0
    OD_bot: float = 0.0
    diag: float = 0.0
    complex: bool = False
    warnings: list = field(default_factory=list)
    scale_sec: float = 50
    scale_ga: float = 250
    cx_ga: float = 0.0
    band_x: tuple = (0, 0)

_VIEW_MEMO = {}

def ga_rot(ga: dict, k: int) -> dict:
    """GA vẽ ống NẰM NGANG → xoay 90° để trục ống thành phương đứng. k=1: (x,y)→(-y,x); k=2: (x,y)→(y,-x). Ghi nhớ trong ga."""
    key = f"_rot{k}"
    if key in ga: return ga[key]
    f = (lambda x, y: (-y, x)) if k == 1 else (lambda x, y: (y, -x)); da = 90 if k == 1 else -90
    g0 = ga["geo"]; g = Geo()
    g.segs = [(kd,) + f(x1, y1) + f(x2, y2) + (c, top) for kd, x1, y1, x2, y2, c, top in g0.segs]
    g.arcs = [(kd,) + f(cx, cy) + (r, (a0 + da) % 360, (a1 + da) % 360, full, top) for kd, cx, cy, r, a0, a1, full, top in g0.arcs]
    g.texts = [(kd,) + f(x, y) + (h, t, rot, top) for kd, x, y, h, t, rot, top in g0.texts]
    labels = [(pre, a, b, f(x, y)[1], f(x, y)[0]) for pre, a, b, y, x in ga["labels"]]
    ga[key] = {"view_id": ga["view_id"], "labels": labels, "geo": g, "rotated": k, "scale": ga.get("scale"), "cuts": [(n, f(*a), f(*b), f(*u)) for n, a, b, u in ga.get("cuts", [])],
               "tips": {kk: f(*pt) for kk, pt in ga.get("tips", {}).items()}}
    return ga[key]

def ga_xoay(ga: dict, deg: float) -> dict:
    """xoay hình GA một góc bất kỳ (độ, ngược chiều kim đồng hồ) quanh gốc; nét gần thẳng đứng/nằm ngang được nắn về đúng phương"""
    key = f"_xoay{deg:.3f}"
    if key in ga: return ga[key]
    c, s_ = math.cos(math.radians(deg)), math.sin(math.radians(deg)); f = lambda x, y: (x * c - y * s_, x * s_ + y * c); g0 = ga["geo"]; g = Geo()
    for kd, x1, y1, x2, y2, col, top in g0.segs:
        a, b = f(x1, y1), f(x2, y2); L = math.dist(a, b)
        if L > 0.05 and abs(a[0] - b[0]) < 0.0004 * L + 1e-3: m_ = (a[0] + b[0]) / 2; a, b = (m_, a[1]), (m_, b[1])
        elif L > 0.05 and abs(a[1] - b[1]) < 0.0004 * L + 1e-3: m_ = (a[1] + b[1]) / 2; a, b = (a[0], m_), (b[0], m_)
        g.segs.append((kd, *a, *b, col, top))
    g.arcs = [(kd, *f(cx, cy), r, (a0 + deg) % 360, (a1 + deg) % 360, full, top) for kd, cx, cy, r, a0, a1, full, top in g0.arcs]
    g.texts = [(kd, *f(x, y), h, t, rot, top) for kd, x, y, h, t, rot, top in g0.texts]
    ga[key] = {"view_id": ga["view_id"], "labels": [(p, a, b, f(x, y)[1], f(x, y)[0]) for p, a, b, y, x in ga["labels"]], "geo": g, "rotated": deg, "scale": ga.get("scale"), "cuts": [], "tips": {k: f(*q) for k, q in ga.get("tips", {}).items()}}
    return ga[key]

def build_model(sec_key: str, pkl: dict, sec_doc, ga_doc, log=print, huong=None) -> SectionModel:
    """Tự nhận GA vẽ ống đứng hay nằm ngang (theo cách các nhãn vành trải ra) rồi dựng mô hình."""
    ga = ga_doc if isinstance(ga_doc, dict) else analyze_ga(ga_doc)
    nums = {int(re.sub(r"\D", "", norm_code(i["code"]))) for i in pkl[sec_key] if re.search(r"TED\d", str(i["code"]).upper())}
    labs = [l for l in ga["labels"] if set(range(l[1], l[2] + 1)) & nums]
    horiz = False
    if len(labs) >= 2:
        horiz = (max(l[4] for l in labs) - min(l[4] for l in labs)) > 3 * (max(l[3] for l in labs) - min(l[3] for l in labs))
    elif len(labs) == 1 and len(ga["labels"]) >= 4:
        al = ga["labels"]; horiz = (max(l[4] for l in al) - min(l[4] for l in al)) > 3 * (max(l[3] for l in al) - min(l[3] for l in al))
    if not horiz and not huong: return _build_model(sec_key, pkl, sec_doc, ga, log)
    # Ống nằm ngang: nhãn vành không chắc nằm đúng trong vành → thử các trạm đo quanh nhãn (giữa 2 đường vòng liên tiếp),
    # nhận trạm đầu tiên cho chiều dài section khớp tổng chiều cao tấm trong PKL/checklist.
    shells = [i for i in pkl[sec_key] if re.search(r"TED\d", str(i["code"]).upper())]
    last = None; quiet = lambda *a_: None
    # Cách 1 (0.14): đầu mũi tên dẫn của nhãn nằm trên chính vành được ghi nhãn → biết đúng hình chiếu và đúng vị trí, không phải dò
    if not huong:      # landing bar mỗi section nằm ở đầu có số vành nhỏ → thử trước hướng làm số vành tăng dần từ đáy lên
        from .suyluan import chieu_tang
        thu_tu = [1 if h_ == 90 else 2 for h_ in chieu_tang(ga, pkl[sec_key], [90, 270])]
    for k in huong or thu_tu:
        gr = ga_xoay(ga, k) if huong else ga_rot(ga, k); tp = gr.get("tips") or {}
        tl = [(pre, a_, b_, tp[(pre, a_, b_)][1], tp[(pre, a_, b_)][0]) for pre, a_, b_, y, x in gr["labels"] if (pre, a_, b_) in tp]
        mine = [l for l in tl if set(range(l[1], l[2] + 1)) & nums]
        if not mine: continue
        # nhãn có mũi tên lệch hẳn khỏi trục thân ống (> 1500 mm) = tấm của NHÁNH (riser), không phải vành thân ống
        xs_ = sorted(l[4] for l in mine); med = xs_[len(xs_) // 2]; sc_ = gr.get("scale") or 100
        from . import rules as _r
        def _sp(l): return _r.special(RULES or _r.DEFAULT, f"{l[0]}{l[1]}")
        branch = [l for l in mine if _sp(l) in ("nhanh", "nhánh", "bo", "bỏ") or (abs(l[4] - med) * sc_ > rule("nhanh_lech_truc_mm") and _sp(l) not in ("vanh", "vành"))]
        BRANCH[:] = [f"{l[0]}{l[1]}~{l[2]}" for l in branch]
        for l in mine:
            note("2 GA", f"nhãn {l[0]}{l[1]}~{l[2]}: mũi tên chỉ tại trục {l[3] * sc_:.0f}, lệch ngang {abs(l[4] - med) * sc_:.0f} mm → " + ("TẤM NHÁNH (không phải vành)" + (" theo quy tắc riêng" if _sp(l) else "") if l in branch else "vành thân ống"))
        tl = [l for l in tl if l not in branch]
        gv = dict(gr); gv["labels"] = tl; gv["by_tip"] = True; gv["giathuyet"] = bool(huong); gv.pop("boxes", None)
        try:
            m = _build_model(sec_key, pkl, sec_doc, gv, quiet)
        except (ValueError, TypeError) as ex:
            last = ex; continue
        exp = getattr(m, "H_exp", None)
        lo_, hi_ = rule("cao_so_voi_pkl_mm")
        if exp and not (lo_ <= m.H - exp <= hi_):
            note("5 đo", f"chiều cao đo trên GA {m.H:.0f} lệch tổng cao tấm PKL {exp} quá khoảng cho phép [{lo_}, {hi_}] → loại cách đặt này"); last = ValueError(f"chiều dài đo {m.H:.0f} không khớp PKL {exp}"); continue
        m.warnings.append(f"GA vẽ ống {f'nghiêng, hình chiếu đứng đã xoay {k:.1f}°' if huong else 'nằm ngang: hình chiếu đứng trong sketch đã xoay 90°'} (trục ống thành phương đứng); BOTTOM = đầu có landing bar")
        note("3 mặt cắt", "; ".join(f"vành {r.codes[0]}~{r.codes[-1][-4:]} → mặt cắt {r.view_num}" for r in m.rings) + f"; BOTTOM = mặt cắt {m.rings[0].view_num}, TOP = mặt cắt {m.rings[-1].view_num}")
        note("5 đo", f"cao {m.H:.1f} (tổng tấm PKL {exp}), OD đỉnh {m.OD_top:.1f}, ID landing bar đáy {m.ID_bot_lb:.1f}")
        m.branch = [f"{l[0]}{l[1]}~{l[2]}" for l in branch]
        if branch: m.warnings.append("CẦN SOÁT – section có NHÁNH riser: tấm " + ", ".join(m.branch) + " thuộc nhánh, CHƯA được đo trong sketch này (sketch mới đo thân ống A1–A18)")
        return m
    if huong: raise last or ValueError("không có nhãn vành kèm mũi tên trên hình GA")
    for k in (1, 2):
        gr = ga_rot(ga, k)
        ys = [l[3] for l in gr["labels"] if set(range(l[1], l[2] + 1)) & nums]
        y_lo, y_hi = min(ys) - 14, max(ys) + 14
        lev = sorted({round(y1, 3) for kd, x1, y1, x2, y2, c_, *_ in gr["geo"].segs
                      if kd in ("Part", "EdgeChamfer") and abs(y1 - y2) < 2e-3 and abs(x2 - x1) > 12 and y_lo <= y1 <= y_hi})
        base = min(ys)
        stations = sorted({round((a_ + b_) / 2, 3) for a_, b_ in zip(lev, lev[1:]) if b_ - a_ > 0.4} | {round(base, 3)}, key=lambda y: abs(y - base))
        for st in stations[:40]:
            dy = st - base
            gv = dict(gr); gv["labels"] = [(pre, a_, b_, y + dy, x) for pre, a_, b_, y, x in gr["labels"]]
            gv.pop("boxes", None)
            if "boxes" in gr: gv["boxes"] = gr["boxes"]
            try:
                m = _build_model(sec_key, pkl, sec_doc, gv, quiet)
            except (ValueError, TypeError) as ex:
                last = ex; continue
            if "boxes" in gv: gr["boxes"] = gv["boxes"]
            exp = getattr(m, "H_exp", None)
            if exp and not (-5 <= m.H - exp <= 60): last = ValueError(f"chiều dài đo {m.H:.0f} không khớp PKL {exp}"); continue
            m.warnings.append("GA vẽ ống nằm ngang: hình chiếu đứng trong sketch đã xoay 90° (trục ống thành phương đứng); BOTTOM = đầu có landing bar")
            if not exp: m.warnings.append("Checklist không có chiều cao tấm → chiều dài section lấy theo đường vòng trên GA, QC đối chiếu")
            return m
    raise ValueError(f"ống nằm ngang trên GA, chưa dựng được: {last}")

def _build_model(sec_key: str, pkl: dict, sec_doc, ga_doc, log=print) -> SectionModel:
    """sec_doc: 1 document ezdxf hoặc list nhiều tờ SECTIONS"""
    sec_docs = sec_doc if isinstance(sec_doc, (list, tuple)) else [sec_doc]
    items = pkl[sec_key]
    shells = [i for i in items if i["prefix"].upper() == "TED" or i["code"].upper().startswith("TED")]
    skip = [i for i in items if any(i["code"].upper().startswith(p) for p in SKIP_PREFIX)]
    others = [i for i in items if i not in shells and i not in skip]
    codes = sorted({norm_code(i["code"]) for i in shells})
    codes_all = {norm_code(i["code"]) for i in items}
    if not codes: raise ValueError(f"{sec_key}: PKL không có mã TED")
    # ---- GA: nhãn vành
    ga = ga_doc if isinstance(ga_doc, dict) else analyze_ga(ga_doc)
    nums = {int(re.sub(r"\D", "", c)) for c in codes}
    ring_lbl = []
    for pre, a, b, y, x in ga["labels"]:
        rng = set(range(a, b + 1))
        if rng & nums:
            ring_lbl.append((y, pre, a, b, x))
    ring_lbl.sort()
    if not ring_lbl: raise ValueError(f"{sec_key}: không thấy nhãn TED trong GA")
    # ---- SECTIONS: view theo mark
    sviews = {}; vdoc = {}
    for d_ in sec_docs:
        for vid, ins in group_views(d_).items():
            sviews[vid] = ins; vdoc[vid] = d_
    code2view = {}
    vinfo = {}
    for vid, ins in sviews.items():
        t, num, sc = view_title(vdoc[vid], ins)
        marks = {norm_code(k): v for k, v in view_marks(vdoc[vid], ins).items()}
        vinfo[vid] = (t, num, sc, marks)
        for c in codes:
            if c in marks: code2view.setdefault(c, []).append(vid)
    rings = []
    for y, pre, a, b, lx in ring_lbl:
        rc = [c for c in codes if a <= int(re.sub(r"\D", "", c)) <= b]
        vids = Counter(v for c in rc for v in code2view.get(c, []))
        inferred = None
        if not vids:   # tờ Tekla quên ghi mark TED: suy ra mặt cắt nếu CHỈ CÓ 1 mặt cắt không mark TED nào, cùng ghi chú O.D. và chung mark khác (RSD…) với mặt cắt của vành khác trong section
            od_of = lambda v: {re.sub(r"\s+", "", k.upper()) for k in vinfo[v][3] if "O.D" in k.upper()}
            oth = lambda v: {k for k in vinfo[v][3] if re.fullmatch(r"\d{0,2}[A-Z]{2,4}\d{3,5}", k) and not k.startswith("TED") and not any(k.startswith(p) for p in SKIP_PREFIX)}
            sib = {v for c in codes for v in code2view.get(c, []) if od_of(v)}
            cand = [v for v in sviews if od_of(v) and not any(k.startswith("TED") for k in vinfo[v][3]) and any(od_of(v) == od_of(u) and oth(v) & oth(u) for u in sib)]
            if len(cand) != 1: raise ValueError(f"{sec_key}: vành {pre}{a}~{b} không tìm thấy mặt cắt có mark")
            u = next(u for u in sib if od_of(cand[0]) == od_of(u) and oth(cand[0]) & oth(u))
            inferred = f"mặt cắt {vinfo[cand[0]][1]} không ghi mark TED; suy ra vì cùng ghi chú O.D. và cùng mark {', '.join(sorted(oth(cand[0]) & oth(u)))} với mặt cắt {vinfo[u][1]}"
            vids = Counter(cand)
        vid = vids.most_common(1)[0][0]
        rings.append(Ring(codes=rc, view_id=vid, view_num=vinfo[vid][1] or vid, label_y=y)); rings[-1].label_x = lx; rings[-1].inferred = inferred
        if inferred: note("3 mặt cắt", f"vành {pre}{a}~{b}: {inferred}")
    scale_sec = next((vinfo[r.view_id][2] for r in rings if vinfo[r.view_id][2]), 50)
    # ---- hình học mặt cắt
    for r in rings:
        ins = sviews[r.view_id]; sec_doc = vdoc[r.view_id]
        marks = view_marks(sec_doc, ins)
        excl = {e.dxf.name for k, es in marks.items() for e in es
                if any(norm_code(k).startswith(p) for p in SKIP_PREFIX) or (re.fullmatch(r"[0X]*[A-Z]{2,4}\d{3,5}", k.upper()) and norm_code(k) not in codes_all)}
        # bỏ cả Part của TJS: part nào được mark TJS trỏ tới không biết → bỏ Part nhỏ (chiều dài < 300 mm) riêng biệt
        ck = (id(sec_doc), r.view_id, tuple(sorted(codes_all)))
        if ck in _VIEW_MEMO:
            r.other_marks, r.geo, r.parts, r.r = _VIEW_MEMO[ck]; continue
        r.geo = walk_view(sec_doc, ins, kinds=("Part", "Line", "Mark", "Text", "Symbol"), exclude_names=excl)
        thk = next((int(m.group(1)) for i in shells for m in [re.search(r"PL\s*(\d+)\s*[xX]", i["profile"] or "")] if m), None)
        r.other_marks = {e.dxf.name for k, es in marks.items() for e in es if norm_code(k) not in codes}
        r.parts = walk_view(sec_doc, ins, kinds=("Part",))
        thk_r, od_r = thk, None
        for k in marks:    # ghi chú trên mặt cắt, vd "O.D. Ø4965X14 THK"
            mm = re.search(r"(\d{3,5})\s*[xX]\s*(\d{1,2})\s*THK", k)
            if mm: od_r = float(mm.group(1)); thk_r = thk_r or float(mm.group(2))
        ghi_ = tekla_dim_values([sec_doc], {r.view_id})
        try: r.r = analyze_ring_view(r.parts, scale_sec, thk_r, od_r, ghi_); lai = thk_r and abs(r.r["thk"] - thk_r) > 1.5
        except ValueError: lai = True
        if lai:       # không thấy vỏ hoặc bề dày sai: vỏ có thể bị xuất thành đoạn thẳng ngắn (tấm có lỗ khoét)
            r.parts = cung_gay(r.parts, scale_sec); r.r = analyze_ring_view(r.parts, scale_sec, thk_r, od_r, ghi_); note("3 mặt cắt", f"mặt cắt {r.view_num}: vỏ vẽ bằng đoạn thẳng ngắn → khớp lại cung tròn qua các đỉnh")
        if od_r: r.r["od_note"] = od_r
        vo_ = [q[3] * scale_sec * 2 for q in r.parts.arcs if q[0] == "Part"]      # số ghi trên bản vẽ chỉ được nhận khi có cung vỏ đúng số đó trong 0,5 mm
        dg_ = min([v for v in [od_r, *ghi_] if v and 0.5 < abs(v - 2 * r.r["shell_out"]) <= 1.5 and any(abs(v - q) <= 0.5 for q in vo_)], key=lambda v: abs(v - 2 * r.r["shell_out"]), default=None)
        if dg_ and not any(abs(v - 2 * r.r["shell_out"]) <= 0.5 for v in ghi_): note("5 đo", f"mặt cắt {r.view_num}: cung vẽ cho OD {2 * r.r['shell_out']:.1f}, bản vẽ ghi {dg_:g} → hiện đúng số bản vẽ"); r.r["shell_out"] = dg_ / 2
        _VIEW_MEMO[ck] = (r.other_marks, r.geo, r.parts, r.r)
    # ---- tỷ lệ GA: so bề rộng vỏ trong GA với OD
    OD = 2 * rings[-1].r["shell_out"]
    lv = ga_levels(ga, 1.0)
    lbo = 2 * rings[0].r.get("lb_out", 0)
    if not ga.get("scale") and lbo:      # hình GA không ghi tỷ lệ, không có dim: tỷ lệ nào cho NHIỀU đường vòng rộng đúng OD landing bar nhất thì là tỷ lệ đó
        hang = defaultdict(list)
        for q in ga["geo"].segs:
            if q[0] in ("Part", "EdgeChamfer") and abs(q[2] - q[4]) < 2e-3: hang[round(q[2], 3)].append((min(q[1], q[3]), max(q[1], q[3])))
        rong = []
        for xs in hang.values():
            a0 = b0 = None
            for a_, b_ in sorted(xs):
                if b0 is not None and a_ <= b0 + 0.01: b0 = max(b0, b_)
                else:
                    if b0 is not None and b0 - a0 > 10: rong.append(b0 - a0)
                    a0, b0 = a_, b_
            if b0 is not None and b0 - a0 > 10: rong.append(b0 - a0)
        dem = Counter({k_: sum(1 for w in rong if abs(w * k_ - lbo) <= 2) for k_ in (250, 200, 160, 150, 125, 100, 80, 75, 60, 50, 40, 25, 20, 10)}).most_common(2)
        if dem[0][1] >= 4 and dem[0][1] >= 2 * dem[1][1]: ga["scale"] = dem[0][0]; note("2 GA", f"tỷ lệ hình GA suy ra 1:{dem[0][0]} ({dem[0][1]} đường vòng rộng đúng OD landing bar {lbo:.0f})")
    # tìm scale sao cho có cụm đường ngang dài ≈ OD/scale gần nhãn vành đầu
    gan_ = next((ga["tips"][(n_, a_, b_)][0] for n_, a_, b_, y_, x_ in ga.get("labels", []) if (y_, x_) == (rings[0].label_y, rings[0].label_x) and (n_, a_, b_) in (ga.get("tips") or {})), rings[0].label_x)
    band = ga_band(ga, rings[0].label_y, OD, x_hint=rings[0].label_x if ga.get("by_tip") else None, gan=gan_)
    if ga.get("giathuyet") and not (band and band[2]):      # chỗ nhãn bị lỗ nhánh cắt mất một mép vỏ: thử các cao độ khác trên thân
        for y_ in [q.label_y + d_ for q in rings for d_ in (0, -3, 3, -5, 5)]:
            band = ga_band(ga, y_, OD, x_hint=rings[0].label_x)
            if band and band[2]: break
    scale_ga = band[2] if band else None
    if scale_ga:   # chính xác hoá biên vỏ theo các tấm vỏ (block cao ≥ 1000) đi qua cao độ nhãn — cặp đường đứng có thể bắt nhầm gối/tấm ốp
        if "boxes" not in ga: ga["boxes"] = part_boxes(ga["geo"], 1.0, (0.0, 0.0))
        best = None
        for rg in rings:
            pl = sorted((b[0], b[2]) for b in ga["boxes"].values() if b[1] < rg.label_y < b[3] and (b[3] - b[1]) * scale_ga >= 1000 and (b[2] - b[0]) * scale_ga >= 1000
                        and abs((b[0] + b[2]) / 2 - (band[0] + band[1]) / 2) * scale_ga < OD)
            grp = []
            for a_, b_ in pl:
                if grp and a_ <= grp[-1][1] + 0.01: grp[-1][1] = max(grp[-1][1], b_)
                else: grp.append([a_, b_])
            for a_, b_ in grp:
                err = abs((b_ - a_) * scale_ga - OD)
                if err <= 3 and (best is None or err < best[0]): best = (err, a_, b_)
        if best: band = (best[1], best[2], scale_ga)
    if scale_ga is None: raise ValueError(f"không xác định được tỷ lệ/biên vỏ trên GA quanh nhãn vành (OD mặt cắt {OD:.0f})")
    if scale_ga is None:
        scale_ga = 250; log(f"! Không tự xác định được tỷ lệ GA (bề rộng {band}), dùng 1:250")
    levels = ga_levels(ga, scale_ga)
    # ---- cao độ theo cụm đường ngang: bề rộng hợp nhất ≈ OD landing bar → mức landing bar; ≈ OD vỏ → đỉnh tấm
    lb_OD = 2 * rings[0].r.get("lb_out", 0)
    def union_w(xs):
        iv = sorted(xs); out = []
        for a_, b_ in iv:
            if out and a_ <= out[-1][1] + 0.01: out[-1][1] = max(out[-1][1], b_)
            else: out.append([a_, b_])
        return max(b_ - a_ for a_, b_ in out) * scale_ga
    hz_all = defaultdict(list)
    for kind, x1, y1, x2, y2, col, *_ in ga["geo"].segs:
        if kind in ("Part", "EdgeChamfer") and abs(y1 - y2) < 2e-3 and band[0] - 0.5 - (lb_OD - OD) / scale_ga / 2 <= min(x1, x2) and max(x1, x2) <= band[1] + 0.5 + (lb_OD - OD) / scale_ga / 2:
            hz_all[round(y1, 3)].append((min(x1, x2), max(x1, x2)))
    lv = sorted((y, union_w(xs)) for y, xs in hz_all.items())
    is_lb = lambda w: lb_OD and abs(w - lb_OD) <= lb_OD * 0.01
    is_od = lambda w: abs(w - OD) <= OD * 0.01
    y1_lbl = rings[0].label_y; yN_lbl = rings[-1].label_y
    lb_below = [y for y, w in lv if y < y1_lbl and is_lb(w)]
    if not lb_below and ga.get("rotated"): lb_below = [y1_lbl]
    if not lb_below: raise ValueError("Không tìm thấy mức landing bar (bề rộng ≈ OD landing bar) dưới vành 1 trong GA")
    yb = lb_below[-1]
    for y in reversed(lb_below[:-1]):
        if (yb - y) * scale_ga <= 40: yb = y
        else: break
    # chiều cao kỳ vọng theo PKL: mỗi vành lấy chiều cao tấm lớn nhất (nhãn GA có thể đặt lệch nên không dựa vào vị trí nhãn vành cuối)
    prof = {norm_code(i["code"]): plate_height(i["profile"]) for i in shells}
    ring_h = [max([prof.get(c) or 0 for c in r.codes] or [0]) for r in rings]
    H_exp = sum(ring_h) if all(ring_h) else None
    yt = None
    khop_h = None
    if H_exp:      # CÔNG THỨC CHIỀU CAO: mỗi vành = landing bar + tấm → đỉnh vành cuối phải trùng tổng (cao tấm + dày landing bar) trong 3 mm. Thử trước mọi cách khác
        from itertools import product
        cap = [y for y, w in lv if is_lb(w) and 8 <= (y - yb) * scale_ga <= 45]; t_lb = (min(cap) - yb) * scale_ga if cap else None
        cao = [sorted({prof.get(c) for c in r.codes if prof.get(c)})[:4] for r in rings]; c_ = []
        for bo_ in product(*cao) if t_lb and len(rings) <= 6 else ():
            d_ = sum(bo_) + len(rings) * t_lb; c_ += [(not (is_lb(w) and any(is_lb(w2) and 8 <= (y2 - y) * scale_ga <= 45 for y2, w2 in lv)), round(abs((y - yb) * scale_ga - d_), 2), -w, y, bo_, d_) for y, w in lv if w >= 0.85 * OD and abs((y - yb) * scale_ga - d_) <= 3]
        if c_:
            _, _, _, yt, bo_, d_ = min(c_); khop_h = True; note("5 đo", f"đỉnh vành cuối: cao tấm {' + '.join(str(h) for h in bo_)} + {len(rings)} × landing bar {t_lb:.0f} = {d_:.0f}, đường vòng trên GA ở {(yt - yb) * scale_ga:.0f} → khớp")
            # MÉP TẤM THẤY ĐƯỢC THẮNG CÔNG THỨC: đầu có khớp trượt, tấm vỏ dừng dưới landing bar kế tiếp một khe (người dùng đã chốt đo tới mép tấm, 30/12)
            mep = [y for y, w in lv if abs(w - OD) <= 2 and 3 < (yt - y) * scale_ga <= 80]
            if mep: khe = (yt - max(mep)) * scale_ga; yt = max(mep); khop_h = False; note("5 đo", f"mép tấm vỏ (rộng đúng OD) nằm dưới mức công thức {khe:.0f} mm, đầu có khe khớp trượt → đo tới mép tấm")
        elif ga.get("giathuyet"):
            if not cap: raise ValueError("không thấy hai mép landing bar ở đầu BOTTOM trên GA")
            d_ = H_exp + len(rings) * t_lb; c_ = [y for y, w in lv if is_lb(w) and abs((y - yb) * scale_ga - d_) <= 80 and any(is_lb(w2) and 8 <= (y2 - y) * scale_ga <= 45 for y2, w2 in lv)]
            if not c_: raise ValueError(f"không có đường vòng nào cách đáy {d_:.0f} mm (tổng cao tấm {H_exp} + {len(rings)} landing bar dày {t_lb:.0f})")
            yt = min(c_, key=lambda y: abs((y - yb) * scale_ga - d_)); khop_h = False
        elif t_lb: khop_h = False
    if yt is None and ga.get("rotated") and not H_exp:
        # ống nằm ngang, checklist không có chiều cao tấm: lấy 2 đầu section = đường vòng (bề rộng ≈ OD hoặc ≈ landing bar) gần nhất hai phía trạm giữa vành
        ends = [(y, w) for y, w in lv if is_od(w) or is_lb(w)]
        lo = [y for y, w in ends if y < y1_lbl]; hi = [y for y, w in ends if y > yN_lbl]
        if not lo or not hi: raise ValueError("không tìm thấy 2 đầu section trên GA (ống nằm ngang)")
        y_lo, y_hi = max(lo), min(hi)
        near_lb = lambda y0_: [y for y, w in lv if is_lb(w) and abs(y - y0_) * scale_ga <= 45]
        lb_lo, lb_hi = near_lb(y_lo), near_lb(y_hi)
        if lb_hi and not lb_lo: raise ValueError("landing bar nằm ở đầu kia của section (thử chiều xoay ngược)")
        if lb_lo: yb = min(lb_lo)
        else: yb = y_lo; log("! Không thấy landing bar ở đầu nào của section trên GA — QC kiểm tra đầu đo ID")
        yt = y_hi
        if lb_lo and lb_hi: log("! Cả 2 đầu section đều có landing bar trên GA — đang lấy đầu có toạ độ nhỏ làm BOTTOM, QC kiểm tra")
    if yt is None and H_exp:
        near = lambda y: abs((y - yb) * scale_ga - H_exp) <= 80
        od_c = [y for y, w in lv if y > yb and is_od(w) and near(y)]
        lb_c = [y for y, w in lv if y > yb and is_lb(w) and near(y)]
        if od_c: yt = min(od_c, key=lambda y: abs((y - yb) * scale_ga - H_exp))
        elif lb_c: yt = min(lb_c)            # đỉnh tấm trùng đáy landing bar section trên
        elif ga.get("by_tip"):               # đường vòng cuối không rộng đúng OD (bị nhánh/gân che một phần): lấy đường vòng rộng ≥ 85% OD đầu tiên trong cửa sổ ±80 mm quanh chiều cao PKL
            wide_c = [y for y, w in lv if y > yb and w >= 0.85 * OD and near(y)]
            if wide_c: yt = min(wide_c)
    if yt is None:
        lb_above = [y for y, w in lv if y > yN_lbl + 2 and is_lb(w)]
        y_next = lb_above[0] if lb_above else float("inf")
        od_lv = [y for y, w in lv if yN_lbl < y < y_next and is_od(w)]
        if od_lv: yt = max(od_lv)
        elif lb_above: yt = y_next
        else:
            if os.environ.get("SQC_DEBUG"): print("DBG yb", yb, "y1", y1_lbl, "yN", yN_lbl, "H_exp", H_exp, "OD", OD, "lbOD", lb_OD, "sc", scale_ga, "band", band, "\n  lv", [(round(y, 2), round(w)) for y, w in lv if yb - 3 < y < yN_lbl + 25])
            raise ValueError("Không tìm thấy đỉnh tấm vành cuối trong GA")
        log("! Chiều cao: không khớp được với PKL, lấy theo vị trí nhãn GA — QC kiểm tra")
    H = (yt - yb) * scale_ga
    if os.environ.get("SQC_DEBUG"): print("DBG2 yb", yb, "yt", yt, "y1", round(y1_lbl, 2), "yN", round(yN_lbl, 2), "H_exp", H_exp, "OD", round(OD), "lbOD", round(lb_OD), "band", band, "\n  wide", [(round(y, 2), round(w)) for y, w in lv if w > 0.5 * OD and y1_lbl - 30 < y < yN_lbl + 30])
    if H_exp and abs(H - H_exp) > 100:
        raise ValueError(f"không xác định được chiều cao trên GA (đo ra {H:.0f} mm, PKL tổng cao tấm {H_exp} mm) — section này có thể nằm ở hình chiếu/tờ GA khác hoặc không thẳng đứng; chưa dựng tự động được, KHÔNG xuất sketch để tránh sai số")
    # band x (mm, toạ độ GA×scale)
    xl, xr = band[0] * scale_ga, band[1] * scale_ga
    # ---- cao độ từng vành (lấy cụm giữa các nhãn)
    for i, r in enumerate(rings):
        r.y_bot = (yb if i == 0 else None) or 0
    model = SectionModel(name=sec_key, rings=rings, others=others, H=H, OD_top=OD,
                         ID_bot_lb=2 * rings[0].r.get("lb_in", rings[0].r["shell_in"]),
                         OD_bot=2 * rings[0].r["shell_out"], complex=bool(others),
                         scale_sec=scale_sec, scale_ga=scale_ga, cx_ga=(xl + xr) / 2, band_x=(xl, xr))
    model.yb_ga, model.yt_ga = yb, yt
    model.H_exp = H_exp; model.khop_h = khop_h
    if khop_h is False:      # không khớp công thức: đỉnh có phải mép dưới landing bar của section kế tiếp không
        model.dinh_lb = any(is_lb(w) and abs(y - yt) * scale_ga <= 2 for y, w in lv) and any(is_lb(w) and 8 <= (y - yt) * scale_ga <= 45 for y, w in lv); model.H_ct = min((sum(b_) + len(rings) * t_lb for b_ in product(*cao)), key=lambda v: abs(v - H)) if len(rings) <= 6 else H_exp + len(rings) * t_lb; model.dinh_tam = any(abs(w - OD) <= 2 and abs(y - yt) * scale_ga <= 1 for y, w in lv)
    model.items = items; model.sec_docs_ = sec_docs
    model.codes_all = {norm_code(i["code"]) for i in items}
    model.ga = ga
    model.diag = math.hypot(model.ID_bot_lb / 2 + model.OD_top / 2, H)
    # kiểm tra PKL
    if H_exp and abs(H_exp - H) > 1:
        model.warnings.append(f"PKL: tổng cao tấm {' + '.join(str(h) for h in ring_h)} = {H_exp} mm, GA đo H tổng = {H:.0f} mm (tính từ đáy landing bar) — QC xác nhận")
    if abs((xr - xl) - OD) > 10:
        model.warnings.append(f"Bề rộng vỏ trong GA {xr-xl:.1f} ≠ OD mặt cắt {OD:.1f}")
    analyze_appendages(model, log)
    from . import nozzle as _nz; _nz.phan_tich(model, sys.modules[__name__], log)
    model.complex = bool(others) or any(r.apps for r in rings) or bool(model.app_elev)
    if others:
        model.warnings.append("Có chi tiết ngoài vỏ (nozzle/gối/khác): " + ", ".join(sorted({o['code'] for o in others})) + " → đo bổ sung từ A19 trên mặt cắt tách riêng (tự dim phần nhô ra khỏi vỏ; chi tiết khác QC kiểm tra thêm)")
    return model

# ----------------------------------------------------------------------------- nozzle / gối / chi tiết nhô ra khỏi vỏ
PLAN_AXES = {"+x": 270, "-x": 90, "+y": 0, "-y": 180}   # góc theo quy ước 0° = đỉnh, ngược chiều kim đồng hồ
def part_boxes(geo: Geo, scale: float, origin):
    """Hộp bao từng block Part (mm, so với origin mm). Chỉ lấy đoạn thẳng + cung nhỏ (cung lớn là vỏ/landing bar)."""
    ox, oy = origin; bb = {}
    def upd(top, x, y):
        b = bb.setdefault(top, [1e18, 1e18, -1e18, -1e18])
        b[0] = min(b[0], x); b[1] = min(b[1], y); b[2] = max(b[2], x); b[3] = max(b[3], y)
    for kind, x1, y1, x2, y2, col, top in geo.segs:
        if kind != "Part": continue
        upd(top, x1 * scale - ox, y1 * scale - oy); upd(top, x2 * scale - ox, y2 * scale - oy)
    return bb

def _ac(b, axis):
    """hộp bao → (a_min, a_max, c_min, c_max): a dọc trục nhô ra (dương hướng ra ngoài), c vuông góc"""
    x0, y0, x1, y1 = b
    if axis == "+x": return x0, x1, y0, y1
    if axis == "-x": return -x1, -x0, y0, y1
    if axis == "+y": return y0, y1, x0, x1
    return -y1, -y0, x0, x1
def ac_xy(axis, a, c):
    return {"+x": (a, c), "-x": (-a, c), "+y": (c, a), "-y": (c, -a)}[axis]

def find_appendages(boxes: dict, r_shell: float, axes=("+x", "-x", "+y", "-y"), c_range=None, om_vo=()):
    """Cụm chi tiết nhô ra khỏi vỏ > 100 mm theo 4 hướng chính. Trả list dict:
    axis, reach (tim → mút ngoài cùng), face (tim → mặt bích đầu tiên, None nếu trùng reach),
    body_w (bề rộng/đường kính thân), offset (lệch tim thân so với trục), c0/c1 (khoảng chiếm vuông góc)"""
    out = []
    for axis in axes:
        seeds = []
        for top, b in boxes.items():
            a0, a1, c0, c1 = _ac(b, axis)
            if max(a1 - a0, c1 - c0) >= 3000: continue                 # vỏ, landing bar
            if a1 <= r_shell + 100 or a0 < 0.9 * r_shell: continue     # không nhô ra / tấm chạy sâu vào trong
            if top in om_vo: continue                                  # tấm ốp cong ôm vỏ: không cho nối hai cụm cạnh nhau thành một
            if c_range is None and abs((c0 + c1) / 2) >= (a0 + a1) / 2: continue   # thuộc hướng khác
            if c_range is not None and not (c_range[0] <= (c0 + c1) / 2 <= c_range[1]): continue
            seeds.append((c0, c1, a0, a1, top))
        seeds.sort()
        groups = []
        for sd in seeds:
            if groups and sd[0] <= groups[-1]["c1"] + 20:
                groups[-1]["c1"] = max(groups[-1]["c1"], sd[1]); groups[-1]["m"].append(sd)
            else: groups.append({"c0": sd[0], "c1": sd[1], "m": [sd]})
        for g in groups:
            m = g["m"]; reach = max(x[3] for x in m)
            body = [x for x in m if x[2] < r_shell + 15 and x[3] - x[2] > 100]
            bd = max(body, key=lambda x: (round(x[3]), x[1] - x[0])) if body else None   # thân = chi tiết vươn ra xa nhất (ống), không phải tấm ốp rộng ôm vỏ
            body_w = (bd[1] - bd[0]) if bd else (g["c1"] - g["c0"])
            offset = ((bd[0] + bd[1]) / 2) if bd else ((g["c0"] + g["c1"]) / 2)
            thin = [x for x in m if x[3] - x[2] <= 40 and x[2] > r_shell + 100 and (x[1] - x[0]) >= body_w - 1]
            face = min((x[3] for x in thin), default=None)
            if face is not None and reach - face < 10: reach_dim = face; face = None   # mặt bích ≈ mút ngoài (< 10 mm): chỉ đo 1 lần, tới mặt bích
            else: reach_dim = reach
            if body_w > 10 * (reach - r_shell): continue      # tấm ốp/tấm tăng cứng ôm sát vỏ: không phải nozzle/gối, không đo
            out.append({"axis": axis, "reach": reach, "reach_dim": reach_dim, "face": face, "body_w": body_w, "offset": offset,
                        "b0": bd[0] if bd else g["c0"], "b1": bd[1] if bd else g["c1"], "a_body": bd[3] if bd else reach,
                        "c0": g["c0"], "c1": g["c1"], "pipe": body_w >= 300, "bracket": bool(bd) and bool(thin) and 50 <= body_w < 300, "n": len(m), "tops": [x[4] for x in m]})
    return out

def do_nhanh(model, s, S):
    """ống nhánh (checklist: profile PD<OD>X<dày>) hàn vào thân: tìm đúng tấm qua mũi tên của mark trên mặt cắt và của nhãn trên GA.
    → gắn vào r.apps (tim ống ra mối nối, ra mặt đầu, OD) và trả các cụm trên hình chiếu đứng (cao độ tim); model.nhanh = [(mã, OD profile, OD đo, cao tim)]"""
    model.nhanh = []; el = []
    for it in model.items:
        g = re.fullmatch(r"PD(\d+(?:\.\d+)?)X(\d+(?:\.\d+)?)", str(it.get("profile") or "").upper().replace(" ", "")); ma = norm_code(str(it["code"]))
        if not g or "TED" not in ma or any(ma in r.codes for r in model.rings) or any(ma == q[0] for q in model.nhanh): continue
        od = float(g.group(1)); thay = None
        for r in sorted(model.rings, key=lambda r: 0 if r in (model.rings[0], model.rings[-1]) else 1):
            d = next((d for d in model.sec_docs_ if r.view_id in group_views(d)), None)
            if d is None: continue
            tips = []
            for k, es in view_marks(d, group_views(d)[r.view_id]).items():
                if norm_code(k) != ma: continue
                for e in es:
                    c = Counter((round(p, 2), round(q, 2)) for w in walk_view(d, [e]).segs for p, q in ((w[1], w[2]), (w[3], w[4]))); tips += [p for p, n in c.most_common(1) if n >= 3]
            cx, cy = r.r["center"]
            for tx, ty in tips:
                for top, b in part_boxes(r.parts, s, (cx, cy)).items():
                    if not (b[0] - 30 <= tx * s - cx <= b[2] + 30 and b[1] - 30 <= ty * s - cy <= b[3] + 30): continue
                    ax = max(PLAN_AXES, key=lambda a: _ac(b, a)[1]); a0, a1, c0, c1 = _ac(b, ax)
                    if a0 > 0 and a1 > r.r["shell_out"] + 100 and abs(c1 - c0 - od) <= 4:
                        thay = r; r.apps = [q for q in r.apps if not (q["axis"] == ax and q["c0"] < c1 and q["c1"] > c0)]
                        r.apps.append({"axis": ax, "reach": a1, "reach_dim": a1, "face": a0 if a0 > r.r["shell_out"] + 50 else None, "body_w": c1 - c0, "offset": (c0 + c1) / 2, "b0": c0, "b1": c1, "a_body": a1, "c0": c0, "c1": c1, "pipe": True, "bracket": False, "n": 1, "tops": [top], "angle": PLAN_AXES[ax], "nhanh": ma}); break
                if thay: break
            if thay: break
        if not thay: model.nhanh.append((ma, od, None, None)); continue
        ap = thay.apps[-1]; h = None; n_ = int(re.sub(r"\D", "", ma))
        for (p, a, b), (tx, ty) in (model.ga.get("tips") or {}).items():
            if not a <= n_ <= b: continue
            for q in part_boxes(model.ga["geo"], S, (0.0, model.yb_ga * S)).values():
                if q[0] - 30 <= tx * S <= q[2] + 30 and q[1] - 30 <= ty * S - model.yb_ga * S <= q[3] + 30 and abs(q[3] - q[1] - od) <= 4:
                    h = (q[1] + q[3]) / 2; r_ = max(abs(q[0] - model.cx_ga), abs(q[2] - model.cx_ga)); ax = "+x" if q[2] > model.cx_ga + model.OD_top / 2 else "-x"
                    el.append({"axis": ax, "reach": r_, "face": None, "body_w": q[3] - q[1], "offset": h, "height": h, "c0": q[1], "c1": q[3], "pipe": True, "angle": ap["angle"], "nhanh": ma}); break
            break
        model.nhanh.append((ma, od, ap["body_w"], h))
    return el

def tam_om_vo(r, s, lb=()):
    """block dài ôm quanh vỏ, không phải nozzle/gối: (1) mọi điểm cách vỏ không quá 150 mm = tấm ốp; (2) chạy đúng từ mép trong tới mép ngoài landing bar = landing bar.
    Vách cổ nozzle khoét theo vỏ thì bán kính trong là mặt vỏ nên không dính vào đây. lb: [(bán kính trong, ngoài landing bar)]"""
    cx, cy = r.r["center"]; R = r.r["shell_out"]; D = defaultdict(list)
    for kind, x1, y1, x2, y2, col, top in r.parts.segs: D[top] += [math.hypot(x1 * s - cx, y1 * s - cy), math.hypot(x2 * s - cx, y2 * s - cy)]
    return {t for t, b in part_boxes(r.parts, s, (cx, cy)).items() if max(b[2] - b[0], b[3] - b[1]) > 1000
            and (max(D[t]) <= R + 150 or any(abs(min(D[t]) - a) <= 3 and abs(max(D[t]) - o) <= 1.5 for a, o in lb))}

def analyze_appendages(model, log=print):
    """Gắn model.app_plan (theo từng vành) và model.app_elev (trên hình chiếu đứng GA)."""
    s, S = model.scale_sec, model.scale_ga
    for r in model.rings:
        r.apps = find_appendages(part_boxes(r.parts, s, r.r["center"]), r.r["shell_out"], om_vo=tam_om_vo(r, s, [(q.r["lb_in"], q.r["lb_out"]) for q in model.rings if q.r.get("lb_in") and q.r.get("lb_out")]))
        for a in r.apps: a["angle"] = PLAN_AXES[a["axis"]]
    el_nhanh = do_nhanh(model, s, S)
    from . import tam_rieng as _tr
    model.co_ao_2 = None; el_nhanh += _tr.co_ao_2_nua(model, s, S); _tr.tam_khep(model)
    for q in [a for r in model.rings for a in r.apps if a.get("nhanh")]:      # vòng đỡ, tấm nối nằm ngay đầu ống nhánh: đã đo cùng nhánh, không đo lại
        for r in model.rings: r.apps = [a for a in r.apps if a.get("nhanh") or a["axis"] != q["axis"] or a["pipe"] or a["reach"] > (q["face"] or q["reach"]) + 60]
    lb_max = max([r.r.get("lb_out", 0) for r in model.rings] + [0])
    for r in model.rings:   # chi tiết nhỏ nằm trong phạm vi landing bar (nối landing bar, tai, kẹp) không phải nozzle/gối
        skip = [a for a in r.apps if not a["pipe"] and not a["bracket"] and a["reach"] <= lb_max + 1]   # gối nhỏ (thân + tấm đầu) vẫn giữ
        r.apps_skipped = len(skip); r.apps = [a for a in r.apps if a not in skip]
    for r in model.rings:   # block ẩn trên mặt cắt chính A1~A8: nozzle/gối (thuộc cụm) + mọi Part vươn quá landing bar + mark của chúng
        hide = {t for a in r.apps for t in a["tops"]} | set(getattr(r, "other_marks", ()))
        cx, cy = r.r["center"]; far = {}
        for kind, x1, y1, x2, y2, col, top in r.parts.segs:
            d = max(math.hypot(x1 * s - cx, y1 * s - cy), math.hypot(x2 * s - cx, y2 * s - cy))
            if d > far.get(top, 0): far[top] = d
        hide |= {t for t, d in far.items() if d > max(lb_max, r.r["shell_out"]) + 30}
        nh_ = {q["nhanh"] for v_ in model.rings for q in v_.apps if q.get("nhanh")} | set((model.co_ao_2 or {}).get("ma", ())); d_ = next((d for d in model.sec_docs_ if r.view_id in group_views(d)), None) if nh_ else None
        if d_ is not None: hide |= {e.dxf.name for k, es in view_marks(d_, group_views(d_)[r.view_id]).items() if norm_code(k) in nh_ for e in es}      # ô mã ống nhánh chỉ hiện ở mặt cắt có nhánh
        r.hide_main = hide
        # mặt cắt TOP: luôn bỏ landing bar → chỉ giữ vỏ (ẩn mọi Part vươn ra ngoài mép ngoài vỏ)
        for kind, ax, ay, ar, a0, a1, full, top in r.parts.arcs:
            if math.hypot(ax * s - cx, ay * s - cy) < 50 and ar * s > far.get(top, 0): far[top] = ar * s
        r.hide_top = hide | {t for t, d in far.items() if d > r.r["shell_out"] + 5}
    from .huong import vanh_ho
    vanh_ho(model)
    R = model.OD_top / 2
    gb = part_boxes(model.ga["geo"], S, (0.0, model.yb_ga * S))
    gb = {k: b for k, b in gb.items() if b[1] > -60 and b[3] < model.H + 60}
    # tim vỏ trên GA: lấy theo mép ngoài các tấm vỏ (block cao ≥ 1000) — chính xác hơn cặp đường band
    sh = [b for b in gb.values() if b[3] - b[1] >= 1000 and b[2] - b[0] >= 1000 and model.band_x[0] - 200 <= b[0] and b[2] <= model.band_x[1] + 200]
    if sh:
        x0 = min(b[0] for b in sh); x1 = max(b[2] for b in sh)
        if abs((x1 - x0) - model.OD_top) <= 2:
            model.cx_ga = (x0 + x1) / 2; model.band_x = (x0, x1)
        else: model.warnings.append(f"GA: bề rộng tấm vỏ {x1-x0:.1f} ≠ OD {model.OD_top:.1f} — tim hình chiếu lấy theo cặp đường biên, QC kiểm tra cao độ nozzle")
    gb = {k: [b[0] - model.cx_ga, b[1], b[2] - model.cx_ga, b[3]] for k, b in gb.items()}
    el = find_appendages(gb, R, axes=("+x", "-x"), c_range=(-60, model.H + 60))
    el = [e for e in el if (e["c1"] - e["c0"]) >= 100 and (e["pipe"] or e["reach"] > lb_max + 1)]   # bỏ tấm nằm ngang ở cao độ landing bar
    # hình chiếu GA nhìn từ phía nào: so reach với các cụm trên mặt cắt (GA trái ↔ mặt cắt +x hay -x)
    plan = [(a["axis"], a["reach"]) for r in model.rings for a in r.apps if a["axis"] in ("+x", "-x")]
    same = sum(1 for e in el for ax, rc in plan if ax == e["axis"] and abs(rc - e["reach"]) < 1.5)
    flip = sum(1 for e in el for ax, rc in plan if ax != e["axis"] and abs(rc - e["reach"]) < 1.5)
    mirror = None if same == flip else (flip > same)
    # gối nhỏ (bracket: thân + tấm đầu) trên hình chiếu: tìm tấm đầu có cùng tầm với trên mặt cắt, cao độ = tim thân
    br = {round(a["reach"], 0): a for r in model.rings for a in r.apps if a["bracket"] and a["axis"] in ("+x", "-x")}
    for axis in ("+x", "-x"):
        for b in gb.values():
            a0, a1, c0, c1 = _ac(b, axis)
            if a1 - a0 > 40 or not (100 <= c1 - c0 <= 600) or c0 < 0 or c1 > model.H: continue
            ap = next((v for k, v in br.items() if abs(v["reach"] - a1) < 1.5), None)
            if not ap: continue
            body = [_ac(q, axis) for q in gb.values()]
            body = [q for q in body if abs(q[1] - a0) < 1.5 and q[1] - q[0] > 100 and q[2] >= c0 - 1 and q[3] <= c1 + 1]
            if not body: continue
            h = (body[0][2] + body[0][3]) / 2
            if any(e.get("bracket") and e["axis"] == axis and abs(e["offset"] - h) < 1 for e in el): continue
            el.append({"axis": axis, "reach": a1, "face": None, "body_w": body[0][3] - body[0][2], "offset": h, "c0": c0, "c1": c1, "pipe": False, "bracket": True})
    for e in el:
        e["height"] = e["offset"]
        if mirror is None: e["angle"] = None
        else: e["angle"] = PLAN_AXES[("-x" if e["axis"] == "+x" else "+x") if mirror else e["axis"]]
    # gối/nozzle ở hướng 0°/180° (quay mặt về người nhìn trên GA): tìm theo chân/thân có cùng bề rộng và cùng độ lệch tim như trên mặt cắt
    fronts = []
    inner = {k: b for k, b in gb.items() if b[0] > -R - 400 and b[2] < R + 400 and not ((b[3] - b[1]) >= 1000 and (b[2] - b[0]) >= 1000)}
    for r in model.rings:
        for a in r.apps:
            if a["axis"] not in ("+y", "-y"): continue
            cir = [b for b in gb.values() if a["pipe"] and abs((b[2] - b[0]) - (b[3] - b[1])) <= 12 and abs((b[2] - b[0]) - a["body_w"]) <= 12 and abs(abs(b[0] + b[2]) / 2 - abs(a["offset"])) <= 3]
            if cir:     # bình/nozzle tròn nhìn chính diện: đo cao TIM, không phải mép gối
                hc = (cir[0][1] + cir[0][3]) / 2
                if not any(f.get("hc") is not None and abs(f["hc"] - hc) < 5 for f in fronts): fronts.append({"hc": hc, "x0": (cir[0][0] + cir[0][2]) / 2, "angle": a["angle"], "body_w": a["body_w"]})
                continue
            for b in inner.values():
                w = b[2] - b[0]; xc = (b[0] + b[2]) / 2; h = b[3] - b[1]
                if h > 100 and abs(w - a["body_w"]) <= 2 and abs(abs(xc) - abs(a["offset"])) <= 2:
                    grp = [c for c in inner.values() if (c[3] - c[1]) > 100 and c[1] < b[3] and c[3] > b[1]]
                    lo = min(c[1] for c in grp); hi = max(c[3] for c in grp)
                    if not any(abs(f.get("lo", 1e9) - lo) < 1 and abs(f.get("hi", 1e9) - hi) < 1 for f in fronts):
                        fronts.append({"lo": lo, "hi": hi, "x0": min(c[0] for c in grp), "x1": max(c[2] for c in grp), "angle": a["angle"]})
                    break
    model.app_front = fronts
    for f in fronts:    # 1 bình/nozzle tròn nằm trên mối nối, hiện ở cả 2 mặt cắt: chỉ đo 1 lần, ở mặt cắt thấy đủ tầm vươn
        if f.get("hc") is None: continue
        dup = sorted([(a["reach"], r, a) for r in model.rings for a in r.apps if a["axis"] in ("+y", "-y") and a["angle"] == f["angle"] and abs(a["body_w"] - f["body_w"]) <= 3], key=lambda t: -t[0])
        if sum(1 for q in fronts if q.get("hc") is not None and q["angle"] == f["angle"]) == 1:
            for _, r, a in dup[1:]: r.apps = [q for q in r.apps if q is not a]
    el = [e for e in el if not any(q["axis"] == e["axis"] and q["c0"] - 1500 < e["offset"] < q["c1"] + 1500 and e["reach"] <= q["reach"] + 5 for q in el_nhanh)] + el_nhanh
    if model.co_ao_2:      # ống nối tiếp ở miệng cổ áo thuộc section khác: không đo ở đây
        for q in el_nhanh: el = [e for e in el if e.get("nhanh") or e["axis"] != q["axis"] or e["reach"] <= q["reach"] + 30]
    from . import flash as _fl
    fl = model.flash = _fl.tim(model)
    if fl:      # bell đo theo mẫu riêng: không đo lại như nozzle/gối thường
        for r in model.rings: r.apps = [a for a in r.apps if a["axis"] != fl["ax"] or abs(a["offset"]) > fl["od"]]
        el = [e for e in el if abs(e["body_w"] - fl["od"]) > 5]
        if fl["ga"]: fronts[:] = [f for f in fronts if f.get("hc") is None or abs(f["hc"] - fl["ga"][1]) > 20] + [{"hc": fl["ga"][1], "x0": fl["ga"][0], "angle": fl["goc"], "body_w": fl["od"]}]
        note("5 đo", f"FLASH BELL {fl['ma']}: OD {fl['od']:g}, hướng {fl['goc']}°, tim ống → mặt vành {fl['mat']:g}, nozzle đọc được {len(fl['nz'])}, chưa đọc được {len(fl['thieu'])}")
    model.app_elev = sorted(el, key=lambda e: (e["axis"], e["height"]))
    model.ga_mirror = mirror
    n_plan = sum(len(r.apps) for r in model.rings)
    if n_plan or el:
        log(f"  chi tiết nhô ra: {n_plan} cụm trên mặt cắt, {len(el)} cụm trên hình chiếu đứng")
        yz = [a for r in model.rings for a in r.apps if a["axis"] in ("+y", "-y")]
        if yz and not fronts: model.warnings.append(f"{len(yz)} cụm nozzle/gối ở hướng 0°/180° không thấy cao độ trên hình chiếu GA — QC đo cao bổ sung")
        if mirror is None and el: model.warnings.append("Không xác định được hướng nhìn hình chiếu GA so với mặt cắt — góc của nozzle trên hình chiếu đứng để trống")
        mid = [r.view_num for r in model.rings[1:-1] if r.apps]
        if mid: model.warnings.append("Vành giữa có nozzle/gối (mặt cắt " + ", ".join(mid) + ") chưa có hình mặt cắt trong sketch — QC bổ sung")

# ----------------------------------------------------------------------------- vẽ DXF
LAB_W, LAB_H, ANG_W = 275, 155, 300
def ang_pt(c, r, deg):  # deg theo quy ước 0° đỉnh, CCW
    m = math.radians(deg + 90); return (c[0] + r * math.cos(m), c[1] + r * math.sin(m))

def the_ten(e, ten):
    """thẻ tên điểm đo trên dim/ô nhãn (sua.py dùng để xoá, dồn số đúng điểm)"""
    from .sua import the
    the(e, ten)

class Sketch:
    def __init__(self, adj: dict = None):
        self.adj = adj or {}          # điều chỉnh của QC: {"labels":{A11:[dx,dy]}, "dims":[...], "hidden":[...]}
        self.manh = False; self.vet = []; self.ghi = {}      # ghi: số suy từ dim bản vẽ cho từng nhãn
        self.scene = []               # mọi đối tượng (để web vẽ vector + chỉnh)
        self.doc = ezdxf.new("R2013", setup=["linetypes"]); self.doc.units = 4  # mm
        d = self.doc
        d.layers.add("SKETCH-QC", color=7, lineweight=40); d.layers.add("TEKLA-GOC", color=8, lineweight=9); d.layers.add("SKETCH-DIM", color=7, lineweight=9); d.layers.add("SKETCH-TIM", color=8, lineweight=9, linetype="CENTER2")   # nét dim, nét dẫn, đường tim luôn MẢNH hơn nét cấu kiện (quy tắc 30/12)
        d.styles.add("ARIAL-QC", font="arial.ttf"); d.styles.add("ARIAL-BOLD", font="arialbd.ttf")
        ds = d.dimstyles.add("SKETCH-QC")
        ds.dxf.dimtxt = 125; ds.dxf.dimasz = 100; ds.dxf.dimexo = 60; ds.dxf.dimexe = 60; ds.dxf.dimlfac = 1; ds.dxf.dimlwd = 9; ds.dxf.dimlwe = 9
        ds.dxf.dimclrt = 4; ds.dxf.dimtxsty = "ARIAL-QC"; ds.dxf.dimdec = 0; ds.dxf.dimtad = 1; ds.dxf.dimgap = 40
        self.msp = d.modelspace()
        # --- đồng bộ cho QC vẽ thêm: style/layer hiện hành = đúng style sketch, 1 đơn vị = 1 mm
        h = d.header
        h["$INSUNITS"] = 4; h["$MEASUREMENT"] = 1; h["$LUNITS"] = 2; h["$LUPREC"] = 0
        h["$DIMSTYLE"] = "SKETCH-QC"; h["$TEXTSTYLE"] = "ARIAL-BOLD"; h["$CLAYER"] = "SKETCH-QC"; h["$TEXTSIZE"] = 100
        h["$DIMTXT"] = 125; h["$DIMASZ"] = 100; h["$DIMLFAC"] = 1; h["$DIMSCALE"] = 1; h["$DIMDEC"] = 0; h["$DIMCLRT"] = 4; h["$DIMTAD"] = 1; h["$DIMGAP"] = 40; h["$DIMEXO"] = 60; h["$DIMEXE"] = 60
        h["$LTSCALE"] = 1; h["$PDMODE"] = 0; h["$CECOLOR"] = 256
        # block nhãn có thuộc tính để QC chèn thêm điểm đo (lệnh INSERT): NHAN_QC (1 cột), NHAN_QC_GOC (tên | góc)
        from ezdxf.enums import TextEntityAlignment as TA
        b1 = d.blocks.new("NHAN_QC")
        b1.add_lwpolyline([(-LAB_W/2, -LAB_H/2), (LAB_W/2, -LAB_H/2), (LAB_W/2, LAB_H/2), (-LAB_W/2, LAB_H/2)], close=True, dxfattribs={"color": 7})
        a = b1.add_attdef("TEN", (0, 0), "A19", dxfattribs={"height": 100, "style": "ARIAL-BOLD", "color": 4, "prompt": "Tên điểm đo (A19, A20...)"})
        a.set_placement((0, 0), align=TA.MIDDLE_CENTER)
        b2 = d.blocks.new("NHAN_QC_GOC")
        b2.add_lwpolyline([(-LAB_W, -LAB_H/2), (0, -LAB_H/2), (0, LAB_H/2), (-LAB_W, LAB_H/2)], close=True, dxfattribs={"color": 7})
        b2.add_lwpolyline([(0, -LAB_H/2), (ANG_W, -LAB_H/2), (ANG_W, LAB_H/2), (0, LAB_H/2)], close=True, dxfattribs={"color": 7})
        a = b2.add_attdef("TEN", (-LAB_W/2, 0), "A19", dxfattribs={"height": 100, "style": "ARIAL-BOLD", "color": 4, "prompt": "Tên điểm đo"}); a.set_placement((-LAB_W/2, 0), align=TA.MIDDLE_CENTER)
        a = b2.add_attdef("GOC", (ANG_W/2, 0), "0°", dxfattribs={"height": 100, "style": "ARIAL-BOLD", "color": 4, "prompt": "Góc độ (0°, 90°...)"}); a.set_placement((ANG_W/2, 0), align=TA.MIDDLE_CENTER)
        self.json = {"points": [], "dims": [], "figures": []}
        self.svg = []
        self.tinh = {"A15", "A16", "A17", "A18"}   # số TÍNH (không có sẵn trên bản vẽ): không dò theo dim Tekla
        self.tekla = []; self.khoa = []            # dim Tekla của các mặt cắt; các số đã khoá theo bản vẽ
    def shown(self, name, v):
        """(chữ ghi đè dim hoặc None, số hiện). Số có sẵn trên bản vẽ phải hiện ĐÚNG như bản vẽ; mọi số ghi nguyên, làm tròn MỘT lần từ giá trị gốc."""
        if name in self.tinh: return None, math.floor(v + 0.5)
        if name in self.ghi:
            t = self.ghi[name]; assert abs(t - v) <= 1.0, (name, t, v)
            if t != math.floor(v + 0.5): self.khoa.append((name, round(v, 2), t)); return str(t), t
        m = re.fullmatch(r"A(\d+)", str(name)); n = int(m.group(1)) if m else 0
        if (n >= 19 or 5 <= n <= 8) and self.tekla:      # OD đỉnh: vỏ vẽ bằng dây cung nên cung có thể hụt tới 1 mm so với số ghi
            t = min(self.tekla, key=lambda q: abs(q - v))
            if abs(t - v) <= (0.55 if n >= 19 else 1.0) and t == int(t) and int(t) != math.floor(v + 0.5): self.khoa.append((name, round(v, 2), int(t))); return str(int(t)), int(t)
        return None, math.floor(v + 0.5)
    # --- primitives
    R2 = staticmethod(lambda v: round(v, 2))
    def line(self, a, b, layer="SKETCH-QC", color=256):
        e = self.msp.add_line(a, b, dxfattribs={"layer": layer, "color": color})
        if color == 8 and layer == "SKETCH-QC": e.dxf.layer = "SKETCH-TIM"; e.dxf.ltscale = 20      # đường tim
        elif self.manh: e.dxf.lineweight = 9
        self.scene.append({"t": "line", "p": [self.R2(a[0]), self.R2(a[1]), self.R2(b[0]), self.R2(b[1])], "l": layer, "c": color})
    def arc(self, c, r, a0, a1, layer="SKETCH-QC", color=256):
        self.msp.add_arc(c, r, a0, a1, dxfattribs={"layer": layer, "color": color})
        self.scene.append({"t": "arc", "p": [self.R2(c[0]), self.R2(c[1]), self.R2(r), self.R2(a0), self.R2(a1)], "l": layer, "c": color})
    def circle(self, c, r, layer="SKETCH-QC", color=256):
        self.msp.add_circle(c, r, dxfattribs={"layer": layer, "color": color})
        self.scene.append({"t": "circle", "p": [self.R2(c[0]), self.R2(c[1]), self.R2(r)], "l": layer, "c": color})
    def text(self, p, s, h=125, color=4, style="ARIAL-BOLD", layer="SKETCH-QC", rot=0, align="MIDDLE_CENTER", scene=True):
        from ezdxf.enums import TextEntityAlignment as TA
        t = self.msp.add_text(s, dxfattribs={"layer": layer, "color": color, "style": style, "height": h, "rotation": rot})
        t.set_placement(p, align=getattr(TA, align))
        if scene: self.scene.append({"t": "text", "p": [self.R2(p[0]), self.R2(p[1])], "h": h, "s": s, "c": color, "rot": rot, "al": align, "l": layer})
        return t
    def box(self, c, w, h, layer="SKETCH-QC", color=7):
        x, y = c; return self.msp.add_lwpolyline([(x - w/2, y - h/2), (x + w/2, y - h/2), (x + w/2, y + h/2), (x - w/2, y + h/2)], close=True, dxfattribs={"layer": layer, "color": color, "lineweight": 9})
    def cat(self, a, b, u, ten):
        """ký hiệu vết cắt kiểu Tekla: ở hai đầu có nét ngắn, mũi tên hướng nhìn u và tên mặt cắt; không bong bóng"""
        L = math.dist(a, b); w = ((b[0] - a[0]) / L, (b[1] - a[1]) / L); self.manh = True
        for p, s_ in ((a, 1), (b, -1)):
            self.line(p, (p[0] + s_ * w[0] * 140, p[1] + s_ * w[1] * 140)); q = (p[0] + u[0] * 170, p[1] + u[1] * 170); self.line(p, q)
            for e_ in (0.3, -0.3): t = math.atan2(u[1], u[0]) + math.pi + e_; self.line(q, (q[0] + 65 * math.cos(t), q[1] + 65 * math.sin(t)))
            self.text((p[0] - s_ * w[0] * (60 + 45 * len(ten)), p[1] - s_ * w[1] * 90), ten, 95)
        self.manh = False; self.vet.append(ten)
    def label(self, c, name, ang=None):
        """ô nhãn: 1 cột (tên) hoặc 2 cột (tên | góc) khi ang != None. Áp điều chỉnh của QC (dịch nhãn) nếu có."""
        off = self.adj.get("labels", {}).get(name)
        if off: c = (c[0] + off[0], c[1] + off[1])
        if ang is None:
            E = [self.box(c, LAB_W, LAB_H), self.text(c, name, 100, scene=False)]
        else:
            E = [self.box((c[0] - 150, c[1]), LAB_W, LAB_H), self.text((c[0] - 150, c[1]), name, 100, scene=False),
                 self.box((c[0] + 137.5, c[1]), ANG_W, LAB_H), self.text((c[0] + 137.5, c[1]), f"{ang}°", 100, scene=False)]
        for e in E: the_ten(e, name)
        self.scene.append({"t": "label", "id": name, "name": name, "ang": ang, "p": [self.R2(c[0]), self.R2(c[1])]})
        self.json["points"].append({"name": name, "angle": ang, "label_at": [round(c[0], 1), round(c[1], 1)]})
    def stack(self, c, rows):
        n = len(rows); y0 = c[1] + (n - 1) * LAB_H / 2
        for i, (nm, a) in enumerate(rows): self.label((c[0], y0 - i * LAB_H), nm, a)
    def dim_al(self, p1, p2, dl, name, text_at=None):
        if p2[0] < p1[0] - 1e-6 or (abs(p2[0] - p1[0]) <= 1e-6 and p2[1] < p1[1]): p1, p2 = p2, p1   # số dim luôn đọc xuôi (không quay ngược)
        d = self.msp.add_aligned_dim(p1=p1, p2=p2, distance=0, dimstyle="SKETCH-QC", dxfattribs={"layer": "SKETCH-DIM"},
                                     override={**({"dimtmove": 2} if text_at else {}), })
        if text_at: d.set_location(text_at, leader=False, relative=False)
        d.render(); the_ten(d.dimension, name)
        self.json["dims"].append({"name": name, "p1": [round(v, 2) for v in p1], "p2": [round(v, 2) for v in p2], "value": round(math.dist(p1, p2), 1)})
        self.scene.append({"t": "dim", "k": "al", "name": name, "p1": [self.R2(p1[0]), self.R2(p1[1])], "p2": [self.R2(p2[0]), self.R2(p2[1])],
                           "tp": [self.R2(text_at[0]), self.R2(text_at[1])] if text_at else None, "v": self.shown(name, math.dist(p1, p2))[1]})
        return d
    def dim_lin(self, p1, p2, dl, angle, name):
        txt, hien = self.shown(name, abs((p2[0] - p1[0]) if angle == 0 else (p2[1] - p1[1])))
        d = self.msp.add_linear_dim(base=dl, p1=p1, p2=p2, angle=angle, dimstyle="SKETCH-QC", dxfattribs={"layer": "SKETCH-DIM"}, text=txt or "<>")
        d.render(); the_ten(d.dimension, name)
        val = abs((p2[0] - p1[0]) if angle == 0 else (p2[1] - p1[1]))
        self.json["dims"].append({"name": name, "p1": [round(v, 2) for v in p1], "p2": [round(v, 2) for v in p2], "value": round(val, 1)})
        self.scene.append({"t": "dim", "k": "lin", "ang": angle, "name": name, "p1": [self.R2(p1[0]), self.R2(p1[1])], "p2": [self.R2(p2[0]), self.R2(p2[1])],
                           "dl": [self.R2(dl[0]), self.R2(dl[1])], "v": hien})
        return d
    def copy_geo(self, geo: Geo, scale, src_center, dst_center, layer, color=None, kinds=None, skip_small_mm=None, allowed_codes=None, skip_tops=(), keep_tops=()):
        """Chép hình học view Tekla (tọa độ bản vẽ) sang mm 1:1 quanh tâm mới.
        skip_small_mm: bỏ block Part có kích thước bao < ngưỡng (kẹp TJS, chi tiết không lắp thử)."""
        sx, sy = src_center; dx, dy = dst_center
        T = lambda x, y: (dx + (x - sx) * scale, dy + (y - sy) * scale)
        small = set(skip_tops)
        if skip_small_mm:
            bb = {}
            for kind, x1, y1, x2, y2, col, top in geo.segs:
                if kind != "Part": continue
                b = bb.setdefault(top, [1e18, 1e18, -1e18, -1e18])
                b[0] = min(b[0], x1, x2); b[1] = min(b[1], y1, y2); b[2] = max(b[2], x1, x2); b[3] = max(b[3], y1, y2)
            for kind, cx, cy, r, a0, a1, full, top in geo.arcs:
                if kind != "Part": continue
                b = bb.setdefault(top, [1e18, 1e18, -1e18, -1e18])
                b[0] = min(b[0], cx - r); b[1] = min(b[1], cy - r); b[2] = max(b[2], cx + r); b[3] = max(b[3], cy + r)
            small |= {k for k, b in bb.items() if max(b[2] - b[0], b[3] - b[1]) * scale < skip_small_mm}
        small |= {top for kind, x, y, h, s, rot, top in geo.texts if kind == "Mark" and any(norm_code(s).startswith(p) for p in SKIP_PREFIX)}     # bỏ cả ô và mũi tên của mã không vẽ (TJS)
        small -= set(keep_tops)
        ngang = {q[6]: q[1:6] for q in geo.texts if q[0] == "Mark" and layer == "SKETCH-QC" and abs((q[5] + 45) % 360 - 45) > 1 and not (kinds and "Mark" not in kinds) and re.fullmatch(r"[0X]*[A-Z]{2,4}\d{3,5}", q[4].strip().upper())}   # mark của hình đã xoay
        if ngang:
            from .huong import ve_mark
            for top_, t_ in ngang.items():
                if top_ in small or any(norm_code(t_[3]).startswith(p) for p in SKIP_PREFIX) or allowed_codes is not None and norm_code(t_[3]) not in allowed_codes: continue
                ve_mark(self, [q for q in geo.segs if q[6] == top_], t_, T, scale, layer)
            small |= set(ngang)
        for kind, x1, y1, x2, y2, col, top in geo.segs:
            if kinds and kind not in kinds: continue
            if top in small: continue
            self.line(T(x1, y1), T(x2, y2), layer, color if color is not None else (col if col not in (0, 256) else 256))
        for kind, cx, cy, r, a0, a1, full, top in geo.arcs:
            if kinds and kind not in kinds: continue
            if top in small: continue
            c = T(cx, cy)
            if full: self.circle(c, r * scale, layer, color if color is not None else 256)
            else: self.arc(c, r * scale, a0, a1, layer, color if color is not None else 256)
        for kind, x, y, h, s, rot, top in geo.texts:
            if kinds and kind not in kinds: continue
            if top in small: continue
            if any(norm_code(s).startswith(p) for p in SKIP_PREFIX): continue
            if allowed_codes is not None and re.fullmatch(r"[0X]*[A-Z]{2,4}\d{3,5}", s.strip().upper()) and norm_code(s) not in allowed_codes: continue
            t = self.text(T(x, y), s, h * scale, 256, "ARIAL-QC", layer, rot, "LEFT")
            if kind == "Mark": t.dxf.width = 0.8      # chữ mark Tekla hẹp hơn Arial → ép bề rộng để nằm gọn trong ô

def _ver():
    try:
        from . import __version__ as v; return v
    except Exception: return "?"

def signature(model: SectionModel) -> str:
    return f"{len(model.rings)}v-{'nozzle' if model.complex else 'simple'}-OD{round(model.OD_top)}"

def load_adjust(model: SectionModel, out_dir: str, tpl_dir: str = None) -> dict:
    """Điều chỉnh của QC: ưu tiên file riêng của section, rồi đến mẫu theo chữ ký (section cùng kiểu)."""
    cands = [os.path.join(out_dir, f"SKETCH_{model.name.replace(' ', '_')}.adjust.json")]
    if tpl_dir: cands.append(os.path.join(tpl_dir, signature(model) + ".json"))
    for c in cands:
        if os.path.exists(c):
            try: return json.load(open(c, encoding="utf-8"))
            except Exception as ex: print("! adjust:", c, ex)
    return {}

def draw_section(model: SectionModel, out_dir: str, log=print, adj: dict = None, tpl_dir: str = None) -> dict:
    if adj is None: adj = load_adjust(model, out_dir, tpl_dir)
    sk = Sketch(adj); sk.tekla = tekla_dim_values(getattr(model, "sec_docs", []), {r.view_id for r in model.rings}); s = model.scale_sec; S = model.scale_ga
    secn = re.sub(r"\D", "", model.name) or model.name
    OD = model.OD_top; R = OD / 2; H = model.H
    rb, rt = model.rings[0], model.rings[-1]
    # ---------- 1. mặt cắt đáy / đỉnh (1:1), cách nhau
    gap = max(OD * 0.6, 2 * 1600 * max(1.0, s / 50) + 800)
    Cb = (0.0, 0.0); Ct = (OD + gap, 0.0)
    for ring, C, is_bot in ((rb, Cb, True), (rt, Ct, False)):
        src = (ring.r["center"][0] / s, ring.r["center"][1] / s)
        kinds = ("Part", "Mark")   # bỏ nét trục/lưới Tekla (kind Line) không liên quan phép đo
        sk.copy_geo(ring.geo, s, src, C, "SKETCH-QC", None, kinds, skip_small_mm=600, allowed_codes=model.codes_all, skip_tops=getattr(ring, "hide_main" if is_bot else "hide_top", ()))
        sk.text((C[0], C[1] - R - 1400), (f"MẶT CẮT BOTTOM {ring.view_num}-{ring.view_num} – ĐO ID LANDING BAR A1~A4 – 1:1" if is_bot else f"MẶT CẮT TOP {ring.view_num}-{ring.view_num} – ĐO OD A5~A8 – 1:1"), 200, 1)
        # số độ 8 hướng
        for a in range(0, 360, 45): sk.text(ang_pt(C, R + 450, a), f"{a}°", 125)
    # A1–A4 : ID landing bar đáy
    rin = model.ID_bot_lb / 2
    for i, a in enumerate((0, 45, 90, 135)):
        p1 = ang_pt(Cb, rin, a + 180); p2 = ang_pt(Cb, rin, a)
        tp = ang_pt(Cb, rin * 0.78, a)          # vị trí số dim (bên trong, lệch 1 phía)
        sk.dim_al(p1, p2, Cb, f"A{i+1}", tp)
        # nhãn sát số dim, lệch vuông góc 330
        m = math.radians(a + 90); px, py = -math.sin(m), math.cos(m)
        sk.label((tp[0] + px * 330, tp[1] + py * 330), f"A{i+1}")
    # A5–A8 : OD vỏ đỉnh
    for i, a in enumerate((0, 45, 90, 135)):
        p1 = ang_pt(Ct, R, a + 180); p2 = ang_pt(Ct, R, a)
        tp = ang_pt(Ct, R * 0.78, a)
        sk.dim_al(p1, p2, Ct, f"A{i+5}", tp)
        m = math.radians(a + 90); px, py = -math.sin(m), math.cos(m)
        sk.label((tp[0] + px * 330, tp[1] + py * 330), f"A{i+5}")
    # A19+ : nozzle / gối / chi tiết nhô ra — trên mặt cắt: tim → mặt bích, tim → mút ngoài, bề rộng thân, lệch tim
    app_rows = []; nA = [19]
    from .nozzle import ve as _nz_ve, danh_sach as _nz_danh_sach
    from . import coao as _coao
    from .huong import ve_khe as _ve_khe
    ca = model.coao = _coao.tim(model)        # thân ống có nhánh lớn → mẫu cổ áo, 2 hình chiếu đứng
    if ca: note("5 đo", f"CỔ ÁO: nhánh {ca['a']['nhanh']} OD {ca['od']:.0f} hướng {ca['goc']}°, tim → miệng {ca['L']:.1f}, qua thân {ca['qua_than']:.1f}, tim cách mặt trên landing bar {ca['tim_mat_tren']:.1f}")
    def nm_next():
        n = f"A{nA[0]}"; nA[0] += 1; return n
    if getattr(rb, "ho", None): _ve_khe(sk, rb, Cb, R, nm_next(), False, app_rows)
    if getattr(rt, "ho", None): _ve_khe(sk, rt, Ct, R, nm_next(), True, app_rows)
    from .tam_rieng import ve_khep as _ve_khep      # tấm khép: đo ở mặt cắt đáy hoặc đỉnh, mỗi tấm một lần
    for r_, C_ in ((rb, Cb), (rt, Ct)):
        if getattr(r_, "khep", None) and not (r_ is rt and getattr(rb, "khep", None)): _ve_khep(sk, r_, C_, nm_next, app_rows)
    # mỗi vành có nozzle/gối: TÁCH RIÊNG 1 mặt cắt (chép từ mặt cắt vành đó) để đo, không dim chồng lên hình A1~A8
    plan_ext_rings = [rb, rt] + [r_ for r_ in model.rings[1:-1] if any(a_.get("nhanh") for a_ in r_.apps)]      # vành giữa chỉ tách hình khi có ống nhánh
    plan_ext = {id(r_): 0.0 for r_ in plan_ext_rings}
    done = set(); app_figs = []
    Cl_x = Ct[0] + 3 * (OD + gap)
    for ring in plan_ext_rings:
        if id(ring) in done or not (ring.apps or getattr(ring, "nz", None)): continue
        done.add(id(ring))
        ext = max([a["reach"] for a in ring.apps] + [R]) - R + 1500
        exv = max([a["reach"] - R + 1500 for a in ring.apps if a["axis"] in ("+y", "-y")] + [1600 * max(1.0, s / 50) * 0.8])   # chiều đứng chỉ nới khi có nozzle 0°/180° → hình in to hơn
        C = (Cl_x + (len(app_figs) + 1) * (OD + gap + 3000), 0.0)
        src = (ring.r["center"][0] / s, ring.r["center"][1] / s)
        sk.copy_geo(ring.geo, s, src, C, "SKETCH-QC", None, ("Part", "Mark"), skip_small_mm=600, allowed_codes=[c_ for c_ in model.codes_all if norm_code(str(c_)) not in ring.bo_ma] if ring.bo_ma else model.codes_all,
                    skip_tops=ring.bo | getattr(ring, "bo_nhanh", set()) | {q_[6] for q_ in ring.geo.texts if q_[0] == "Mark" and (norm_code(q_[4]) in ring.bo_ma or model.co_ao_2 and norm_code(q_[4]).startswith("RSD"))}, keep_tops={t for a_ in ring.apps for t in a_["tops"]} | {t for n_ in ring.nz for t in n_["tops"]})
        for a in range(0, 360, 90): sk.text(ang_pt(C, R * 0.9, a + 4), f"{a}°", 125)
        sk.line((C[0] - R - 300, C[1]), (C[0] + R + 300, C[1]), color=8); sk.line((C[0], C[1] - R - 300), (C[0], C[1] + R + 300), color=8)
        marks = [(o["p"][0] - C[0], o["p"][1] - C[1], len(o["s"]) * o["h"] * 0.75, o["h"] * 1.6) for o in sk.scene if o["t"] == "text" and o.get("al") == "LEFT" and math.hypot(o["p"][0] - C[0], o["p"][1] - C[1]) < 2.5 * R]
        def vuong(x, y, w, h):   # ô (tâm x,y; w×h, tính từ tim) có đè ô mã tấm hay nhãn đã đặt không
            return any(abs(x - (mx + mw / 2)) < (w + mw) / 2 + 40 and abs(y - (my + mh * 0.3)) < (h + mh) / 2 + 40 for mx, my, mw, mh in marks)
        def dat(p, w=LAB_W, h=LAB_H): marks.append((p[0] - C[0] - w / 2, p[1] - C[1] - h * 0.3, w, h))
        def nhan(p, n):   # đặt nhãn, dời quanh vị trí muốn đặt tới khi không đè ô khác
            for dx_, dy_ in [(0, 0)] + [(i_ * 190 * u_, j_ * 190 * u_) for u_ in (1, 2, 3, 4) for i_, j_ in ((0, -1), (0, 1), (1, 0), (-1, 0), (1, -1), (1, 1), (-1, -1), (-1, 1))]:
                q = (p[0] + dx_, p[1] + dy_)
                if not vuong(q[0] - C[0], q[1] - C[1], LAB_W, LAB_H): break
            sk.label(q, n); dat(q)
        da_dat = []
        def ngoai(ax_, adl_, c0_, c1_):   # đường dim ngoài mút: dời ra tới khi không nằm sát đường dim khác cùng phía
            c0_, c1_ = min(c0_, c1_) - 250, max(c0_, c1_) + 250
            while any(q[0] == ax_ and abs(q[1] - adl_) < 280 and q[2] < c1_ and c0_ < q[3] for q in da_dat): adl_ += 60
            da_dat.append((ax_, adl_, c0_, c1_)); return adl_
        for ap in ring.apps:
            if ca and ap is ca["a"]:
                _coao.dat_ten(ca, nm_next); app_rows += _coao.dong(ca); plan_ext[id(ring)] = max(plan_ext[id(ring)], ap["reach"] - R); exv = max(exv, _coao.ve_mat_bang(sk, ca, C, R, nhan)); continue
            ax = ap["axis"]; horiz = ax in ("+x", "-x"); ang = 0 if horiz else 90
            P = lambda a, c: (C[0] + ac_xy(ax, a, c)[0], C[1] + ac_xy(ax, a, c)[1])
            kind = f"nozzle/gối rộng {ap['body_w']:.0f}" if ap["pipe"] else f"gối nhỏ rộng {ap['body_w']:.0f}"
            where = f"mặt cắt {ring.view_num}, {ap['angle']}°"
            plan_ext[id(ring)] = max(plan_ext[id(ring)], ap["reach"] - R)
            side = 1 if abs(ap["c1"]) >= abs(ap["c0"]) else -1         # đặt đường dim về phía cụm chiếm nhiều hơn
            if not horiz:    # nozzle/gối 0°/180°: đường dim đứng đặt về phía KHÔNG có cụm 90°/270° để số không đè nhau
                busy = {q["axis"] for q in ring.apps if q["axis"] in ("+x", "-x")}
                if len(busy) == 1:
                    want = "-x" if "+x" in busy else "+x"; side = 1 if (ac_xy(ax, 0, 1)[0] > 0) == (want == "+x") else -1
            cedge = ap["c1"] if side > 0 else ap["c0"]
            lv = 0
            for key, txt in (("face", "tim → mặt bích"), ("reach_dim", "tim → mặt ngoài cùng")):
                v = ap[key]
                if v is None: continue
                lv += 1; cdl = cedge + side * (350 + 400 * lv); n = nm_next()
                for _ in range(12):      # dời đường dim ra xa dần tới khi số dim không đè ô mã
                    q = ac_xy(ax, v / 2, cdl + side * 90)
                    if not vuong(q[0], q[1], *((520, 170) if horiz else (170, 520))): break
                    cdl += side * 200
                q = P(v / 2, cdl + side * 90); dat(q, *((520, 170) if horiz else (170, 520)))
                if key == "reach_dim" and ap.get("ghi"): sk.ghi[n] = ap["ghi"]
                sk.dim_lin(C, P(v, ap["offset"]), P(v / 2, cdl), ang, n)
                for a_ in [R * 0.55 + 350 * lv] + [R * k_ for k_ in (0.72, 0.36, 0.28, 0.2, 0.12, 0.8)]:
                    q = ac_xy(ax, a_, cdl + side * 230)
                    if not vuong(q[0], q[1], LAB_W, LAB_H): break
                q = P(a_, cdl + side * 230); sk.label(q, n); dat(q)
                app_rows.append([n, f"{txt} ({kind}, {where})", round(v, 1)])
            if ap["pipe"]:
                n = nm_next(); adl = ngoai(ax, ap["reach"] + 450, ap["b0"], ap["b1"])
                sk.dim_lin(P(ap["a_body"], ap["b0"]), P(ap["a_body"], ap["b1"]), P(adl, 0), 90 - ang, n)
                nhan(P(adl + 330, (ap["b0"] + ap["b1"]) / 2 - 250), n)
                app_rows.append([n, f"Bề rộng (đường kính) thân ({kind}, {where}); tim thân lệch trục {ap['offset']:+.1f}", round(ap["body_w"], 1)])
            if abs(ap["offset"]) >= 50:
                n = nm_next(); adl = ngoai(ax, ap["reach"] + 450, 0, ap["offset"])
                sk.dim_lin(C, P(ap["reach"], ap["offset"]), P(adl, 0), 90 - ang, n)
                nhan(P(adl + 330, ap["offset"] / 2), n)
                app_rows.append([n, f"Lệch tim so với trục {ap['angle']}° ({kind}, {where})", round(abs(ap["offset"]), 1)])
        if ring.nz: _nz_ve(sk, ring, C, s, nm_next, app_rows, vuong, dat, OD / 2)
        exv = max([exv] + [q[1] - R + 750 for q in da_dat if q[0] in ("+y", "-y")]); ext = max([ext] + [q[1] - R + 750 for q in da_dat if q[0] in ("+x", "-x")])      # tiêu đề và tờ in nằm ngoài mọi đường dim
        sk.text((C[0], C[1] - R - exv - 300), f"MẶT CẮT NOZZLE/GỐI {ring.view_num}-{ring.view_num} (đo từ tim) – 1:1", 200, 1)
        app_figs.append((ring, C, ext, exv))
    # chu vi
    def ghi(r, od):   # OD có ghi trên bản vẽ (ghi chú hoặc dim) thì tính theo số ghi; không ghi thì bỏ sai số dây cung dưới 0.2 mm
        c = [v for v in [r.r.get("od_note")] + list(sk.tekla) if v and abs(v - od) <= 1.0]
        return c[0] if c else float(round(od)) if abs(od - round(od)) <= 0.2 else od
    od9, od10 = ghi(rb, model.OD_bot), ghi(rt, OD)
    C9 = math.pi * od9; C10 = math.pi * od10; model.C9, model.C10 = C9, C10
    sk.text((Cb[0], Cb[1] - R - 1800), f"A9 – CIRCUMFERENCE (BOTTOM OD {od9:g}) = {C9:.0f} mm", 150)
    sk.text((Ct[0], Ct[1] - R - 1800), f"A10 – CIRCUMFERENCE (TOP OD {od10:g}) = {C10:.0f} mm", 150)
    sk.json["dims"] += [{"name": "A9", "value": round(C9, 1)}, {"name": "A10", "value": round(C10, 1)}]
    # ---------- 2. hình chiếu đứng từ GA (1:1), đặt phía trên
    ex0 = (Cb[0] + Ct[0]) / 2 - OD / 2;  ey0 = R + 4000   # góc trái đáy hình chiếu
    xl_ga, xr_ga = model.band_x; yb, yt = model.yb_ga * S, model.yt_ga * S
    T = lambda x, y: (ex0 + (x * S - xl_ga), ey0 + (y * S - yb))
    el = getattr(model, "app_elev", [])
    extL = max([e["reach"] - R for e in el if e["axis"] == "-x"] + [0]); extR = max([e["reach"] - R for e in el if e["axis"] == "+x"] + [0])
    lbm = max(max([r_.r.get("lb_out", 0) for r_ in model.rings] + [0]) - R, 0) + 60   # giữ landing bar (nhô ra ngoài vỏ) trên hình chiếu đứng
    for kind, gx1, gy1, gx2, gy2, col, *t_ in model.ga['geo'].segs:
        if t_ and t_[0] in model.bo_ga: continue
        X1, Y1 = gx1 * S, gy1 * S; X2, Y2 = gx2 * S, gy2 * S
        if min(X1, X2) < xl_ga - lbm - extL or max(X1, X2) > xr_ga + lbm + extR or min(Y1, Y2) < yb - 60 or max(Y1, Y2) > yt + 5: continue
        sk.line(T(gx1, gy1), T(gx2, gy2), "SKETCH-QC", col if col not in (0, 256) else 256)
    for kind, ax_, ay_, r_, a0_, a1_, full_, t_ in model.ga['geo'].arcs:      # cung và vòng tròn nguyên trên GA cũng là nét cấu kiện
        if t_ in model.bo_ga: continue
        Q = [(ax_ + r_, ay_), (ax_ - r_, ay_), (ax_, ay_ + r_), (ax_, ay_ - r_)] if full_ else [(ax_ + r_ * math.cos(math.radians(a0_ + k_ * ((a1_ - a0_) % 360) / 8)), ay_ + r_ * math.sin(math.radians(a0_ + k_ * ((a1_ - a0_) % 360) / 8))) for k_ in range(9)]
        if any(x_ * S < xl_ga - lbm - extL or x_ * S > xr_ga + lbm + extR or y_ * S < yb - 60 or y_ * S > yt + 5 for x_, y_ in Q): continue
        sk.circle(T(ax_, ay_), r_ * S) if full_ else sk.arc(T(ax_, ay_), r_ * S, a0_, a1_)
    xl, xr = ex0, ex0 + (xr_ga - xl_ga); y0, y2 = ey0, ey0 + H
    cx = (xl + xr) / 2
    n_el = 1   # GA chỉ có 1 hướng nhìn → gom 1 hình chiếu đứng, nhãn gộp 2 góc (hình B trước đây chỉ là bản chép của hình A)
    cnt_r = sum(1 for e in el if e['axis'] == '+x'); cnt_l = sum(1 for e in el if e['axis'] == '-x')
    shiftB = OD + 5000 + (1900 + extR + 600 * cnt_r if cnt_r else 0)
    elev_ext = (0, 0)
    views = [(0, xl, xr)] if n_el == 1 else [(0, xl, xr), (shiftB, xl + shiftB, xr + shiftB)]
    if n_el == 2:  # chép thêm 1 bản
        for kind, gx1, gy1, gx2, gy2, col, *_ in model.ga['geo'].segs:
            X1, Y1 = gx1 * S, gy1 * S; X2, Y2 = gx2 * S, gy2 * S
            if min(X1, X2) < xl_ga - 50 or max(X1, X2) > xr_ga + 50 or min(Y1, Y2) < yb - 60 or max(Y1, Y2) > yt + 60: continue
            a, b = T(gx1, gy1), T(gx2, gy2); sk.line((a[0] + shiftB, a[1]), (b[0] + shiftB, b[1]), "SKETCH-QC", col if col not in (0, 256) else 256)
    for k, (dxv, vl, vr) in enumerate(views):
        vcx = (vl + vr) / 2
        # vết cắt BOTTOM/TOP: vị trí và hướng nhìn lấy từ SectionMark trên GA, chỉ vẽ khi nằm đúng trong thân section
        for nm_ in dict.fromkeys(str(r_.view_num) for r_ in model.rings):
            hs_ = [(a_[1] * S - yb, u_) for n_, a_, b_, u_ in model.ga.get("cuts", []) if n_ == nm_ and abs(a_[1] - b_[1]) < 1e-2 and 0 < a_[1] * S - yb < H and min(a_[0], b_[0]) * S < xr_ga and max(a_[0], b_[0]) * S > xl_ga]
            if len({round(h_) for h_, _ in hs_}) == 1: sk.cat((vl - 330, y0 + hs_[0][0]), (vr + 330, y0 + hs_[0][0]), hs_[0][1], nm_)
            else: note("5 đo", f"không vẽ vết cắt {nm_}: GA có {len(hs_)} ký hiệu trong thân section")
        sk.line((vcx, y0 - 350), (vcx, y2 + 350), color=8)      # đường tim hình chiếu đứng
        # cao tổng
        if ca:       # hình A nhìn ngang: một bên là phía nhánh, bên kia là phía đối diện
            sg_ = next((-1 if e["axis"] == "-x" else 1 for e in el if e.get("nhanh") == ca["a"]["nhanh"]), 1); gT, gP = (ca["goc"], ca["doi"]) if sg_ < 0 else (ca["doi"], ca["goc"])
        xa_ = (extL if sg_ < 0 else 0, extR if sg_ > 0 else 0) if ca else (0, 0)       # đường cao tổng nằm ngoài miệng nhánh
        soA = {0: ("A11", "A15"), 90: ("A12", "A16"), 180: ("A13", "A17"), 270: ("A14", "A18")}
        sk.dim_lin((vl, y0), (vl, y2), (vl - 800 - xa_[0], y0), 90, soA[gT][0] if ca else "A11" if k == 0 else "A12")
        sk.dim_lin((vr, y0), (vr, y2), (vr + 800 + xa_[1], y0), 90, soA[gP][0] if ca else "A13" if k == 0 else "A14")
        if ca:
            sk.label((vl - 800 - 750 - xa_[0], (y0 + y2) / 2), soA[gT][0], gT); sk.label((vr + 800 + 750 + xa_[1], (y0 + y2) / 2), soA[gP][0], gP)
        elif n_el == 1:
            sk.stack((vl - 800 - 750, (y0 + y2) / 2), [("A11", 0), ("A12", 90)])
            sk.stack((vr + 800 + 750, (y0 + y2) / 2), [("A13", 180), ("A14", 270)])
        else:
            sk.label((vl - 800 - 750, (y0 + y2) / 2), "A11" if k == 0 else "A12", 0 if k == 0 else 90)
            sk.label((vr + 800 + 750, (y0 + y2) / 2), "A13" if k == 0 else "A14", 180 if k == 0 else 270)
        # chéo X từ mép trong landing bar
        dL = ((vcx + rin, y0), (vl, y2)); dR = ((vcx - rin, y0), (vr, y2))
        q = lambda p, qq, t: (p[0] + (qq[0] - p[0]) * t, p[1] + (qq[1] - p[1]) * t)
        sk.dim_al(dL[0], dL[1], dL[1], soA[gT][1] if ca else "A15" if k == 0 else "A16", q(dL[1], dL[0], 0.25))
        sk.dim_al(dR[0], dR[1], dR[1], soA[gP][1] if ca else "A17" if k == 0 else "A18", q(dR[1], dR[0], 0.25))
        tL = q(dL[1], dL[0], 0.25); tR = q(dR[1], dR[0], 0.25)
        if ca:
            sk.label((tL[0] + 650, tL[1] + 600), soA[gT][1], gT); sk.label((tR[0] - 650, tR[1] + 600), soA[gP][1], gP)
        elif n_el == 1:
            sk.stack((tL[0] + 650, tL[1] + 600), [("A15", 0), ("A16", 90)])
            sk.stack((tR[0] - 650, tR[1] + 600), [("A17", 180), ("A18", 270)])
        else:
            sk.label((tL[0] + 650, tL[1] + 600), "A15" if k == 0 else "A16", 0 if k == 0 else 90)
            sk.label((tR[0] - 650, tR[1] + 600), "A17" if k == 0 else "A18", 180 if k == 0 else 270)
        fronts = getattr(model, "app_front", [])
        from . import side as _side
        sv = _side.find(model, getattr(model, "sec_docs", None)) if k == 0 else None; model.side = sv
        if sv:      # có hình cạnh → mọi cao độ nozzle/gối đo ở đó, hình A chỉ giữ A11~A18
            hc = [f["hc"] for f in fronts if f.get("hc") is not None and f["angle"] == sv["pot"]["angle"]]
            sv["front_h"] = hc[0] if len(hc) == 1 else None
        if k == 0 and (el or fronts) and not sv:   # cao tim nozzle/gối tính từ đáy landing bar
            cnt = {"-x": 0, "+x": 0}
            for f in [q for q in fronts if q.get("hc") is not None]:
                cnt["-x"] += 1; xdl = vl - (1900 + extL + 600 * cnt["-x"]); n = nm_next(); h = f["hc"]
                sk.dim_lin((vcx + f["x0"], y0), (vcx + f["x0"], y0 + h), (xdl, y0), 90, n); sk.label((xdl + 190, y0 + h / 2), n)
                app_rows.append([n, f"Cao tim bình/nozzle Ø{f['body_w']:.0f} hướng {f['angle']}° từ đáy landing bar", round(h, 1)])
            for f in [q for q in fronts if q.get("hc") is None]:               # gối quay mặt về người nhìn: cao mép dưới và mép trên gối
                for key, txt in (("lo", "mép dưới"), ("hi", "mép trên")):
                    cnt["-x"] += 1; xdl = vl - (1900 + extL + 600 * cnt["-x"]); n = nm_next(); h = f[key]
                    px = vcx + f["x0"]
                    sk.dim_lin((px, y0), (px, y0 + h), (xdl, y0), 90, n)
                    sk.label((xdl + 190, y0 + h / 2), n)
                    app_rows.append([n, f"Cao {txt} gối từ đáy landing bar (gối {f['angle']}°, cao gối {f['hi']-f['lo']:.0f}, tim gối {(f['lo']+f['hi'])/2:.0f})", round(h, 1)])
            for e in el:
                if ca and e.get("nhanh") == ca["a"]["nhanh"]: _coao.ve_chu_vi(sk, ca, vcx, vr, y0, sg_, e["reach"]); continue      # cao độ nhánh đo ở hình B
                sgn = -1 if e["axis"] == "-x" else 1; cnt[e["axis"]] += 1
                edge = vl if sgn < 0 else vr
                xdl = edge + sgn * (1900 + (extL if sgn < 0 else extR) + 600 * cnt[e["axis"]])
                n = nm_next(); h = e["height"]
                sk.dim_lin((edge + sgn * (e["reach"] - R), y0), (edge + sgn * (e["reach"] - R), y0 + h), (xdl, y0), 90, n)
                sk.label((xdl + 190, y0 + h / 2), n)
                kind = f"nozzle/gối cao {e['body_w']:.0f}" if e["pipe"] else "gối nhỏ"
                app_rows.append([n, f"Cao tim từ đáy landing bar ({kind}, tim → mút {e['reach']:.1f}" + (f", {e['angle']}°" if e["angle"] is not None else "") + ")", round(h, 1)])
            if ca: cnt["-x" if sg_ < 0 else "+x"] = max(1, cnt["-x" if sg_ < 0 else "+x"])
            elev_ext = (1900 + extL + 600 * cnt["-x"] + 500 if cnt["-x"] else 0, 1900 + extR + 600 * cnt["+x"] + 500 if cnt["+x"] else 0)
        sk.text((vcx, y0 - 900), "HÌNH CHIẾU ĐỨNG" + ("" if n_el == 1 else (" A (0°/180°)" if k == 0 else " B (90°/270°)")), 200, 1)
    if getattr(model, "side", None):
        from . import side as _side
        oxB = xr + extR + 2600 + model.side["pot"]["reach"] + 6500; eB = _side.draw(sk, model.side, model, oxB, y0, nm_next, app_rows); model.side_fig = (oxB - eB[0], y0 - 1400, oxB + eB[1], y0 + H + 900)
    if ca: model.fig_b = _coao.ve_hinh_b(sk, ca, model, xr + 6500 + max(r_.r.get("lb_out", 0) for r_ in model.rings) + (elev_ext[1] if elev_ext else 0), y0)
    fl = getattr(model, "flash", None); fl_figs = []; nE = nA[0]
    if fl:
        from . import flash as _fl
        fl_figs = _fl.ve(sk, fl, model, Cl_x + (len(app_figs) + 1) * (OD + gap + 3000) + R, nm_next, app_rows)
    # ---------- 3. PLUMB / LEVEL riêng
    def circ_fig(c, title, pts, sub):
        sk.arc(c, R, 45, 135, color=1); sk.arc(c, R, 135, 270, color=6); sk.arc(c, R, 270, 45, color=4)
        for nm, a in pts:
            sk.line(c, ang_pt(c, R - 330 - 160, a)); sk.line(ang_pt(c, R - 330 + 160, a), ang_pt(c, R, a))   # chừa chỗ cho chữ P/L
            sk.text(ang_pt(c, R + 420, a), f"{a}°", 130); sk.text(ang_pt(c, R - 330, a), nm, 120, 7)
            sk.json["points"].append({"name": nm, "angle": a, "fig": title})
        sk.text((c[0], c[1] - R - 1100), title, 260, 7); sk.text((c[0], c[1] + R + 1000), sub, min(200, (2 * R + 2000) / (0.62 * len(sub))), 1)
    Cp = (Ct[0] + OD + gap, 0.0); Cl = (Cp[0] + OD + gap, 0.0)
    circ_fig(Cp, "PLUMB", [("P1", 0), ("P2", 90), ("P3", 180), ("P4", 270)], f"{model.name} – PLUMB P1~P4, độ thẳng đứng trên H = {H:.0f}")
    circ_fig(Cl, "LEVEL", [(f"L{i+1}", i * 45) for i in range(8)], f"{model.name} – LEVEL L1~L8, đỉnh tấm vành {rt.view_num}")
    # ---------- 4. Tekla gốc tham chiếu (layer TEKLA-GOC) phía trên hình chiếu
    yref = ey0 + H + R + 5000
    for ring, X in ((rb, Cb[0]), (rt, Ct[0])):
        src = (ring.r["center"][0] / s, ring.r["center"][1] / s)
        sk.copy_geo(ring.geo, s, src, (X, yref), "TEKLA-GOC", 8)
        sk.text((X, yref - R - 1600), f"MẶT CẮT {ring.view_num} – TEKLA GỐC (THAM CHIẾU, KHÔNG ĐO)", 220, 8, layer="TEKLA-GOC")
    # ---------- kiểm chứng chéo (trước khi ghi tiêu đề/cảnh báo lên bản vẽ)
    ev = cross_check(model, getattr(model, "items", []))
    for r_ in model.rings:
        if getattr(r_, "inferred", None):
            ev.append({"name": f"Mặt cắt của vành {r_.codes[0]}~{r_.codes[-1][-4:]}", "value": f"mặt cắt {r_.view_num}", "source": "suy ra", "check": "mark TED trên tờ mặt cắt", "check_value": "không ghi", "ok": False, "note": r_.inferred + " – QC xác nhận"})
    if getattr(model, "side", None):
        fh = model.side.get("front_h"); v_ = model.side["pot_h"]
        ev.append({"name": "Cao tim bình/nozzle 0°/180°", "value": round(v_, 1), "source": f"hình cạnh {model.side['title'][1]}", "check": "GA chính (nhìn chính diện)", "check_value": round(fh, 1) if fh is not None else None, "ok": abs(fh - v_) <= 5 if fh is not None else None, "note": ""})
    if fl:
        ev += _fl.bang_chung(fl, model); model.warnings = [w for w in model.warnings if not (w.startswith("Có chi tiết ngoài vỏ") and {norm_code(str(o["code"])) for o in model.others} <= {fl["ma"]}) and not (w.startswith("Vành giữa có nozzle/gối") and not any(r_.apps for r_ in model.rings[1:-1]))]
        model.warnings.append(f"Flash bell {fl['ma']} đo theo một mẫu đã chốt; QC duyệt lần đầu cho loại này")
    for r_ in model.rings:
        h_ = getattr(r_, "ho", None)
        if h_: ev.append({"name": f"Vành hở (mặt cắt {r_.view_num})", "value": f"{h_['a0']:.1f}°~{h_['a1']:.1f}°", "source": "tấm khép " + h_["ma"], "check": "checklist của section", "check_value": "không có", "ok": False, "note": "đường kính và chu vi qua khe hở chỉ đo được sau khi lắp tấm khép"})
        g_ = GOC.get(r_.view_id)
        if g_ and g_[1] == "guong": ev.append({"name": f"Góc trên mặt cắt {r_.view_num}", "value": "góc chạy cùng chiều kim đồng hồ", "source": "chữ 0°/90°/180°/270° trên bản vẽ", "check": "quy ước ngược chiều kim đồng hồ", "check_value": "ngược", "ok": False, "note": "bản vẽ vẽ gương, góc trên sketch có thể đảo 90° và 270° – QC xác nhận"})
    if rb.r.get("lb_alt"):
        ev.append({"name": "Chọn vòng landing bar đáy", "value": round(model.ID_bot_lb, 1), "source": f"mặt cắt {rb.view_num}", "check": "vòng khác cùng vắt qua vỏ", "check_value": ", ".join(f"{v:g}" for v in rb.r["lb_alt"]),
                   "ok": False, "note": "có nhiều vòng giống landing bar, QC đo lại ID"})
    co_v = {c_ for r_ in model.rings for c_ in r_.codes} | {f"TED{n_}" for b_ in getattr(model, "branch", None) or [] for n_ in range(int(re.sub(r"\D", "", b_.split("~")[0])), int(re.sub(r"\D", "", b_.split("~")[-1])) + 1)} | {q[0] for q in getattr(model, "nhanh", [])}
    sot = sorted({norm_code(str(i["code"])) for i in model.items if re.search(r"TED\d", str(i["code"]).upper())} - co_v)
    if sot: ev.append({"name": "Tấm vỏ chưa có trong sketch", "value": ", ".join(sot), "source": "checklist", "check": "nhãn vành trên hình GA đang dùng", "check_value": "không có", "ok": False, "note": "sketch CHƯA gồm các tấm này: chiều cao và đường chéo chỉ tính phần đã thấy, QC không dùng làm số tổng"})
    for ma_, od_, do_, h_ in getattr(model, "nhanh", []):
        ev.append({"name": f"Ống nhánh {ma_}", "value": round(do_, 1) if do_ else None, "source": "tấm nhánh trên mặt cắt", "check": "hộp bao tấm cổ áo trên GA" if "~" in ma_ else "OD trong profile checklist", "check_value": od_, "ok": bool(do_) and h_ is not None and abs(do_ - od_) <= 2,
                   "note": "" if do_ and h_ is not None else "chưa thấy đủ nhánh trên mặt cắt và GA, QC đo bổ sung"})
    co_ = {q[0] for q in getattr(model, "nhanh", []) if q[2] and q[3] is not None}; vo_ = {norm_code(str(i["code"])) for i in model.items if re.match(r"PL", str(i.get("profile") or "").upper())}
    con_ = [b_ for b_ in getattr(model, "branch", None) or [] if not all(c_ in co_ or c_ in vo_ and co_ for c_ in (f"TED{n_}" for n_ in range(int(re.sub(r"\D", "", b_.split("~")[0])), int(re.sub(r"\D", "", b_.split("~")[-1])) + 1)))]
    c2_ = getattr(model, "co_ao_2", None); con_ = [b_ for b_ in con_ if b_ not in (getattr(model, "khep", None) or []) and not (c2_ and b_ == c2_["ten"] and ca)]
    if c2_:
        if ca: model.warnings.append("Cổ áo 2 nửa đo theo mẫu cổ áo đã chốt, số khớp giữa mặt cắt và GA; QC duyệt lần đầu cho loại này")
        ev.append({"name": f"Độ vươn cổ áo {c2_['ten']}", "value": c2_["vuon"][0], "source": "tấm cổ áo trên mặt cắt", "check": "hộp bao tấm cổ áo trên GA", "check_value": c2_["vuon"][1], "ok": abs(c2_["vuon"][0] - c2_["vuon"][1]) <= 1.0, "note": "đo tới mép tấm cổ áo, chưa kể ống riser nối tiếp"})
    if c2_ and ca or getattr(model, "khep", None): model.warnings = [w for w in model.warnings if "thuộc nhánh, CHƯA được đo" not in w or con_]
    for b_ in getattr(model, "khep", None) or []: ev.append({"name": f"Tấm khép {b_}", "value": "nằm trên mặt vỏ", "source": "mũi tên mã trên mặt cắt", "check": "", "check_value": None, "ok": None, "note": "đo dây cung giữa hai mép đứng"})
    if con_:   # section có nhánh riser chưa đo → luôn CẦN SOÁT
        ev.append({"name": "Nhánh riser", "value": ", ".join(con_), "source": "nhãn GA có mũi tên chỉ ra ngoài thân ống", "check": "mẫu đo nhánh", "check_value": "chưa có",
                   "ok": False, "note": "sketch mới đo thân ống A1–A18; nhánh riser/manhole chưa được đo"})
    if ca:
        model.warnings = [w for w in model.warnings if "thuộc nhánh, CHƯA được đo" not in w and not w.startswith("Vành giữa có nozzle/gối (mặt cắt " + str(ca["r"].view_num) + ")")]
        if not ca.get("hinh"): model.warnings.append("Hình B (nhìn vào miệng nhánh) đang dựng từ số đo, chưa có đường viền tấm cổ áo – nạp thêm tờ GA có hình nhìn thẳng vào miệng nhánh để app chép nét Tekla")
    # đường chéo: tính lại bằng Pythagoras từ ID landing bar, OD đỉnh và chiều cao (độc lập với toạ độ vẽ)
    dg = math.hypot(model.H, (model.ID_bot_lb + OD) / 2)
    ev.append({"name": "Đường chéo A15~A18", "value": round(model.diag, 1), "source": "2 điểm góc trên hình chiếu", "check": "Pythagoras từ ID landing bar, OD, chiều cao",
               "check_value": round(dg, 1), "ok": abs(model.diag - dg) <= 1.0, "note": ""})
    # dim Tekla có sẵn trên các mặt cắt của section: số nào trùng giá trị (±1 mm) thì ghi lại làm nguồn kiểm
    tk = sk.tekla
    if sk.khoa:
        ev.append({"name": "Số ghi theo bản vẽ", "value": len(sk.khoa), "source": "dim Tekla", "check": "đo trên hình", "check_value": None, "ok": None,
                   "note": "; ".join(f"{n}: hình {v:g}, bản vẽ ghi {t}" for n, v, t in dict.fromkeys(sk.khoa))})
    if tk:
        nm = 0; miss = []
        for d_ in sk.json["dims"]:
            if "p1" not in d_: continue
            hit = min(tk, key=lambda t: abs(t - d_["value"]))
            if abs(hit - d_["value"]) <= 1.0: d_["tekla"] = hit; nm += 1
            else: d_["tekla"] = None; miss.append(d_["name"])
        tot = nm + len(miss)
        ev.append({"name": "Dim Tekla trùng giá trị", "value": nm, "source": f"{tot} số đo có vị trí trên sketch", "check": f"{len(tk)} dim Tekla trên mặt cắt " + "+".join(r.view_num for r in model.rings),
                   "check_value": tot, "ok": None, "note": ("chưa có dim Tekla trùng: " + ", ".join(miss[:8]) + ("…" if len(miss) > 8 else "")) if miss else "mọi số đều có dim Tekla trùng"})
    bad_ev = [e for e in ev if e["ok"] is False]
    for ln in evidence_lines(ev): log(ln)
    if bad_ev: model.warnings.insert(0, "CẦN SOÁT – kiểm chứng chéo lệch: " + "; ".join(f"{e['name']} {e['value']} ≠ {e['check_value']}" for e in bad_ev))
    # ---------- 5. tiêu đề
    codes = ", ".join(c for r in model.rings for c in r.codes)
    title = (("" if not bad_ev else "CẦN SOÁT (kiểm chứng chéo lệch) | ") + f"{model.name} = MẶT CẮT BOTTOM {rb.view_num} + TOP {rt.view_num} | {codes} | TỈ LỆ 1:1 | "
             f"A1~A4 ID landing bar đáy ({model.ID_bot_lb:.1f}), A5~A8 OD đỉnh ({OD:.1f}), A9/A10 chu vi, "
             f"A11~A14 cao tổng {H:.0f} tại 0/90/180/270°, A15~A18 chéo {model.diag:.0f} | 0° = đỉnh hình, ngược chiều kim đồng hồ | TJS bỏ | Sketch QC v{_ver()}")
    mt = sk.msp.add_mtext(title, dxfattribs={"layer": "SKETCH-QC", "color": 1, "char_height": 160, "width": 3 * OD + 2 * gap, "style": "ARIAL-BOLD"})
    mt.set_location((Cb[0] - R, yref + R + 1500))
    guide = ("QC VẼ THÊM ĐIỂM ĐO: DIM (style SKETCH-QC đã hiện hành, 1 đơn vị = 1 mm, không đổi DIMSCALE/DIMLFAC) → chèn block NHAN_QC (1 ô) "
             "hoặc NHAN_QC_GOC (tên | góc) bằng lệnh INSERT, tỷ lệ 1, đặt sát số dim; đánh số tiếp A19, A20… Không scale hình.")
    sk.msp.add_mtext(guide, dxfattribs={"layer": "SKETCH-QC", "color": 3, "char_height": 140, "width": 3 * OD}).set_location((Cb[0] - R, -R - 2200))
    for w in model.warnings:
        sk.msp.add_mtext("! " + w, dxfattribs={"layer": "SKETCH-QC", "color": 2, "char_height": 140, "width": 3 * OD}).set_location((Cb[0] - R, -R - 3200 - 400 * model.warnings.index(w)))
    # ---------- điểm đo QC thêm (từ web/mẫu): {"name","p1","p2","tp","ang","desc"}
    extra_rows = []
    for d_ in adj.get("dims", []):
        try:
            p1 = tuple(d_["p1"]); p2 = tuple(d_["p2"]); tp = tuple(d_["tp"]) if d_.get("tp") else None
            if any(d_["name"] == r_[0] for r_ in app_rows + extra_rows): d_ = dict(d_, name=nm_next())   # tránh trùng tên với điểm tự dim
            sk.dim_al(p1, p2, p2, d_["name"], tp)
            lp = d_.get("lp") or [(p1[0] + p2[0]) / 2 + 500, (p1[1] + p2[1]) / 2 + 400]
            sk.label(tuple(lp), d_["name"], d_.get("ang"))
            extra_rows.append([d_["name"], d_.get("desc", "Điểm đo QC thêm"), round(math.dist(p1, p2), 1)])
        except Exception as ex: log(f"! điểm đo thêm {d_}: {ex}")
    # ---------- vùng từng hình (để xuất PDF từng mặt cắt)
    ex_r = xr + (shiftB if n_el == 2 else 0)
    px_b = px_t = 0; mg = 1600 * max(1.0, s / 50)      # mặt cắt tỷ lệ lớn hơn 1:50 thì ô mark to hơn → nới lề trang
    figs = [(f"{model.name} - MAT CAT BOTTOM ({rb.view_num}) - ID LANDING BAR A1~A4", Cb[0] - R - mg, -R - 2100, Cb[0] + R + mg, R + mg * 0.6),
            (f"{model.name} - MAT CAT TOP ({rt.view_num}) - OD A5~A8", Ct[0] - R - mg, -R - 2100, Ct[0] + R + mg, R + mg * 0.6),
            (f"{model.name} - HINH CHIEU DUNG - A11~A18" + (f"~A{nE-1}" if nE > 19 else ""), xl - 2600 - elev_ext[0], y0 - (1500 if ca else 1300), ex_r + 2600 + (elev_ext[1] if n_el == 1 else 0), y2 + 1300),
            (f"{model.name} - PLUMB / LEVEL", Cp[0] - R - 1100, -R - 1600, Cl[0] + R + 1100, R + 1500)]
    if ca: figs.insert(3, (f"{model.name} - ELEVATION B - BRANCH MOUTH", *model.fig_b))
    if getattr(model, "side", None): figs.insert(3, (f"{model.name} - HINH CHIEU DUNG B (NHIN CANH) - CAO DO", *model.side_fig))
    for ring, C, ext, exv in app_figs:
        figs.insert(2, (f"{model.name} - MAT CAT NOZZLE-GOI VANH {ring.view_num} - A19+", C[0] - R - ext - 300, -R - exv - 600, C[0] + R + ext + 300, R + exv + 100))
    figs[3 + len(app_figs):3 + len(app_figs)] = fl_figs
    from .nozzle import trai_phang
    ten_c = {g_.group(1): r_[0] for r_ in app_rows if (g_ := re.match(r"([A-Z]\d+[A-Z]?): cung", str(r_[1])))}
    for ax_, *h_ in trai_phang(sk, model, max(f_[3] for f_ in figs) + 4000, -R, ten_c): figs.insert(2 + len(app_figs), (f"{model.name} - NOZZLES AT {ax_}° DEVELOPED VIEW - ARC ON SHELL OD", *h_))
    # ---------- tự kiểm: lỗi người dùng đã nhận xét không được lặp lại → không đạt thì KHÔNG xuất
    bad = self_check(sk, model, Cb, Ct, R, xl, xr, y0)
    if bad: raise ValueError("TỰ KIỂM KHÔNG ĐẠT, không xuất sketch: " + "; ".join(dict.fromkeys(bad)))
    log(f"  tự kiểm 13 nhóm lỗi đã nhận xét: đạt")
    # ---------- xuất
    os.makedirs(out_dir, exist_ok=True)
    base = os.path.join(out_dir, f"SKETCH_{model.name.replace(' ', '_')}")
    sheet_layouts(sk.doc, figs, [c for r in model.rings for c in r.codes], "Mặt cắt " + ", ".join(dict.fromkeys(str(r.view_num) for r in model.rings)) + " và GA", not bad_ev, log)
    sk.doc.saveas(base + ".dxf")
    data = {"section": model.name, "rings": [{"codes": r.codes, "view": r.view_num} for r in model.rings],
            "H": round(H, 1), "OD_top": round(OD, 2), "OD_bot": round(model.OD_bot, 2), "ID_bot_lb": round(model.ID_bot_lb, 2),
            "diag": round(model.diag, 1), "circ_bot": round(C9, 1), "circ_top": round(C10, 1),
            "elevations": n_el, "complex": model.complex, "others": sorted({o["code"] for o in model.others}),
            "scale_sec": s, "scale_ga": S, "warnings": model.warnings,
            "rows": standard_rows(model) + app_rows + extra_rows, "appendage_dims": app_rows, "dims": sk.json["dims"], "signature": signature(model),
            "adjust_applied": bool(adj), "evidence": ev, "verified": not bad_ev, "nozzles": _nz_danh_sach(model)}
    json.dump(data, open(base + ".json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    json.dump({"section": model.name, "signature": signature(model), "units": "mm", "scene": sk.scene,
               "snap": snap_points(model, Cb, Ct, xl, xr, y0, y2)}, open(base + ".scene.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    svg_export(sk.doc, base + ".svg")
    pdf_export(sk.doc, base + ".pdf", figs, log)
    log(f"✓ {model.name}: H={H:.0f} OD={OD:.2f} IDlb={model.ID_bot_lb:.2f} chéo={model.diag:.0f} → {base}.dxf / .pdf / .json")
    return data

def snap_points(m: SectionModel, Cb, Ct, xl, xr, y0, y2):
    """Điểm bắt dính gợi ý cho web: tâm, 8 hướng trên ID lb / OD, 4 góc hình chiếu, tim"""
    pts = [{"n": "tâm đáy", "p": list(Cb)}, {"n": "tâm đỉnh", "p": list(Ct)}]
    for a in range(0, 360, 45):
        p = ang_pt(Cb, m.ID_bot_lb / 2, a); pts.append({"n": f"ID LB {a}°", "p": [round(p[0], 2), round(p[1], 2)]})
        p = ang_pt(Ct, m.OD_top / 2, a); pts.append({"n": f"OD {a}°", "p": [round(p[0], 2), round(p[1], 2)]})
    cx = (xl + xr) / 2
    for nm, p in (("góc đáy trái", (xl, y0)), ("góc đáy phải", (xr, y0)), ("góc đỉnh trái", (xl, y2)), ("góc đỉnh phải", (xr, y2)),
                  ("mép trong LB trái", (cx - m.ID_bot_lb / 2, y0)), ("mép trong LB phải", (cx + m.ID_bot_lb / 2, y0)), ("tim đáy", (cx, y0)), ("tim đỉnh", (cx, y2))):
        pts.append({"n": nm, "p": [round(p[0], 2), round(p[1], 2)]})
    return pts

def standard_rows(m: SectionModel):
    rows = []
    for i, a in enumerate((0, 45, 90, 135)): rows.append([f"A{i+1}", f"ID landing bar đáy, {a}°", round(m.ID_bot_lb, 1)])
    for i, a in enumerate((0, 45, 90, 135)): rows.append([f"A{i+5}", f"OD vỏ đỉnh, {a}°", round(m.OD_top, 1)])
    rows.append(["A9", "Chu vi đáy (OD)", round(getattr(m, "C9", math.pi * m.OD_bot), 1)]); rows.append(["A10", "Chu vi đỉnh (OD)", round(getattr(m, "C10", math.pi * m.OD_top), 1)])
    for i, a in enumerate((0, 90, 180, 270)): rows.append([f"A{i+11}", f"Cao tổng tại {a}°", round(m.H, 1)])
    for i, a in enumerate((0, 90, 180, 270)): rows.append([f"A{i+15}", f"Chéo mép trong LB → đỉnh đối diện, {a}°", round(m.diag, 1)])
    for i in range(4): rows.append([f"P{i+1}", f"PLUMB {i*90}°", ""])
    for i in range(8): rows.append([f"L{i+1}", f"LEVEL {i*45}°", ""])
    return rows

def svg_export(doc, path):
    """SVG + PNG xem nhanh (matplotlib backend của ezdxf)"""
    try:
        import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
        from ezdxf.addons.drawing import Frontend, RenderContext, config
        from ezdxf.addons.drawing.matplotlib import MatplotlibBackend
        fig = plt.figure(figsize=(30, 20)); ax = fig.add_axes([0, 0, 1, 1])
        cfg = config.Configuration(background_policy=config.BackgroundPolicy.WHITE, color_policy=config.ColorPolicy.COLOR, min_lineweight=0.4)
        Frontend(RenderContext(doc), MatplotlibBackend(ax), config=cfg).draw_layout(doc.modelspace(), finalize=True)
        fig.savefig(path, format="svg"); fig.savefig(path[:-4] + ".png", dpi=110); plt.close(fig)
    except Exception as ex:
        print("! SVG:", ex)

def pdf_export(doc, path, figs, log=print):
    """PDF A3 ngang, mỗi hình 1 tờ có khung tên, toàn bộ MÀU ĐEN. Danh sách tờ do sheet_layouts() tạo (dùng chung với Layout trong DXF)."""
    from . import khung
    try: khung.pdf(doc, path, getattr(doc, "_to_in", None) or khung.sheets(figs))
    except Exception as ex: log(f"! PDF: {ex}")

def sheet_layouts(doc, figs, codes=(), views="", ok=True, log=print):
    """gọi TRƯỚC khi lưu DXF: thêm Layout A3 cho từng hình"""
    from . import khung
    cs = sorted({norm_code(str(c)) for c in codes}); short = "" if not cs else cs[0] if len(cs) == 1 else f"{cs[0]}~{re.sub(r'[A-Z]+', '', cs[-1])}"
    figs, cut = khung.noi(doc, figs)
    if cut: raise ValueError("TỰ KIỂM KHÔNG ĐẠT, không xuất sketch: tờ in cắt mất mã " + ", ".join(sorted(set(cut))))
    doc._to_in = khung.sheets(figs, short, views, ok)
    try: khung.layouts(doc, doc._to_in)
    except Exception as ex: log(f"! Layout: {ex}")
    from . import tienganh, autocad_lenh
    for t in tienganh.dich(doc): log(f"! Chữ trên sketch chưa dịch sang tiếng Anh: {t[:90]}")
    autocad_lenh.cai(log)

def parse_sections(text: str):
    """'30, 29 31-33' -> ['SECTION 30','SECTION 29','SECTION 31','SECTION 32','SECTION 33']"""
    out = []
    for tok in re.split(r"[,\s;]+", text.strip().upper().replace("SECTION", " ")):
        if not tok: continue
        m = re.fullmatch(r"(\d+)-(\d+)", tok)
        if m: out += [f"SECTION {i}" for i in range(int(m.group(1)), int(m.group(2)) + 1)]
        else: out.append(f"SECTION {tok}")
    return list(dict.fromkeys(out))

# ----------------------------------------------------------------------------- kiểm chứng chéo (mỗi số đo chính ≥ 2 nguồn độc lập)
RHO = 7.85e-6   # kg/mm3
NOZ = None      # nozzle schedule đã nạp (phieu.doc_nozzle)
RULES = None      # quy tắc soi đang dùng (rules.load); app/CLI đặt trước khi chạy
TRACE = []        # các bước suy luận của section đang chạy
def rule(name):
    from . import rules as _r
    return (RULES or _r.DEFAULT).get(name, _r.DEFAULT.get(name))
BRANCH = []      # nhãn TED chỉ ra ngoài các vành thường (cổ áo 2 nửa, tấm khép, nhánh) của lần dựng hiện tại
GOC = {}      # view_id → (tên mặt cắt, kiểu góc, k) của lần dựng hiện tại (huong.dung_goc)
CUTS_GOC = []      # ký hiệu cắt trên MỌI hình GA của lần dựng hiện tại (hình chi tiết thường không có ký hiệu cắt)
def note(step: str, text: str): TRACE.append(f"{step} · {text}")

def tekla_dim_values(docs, view_ids) -> list:
    """Giá trị mm (số trong [ ] hoặc số thuần) của các StraightDimension Tekla thuộc các view cho trước."""
    out = []; vids = {str(v) for v in view_ids}
    for d_ in docs or []:
        for b in d_.blocks:
            if not b.name.startswith("StraightDimension"): continue
            if b.name.rsplit(" - ", 1)[-1].strip() not in vids: continue
            txt = [e.dxf.text.strip() for e in b if e.dxftype() == "TEXT"]
            br = [t for t in txt if re.fullmatch(r"\[\d+(\.\d+)?\]", t)]
            for t in br: out.append(float(t.strip("[]")))
            if not br and not any(("'" in t or '"' in t or "/" in t) for t in txt):
                out += [float(t) for t in txt if re.fullmatch(r"\d{2,6}(\.\d+)?", t)]
    return sorted(set(out))

def cross_check(model, pkl_items) -> list:
    """[{name, value, source, check, check_value, ok, note}] – ok=None nếu không có nguồn thứ 2."""
    ev = []
    def add(name, value, source, check, cval, tol, note=""):
        ok = None if cval is None else (abs(value - cval) <= tol if not isinstance(tol, tuple) else tol[0] <= value <= tol[1])
        ev.append({"name": name, "value": round(value, 1), "source": source, "check": check, "check_value": None if cval is None else round(cval, 1), "ok": ok, "note": note})
    rt, rb = model.rings[-1], model.rings[0]
    add("OD vỏ (top)", model.OD_top, f"cung tròn mặt cắt {rt.view_num}", "ghi chú O.D. trên mặt cắt" if rt.r.get("od_note") else "bề rộng vỏ trên GA",
        rt.r.get("od_note") or (model.band_x[1] - model.band_x[0]), 2.0)
    thk_pkl = next((int(m_.group(1)) for i in pkl_items for m_ in [re.search(r"PL\s*(\d+)\s*[xX]", i.get("profile") or "")] if m_ and re.search(r"TED\d", i["code"].upper())), None)
    add("Bề dày vỏ", rt.r["thk"], f"hiệu 2 bán kính mặt cắt {rt.view_num}", "PKL/checklist (PLxx)", thk_pkl, 1.0)
    rb_ = model.rings[0]; bk = sorted({round(a[3] * model.scale_sec, 1) for a in rb_.parts.arcs if a[0] == "Part" and rb_.r.get("lb_in") and abs(a[3] * model.scale_sec - rb_.r["lb_in"]) <= 3 and a[3] * model.scale_sec < rb_.r["shell_in"] - 5})
    if bk and math.floor(2 * bk[-1] + 0.5) != math.floor(model.ID_bot_lb + 0.5) and bk[-1] - bk[0] > 0.6:
        ev.append({"name": "ID landing bar: cung không cùng bán kính", "value": round(model.ID_bot_lb, 1), "source": "đo qua tâm ống", "check": "2 × bán kính cung lớn nhất", "check_value": round(2 * bk[-1], 1), "ok": False,
                   "note": f"Tekla vẽ vòng này bằng các cung R {bk[0]:g}~{bk[-1]:g}, tâm lệch nhau; hai cách đo khác nhau, QC chốt số ID"})
    if getattr(model, "khop_h", None) is False:
        lech_ = model.H - model.H_ct
        ev.append({"name": "Công thức chiều cao (tấm + landing bar)", "value": round(model.H, 1), "source": "hai đường vòng trên GA", "check": "tổng cao tấm + bề dày landing bar", "check_value": round(model.H_ct, 1),
                   "ok": None if model.dinh_lb and abs(lech_) <= 1 or abs(lech_) <= 3 or model.dinh_tam and abs(lech_ + 50) <= 2 else False,      # khe 50 mm: cách đo đã được người dùng duyệt
                   "note": f"lệch {lech_:+.0f} mm" + ("; đỉnh đo trùng mép dưới landing bar kế tiếp, có thể là khe hở lắp tại công trường" if model.dinh_lb else "; mép tấm trên GA thấy rõ nhưng KHÁC cao tấm trong checklist, cần kỹ thuật chốt số nào đúng" if model.dinh_tam else "; mức đỉnh trên GA chưa chắc") + ", QC xác nhận chiều cao"})
    exp = getattr(model, "H_exp", None)
    add("Chiều dài/cao section", model.H, "2 đường vòng trên GA", "tổng chiều cao tấm PKL, chưa kể landing bar", exp, (exp - 35, exp + max(60, 25 * len(model.rings))) if exp else 0)
    # khối lượng: vỏ tính từ hình học so với tổng khối lượng các tấm TED trong PKL (tấm có thể gồm cả landing bar hàn sẵn)
    w_pkl = [i.get("weight") for i in pkl_items if re.search(r"TED\d", i["code"].upper())]
    if w_pkl and all(w is not None for w in w_pkl):
        prof = {norm_code(i["code"]): plate_height(i.get("profile")) for i in pkl_items}
        shell = 0.0; lbw = 0.0; okh = True
        for r in model.rings:
            h = max([prof.get(c) or 0 for c in r.codes] or [0])
            if not h: okh = False; break
            shell += math.pi * (2 * r.r["shell_out"] - r.r["thk"]) * r.r["thk"] * h * RHO
            if r.r.get("lb_out"): lbw += math.pi * (r.r["lb_in"] + r.r["lb_out"]) * (r.r["lb_out"] - r.r["lb_in"]) * max(r.r["thk"], 14) * RHO
        if okh:
            tot = sum(w_pkl)
            add("Khối lượng tấm vỏ (kg)" if not getattr(model, "branch", None) and not getattr(model, "nhanh", None) else "Khối lượng tấm vỏ (tham khảo, thân có lỗ nhánh)", tot, "PKL/checklist (cột Weight)", "thép tính từ hình học (vỏ, cho phép + landing bar)", shell, (shell * 0.90, shell * 1.08 + lbw * 1.15),
                f"vỏ tính được {shell:.0f} kg, landing bar ước {lbw:.0f} kg")
            if "tham khảo" in ev[-1]["name"]: ev[-1]["ok"] = None
    return ev

def evidence_lines(ev) -> list:
    out = []
    for e in ev:
        mark = "✓" if e["ok"] else ("?" if e["ok"] is None else "✗ LỆCH")
        out.append(f"  kiểm chéo {mark} {e['name']}: {e['value']} ({e['source']})" + (f" ↔ {e['check_value']} ({e['check']})" if e["check_value"] is not None else " — chưa có nguồn thứ 2") + (f" [{e['note']}]" if e["note"] else ""))
    return out

# ----------------------------------------------------------------------------- tự kiểm trước khi xuất (các lỗi người dùng đã nhận xét – không được lặp lại)
def self_check(sk, model, Cb, Ct, R, vl, vr, y0) -> list:
    """Trả về danh sách lỗi. Mỗi mục ứng với 1 nhận xét của người dùng ngày 28/12/2026."""
    err = []; sc = sk.scene
    txt = [o for o in sc if o["t"] == "text"]; lab = {o["name"]: o for o in sc if o["t"] == "label"}
    # 1. số dim không quay ngược: p1 → p2 luôn hướng sang phải (hoặc lên nếu thẳng đứng)
    for o in sc:
        if o["t"] == "dim" and o["k"] == "al":
            (x1, y1), (x2, y2) = o["p1"], o["p2"]
            if x2 < x1 - 1e-6 or (abs(x2 - x1) <= 1e-6 and y2 < y1): err.append(f"số dim {o['name']} quay ngược")
    # 2. chữ mark nằm gọn trong ô (ép bề rộng 0.8)
    for e in sk.msp.query("TEXT"):
        if e.dxf.layer == "SKETCH-QC" and e.dxf.style == "ARIAL-QC" and re.fullmatch(r"[0X\d]*[A-Z]{2,4}\d{3,5}", e.dxf.text.strip().upper()) and e.dxf.get("width", 1.0) > 0.81:
            err.append(f"chữ mark {e.dxf.text} chưa ép bề rộng (đè ô)"); break
    # 3. tiêu đề ghi rõ TOP / BOTTOM, đủ 2 mặt cắt
    if not any(o["s"].startswith("MẶT CẮT BOTTOM") for o in txt): err.append("thiếu tiêu đề MẶT CẮT BOTTOM")
    if not any(o["s"].startswith("MẶT CẮT TOP") for o in txt): err.append("thiếu tiêu đề MẶT CẮT TOP")
    # 4. mặt cắt TOP không có landing bar (không có cung đồng tâm lớn hơn OD)
    for o in sc:
        if o["t"] in ("arc", "circle") and o["l"] == "SKETCH-QC" and math.hypot(o["p"][0] - Ct[0], o["p"][1] - Ct[1]) < 50 and o["p"][2] > R + 5:
            err.append("mặt cắt TOP còn landing bar"); break
    # 5. không còn trục/lưới Tekla xiên đi qua tâm trên mặt cắt BOTTOM/TOP
    for C in (Cb, Ct):
        for o in sc:
            if o["t"] != "line" or o["l"] != "SKETCH-QC": continue
            x1, y1, x2, y2 = o["p"]; d1 = math.hypot(x1 - C[0], y1 - C[1]); d2 = math.hypot(x2 - C[0], y2 - C[1])
            if d1 > R + 150 and d2 > R + 150 and d1 < 2 * R and d2 < 2 * R and (x1 - C[0]) * (x2 - C[0]) + (y1 - C[1]) * (y2 - C[1]) < 0:
                L = math.hypot(x2 - x1, y2 - y1)
                if L > 1 and abs((x2 - x1) * (y1 - C[1]) - (x1 - C[0]) * (y2 - y1)) / L < 50: err.append("còn trục Tekla không liên quan trên mặt cắt"); break
    # 6. chỉ 1 hình chiếu đứng, nhãn gộp 2 góc; A1–A8 chỉ ô tên
    if sum(1 for o in txt if o["s"].startswith("HÌNH CHIẾU ĐỨNG") and "(nhìn cạnh" not in o["s"]) != 1: err.append("phải có đúng 1 hình chiếu đứng")
    for n in range(1, 9):
        if f"A{n}" not in lab: err.append(f"thiếu nhãn A{n}")
        elif lab[f"A{n}"]["ang"] is not None: err.append(f"nhãn A{n} không được có ô góc")
    for n in range(11, 19):
        if f"A{n}" not in lab: err.append(f"thiếu nhãn A{n}")
        elif lab[f"A{n}"]["ang"] is None: err.append(f"nhãn A{n} thiếu ô góc")
    # 7. hình chiếu đứng còn landing bar (nét vươn ra ngoài mép vỏ ở cao độ đáy)
    lb = max([r.r.get("lb_out", 0) for r in model.rings] + [0])
    if lb > R + 100 and not any(o["t"] == "line" and min(o["p"][0], o["p"][2]) < vl - 100 and abs(o["p"][1] - o["p"][3]) < 1 and y0 - 5 <= o["p"][1] <= y0 + 60 for o in sc):
        err.append("hình chiếu đứng mất landing bar")
    # 8. PLUMB / LEVEL là 2 hình riêng
    for t_ in ("PLUMB", "LEVEL"):
        if not any(o["s"] == t_ for o in txt): err.append(f"thiếu hình {t_}")
    # 9. nozzle/gối: phải có mặt cắt tách riêng; không dim tấm ốp; không dim trùng (< 10 mm)
    ds_ = " ".join(o["s"] for o in txt)      # nozzle nào có nhãn trên bản vẽ mà app đã tìm ra thì phải có mặt trên sketch
    for r in (model.rings[0], model.rings[-1]):
        for n_ in getattr(r, "nz", []):
            if f"{n_['ten']}  " not in ds_: err.append(f"thiếu kích thước nozzle {n_['ten']}")
    if any(r.apps for r in (model.rings[0], model.rings[-1])) and not any(o["s"].startswith("MẶT CẮT NOZZLE/GỐI") for o in txt): err.append("nozzle/gối chưa tách mặt cắt riêng")
    for r in model.rings:
        for a in r.apps:
            if a["body_w"] > 10 * (a["reach"] - r.r["shell_out"]): err.append("đang dim tấm ốp ôm vỏ")
            if a["face"] is not None and a["reach"] - a["face"] < 10: err.append("dim mặt bích và mút ngoài trùng nhau (< 10 mm)")
    # 10. kiểu dim: đang dùng đúng SKETCH-QC, hệ số đo 1 (nhận xét 30/12: dim thêm vào ra số gấp 100 lần)
    if sk.doc.header.get("$DIMSTYLE") != "SKETCH-QC" or any(abs(x.dxf.get("dimlfac", 1) - 1) > 1e-9 for x in sk.doc.dimstyles): err.append("kiểu dim hiện hành sai hoặc hệ số đo khác 1")
    if any(e.dxf.dimstyle != "SKETCH-QC" for e in sk.msp.query("DIMENSION")): err.append("có dim không dùng kiểu SKETCH-QC")
    # 12. nhãn A không đè lên nhau và không đè ô mã tấm (nhận xét 28/12 và 30/12)
    Lb = [o for o in sc if o["t"] == "label"]; Mk = [o for o in txt if re.fullmatch(r"[0X\d]*[A-Z]{2,4}\d{3,5}", o["s"].strip().upper()) and o["l"] == "SKETCH-QC" and abs(o["rot"]) < 1]
    for i, o in enumerate(Lb):
        if o["ang"] is not None: continue
        x, y = o["p"]
        if any(q["ang"] is None and abs(q["p"][0] - x) < LAB_W * 0.8 and abs(q["p"][1] - y) < LAB_H * 0.8 for q in Lb[i + 1:]): err.append(f"nhãn {o['name']} đè nhãn khác")
        if any(q["p"][0] - LAB_W * 0.35 < x < q["p"][0] + len(q["s"]) * q["h"] * 0.6 + LAB_W * 0.35 and abs(q["p"][1] + q["h"] / 2 - y) < (LAB_H + q["h"]) * 0.4 for q in Mk): err.append(f"nhãn {o['name']} đè ô mã tấm")
    # 13. nét dim mảnh hơn nét cấu kiện; hình chiếu đứng có đường tim (nhận xét 30/12)
    if sk.doc.layers.get("SKETCH-DIM").dxf.lineweight >= sk.doc.layers.get("SKETCH-QC").dxf.lineweight: err.append("nét dim không mảnh hơn nét cấu kiện")
    if not any(o["t"] == "line" and o["c"] == 8 and abs(o["p"][0] - (vl + vr) / 2) < 1 and abs(o["p"][0] - o["p"][2]) < 1 and o["p"][1] < y0 for o in sc): err.append("hình chiếu đứng thiếu đường tim")
    # 11. số có sẵn trên bản vẽ phải hiện đúng như bản vẽ (nhận xét 30/12: làm tròn lệch 1 mm so với bản vẽ)
    for o in sc:
        if o["t"] != "dim" or o["name"] in sk.tinh or not re.fullmatch(r"A(19|[2-9]\d|\d{3})", str(o["name"])) or not sk.tekla: continue
        L = math.dist(o["p1"], o["p2"]) if o["k"] == "al" else abs(o["p2"][0] - o["p1"][0]) if o["ang"] == 0 else abs(o["p2"][1] - o["p1"][1])
        t = min(sk.tekla, key=lambda q: abs(q - L))
        if abs(t - L) <= 0.55 and t == int(t) and o["v"] != int(t): err.append(f"{o['name']} hiện {o['v']}, bản vẽ ghi {t:g}")
    return err

# ----------------------------------------------------------------------------- chọn mẫu đo theo loại cấu kiện
def needs_ga(items) -> bool:
    return any(str(i["code"]).upper().startswith("TED") or i.get("prefix", "").upper() == "TED" and "TED" in str(i["code"]).upper() for i in items)

def cone_notes(items, sec_docs) -> list:
    """Ghi chú Tekla dạng 'O.D. Ø(3425x2126)x12 THK' trên mặt cắt có mark TED của section → [(tên mặt cắt, Ø nhỏ, Ø lớn, bề dày)]"""
    codes = {norm_code(str(i["code"])) for i in items if re.search(r"TED\d", str(i["code"]).upper())}
    out = []
    for d_ in (sec_docs if isinstance(sec_docs, (list, tuple)) else [sec_docs]):
        for vid, ins in group_views(d_).items():
            mk = list(view_marks(d_, ins))
            if not any(norm_code(m) in codes for m in mk): continue
            for i in items if not any(re.search(rule("con_ghi_chu"), m) for m in mk) else ():        # không ghi chú → profile tấm trong checklist: PD Ø nhỏ x Ø lớn x dày
                g = re.fullmatch(r"PD(\d+(?:\.\d+)?)X(\d+(?:\.\d+)?)X(\d+(?:\.\d+)?)", str(i.get("profile") or "").upper().replace(" ", ""))
                if g and norm_code(str(i["code"])) in {norm_code(m) for m in mk} and abs(float(g.group(1)) - float(g.group(2))) > 20:
                    a, b, k = map(float, g.groups()); out.append((str(view_title(d_, ins)[1]), min(a, b), max(a, b), k))
            for m in mk:
                g = re.search(rule("con_ghi_chu"), m)
                if g:
                    a, b, k = float(g.group(1)), float(g.group(2)), float(g.group(3))
                    out.append((str(view_title(d_, ins)[1]), min(a, b), max(a, b), k))
    return sorted(set(out), key=lambda c: c[1])

def run_section(key, pkl, sec_docs, ga_get, out_dir, log=print, tpl_dir=None):
    """Dựng 1 section và ghi lại CÁC BƯỚC SUY LUẬN (trace): vào file .json khi dựng được, vào lỗi (ex.trace) khi dừng."""
    from . import rules as _r
    TRACE.clear(); R = RULES or _r.DEFAULT
    BRANCH.clear()
    items = pkl.get(key, [])
    by = {}
    for i in items: by.setdefault(_r.role(R, i["code"]), []).append(norm_code(str(i["code"])))
    tên = {"than": "thân", "riser": "riser", "dai": "đai", "manhole": "manhole", "bo": "bỏ khỏi sketch", "nhanh": "nhánh (quy tắc riêng)", "vanh": "vành (quy tắc riêng)", "khac": "chưa có vai trò"}
    note("1 checklist", f"{len(items)} dòng; " + "; ".join(f"{tên.get(k_, k_)}: {', '.join(sorted(set(v)))}" for k_, v in by.items()))
    if "khac" in by: note("1 checklist", "mã chưa có vai trò trong quy tắc: " + ", ".join(sorted(set(by["khac"]))) + " → thêm vào 'vai_tro_ma' nếu cần đo")
    if any(re.search(r"TED\d", str(i["code"]).upper()) for i in items):
        try:
            g0_ = ga_get(); CUTS_GOC[:] = [h.get("cuts") or [] for h in [g0_, *(g0_.get("more") or [])] if isinstance(h, dict)] if isinstance(g0_, dict) else []
            sec_docs = them_mat_cat_ga(items, sec_docs, g0_)
        except (OSError, ezdxf.DXFError) as ex: note("3 mặt cắt", f"không đọc được mặt cắt trên GA: {ex}")
    from . import huong as _hg
    GOC.clear(); GOC.update(_hg.dung_goc(sec_docs, items))
    try:
        d = _run_section(key, pkl, sec_docs, ga_get, out_dir, log=log, tpl_dir=tpl_dir)
    except Exception as ex:
        note("7 dừng", str(ex)); d = None
        if any(re.search(r"TED\d", str(i["code"]).upper()) for i in items):
            from . import suyluan as _sl
            try:
                d, ly = _sl.thu(key, pkl, sec_docs, ga_chon(ga_get(), items), out_dir, str(ex), log=log, tpl_dir=tpl_dir)
                if ly: ex = type(ex)(f"{ex} | đã thử: {ly}") if isinstance(ex, ValueError) else ValueError(f"{ex} | đã thử: {ly}")
            except Exception as e3: note("4 suy luận", f"lỗi khi thử giả thuyết: {e3}")
        if d is None and rule("mau_tong_quat"):      # không công thức nào khớp → lập luận theo mã và dim có sẵn trên bản vẽ, luôn CẦN SOÁT
            from . import tongquat as _tq
            try: d = _tq.build(key, items, sec_docs, out_dir, str(ex)[:420], log=log, note=note)
            except Exception as e2: note("7 dừng", f"mẫu tổng quát: {e2}"); ex = type(ex)(f"{ex} | mẫu tổng quát: {e2}") if isinstance(ex, ValueError) else ValueError(f"{ex} | mẫu tổng quát: {e2}")
        if d is None: ex.trace = list(TRACE); raise ex
    if isinstance(d, dict):
        ev = d.get("evidence") or []
        note("6 kiểm chứng", f"{sum(1 for e in ev if e.get('ok'))} mục khớp, {sum(1 for e in ev if e.get('ok') is False)} mục lệch" + ("".join(f"; LỆCH {e['name']}" for e in ev if e.get("ok") is False)))
        d["trace"] = list(TRACE)
        jp = os.path.join(out_dir, f"SKETCH_{key.replace(' ', '_')}.json")
        if os.path.exists(jp):
            try:
                jd = json.load(open(jp, encoding="utf-8")); jd["trace"] = d["trace"]; json.dump(jd, open(jp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            except Exception: pass
        from . import phieu
        try: phieu.lap(key, items, d, out_dir, NOZ, tuple(SKIP_PREFIX), log)
        except Exception as ex: log(f"  ! Chưa lập được phiếu kiểm soát kích thước: {ex}")
    return d

def _run_section(key, pkl, sec_docs, ga_get, out_dir, log=print, tpl_dir=None):
    """Chọn mẫu đo theo mã cấu kiện trong section: có TED → thân ống (cần GA); không TED, có RSD → vành riser; khác → báo chưa có mẫu."""
    from . import ring
    items = pkl[key]
    if any(re.search(r"TED\d", str(i["code"]).upper()) for i in items):
        from . import miter as _miter
        ga0 = ga_get(); ga_ = ga_chon(ga0, items); ga_get = lambda: ga_
        if _miter.miter_profile(items):   # tấm vành elip Ø D x D√2 → ống đầu cắt xiên 45°
            try: return _miter.build_miter(key, items, sec_docs, ga0, out_dir, log=log, note=note)      # co ghép trải qua nhiều hình GA: ưu tiên hình chính (có đoạn dưới và landing bar)
            except ValueError:
                if ga_ is ga0: raise
            return _miter.build_miter(key, items, sec_docs, ga_, out_dir, log=log, note=note)
        cones = cone_notes(items, sec_docs)
        note("4 ghi chú", ("đoạn CÔN: " + "; ".join(f"mặt cắt {t} Ø{a:g}→Ø{b:g} dày {k:g}" for t, a, b, k in cones)) if cones else "không có ghi chú Ø(AxB) → ống thẳng, dùng mẫu thân ống A1–A18")
        if len(cones) in (1, 2):   # 1 đoạn côn đồng tâm (mẫu đã duyệt) hoặc 2 đoạn nối tiếp (suy ra, luôn CẦN SOÁT) → mẫu côn (theo sketch mẫu của người dùng, 29/12)
            from . import cone as _cone
            return _cone.build_cone(key, items, sec_docs, ga_get(), out_dir, log=log, note=note)
        if cones:   # nhiều đoạn côn nối tiếp: chưa có mẫu
            raise ValueError("section gồm " + str(len(cones)) + " đoạn CÔN nối tiếp theo ghi chú Tekla: " + "; ".join(f"mặt cắt {t}: Ø{a:g}→Ø{b:g}, dày {k:g}" for t, a, b, k in cones)
                             + " — mẫu côn hiện nhận 1 đoạn mỗi section, app không dựng theo mẫu ống thẳng")
        m = build_model(key, pkl, sec_docs, ga_get(), log=log)
        m.sec_docs = sec_docs if isinstance(sec_docs, (list, tuple)) else [sec_docs]
        if not any(t.startswith("3 mặt cắt") for t in TRACE):
            note("3 mặt cắt", "; ".join(f"vành {r.codes[0]}~{r.codes[-1][-4:]} → mặt cắt {r.view_num}" for r in m.rings) + f"; BOTTOM = mặt cắt {m.rings[0].view_num}, TOP = mặt cắt {m.rings[-1].view_num}")
            note("5 đo", f"cao {m.H:.1f}, OD đỉnh {m.OD_top:.1f}, ID landing bar đáy {m.ID_bot_lb:.1f}")
        data = draw_section(m, out_dir, log=log, tpl_dir=tpl_dir)
        for w in m.warnings: log("  ! " + w)
        return data
    if ring.is_ring_section(items):
        from . import miter as _miter
        if _miter.miter_profile(items):   # ống đứng + hộp cánh elip + ống ngang → co riser
            return _miter.build_miter(key, items, sec_docs, None, out_dir, log=log, note=note)
        return ring.build_ring(key, items, sec_docs, out_dir, log=log)
    raise ValueError("chưa có mẫu đo cho loại cấu kiện này (" + ", ".join(sorted({str(i['code']) for i in items})[:8]) + ") — cần người dùng chốt cách đo trước")

# ----------------------------------------------------------------------------- CLI
def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description="Sketch QC – dựng sketch đo nghiệm thu từ PKL + GA + SECTIONS")
    ap.add_argument("--pkl", required=True); ap.add_argument("--ga", default=None, help="GA (chỉ cần cho section thân ống có TED)")
    ap.add_argument("--sections", required=True, action="append", help="tờ SECTIONS (lặp lại được cho nhiều tờ)")
    ap.add_argument("--section", action="append", required=True, help="vd: 30 hoặc 'SECTION 30' (lặp lại được)")
    ap.add_argument("--out", default="out")
    ap.add_argument("--nozzles", default=None, help="nozzle schedule (xlsx) để điền bảng vật tư")
    ap.add_argument("--templates", default=None, help="thư mục mẫu điều chỉnh theo chữ ký (vd templates/)")
    a = ap.parse_args(argv)
    t = time.time()
    if a.nozzles:
        global NOZ
        from . import phieu; NOZ = phieu.doc_nozzle(a.nozzles); print(f"Nozzle schedule: {len(NOZ)} nozzle")
    pkl = load_pkl(a.pkl); print(f"PKL: {len(pkl)} section ({time.time()-t:.1f}s)")
    sec_doc = [read_any(p_) for p_ in a.sections]; print(f"SECTIONS đã đọc: {len(sec_doc)} tờ ({time.time()-t:.1f}s)")
    _ga = {}
    def ga_get():
        if not a.ga: raise ValueError("section thân ống (TED) cần file GA (--ga)")
        if "g" not in _ga: _ga["g"] = ga_cached(a.ga); print(f"GA sẵn sàng ({time.time()-t:.1f}s)")
        return _ga["g"]
    if " ".join(a.section).strip().lower() in ("all", "tat ca", "tất cả"):   # chạy cả dự án + báo cáo + bộ đề (dùng trước mỗi lần phát hành)
        from . import qa
        keys = sorted(pkl, key=lambda k: (len(k), k))
        rows = qa.run_all(keys, pkl, sec_doc, ga_get, a.out, run_section, log=lambda s: print(s) if s[:1] in "✓✗" else None)
        print("Báo cáo:", qa.write_report(rows, a.out, _ver(), os.path.basename(a.pkl)))
        if qa.approved(a.out):
            res = qa.run_baseline(pkl, sec_doc, ga_get, a.out, run_section)
            print(f"Bộ đề: {sum(1 for v in res.values() if not v)}/{len(res)} khớp số đã duyệt")
        return
    for key in parse_sections(" ".join(a.section)):
        try:
            if key not in pkl: raise ValueError("không có trong PKL/checklist")
            run_section(key, pkl, sec_doc, ga_get, a.out, tpl_dir=a.templates)
        except Exception as ex:
            print(f"✗ {key}: {ex}")

def find_accoreconsole():
    """AutoCAD Core Console (đi kèm AutoCAD/AutoCAD LT bản đầy đủ) – dùng để tự đổi DWG → DXF."""
    import glob
    hits = []
    for root in (os.environ.get("ProgramFiles", r"C:\Program Files"), os.environ.get("ProgramW6432", r"C:\Program Files")):
        hits += glob.glob(os.path.join(root, "Autodesk", "AutoCAD*", "accoreconsole.exe"))
    return sorted(set(hits))[-1] if hits else None

def find_dwg2dxf():
    """lệnh chạy bộ đọc DWG gắn sẵn (thư mục dwg2dxf trong app); None nếu bản này không có"""
    goc = [getattr(sys, "_MEIPASS", None), os.path.dirname(sys.executable), os.path.dirname(os.path.dirname(os.path.abspath(__file__)))]
    for p in [os.environ.get("SQC_DWG2DXF")] + [os.path.join(g, "dwg2dxf", "dwg2dxf.exe") for g in goc if g]:
        if p and os.path.exists(p): return ["dotnet", p] if p.endswith(".dll") else [p]
    return None

def dwg_to_dxf(path: str, log=print) -> str:
    """Đổi DWG → DXF bằng AutoCAD cài trên máy (chạy ngầm, không mở cửa sổ). Kết quả ghi nhớ trong ~/.sketchqc/dxf theo ngày sửa file."""
    import hashlib, shutil, subprocess, tempfile
    cache = os.path.join(os.path.expanduser("~"), ".sketchqc", "dxf"); os.makedirs(cache, exist_ok=True)
    key = hashlib.md5(f"{os.path.abspath(path)}|{os.path.getmtime(path)}|{os.path.getsize(path)}".encode()).hexdigest()
    out = os.path.join(cache, key + ".dxf")
    if os.path.exists(out) and os.path.getsize(out) > 1000: return out
    noi = find_dwg2dxf()
    if noi:      # bộ đọc DWG gắn sẵn: không cần AutoCAD. Có đối tượng hình nào không đọc được thì KHÔNG dùng kết quả (tránh mất nét)
        tam = out + ".tam"; log(f"Đọc DWG bằng bộ đọc gắn sẵn: {os.path.basename(path)} …")
        try:
            r = subprocess.run([*noi, path, tam], capture_output=True, timeout=900, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            if r.returncode == 0 and os.path.exists(tam) and os.path.getsize(tam) > 1000:
                ezdxf.readfile(tam); os.replace(tam, out); log("  xong, đã ghi nhớ (lần sau không phải đổi lại)"); return out
            log("  ! bộ đọc gắn sẵn không đọc trọn file (" + ((r.stdout or b"") + (r.stderr or b"")).decode("utf-8", "ignore").strip()[-200:] + ") → chuyển sang AutoCAD")
        except (OSError, subprocess.TimeoutExpired, ezdxf.DXFError) as ex: log(f"  ! bộ đọc gắn sẵn lỗi ({ex}) → chuyển sang AutoCAD")
        finally:
            if os.path.exists(tam): os.remove(tam)
    exe = find_accoreconsole()
    if not exe:
        raise ValueError(f"Chưa đọc được file DWG ({os.path.basename(path)}): máy này không có AutoCAD (accoreconsole.exe). Mở file trong AutoCAD → gõ DXFOUT → chọn lại file .dxf")
    log(f"Đổi DWG → DXF bằng AutoCAD (chạy ngầm): {os.path.basename(path)} …")
    tmp = tempfile.mkdtemp(prefix="sqc_")           # đường dẫn không dấu, không khoảng trắng
    try:
        src = os.path.join(tmp, "in.dwg"); dst = os.path.join(tmp, "out.dxf"); scr = os.path.join(tmp, "run.scr")
        shutil.copyfile(path, src)                  # không đụng file gốc
        with open(scr, "w", encoding="ascii") as f:
            f.write("FILEDIA\n0\n_DXFOUT\n\"" + dst.replace("\\", "/") + "\"\n_V\n2013\n16\n")
        try:
            r = subprocess.run([exe, "/i", src, "/s", scr, "/l", "en-US"], capture_output=True, timeout=900,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except subprocess.TimeoutExpired:
            raise ValueError(f"AutoCAD đổi {os.path.basename(path)} quá 15 phút, đã dừng. Xuất DXF bằng tay (DXFOUT) rồi nạp file .dxf")
        if not os.path.exists(dst) or os.path.getsize(dst) < 1000:
            tail = (r.stdout or b"").decode("utf-16-le", "ignore")[-300:] or (r.stdout or b"").decode("latin-1", "ignore")[-300:]
            raise ValueError(f"AutoCAD không xuất được DXF từ {os.path.basename(path)}. Xuất bằng tay (DXFOUT) rồi nạp file .dxf. Chi tiết: {tail.strip()[-200:]}")
        shutil.move(dst, out)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log("  xong, đã ghi nhớ (lần sau không phải đổi lại)")
    return out

def read_any(path, log=print):
    """DXF đọc thẳng; DWG tự đổi sang DXF (bộ đọc gắn sẵn, không được thì AutoCAD trên máy) rồi đọc."""
    if path.lower().endswith(".dwg"): path = dwg_to_dxf(path, log)
    return ezdxf.readfile(path)

if __name__ == "__main__":
    main()
