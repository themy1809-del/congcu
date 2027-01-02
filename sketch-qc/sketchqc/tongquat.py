# -*- coding: utf-8 -*-
"""MẪU TỔNG QUÁT – dùng khi không công thức nào khớp cấu kiện.
Lập luận: (1) mã nào thuộc section → (2) mặt cắt nào có những mã đó → (3) bản vẽ đã ghi kích thước nào trên các mặt cắt ấy → (4) mỗi kích thước thành một điểm đo A19, A20…
Số KHÔNG suy đoán: vị trí hai chân dim và giá trị đều đọc từ dim Tekla, đo lại trên hình phải khớp số ghi; dim nào không khớp thì bỏ và báo ra. Kết quả luôn CẦN SOÁT vì app chưa hiểu ý nghĩa từng số."""
import os, re, json, math
from . import core
from .ring import code_core

def chon_hinh(items, sec_docs, toi_da=8):
    """chọn ít mặt cắt nhất mà thấy đủ mã của section → ([hình], mã không thấy ở đâu)"""
    from . import rules as _r
    R = core.RULES or _r.DEFAULT; ma = {code_core(i["code"]) for i in items if _r.role(R, i["code"]) != "bo" and re.search(r"[A-Z]{2,4}\d{3,5}", str(i["code"]).upper())}; V = []
    for d in sec_docs if isinstance(sec_docs, (list, tuple)) else [sec_docs]:
        for vid, ins in core.group_views(d).items():
            t = core.view_title(d, ins); mk = {code_core(k) for k in core.view_marks(d, ins)}; c = mk & ma
            if c and t[2]: V.append({"doc": d, "vid": vid, "ins": ins, "S": t[2], "ten": str(t[1] or vid), "loai": t[0] or "", "ma": c, "la": len({m for m in mk if re.match(r"[A-Z]{2,4}\d", m)} - ma)})
    chon = []; con = set(ma)
    while con and len(chon) < toi_da:
        v = max((v for v in V if v not in chon), key=lambda v: (len(v["ma"] & con), len(v["ma"]), -v["la"]), default=None)
        if v is None or not v["ma"] & con: break
        chon.append(v); con -= v["ma"]
    for v in sorted(V, key=lambda v: (-len(v["ma"]), v["la"])):           # thêm hình thấy từ nửa số mã trở lên: thường là hình cạnh, hình bằng
        if len(chon) >= toi_da: break
        if v not in chon and len(v["ma"]) * 2 >= len(ma) and v["la"] <= len(v["ma"]): chon.append(v)
    return chon, con

def doc_dim(d, ins, S):
    """dim Tekla của một hình → ([(chân 1, chân 2, điểm trên đường dim, góc, giá trị ghi)], [giá trị không khớp hình])"""
    ra, lech, co = [], [], set()
    for e in ins:
        if not e.dxf.name.startswith("StraightDimension"): continue
        g = core.walk_view(d, [e]); br = [t[4].strip() for t in g.texts if re.fullmatch(r"\[\d+(\.\d+)?\]", t[4].strip())]
        if not br and not any(re.search(r"['\"/]", t[4]) for t in g.texts): br = [t[4].strip() for t in g.texts if re.fullmatch(r"\d{2,6}(\.\d+)?", t[4].strip())]
        if len(br) != 1: continue
        val = float(br[0].strip("[]")); L = [((q[1], q[2]), (q[3], q[4])) for q in g.segs]
        ln = next((q for q in L if abs(math.dist(*q) * S - val) <= max(1.5, 0.0005 * val)), None)
        if ln is None: lech.append(val); continue
        a, b = ln; w = ((b[0] - a[0]) / math.dist(a, b), (b[1] - a[1]) / math.dist(a, b)); chan = []
        for p in (a, b):          # đường gióng vuông góc đi qua đầu đường dim: chân dim là đầu xa hơn
            tot = p
            for q in L:
                n = math.dist(*q)
                if n < 1e-6 or q == ln: continue
                if abs((q[1][0] - q[0][0]) * w[0] + (q[1][1] - q[0][1]) * w[1]) / n > 0.02: continue
                if abs((q[0][0] - p[0]) * w[0] + (q[0][1] - p[1]) * w[1]) > 0.05: continue
                for z in q:
                    if math.dist(z, p) > math.dist(tot, p): tot = z
            chan.append(tot)
        ang = math.degrees(math.atan2(w[1], w[0])) % 180; ang = 0.0 if abs(ang - 180) < 0.01 else ang
        s = sorted(round((p[0] * w[0] + p[1] * w[1]) * S / 4) for p in (a, b)); khoa = (round(ang), *s)
        if khoa in co or val < 20: continue                                            # dim trùng (cùng phương, cùng hai đầu)
        co.add(khoa); ra.append((chan[0], chan[1], a, ang, val))
    return ra, lech

