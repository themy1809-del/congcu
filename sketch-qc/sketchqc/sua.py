"""Sửa sketch đã dựng: xoá điểm đo, đo thêm điểm mới, dồn số, hoàn tác – và đổi file DXF thành nét vẽ cho giao diện.

Mọi dim và ô nhãn trong DXF mang thẻ tên điểm đo (XDATA SKETCH_QC), nên xoá đúng điểm chứ không đoán theo vị trí.
A1~A18 là điểm cố định của quy tắc đo: không xoá, không đổi số. Điểm A từ A19, P và L từ 1 tự dồn."""
import json, math, os, re, shutil
import ezdxf
from . import core, khung

APP = "SKETCH_QC"
DAU = {"A": 19, "P": 1, "L": 1}      # số đầu tiên được dồn của từng dãy

def the(e, ten=None):
    """gắn (ten) hoặc đọc thẻ tên điểm đo của một đối tượng"""
    if ten is not None:
        if APP not in e.doc.appids: e.doc.appids.new(APP)
        e.set_xdata(APP, [(1000, str(ten))]); return ten
    return e.get_xdata(APP)[0].value if e.has_xdata(APP) else None

def _so(t):
    g = re.fullmatch(r"([APL])(\d+)", t or ""); return (g.group(1), int(g.group(2))) if g else None

def goc(out, key): return os.path.join(out, "SKETCH_" + key.replace(" ", "_"))

# ---------------------------------------------------------------- đọc
def _net(e, ten, ra, mac):
    t = e.dxftype(); d = e.dxf; q = lambda v: round(v, 2)
    w = d.get("lineweight", -1); w = mac if w is None or w < 0 else w
    if t == "LINE": ra.append(["L", q(d.start.x), q(d.start.y), q(d.end.x), q(d.end.y), w, ten, 1 if d.layer == "SKETCH-TIM" else 0])
    elif t == "ARC": ra.append(["A", q(d.center.x), q(d.center.y), q(d.radius), q(d.start_angle), q(d.end_angle), w, ten])
    elif t == "CIRCLE": ra.append(["C", q(d.center.x), q(d.center.y), q(d.radius), w, ten])
    elif t == "LWPOLYLINE": ra.append(["P", [[q(p[0]), q(p[1])] for p in e], 1 if e.closed else 0, w, ten])
    elif t == "SOLID": ra.append(["S", [[q(p.x), q(p.y)] for p in (d.vtx0, d.vtx1, d.vtx3, d.vtx2)], ten])
    elif t == "TEXT":
        ten = ten or (d.text if _so(d.text) else None)      # P1~P4, L1~L8 là chữ thường
        giua = d.get("halign", 0) != 0; p = d.align_point if giua and d.hasattr("align_point") else d.insert
        ra.append(["T", q(p.x), q(p.y), q(d.height), q(d.get("rotation", 0)), 1 if giua else 0, d.text, 1 if d.style == "ARIAL-BOLD" else 0, ten])
    elif t == "MTEXT":
        r = math.degrees(math.atan2(d.text_direction.y, d.text_direction.x)) if d.hasattr("text_direction") else d.get("rotation", 0); s = e.plain_text().strip()
        if s: ra.append(["T", q(d.insert.x), q(d.insert.y), q(d.char_height), q(r), 1 if d.attachment_point in (2, 5, 8) else 0, s, 1 if d.get("style") == "ARIAL-BOLD" else 0, ten])
    elif t in ("DIMENSION", "INSERT"):
        for z in e.virtual_entities(): _net(z, ten, ra, 9 if t == "DIMENSION" else mac)

def xem(out, key):
    """→ dữ liệu cho giao diện: tờ in, nét vẽ, bảng điểm đo, kiểm chéo, các bước"""
    b = goc(out, key); doc = ezdxf.readfile(b + ".dxf"); ra = []; mac = {y.dxf.name: max(9, y.dxf.lineweight) for y in doc.layers}
    for e in doc.modelspace():
        if e.dxf.layer != "TEKLA-GOC": _net(e, the(e), ra, mac.get(e.dxf.layer, 25))
    d = json.load(open(b + ".json", encoding="utf-8")); to = json.load(open(b + ".to.json", encoding="utf-8")) if os.path.exists(b + ".to.json") else []
    V = {x["name"]: x["v"] for x in _canh(b) if x.get("t") == "dim"}
    return {"section": key, "to": [{"ten": s["title"], "phu": s["sub"], "k": s["k"], "box": s["box"]} for s in to], "net": ra,
            "diem": [{"ten": r[0], "mota": r[1], "so": V.get(r[0], math.floor(r[2] + 0.5) if isinstance(r[2], (int, float)) else None), "xoa": xoa_duoc(r[0])} for r in d.get("rows", []) if _so(r[0])],
            "kiem": d.get("evidence") or [], "buoc": d.get("trace") or [], "canhbao": d.get("warnings") or [], "sua": bool(_lich_su(out, key)), "sua_duoc": bool(to) and any(n[-1] == "A1" or "A1" in n for n in ra)}

