# -*- coding: utf-8 -*-
"""Mẫu đo ỐNG CÓ ĐẦU CẮT XIÊN 45° nối ống ngang (nozzle và gối trên thân) – theo sketch mẫu của người dùng.
A1–A4 ID và A5–A8 OD hai đầu, A9/A10 chu vi; từ A11 đo trên 1 hình chiếu đứng: A11 dài tổng tới mép xa ống ngang, A12 tới tim ống ngang, A13 tới mép gần,
A14 chéo mép ống → mép gần của miệng ống ngang, A15 chéo tim → tim, A16 từ mép ống tới miệng ống ngang, A17 mặt trong gân tăng cứng gần miệng ống ngang → mép nozzle, A18 tim → mặt bích nozzle,
A19 rộng nozzle, A20 đầu ống → tim gối thứ nhất, A21 khoảng cách hai gối.
Mọi số đo trên GA đang nạp (gối và nozzle có thể dời giữa các revision nên KHÔNG dùng số cố định)."""
import os, re, json, math
from . import core
from .core import Sketch, ang_pt

def miter_profile(items):
    """(D, E, T) nếu có tấm vành cắt xiên: profile Ø D x E x D x E x T với E ≈ D·√2"""
    for i in items:
        g = re.match(r"\D*(\d{3,5})X(\d{3,5})X(\d{3,5})X(\d{3,5})X(\d+)", str(i.get("profile") or "").upper().replace(" ", ""))
        if g:
            D, E, D2, E2, T = map(float, g.groups())
            if D == D2 and E == E2 and abs(E / D - math.sqrt(2)) < 0.01: return D, E, T
    return None

def _blocks(ga):
    B = {}
    for s in ga["geo"].segs:
        if s[0] == "Part": B.setdefault(s[6], []).append((s[1], s[2], s[3], s[4]))
    return B

def measure_seg(key, items, sec_docs, ga, note=lambda *a: None):
    """Co vuông vỏ GHÉP NHIỀU TẤM (mỗi vành vài tấm TED), có landing bar ở đáy ống đứng. Trả bộ số cùng hệ trục với measure()."""
    D, E, T = miter_profile(items)
    ted = sorted({int(re.sub(r"\D", "", core.norm_code(i["code"]))): core.plate_height(i.get("profile")) for i in items if re.search(r"TED\d", str(i["code"]).upper())}.items())
    nums = {n for n, _ in ted}; mit = {int(re.sub(r"\D", "", core.norm_code(i["code"]))) for i in items if miter_profile([i])}
    tips = {k: t for k, t in ga["tips"].items() if k[0] == "TED" and set(range(k[1], k[2] + 1)) & nums}
    segs = [q for q in ga["geo"].segs if q[0] == "Part"]
    if not tips: raise ValueError(f"{key}: GA không có nhãn TED của section này")
    best = None
    for S in ([ga["scale"]] if ga.get("scale") else [100, 125, 150, 160, 200, 250, 300]):
        ob = [q[1:5] for q in segs if abs(math.dist(q[1:3], q[3:5]) * S - E) <= 40 and abs(abs(q[1] - q[3]) - abs(q[2] - q[4])) * S <= 8
              and min(math.dist(((q[1] + q[3]) / 2, (q[2] + q[4]) / 2), t) for t in tips.values()) * S < 2 * E]
        if len(ob) >= 2 and (best is None or len(ob) > len(best[1])): best = (S, ob)
    if not best: raise ValueError(f"{key}: không thấy đường cắt xiên 45° dài {E:g} gần nhãn TED trên GA")
    S, ob = best; mx = sum((q[0] + q[2]) / 2 for q in ob) / len(ob); my = sum((q[1] + q[3]) / 2 for q in ob) / len(ob)
    # đường vòng (vuông góc trục) theo 2 phương, gộp nét cùng cao độ
    def rings(horiz):
        R = {}
        for q in segs:
            a, b, c, d = q[1:5]
            if not horiz: a, b, c, d = b, a, d, c
            if abs(b - d) * S < 0.5 and math.dist((a, b), (mx, my) if horiz else (my, mx)) * S < 3 * E: R.setdefault(round(b, 3), []).append((min(a, c), max(a, c)))
        return {y: (min(a for a, _ in L), max(b for _, b in L)) for y, L in R.items()}
    kmin = min(tips, key=lambda k: k[1])        # vành có mã nhỏ nhất nằm ở đầu có landing bar
    tp = tips[kmin]
    vert = abs(tp[1] - my) > abs(tp[0] - mx)
    ax = 1 if vert else 0; mc = (mx, my)
    away = -1 if tp[ax] < mc[ax] else 1          # hướng từ chỗ cắt ra đáy
    Rm = {y: r for y, r in rings(vert).items() if (r[1] - r[0]) * S >= D + 200 and (y - tp[ax]) * away > 0}
    ys = sorted(Rm, key=lambda y: (y - tp[ax]) * away)
    pair = next(((a, b) for a, b in zip(ys, ys[1:]) if 14 <= abs(a - b) * S <= 40 and abs((Rm[a][0] + Rm[a][1]) - (Rm[b][0] + Rm[b][1])) * S < 4), None)
    if not pair: raise ValueError(f"{key}: không thấy landing bar ở đáy (2 đường suốt cách nhau 14–40 mm)")
    h0 = dict(ted)[min(nums)]; nxt = [y for y in rings(vert) if h0 and abs(abs(y - pair[0]) * S - h0) <= 3 and (y - pair[0]) * away < 0]
    if not nxt: raise ValueError(f"{key}: khoảng cách từ landing bar tới mối nối kế tiếp không khớp bề rộng tấm {h0} trong checklist")
    c0 = sum(Rm[pair[1]]) / 2                    # tim ống đứng
    # miệng ống ngang: dò bằng CHUỖI bề rộng tấm của các vành cuối trong checklist (vành cuối, vành áp cuối)
    hs = [h for n, h in ted if n > max(mit) and h]; runs = [h for i, h in enumerate(hs) if i == 0 or h != hs[i - 1]]
    if len(runs) < 2: raise ValueError(f"{key}: không đủ dữ liệu bề rộng tấm để tìm miệng ống ngang")
    Rd = {y: r for y, r in rings(not vert).items() if (r[1] - r[0]) * S >= 0.9 * D}; xs = sorted(Rd); other = 1 - ax; hit = []
    side = lambda x: (x - (mc[other])) 
    for x in xs:
        r = Rd[x]
        if abs((r[1] - r[0]) * S - D) > 3: continue
        for sg in (1, -1):
            if side(x) * sg <= 0: continue
            j1 = [y for y in xs if abs((x - y) * sg * S - runs[-1]) <= 3]
            for y in j1:
                if any(12 <= (y - z) * sg * S <= 40 and any(abs((z - w) * sg * S - runs[-2]) <= 3 for w in xs) for z in xs): hit.append((x, sg, r))
    if len({(round(h[0] * S / 5), h[1]) for h in hit}) != 1: raise ValueError(f"{key}: tìm được {len(set(hit))} vị trí miệng ống ngang khớp chuỗi tấm {runs[-2:]} – cần đúng 1")
    xm, sg, r = hit[0]
    su = -away; u0 = pair[1]
    P = lambda main_c, oth: (main_c, oth) if not vert else (oth, main_c)
    loc = lambda x, y: (((y if vert else x) - u0) * S * su, ((x if vert else y) - c0) * S * sg)
    de = sorted((q - u0) * S * su for q in r)
    # mép ống đứng: phải có nét đứng đúng ±D/2 quanh tim landing bar
    edge = [abs(loc(*q[1:3])[1]) for q in segs if abs(loc(*q[1:3])[1] - loc(*q[3:5])[1]) < 0.5 and abs(abs(loc(*q[1:3])[1]) - D / 2) <= 3 and 0 <= loc(*q[1:3])[0] <= de[0]]
    if not edge: raise ValueError(f"{key}: mép ống đứng trên GA không khớp Ø{D:g}")
    rd = max(set(round(e, 1) for e in edge), key=lambda v: sum(1 for e in edge if abs(e - v) < 0.2))
    m = {"D": D, "E": E, "T": T, "S": S, "near": de[0], "far": de[1], "axis": sum(de) / 2, "pipe_lo": -rd, "pipe_hi": rd, "mouth": (xm - c0) * S * sg, "OD_main": 2 * rd, "OD_duct": de[1] - de[0], "loc": loc,
         "t_lb": abs(pair[0] - pair[1]) * S, "seg": True, "runs": runs[-2:], "h0": h0, "OD_lb": (Rm[pair[1]][1] - Rm[pair[1]][0]) * S}
    # đường kính đo trên mặt cắt của vành đáy
    c1 = {f"TED{n}" for n in nums if kmin[1] <= n <= kmin[2]}
    for d in sec_docs if isinstance(sec_docs, (list, tuple)) else [sec_docs]:
        for vid, ins in core.group_views(d).items():
            mk = {core.norm_code(k) for k in core.view_marks(d, ins)}; t = core.view_title(d, ins)
            if len(mk & c1) >= 2 and t[2]:
                q = core.analyze_ring_view(core.walk_view(d, ins, kinds=("Part",)), t[2], T, D); m.update(ID_lb=2 * q["lb_in"], OD_lb2=2 * q["lb_out"], OD_sec=2 * q["shell_out"], thk=q["thk"], view_bot=t[1]) if "lb_in" in q else None
            if mk & {f"TED{n}" for n in mit} and t[2]: m.setdefault("saddle", _saddle(d, vid, ins, t, D, E))
    if "ID_lb" not in m: raise ValueError(f"{key}: chưa nạp tờ mặt cắt có vành đáy {kmin[0]}{kmin[1]}~{kmin[2]} (cần để đo ID landing bar)")
    note("4 mẫu", f"co vuông Ø{D:g} vỏ ghép tấm, tỷ lệ GA 1:{S:g}; đáy = landing bar dưới vành {kmin[1]}~{kmin[2]}; miệng ống ngang dò theo chuỗi tấm {runs[-2]:g} + {runs[-1]:g}")
    return m