def _hinh(items, sec_docs):
    """mọi hình có mã của section, đánh số H1, H2… ổn định giữa các lần chạy; hình app chọn đứng trước"""
    V, thieu = chon_hinh(items, sec_docs); them, _ = chon_hinh(items, sec_docs, 60)
    for v in them:
        if not any(v["doc"] is q["doc"] and v["vid"] == q["vid"] for q in V): v["phu"] = True; V.append(v)
    for i, v in enumerate(V): v["id"] = f"H{i + 1}"
    return V, thieu

def _phan(v):
    """các chi tiết của một hình (mm, gốc = tâm ống nếu có, không thì giữa hình): {P1: (tên block, hộp bao, mã nếu mũi tên của nhãn chỉ vào)}; và gốc"""
    S = v["S"]; g = core.walk_view(v["doc"], v["ins"], kinds=("Part",)); A = [a for a in g.arcs if a[3] * S > 400]
    if A: r_ = max(round(a[3], 2) for a in A); c = next((a[1], a[2]) for a in A if round(a[3], 2) == r_)
    else: X = [p for q in g.segs for p in (q[1], q[3])]; Y = [p for q in g.segs for p in (q[2], q[4])]; c = ((min(X) + max(X)) / 2, (min(Y) + max(Y)) / 2) if X else (0, 0)
    B = sorted(core.part_boxes(g, S, (c[0] * S, c[1] * S)).items(), key=lambda q: (-(q[1][2] - q[1][0]) * (q[1][3] - q[1][1]), q[0])); B = [(k, b) for k, b in B if max(b[2] - b[0], b[3] - b[1]) >= 40][:60]
    from collections import Counter
    ma = {}
    for e in v["ins"]:
        if not e.dxf.name.startswith("Mark"): continue
        m = core.walk_view(v["doc"], [e]); cs = [code_core(t[4]) for t in m.texts if re.search(r"[A-Z]{2,4}\d{3,5}", t[4].upper())]; E = Counter((round(p, 2), round(q, 2)) for s_ in m.segs for p, q in ((s_[1], s_[2]), (s_[3], s_[4]))); tip = next((p for p, n in E.most_common(1) if n >= 3), None)
        if not cs or not tip: continue
        best = min(((core_dist(q, tip) * S, q[6]) for q in g.segs), default=None)
        if best and best[0] < 60: ma.setdefault(best[1], cs[0])
    return {f"P{i + 1}": (k, b, ma.get(k, "")) for i, (k, b) in enumerate(B)}, c

def core_dist(q, p):
    x1, y1, x2, y2 = q[1:5]; L = (x2 - x1) ** 2 + (y2 - y1) ** 2; t = 0 if L == 0 else max(0, min(1, ((p[0] - x1) * (x2 - x1) + (p[1] - y1) * (y2 - y1)) / L)); return math.hypot(x1 + t * (x2 - x1) - p[0], y1 + t * (y2 - y1) - p[1])

def _sap(D): return sorted(D, key=lambda z: (round(z[3]), -z[2][1], z[2][0]))

