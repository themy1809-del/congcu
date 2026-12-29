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

def measure(key, items, sec_docs, ga, note=lambda *a: None):
    D, E, T = miter_profile(items); S = ga["scale"]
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
    m["OD_main"] = me[1] - me[0]; m["OD_duct"] = de[1] - de[0]; m["A16"] = m["mouth"] - me[1]
    # chọn nét GA thuộc cụm này: block nằm gọn trong khung đo
    box = (-55, m["far"] + 2000, me[0] - 600, m["mouth"] + 55); geo = []; arcs = []; ext = {}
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
    m["rows"] = [("A11", "Dài tổng: đầu ống → mép xa ống ngang", m["far"]), ("A12", "Đầu ống → tim ống ngang", m["axis"]), ("A13", "Đầu ống → mép gần ống ngang", m["near"]),
                 ("A14", "Chéo: mép ngoài đầu ống → mép gần miệng ống ngang", math.hypot(m["near"], m["A16"])),
                 ("A15", "Chéo: tim đầu ống → tim miệng ống ngang", math.hypot(m["axis"], m["mouth"] - (me[0] + me[1]) / 2)), ("A16", "Mép ngoài ống → miệng ống ngang", m["A16"])]
    if noz: m["rows"] += [("A17", m["noz"]["ref_name"] + " → mép nozzle", m["noz"]["gap"]), ("A18", "Tim ống ngang → mặt bích nozzle", m["noz"]["face"]), ("A19", "Bề rộng thân nozzle", m["noz"]["w"])]
    if m["sup"]: m["rows"].append(("A20" if noz else "A17", "Đầu ống → tim gối thứ nhất", m["sup"][0]))
    for k in range(1, len(m["sup"])): m["rows"].append((f"A{int(m['rows'][-1][0][1:]) + 1}", f"Tim gối {k} → tim gối {k + 1}", m["sup"][k] - m["sup"][k - 1]))
    note("4 mẫu", f"ống Ø{D:g} cắt xiên 45° (vành elip {E:g}); số đo lấy trên GA tỷ lệ 1:{S:g}")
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
    m = measure(sec_name, items, sec_docs, ga, note); D = m["D"]; R = D / 2; t = shell_thk(items, D)
    if not t: raise ValueError(f"{sec_name}: checklist không ghi bề dày ống Ø{D:g}")
    ID = D - 2 * t; C = math.pi * D; sk = Sketch({}); gap = D + 2600
    Cs = [(k * gap, 0.0) for k in range(4)]
    for (c, rr, n0, tt) in ((Cs[0], R - t, 1, "MẶT CẮT BOTTOM (đầu ống) – ĐO ID A1~A4 – 1:1"), (Cs[1], R, 5, "MẶT CẮT TOP (miệng ống ngang) – ĐO OD A5~A8 – 1:1")):
        sk.circle(c, R); sk.circle(c, R - t)
        for a in range(0, 360, 45): sk.text(ang_pt(c, R + 200, a), f"{a}°", 90)
        for i, a in enumerate((0, 45, 90, 135)):
            tp = ang_pt(c, rr * 0.62, a); sk.dim_al(ang_pt(c, rr, a + 180), ang_pt(c, rr, a), c, f"A{i + n0}", tp)
            q = math.radians(a + 90); sk.label((tp[0] - math.sin(q) * 290, tp[1] + math.cos(q) * 290), f"A{i + n0}")
        sk.text((c[0], -R - 550), tt, 110, 1); sk.text((c[0], -R - 780), f"A{9 if n0 == 1 else 10} – CHU VI (OD {D:g}) = {C:.0f} mm", 100)
    sk.json["dims"] += [{"name": "A9", "value": round(C)}, {"name": "A10", "value": round(C)}]
    for c, ti, pts in ((Cs[2], "PLUMB", [("P1", 0), ("P2", 90), ("P3", 180), ("P4", 270)]), (Cs[3], "LEVEL", [(f"L{i + 1}", i * 45) for i in range(8)])):
        sk.circle(c, R)
        for nm, a in pts:
            sk.line(c, ang_pt(c, R, a)); sk.text(ang_pt(c, R + 200, a), f"{a}°", 90); sk.text(ang_pt(c, R - 220, a), nm, 90, 7); sk.json["points"].append({"name": nm, "angle": a, "fig": ti})
        sk.text((c[0], -R - 550), ti, 180, 7)
    # hình chiếu đứng: nét GA thật, ống nằm ngang như sketch mẫu
    ox, oy = 0.0, R + 5200; P = lambda u, v: (ox + u, oy + v); lo, hi, mo = m["pipe_lo"], m["pipe_hi"], m["mouth"]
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
        tp = (a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k); sk.dim_al(a, b, b, n, tp); sk.label((tp[0] + 80, tp[1] - 230), n)
    sk.line(P(m["axis"], mo + 100), P(m["axis"], lo - 200), color=8); sk.line(P(-100, ctr), P(m["far"] + 200, ctr), color=8)
    if m.get("noz"):
        z = m["noz"]; un = m["far"] + 250
        vertd("A17", z["hi"], z["ref"], z["u"] - 100, m["far"] + 100, z["u"] + 550); horiz("A18", m["axis"], z["u"], z["hi"], z["hi"], z["hi"] + 260); vertd("A19", z["lo"], z["hi"], z["u"], z["u"], z["u"] + 1150)
    names = [n for n, tx, _ in m["rows"] if "gối" in tx]; prev = 0
    for n, u in zip(names, m["sup"]): horiz(n, prev, u, lo if prev == 0 else lo - 150, lo - 150, lo - 800); prev = u
    top = oy + mo + 1900
    sk.text(P(m["far"] / 2, lo - 1350), "HÌNH CHIẾU ĐỨNG (nét GA, ống xoay nằm ngang) – 1:1", 130, 1)
    ev = evidence(m, items, sec_docs); bad = [e for e in ev if e["ok"] is False]
    codes = sorted({core.norm_code(str(i["code"])) for i in items if re.search(r"TED\d", str(i["code"]).upper())})
    sk.msp.add_mtext(("CẦN SOÁT | " if bad else "") + f"{sec_name} = ỐNG Ø{D:g} ĐẦU CẮT XIÊN 45° {codes[0]}~{codes[-1][-4:]} dày {t:g} | số đo theo GA đang nạp | 1:1 | " + ", ".join(f"{n} {v:.0f}" for n, _, v in m["rows"]),
                     dxfattribs={"layer": "SKETCH-QC", "color": 1, "char_height": 110, "width": 3 * gap, "style": "ARIAL-BOLD"}).set_location((-R, top + 700))
    rows = [[f"A{i + 1}", f"ID đầu ống, {a}°", round(ID, 1)] for i, a in enumerate((0, 45, 90, 135))] + [[f"A{i + 5}", f"OD miệng ống ngang, {a}°", round(D, 1)] for i, a in enumerate((0, 45, 90, 135))]
    rows += [["A9", "Chu vi đầu ống", round(C)], ["A10", "Chu vi miệng ống ngang", round(C)]] + [[n, tx, round(v, 1)] for n, tx, v in m["rows"]]
    rows += [[f"P{i + 1}", f"PLUMB {i * 90}°", ""] for i in range(4)] + [[f"L{i + 1}", f"LEVEL {i * 45}°", ""] for i in range(8)]
    b = lambda c: (c[0] - R - 900, -R - 1000, c[0] + R + 900, R + 500)
    figs = [(f"{sec_name} - MAT CAT BOTTOM - ID A1~A4", *b(Cs[0])), (f"{sec_name} - MAT CAT TOP - OD A5~A8", *b(Cs[1])),
            (f"{sec_name} - HINH CHIEU DUNG - A11~{m['rows'][-1][0]}", -1200, oy + lo - 1600, m["far"] + 3300, top), (f"{sec_name} - PLUMB / LEVEL", Cs[2][0] - R - 700, -R - 900, Cs[3][0] + R + 700, R + 500)]
    os.makedirs(out_dir, exist_ok=True); base = os.path.join(out_dir, f"SKETCH_{sec_name.replace(' ', '_')}"); sk.doc.saveas(base + ".dxf")
    data = {"section": sec_name, "template": "ong-cat-xien", "H": round(m["far"], 1), "OD": D, "ID": ID, "OD_top": D, **{n: round(v, 1) for n, v in val.items()}, "rows": rows, "dims": sk.json["dims"], "evidence": ev,
            "verified": not bad, "warnings": ["Số đo nozzle và gối theo GA đang nạp; kiểm tra revision trước khi nghiệm thu"]}
    json.dump(data, open(base + ".json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    json.dump({"section": sec_name, "units": "mm", "scene": sk.scene, "snap": []}, open(base + ".scene.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    core.pdf_export(sk.doc, base + ".pdf", figs)
    for e in ev: log(f"  kiểm chéo {'✓' if e['ok'] else '✗ LỆCH'} {e['name']}: {e['value']} ↔ {e['check']} {e['check_value']}")
    if bad: log("  ! CẦN SOÁT – " + "; ".join(e["name"] for e in bad))
    log(f"✓ {sec_name} (mẫu ống cắt xiên Ø{D:g}): " + " ".join(f"{n}={v:.0f}" for n, _, v in m["rows"]) + f" → {base}.dxf / .pdf / .json")
    return data