def _saddle(d, vid, ins, t, D, E):
    """mặt cắt theo mặt phẳng xiên: elip + gối. Tim elip lấy từ dim Tekla D; đế = tấm dẹt rộng nằm thấp nhất."""
    s = t[2]; B = core.part_boxes(core.walk_view(d, ins, kinds=("Part",)), s, (0, 0)); vd = {}
    for e in ins:
        if "StraightDimension" not in e.dxf.name: continue
        L = [q for q in d.blocks.get(e.dxf.name) if q.dxftype() == "LINE"]
        for v in core.tekla_dim_values([d], [vid]):
            for q in L[:1]:
                ln = math.dist((q.dxf.start.x, q.dxf.start.y), (q.dxf.end.x, q.dxf.end.y)) * s
                if abs(ln - v) <= 2: vd.setdefault(round(v), []).append((q.dxf.start.x * s, q.dxf.start.y * s, q.dxf.end.x * s, q.dxf.end.y * s))
    vD = [q for q in vd.get(round(D), []) if abs(q[0] - q[2]) < 5]; hE = [q for q in vd.get(round(E), []) if abs(q[1] - q[3]) < 5]
    base = sorted((b for b in B.values() if b[3] - b[1] <= 120 and b[2] - b[0] >= 0.6 * E), key=lambda b: b[1])
    if not (vD and hE and base): return None
    b = base[0]; cy = (vD[0][1] + vD[0][3]) / 2; cx = (hE[0][0] + hE[0][2]) / 2
    if b[1] > cy - D / 2: return None
    return {"doc": d, "ins": ins, "s": s, "view": t[1], "cx": cx, "cy": cy, "base": b, "h": cy - b[1], "w": b[2] - b[0], "off": (b[0] + b[2]) / 2 - cx, "tot": cy - b[1] + D / 2, "dims": set(vd)}

