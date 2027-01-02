# -*- coding: utf-8 -*-
"""Bản vẽ kiểu Tekla GIẢ (số tự đặt): GA, tờ mặt cắt, tờ chi tiết flash bell, để thử dựng trọn section với đáp số biết trước."""
import math, os
import ezdxf

D, T, LB, VO = 4000.0, 12.0, 20.0, 1480.0                      # OD thân, dày, dày landing bar, cao tấm
ID_LB, OD_LB = D - 60, D + 300
BELL = dict(od=1000.0, t=10.0, mat=2200.0, nua=600.0, khe=2.0, L=2400.0, cao=1500.0, nz=(("N1", 500.0, 0), ("N2", 1300.0, 90), ("N3", 1900.0, 180)))
DAP = {"SECTION 3": dict(H=3000, OD=4000, ID=3940), "SECTION 4": dict(H=3000, OD=4000, ID=3940)}

class To:
    def __init__(s): s.d = ezdxf.new(); s.ms = s.d.modelspace(); s.n = 0
    def khoi(s, loai, vid, ve): s.n += 1; t = f"{loai}-1-{s.n} - {vid}"; b = s.d.blocks.new(t); ve(b); s.ms.add_blockref(t, (0, 0)); return t
    def chu(s, loai, vid, L):
        def ve(b): [b.add_text(t, height=2, dxfattribs={"insert": p}) for t, p in L]
        return s.khoi(loai, vid, ve)
    def hop(s, vid, x0, y0, x1, y1):
        def ve(b):
            P = [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)]
            for p, q in zip(P, P[1:]): b.add_line(p, q)
        return s.khoi("Part", vid, ve)
    def mui(s, loai, vid, t, tu, den):
        def ve(b):
            a = math.atan2(tu[1] - den[1], tu[0] - den[0]); b.add_line(tu, den); b.add_text(t, height=2, dxfattribs={"insert": tu})
            for g in (-.3, .3): b.add_line(den, (den[0] + 1.5 * math.cos(a + g), den[1] + 1.5 * math.sin(a + g)))
        return s.khoi(loai, vid, ve)
    def dim(s, vid, v, p, q): return s.khoi("StraightDimension", vid, lambda b: (b.add_line(p, q), b.add_text(f"[{v:g}]", height=2, dxfattribs={"insert": ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2 + 1)})))
    def ten(s, vid, x, y, so, tl): s.chu("Unknown", vid, [("SECTION:", (x, y)), (so, (x + 15, y)), ("-", (x + 20, y)), (so, (x + 23, y)), ("SCALE:", (x, y - 5)), (f"1:{tl}", (x + 12, y - 5))])

def _vanh(t, vid, c, so, ma, bell, tl=50):
    """mặt cắt ngang: 3 tấm vỏ, 3 đoạn landing bar; có bell thì tấm vỏ hướng 90° để trống chỗ bell"""
    C = lambda r, a: (c[0] + r / tl * math.cos(math.radians(a + 90)), c[1] + r / tl * math.sin(math.radians(a + 90)))
    def cung(r0, r1, a, z):
        def ve(b):
            for r in (r0, r1): b.add_arc(c, r / tl, a + 90, z + 90)
            for g in (a, z): b.add_line(C(r0, g), C(r1, g))
        return ve
    for i, m in enumerate(ma):
        t.khoi("Part", vid, cung(D / 2 - T, D / 2, i * 120, i * 120 + 120)); t.khoi("Part", vid, cung(ID_LB / 2, OD_LB / 2, i * 120, i * 120 + 120)); g = (30, 210, 300)[i]; t.mui("Mark", vid, m, C(D / 2 + 700, g), C(D / 2, g))
    for a in (0, 90, 180, 270): t.chu("Text", vid, [(f"{a}°", C(D / 2 + 400, a))])
    t.dim(vid, D, (c[0] - D / 2 / tl, c[1] - 60), (c[0] + D / 2 / tl, c[1] - 60))
    if bell:
        B = BELL; x = lambda a: c[0] - a / tl; y = lambda v: c[1] + v / tl; r = B["od"] / 2
        t.hop(vid, x(B["mat"] + 900), y(-r), x(B["mat"] + B["khe"]), y(r)); t.hop(vid, x(B["mat"]), y(-B["nua"]), x(B["mat"] - 12), y(B["nua"])); t.dim(vid, B["mat"], (x(B["mat"]), y(1500)), (x(0), y(1500))); t.mui("Mark", vid, "00FLB9001", (x(3400), y(900)), (x(2700), y(r)))
    t.ten(vid, c[0] - 12, c[1] - 70, so, tl)

def _ga(t, vid, goc, ma, so, bell, tl=100):
    """hình chiếu đứng hai vành chồng nhau"""
    X = lambda v: goc[0] + v / tl; Y = lambda v: goc[1] + v / tl
    for k in range(2):
        z = k * (LB + VO); t.hop(vid, X(-OD_LB / 2), Y(z), X(OD_LB / 2), Y(z + LB)); t.hop(vid, X(-D / 2), Y(z + LB), X(D / 2), Y(z + LB + VO))
        t.mui("Text", vid, f"{ma[3 * k]}~{ma[3 * k + 2]}", (X(D / 2 + 1500), Y(z + 900)), (X(D / 2 - 100), Y(z + 700)))
        h = z + 400
        def ve(b, h=h, n=so[k]):
            for s in (-1, 1): b.add_line((X(s * (D / 2 + 300)), Y(h)), (X(s * (D / 2 + 900)), Y(h))); b.add_line((X(s * (D / 2 + 900)), Y(h)), (X(s * (D / 2 + 900)), Y(h - 300))); b.add_text(n, height=2, dxfattribs={"insert": (X(s * (D / 2 + 900)), Y(h + 100))})
        t.khoi("SectionMark", vid, ve)
    if bell:
        c = (X(0), Y(BELL["cao"]))
        for r in (BELL["od"] / 2, BELL["od"] / 2 - BELL["t"], BELL["nua"]): t.khoi("Part", vid, lambda b, r=r: b.add_circle(c, r / tl))

