# -*- coding: utf-8 -*-
"""NOZZLE THEO NHÃN BẢN VẼ: đọc nhãn N… trên mặt cắt, theo mũi tên tìm đúng nozzle, tính góc, OD và KÍCH THƯỚC CUNG trên mặt ngoài vỏ.
Mọi số lấy từ hình học: trục nozzle = đường giữa hai cạnh song song hướng ra tâm; điểm trên vỏ = giao của trục với vòng OD.
Nhãn nào không tìm ra nozzle thì trả về trong 'thieu' để cảnh báo, không bỏ qua im lặng."""
import math, re
from collections import Counter, defaultdict
NHAN = re.compile(r"N\d{1,3}[A-Z]?")

def nhan_view(d, inserts, walk_view):
    """{tên: [(x, y) mũi tên hoặc điểm đầu đường dẫn]} – toạ độ bản vẽ; mỗi block Text- có đúng chữ N… """
    ra = {}
    for e in inserts:
        if not e.dxf.name.startswith("Text"): continue
        chu = [x.dxf.text.strip() for x in d.blocks[e.dxf.name] if x.dxftype() == "TEXT"]
        ten = [c for c in chu if NHAN.fullmatch(c)]
        if len(ten) != 1: continue
        w = walk_view(d, [e]); t = next(q for q in w.texts if q[4].strip() == ten[0]); goc = (t[1], t[2])
        C = Counter((round(p, 2), round(q, 2)) for s in w.segs for p, q in ((s[1], s[2]), (s[3], s[4])))
        P = [p for p, n in C.items() if n >= 3] or list(C)            # mũi tên: nhiều nét chụm một điểm; không có thì lấy điểm xa chữ nhất
        if P: ra.setdefault(ten[0], []).append(max(P, key=lambda p: math.dist(p, goc)))
    return ra

def _truc(S, R):
    """các đoạn của 1 chi tiết (mm, gốc tâm ống) → (góc điểm trên vỏ theo quy ước 0° đỉnh ngược kim đồng hồ, bề rộng, mút trong, mút ngoài, độ nghiêng trục so với phương hướng tâm) hoặc None"""
    P = [(q[0], q[1]) for q in S] + [(q[2], q[3]) for q in S]
    mx = (min(p[0] for p in P) + max(p[0] for p in P)) / 2; my = (min(p[1] for p in P) + max(p[1] for p in P)) / 2; r = math.hypot(mx, my)
    if r < 1: return None
    tam = math.atan2(my, mx); huong = Counter()
    for x1, y1, x2, y2 in S:
        L = math.hypot(x2 - x1, y2 - y1)
        if L < 8: continue
        a = math.atan2(y2 - y1, x2 - x1); lech = (a - tam + math.pi / 2) % math.pi - math.pi / 2       # về trong ±90° quanh phương hướng tâm
        if abs(lech) < math.radians(30): huong[round(math.degrees(lech), 1)] += L
    if not huong: return None
    top = huong.most_common(1)[0][0]; gan = [(k, v) for k, v in huong.items() if abs(k - top) <= 0.5]
    a = tam + math.radians(sum(k * v for k, v in gan) / sum(v for _, v in gan)); u = (math.cos(a), math.sin(a)); v = (-u[1], u[0])
    c = [p[0] * v[0] + p[1] * v[1] for p in P]; t = [p[0] * u[0] + p[1] * u[1] for p in P]; off = (min(c) + max(c)) / 2
    if abs(off) >= R: return None
    tt = math.sqrt(R * R - off * off); x, y = tt * u[0] + off * v[0], tt * u[1] + off * v[1]
    return {"goc": (math.degrees(math.atan2(y, x)) - 90) % 360, "w": max(c) - min(c), "t0": min(t) - tt, "t1": max(t) - tt, "off": off, "u": u,
            "nghieng": math.degrees(a) - math.degrees(math.atan2(y, x)), "p": (x, y)}