def measure(key, items, sec_docs, ga, note=lambda *a: None):
    D, E, T = miter_profile(items); S = ga["scale"]
    if len({core.norm_code(i["code"]) for i in items if re.search(r"TED\d", str(i["code"]).upper())}) > 6:   # nhiều tấm TED → vỏ ghép
        m = measure_seg(key, items, sec_docs, ga, note); return _finish(m, ga, note)
    nums = {int(re.sub(r"\D", "", core.norm_code(i["code"]))) for i in items if re.search(r"TED\d", str(i["code"]).upper())}
    tips = [t for (pre, a, b), t in ga["tips"].items() if pre == "TED" and set(range(a, b + 1)) & nums]
    if not tips: raise ValueError(f"{key}: GA không có nhãn TED của section này")
    near = lambda x, y: min(math.hypot(x - tx, y - ty) for tx, ty in tips) * S
    cand = []   # tấm ống có 1 đường xiên 45° dài E và 1 đường đầu ống dài D vuông góc trục
    for nm, L in _blocks(ga).items():
        cx = sum(q[0] for q in L) / len(L); cy = sum(q[1] for q in L) / len(L)
        if near(cx, cy) > 3 * E + 6000: continue
        obl = [q for q in L if abs(math.dist(q[:2], q[2:]) * S - E) <= 4 and abs(abs(q[0] - q[2]) - abs(q[1] - q[3])) * S <= 4]
        end = [q for q in L if abs(math.dist(q[:2], q[2:]) * S - D) <= 2 and (abs(q[0] - q[2]) * S < 1 or abs(q[1] - q[3]) * S < 1)]
        if obl and end: cand.append((near(cx, cy), nm, obl[0], end[0]))
    if len(cand) < 2: raise ValueError(f"{key}: không thấy đủ hai ống Ø{D:g} cắt xiên 45° trên GA")
    cand.sort(); pair = cand[:2]
    v = [c for c in pair if abs(c[3][0] - c[3][2]) * S < 1]; h = [c for c in pair if abs(c[3][1] - c[3][3]) * S < 1]
    if len(v) != 1 or len(h) != 1: raise ValueError(f"{key}: hai ống cắt xiên không vuông góc nhau trên GA")
    mid = lambda q: ((q[0] + q[2]) / 2, (q[1] + q[3]) / 2)
    dist = lambda c: math.dist(mid(c[2]), mid(c[3]))
    main, duct = sorted((v[0], h[0]), key=dist, reverse=True)
    # hệ trục: u dọc ống chính từ đầu ống tới chỗ cắt, v từ ống chính ra miệng ống ngang (mm)
    e0 = mid(main[3]); e1 = mid(duct[3])
    vert = abs(main[3][1] - main[3][3]) * S < 1     # ống chính thẳng đứng trên GA
    su = 1 if (e1[1] > e0[1] if vert else e1[0] > e0[0]) else -1; sv = 1 if (e1[0] > e0[0] if vert else e1[1] > e0[1]) else -1
    loc = (lambda x, y: ((y - e0[1]) * S * su, (x - e0[0]) * S * sv)) if vert else (lambda x, y: ((x - e0[0]) * S * su, (y - e0[1]) * S * sv))
    de = sorted(loc(*p)[0] for p in (duct[3][:2], duct[3][2:])); me = sorted(loc(*p)[1] for p in (main[3][:2], main[3][2:]))
    m = {"D": D, "E": E, "T": T, "S": S, "near": de[0], "far": de[1], "axis": sum(de) / 2, "pipe_lo": me[0], "pipe_hi": me[1], "mouth": loc(*e1)[1]}
    m["OD_main"] = me[1] - me[0]; m["OD_duct"] = de[1] - de[0]; m["loc"] = loc
    return _finish(m, ga, note)

def _riser_view(items, sec_docs):
    """(doc, view, inserts, tỷ lệ, tên) của mặt cắt đứng có đủ mọi mã RSD của co riser; và mặt cắt nhìn vuông góc hộp cánh (chỉ có mã hộp)"""
    from .ring import code_core
    rsd = {code_core(i["code"]) for i in items if code_core(i["code"]).startswith("RSD")}; box = {code_core(i["code"]) for i in items if miter_profile([i])}; main = []; face = []
    for d in sec_docs if isinstance(sec_docs, (list, tuple)) else [sec_docs]:
        for vid, ins in core.group_views(d).items():
            mk = {code_core(k) for k in core.view_marks(d, ins)}; t = core.view_title(d, ins)
            if not t[2]: continue
            if rsd <= mk: main.append((d, vid, ins, t[2], t[1]))
            elif mk & rsd and mk & rsd <= box: face.append((d, vid, ins, t[2], t[1]))
    return main, face

