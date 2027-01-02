"""Mẫu đo CỔ ÁO: thân ống có một nhánh lớn (theo sketch mẫu của người dùng).

BẮT BUỘC 2 hình chiếu đứng: A nhìn ngang thấy nhánh thò ra (nét GA), B nhìn thẳng vào miệng nhánh (dựng từ số đo).
13 điểm của nhánh: 4 đường kính miệng, 2 khoảng tim → hai mép miệng, 2 chéo trên mặt bằng, tim qua thân, 2 cao độ, vị trí quấn thước, chu vi miệng.
Mép xa đo tới MẶT TRONG vỏ phía đối diện; cao độ đo từ MẶT TRÊN landing bar đáy tới tim miệng nhánh."""
import math, re
from . import core
from .core import ang_pt, ac_xy, norm_code

CACH_MIENG = 100.0   # mm – chỗ quấn thước chu vi, tính từ miệng nhánh vào

def _day(model, ma):
    """bề dày ống nhánh từ profile PD<OD>X<dày>; cổ áo 2 nửa: bề dày tấm"""
    c2 = getattr(model, "co_ao_2", None)
    if c2 and c2["ten"] == ma: return c2["day"]
    for it in model.items:
        g = re.fullmatch(r"PD(\d+(?:\.\d+)?)X(\d+(?:\.\d+)?)", str(it.get("profile") or "").upper().replace(" ", ""))
        if g and norm_code(str(it["code"])) == ma: return float(g.group(2))

def _day_landing_bar(model):
    """bề dày landing bar đáy = đường ngang suốt đầu tiên phía trên đáy section trên GA"""
    S = model.scale_ga; yb = model.yb_ga * S; x0, x1 = model.band_x; lev = {}
    for kd, a, b, c, d, *_ in model.ga["geo"].segs:
        if kd != "Part" or abs(b - d) > 2e-3: continue
        y = round(b * S - yb, 1)
        if 5 <= y <= 40 and min(a, c) * S >= x0 - 400 and max(a, c) * S <= x1 + 400: lev[y] = lev.get(y, 0) + abs(a - c) * S
    du = [y for y, w in lev.items() if w >= 0.8 * model.OD_top]
    return min(du) if du else None

def _nhin_len(model):
    """mặt cắt Tekla nhìn từ trên xuống (False) hay từ dưới lên (True), theo mũi tên cắt trên GA; None = không biết"""
    a, b = str(model.rings[0].view_num), str(model.rings[-1].view_num); kq = set()
    for cuts in [model.ga.get("cuts") or []] + core.CUTS_GOC:        # hình GA đang dùng, rồi mọi hình GA khác
        A = [q for q in cuts if q[0] == a]; B = [q for q in cuts if q[0] == b]
        if len(A) != 1 or len(B) != 1 or a == b: continue
        d = [(B[0][1][i] + B[0][2][i] - A[0][1][i] - A[0][2][i]) for i in (0, 1)]; u, v = A[0][3], B[0][3]
        s, s2 = d[0] * u[0] + d[1] * u[1], d[0] * v[0] + d[1] * v[1]       # hướng nhìn so với chiều đáy → đỉnh
        if s * s2 > 0: kq.add(s > 0)
    return kq.pop() if len(kq) == 1 else None

def tim(model):
    """→ dict số đo nhánh, hoặc None khi section không phải cổ áo / chưa đủ dữ liệu (khi đó giữ cách đo nozzle thường)"""
    c = [(r, a) for r in model.rings for a in r.apps if a.get("nhanh") and a["body_w"] >= (0.3 if "~" in str(a["nhanh"]) else 0.45) * model.OD_top]
    if len(c) != 1: return None
    r, a = c[0]; h = [q[3] for q in model.nhanh if q[0] == a["nhanh"] and q[3] is not None]; t = _day(model, a["nhanh"]); lb = _day_landing_bar(model); len_ = _nhin_len(model)
    if len(h) != 1 or not t or not lb or len_ is None or abs(a["offset"]) >= 1: return None
    ri = r.r["shell_in"]; ri = round(ri * 2) / 2 if abs(ri * 2 - round(ri * 2)) <= 0.2 else ri; w = a["b1"] - a["b0"]; L = a["reach"]
    g = a["angle"]; trai = (g + 90) % 360 if len_ else (g - 90) % 360        # đứng ngoài nhìn vào miệng nhánh
    return {"r": r, "a": a, "goc": g, "L": L, "od": w, "t": t, "ri": ri, "h": h[0], "lb": lb, "tim_mat_tren": h[0] - lb, "qua_than": L + ri, "cheo": math.hypot(L + ri, w / 2 - t),
            "chu_vi": math.pi * (round(w) if abs(w - round(w)) <= 0.2 else w), "trai": trai, "phai": (trai + 180) % 360, "doi": (g + 180) % 360}

