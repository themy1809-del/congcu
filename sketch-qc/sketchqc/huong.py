"""Hướng góc và vành hở.

1. Góc phải theo ĐÚNG bản vẽ: đọc chữ 0°/90°/180°/270° quanh mặt cắt; 0° không ở trên thì xoay cả hình cho 0° lên đỉnh. Hình gương (góc chạy cùng chiều kim đồng hồ) không tự lật, báo CẦN SOÁT.
2. Vành HỞ: tấm khép thuộc section khác thì không vẽ như đã có sẵn; đo dây cung khe hở, ghi rõ điểm nào chỉ đo được sau khi khép."""
import math, re
from collections import Counter
from ezdxf.math import Matrix44
from . import core

def _goc(x, y): return math.degrees(math.atan2(-x, y)) % 360      # 0° đỉnh, ngược chiều kim đồng hồ

def doc_goc(d, ins, s):
    """→ (kiểu, k, tâm): 'dung' | 'xoay' (0° nằm tại 90°·k) | 'guong' | None (hình không ghi góc)"""
    P = core.walk_view(d, ins, kinds=("Part",)); R = [a for a in P.arcs if a[3] * s > 1000]
    if not R: R = [a for a in core.cung_gay(P, s).arcs if a[3] * s > 1000]
    if not R: return None, 0, None
    cx = sorted(a[1] for a in R)[len(R) // 2]; cy = sorted(a[2] for a in R)[len(R) // 2]; rm = min(a[3] for a in R); D = {}
    for q in core.walk_view(d, ins).texts:
        t = q[4].strip()
        if t in ("0°", "90°", "180°", "270°") and math.hypot(q[1] - cx, q[2] - cy) > rm * 1.02:
            g = _goc(q[1] - cx, q[2] - cy)
            if abs((g + 45) % 90 - 45) <= 12: D.setdefault(int(t[:-1]), []).append(round(g / 90) % 4)
    if len(D) < 3: return None, 0, (cx, cy)
    thuan = {(v - n // 90) % 4 for n, L in D.items() for v in L}; nguoc = {(v + n // 90) % 4 for n, L in D.items() for v in L}
    if len(thuan) == 1: k = thuan.pop(); return ("dung" if k == 0 else "xoay"), k, (cx, cy)
    if len(nguoc) == 1: return "guong", nguoc.pop(), (cx, cy)
    return None, 0, (cx, cy)

def dung_goc(docs, items):
    """xoay tại chỗ mọi mặt cắt có mã của section này mà 0° không nằm trên đỉnh"""
    ma = {core.norm_code(str(i["code"])) for i in items}; ra = {}
    for d in docs if isinstance(docs, (list, tuple)) else [docs]:
        luu = d.__dict__.setdefault("_goc_qc", {}) if hasattr(d, "__dict__") else {}
        for vid, ins in core.group_views(d).items():
            t = core.view_title(d, ins)
            if str(t[0]).upper() != "SECTION" or not {core.norm_code(m) for m in core.view_marks(d, ins)} & ma: continue
            if vid not in luu:
                kieu, k, c = doc_goc(d, ins, t[2] or 50); luu[vid] = (kieu, k)
                if kieu == "xoay":
                    M = Matrix44.chain(Matrix44.translate(-c[0], -c[1], 0), Matrix44.z_rotate(math.radians(-90 * k)), Matrix44.translate(c[0], c[1], 0))
                    for e in ins: e.transform(M)
            kieu, k = luu[vid]; ra[vid] = (str(t[1]), kieu, k)
            if kieu == "xoay": core.note("3 mặt cắt", f"mặt cắt {t[1]}: trên bản vẽ 0° nằm ở vị trí {90 * k}° → xoay hình cho 0° lên đỉnh, góc đi theo cấu kiện")
            if kieu == "guong": core.note("3 mặt cắt", f"mặt cắt {t[1]}: các góc ghi trên bản vẽ chạy CÙNG chiều kim đồng hồ (hình gương) → không tự lật, QC xác nhận góc")
    return ra

def mui_ten(d, e):
    """đầu mũi tên của một mark = điểm có nhiều nét gặp nhau"""
    c = Counter((round(p, 2), round(q, 2)) for w in core.walk_view(d, [e]).segs for p, q in ((w[1], w[2]), (w[3], w[4])))
    return [p for p, n in c.most_common(1) if n >= 3]

def ve_mark(sk, S, text, T, scale, layer):
    """mark của hình đã xoay: vẽ lại ô mã nằm ngang, đường dẫn tới đúng tấm. S: nét của mark (đơn vị bản vẽ), text: (x, y, h, chữ, góc)"""
    x, y, h, s, rot = text; a = math.radians(rot); w = len(s) * h * 0.72
    c = (x + math.cos(a) * w / 2 - math.sin(a) * h / 2, y + math.sin(a) * w / 2 + math.cos(a) * h / 2); P = Counter((round(p, 2), round(q, 2)) for z in S for p, q in ((z[1], z[2]), (z[3], z[4])))
    if not P: return
    tip = P.most_common(1)[0][0]; C, D = T(*c), T(*tip); bw, bh = (w + h * 0.6) * scale, h * 1.7 * scale
    sk.box(C, bw, bh, layer, 256); t = sk.text((C[0] - w * scale / 2, C[1] - h * scale / 2), s, h * scale, 256, "ARIAL-QC", layer, 0, "LEFT"); t.dxf.width = 0.8
    dx, dy = D[0] - C[0], D[1] - C[1]; f = min([1.0] + [q for q in (bw / 2 / abs(dx) if dx else 9, bh / 2 / abs(dy) if dy else 9)]); L = math.hypot(dx, dy)
    if L > bw / 2:
        sk.line((C[0] + dx * f, C[1] + dy * f), D, layer); u = (dx / L, dy / L)
        for g in (-1, 1): sk.line(D, (D[0] - u[0] * 110 - g * u[1] * 35, D[1] - u[1] * 110 + g * u[0] * 35), layer)

def vanh_ho(model):
    """gắn r.ho = {'a0','a1' (góc hai mép khe tại OD vỏ), 'ma' (tấm khép), 'tops'} cho vành có khe hở > 5° mà tấm lấp khe KHÔNG thuộc checklist của section"""
    cua = {core.norm_code(str(i["code"])) for i in model.items}; s = model.scale_sec
    for r in model.rings:
        r.ho = None; d = next((d for d in model.sec_docs_ if r.view_id in core.group_views(d)), None)
        if d is None: continue
        mk = core.view_marks(d, core.group_views(d)[r.view_id]); la = {}; cx, cy = r.r["center"]; g = core.cung_gay(r.parts, s)
        for m, es in mk.items():
            n = core.norm_code(m)
            if re.match(r"TED\d", n) and n not in cua:
                for e in es:
                    for p in mui_ten(d, e): la.setdefault(n, []).append(_goc(p[0] * s - cx, p[1] * s - cy))
        if not la: continue
        A = [(_goc(math.cos(math.radians(a[4])), math.sin(math.radians(a[4]))), (a[5] - a[4]) % 360, a[7]) for a in g.arcs if a[0] == "Part" and abs(a[3] * s - r.r["shell_out"]) <= 3 and math.hypot(a[1] * s - cx, a[2] * s - cy) < 30]
        for n, G in la.items():
            c = [a for a in A if any(0 <= (g_ - a[0]) % 360 <= a[1] for g_ in G)]
            if not c: continue
            a = max(c, key=lambda q: q[1]); trong = lambda q: (q[0] - a[0] + 1.5) % 360 <= a[1] + 3 and (q[0] + q[1] - a[0] + 1.5) % 360 <= a[1] + 3 and q[1] <= a[1] + 3
            if a[1] < 5 or a[1] > 180 or any(not trong(q) and ((a[0] + a[1] / 2 - q[0]) % 360) < q[1] for q in A): continue      # còn tấm khác phủ giữa khe → không phải khe hở
            tops = {q[2] for q in A if trong(q)}; B = {}
            for z in list(r.parts.segs):
                for x_, y_ in ((z[1], z[2]), (z[3], z[4])): B.setdefault(z[6], []).append((_goc(x_ * s - cx, y_ * s - cy) - a[0] + 1.5) % 360 <= a[1] + 3)
            for z in g.arcs:
                for w in (z[4], z[5]): B.setdefault(z[7], []).append((_goc(z[1] * s - cx + z[3] * s * math.cos(math.radians(w)), z[2] * s - cy + z[3] * s * math.sin(math.radians(w))) - a[0] + 1.5) % 360 <= a[1] + 3)
            tops |= {t for t, v in B.items() if all(v)}
            ngoai = [q for q in A if not trong(q)]      # khe hở = giữa hai MÉP TẤM VÀNH hai bên, không phải bề rộng tấm khép
            if not ngoai: continue
            giua = a[0] + a[1] / 2; M = []      # mọi điểm trên mặt ngoài vỏ của các tấm vành (cung + nét ngắn ở mép): góc so với giữa khe
            nt = {q[2] for q in ngoai}; ro = r.r["shell_out"]
            for z in r.parts.segs:
                if z[6] in nt: M += [(_goc(x_ * s - cx, y_ * s - cy) - giua + 180) % 360 - 180 for x_, y_ in ((z[1], z[2]), (z[3], z[4])) if abs(math.hypot(x_ * s - cx, y_ * s - cy) - ro) <= 1.5]
            for q in ngoai: M += [(q[0] - giua + 180) % 360 - 180, (q[0] + q[1] - giua + 180) % 360 - 180]
            L_, P_ = [v for v in M if v < 0], [v for v in M if v > 0]
            if not L_ or not P_: continue
            t0 = -max(L_) - a[1] / 2; t1 = min(P_) - a[1] / 2      # âm = tấm khép chồng lên mép vành
            if not (-1 <= t0 <= 3 and -1 <= t1 <= 3): continue
            lb = r.r.get("lb_in"); phu = set()      # hướng nào vẫn có landing bar của vành chạy qua khe thì ID đo được bình thường
            for z in g.arcs:
                if lb and z[7] not in tops and abs(z[3] * s - lb) <= 3:
                    b0 = _goc(math.cos(math.radians(z[4])), math.sin(math.radians(z[4]))); phu |= {h for h in range(0, 360, 45) if (h - b0) % 360 <= (z[5] - z[4]) % 360}
            r.ho = {"a0": (a[0] - t0) % 360, "a1": (a[0] + a[1] + t1) % 360, "rong": a[1] + t0 + t1, "ma": n, "tops": tops, "lb": phu}; break
        if r.ho:
            nhan = {e.dxf.name for m, es in mk.items() if core.norm_code(m) == r.ho["ma"] for e in es}
            r.hide_main = set(getattr(r, "hide_main", ())) | r.ho["tops"] | nhan; r.hide_top = set(getattr(r, "hide_top", ())) | r.ho["tops"] | nhan

def ve_khe(sk, r, C, R, ten, top, rows):
    """dây cung khe hở tại OD vỏ + ghi chú điểm đo sau khi khép"""
    h = r.ho; p1, p2 = core.ang_pt(C, R, h["a0"]), core.ang_pt(C, R, h["a1"]); giua = (h["a0"] + h["rong"] / 2) % 360
    u = ((p2[0] - p1[0]) / math.dist(p1, p2), (p2[1] - p1[1]) / math.dist(p1, p2)); v = core.ang_pt((0, 0), 1, giua); L = math.dist(p1, p2); q = lambda f, w: (p1[0] + u[0] * L * f - v[0] * w, p1[1] + u[1] * L * f - v[1] * w)
    sk.dim_al(p1, p2, q(0.5, 0), ten, q(0.72, 0)); sk.label(q(0.72, 330), ten)       # đặt số lệch khỏi đường kính đi qua giữa khe
    trong = [f"A{i + (5 if top else 1)}" for i, a in enumerate((0, 45, 90, 135)) if any((a + z - h["a0"]) % 360 <= h["rong"] and (top or a + z not in h["lb"]) for z in (0, 180))] + ["A10" if top else "A9"]
    sk.text((C[0], C[1] - R - 1080), f"OPENING {h['a0']:.1f}°~{h['a1']:.1f}°: {', '.join(trong)} MEASURED AFTER CLOSING PLATE {h['ma']} IS FITTED", 130, 1)
    rows.append([ten, f"Dây cung khe hở {'đỉnh' if top else 'đáy'} tại OD vỏ, {h['a0']:.1f}°~{h['a1']:.1f}° (tấm khép {h['ma']} thuộc section khác)", round(math.dist(p1, p2), 1)])