def _canh(b):
    p = b + ".scene.json"; return json.load(open(p, encoding="utf-8"))["scene"] if os.path.exists(p) else []

def xoa_duoc(ten): s = _so(ten); return bool(s) and s[1] >= DAU[s[0]]

# ---------------------------------------------------------------- dồn số
def bang_don(ten):
    """tên các điểm còn lại → {cũ: mới}"""
    ra = {}
    for c, dau in DAU.items():
        for i, n in enumerate(sorted({s[1] for s in map(_so, ten) if s and s[0] == c and s[1] >= dau})): ra[f"{c}{n}"] = f"{c}{dau + i}"
    return ra

def doi_chu(s, doi, mat=()):
    """đổi tên điểm đo trong một dòng chữ; khoảng 'A19~A24' co lại theo điểm còn sống; None = chữ của điểm đã xoá"""
    g = re.match(r"([APL]\d+)\b(?!\s*[~\-–])", s)
    if g and g.group(1) in mat: return None
    def khoang(m):
        c, a, z = m.group(1), int(m.group(2)), int(m.group(4)); song = sorted(int(k[1:]) for k in doi if k[0] == c and a <= int(k[1:]) <= z); co_dinh = [n for n in range(a, min(z, DAU[c] - 1) + 1)]
        moi = co_dinh + [int(doi[f"{c}{n}"][1:]) for n in song]
        return m.group(0) if not moi else f"{c}{moi[0]}" if len(moi) == 1 else f"{c}{moi[0]}{m.group(3)}{c}{moi[-1]}"
    giu = []
    def cat(m): giu.append(khoang(m)); return f"\x00{len(giu) - 1}\x00"
    s = re.sub(r"\b([APL])(\d+)(\s*[~–]\s*)\1?(\d+)\b", cat, s); s = re.sub(r"\b[APL]\d+\b", lambda m: doi.get(m.group(0), m.group(0)), s)
    return re.sub(r"\x00(\d+)\x00", lambda m: giu[int(m.group(1))], s)

# ---------------------------------------------------------------- lưu và hoàn tác
DUOI = (".dxf", ".json", ".scene.json", ".to.json")
def _lich_su(out, key):
    d = os.path.join(out, "lich_su", key.replace(" ", "_")); return sorted((os.path.join(d, x) for x in os.listdir(d)), key=lambda p: int(os.path.basename(p))) if os.path.isdir(d) else []

def _cat_ban(out, key):
    L = _lich_su(out, key); d = os.path.join(out, "lich_su", key.replace(" ", "_"), str(int(os.path.basename(L[-1])) + 1 if L else 1)); os.makedirs(d)
    for x in DUOI:
        if os.path.exists(goc(out, key) + x): shutil.copy2(goc(out, key) + x, os.path.join(d, "ban" + x))
    p = _nho(out, key)
    if os.path.exists(p): shutil.copy2(p, os.path.join(d, "ban.sua"))

def _nho(out, key): return os.path.join(out, "SUA_" + key.replace(" ", "_") + ".json")

def xoa_lich_su(out, key):
    d = os.path.join(out, "lich_su", key.replace(" ", "_"))
    if os.path.isdir(d): shutil.rmtree(d)

def hoan_tac(out, key, in_lai=True):
    L = _lich_su(out, key)
    if not L: raise ValueError("không còn bước nào để hoàn tác")
    for x in DUOI:
        if os.path.exists(os.path.join(L[-1], "ban" + x)): shutil.copy2(os.path.join(L[-1], "ban" + x), goc(out, key) + x)
    s = os.path.join(L[-1], "ban.sua"); p = _nho(out, key)
    if os.path.exists(s): shutil.copy2(s, p)
    elif os.path.exists(p): os.remove(p)
    shutil.rmtree(L[-1])
    if in_lai: _in(out, key, ezdxf.readfile(goc(out, key) + ".dxf"))

def _in(out, key, doc):
    b = goc(out, key); khung.pdf(doc, b + ".pdf", json.load(open(b + ".to.json", encoding="utf-8")))