def ho_so(sec_name, items, sec_docs, yeu_cau="", trang_thai="", trace=(), toi_da=60000):
    """hồ sơ dạng CHỮ của section để AI phân tích (không hình, không file)"""
    V, thieu = _hinh(items, sec_docs); o = [f"SECTION: {sec_name}", "CHECKLIST: " + "; ".join(dict.fromkeys(f"{code_core(i['code'])} {i.get('profile') or ''} L={i.get('length') or '?'}" for i in items))]
    if trang_thai: o.append("TÌNH TRẠNG APP: " + trang_thai)
    if trace: o.append("CÁC BƯỚC APP ĐÃ LÀM: " + " | ".join(trace)[:1500])
    if thieu: o.append("MÃ CHƯA THẤY TRÊN BẢN VẼ ĐÃ NẠP: " + ", ".join(sorted(thieu)))
    for v in V[:14]:
        o.append(f"\n{v['id']} {v['loai']} {v['ten']} tỷ lệ 1:{v['S']} · mã: {', '.join(sorted(v['ma']))} · {'chưa đưa vào sketch' if v.get('phu') else 'đang có trong sketch'}")
        if v.get("phu") and V.index(v) > 9: continue
        P, c = _phan(v); S = v["S"]; D, _ = doc_dim(v["doc"], v["ins"], S)
        for i, (p, q, b, ang, val) in enumerate(_sap(D)): o.append(f"  D{i + 1} = {val:g} {'ngang' if ang < 1 else 'dung' if abs(ang - 90) < 1 else f'xien {ang:.0f}'} từ ({(p[0] - c[0]) * S:.0f},{(p[1] - c[1]) * S:.0f}) đến ({(q[0] - c[0]) * S:.0f},{(q[1] - c[1]) * S:.0f})")
        for n, (k, b, m) in list(P.items())[:40]: o.append(f"  {n}{' [' + m + ']' if m else ''} rộng {b[2] - b[0]:.0f} cao {b[3] - b[1]:.0f}, x {b[0]:.0f}..{b[2]:.0f}, y {b[1]:.0f}..{b[3]:.0f}")
    return "HỒ SƠ (mm, gốc = tâm ống trên từng hình)\n" + "\n".join(o)[:toi_da] + "\n\nYÊU CẦU CỦA QC: " + (yeu_cau or "Phân tích section này và chỉnh để ra bộ điểm đo nghiệm thu đầy đủ, không trùng.")

LENH = {"bo_mat_cat", "them_mat_cat", "bo_phan", "bo_dim", "chi_giu_dim", "dat_ten", "them_dim", "tieu_de", "ghi_nho", "hoi"}
def doc_lenh(chu):
    """đọc trả lời của AI → (dict, [lỗi]). Chỉ nhận lệnh có trong danh sách; có số đo do AI tự ghi thì loại."""
    m = re.search(r"\{.*\}", chu, re.S)
    if not m: raise ValueError("không thấy khối JSON trong trả lời")
    try: j = json.loads(m.group(0))
    except json.JSONDecodeError as ex: raise ValueError(f"JSON hỏng: {ex}")
    ra, loi = [], []
    for c in j.get("lenh") or []:
        t = c.get("l") if isinstance(c, dict) else None
        if t not in LENH: loi.append(f"bỏ lệnh lạ: {str(c)[:80]}")
        elif {"gia_tri", "so", "value"} & set(c): loi.append(f"bỏ lệnh có số do AI tự ghi: {str(c)[:80]}")
        elif t == "dat_ten" and not re.fullmatch(r"A\d{1,3}", str(c.get("nhan", ""))): loi.append(f"nhãn không hợp lệ: {c.get('nhan')}")
        else: ra.append(c)
    return {"suy_luan": [str(x) for x in j.get("suy_luan") or []], "lenh": ra, "con_lai": [str(x) for x in j.get("con_lai") or []]}, loi

def tep_lenh(out_dir, sec): return os.path.join(out_dir, f"SKETCH_{sec.replace(' ', '_')}.lenh.json")

# ---- MẪU ĐÃ HỌC: QC sửa một section xong thì section CÙNG KIỂU (cùng loại cấu kiện, cùng bộ hình, cùng thứ tự dim) dùng lại được, kể cả dự án khác.
KHO_MAU = os.path.join(os.path.expanduser("~"), ".sketchqc", "mau_hoc.json")
CHUYEN_DUOC = {"bo_mat_cat", "them_mat_cat", "bo_phan", "bo_dim", "chi_giu_dim", "dat_ten", "them_dim"}      # tiêu đề, ghi nhớ, câu hỏi là chuyện riêng của section

