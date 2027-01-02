"""Tấm TED mà nhãn GA chỉ ra ngoài các vành thường: hoặc là CỔ ÁO 2 NỬA (ôm thân, vươn ra thành miệng nối nhánh), hoặc là TẤM KHÉP nằm ngay trên mặt vỏ.
Chỉ nhận khi mặt cắt và GA (hai nguồn) cho cùng hình; không thì để nguyên 'chưa có mẫu đo'."""
import math, re
from collections import defaultdict
from . import core
from .huong import _goc, mui_ten

def _ma(model):
    """mã của các nhánh chưa rõ loại, mỗi nhánh một danh sách ['TED9','TED10']"""
    if any(q[2] and "~" not in q[0] for q in getattr(model, "nhanh", [])): return []      # đã có ống nhánh riêng (PD…): tấm cổ áo chỉ là tấm nối, đo theo ống nhánh
    ra = []; co = {q[0] for q in getattr(model, "nhanh", []) if q[2]}; pf = {core.norm_code(str(i["code"])): str(i.get("profile") or "").upper() for i in model.items}
    for b in core.BRANCH:
        a, z = (int(re.sub(r"\D", "", x)) for x in (b.split("~")[0], b.split("~")[-1])); L = [f"TED{n}" for n in range(a, z + 1)]
        if L and b not in co and not any(c in co for c in L) and all(pf.get(c, "").startswith("PL") for c in L): ra.append((b, L, pf))
    return ra

def co_ao_2_nua(model, s, S):
    """hai tấm đối xứng thành miệng nhánh. Mặt cắt cho bề rộng và độ vươn từng nửa; GA cho hộp bao (bề rộng = OD miệng, độ vươn, cao tim). → các cụm trên hình chiếu đứng"""
    el = []
    for ten, L, pf in _ma(model):
        if len(L) != 2: continue
        R = model.OD_top / 2; G = []      # hộp trên GA: bắt đầu trong thân, vươn ra ngoài thân
        for t, b in core.part_boxes(model.ga["geo"], S, (model.cx_ga, model.yb_ga * S)).items():
            for ax, a0, a1 in (("+x", b[0], b[2]), ("-x", -b[2], -b[0])):
                if 0 < a0 < R and R + 100 < a1 < 3 * R and b[3] - b[1] > 0.3 * model.OD_top and b[1] > 0 and b[3] < model.H: G.append((ax, a1, b[3] - b[1], (b[1] + b[3]) / 2, b))
        thay = None
        for r in sorted(model.rings, key=lambda r: 0 if r in (model.rings[0], model.rings[-1]) else -1):
            B = core.part_boxes(r.parts, s, r.r["center"])
            for ax in ("+x", "-x", "+y", "-y"):
                H = [(t, *core._ac(b, ax)) for t, b in B.items()]
                for t1, p0, p1, c0, c1 in H:
                    if not (0 < p0 < R and p1 > R + 100 and 0 <= c0 <= 30): continue
                    for t2, q0, q1, d0, d1 in H:
                        if abs(p1 - q1) > 2 or abs(c0 + d1) > 2 or abs(c1 + d0) > 2 or not 0 < q0 < R: continue
                        g = [x for x in G if abs(x[1] - p1) <= 3 and abs(x[2] - (c1 - d0)) <= 3]
                        if g and len({round(x[3] / 2) for x in g}) == 1: thay = (r, ax, p1, c1, d0, g[0], (t1, t2))
            if thay: break
        if not thay: continue
        r, ax, a1, c1, c0, g, tops = thay; ng = core.PLAN_AXES[ax]
        for v in model.rings:
            xa = {t for t, b in core.part_boxes(v.parts, s, v.r["center"]).items() for p0, p1, d0, d1 in [core._ac(b, ax)] if p0 >= a1 - 130 and abs((d0 + d1) / 2) < 2 * c1}      # ống nối tiếp ở miệng (mã của section khác)
            v.bo_nhanh = xa; v.apps = [q for q in v.apps if not (q["axis"] == ax and q["c0"] < c1 and q["c1"] > c0)]
        r.apps.append({"axis": ax, "reach": a1, "reach_dim": a1, "face": None, "body_w": c1 - c0, "offset": (c0 + c1) / 2, "b0": c0, "b1": c1, "a_body": a1, "c0": c0, "c1": c1, "pipe": True, "bracket": False, "n": 1, "tops": list(tops), "angle": ng, "nhanh": ten})
        el.append({"axis": g[0], "reach": g[1], "face": None, "body_w": g[2], "offset": g[3], "height": g[3], "c0": g[4][1], "c1": g[4][3], "pipe": True, "angle": ng, "nhanh": ten})
        model.nhanh.append((ten, round(g[2], 1), c1 - c0, g[3])); model.co_ao_2 = {"ten": ten, "ma": L, "vuon": (round(a1, 1), round(g[1], 1)), "day": float(re.match(r"PL(\d+(?:\.\d+)?)", pf[L[0]]).group(1))}
        core.note("5 đo", f"CỔ ÁO 2 NỬA {ten}: mặt cắt {r.view_num} cho OD miệng {c1 - c0:.1f}, vươn {a1:.1f}; GA cho {g[2]:.1f}, vươn {g[1]:.1f}, tim cao {g[3]:.1f}")
    return el