def measure_riser(key, items, sec_docs, note=lambda *a: None):
    """CO RISER: ống đứng + hộp cánh hướng dòng cắt 45° + ống ngang (mã RSD). Mọi số lấy từ mặt cắt đứng Tekla có đủ mã."""
    from .ring import code_core
    D, E, T = miter_profile(items); main, face = _riser_view(items, sec_docs)
    if len(main) != 1: raise ValueError(f"{key}: cần đúng 1 mặt cắt đứng có đủ mã RSD của co riser, tìm được {len(main)} trong các tờ đã nạp")
    d, vid, ins, S, name = main[0]; g = core.walk_view(d, ins, kinds=("Part",)); B = core.part_boxes(g, S, (0, 0)); hit = []
    W = lambda b: b[2] - b[0]; Hh = lambda b: b[3] - b[1]
    obl = {}                                        # nét xiên 45° dài cỡ elip của từng tấm → khoảng cách tới gốc theo phương vuông góc
    for q in g.segs:
        if abs(abs(q[1] - q[3]) - abs(q[2] - q[4])) * S < 3 and math.dist(q[1:3], q[3:5]) * S > 0.6 * E:
            sl = 1 if (q[1] - q[3]) * (q[2] - q[4]) > 0 else -1; obl.setdefault(q[6], []).append((sl, (q[2] - sl * q[1]) * S / math.sqrt(2)))
    Vp = [b for k, b in B.items() if abs(W(b) - D) <= 1.5 and Hh(b) > 0.7 * D]; Hp = [b for k, b in B.items() if abs(Hh(b) - D) <= 1.5 and W(b) > 0.7 * D]
    for v in Vp:
        for h in Hp:
            xv, yh = (v[0] + v[2]) / 2, (h[1] + h[3]) / 2
            if v[1] < yh < v[3] and h[0] < xv + D and h[2] > xv - D and (h[0] > xv - 0.6 * D or h[2] < xv + 0.6 * D): hit.append((v, h))
            elif abs(yh - (v[1] + v[3]) / 2) < 1.2 * (Hh(v) + D) / 2 and (abs(h[0] - xv) < D or abs(h[2] - xv) < D): hit.append((v, h))
    uniq = {tuple(round(q) for q in v + h) for v, h in hit}
    if len(uniq) != 1: raise ValueError(f"{key}: mặt cắt {name} có {len(uniq)} cặp ống Ø{D:g} cắt 45° vuông góc nhau – cần đúng 1")
    v, h = hit[0]; xv, yh = (v[0] + v[2]) / 2, (h[1] + h[3]) / 2
    yb = v[1] if abs(v[1] - yh) > abs(v[3] - yh) else v[3]; xm = h[2] if abs(h[2] - xv) > abs(h[0] - xv) else h[0]; su = 1 if yh > yb else -1; sv = 1 if xm > xv else -1
    loc = lambda x, y: ((y * S - yb) * su, (x * S - xv) * sv)
    m = {"D": D, "E": E, "T": T, "S": S, "axis": abs(yh - yb), "near": abs(yh - yb) - D / 2, "far": abs(yh - yb) + D / 2, "pipe_lo": -W(v) / 2, "pipe_hi": W(v) / 2, "mouth": abs(xm - xv), "OD_main": W(v), "OD_duct": Hh(h), "loc": loc, "riser": True, "view": name, "sup": []}
    m["A16"] = m["mouth"] - m["pipe_hi"]
    L = {core.norm_code(i["code"]): i.get("length") for i in items if miter_profile([i])}; tb = next((x for x in L.values() if x), None)      # bề dày hộp cánh ghi trong checklist
    pl = [(sl, c) for k, w in obl.items() if W(B[k]) < 1.2 * E / math.sqrt(2) and abs(W(B[k]) - Hh(B[k])) < 4 for sl, c in w]
    cs = sorted({round(c, 1) for _, c in pl}); ds = [(b_ - a_, a_, b_) for a_ in cs for b_ in cs if tb and abs(b_ - a_ - tb) <= 3]
    m["hop"] = (min(ds, key=lambda q: abs(q[0] - tb)) + (pl[0][0],)) if ds else None; m["hop_pkl"] = tb
    # nét của cụm: mọi tấm nằm trong khung ống đứng – ống ngang (bỏ khớp giãn nở và phần nằm ngoài hai mối công trường)
    keep = set(); lugs = []
    for k, b in B.items():
        P = [loc(x / S, y / S) for x in (b[0], b[2]) for y in (b[1], b[3])]; u0, u1, w0, w1 = min(p[0] for p in P), max(p[0] for p in P), min(p[1] for p in P), max(p[1] for p in P)
        if u0 >= -1.5 and u1 <= m["far"] + 450 and w0 >= m["pipe_lo"] - 450 and w1 <= m["mouth"] + 1.5: keep.add(k)
        if -20 <= u0 - m["far"] <= 6 and 5 <= u1 - u0 <= 40 and 200 <= w1 - w0 <= 600: lugs.append((w0 + w1) / 2)
    m["geo"] = [(*loc(q[1], q[2]), *loc(q[3], q[4])) for q in g.segs if q[6] in keep]
    for a in g.arcs:
        if a[7] not in keep: continue
        a0, a1 = (0, 360) if a[6] else (a[4], a[5]); a1 += 360 if a1 <= a0 else 0; n = max(8, int((a1 - a0) / 10)); P = [loc(a[1] + a[3] * math.cos(math.radians(a0 + (a1 - a0) * k / n)), a[2] + a[3] * math.sin(math.radians(a0 + (a1 - a0) * k / n))) for k in range(n + 1)]
        m["geo"] += [(*P[k], *P[k + 1]) for k in range(n)]
    lg = []
    for w in sorted(lugs):
        if not lg or w - lg[-1] > 60: lg.append(w)
    m["lug"] = lg
    # mặt nhìn vuông góc hộp cánh: 2 trục elip
    m["face"] = None
    for d2, v2, i2, S2, n2 in face:
        for b in core.part_boxes(core.walk_view(d2, i2, kinds=("Part",)), S2, (0, 0)).values():
            if m["face"] is None and abs(max(W(b), Hh(b)) - E) <= 6: m["face"] = (n2, max(W(b), Hh(b)))
    m["dims"] = {round(float(x), 1) for x in core.tekla_dim_values([d], [vid] )} | {round(float(x), 1) for q in face for x in core.tekla_dim_values([q[0]], [q[1]])}
    m["dims"] |= {float(t[4]) for t in core.walk_view(d, ins, kinds=("StraightDimension",)).texts if re.fullmatch(r"\d{3,5}", t[4].strip())}      # dim gõ tay không có ngoặc vuông
    m["rows"] = [("A11", "Dài tổng: đầu ống đứng → mép xa ống ngang", m["far"]), ("A12", "Đầu ống đứng → tim ống ngang", m["axis"]), ("A13", "Đầu ống đứng → mép gần ống ngang", m["near"]),
                 ("A14", "Chéo: mép ngoài đầu ống đứng → mép gần miệng ống ngang", math.hypot(m["near"], m["A16"])), ("A15", "Chéo: tim đầu ống đứng → tim miệng ống ngang", math.hypot(m["axis"], m["mouth"])),
                 ("A16", "Mép ống đứng → miệng ống ngang", m["A16"]), ("A17", "Tim ống đứng → miệng ống ngang", m["mouth"])]
    if m["hop"]: m["rows"].append(("A18", "Bề dày hộp cánh hướng dòng, đo vuông góc mặt cắt 45°", m["hop"][0]))
    n = 18 + bool(m["hop"])
    for a_, b_, tx in [(p, q, f"Tai cẩu {i + 1} → tai cẩu {i + 2} trên ống ngang") for i, (p, q) in enumerate(zip(lg, lg[1:]))] + ([(lg[-1], m["mouth"], "Tai cẩu cuối → miệng ống ngang")] if lg else []):
        m["rows"].append((f"A{n}", tx, b_ - a_)); m.setdefault("lugd", []).append((f"A{n}", a_, b_)); n += 1
    note("4 mẫu", f"CO RISER Ø{D:g}: ống đứng + hộp cánh 45° (elip {E:g}) + ống ngang, lấy trên mặt cắt {name} tỷ lệ 1:{S:g}"); note("5 đo", "; ".join(f"{a} {b:.1f}" for a, _, b in m["rows"]))
    return m

def evidence_riser(m, items):
    ev = []; near = lambda x: min(m["dims"], key=lambda q: abs(q - x)) if m["dims"] else None
    def add(n, v, src, c, cv, ok, nt=""): ev.append({"name": n, "value": v, "source": src, "check": c, "check_value": cv, "ok": ok, "note": nt})
    for n, k in (("OD ống đứng", "OD_main"), ("OD ống ngang", "OD_duct")): add(n, round(m[k], 1), f"mặt cắt {m['view']}", "checklist (cột Profile)", m["D"], abs(m[k] - m["D"]) <= 1.5)
    for n, k in (("Đầu ống đứng → tim ống ngang", "axis"), ("Tim ống đứng → miệng ống ngang", "mouth")):
        t = near(m[k]); add(n, round(m[k], 1), f"hình trên mặt cắt {m['view']}", "dim Tekla", t if t is not None and abs(t - m[k]) <= 1 else "không có", t is not None and abs(t - m[k]) <= 1)
    add("Bề dày hộp cánh", round(m["hop"][0], 1) if m["hop"] else "chưa đo được", f"mặt cắt {m['view']}", "checklist (cột Length)", m["hop_pkl"], bool(m["hop"]))
    add("Trục dài elip", round(m["face"][1], 1) if m["face"] else "chưa thấy mặt nhìn hộp cánh", f"mặt cắt {m['face'][0]}" if m["face"] else "-", "checklist (cột Profile)", m["E"], bool(m["face"]) and abs(m["face"][1] - m["E"]) <= 2)
    add("Mẫu đo co riser", "suy từ mẫu ống cắt xiên", "app", "QC duyệt cách đo", "chưa duyệt", False, "nozzle và cánh bên trong hộp chưa đo; bấm Duyệt khi QC đồng ý cách đo")
    return ev