def chu_ky(items, sec_docs) -> str:
    """dấu nhận dạng kiểu section: KHÔNG chứa số đo hay mã cấu kiện → mang sang dự án khác được"""
    import hashlib
    V, _ = _hinh(items, sec_docs); o = ["+".join(sorted({re.match(r"[A-Z]+", code_core(i["code"])).group() for i in items if re.match(r"[A-Z]+", code_core(i["code"])) and not code_core(i["code"]).startswith("TJS")}))]
    for v in V[:10]:
        D, _l = doc_dim(v["doc"], v["ins"], v["S"]); o.append(f"{v['loai']}:{'phu' if v.get('phu') else 'chinh'}:{'.'.join(str(round(z[3])) for z in _sap(D))}:{len(_phan(v)[0]) // 4}")
    return hashlib.sha1("|".join(o).encode()).hexdigest()[:16]

def kho_mau() -> dict:
    try: return json.load(open(KHO_MAU, encoding="utf-8"))
    except (OSError, ValueError): return {}

def hoc_mau(sec_name, items, sec_docs, lenh) -> bool:
    L = [c for c in lenh if c.get("l") in CHUYEN_DUOC]
    if not L: return False
    k = kho_mau(); k[chu_ky(items, sec_docs)] = {"tu": sec_name, "lenh": L}; os.makedirs(os.path.dirname(KHO_MAU), exist_ok=True)
    json.dump(k, open(KHO_MAU, "w", encoding="utf-8"), ensure_ascii=False, indent=1); return True