def tim(r, s, nhan, bo_tops=(), rmax=800):
    """r: vành (r.parts, r.r); nhan: {tên: [mũi tên]} → ([nozzle], [tên không tìm ra]). Nozzle đã đo như cụm lớn (bo_tops) thì chỉ trả tên cụm."""
    cx, cy = r.r["center"]; R = r.r["shell_out"]; G = defaultdict(list)
    for kind, x1, y1, x2, y2, col, top in r.parts.segs:
        if kind == "Part": G[top].append((x1 * s - cx, y1 * s - cy, x2 * s - cx, y2 * s - cy))
    H = {}
    for top, S in G.items():
        P = [p for q in S for p in (q[:2], q[2:])]; b = (min(p[0] for p in P), min(p[1] for p in P), max(p[0] for p in P), max(p[1] for p in P))
        rr = [math.hypot(*p) for p in P]
        if max(b[2] - b[0], b[3] - b[1]) > 900 or max(rr) < R - 5 or min(rr) > R + 80 or max(rr) > R + rmax: continue
        k = _truc(S, R)
        if k and 12 <= k["w"] <= 700 and k["t0"] <= 80 and k["t1"] >= -5: H[top] = (b, k)
    ra, thieu, lon = [], [], {}
    for ten, tips in sorted(nhan.items(), key=lambda t: int(re.sub(r"\D", "", t[0]))):
        q = [(x * s - cx, y * s - cy) for x, y in tips]
        def xa(b): return min(math.hypot(max(b[0] - x, 0, x - b[2]), max(b[1] - y, 0, y - b[3])) for x, y in q)
        g = [t for t in bo_tops if t in G and xa((min(min(z[0], z[2]) for z in G[t]), min(min(z[1], z[3]) for z in G[t]), max(max(z[0], z[2]) for z in G[t]), max(max(z[1], z[3]) for z in G[t]))) < 60]
        c = sorted((xa(b), -(k["t1"] - k["t0"]), t) for t, (b, k) in H.items() if t not in bo_tops and xa(b) <= 150)
        if g and (not c or c[0][0] > 5): lon[ten] = g; continue
        if not c: thieu.append(ten); continue
        k = H[c[0][2]][1]; cung = [t for t, (b, k2) in H.items() if abs((k2["goc"] - k["goc"] + 180) % 360 - 180) * math.pi / 180 * R <= 4 and t not in bo_tops]     # khớp nối, ống cùng trục
        chinh = max(cung, key=lambda t: H[t][1]["t1"] - H[t][1]["t0"]); k = H[chinh][1]                    # chi tiết dài nhất cho trục chính xác nhất
        cung.sort(key=lambda t: (-round(H[t][1]["t1"]), H[t][1]["w"]))                                     # đứng đầu = vươn ra xa nhất: ống hoặc khớp nối, không phải tấm ốp gia cường sát vỏ
        gc = round(k["goc"]) if abs(k["goc"] - round(k["goc"])) <= 0.05 else k["goc"]                    # góc thiết kế là số tròn: bỏ sai số xuất hình
        ra.append({"ten": ten, "goc": gc % 360, "goc_do": k["goc"], "od": H[cung[0]][1]["w"], "tops": cung, "p": k["p"], "u": k["u"], "nghieng": k["nghieng"], "t1": max(H[t][1]["t1"] for t in cung), "boxes": [H[t][0] for t in cung], "ws": [H[t][1]["w"] for t in cung]})
    return ra, thieu, lon

def chuoi_cung(ds, R):
    """nozzle cùng phía một đường góc 0/90/180/270 → chuỗi cung nối tiếp từ đường góc ra ngoài: [(góc đầu, góc cuối, tên đầu, tên cuối, dài)]"""
    nh = defaultdict(list)
    for n in ds:
        ax = round(n["goc"] / 90) % 4 * 90; d = (n["goc"] - ax + 180) % 360 - 180
        nh[(ax, d >= 0)].append((abs(d), d, n["ten"]))
    ra = []
    for (ax, _), L in sorted(nh.items()):
        truoc, ten = 0.0, f"{ax}°"
        for _, d, t in sorted(L):
            if abs(d - truoc) * math.pi / 180 * R >= 0.5: ra.append((ax + truoc, ax + d, ten, t, abs(d - truoc) * math.pi / 180 * R))
            truoc, ten = d, t
    return ra