def _finish(m, ga, note):
    S, D, E, loc = m["S"], m["D"], m["E"], m["loc"]; me = [m["pipe_lo"], m["pipe_hi"]]; m["A16"] = m["mouth"] - me[1]; seg = m.get("seg")
    # chọn nét GA thuộc cụm này: block nằm gọn trong khung đo
    box = (-55 if not seg else -1, m["far"] + 2000, me[0] - (600 if not seg else 900), m["mouth"] + (55 if not seg else 45)); geo = []; arcs = []; ext = {}
    G = {}
    for s in ga["geo"].segs:
        if s[0] in ("Part", "EdgeChamfer"): G.setdefault(s[6], [[], []])[0].append((*loc(s[1], s[2]), *loc(s[3], s[4])))
    for a in ga["geo"].arcs:
        if a[0] == "Part": G.setdefault(a[7], [[], []])[1].append((*loc(a[1], a[2]), a[3] * S, a))
    for nm, (L, A) in G.items():
        us = [q for l in L for q in (l[0], l[2])] + [a[0] + d * a[2] for a in A for d in ((-1, 1) if a[3][6] else (0,))]
        vs = [q for l in L for q in (l[1], l[3])] + [a[1] + d * a[2] for a in A for d in ((-1, 1) if a[3][6] else (0,))]
        if not us or min(us) < box[0] or max(us) > box[1] or min(vs) < box[2] or max(vs) > box[3]: continue
        ext[nm] = (min(us), max(us), min(vs), max(vs)); geo += L
        for u, w, r, a in A:
            a0, a1 = (0, 360) if a[6] else (a[4], a[5]); a1 += 360 if a1 <= a0 else 0; n = max(8, int((a1 - a0) / 10))
            P = [loc(a[1] + a[3] * math.cos(math.radians(a0 + (a1 - a0) * k / n)), a[2] + a[3] * math.sin(math.radians(a0 + (a1 - a0) * k / n))) for k in range(n + 1)]
            geo += [(*P[k], *P[k + 1]) for k in range(n)]
    m["geo"] = geo
    # gối: tai/chốt nằm NGOÀI ống chính, phía đối diện miệng ống ngang; tim gối = tim block tai
    sup = sorted({round((e[0] + e[1]) / 2, 1) for e in ext.values() if e[2] < me[0] - 60 and e[3] <= me[0] + 5 and 60 <= e[1] - e[0] <= 600})
    grp = []
    for u in sup:
        if grp and u - grp[-1][-1] < 60: grp[-1].append(u)
        else: grp.append([u])
    m["sup"] = [sum(g) / len(g) for g in grp]
    # nozzle: các tấm vượt ra ngoài mép xa ống ngang, bề rộng ≥ 200 → thân = bề rộng lớn nhất có từ 2 tấm trở lên (thân + mặt bích)
    noz = [(round(e[3] - e[2]), e) for e in ext.values() if e[1] > m["far"] + 100 and e[3] - e[2] >= 200 and e[2] > me[0] and e[3] < m["mouth"]]
    if noz:
        W = max([w for w, _ in noz if sum(1 for q, _ in noz if abs(q - w) <= 1) >= 2] or [w for w, _ in noz]); body = [e for w, e in noz if abs(w - W) <= 1]
        lo, hi = min(e[2] for e in body), max(e[3] for e in body)
        m["noz"] = {"w": hi - lo, "face": max(e[1] for e in body) - m["axis"], "lo": lo, "hi": hi, "u": max(e[1] for e in body)}
        # sketch mẫu đo từ mặt trong GÂN TĂNG CỨNG gần miệng ống ngang tới mép nozzle; không có gân thì đo từ miệng ống
        rib = [e[2] for e in ext.values() if e[1] - e[0] >= D + 60 and e[3] - e[2] <= 40 and hi < e[2] and e[3] < m["mouth"] - 50]
        m["noz"]["ref"] = max(rib) if rib else m["mouth"]; m["noz"]["gap"] = m["noz"]["ref"] - hi; m["noz"]["ref_name"] = "Mặt trong gân tăng cứng" if rib else "Miệng ống ngang"
    if seg: noz = []; m.pop("noz", None); m["sup"] = []     # nozzle nhỏ trên co ghép tấm: QC đo bổ sung
    m["rows"] = [("A11", "Dài tổng: đầu ống → mép xa ống ngang", m["far"]), ("A12", "Đầu ống → tim ống ngang", m["axis"]), ("A13", "Đầu ống → mép gần ống ngang", m["near"]),
                 ("A14", "Chéo: mép ngoài đầu ống → mép gần miệng ống ngang", math.hypot(m["near"], m["A16"])),
                 ("A15", "Chéo: tim đầu ống → tim miệng ống ngang", math.hypot(m["axis"], m["mouth"] - (me[0] + me[1]) / 2)), ("A16", "Mép ngoài ống → miệng ống ngang", m["A16"])]
    if noz: m["rows"] += [("A17", m["noz"]["ref_name"] + " → mép nozzle", m["noz"]["gap"]), ("A18", "Tim ống ngang → mặt bích nozzle", m["noz"]["face"]), ("A19", "Bề rộng thân nozzle", m["noz"]["w"])]
    if m["sup"]: m["rows"].append(("A20" if noz else "A17", "Đầu ống → tim gối thứ nhất", m["sup"][0]))
    for k in range(1, len(m["sup"])): m["rows"].append((f"A{int(m['rows'][-1][0][1:]) + 1}", f"Tim gối {k} → tim gối {k + 1}", m["sup"][k] - m["sup"][k - 1]))
    if seg:
        m["rows"] = [(n, tx.replace("đầu ống", "đáy landing bar").replace("Đầu ống", "Đáy landing bar"), v) for n, tx, v in m["rows"]]
        m["rows"][3] = ("A14", "Chéo: mép ngoài ống đứng tại đáy landing bar → mép gần miệng ống ngang", m["rows"][3][2])
        m["rows"].append(("A17", "Dài ngang tổng: mép xa ống đứng → miệng ống ngang", m["mouth"] - me[0]))
        if m.get("saddle"):
            q = m["saddle"]; m["rows"] += [("A18", f"Gối: tim → mặt dưới đế (mặt cắt {q['view']})", q["h"]), ("A19", "Gối: bề rộng đế", q["w"]), ("A20", "Gối: mặt dưới đế → đỉnh ống", q["tot"]), ("A21", "Trục dài elip chỗ cắt xiên (OD)", E), ("A22", "Cao độ đáy ống tại 2 miệng, tính từ mặt dưới đế gối", q["h"] - D / 2)]
    else: note("4 mẫu", f"ống Ø{D:g} cắt xiên 45° (vành elip {E:g}); số đo lấy trên GA tỷ lệ 1:{S:g}")
    note("5 đo", "; ".join(f"{n} {v:.1f}" for n, _, v in m["rows"]))
    return m