def build(sec_name, items, sec_docs, out_dir, vi_sao, log=print, note=lambda *a: None):
    V, thieu = _hinh(items, sec_docs); LL = []; loi = []
    if os.path.exists(tep_lenh(out_dir, sec_name)): LL = json.load(open(tep_lenh(out_dir, sec_name), encoding="utf-8")).get("lenh", []); note("4 mẫu", f"áp {len(LL)} lệnh chỉnh đã lưu cho section này")
    mau = None
    if not LL and kho_mau() and not os.path.exists(tep_lenh(out_dir, sec_name) + ".cu"):
        mau = kho_mau().get(chu_ky(items, sec_docs))
        if mau: LL = [dict(c) for c in mau["lenh"]]; note("4 mẫu", f"cùng kiểu với {mau['tu']} đã được QC sửa → áp lại {len(LL)} lệnh, số đo đọc mới từ bản vẽ này")
    cua = lambda t: [c for c in LL if c["l"] == t]; id_ = {v["id"] for v in V}
    bo_h = {c.get("hinh") for c in cua("bo_mat_cat")}; them_h = {c.get("hinh") for c in cua("them_mat_cat")}; loi += [f"không có hình {h}" for h in (bo_h | them_h) - id_]
    V = [v for v in V if (not v.get("phu") or v["id"] in them_h) and v["id"] not in bo_h]
    bo_p = {p for c in cua("bo_phan") for p in c.get("phan", [])}; bo_d = {p for c in cua("bo_dim") for p in c.get("dim", [])}; giu = {p for c in cua("chi_giu_dim") for p in c.get("dim", [])}; giu_h = {p.split(".")[0] for p in giu}
    ten = {c.get("dim"): (c["nhan"], c.get("mo_ta", "")) for c in cua("dat_ten")}; tde = {c.get("hinh"): str(c.get("chu", ""))[:90] for c in cua("tieu_de")}; dung = {x[0] for x in ten.values()}; biet = set()
    if len(dung) != len(ten): raise ValueError("lệnh đặt tên trùng nhãn: " + ", ".join(sorted(x[0] for x in ten.values())))
    if not V: raise ValueError("chưa nạp tờ bản vẽ nào có mã của section này (" + ", ".join(sorted({code_core(i['code']) for i in items})[:6]) + "…)")
    note("4 mẫu", f"TỔNG QUÁT vì: {vi_sao}"); note("3 mặt cắt", "chọn theo mã: " + "; ".join(f"mặt cắt {v['ten']} thấy {len(v['ma'])} mã" for v in V))
    sk = core.Sketch({}); x = 0.0; figs, rows, bo = [], [], []; n = 19; tong = 0
    def ke():
        nonlocal n
        while f"A{n}" in dung: n += 1
        n += 1; return f"A{n - 1}"
    for v in V:
        S = v["S"]; k = S / 50.0; D, lech = doc_dim(v["doc"], v["ins"], S); bo += lech; H_ = v["id"]; PH, tam = _phan(v); biet |= {f"{H_}.{p}" for p in PH} | {f"{H_}.D{i + 1}" for i in range(len(D))}
        D = [(*z, f"{H_}.D{i + 1}", "") for i, z in enumerate(_sap(D))]; D = [z for z in D if z[5] not in bo_d and (H_ not in giu_h or z[5] in giu)]
        for j_, c in enumerate(cua("them_dim")):        # dim AI yêu cầu thêm: app tự đo giữa hai điểm có thật trên hình
            if c.get("hinh") != H_: continue
            def diem(t):
                t = str(t).split(".", 1)[1] if str(t).startswith(H_ + ".") else str(t)
                if t.upper() == "TAM": return tam
                a_, _, w_ = t.partition("."); b_ = PH[a_][1]; mx, my = (b_[0] + b_[2]) / 2, (b_[1] + b_[3]) / 2
                X_, Y_ = {"trai": (b_[0], my), "phai": (b_[2], my), "tren": (mx, b_[3]), "duoi": (mx, b_[1]), "tam": (mx, my)}[w_ or "tam"]; return tam[0] + X_ / S, tam[1] + Y_ / S
            try: p, q = diem(c.get("tu")), diem(c.get("den"))
            except KeyError as ex: loi.append(f"them_dim: không có điểm {ex} trên {H_}"); continue
            h_ = c.get("huong", "thang"); ang = 0.0 if h_ == "ngang" else 90.0 if h_ == "dung" else math.degrees(math.atan2(q[1] - p[1], q[0] - p[0])) % 180
            do = abs(q[0] - p[0]) * S if h_ == "ngang" else abs(q[1] - p[1]) * S if h_ == "dung" else math.dist(p, q) * S
            if do < 5: loi.append(f"them_dim {c.get('tu')}→{c.get('den')}: hai điểm trùng nhau theo phương {h_}"); continue
            of = 8 + 6 * j_; hx = max(b_[2] for _, b_, _ in PH.values()) / S + tam[0]; hy = max(b_[3] for _, b_, _ in PH.values()) / S + tam[1]; b = (min(p[0], q[0]), hy + of) if ang == 0 else (hx + of, min(p[1], q[1])) if ang == 90 else p      # đặt ngoài hình để không đè nét
            D.append((p, q, b, ang, do, f"{H_}.T{j_ + 1}", str(c.get("mo_ta", ""))[:90]))
        g = core.walk_view(v["doc"], v["ins"], kinds=("Part", "Mark", "AngleDimension"))
        P = [p for q in g.segs if q[0] == "Part" for p in ((q[1], q[2]), (q[3], q[4]))] + [p for d_ in D for p in d_[:3]] + [(q[1], q[2]) for q in g.texts]
        if not P or not D: note("5 đo", f"mặt cắt {v['ten']}: không có dim mm đọc được → bỏ"); continue
        x0, x1, y0, y1 = min(p[0] for p in P), max(p[0] for p in P), min(p[1] for p in P), max(p[1] for p in P); W, H = (x1 - x0) * S, (y1 - y0) * S; C = (x + W / 2 + 900 * k, 0.0); c = ((x0 + x1) / 2, (y0 + y1) / 2)
        T = lambda p: (C[0] + (p[0] - c[0]) * S, C[1] + (p[1] - c[1]) * S)
        sk.copy_geo(g, S, c, C, "SKETCH-QC", None, ("Part", "Mark"), skip_small_mm=25, skip_tops={PH[p.split(".")[1]][0] for p in bo_p if p.split(".")[0] == H_ and p.split(".")[-1] in PH}); sk.manh = True; sk.copy_geo(g, S, c, C, "SKETCH-QC", None, ("AngleDimension",)); sk.manh = False
        dat = []; chu = []
        for p, q, b, ang, val, _i, _m in D:          # chỗ các con số chiếm (tâm, nửa bề ngang, nửa bề cao)
            w = (math.cos(math.radians(ang)), math.sin(math.radians(ang))); p_, q_, b_ = T(p), T(q), T(b); s0 = b_[0] * w[0] + b_[1] * w[1]; m = (p_[0] * w[0] + p_[1] * w[1] + q_[0] * w[0] + q_[1] * w[1]) / 2 - s0; u = (-w[1], w[0]) if ang <= 90.01 else (w[1], -w[0]); t_ = len(f"{val:.0f}") * 50 * k
            if abs(ang) < 1 or abs(ang - 90) < 1: chu.append((b_[0] + w[0] * m + u[0] * 100 * k, b_[1] + w[1] * m + u[1] * 100 * k, t_ if abs(ang) < 1 else 65 * k, 65 * k if abs(ang) < 1 else t_))
        ds_ = []
        for p, q, b, ang, val, iD, mt in D:
            nm = ten[iD][0] if iD in ten else ke(); mt = (ten[iD][1] if iD in ten else "") or mt; ds_.append(nm); tong += 1; w = (math.cos(math.radians(ang)), math.sin(math.radians(ang))); p, q, b = T(p), T(q), T(b)
            do = abs((q[0] - p[0]) * w[0] + (q[1] - p[1]) * w[1]); so = f"{math.floor(val + 0.5)}"
            e = sk.msp.add_linear_dim(base=b, p1=p, p2=q, angle=ang, dimstyle="SKETCH-QC", dxfattribs={"layer": "SKETCH-DIM"}, text="<>" if so == str(math.floor(do + 0.5)) else so, override={"dimtxt": 125 * k, "dimasz": 100 * k, "dimexo": 60 * k, "dimexe": 60 * k, "dimgap": 40 * k}); e.render()
            sk.json["dims"].append({"name": nm, "p1": [round(z, 2) for z in p], "p2": [round(z, 2) for z in q], "value": round(val, 1), "tekla": val if ".D" in iD else None}); sk.scene.append({"t": "dim", "k": "lin", "ang": ang, "name": nm, "p1": list(p), "p2": list(q), "dl": list(b), "v": int(so)})
            s1, s2 = (z[0] * w[0] + z[1] * w[1] for z in (p, q)); s0 = b[0] * w[0] + b[1] * w[1]; m = ((s1 + s2) / 2 - s0); M = (b[0] + w[0] * m, b[1] + w[1] * m); u = (-w[1], w[0]) if ang <= 90.01 else (w[1], -w[0])
            bw, bh = core.LAB_W * k * (1.15 if n > 100 else 1), core.LAB_H * k; tw_ = len(so) * 100 * k; o = tw_ / 2 + bw / 2 + 40 * k
            for r in range(24):       # ô nhãn đặt sát số, dời dần khi đè nhãn khác
                f = (1 if r % 2 == 0 else -1) * (o + (r // 4) * bw * 0.6); g_ = (105 + (r // 2 % 2) * 190 + (r // 8) * 190) * k; L_ = (M[0] - w[0] * f + u[0] * g_, M[1] - w[1] * f + u[1] * g_)
                if not any(abs(L_[0] - a_) < bw * 1.05 and abs(L_[1] - b_) < bh * 1.1 for a_, b_ in dat) and not any(abs(L_[0] - a_) < bw / 2 + c_ and abs(L_[1] - b_) < bh / 2 + e_ for a_, b_, c_, e_ in chu): break
            dat.append(L_); [core.the_ten(z_, nm) for z_ in (sk.box(L_, bw, bh), sk.text(L_, nm, 95 * k, scene=False), e.dimension)]; sk.scene.append({"t": "label", "id": nm, "name": nm, "ang": None, "p": [round(L_[0], 1), round(L_[1], 1)]}); sk.json["points"].append({"name": nm, "angle": None, "label_at": [round(L_[0], 1), round(L_[1], 1)]})
            huong = "ngang" if ang < 1 or ang > 179 else "đứng" if abs(ang - 90) < 1 else f"xiên {ang:.0f}°"
            rows.append([nm, mt or (f"Kích thước ghi trên mặt cắt {v['ten']} ({huong})"), round(val, 1)])
        ti = f"{'MẶT CẮT' if v['loai'] != 'DETAIL' else 'CHI TIẾT'} {v['ten']}" + (f"-{v['ten']}" if v["loai"] == "SECTION" else "")
        q_ = sorted(ds_, key=lambda z: int(z[1:])); kh = q_[0] if len(q_) == 1 else f"{q_[0]}~{q_[-1]}"; ti = tde.get(H_) or ti
        sk.text((C[0], C[1] - H / 2 - 500 * k), f"{ti} – {kh} – 1:1", 200 * k, 1)
        figs.append((f"{sec_name} - {ti} - {kh}", C[0] - W / 2 - 500 * k, -H / 2 - 800 * k, C[0] + W / 2 + 500 * k, H / 2 + 500 * k)); x += W + 2400 * k
    if not figs: raise ValueError("các mặt cắt có mã của section không có dim mm nào đọc được")
    ev = [{"name": "Mẫu tổng quát", "value": f"{tong} dim", "source": "dim Tekla trên " + ", ".join(v["ten"] for v in V), "check": "công thức riêng", "check_value": "chưa có", "ok": False, "note": f"{vi_sao}. App lấy nguyên dim của bản vẽ, chưa có bộ A1~A18; QC chọn các số cần đo và bổ sung"}]
    for iD in (bo_d | giu | set(ten) | bo_p) - biet:
        if iD.split(".")[0] in {v["id"] for v in V}: loi.append(f"không có {iD}")
    if mau: ev.append({"name": "Áp mẫu đã học", "value": f"{len(LL)} lệnh từ {mau['tu']}", "source": "kho mẫu trên máy", "check": "QC xác nhận", "check_value": "chưa", "ok": False, "note": "cùng kiểu section; QC xem lại điểm đo có hợp không"})
    if loi: ev.append({"name": "Lệnh chỉnh không áp được", "value": "; ".join(dict.fromkeys(loi))[:300], "source": "lệnh AI/QC", "check": "hồ sơ section", "check_value": "không khớp", "ok": False, "note": "các lệnh này đã bỏ qua"})
    if bo_p: ev.append({"name": "Chi tiết đã bỏ khỏi sketch", "value": ", ".join(sorted(bo_p)), "source": "lệnh chỉnh", "check": "QC xác nhận", "check_value": "chưa", "ok": False, "note": "; ".join(str(c.get("ly_do", "")) for c in cua("bo_phan"))[:200]})
    if thieu: ev.append({"name": "Mã chưa thấy trên bản vẽ đã nạp", "value": ", ".join(sorted(thieu)), "source": "checklist", "check": "mark trên các tờ", "check_value": "không có", "ok": False, "note": "nạp thêm tờ có các mã này"})
    if bo: ev.append({"name": "Dim không theo tỷ lệ hình", "value": ", ".join(f"{b:g}" for b in sorted(set(bo))[:10]), "source": "số ghi", "check": "đo trên hình", "check_value": "không khớp", "ok": False, "note": "đã bỏ khỏi sketch, QC xem bản vẽ gốc"})
    codes = [i["code"] for i in items]; ten = ", ".join(dict.fromkeys(v["ten"] for v in V))
    os.makedirs(out_dir, exist_ok=True); base = os.path.join(out_dir, f"SKETCH_{sec_name.replace(' ', '_')}"); core.sheet_layouts(sk.doc, figs, codes, f"Mặt cắt {ten}", False, log); sk.doc.saveas(base + ".dxf")
    data = {"section": sec_name, "template": "tong-quat", "rows": rows, "dims": sk.json["dims"], "evidence": ev, "verified": False, "warnings": [f"Mẫu tổng quát: {vi_sao}"]}
    json.dump(data, open(base + ".json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    json.dump({"section": sec_name, "units": "mm", "scene": sk.scene, "snap": []}, open(base + ".scene.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    core.pdf_export(sk.doc, base + ".pdf", figs, log)
    for e in ev: log(f"  kiểm chéo ✗ {e['name']}: {e['value']} – {e['note']}")
    log(f"✓ {sec_name} (mẫu TỔNG QUÁT, {len(figs)} hình, {tong} điểm đo theo dim bản vẽ) → {base}.dxf / .pdf / .json"); return data