def _muc(model):
    """cao độ (tính từ đáy) các đường vòng vẽ suốt thân ống trên GA"""
    S = model.scale_ga; yb = model.yb_ga * S; x0, x1 = model.band_x; lev = {}
    for kd, a, b, c, d, *_ in model.ga["geo"].segs:
        if kd == "Part" and abs(b - d) <= 2e-3 and min(a, c) * S >= x0 - 400 and max(a, c) * S <= x1 + 400: y = round(b * S - yb, 0); lev[y] = lev.get(y, 0) + abs(a - c) * S
    return sorted(y for y, w in lev.items() if -1 <= y <= model.H + 1 and w >= 0.8 * model.OD_top)

def tim_hinh(model, k):
    """Tìm trong mọi tờ đã nạp hình nhìn thẳng vào miệng nhánh: có vòng tròn OD nhánh, hai mép vỏ cách tim đúng OD/2 và các đường vòng ở ĐÚNG mọi cao độ như GA.
    → nét Tekla thật [(x1, y1, x2, y2)], [(cx, cy, r, a0, a1, full)] theo mm, gốc = tim thân tại đáy section; không chắc chắn thì None."""
    muc = _muc(model); R = model.OD_top / 2; h = k["h"]; H = model.H; lo = max([r.r.get("lb_out", 0) for r in model.rings] + [R]) + 60; tot = None
    if len(muc) < 2: return None
    for d in model.sec_docs:
        for vid, ins in core.group_views(d).items():
            if len(ins) < 8: continue
            t = core.view_title(d, ins); g = core.walk_view(d, ins, kinds=("Part", "EdgeChamfer")); A = [a for a in g.arcs if a[3] > 2]
            for s in [t[2]] if t[2] else (50, 75, 100, 125, 150, 200, 250, 300):
                for cx, cy in {(round(a[1], 2), round(a[2], 2)) for a in A if abs(a[3] * 2 * s - k["od"]) <= 4 and any(abs(b[3] * 2 * s - k["od"] + 2 * k["t"]) <= 4 and math.dist(a[1:3], b[1:3]) * s < 5 for b in A)}:
                    for q in range(4):      # chiều đáy → đỉnh trên hình: lên, trái, xuống, phải
                        f = lambda x, y: ((x - cx) * s, (y - cy) * s)
                        f2 = (lambda x, y: (x, y), lambda x, y: (y, -x), lambda x, y: (-x, -y), lambda x, y: (-y, x))[q]
                        L = []
                        for z in g.segs:
                            a, b = f2(*f(z[1], z[2])), f2(*f(z[3], z[4]))
                            if max(abs(a[0]), abs(b[0])) <= lo and -h - 60 <= min(a[1], b[1]) and max(a[1], b[1]) <= H - h + 5: L.append((a[0], a[1] + h, b[0], b[1] + h, z[0]))
                        co = {y: sum(abs(z[2] - z[0]) for z in L if abs(z[1] - z[3]) < 1 and abs((z[1] + z[3]) / 2 - y) <= 2) for y in muc}
                        mep = [sum(abs(z[3] - z[1]) for z in L if abs(z[0] - z[2]) < 1 and abs((z[0] + z[2]) / 2 - sg * R) <= 2) for sg in (-1, 1)]
                        if min(mep) < 0.5 * H or any(w < 0.3 * model.OD_top for w in co.values()): continue
                        cung = []
                        for a in A:
                            x, y = f2(*f(a[1], a[2])); r_ = a[3] * s; da = (0, -90, 180, 90)[q]
                            if abs(x) + (r_ if a[6] else 0) <= lo and -60 <= y + h <= H + 60 and r_ < lo: cung.append((x, y + h, r_, (a[4] + da) % 360, (a[5] + da) % 360, a[6]))
                        if tot is None or s < tot["s"]: tot = {"s": s, "ten": f"{t[1] or 'GA'}", "segs": L, "arcs": cung}
    return tot