# ----------------------------------------------------------------------------- CHI TIẾT LẮP SAU (không thuộc phần đo)
DIA = ("RPD",)          # đĩa manhole / rupture disc: giữ cổ và mặt bích hàn liền vỏ
def _mui(d, inserts, walk_view, view_marks, norm_code):
    ra = defaultdict(list)
    for k, es in view_marks(d, inserts).items():
        for e in es:
            c = Counter((round(p, 2), round(q, 2)) for w in walk_view(d, [e]).segs for p, q in ((w[1], w[2]), (w[3], w[4])))
            ra[norm_code(k)] += [p for p, n in c.most_common(1) if n >= 3]
    return ra

def so_ghi(r, d, core, s, axis, v):
    """số tim → mặt cổ theo dim trên bản vẽ: dim tổng tính từ tim ống trừ dim đoạn bắt đầu đúng tại mặt cổ (vd 4130 − 250). Chỉ nhận khi khớp hình trong 1 mm và ra một số duy nhất"""
    cx, cy = r.r["center"]; tong, doan = set(), set()
    for e in core.group_views(d)[r.view_id]:
        if not e.dxf.name.startswith("StraightDimension"): continue
        w = core.walk_view(d, [e]); so = [m.group(1) for q in w.texts if (m := re.fullmatch(r"\[(\d+)\]", q[4].strip()))]
        if len(so) != 1 or not w.segs: continue
        a = [core._ac((x * s - cx, y * s - cy) * 2, axis)[0] for q in w.segs for x, y in ((q[1], q[2]), (q[3], q[4]))]; so = int(so[0]); vuot = 1.2 * s      # nét dim Tekla vượt đường gióng 1.2 mm giấy
        if abs(min(a) + vuot) < 2: tong.add(so)
        if abs(min(a) + vuot - v) < 2: doan.add(so)
    ra = {t - q for t in tong for q in doan if abs(t - q - v) <= 1.0}
    return ra.pop() if len(ra) == 1 else None

def bo_lap_sau(model, r, d, core, log):
    """đĩa manhole (nhãn RPD) cắt tại mặt bích cổ; ống nối sau bình (nhãn mã không thuộc section) cắt tại chỗ bắt đầu ống. Ghi r.bo = block không vẽ, r.bo_ma = nhãn không vẽ"""
    s = model.scale_sec; cx, cy = r.r["center"]; R = r.r["shell_out"]; r.bo, r.bo_ma = set(), set()
    T = _mui(d, core.group_views(d)[r.view_id], core.walk_view, core.view_marks, core.norm_code); B = core.part_boxes(r.parts, s, (cx, cy))
    cua = {core.norm_code(str(i["code"])) for i in model.items}; Bg = core.part_boxes(model.ga["geo"], model.scale_ga, (0.0, model.yb_ga * model.scale_ga))
    for a in r.apps:
        def ac(t): return core._ac(B[t], a["axis"])
        def trong(x, y):
            q = core._ac((x, y, x, y), a["axis"]); return q[0] > R and a["c0"] - 30 <= q[2] <= a["c1"] + 30
        for ma, ps in T.items():
            ps = [(x * s - cx, y * s - cy) for x, y in ps]; ps = [p for p in ps if trong(*p)]
            if not ps: continue
            if ma.startswith(DIA) and a["face"] is not None and a["pipe"]: moc = a["face"] - 0.5
            elif ma not in cua and a["face"] is not None:
                gan = [t for t in a["tops"] if any(B[t][0] - 10 <= x <= B[t][2] + 10 and B[t][1] - 10 <= y <= B[t][3] + 10 for x, y in ps) and ac(t)[3] - ac(t)[2] <= 0.5 * a["body_w"]]
                if not gan: continue
                moc = min(ac(t)[0] for t in gan)
            else: continue
            bo = {t for t in a["tops"] if ac(t)[0] >= moc}; con = [t for t in a["tops"] if t not in bo]
            if not bo or not con or max(ac(t)[1] for t in con) > moc + 60: continue           # cắt không gọn → giữ nguyên, không bỏ liều
            cu = a["reach"]; a["tops"] = con; a["reach"] = max(ac(t)[1] for t in con); a["reach_dim"] = a["reach"]; a["cu"] = cu
            if a["face"] is not None and a["reach"] - a["face"] < 10: a["face"] = None
            a["ghi"] = so_ghi(r, d, core, s, a["axis"], a["reach"])
            r.bo |= bo; r.bo_ma.add(ma); log(f"  bỏ chi tiết lắp sau {ma} (mặt cắt {r.view_num}): đo tới {a['reach']:.1f} thay vì {cu:.1f}")
            for e in model.app_elev:
                if abs(e["reach"] - cu) < 1.5 and e["pipe"]:
                    model.bo_ga |= {t for t in e.get("tops", ()) if core._ac([B_ - o for B_, o in zip(Bg[t], (model.cx_ga, 0, model.cx_ga, 0))], e["axis"])[0] >= moc - 1.5}; e["reach"] = a["reach"]; e["face"] = None