def _but(doc):
    """bút vẽ cùng kiểu với sketch đang mở"""
    sk = core.Sketch.__new__(core.Sketch); sk.adj = {}; sk.manh = False; sk.vet = []; sk.ghi = {}; sk.scene = []; sk.doc = doc; sk.msp = doc.modelspace(); sk.json = {"points": [], "dims": [], "figures": []}; sk.svg = []; sk.tinh = set(); sk.tekla = []; sk.khoa = []
    return sk

def _ve_them(sk, ten, kieu, p1, p2, vt=None):
    """vt: điểm đặt đường dim (ngang/đứng) hoặc chỗ đặt số (thẳng). → (mô tả, số đo)"""
    if math.dist(p1, p2) < 1: raise ValueError("hai điểm đo trùng nhau")
    m = ((p1[0] + p2[0]) / 2, (p1[1] + p2[1]) / 2)
    if kieu == "ngang":
        if abs(p1[0] - p2[0]) < 1: raise ValueError("hai điểm này không có khoảng cách ngang")
        y = vt[1] if vt else max(p1[1], p2[1]) + 500; sk.dim_lin(p1, p2, (m[0], y), 0, ten); sk.label((m[0], y + 320), ten); return "Khoảng cách ngang (QC đo thêm)", abs(p1[0] - p2[0])
    if kieu == "dung":
        if abs(p1[1] - p2[1]) < 1: raise ValueError("hai điểm này không có chênh cao")
        x = vt[0] if vt else max(p1[0], p2[0]) + 500; sk.dim_lin(p1, p2, (x, m[1]), 90, ten); sk.label((x + 330, m[1]), ten); return "Khoảng cách đứng (QC đo thêm)", abs(p1[1] - p2[1])
    a = math.atan2(p2[1] - p1[1], p2[0] - p1[0]); n = (-math.sin(a), math.cos(a)); n = n if n[1] > 1e-9 or abs(n[1]) <= 1e-9 and n[0] < 0 else (-n[0], -n[1])
    t = vt or m; f = max(0.05, min(0.95, ((t[0] - p1[0]) * math.cos(a) + (t[1] - p1[1]) * math.sin(a)) / math.dist(p1, p2))); c = (p1[0] + (p2[0] - p1[0]) * f, p1[1] + (p2[1] - p1[1]) * f)
    sk.dim_al(p1, p2, c, ten, c); sk.label((c[0] + n[0] * 320, c[1] + n[1] * 260), ten); return "Khoảng cách thẳng (QC đo thêm)", math.dist(p1, p2)

