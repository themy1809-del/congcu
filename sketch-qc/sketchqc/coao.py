"""Mẫu đo CỔ ÁO: thân ống có một nhánh lớn (theo sketch mẫu của người dùng).

BẮT BUỘC 2 hình chiếu đứng: A nhìn ngang thấy nhánh thò ra (nét GA), B nhìn thẳng vào miệng nhánh (dựng từ số đo).
13 điểm của nhánh: 4 đường kính miệng, 2 khoảng tim → hai mép miệng, 2 chéo trên mặt bằng, tim qua thân, 2 cao độ, vị trí quấn thước, chu vi miệng.
Mép xa đo tới MẶT TRONG vỏ phía đối diện; cao độ đo từ MẶT TRÊN landing bar đáy tới tim miệng nhánh."""
import math, re
from . import core
from .core import ang_pt, ac_xy, norm_code

CACH_MIENG = 100.0   # mm – chỗ quấn thước chu vi, tính từ miệng nhánh vào

def _day(model, ma):
    """bề dày ống nhánh từ profile PD<OD>X<dày>"""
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
    c = [(r, a) for r in model.rings for a in r.apps if a.get("nhanh") and a["body_w"] >= 0.45 * model.OD_top]
    if len(c) != 1: return None
    r, a = c[0]; h = [q[3] for q in model.nhanh if q[0] == a["nhanh"] and q[3] is not None]; t = _day(model, a["nhanh"]); lb = _day_landing_bar(model); len_ = _nhin_len(model)
    if len(h) != 1 or not t or not lb or len_ is None or abs(a["offset"]) >= 1: return None
    ri = r.r["shell_in"]; ri = round(ri * 2) / 2 if abs(ri * 2 - round(ri * 2)) <= 0.2 else ri; w = a["b1"] - a["b0"]; L = a["reach"]
    g = a["angle"]; trai = (g + 90) % 360 if len_ else (g - 90) % 360        # đứng ngoài nhìn vào miệng nhánh
    return {"r": r, "a": a, "goc": g, "L": L, "od": w, "t": t, "ri": ri, "h": h[0], "lb": lb, "tim_mat_tren": h[0] - lb, "qua_than": L + ri, "cheo": math.hypot(L + ri, w / 2 - t),
            "chu_vi": math.pi * (round(w) if abs(w - round(w)) <= 0.2 else w), "trai": trai, "phai": (trai + 180) % 360, "doi": (g + 180) % 360}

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

def ve_mat_bang(sk, k, C, R, vuong=None, dat=None):
    """trên mặt cắt qua nhánh"""
    ax = k["a"]["axis"]; n = k["ten"]; L, w, t = k["L"], k["od"], k["t"]; ngang = ax in ("+x", "-x")
    P = lambda a, c: (C[0] + ac_xy(ax, a, c)[0], C[1] + ac_xy(ax, a, c)[1]); xa = P(-k["ri"], 0)
    lech = 0
    for i, p in enumerate((k["trai"], k["phai"])):
        s = _phia(k, p); e = max(R, w / 2) + 650
        sk.dim_lin(C, P(L, s * w / 2), P(L / 2, s * e), 0 if ngang else 90, n[4 + i]); sk.label(P(L / 2 - 600, s * (e + 230)), n[4 + i])
        q = P(L, s * (w / 2 - t)); f = 0.40; tp = (q[0] + (xa[0] - q[0]) * f, q[1] + (xa[1] - q[1]) * f)
        sk.dim_al(q, xa, xa, n[6 + i], tp); u = P(L + (-k["ri"] - L) * f, s * ((w / 2 - t) * (1 - f) + 330)); sk.label(u, n[6 + i])
    tp = P(L + (-k["ri"] - L) * 0.72, 0); sk.dim_al(P(L, 0), xa, xa, n[8], tp); sk.label(P(L + (-k["ri"] - L) * 0.72, 290), n[8])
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
    vl, vr = X - R, X + R
    for x in (vl, vr): sk.line((x, y0), (x, y2))
    sk.line((vl, y2), (vr, y2)); sk.line((X - lo, y0), (X + lo, y0)); sk.line((X - lo, y0 + t), (X + lo, y0 + t))
    for x in (X - lo, X + lo): sk.line((x, y0), (x, y0 + t))
    sk.circle((X, yc), r_); sk.circle((X, yc), r_ - k["t"]); sk.line((X, y0 - 350), (X, y2 + 350), color=8); sk.line((X - r_ - 250, yc), (X + r_ + 250, yc), color=8)
    so = {0: ("A11", "A15"), 90: ("A12", "A16"), 180: ("A13", "A17"), 270: ("A14", "A18")}; q = lambda p, z, f: (p[0] + (z[0] - p[0]) * f, p[1] + (z[1] - p[1]) * f)
    for s, g, x in ((-1, k["trai"], vl), (1, k["phai"], vr)):
        a, b = so[g]; sk.dim_lin((x, y0), (x, y2), (x + s * 1300, y0), 90, a); sk.label((x + s * 2050, (y0 + y2) / 2), a, g)
        p0, p1 = (X - s * ri, y0), (x, y2); f = 0.13; tp = q(p1, p0, f); sk.dim_al(p0, p1, p1, b, tp); sk.label((tp[0] - s * 850, tp[1] + 260), b, g)
        m = n[9] if s < 0 else n[10]; sk.dim_lin((X + s * r_, y0 + t), (X + s * r_, yc), (X + s * (r_ + 420), y0), 90, m); sk.label((X + s * (r_ + 420) - s * 190, y0 + t + 0.22 * k["h"]), m)
    for i, a in enumerate((0, 45, 90, 135)):
        tp = ang_pt((X, yc), r_ * 0.62, a); sk.dim_al(ang_pt((X, yc), r_, a + 180), ang_pt((X, yc), r_, a), (X, yc), n[i], tp)
        w = math.radians(a + 90); sk.label((tp[0] - math.sin(w) * 270, tp[1] + math.cos(w) * 270), n[i])
    sk.text((X, y0 - 900), f"ELEVATION B - VIEW INTO BRANCH MOUTH ({k['trai']}° - {k['phai']}°)", 200, 1)
    return X - max(lo, R) - 2600, y0 - 1300, X + max(lo, R) + 2600, y2 + 700
