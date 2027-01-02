"""FLASH BELL: bình nằm ngang hàn vào thân ống (vành tăng cứng ở chân, chỏm ở đầu, có nhiều nozzle).
Ba nguồn: mặt cắt qua bell (OD, tim ống → mặt vành), GA (cao tim), tờ chi tiết bell (chiều dài, từng nozzle). Số lấy từ dim Tekla, nét vẽ dùng để kiểm.
Mốc đo nozzle = mặt vành tăng cứng phía bell. Góc nozzle = góc BELL, 0° như bản vẽ chi tiết."""
import math, re
from collections import Counter, defaultdict
from . import core
from .huong import mui_ten

NHAN_NZ = re.compile(r"[A-Z]{1,2}\d{1,2}[A-Z]?")

def _so(doc, vid): return core.tekla_dim_values([doc], {vid})

def _hop(geo, s, goc=(0.0, 0.0)):
    B = core.part_boxes(geo, s, goc)
    for a in geo.arcs:      # chi tiết chỉ có vòng tròn nguyên
        if a[6] and a[7] not in B: x, y, r = a[1] * s - goc[0], a[2] * s - goc[1], a[3] * s; B[a[7]] = [x - r, y - r, x + r, y + r]
    return {t: b for t, b in B.items() if t.startswith("Part")}

def _tren_mat_cat(model, od):
    """→ (vành, trục, mặt vành tăng cứng, nửa rộng vành, mép vỏ bell) tính từ tim ống; cần thấy đủ vỏ bell và vành"""
    s = model.scale_sec; ra = []
    for r in model.rings:
        R = r.r["shell_out"]; B = core.part_boxes(r.parts, s, r.r["center"])
        for ax in core.PLAN_AXES:
            H = [core._ac(b, ax) for b in B.values()]
            vo = [h for h in H if h[0] > R and h[1] - h[0] > 100 and abs(h[2] + od / 2) <= 3 and abs(h[3] - od / 2) <= 3]
            vanh = [h for h in H if h[0] > R and h[1] - h[0] <= 40 and h[3] - h[2] > od + 100 and abs(h[2] + h[3]) <= 4]
            for v in vo:
                for w in vanh:
                    if abs(v[0] - w[1]) <= 5: ra.append((r, ax, w[1], (w[3] - w[2]) / 2, v[0]))
    return ra[0] if ra else None

def _tren_ga(model, od):
    """tâm vòng tròn OD bell trên GA: (lệch tim ống, cao từ đáy landing bar)"""
    S = model.scale_ga; c = Counter()
    for b in _hop(model.ga["geo"], S, (model.cx_ga, model.yb_ga * S)).values():      # Tekla hay xuất vòng tròn thành nhiều đoạn thẳng
        x, y = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
        if abs(b[2] - b[0] - od) <= 4 and abs(b[3] - b[1] - od) <= 4 and abs(x) < model.OD_top / 2 and 0 < y < model.H: c[(round(x, 1), round(y, 1))] += 1
    if c: return c.most_common(1)[0][0]
    for a in model.ga["geo"].arcs:
        x, y = a[1] * S - model.cx_ga, (a[2] - model.yb_ga) * S
        if abs(a[3] * S - od / 2) <= 3 and abs(x) < model.OD_top / 2 and 0 < y < model.H: c[(round(x, 1), round(y, 1))] += 1
    return c.most_common(1)[0][0] if c else None