def _chi_tiet_bell(t, tl=50):
    B = BELL; r = B["od"] / 2; c = (200.0, 100.0); v = "501"; X = lambda a: c[0] + a / tl; Y = lambda y: c[1] + y / tl; m = 0.0      # gốc = mặt vành, chỏm về bên trái
    e = B["khe"]; than = B["L"] - 250
    t.hop(v, X(-e - than), Y(-r), X(-e), Y(r)); t.hop(v, X(0), Y(-B["nua"]), X(12), Y(B["nua"]))
    def chom(b): P = [(X(-e - than - 250 * math.cos(math.radians(a))), Y(r * math.sin(math.radians(a)))) for a in range(-90, 91, 5)]; [b.add_line(p, q) for p, q in zip(P, P[1:])]
    t.khoi("Part", v, chom); t.dim(v, B["od"], (X(-3000), Y(-r)), (X(-3000), Y(r))); t.dim(v, B["L"] + e, (X(-e - B["L"]), Y(1500)), (X(0), Y(1500))); t.dim(v, B["mat"] + B["L"] + e, (X(-e - B["L"]), Y(1800)), (X(B["mat"]), Y(1800)))
    for n, x, g in B["nz"]:
        if g == 90: t.khoi("Part", v, lambda b, x=x: b.add_circle((X(-x), Y(0)), 60 / tl)); q = (X(-x + 40), Y(0))
        else: s = 1 if g == 0 else -1; t.hop(v, X(-x - 50), Y(min(s * (r - 200), s * (r + 150))), X(-x + 50), Y(max(s * (r - 200), s * (r + 150)))); q = (X(-x + 30), Y(s * (r + 80)))
        t.mui("Text", v, n, (q[0] + 6, q[1] + 6), q); t.dim(v, x, (X(-x), Y(900)), (X(0), Y(900)))
    t.chu("Text", v, [("0°", (X(200), Y(r + 400)))]); t.chu("Text", v, [("180°", (X(200), Y(-r - 400)))]); t.ten(v, 180, 40, "A", tl)
    w = "502"; c2 = (400.0, 100.0); P = lambda a, b_: (c2[0] + a / 25, c2[1] + b_ / 25)      # mặt cắt ngang bell: 0° trên, 90° bên PHẢI (thuận chiều kim đồng hồ)
    for q in (r, r - B["t"]): t.khoi("Part", w, lambda b, q=q: b.add_circle(c2, q / 25))
    for n, _, g in B["nz"]:
        u = (math.sin(math.radians(g)), math.cos(math.radians(g))); a, b_ = (u[0] * (r - 200), u[1] * (r - 200)), (u[0] * (r + 150), u[1] * (r + 150)); f = (50 * abs(u[1]), 50 * abs(u[0])); L = sorted((a[0], b_[0])); H = sorted((a[1], b_[1])); p0, p1 = P(L[0] - f[0], H[0] - f[1]), P(L[1] + f[0], H[1] + f[1])
        t.hop(w, *p0, *p1); q = P(u[0] * (r + 80) + f[0] * .6, u[1] * (r + 80) + f[1] * .6); t.mui("Text", w, n, (q[0] + 6, q[1] + 6), q)
    for a in (0, 90, 180, 270): t.chu("Text", w, [(f"{a}°", P(900 * math.sin(math.radians(a)), 900 * math.cos(math.radians(a))))])
    t.ten(w, 385, 40, "A1", 25)

def ma(s): return [f"TED{9000 + s * 10 + i}" for i in range(1, 7)]

def dong_checklist():
    """dòng checklist của hai section dựng được: 6 tấm vỏ mỗi section, section 4 thêm flash bell"""
    dai = math.pi * (D - T) / 3; kg = round(dai * VO * T * 7.85e-6, 1); R = []
    for s in (3, 4): R += [[m, "TED", f"PL{T:g}X{VO:g}", "TED", kg, round(dai), f"SECTION {s}"] for m in ma(s)]
    return R + [["FLB9001", "FLASH BELL", f"PD{BELL['od']:g}X{BELL['t']:g}", "FLB", 600, BELL["L"], "SECTION 4"]]

def tao(d):
    """→ (GA, [tờ mặt cắt])"""
    os.makedirs(d, exist_ok=True); g, m, b = To(), To(), To()
    for i, s in enumerate((3, 4)):
        M = ma(s); so = (str(2 * i + 1), str(2 * i + 2)); _ga(g, "100", (100 + i * 150, 100), M, so, s == 4)
        for k in range(2): _vanh(m, str(200 + 2 * i + k), (150 + 260 * k, 150 + 260 * i), so[k], ["00" + x for x in M[3 * k:3 * k + 3]], s == 4 and k == 1)
    g.chu("Unknown", "100", [("ELEVATION", (150, 80)), ("SCALE:", (150, 75)), ("1:100", (162, 75))]); _chi_tiet_bell(b)
    P = [os.path.join(d, x) for x in ("GA_gia.dxf", "MAT_CAT_gia.dxf", "FLASH_BELL_gia.dxf")]
    for t, p in zip((g, m, b), P): t.d.saveas(p)
    return P[0], P[1:]