def tam_khep(model):
    """tấm nằm trên mặt vỏ, tự nó là một phần vòng vỏ → r.khep = [{'ten','a0','a1'}] để đo dây cung hai mép; model.khep = các nhánh đã rõ là tấm khép"""
    s = model.scale_sec; model.khep = []
    for ten, L, _ in _ma(model):
        for r in model.rings:
            d = next((d for d in model.sec_docs_ if r.view_id in core.group_views(d)), None)
            if d is None: continue
            cx, cy = r.r["center"]; R = r.r["shell_out"]; mk = core.view_marks(d, core.group_views(d)[r.view_id]); g = core.cung_gay(r.parts, s); cung = []; ok = set()
            for m, es in mk.items():
                if core.norm_code(m) not in L: continue
                for e in es:
                    for p in mui_ten(d, e):
                        x, y = p[0] * s - cx, p[1] * s - cy; a = _goc(x, y)
                        if abs(math.hypot(x, y) - R) > 25: continue
                        q = [((z[4] - 90) % 360, (z[5] - z[4]) % 360, z[7]) for z in g.arcs if z[0] == "Part" and abs(z[3] * s - R) <= 3 and math.hypot(z[1] * s - cx, z[2] * s - cy) < 30 and (a - (z[4] - 90)) % 360 <= (z[5] - z[4]) % 360 < 180]
                        if q:      # tấm có thể bị khoét lỗ ở giữa: lấy mọi mảnh của cùng một tấm
                            t_ = min(q, key=lambda v: v[1])[2]; cung += [((z[4] - 90) % 360, (z[5] - z[4]) % 360) for z in g.arcs if z[7] == t_ and abs(z[3] * s - R) <= 3 and math.hypot(z[1] * s - cx, z[2] * s - cy) < 30]
                            cung += [(_goc(x_ * s - cx, y_ * s - cy), 0.0) for z in r.parts.segs if z[6] == t_ for x_, y_ in ((z[1], z[2]), (z[3], z[4])) if abs(math.hypot(x_ * s - cx, y_ * s - cy) - R) <= 1.5]; ok.add(core.norm_code(m))      # nét ngắn ở mép tấm
            if ok != set(L): continue
            goc = cung[0][0] + cung[0][1] / 2; lech = lambda v: (v - goc + 180) % 360 - 180; a0 = min(lech(c[0]) for c in cung); a1 = max(lech(c[0]) + c[1] for c in cung)
            if not 5 < a1 - a0 < 180: continue
            r.khep = getattr(r, "khep", []) + [{"ten": ten, "a0": (goc + a0) % 360, "a1": (goc + a1) % 360, "rong": a1 - a0}]
            if ten not in model.khep: model.khep.append(ten)
    return model.khep

def ve_khep(sk, r, C, ten_moi, rows):
    """dây cung giữa hai mép đứng của tấm khép tại OD vỏ"""
    R = r.r["shell_out"]
    for h in getattr(r, "khep", []):
        nm = ten_moi(); p1, p2 = core.ang_pt(C, R, h["a0"]), core.ang_pt(C, R, h["a1"]); L = math.dist(p1, p2); g = (h["a0"] + h["rong"] / 2) % 360; u = ((p2[0] - p1[0]) / L, (p2[1] - p1[1]) / L); v = core.ang_pt((0, 0), 1, g)
        q = lambda f, w: (p1[0] + u[0] * L * f - v[0] * w, p1[1] + u[1] * L * f - v[1] * w)
        sk.dim_al(p1, p2, q(0.5, 0), nm, q(0.72, 0)); sk.label(q(0.72, 330), nm); m = core.ang_pt(C, R * math.cos(math.radians(h["rong"] / 2)) - 750, g); m = (m[0], m[1] + 420); sk.text(m, h["ten"] if len(set(h["ten"].replace("TED", "").split("~"))) > 1 else h["ten"].split("~")[0], 110)
        rows.append([nm, f"Dây cung tấm khép {h['ten']} tại OD vỏ (giữa hai mép đứng ngoài cùng), mép {h['a0']:.1f}° → {h['a1']:.1f}°, mặt cắt {r.view_num}", round(L, 1)])