def _chi_tiet(docs, od, nua_vanh):
    """hình cắt dọc bell: có thân rộng đúng OD, chỏm và vành tăng cứng cùng bề rộng như mặt cắt"""
    tot = None
    for d in docs:
        for vid, ins in core.group_views(d).items():
            s = core.view_title(d, ins)[2]
            if len(ins) < 15 or not s: continue
            so = _so(d, vid)
            if not any(abs(v - od) <= 1 for v in so): continue
            g = core.walk_view(d, ins); B = _hop(g, s)
            for t, b in B.items():
                if abs(b[3] - b[1] - od) > 3 or b[2] - b[0] < 0.8 * od: continue
                yc = (b[1] + b[3]) / 2
                for w in B.values():
                    if w[2] - w[0] > 40 or abs(w[3] - w[1] - 2 * nua_vanh) > 4 or abs((w[1] + w[3]) / 2 - yc) > 3: continue
                    for sg, mat in ((-1, w[0]), (1, w[2])):      # sg: chiều từ vành ra chỏm
                        if abs((b[2] if sg < 0 else b[0]) - mat) > 5: continue
                        mut = [c for c in B.values() if abs(c[3] - c[1] - od) <= 6 and abs((c[1] + c[3]) / 2 - yc) <= 4 and abs((c[2] if sg < 0 else c[0]) - (b[0] if sg < 0 else b[2])) <= 5]
                        if not mut: continue
                        dai = max((mat - c[0]) if sg < 0 else (c[2] - mat) for c in mut)
                        if tot is None or s < tot["s"]: tot = {"doc": d, "vid": vid, "ins": ins, "s": s, "g": g, "B": B, "mat": mat, "yc": yc, "sg": sg, "dai": dai, "so": so, "chom": {t_ for t_, c_ in B.items() if c_ in mut or c_[3] - c_[1] > 0.9 * od and abs((c_[1] + c_[3]) / 2 - yc) <= 4 and c_[2] - c_[0] < 0.4 * od and (c_[2] <= b[0] + 5 if sg < 0 else c_[0] >= b[2] - 5)}, "ten": core.view_title(d, ins)[1]}
    return tot

def _nhan(doc, ins):
    """nhãn nozzle (F1, N2…) → đầu mũi tên"""
    ra = {}
    for e in ins:
        if not e.dxf.name.startswith("Text"): continue
        t = [x.dxf.text.strip() for x in doc.blocks[e.dxf.name].query("TEXT")]
        if len(t) == 1 and NHAN_NZ.fullmatch(t[0]):
            p = mui_ten(doc, e)
            if p: ra[t[0]] = p[0]
    return ra

def _chua(B, p, s, od, nho=15, canh=False):
    """các chi tiết nhỏ hơn nửa bell chứa đầu mũi tên"""
    x, y = p[0] * s, p[1] * s
    return [b for b in B.values() if b[0] - 20 <= x <= b[2] + 20 and b[1] - 20 <= y <= b[3] + 20 and nho < (b[2] - b[0] if not canh else min(b[2] - b[0], b[3] - b[1])) < od / 2]

def _goc_bell(doc, od, day, nhan):
    """góc từng nozzle quanh bell: từ các mặt cắt ngang có chữ 0°/90°/180°/270° (chiều quay lấy đúng theo chữ)"""
    ra = defaultdict(set)
    for vid, ins in core.group_views(doc).items():
        s = core.view_title(doc, ins)[2]; N = _nhan(doc, ins) if s else {}
        N = {k: p for k, p in N.items() if k in nhan}
        if not N: continue
        g = core.walk_view(doc, ins); c = Counter((round(a[1], 2), round(a[2], 2)) for a in g.arcs if min(abs(a[3] * s - od / 2), abs(a[3] * s - od / 2 + day)) <= 1.5)
        if not c: continue
        cx, cy = c.most_common(1)[0][0]; huong = {}
        for t in g.texts:
            if t[0] == "Text" and re.fullmatch(r"(0|90|180|270)°", t[4].strip()): huong[int(t[4].strip()[:-1])] = round(math.degrees(math.atan2(t[2] - cy, t[1] - cx)) / 90) * 90 % 360
        if 0 not in huong or not (90 in huong or 270 in huong): continue
        q = (huong[90] - huong[0]) % 360 if 90 in huong else (huong[0] - huong[270]) % 360
        if q not in (90, 270) or any((huong[0] + (1 if q == 90 else -1) * k - v) % 360 for k, v in huong.items()): continue
        B = _hop(g, s)
        for k, p in N.items():
            thang, xien = [], []; tx, ty = p[0] * s - cx * s, p[1] * s - cy * s
            for b in _chua(B, p, s, od, canh=True):
                mx, my = (b[0] + b[2]) / 2 - cx * s, (b[1] + b[3]) / 2 - cy * s; ro, ca = b[2] - b[0], b[3] - b[1]
                # tim chi tiết trùng trục đứng hoặc trục ngang qua tâm bell: nozzle nằm đúng 0/90/180/270
                if abs(mx) <= 2 and ro < od / 2 and abs(ty) > 0.3 * od / 2 and max(my + ca / 2, 0) * (ty > 0) + max(ca / 2 - my, 0) * (ty < 0) > 0.97 * od / 2: thang.append(90 if ty > 0 else 270)
                elif abs(my) <= 2 and ca < od / 2 and abs(tx) > 0.3 * od / 2 and max(mx + ro / 2, 0) * (tx > 0) + max(ro / 2 - mx, 0) * (tx < 0) > 0.97 * od / 2: thang.append(0 if tx > 0 else 180)
                elif ro < od / 2 and ca < od / 2 and math.hypot(mx, my) > 0.9 * od / 2: xien.append(math.degrees(math.atan2(my, mx)))
            doi = lambda v: ((v - huong[0]) * (1 if q == 90 else -1)) % 360
            if thang: ra[k] |= {round(doi(v)) for v in thang}
            else:      # nozzle xiên: ít nhất hai chi tiết cùng cho một góc mới nhận
                x = [v for v in xien if sum(abs((v - w + 180) % 360 - 180) <= 0.5 for w in xien) >= 2]
                if x: ra[k].add(round(doi(x[0])) % 360)
    return {k: v.pop() for k, v in ra.items() if len(v) == 1}