def ap_dung(out, key, xoa=(), them=(), nho=True, cat=True):
    """xoá các điểm `xoa`, đo thêm `them` [{kieu: thang|ngang|dung, p1, p2, vt, mota}] rồi dồn số, in lại PDF. → {cũ: mới}"""
    cam = [t for t in xoa if not xoa_duoc(t)]
    if cam: raise ValueError(", ".join(cam) + ": điểm cố định của quy tắc đo (A1~A18), không xoá được")
    b = goc(out, key)
    if not os.path.exists(b + ".to.json"): raise ValueError("sketch này dựng bằng bản cũ, chưa có thẻ điểm đo: dựng lại section rồi mới sửa được")
    doc = ezdxf.readfile(b + ".dxf"); msp = doc.modelspace(); d = json.load(open(b + ".json", encoding="utf-8")); sc = json.load(open(b + ".scene.json", encoding="utf-8")) if os.path.exists(b + ".scene.json") else {"scene": []}; to = json.load(open(b + ".to.json", encoding="utf-8"))
    co = {t for t in (the(e) for e in msp) if _so(t)} | {r[0] for r in d["rows"] if _so(r[0])}; la = [t for t in xoa if t not in co]
    if la: raise ValueError("sketch không có điểm " + ", ".join(la))
    hinh = {x["name"]: x for x in d.get("dims", [])}; ghi = []
    for t in xoa: ghi.append({"xoa": t, **{k: hinh[t][k] for k in ("p1", "p2") if t in hinh and k in hinh[t]}})
    mat = set(xoa); doi = bang_don(co - mat); moi = {}
    for lay in doc.layouts:
        for e in list(lay):
            t = the(e)
            if t in mat: lay.delete_entity(e); continue
            if e.dxftype() in ("TEXT", "MTEXT"):
                cu = e.dxf.text if e.dxftype() == "TEXT" else e.text; s = doi_chu(cu, doi, mat)
                if s is None: lay.delete_entity(e); continue
                if s != cu:
                    if e.dxftype() == "TEXT": e.dxf.text = s
                    else: e.text = s
            if t in doi: the(e, doi[t])
    so_max = {c: max([DAU[c] - 1] + [int(v[1:]) for v in doi.values() if v[0] == c]) for c in DAU}; sk = _but(doc); dong = []
    for x in them:
        so_max["A"] += 1; ten = f"A{so_max['A']}"; p1, p2 = [tuple(map(float, x[k])) for k in ("p1", "p2")]; mt, v = _ve_them(sk, ten, x.get("kieu", "thang"), p1, p2, x.get("vt")); moi[ten] = v
        dong.append([ten, (x.get("mota") or "").strip() or mt, round(v, 1)]); ghi.append({"them": {**x, "p1": list(p1), "p2": list(p2)}})
    lai = lambda n: doi.get(n, n)
    d["rows"] = [[lai(r[0]), *r[1:]] for r in d["rows"] if r[0] not in mat] + dong
    for k in ("dims", "points"):
        if k in d: d[k] = [{**x, "name": lai(x["name"])} for x in d[k] if x.get("name") not in mat] + [x for x in sk.json[k]]
    S = []
    for x in sc["scene"]:
        if x.get("name") in mat: continue
        if "name" in x: x = {**x, "name": lai(x["name"])}; x = {**x, "id": x["name"]} if "id" in x else x
        elif x.get("t") == "text": s = doi_chu(x["s"], doi, mat); x = None if s is None else {**x, "s": s}
        if x: S.append(x)
    sc["scene"] = S + sk.scene
    for s in to:
        for k in ("sub", "title"): s[k] = doi_chu(s[k], doi) or s[k]
    _noi_to(to, sk.scene)
    if cat: _cat_ban(out, key)
    doc.saveas(b + ".dxf")
    for duoi, v in ((".json", d), (".scene.json", sc), (".to.json", to)): json.dump(v, open(b + duoi, "w", encoding="utf-8"), ensure_ascii=False)
    khung.pdf(doc, b + ".pdf", to)
    if nho:
        p = _nho(out, key); cu = json.load(open(p, encoding="utf-8")) if os.path.exists(p) else []; json.dump(cu + ghi, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return {k: v for k, v in doi.items() if k != v}, sorted(moi)

def _noi_to(to, scene):
    """nét đo thêm nằm ngoài vùng in của tờ gần nhất thì nới tờ đó, tỷ lệ in tính lại"""
    P = [p for x in scene for p in ([x["p"]] if x["t"] == "label" else [x["p1"], x["p2"], x.get("dl") or x.get("tp") or x["p1"]] if x["t"] == "dim" else [])]
    for p in P:
        if not to or any(s["box"][0] + 300 <= p[0] <= s["box"][2] - 300 and s["box"][1] + 150 <= p[1] <= s["box"][3] - 150 for s in to): continue
        xa = lambda s: max(s["box"][0] - p[0], p[0] - s["box"][2], s["box"][1] - p[1], p[1] - s["box"][3], 0); s = min(to, key=xa); b = s["box"]
        s["box"] = [min(b[0], p[0] - 400), min(b[1], p[1] - 250), max(b[2], p[0] + 400), max(b[3], p[1] + 250)]
        g = khung.sheets([("x", *s["box"])])[0]; s.update({k: g[k] for k in ("k", "vw", "vh")})

def ap_lai(out, key, log=print):
    """section vừa dựng lại: áp lại các sửa đổi QC đã lưu. Điểm xoá chỉ nhận khi đúng vị trí cũ (lệch < 1 mm)."""
    p = _nho(out, key); xoa_lich_su(out, key)
    if not os.path.exists(p): return
    L = json.load(open(p, encoding="utf-8")); n = 0; truot = []
    for g in L:
        D = {x["name"]: x for x in json.load(open(goc(out, key) + ".json", encoding="utf-8")).get("dims", [])}
        try:
            if "them" in g: ap_dung(out, key, them=[g["them"]], nho=False, cat=False)
            else:
                t = g["xoa"]
                if "p1" in g:
                    t = next((k for k, x in D.items() if "p1" in x and math.dist(x["p1"], g["p1"]) < 1 and math.dist(x["p2"], g["p2"]) < 1 and xoa_duoc(k)), None)
                    if t is None: raise ValueError("hình đã khác")
                ap_dung(out, key, xoa=[t], nho=False, cat=False)
            n += 1
        except ValueError as ex: truot.append(f"{g.get('xoa') or 'điểm đo thêm'} ({ex})")
    log(f"  áp lại {n}/{len(L)} sửa đổi của QC" + (" – KHÔNG áp được: " + "; ".join(truot) if truot else ""))