def dat_ten(k, nm_next): k["ten"] = [nm_next() for _ in range(13)]

def dong(k):
    n = k["ten"]; g = k["goc"]; ma = k["a"]["nhanh"]; v = f"nhánh {ma}, {g}°"
    ra = [[n[i], f"OD miệng nhánh, đo tại {a}° trên miệng ({v})", round(k["od"], 1)] for i, a in enumerate((0, 45, 90, 135))]
    ra += [[n[4 + i], f"Tim thân → mép miệng nhánh, phía {p}° ({v})", round(k["L"], 1)] for i, p in enumerate((k["trai"], k["phai"]))]
    ra += [[n[6 + i], f"Chéo mép trong miệng nhánh phía {p}° → mặt trong vỏ tại {k['doi']}° ({v})", round(k["cheo"], 1)] for i, p in enumerate((k["trai"], k["phai"]))]
    ra.append([n[8], f"Tâm miệng nhánh → mặt trong vỏ phía đối diện {k['doi']}° ({v})", round(k["qua_than"], 1)])
    ra += [[n[9 + i], f"Cao từ mặt trên landing bar đáy → tim miệng nhánh, phía {p}° ({v})", round(k["tim_mat_tren"], 1)] for i, p in enumerate((k["trai"], k["phai"]))]
    ra += [[n[11], f"Vị trí quấn thước chu vi, cách miệng nhánh ({v})", CACH_MIENG], [n[12], f"Chu vi miệng nhánh (OD {k['od']:.0f}) ({v})", round(k["chu_vi"], 1)]]
    return ra

def _phia(k, goc):
    """dấu của trục c trên mặt cắt ứng với phía `goc`°"""
    ux, uy = ang_pt((0, 0), 1, goc); cx, cy = ac_xy(k["a"]["axis"], 0, 1); return 1 if ux * cx + uy * cy > 0 else -1

def ve_mat_bang(sk, k, C, R, nhan=None):
    """trên mặt cắt qua nhánh"""
    ax = k["a"]["axis"]; n = k["ten"]; L, w, t = k["L"], k["od"], k["t"]; ngang = ax in ("+x", "-x")
    P = lambda a, c: (C[0] + ac_xy(ax, a, c)[0], C[1] + ac_xy(ax, a, c)[1]); xa = P(-k["ri"], 0)
    nhan = nhan or sk.label
    for i, p in enumerate((k["trai"], k["phai"])):
        s = _phia(k, p); e = max(R, w / 2) + 650
        sk.dim_lin(C, P(L, s * w / 2), P(L / 2, s * e), 0 if ngang else 90, n[4 + i]); nhan(P(L / 2 - 600, s * (e + 230)), n[4 + i])
        q = P(L, s * (w / 2 - t)); f = 0.40; tp = (q[0] + (xa[0] - q[0]) * f, q[1] + (xa[1] - q[1]) * f)
        sk.dim_al(q, xa, xa, n[6 + i], tp); u = P(L + (-k["ri"] - L) * f, s * ((w / 2 - t) * (1 - f) + 330)); nhan(u, n[6 + i])
    tp = P(L + (-k["ri"] - L) * 0.72, 0); sk.dim_al(P(L, 0), xa, xa, n[8], tp); nhan(P(L + (-k["ri"] - L) * 0.72, 290), n[8])
    return max(0, max(R, w / 2) + 900 - R)