def shell_thk(items, D):
    t = [float(g.group(1)) for i in items for g in [re.fullmatch(rf"\D*{D:g}X(\d{{1,2}})", str(i.get("profile") or "").upper().replace(" ", ""))] if g]
    return min(t) if t else None

def evidence(m, items, sec_docs):
    ev = []
    def add(n, v, src, c, cv, ok, note=""): ev.append({"name": n, "value": v, "source": src, "check": c, "check_value": cv, "ok": ok, "note": note})
    add("OD ống chính", round(m["OD_main"], 1), "GA", "checklist (cột Profile)", m["D"], abs(m["OD_main"] - m["D"]) <= 1.5)
    add("OD ống ngang", round(m["OD_duct"], 1), "GA", "checklist (cột Profile)", m["D"], abs(m["OD_duct"] - m["D"]) <= 1.5)
    if m.get("seg"):
        add("OD vỏ trên mặt cắt đáy", round(m["OD_sec"], 1), f"mặt cắt {m['view_bot']}", "GA", round(m["OD_main"], 1), abs(m["OD_sec"] - m["OD_main"]) <= 1.5)
        add("OD landing bar", round(m["OD_lb2"], 1), f"mặt cắt {m['view_bot']}", "GA", round(m["OD_lb"], 1), abs(m["OD_lb2"] - m["OD_lb"]) <= 3)
        add("Bề dày vỏ", round(m["thk"], 1), "mặt cắt", "checklist", m["T"], abs(m["thk"] - m["T"]) <= 0.5)
        add("Miệng ống ngang", "khớp", "GA", "chuỗi bề rộng tấm 2 vành cuối trong checklist", " + ".join(f"{h:g}" for h in m["runs"]), True)
        if m.get("saddle"):
            q = m["saddle"]
            for n, v in (("Bề rộng đế gối", q["w"]), ("Mặt dưới đế → đỉnh ống", q["tot"])): add(n, round(v, 1), "hình trên mặt cắt", "dim Tekla", round(v) if round(v) in q["dims"] else "không có", round(v) in q["dims"])
        else: add("Gối", "chưa đo", "mặt cắt chỗ cắt xiên", "chưa nạp hoặc không nhận ra", None, False)
        add("Mẫu đo co ghép nhiều tấm", "suy từ mẫu ống cắt xiên", "app", "sketch mẫu của QC", "chưa có", False, "QC duyệt cách đo trước khi dùng nghiệm thu")
    codes = {core.norm_code(str(i["code"])) for i in items}; dims = set()
    for d in sec_docs if isinstance(sec_docs, (list, tuple)) else [sec_docs]:
        vids = [vid for vid, ins in core.group_views(d).items() if {core.norm_code(k) for k in core.view_marks(d, ins)} & {c for c in codes if c.startswith("TED")}]
        if vids: dims |= {round(float(x), 1) for x in core.tekla_dim_values([d], vids)}
    if m.get("noz"):
        f = m["noz"]["face"]; hit = [x for x in dims if abs(x - f) <= 1]
        add("Tim → mặt bích nozzle", round(f, 1), "GA", "dim Tekla trên tờ mặt cắt/gối", hit[0] if hit else "không có", bool(hit))
        add("Vị trí và bề rộng nozzle", f"{m['noz']['gap']:.0f} / {m['noz']['w']:.0f}", "GA", "nguồn thứ hai", "chưa có", False, "nozzle có thể dời giữa các revision – QC đối chiếu GA bản mới nhất")
    if m["sup"]: add("Vị trí gối", " / ".join(f"{u:.0f}" for u in m["sup"]), "GA", "nguồn thứ hai", "chưa có", False, "gối có thể dời giữa các revision – QC đối chiếu GA bản mới nhất")
    return ev