def tach_phia_sau(nz):
    """mặt cắt trên nhìn thấy cả nozzle của mặt cắt dưới nằm khuất phía sau: chi tiết trùng hệt với nozzle khác thì trả về cho nozzle đó"""
    trung = lambda a, b: all(abs(x - y) < 0.7 for x, y in zip(a, b))
    for n in nz:
        khac = [b for m in nz if m is not n and m["ten"] != n["ten"] for b in m["boxes"]]
        rieng = [i for i, b in enumerate(n["boxes"]) if not any(trung(b, k) for k in khac)]
        if rieng and len(rieng) < len(n["boxes"]): n["_giu"] = rieng
    for n in nz:
        g = n.pop("_giu", None)
        if g: n["boxes"] = [n["boxes"][i] for i in g]; n["ws"] = [n["ws"][i] for i in g]; n["tops"] = [n["tops"][i] for i in g]
        n["od"] = n["ws"][0]

def cao_do(model):
    """cao độ tim nozzle nhỏ trên hình cạnh GA. Gom chi tiết nhỏ sát vỏ có chiều cao đúng OD theo cao độ; số cao độ phải bằng số mặt cắt có nozzle,
    số cái ở mỗi cao độ phải bằng số nozzle của mặt cắt đó, và cao độ dưới ứng với mặt cắt dưới. Không khớp đủ thì để trống, QC đo."""
    from .core import part_boxes
    R = model.OD_top / 2
    for r in model.rings:
        for n in r.nz: n["cao"] = None
    for phia in (90, 270):
        V = [(r, [n for n in r.nz if abs((n["goc"] - phia + 180) % 360 - 180) <= 30]) for r in model.rings]; V = [(r, L) for r, L in V if L]
        if not V: continue
        od = {round(n["od"], 1) for _, L in V for n in L}; ung = []
        for ben in (-1, 1):
            h = Counter()
            for b in part_boxes(model.ga["geo"], model.scale_ga, (0.0, model.yb_ga * model.scale_ga)).values():
                x0, x1 = sorted((ben * (b[0] - model.cx_ga), ben * (b[2] - model.cx_ga)))
                if R - 130 <= x0 and x1 <= R + 130 and x1 - x0 < 150 and 0 < b[1] and b[3] < model.H and any(abs(b[3] - b[1] - o) <= 1.5 for o in od): h[round((b[1] + b[3]) / 2)] += 1
            if len(h) == len(V) and [h[z] for z in sorted(h)] == [len(L) for _, L in V]: ung.append(sorted(h))
        if len(ung) == 1:
            for z, (_, L) in zip(ung[0], V):
                for n in L: n["cao"] = z