def tim(model):
    """→ None hoặc toàn bộ số đo bell. Không thấy bell trên mặt cắt thì để nguyên 'chi tiết ngoài vỏ chưa đo'."""
    it = next((i for i in model.items if (core.norm_code(str(i["code"])).startswith("FLB") or "BELL" in str(i.get("type") or "").upper()) and re.match(r"PD\d", str(i["profile"]).upper())), None)
    if not it: return None
    od, day = (float(v) for v in re.match(r"PD(\d+(?:\.\d+)?)X(\d+(?:\.\d+)?)", it["profile"].upper()).groups()); m = _tren_mat_cat(model, od)
    if not m: return None
    r, ax, mat, nua, mep = m; docs = list(dict.fromkeys(list(model.sec_docs_) + list(getattr(model, "sec_docs", None) or [])))
    d_ = next(d for d in docs if r.view_id in core.group_views(d)); ghi = [v for v in _so(d_, r.view_id) if abs(v - mat) <= 2]
    k = {"ma": core.norm_code(str(it["code"])), "od": od, "day": day, "r": r, "ax": ax, "goc": core.PLAN_AXES[ax], "mat": ghi[0] if len(ghi) == 1 else mat, "mat_hinh": mat, "mat_ghi": len(ghi) == 1, "nua": nua, "L": it["length"], "nz": [], "thieu": [], "ct": None}
    k["ga"] = _tren_ga(model, od); k["mut"] = k["mat"] + (mep - mat) + it["length"] if it["length"] else None; k["dai"] = k["mut"] - k["mat"] if k["mut"] else None
    c = k["ct"] = _chi_tiet(docs, od, nua)
    if c:
        ghi_dai = [v for v in c["so"] if abs(v - c["dai"]) <= 2]; c["ghi_dai"] = ghi_dai[0] if len(ghi_dai) == 1 else None
        c["ghi_mut"] = next((v for v in c["so"] if k["mut"] and abs(v - k["mut"]) <= 2), None)
        N = _nhan(c["doc"], c["ins"]); G = _goc_bell(c["doc"], od, day, N); day_ = sorted(c["so"])
        ke = [(v, 0) for v in day_] + [(a + b, 1) for i, a in enumerate(day_) for b in day_[i:]] + ([(c["ghi_dai"] - a, 1) for a in day_] if c["ghi_dai"] else [])      # dim thẳng, rồi dim nối tiếp
        khong = next((t for t in c["g"].texts if t[0] == "Text" and t[4].strip() == "0°"), None); tren = 1 if khong is None or khong[2] * c["s"] > c["yc"] else -1
        for ten, p in sorted(N.items()):
            V = []
            for b in _chua(c["B"], p, c["s"], od):
                x = c["sg"] * ((b[0] + b[2]) / 2 - c["mat"]); q = sorted((z, abs(v - x), v) for v, z in ke if abs(v - x) <= 1)
                if q and x > 0: V.append((q[0][2], x, b))
            g = G.get(ten); gt = Counter(v[0] for v in V).most_common(1)
            if not gt or g is None: k["thieu"].append(ten); continue
            v = gt[0][0]; L = [q for q in V if q[0] == v]; y = [(q[2][1] + q[2][3]) / 2 - c["yc"] for q in L]; can = tren * od / 2 * math.cos(math.radians(g))
            khop = all(z * can > 0 and max(abs(q[2][1] - c["yc"]), abs(q[2][3] - c["yc"])) >= abs(can) - 5 for z, q in zip(y, L)) if g in (0, 180) else any(abs(z - can) <= 5 for z in y)      # góc đọc ở mặt cắt ngang phải đúng chỗ nozzle nằm trên hình dọc
            if g in (0, 180) and not khop: khop = any(abs(max((q[2][1] - c["yc"], q[2][3] - c["yc"]), key=lambda w: w * can) - can) <= 250 for q in L)
            k["nz"].append({"ten": ten, "d": v, "hinh": L[0][1], "goc": g, "khop": khop, "y": can, "thang": v in day_})
        k["nz"].sort(key=lambda n: n["d"])
    return k