def build_miter(sec_name, items, sec_docs, ga, out_dir, log=print, note=lambda *a: None):
    ris = not any(re.search(r"TED\d", str(i["code"]).upper()) for i in items)
    m = measure_riser(sec_name, items, sec_docs, note) if ris else measure(sec_name, items, sec_docs, ga, note); D = m["D"]; R = D / 2; t = shell_thk(items, D) or (m["T"] if m.get("seg") else None)
    if not t: raise ValueError(f"{sec_name}: checklist không ghi bề dày ống Ø{D:g}")
    seg = m.get("seg"); ID = m["ID_lb"] if seg else D - 2 * t; C = math.pi * D; sk = Sketch({}); sk.tinh = {"A14", "A15"}; gap = D + 2600
    Cs = [(k * gap, 0.0) for k in range(4)]
    for (c, rr, n0, tt) in ((Cs[0], ID / 2, 1, f"MẶT CẮT BOTTOM (mặt cắt {m['view_bot']}) – ĐO ID LANDING BAR A1~A4 – 1:1" if seg else "MẶT CẮT BOTTOM (đầu ống) – ĐO ID A1~A4 – 1:1"), (Cs[1], R, 5, "MẶT CẮT TOP (miệng ống ngang) – ĐO OD A5~A8 – 1:1")):
        sk.circle(c, R); sk.circle(c, R - t)
        if seg and n0 == 1: sk.circle(c, ID / 2); sk.circle(c, m["OD_lb2"] / 2)
        for a in range(0, 360, 45): sk.text(ang_pt(c, R + (360 if seg else 200), a), f"{a}°", 90)
        for i, a in enumerate((0, 45, 90, 135)):
            tp = ang_pt(c, rr * 0.62, a); sk.dim_al(ang_pt(c, rr, a + 180), ang_pt(c, rr, a), c, f"A{i + n0}", tp)
            q = math.radians(a + 90); sk.label((tp[0] - math.sin(q) * 290, tp[1] + math.cos(q) * 290), f"A{i + n0}")
        sk.text((c[0], -R - 550), tt, 110, 1); sk.text((c[0], -R - 780), f"A{9 if n0 == 1 else 10} – OD CIRCUMFERENCE (OD {D:g}) = {C:.0f} mm", 100)
    sk.json["dims"] += [{"name": "A9", "value": round(C, 1)}, {"name": "A10", "value": round(C, 1)}]
    for c, ti, pts in (((Cs[2], "MIỆNG A (landing bar) – PLUMB P1~P4 / LEVEL L1~L4", [(f"P{i+1} | L{i+1}", i * 90) for i in range(4)]), (Cs[3], "MIỆNG B (ống ngang) – PLUMB P5~P8 / LEVEL L5~L8", [(f"P{i+5} | L{i+5}", i * 90) for i in range(4)])) if seg else
                      ((Cs[2], "PLUMB", [("P1", 0), ("P2", 90), ("P3", 180), ("P4", 270)]), (Cs[3], "LEVEL", [(f"L{i + 1}", i * 45) for i in range(8)]))):
        sk.circle(c, R)
        for nm, a in pts:
            sk.line(c, ang_pt(c, R, a)); sk.text(ang_pt(c, R + 200, a), f"{a}°", 90); q_ = ang_pt(c, R - (450 if seg else 220), a); sk.text((q_[0] + (300 if seg and a in (0, 180) else 0), q_[1] + (150 if seg and a in (90, 270) else 0)), nm, 110 if seg else 90, 7); sk.json["points"].append({"name": nm, "angle": a, "fig": ti})
        sk.text((c[0], -R - 550 - (300 if seg else 0)), ti, 180, 7)
        if seg: sk.text((c[0], R + 700), "0° = đỉnh khi co nằm trên gối", 120, 1)
    # hình chiếu đứng: nét GA thật, ống nằm ngang như sketch mẫu
    ox, oy = 0.0, R + 5200 + (1700 if seg else 0); P = lambda u, v: (ox + u, oy + v); lo, hi, mo = m["pipe_lo"], m["pipe_hi"], m["mouth"]
    for q in m["geo"]: sk.line(P(q[0], q[1]), P(q[2], q[3]))
    val = {n: v for n, _, v in m["rows"]}
    def horiz(n, u0, u1, v0, v1, dl):
        sk.dim_lin(P(u0, v0), P(u1, v1), P(u0, dl), 0, n); sk.label(P((u0 + u1) / 2 + 480, dl + 125), n)
    def vertd(n, v0, v1, u0, u1, dl):
        sk.dim_lin(P(u0, v0), P(u1, v1), P(dl, v0), 90, n); sk.label(P(dl - 470, (v0 + v1) / 2), n)
    horiz("A13", 0, m["near"], hi, mo, mo + 450); horiz("A12", 0, m["axis"], hi, mo, mo + 850); horiz("A11", 0, m["far"], hi, mo, mo + 1250)
    vertd("A16", hi, mo, 0, m["near"], -500)
    ctr = (lo + hi) / 2
    for n, a, b, k in (("A14", P(0, hi), P(m["near"], mo), 0.42), ("A15", P(0, ctr), P(m["axis"], mo), 0.42)):
        tp = (a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k); sk.dim_al(a, b, b, n, tp); sk.label((tp[0] + (480 if seg else 80), tp[1] - 230), n)
    sk.line(P(m["axis"], mo + 100), P(m["axis"], lo - 200), color=8); sk.line(P(-100, ctr), P(m["far"] + 200, ctr), color=8)
    if m.get("noz"):
        z = m["noz"]; un = m["far"] + 250
        vertd("A17", z["hi"], z["ref"], z["u"] - 100, m["far"] + 100, z["u"] + 550); horiz("A18", m["axis"], z["u"], z["hi"], z["hi"], z["hi"] + 260); vertd("A19", z["lo"], z["hi"], z["u"], z["u"], z["u"] + 1150)
    if seg:
        sk.text(P(-900, ctr + 300), "MIỆNG A", 160, 1); sk.text(P(m["axis"] + 900, mo + 220), "MIỆNG B", 160, 1)
        vv = m["far"] + 1500; sk.dim_lin(P(m["far"], lo), P(m["far"], mo), P(vv, lo), 90, "A17"); sk.label(P(vv - 470, (lo + mo) / 2), "A17")
    if ris:
        vv = m["far"] + 1000 + (700 if m.get("lugd") else 0); sk.dim_lin(P(m["far"], ctr), P(m["far"], mo), P(vv, ctr), 90, "A17"); sk.label(P(vv - 470 if False else vv + 330, (ctr + mo) / 2), "A17")
        for n, a_, b_ in m.get("lugd", []):
            sk.dim_lin(P(m["far"], a_), P(m["far"], b_), P(m["far"] + 850, a_), 90, n); sk.label(P(m["far"] + 850 + 330, (a_ + b_) / 2 - 330), n)
        if m["hop"]:       # bề dày hộp cánh: đo vuông góc 2 mặt 45° gần tim cắt
            un = 1 / math.sqrt(2); L_ = [q for q in m["geo"] if abs(abs(q[0] - q[2]) - abs(q[1] - q[3])) < 3 and math.dist(q[:2], q[2:]) > 0.6 * m["E"]]; sg = 1 if (L_[0][0] - L_[0][2]) * (L_[0][1] - L_[0][3]) > 0 else -1
            c_ = sorted({round(q[1] - sg * q[0], 1) for q in L_}); mid_ = (m["axis"], ctr); t_ = m["hop"][0]; pr = [(a, b) for a in c_ for b in c_ if abs((b - a) * un - t_) < 1]
            if pr:
                a, b = pr[0]; u_ = m["near"] * 0.5 + m["axis"] * 0.5; k0 = (mid_[1] + sg * mid_[0]); pt = lambda c: ((k0 - c) / 2 * sg, (k0 + c) / 2)
                p, q_ = P(*pt(a)), P(*pt(b)); sk.dim_al(p, q_, q_, "A18", ((p[0] + q_[0]) / 2 + 160, (p[1] + q_[1]) / 2 + 160)); sk.label(((p[0] + q_[0]) / 2 + 620, (p[1] + q_[1]) / 2 + 160), "A18")
    names = [n for n, tx, _ in m["rows"] if "gối" in tx and not seg]; prev = 0
    for n, u in zip(names, m["sup"]): horiz(n, prev, u, lo if prev == 0 else lo - 150, lo - 150, lo - 800); prev = u
    top = oy + mo + 1900
    sk.text(P(m["far"] / 2, lo - 1350), "HÌNH CHIẾU BẰNG (nhìn từ trên, co nằm ngang trên gối) – 1:1" if seg else (f"HÌNH CHIẾU ĐỨNG (mặt cắt {m['view']}-{m['view']}, ống xoay nằm ngang) – 1:1" if ris else "HÌNH CHIẾU ĐỨNG (nét GA, ống xoay nằm ngang) – 1:1"), 130, 1)
    sad = []
    if m.get("saddle"):
        q = m["saddle"]; cs = (Cs[3][0] + D + 9000, 0.0); T2 = lambda x, y: (cs[0] + x - q["cx"], cs[1] + y - q["cy"]); g_ = core.walk_view(q["doc"], q["ins"], kinds=("Part",))
        sk.copy_geo(g_, q["s"], (q["cx"] / q["s"], q["cy"] / q["s"]), cs, "SKETCH-QC", None, ("Part",))
        x0, x1 = T2(q["base"][0], 0)[0], T2(q["base"][2], 0)[0]; yb = T2(0, q["base"][1])[1]; e2 = m["E"] / 2
        sk.dim_lin((x1, yb), (cs[0], 0), (cs[0] + e2 + 1200, yb), 90, "A18"); sk.label((cs[0] + e2 + 800, yb / 2), "A18")
        sk.dim_lin((x1, yb), (cs[0], R), (cs[0] + e2 + 1900, yb), 90, "A20"); sk.label((cs[0] + e2 + 1500, yb / 2 + R / 2), "A20")
        sk.dim_lin((x0, yb), (cs[0], -R), (cs[0] - e2 - 1200, yb), 90, "A22"); sk.label((cs[0] - e2 - 1600, (yb - R) / 2 + 300), "A22")
        sk.dim_lin((x0, yb), (x1, yb), (x0, yb - 600), 0, "A19"); sk.label((cs[0] + 500, yb - 460), "A19")
        sk.dim_lin((cs[0] - e2, 0), (cs[0] + e2, 0), (cs[0], R + 900), 0, "A21"); sk.label((cs[0] + 500, R + 1040), "A21")
        sk.text((cs[0], yb - 1300), f"MẶT CẮT GỐI (mặt cắt {q['view']}, nhìn vuông góc mặt cắt xiên) – 1:1", 200, 1)
        sad = [(f"{sec_name} - MAT CAT GOI ({q['view']}) - A18~A21", cs[0] - e2 - 2300, yb - 1700, cs[0] + e2 + 2500, R + 1700)]
    ev = evidence_riser(m, items) if ris else evidence(m, items, sec_docs); bad = [e for e in ev if e["ok"] is False]
    codes = sorted({core.norm_code(str(i["code"])) for i in items if re.search(r"RSD\d" if ris else r"TED\d", str(i["code"]).upper())})
    sk.msp.add_mtext(("CẦN SOÁT | " if bad else "") + f"{sec_name} = ỐNG Ø{D:g} ĐẦU CẮT XIÊN 45° {codes[0]}~{codes[-1][-4:]} dày {t:g} | số đo theo GA đang nạp | 1:1 | " + ", ".join(f"{n} {v:.0f}" for n, _, v in m["rows"]),
                     dxfattribs={"layer": "SKETCH-QC", "color": 1, "char_height": 110, "width": 3 * gap, "style": "ARIAL-BOLD"}).set_location((-R, top + 700))
    rows = [[f"A{i + 1}", f"ID {'landing bar đáy' if seg else 'đầu ống'}, {a}°", round(ID, 1)] for i, a in enumerate((0, 45, 90, 135))] + [[f"A{i + 5}", f"OD miệng ống ngang, {a}°", round(D, 1)] for i, a in enumerate((0, 45, 90, 135))]
    rows += [["A9", "Chu vi đầu ống", round(C, 1)], ["A10", "Chu vi miệng ống ngang", round(C, 1)]] + [[n, tx, round(v, 1)] for n, tx, v in m["rows"]]
    if seg:
        h_ = (m.get("saddle") or {}).get("h"); z = lambda a: "" if h_ is None else f" (thiết kế {h_ + R * math.cos(math.radians(a)):.0f} so với mặt dưới đế)"
        rows += [[f"P{i + 1}", f"PLUMB mặt miệng {'A' if i < 4 else 'B'}, {i % 4 * 90}°", ""] for i in range(8)] + [[f"L{i + 1}", f"LEVEL cao độ mép ngoài miệng {'A' if i < 4 else 'B'}, {i % 4 * 90}°{z(i % 4 * 90)}", ""] for i in range(8)]
    else: rows += [[f"P{i + 1}", f"PLUMB {i * 90}°", ""] for i in range(4)] + [[f"L{i + 1}", f"LEVEL {i * 45}°", ""] for i in range(8)]
    b = lambda c: (c[0] - R - 900, -R - 1000, c[0] + R + 900, R + 500)
    figs = [(f"{sec_name} - MAT CAT BOTTOM - ID A1~A4", *b(Cs[0])), (f"{sec_name} - MAT CAT TOP - OD A5~A8", *b(Cs[1])),
            (f"{sec_name} - {'HINH CHIEU BANG' if seg else 'HINH CHIEU DUNG'} - A11~{'A17' if seg else m['rows'][-1][0]}", -1200 - (700 if seg else 0), oy + lo - 1600, m["far"] + 3300, top), (f"{sec_name} - PLUMB / LEVEL", Cs[2][0] - R - 700, -R - (1300 if seg else 900), Cs[3][0] + R + 700, R + (1000 if seg else 500))]
    figs = figs[:3] + sad + figs[3:]
    os.makedirs(out_dir, exist_ok=True); base = os.path.join(out_dir, f"SKETCH_{sec_name.replace(' ', '_')}"); core.sheet_layouts(sk.doc, figs, codes, f"Mặt cắt {m['view']}" if ris else "GA", not bad, log); sk.doc.saveas(base + ".dxf")
    data = {"section": sec_name, "template": "co-vuong-ghep-tam" if seg else "ong-cat-xien", "ID_bot_lb": round(ID, 2) if seg else None, "H": round(m["far"], 1), "OD": D, "ID": ID, "OD_top": D, **{n: round(v, 1) for n, v in val.items()}, "rows": rows, "dims": sk.json["dims"], "evidence": ev,
            "verified": not bad, "warnings": ["Số đo nozzle và gối theo GA đang nạp; kiểm tra revision trước khi nghiệm thu"] + (["Nozzle nhỏ và lỗ trên co ghép tấm chưa đo – QC đo bổ sung"] if seg else [])}
    json.dump(data, open(base + ".json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    json.dump({"section": sec_name, "units": "mm", "scene": sk.scene, "snap": []}, open(base + ".scene.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    core.pdf_export(sk.doc, base + ".pdf", figs)
    for e in ev: log(f"  kiểm chéo {'✓' if e['ok'] else '✗ LỆCH'} {e['name']}: {e['value']} ↔ {e['check']} {e['check_value']}")
    if bad: log("  ! CẦN SOÁT – " + "; ".join(e["name"] for e in bad))
    log(f"✓ {sec_name} (mẫu ống cắt xiên Ø{D:g}): " + " ".join(f"{n}={v:.0f}" for n, _, v in m["rows"]) + f" → {base}.dxf / .pdf / .json")
    return data