def phan_tich(model, core, log=print):
    """gọi sau analyze_appendages: bỏ chi tiết lắp sau, rồi dò nozzle nhỏ theo nhãn N…"""
    lon = {}; D = {}
    for r in model.rings:
        r.nz, r.bo, r.bo_ma = [], set(), set(); model.bo_ga = getattr(model, "bo_ga", set()); d = next((d for d in model.sec_docs_ if r.view_id in core.group_views(d)), None)
        if d is None: continue
        tops = {t for a in r.apps for t in a["tops"]}; nh = nhan_view(d, core.group_views(d)[r.view_id], core.walk_view)
        ds, thieu, l = tim(r, model.scale_sec, nh, tops); lon.update(l); D[id(r)] = (ds, thieu, nh)
        for a in r.apps: a["cac_ten"] = [t for t, g in l.items() if set(g) & set(a["tops"])]; a["ten"] = next(iter(a["cac_ten"]), None)
        bo_lap_sau(model, r, d, core, log)
    thay = {n["ten"] for ds, _, _ in D.values() for n in ds} | set(lon); model.nz_thieu = []
    for r in model.rings:
        ds, thieu, nh = D.get(id(r), ([], [], {}))
        r.nz = [n for n in ds if n["ten"] not in lon]
        model.nz_thieu += [t for t in thieu if t not in thay and t not in model.nz_thieu]
        if r.nz: log(f"  nozzle nhỏ mặt cắt {r.view_num}: " + ", ".join(f"{n['ten']} {n['goc']:g}°" for n in r.nz))
    tach_phia_sau([n for r in model.rings for n in r.nz]); cao_do(model)
    if model.nz_thieu: model.warnings.append("Nozzle có nhãn trên mặt cắt nhưng app chưa tìm ra hình: " + ", ".join(model.nz_thieu) + " — QC đo bổ sung")
    k = [n["ten"] for r in model.rings for n in r.nz if n["cao"] is None]
    if k: model.warnings.append("Nozzle chưa đọc được cao độ trên GA: " + ", ".join(k) + " — QC đo cao bổ sung")

def ve(sk, r, C, s_text, nm_next, app_rows, vuong, dat, R):
    """vẽ cung trên mặt cắt nozzle: nét cung sát trong vỏ + vạch hai đầu, đường dẫn tới một dòng chữ cho mỗi nozzle"""
    RI = r.r.get("shell_in", R - 16); P = lambda g, rr: (C[0] - rr * math.sin(math.radians(g)), C[1] + rr * math.cos(math.radians(g)))
    cung = {c[3]: c for c in chuoi_cung(r.nz, R)}; H = 110
    for ax in sorted({round(n["goc"] / 90) % 4 * 90 for n in r.nz}):
        L = sorted([n for n in r.nz if round(n["goc"] / 90) % 4 * 90 == ax], key=lambda n: (n["goc"] - ax + 180) % 360)
        if ax in (90, 270): L = sorted(L, key=lambda n: -P(n["goc"], R)[1])
        for i, n in enumerate(L):
            c = cung.get(n["ten"]); ten = nm_next() if c else None; g = n["goc"]
            chu = f"{n['ten']}  {g:.4g}°  OD {n['od']:.1f}".replace(".0 ", " ").removesuffix(".0") + (f"  EL {n['cao']}" if n["cao"] else "")
            if c: chu += f"  ARC {c[2]}-{c[3]} = {math.floor(c[4] + 0.5)}"
            else: chu += f"  ON {ax}° LINE"
            if n["od"] >= 100: chu += f"  CL TO FACE {math.floor(R + n['t1'] + 0.5)}"; app_rows.append([n["ten"], f"{n['ten']}: tim ống đến mặt ngoài ({n['goc']:.4g}°, mặt cắt {r.view_num})", round(R + n["t1"], 1)])
            if n["cao"]: app_rows.append([n["ten"], f"{n['ten']}: cao tim từ đáy landing bar ({n['goc']:.4g}°)", n["cao"]])
            W = len(chu) * H * 0.68 + 330
            if ax == 270: x1 = C[0] + R - 1100; y = C[1] + ((len(L) - 1) / 2 - i) * 230; y += 130 if y >= C[1] - 1 else -130
            elif ax == 90: x1 = C[0] - R + 1100 + W; y = C[1] + ((len(L) - 1) / 2 - i) * 230; y += 130 if y >= C[1] - 1 else -130
            else: x1 = C[0] + W + 200; y = C[1] + (R - 900 - 230 * i) * (1 if ax == 0 else -1)
            for k_ in range(14):          # dời dòng chữ tới chỗ không đè ô khác
                if not vuong(x1 - W / 2 - C[0], y - C[1], W, 170): break
                y += (230 if (y >= C[1]) else -230) if ax in (90, 270) else (-230 if ax == 0 else 230)
            dat((x1 - W / 2, y), W, 170); x0 = x1 - W
            if ten: sk.label((x0 + 140, y), ten)
            sk.text((x0 + 330, y - H / 2), chu, H, align="LEFT")
            if c:
                a0, a1 = c[0], c[1]; rr = RI - 60; lo, hi = sorted((a0, a1)); sk.arc(C, rr, lo + 90, hi + 90, "SKETCH-DIM", 256)
                for q in (a0, a1): sk.line(P(q, rr - 45), P(q, RI), "SKETCH-DIM", 256)
                m = P((a0 + a1) / 2, rr); app_rows.append([ten, f"{n['ten']}: cung trên mặt ngoài vỏ từ {'đường ' if '°' in c[2] else 'tim '}{c[2]} đến tim {c[3]} ({n['goc']:.4g}°, OD {n['od']:.1f}, mặt cắt {r.view_num})", round(c[4], 1)])
                sk.json["dims"].append({"name": ten, "value": round(c[4], 1), "cung": True})
            else: m = P(g, RI)
            dau = (x1 + 40, y) if abs(m[0] - x1) < abs(m[0] - x0) else (x0 - 40, y); sk.line(m, dau, "SKETCH-DIM", 256)