def bang_chung(k, model):
    ev = []; a = lambda n, v, s, c, cv, ok, note="": ev.append({"name": n, "value": v, "source": s, "check": c, "check_value": cv, "ok": ok, "note": note})
    a(f"Flash bell {k['ma']}: tim ống → mặt vành", k["mat"] if k["mat_ghi"] else round(k["mat"], 1), f"dim Tekla mặt cắt {k['r'].view_num}" if k["mat_ghi"] else "nét mặt cắt", "nét mặt cắt", round(k["mat_hinh"], 1), True if k["mat_ghi"] else None, "" if k["mat_ghi"] else "bản vẽ không ghi số này")
    a(f"Flash bell {k['ma']}: cao tim", round(k["ga"][1], 1) if k["ga"] else None, "vòng OD bell trên GA", "", None, None if k["ga"] else False, "" if k["ga"] else "không thấy vòng tròn bell trên GA, QC đo bổ sung")
    c = k["ct"]
    if not c: a(f"Flash bell {k['ma']}: tờ chi tiết", "chưa nạp", "các tờ đã nạp", "hình cắt dọc bell", None, False, "CHƯA đo nozzle trên bell; nạp thêm tờ FLASH BELL DETAIL"); return ev
    a(f"Flash bell {k['ma']}: tim ống → mút", c["ghi_mut"], f"dim Tekla mặt cắt {c['ten']}", "mặt vành + chiều dài checklist", round(k["mut"], 1) if k["mut"] else None, c["ghi_mut"] is not None and abs(c["ghi_mut"] - k["mut"]) <= 1.0)
    a(f"Flash bell {k['ma']}: mặt vành → mút", c["ghi_dai"], f"dim Tekla mặt cắt {c['ten']}", "chiều dài checklist + khe vành", round(k["dai"], 1) if k["dai"] else None, c["ghi_dai"] is not None and abs(c["ghi_dai"] - k["dai"]) <= 1.0)
    for n in k["nz"]: a(f"Nozzle {n['ten']} trên bell", f"{n['d']:g} / {n['goc']}°", "dim Tekla, mặt cắt ngang bell", "nét hình dọc bell", round(n["hinh"], 1), n["khop"], "" if n["khop"] else "góc trên mặt cắt ngang không khớp vị trí trên hình dọc")
    if k["thieu"] or not k["nz"]: a("Nozzle trên bell chưa đọc được", ", ".join(k["thieu"]) or "tất cả", "nhãn trên tờ chi tiết", "dim và góc", None, False, "QC đo bổ sung")
    return ev