def ve_chu_vi(sk, k, vcx, vr, y0, sgn, reach):
    """trên hình A: chỗ quấn thước cách miệng 100"""
    n = k["ten"]; x1 = vcx + sgn * reach; x0 = x1 - sgn * CACH_MIENG; yt = y0 + k["h"] + k["od"] / 2; yd = y0 + k["h"] - k["od"] / 2
    sk.line((x0, yd), (x0, yt), color=8); sk.dim_lin((min(x0, x1), yt), (max(x0, x1), yt), (x0, yt + 450), 0, n[11]); sk.label(((x0 + x1) / 2, yt + 950), n[11])
    sk.text((vcx, y0 - 1230), f"{n[12]} CIRCUMFERENCE (BRANCH OD {k['od']:.0f}) = {k['chu_vi']:.0f} - MEASURED {CACH_MIENG:.0f} FROM BRANCH MOUTH", 130)
    sk.json["dims"].append({"name": n[12], "value": round(k["chu_vi"], 1)})

def ve_hinh_b(sk, k, model, X, y0):
    """hình B: đứng ngoài nhìn thẳng vào miệng nhánh. X = tim hình. → khung (x0, y0, x1, y1)"""
    n = k["ten"]; H, R = model.H, model.OD_top / 2; ri = model.ID_bot_lb / 2; lo = max(r.r.get("lb_out", 0) for r in model.rings) or R; y2 = y0 + H; t = k["lb"]; yc = y0 + k["h"]; r_ = k["od"] / 2
    vl, vr = X - R, X + R; hinh = k["hinh"] = tim_hinh(model, k)
    if hinh:      # nét Tekla thật
        for a, b, c, d, _ in hinh["segs"]: sk.line((X + a, y0 + b), (X + c, y0 + d))
        for a, b, c, d, e, full in hinh["arcs"]: sk.circle((X + a, y0 + b), c) if full else sk.arc((X + a, y0 + b), c, d, e)
    else:         # chưa nạp tờ có hình này: dựng vỏ, landing bar từng tầng và miệng nhánh từ số đo
        for x in (vl, vr): sk.line((x, y0), (x, y2))
        sk.line((vl, y2), (vr, y2)); sk.circle((X, yc), r_); sk.circle((X, yc), r_ - k["t"])
        for y in _muc(model):
            if y < H - 1: sk.line((X - lo, y0 + y), (X + lo, y0 + y))
        for x in (X - lo, X + lo): sk.line((x, y0), (x, y0 + t))
    sk.line((X, y0 - 350), (X, y2 + 350), color=8); sk.line((X - r_ - 250, yc), (X + r_ + 250, yc), color=8)
    so = {0: ("A11", "A15"), 90: ("A12", "A16"), 180: ("A13", "A17"), 270: ("A14", "A18")}; q = lambda p, z, f: (p[0] + (z[0] - p[0]) * f, p[1] + (z[1] - p[1]) * f)
    for s, g, x in ((-1, k["trai"], vl), (1, k["phai"], vr)):
        a, b = so[g]; sk.dim_lin((x, y0), (x, y2), (x + s * (max(lo, R) - R + 1300), y0), 90, a); sk.label((x + s * (max(lo, R) - R + 2050), (y0 + y2) / 2), a, g)
        p0, p1 = (X - s * ri, y0), (x, y2); f = 0.13; tp = q(p1, p0, f); sk.dim_al(p0, p1, p1, b, tp); sk.label((x - s * 150, y2 + 380), b, g)
        m = n[9] if s < 0 else n[10]; sk.dim_lin((X + s * r_, y0 + t), (X + s * r_, yc), (X + s * (max(lo, R) + 420), y0), 90, m); sk.label((X + s * (max(lo, R) + 420) + (-330 if s < 0 else 190), y0 + t + 0.80 * k["h"]), m)
    for i, a in enumerate((0, 45, 90, 135)):
        tp = ang_pt((X, yc), r_ * 0.62, a); sk.dim_al(ang_pt((X, yc), r_, a + 180), ang_pt((X, yc), r_, a), (X, yc), n[i], tp)
        w = math.radians(a + 90); sk.label((tp[0] - math.sin(w) * 270, tp[1] + math.cos(w) * 270), n[i])
    sk.text((X, y0 - 900), f"ELEVATION B - VIEW INTO BRANCH MOUTH ({k['trai']}° - {k['phai']}°)", 200, 1)
    return X - max(lo, R) - 2600, y0 - 1300, X + max(lo, R) + 2600, y2 + 800