def danh_sach(model):
    """mọi nozzle có tên trên các mặt cắt của section, để lập bảng vật tư: rong = các bề rộng đo được trên hình (so với OD trong schedule)"""
    from .core import part_boxes, _ac
    ra = {}
    for r in model.rings:
        for n in getattr(r, "nz", []): ra.setdefault(n["ten"], {"ten": n["ten"], "goc": round(n["goc"], 2), "od": round(n["od"], 1), "cao": n.get("cao"), "rong": sorted({round(w, 1) for w in n["ws"]})})
        B = part_boxes(r.parts, model.scale_sec, r.r["center"])
        for a in r.apps:
            for ten in a.get("cac_ten") or ([a["ten"]] if a.get("ten") else []):
                ra.setdefault(ten, {"ten": ten, "goc": a["angle"], "od": round(a["body_w"], 1), "cao": None, "rong": sorted({round(_ac(B[t], a["axis"])[3] - _ac(B[t], a["axis"])[2], 1) for t in a["tops"] if t in B})})
    return list(ra.values())

def trai_phang(sk, model, x0, y0, ten_cung):
    """HÌNH TRẢI PHẲNG mặt ngoài vỏ quanh nhóm nozzle nhỏ, nhìn từ ngoài vào: ngang = cung thật, đứng = cao độ thật, 1:1. ten_cung: {tên nozzle: nhãn A}.
    Chỉ vẽ khi biết đủ cao độ và hướng nhìn mặt cắt (ký hiệu cắt trên GA). Trả [(góc, x0, y0, x1, y1)]"""
    R = model.OD_top / 2; ra = []
    huong = {(1 if u[1] < 0 else -1) for n, a, b, u in model.ga.get("cuts", []) if n in {str(r.view_num) for r in model.rings if r.nz} and abs(u[1]) > 1e-6}
    ds = [n for r in model.rings for n in r.nz]
    for ax in sorted({round(n["goc"] / 90) % 4 * 90 for n in ds}):
        L = [n for n in ds if round(n["goc"] / 90) % 4 * 90 == ax and n["od"] < 150]
        if len(L) < 2: continue
        if any(not n["cao"] for n in L) or len(huong) != 1: model.warnings.append(f"Chưa vẽ hình trải phẳng nozzle hướng {ax}°: thiếu cao độ hoặc hướng nhìn mặt cắt"); continue
        w = next(iter(huong)); W = lambda n: w * ((n["goc"] - ax + 180) % 360 - 180) * math.pi / 180 * R      # mặt cắt nhìn từ trên xuống: đứng ngoài nhìn vào, góc tăng về bên phải
        zs = sorted({n["cao"] for n in L}); zm = zs[0]; X = [W(n) for n in L]; rong = max(X + [0]) - min(X + [0]); cao = zs[-1] - zs[0]
        from .khung import KS, X0, X1, Y1, YT
        k = next(q for q in KS if q >= max((rong + 500) / (X1 - X0 - 120), (cao + 100) / (Y1 - YT - 120)))
        ox, oy = x0 + 90 * k - min(X + [0]), y0 + 60 * k; P = lambda s, z: (ox + s, oy + z - zm); h = 3 * k; T = lambda p, t, hh=h, al="MIDDLE_CENTER": sk.text(p, t, hh, align=al)
        tren, duoi = P(0, zs[-1] + 48 * k), P(0, zm - 42 * k); sk.line(P(0, zs[-1] + 19 * k), P(0, zm - 19 * k), color=8); T((tren[0], tren[1] + 5 * k), f"{ax}°", 4 * k)
        T((P(min(X + [0]), 0)[0] - 45 * k, tren[1]), f"TO {(ax - 90 * w) % 360}°"); T((P(max(X + [0]), 0)[0] + 45 * k, tren[1]), f"TO {(ax + 90 * w) % 360}°")
        gd = {"dimtxt": 2.8 * k, "dimasz": 2.2 * k, "dimexo": 1.2 * k, "dimexe": 1.2 * k, "dimgap": 0.8 * k}
        def dim(p1, p2, base, goc):
            sk.msp.add_linear_dim(base=base, p1=p1, p2=p2, angle=goc, dimstyle="SKETCH-QC", dxfattribs={"layer": "SKETCH-DIM"}, override=gd).render()
        for z in zs:
            N = sorted([n for n in L if n["cao"] == z], key=W); xs = [W(n) for n in N]; phia = 1 if z == zs[-1] and len(zs) > 1 else -1
            sk.line(P(min(xs + [0]) - 14 * k, z), P(max(xs + [0]) + 14 * k, z), color=8); T(P(min(xs + [0]) - 16 * k, z), f"EL {z}", al="MIDDLE_RIGHT")
            for n in N:
                sk.circle(P(W(n), z), n["od"] / 2, "SKETCH-QC"); T(P(W(n) + 4 * k + n["od"] / 2, z - phia * (n["od"] / 2 + 4 * k)), n["ten"], 3 * k)
            moc = {f"{ax}°": 0.0, **{n["ten"]: W(n) for n in N}}; bac = {}
            for a0, a1, t0, t1, dai in chuoi_cung(N, R):
                if t0 not in moc: continue
                xa, xb = moc[t0], moc[t1]; assert abs(abs(xb - xa) - dai) < 0.5, (t1, xa, xb, dai)
                yb = z + phia * 20 * k; dim(P(min(xa, xb), z), P(max(xa, xb), z), P(0, yb), 0)
                if t1 in ten_cung:      # ô nhãn cùng tên với nhãn trên mặt cắt: cùng một điểm đo
                    q = (P((xa + xb) / 2, 0)[0], P(0, yb + phia * 8 * k)[1]); sk.msp.add_lwpolyline([(q[0] + i * 5.5 * k, q[1] + j * 2.6 * k) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))], close=True, dxfattribs={"layer": "SKETCH-QC"}); T(q, ten_cung[t1], 2.8 * k)
        if len(zs) > 1:
            xd = P(max(X + [0]), 0)[0] + 30 * k
            for a, b in zip(zs, zs[1:]): dim(P(max(X + [0]), a), P(max(X + [0]), b), (xd, 0), 90)
        T((P((max(X + [0]) + min(X + [0])) / 2, 0)[0], duoi[1] - 8 * k), f"NOZZLES AT {ax}° - DEVELOPED VIEW FROM OUTSIDE, ARC ON SHELL OD", 3.6 * k)
        ra.append((ax, x0, duoi[1] - 16 * k, P(max(X + [0]), 0)[0] + 90 * k, tren[1] + 14 * k)); x0 = ra[-1][3] + 3000
    return ra