def ve(sk, k, model, X, ten_moi, rows):
    """hai hình: PLAN (chép mặt cắt qua bell) và cắt dọc bell (chép tờ chi tiết). → [(tên, khung)]"""
    r, s = k["r"], model.scale_sec; R = model.OD_top / 2; figs = []; ax = k["ax"]; ngang = ax in ("+x", "-x"); ma = k["ma"]; rb = k["od"] / 2
    vuon = max([0] + [core._ac(b, ax)[1] for b in core.part_boxes(r.parts, s, r.r["center"]).values()]); C = (X + max(vuon, R) + 2600, 0.0)
    P = lambda a, c: (C[0] + core.ac_xy(ax, a, c)[0], C[1] + core.ac_xy(ax, a, c)[1])
    sk.copy_geo(r.geo, s, (r.r["center"][0] / s, r.r["center"][1] / s), C, "SKETCH-QC", None, ("Part", "Mark"), skip_small_mm=600, allowed_codes=list(model.codes_all) + [ma, "00" + ma, str(next(i["code"] for i in model.items if core.norm_code(str(i["code"])) == ma))])
    for a in range(0, 360, 90): sk.text(core.ang_pt(C, R * 0.88, a + 4), f"{a}°", 125)
    sk.line(P(-R - 300, 0), P(vuon + 250, 0), color=8); sk.line(P(0, -R - 300), P(0, R + 300), color=8)
    for sg in (-1, 1):
        n = ten_moi(); e = max(r.r.get("lb_out", 0), R) + 700; sk.dim_lin(P(0, 0), P(k["mat"], sg * k["nua"]), P(0, sg * e), 0 if ngang else 90, n); sk.label(P(k["mat_hinh"] / 2 - 700, sg * (e + 200)), n)
        u = core.ac_xy(ax, 0, sg); phia = round(math.degrees(math.atan2(-u[0], u[1]))) % 360
        rows.append([n, f"Flash bell {ma}: tim ống → mặt vành tăng cứng, mép phía {phia}° (hai số bằng nhau thì bell vuông góc thân ống)", round(k["mat"], 1)])
    n = ten_moi(); q = vuon + 450; sk.dim_lin(P(vuon - 100, -rb), P(vuon - 100, rb), P(q, 0), 90 if ngang else 0, n); sk.label(P(q + 250, 500), n); rows.append([n, f"Flash bell {ma}: OD thân bell (PD{k['od']:g}x{k['day']:g})", k["od"]])
    lo = max(r.r.get("lb_out", 0), R) + 1100; sk.text((C[0], -lo - 400), f"SECTION {r.view_num}-{r.view_num} - FLASH BELL {ma} AT {k['goc']}° - SCALE 1:1", 200, 1)
    x0, x1 = (C[0] - max(vuon + 900 if ax == "-x" else lo, 3900), C[0] + max(vuon + 900 if ax == "+x" else lo, 3900)); figs.append((f"{model.name} - FLASH BELL SECTION ({r.view_num}) - {ma}", x0, -max(lo, vuon if ax == "-y" else 0) - 800, x1, max(lo, vuon + 900 if ax == "+y" else 0) + 300)); X = x1 + 3000
    c = k["ct"]
    if not c: return figs
    dai = c["ghi_dai"] or c["dai"]; mut = c["ghi_mut"] or k["mut"]; M = (X + dai + 1500, 0.0); T = lambda x, y: (M[0] + c["sg"] * -1 * (x - c["mat"]), M[1] + (y - c["yc"])) if c["sg"] > 0 else (M[0] + x - c["mat"], M[1] + y - c["yc"])      # chỏm luôn ở bên trái
    gan = {t for t, b in c["B"].items() if max(abs(b[1] - c["yc"]), abs(b[3] - c["yc"])) <= k["nua"] + 120 and -60 <= c["sg"] * ((b[0] + b[2]) / 2 - c["mat"]) + k["mat"] - R + 200}; g = c["g"]; z = c["s"]
    def nua_bao(D):
        h = []
        for q in D:
            while len(h) > 1 and (h[-1][0] - h[-2][0]) * (q[1] - h[-2][1]) - (h[-1][1] - h[-2][1]) * (q[0] - h[-2][0]) <= 0: h.pop()
            h.append(q)
        return h
    for t in c["chom"]:      # chỏm: Tekla vẽ hàng trăm đường sinh, chỉ giữ đường bao
        D = sorted({(round(u, 1), round(v, 1)) for q in g.segs if q[6] == t for u, v in (T(q[1] * z, q[2] * z), T(q[3] * z, q[4] * z))})
        for L in (nua_bao(D), nua_bao(D[::-1])):
            for a, b in zip(L, L[1:]): sk.line(a, b)
    gan -= c["chom"]
    for q in g.segs:
        if q[6] in gan: sk.line(T(q[1] * z, q[2] * z), T(q[3] * z, q[4] * z))
    for a in g.arcs:
        if a[7] not in gan: continue
        p = T(a[1] * z, a[2] * z)
        if a[6]: sk.circle(p, a[3] * z)
        else: sk.arc(p, a[3] * z, *((a[4], a[5]) if c["sg"] < 0 else ((180 - a[5]) % 360, (180 - a[4]) % 360)))
    sk.line((M[0] - dai - 250, M[1]), (M[0] + k["mat"] + 250, M[1]), color=8); xt = M[0] + k["mat"]; sk.line((xt, -rb - 900), (xt, rb + 900), color=8); sk.text((xt + 420, -rb - 800), "DUCT CL", 130)
    khong = next((t for t in g.texts if t[0] == "Text" and t[4].strip() == "0°"), None); tren = 1 if khong is None or khong[2] * z > c["yc"] else -1
    bac = {1: 0, -1: 0}; cot = M[0] + 560      # mỗi nozzle một đường dim, nhãn xếp cột ngay sau mặt vành
    def dim(x, y, sg, v, chu, mo):
        yb = M[1] + sg * (rb + 750 + 420 * bac[sg]); bac[sg] += 1; n = ten_moi()
        if v == int(v): sk.ghi[n] = int(v)
        sk.dim_lin((M[0] - x, M[1] + y), (M[0], M[1] + sg * k["nua"]), (M[0], yb), 0, n); sk.label((cot, yb), n); sk.text((cot + 260, yb - 55), chu, 120, align="LEFT"); rows.append([n, mo, v]); return yb
    for nz in k["nz"]:
        y = nz["y"]; sg = 1 if y > 0.3 * rb else -1; ngoai = rb + 180 if abs(y) > 0.3 * rb else 0
        dim(nz["d"], math.copysign(ngoai, y) if ngoai else y, sg, nz["d"], f"{nz['ten']} - BELL {nz['goc']}°", f"Nozzle {nz['ten']} trên flash bell: mặt vành tăng cứng → tim nozzle, góc bell {nz['goc']}°")
        sk.text((M[0] - nz["d"] - 260, M[1] + (math.copysign(rb + 330, y) if ngoai else y + 330)), nz["ten"], 150)
    dim(dai, 0, 1, dai, "BELL LENGTH", f"Flash bell {ma}: mặt vành tăng cứng → mút chỏm")
    n = ten_moi(); yb = M[1] + rb + 750 + 420 * bac[1] + 100
    if mut == int(mut): sk.ghi[n] = int(mut)
    sk.dim_lin((M[0] - dai, M[1]), (xt, rb + 900), (xt, yb), 0, n); sk.label((xt + 330, yb), n); rows.append([n, f"Flash bell {ma}: tim ống → mút chỏm", mut])
    day = rb + 750 + 420 * max(bac[-1], 1) + 500; sk.text((M[0] - dai / 2 + k["mat"] / 2, -day - 100), f"FLASH BELL {ma} - LONGITUDINAL SECTION {c['ten'] or ''} - NOZZLES FROM STIFFENER RING FACE", 140, 1)
    g_ = (M[0] - dai / 2 + k["mat"] / 2); figs.append((f"{model.name} - FLASH BELL NOZZLES - {ma}", min(M[0] - dai - 700, g_ - 4200), -day - 500, max(xt + 900, g_ + 4200), yb + 500)); return figs
