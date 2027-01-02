"""Kiểm tra quy tắc hình học không cần bản vẽ (chạy: python -m pytest hoặc python tests/test_rules.py)."""
import math, sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from sketchqc.core import ang_pt, norm_code, plate_height, parse_sections, find_appendages

def test_goc_0_dinh_nguoc_kim_dong_ho():
    c = (0, 0); r = 100
    assert ang_pt(c, r, 0) == (c[0] + r * math.cos(math.radians(90)), c[1] + r * math.sin(math.radians(90)))  # 0° = đỉnh
    x90, y90 = ang_pt(c, r, 90); assert x90 < -99 and abs(y90) < 1e-6                     # 90° = trái
    x180, y180 = ang_pt(c, r, 180); assert y180 < -99                                      # 180° = đáy
    x270, y270 = ang_pt(c, r, 270); assert x270 > 99                                       # 270° = phải

def test_norm_code():
    assert norm_code("00TED3214") == "TED3214"
    assert norm_code("XXTJS3001") == "TJS3001"
    assert norm_code(" ted3001 ") == "TED3001"

def test_plate_height():
    assert plate_height("PL16X1980") == 1980 and plate_height("PL 20 x 110") == 110 and plate_height("") is None

def test_cheo_ong_thang():
    # ID landing bar 7248.62, OD 7300.15, H 3950 → chéo 8277.6 (đã đối chiếu sketch tay 27/12/2026)
    d = math.hypot(7248.62 / 2 + 7300.15 / 2, 3950)
    assert abs(d - 8277.6) < 0.6

def test_parse_sections():
    assert parse_sections("30, 29 31-33") == ["SECTION 30", "SECTION 29", "SECTION 31", "SECTION 32", "SECTION 33"]
    assert parse_sections("section 5") == ["SECTION 5"]

def test_nozzle_tu_dim():
    # số liệu hộp bao lấy từ một mặt cắt thật (mm, so với tim): thân ống, mặt bích, cụm ngoài, PCL, tai 45° (không phải nozzle)
    R = 3650.07
    boxes = {"than": [3603.27, -383.75, 3868.38, 378.25], "bich": [3869.39, -433.73, 3879.39, 428.15],
             "ngoai": [4347.23, -377.98, 4415.87, 372.79], "pcl": [-3772.61, -381.15, -3603.66, 380.85],
             "pcl_tam": [-3782.61, -386.29, -3772.61, 385.71], "tai45": [3387.85, 1291.15, 3564.75, 1517.79],
             "vo": [-3650, -3650, 3650, 3650]}
    ap = {a["axis"]: a for a in find_appendages(boxes, R)}
    assert set(ap) == {"+x", "-x"}
    assert abs(ap["+x"]["face"] - 3879.39) < 0.01 and abs(ap["+x"]["reach"] - 4415.87) < 0.01 and abs(ap["+x"]["body_w"] - 762) < 0.01
    assert "pad" not in str(ap)
    pad = find_appendages({"op": [-3766.7, -1170, -3640, 1211]}, R); assert pad == []        # tấm ốp ôm vỏ: không đo
    assert ap["-x"]["face"] is None and abs(ap["-x"]["reach"] - 3782.61) < 0.01      # đối chiếu sketch tay: 3879.3 / 4415.8 / 3782.7 / 762

def _geo(rings):
    """hình giả: [(bán kính, số cung, lệch tâm x)]"""
    from sketchqc.core import Geo
    g = Geo()
    for r, n, dx in rings:
        for i in range(n): g.arcs.append(("Part", dx, 0.0, r, i * 360 / n, (i + 1) * 360 / n, False, f"p{r}"))
    return g

def test_khong_nham_mep_landing_bar_voi_mep_vo():
    # vỏ 1000/982 (dày 18), landing bar 976/1275: mép trong landing bar chỉ cách mép vỏ 6 mm, số cung bằng nhau
    from sketchqc.core import analyze_ring_view
    r = analyze_ring_view(_geo([(976, 8, 0), (982, 8, 0), (1000, 8, 0), (1275, 8, 0)]), 1.0, od_hint=2000)
    assert abs(r["shell_in"] - 982) < 0.1 and abs(r["lb_in"] - 976) < 0.1 and abs(r["lb_out"] - 1275) < 0.1
    # có thêm tấm ốp ngoài 1016 nhiều cung hơn: vẫn phải lấy landing bar vắt qua vỏ
    r = analyze_ring_view(_geo([(976, 4, 0), (982, 40, 0), (1000, 60, 0), (1016, 20, 0), (1275, 4, 0)]), 1.0, od_hint=2000)
    assert abs(r["lb_in"] - 976) < 0.1
    # không có landing bar thì không được bịa ra
    assert "lb_in" not in analyze_ring_view(_geo([(982, 8, 0), (1000, 8, 0)]), 1.0, od_hint=2000)

def test_so_hien_dung_nhu_ban_ve():
    from sketchqc.core import Sketch
    sk = Sketch({}); sk.tekla = [2500.0, 1200.0]
    assert sk.shown("A20", 2499.48) == ("2500", 2500)        # bản vẽ ghi 2500, hình đo 2499.48 → hiện 2500
    assert sk.shown("A20", 2498.9) == (None, 2499)           # lệch hơn 0.55 thì không được ép theo
    assert sk.shown("A15", 5000.46) == (None, 5000)        # số nguyên, làm tròn một lần (không thành 5000.5 rồi 5001)
    assert sk.shown("A1", 2499.48) == (None, 2499)

def test_to_in_a3():
    from sketchqc import khung
    from sketchqc.core import Sketch, sheet_layouts
    s = khung.sheets([("SECTION 1 - MAT CAT BOTTOM (1) - ID", 0, 0, 10000, 10000), ("SECTION 1 - HINH CHIEU DUNG", 0, 0, 3000, 800)])
    assert s[0]["k"] == 40 and s[1]["k"] == 10 and s[0]["title"] == "MẶT CẮT BOTTOM (1)"
    sk = Sketch({}); sk.line((0, 0), (100, 100)); sheet_layouts(sk.doc, [("S - MAT CAT TOP", 0, 0, 10000, 10000)], ["TED1", "TED9"])
    L = [l for l in sk.doc.layouts if l.name != "Model"]; v = [e for e in L[0].query("VIEWPORT") if e.dxf.get("id", 0) != 1][0]
    assert len(L) == 1 and abs(v.dxf.view_height / v.dxf.height - 40) < 1e-6 and not sk.doc.audit().errors
    assert sk.doc.header["$DIMSTYLE"] == "SKETCH-QC" and sk.doc.header["$DIMLFAC"] == 1

def test_to_in_khong_cat_mat_ma_tam():
    from sketchqc import khung
    from sketchqc.core import Sketch
    sk = Sketch({}); sk.text((950, 1050), "00TED0001", 60, align="LEFT"); sk.text((9000, 9000), "00TED0002", 60, align="LEFT")
    f, cut = khung.noi(sk.doc, [("S - MAT CAT TOP", 0, 0, 1000, 1000)])
    assert not cut and f[0][3] > 1300 and f[0][4] > 1100 and f[0][3] < 3000

def test_lenh_ai_khong_duoc_ghi_so():
    from sketchqc.tongquat import doc_lenh
    j, bo = doc_lenh('```json\n{"suy_luan":["B1"],"lenh":[{"l":"bo_dim","dim":["H1.D1"]},{"l":"xoa_file"},{"l":"dat_ten","dim":"H1.D2","nhan":"A5","gia_tri":100},{"l":"dat_ten","dim":"H1.D2","nhan":"X1"}]}\n```')
    assert [c["l"] for c in j["lenh"]] == ["bo_dim"] and len(bo) == 3

def test_net_dim_manh_hon_net_cau_kien():
    from sketchqc.core import Sketch
    d = Sketch({}).doc; assert d.layers.get("SKETCH-DIM").dxf.lineweight < d.layers.get("SKETCH-QC").dxf.lineweight

def test_cung_gay_khop_lai_dung_ban_kinh():
    import math
    from sketchqc.core import Geo, cung_gay
    g = Geo(); P = [(3 + 50 * math.cos(math.radians(a)), 7 + 50 * math.sin(math.radians(a))) for a in range(10, 131, 3)]
    g.segs = [("Part", *a, *b, 256, "P1") for a, b in zip(P, P[1:])] + [("Part", 0, 0, 90, 0, 256, "P1"), ("Part", 90, 0, 90, 90, 256, "P1")]
    A = cung_gay(g, 50).arcs
    assert len(A) == 1 and abs(A[0][3] - 50) < 1e-6 and abs(A[0][1] - 3) < 1e-6 and abs(A[0][4] - 10) < 1e-6 and abs(A[0][5] - 130) < 1e-6

def test_ga_xoay_nan_net_thang():
    from sketchqc.core import Geo, ga_xoay
    g = Geo(); g.segs = [("Part", 0, 0, 10, 10, 256, "P")]; r = ga_xoay({"view_id": "1", "labels": [], "geo": g, "scale": 100, "tips": {}}, 45)["geo"].segs[0]
    assert r[1] == r[3] and abs(abs(r[4] - r[2]) - 200 ** 0.5) < 1e-6

def test_ai_tren_may_khong_dung_model_mang():
    import json, threading
    from http.server import BaseHTTPRequestHandler, HTTPServer
    from sketchqc import ai
    nhan = []
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a): pass
        def tra(self, d): b = json.dumps(d).encode(); self.send_response(200); self.end_headers(); self.wfile.write(b)
        def do_GET(self): self.tra({"models": [{"name": "to:120b-cloud", "size": 1}, {"name": "khac:7b", "size": 9}, {"name": "qwen3:8b", "size": 5}, {"name": "nomic-embed-text", "size": 1}]})
        def do_POST(self): nhan.append(json.loads(self.rfile.read(int(self.headers["content-length"])))); self.tra({"message": {"content": '{"lenh":[]}'}})
    sv = HTTPServer(("127.0.0.1", 0), H); threading.Thread(target=sv.serve_forever, daemon=True).start(); cu, ai.MAY_URL = ai.MAY_URL, f"http://127.0.0.1:{sv.server_port}"
    try:
        assert ai.may_models() == ["qwen3:8b", "khac:7b"] and ai.hoi_may("qwen3:8b", "s", "c") == '{"lenh":[]}' and nhan[0]["format"] == "json"
        try: ai.hoi_may("to:120b-cloud", "s", "c"); assert False
        except ValueError: pass
    finally: ai.MAY_URL = cu; sv.shutdown()
    assert cu.startswith("http://127.0.0.1")

def test_lenh_don_so_cai_vao_autocad():
    """lệnh dồn số phải ghi đủ bundle, lần hai không ghi lại; LISP cân ngoặc, chỉ chữ ASCII"""
    import tempfile, re, xml.dom.minidom
    from sketchqc import autocad_lenh as L
    g = tempfile.mkdtemp(); assert L.ghi(g) and not L.ghi(g)
    b = os.path.join(g, "QC_DON_SO.bundle"); xml.dom.minidom.parse(os.path.join(b, "PackageContents.xml"))
    s = open(os.path.join(b, "Contents", "QC_DON_SO.lsp"), encoding="ascii").read(); assert "*qc-tudong* T" in s
    s = re.sub(r'"(\\.|[^"\\])*"|;[^\n]*', "", s); assert s.count("(") == s.count(")") > 100

def test_chu_sketch_tieng_anh():
    from sketchqc.tienganh import en, con_viet
    for t in ("MẶT CẮT BOTTOM 6-6 – ĐO ID LANDING BAR A1~A4 – 1:1", "HÌNH CHIẾU ĐỨNG", "SKETCH ĐO NGHIỆM THU QC – CẦN SOÁT", "CHI TIẾT 5 – A19~A25 – 1:1",
              "MẶT CẮT TOP (mặt cắt 1B, bỏ SLR) – ĐO OD VỎ A5~A8 – 1:1", "0° ở đỉnh hình, ngược chiều kim đồng hồ"): assert not con_viet(en(t)), en(t)

def test_nozzle_cung_va_nhan():
    """8 nozzle giả: trục nghiêng so với phương hướng tâm vẫn ra đúng góc trên vỏ, cung nối tiếp từ đường góc; nhãn chỉ vào chỗ trống phải báo thiếu"""
    from types import SimpleNamespace as O
    from sketchqc import nozzle as N
    R = 2000.0; segs = []; nhan = {}
    def ong(ten, goc, od, ngh, dai=(-30, 60)):
        a = math.radians(goc + 90); p = (R * math.cos(a), R * math.sin(a)); u = (math.cos(a + math.radians(ngh)), math.sin(a + math.radians(ngh))); v = (-u[1], u[0])
        c = [(p[0] + t * u[0] + w * v[0], p[1] + t * u[1] + w * v[1]) for t, w in ((dai[0], -od / 2), (dai[1], -od / 2), (dai[1], od / 2), (dai[0], od / 2))]
        for i in range(4): segs.append(("Part", *c[i], *c[(i + 1) % 4], 7, ten))
        nhan[ten] = [(p[0] + 20 * u[0], p[1] + 20 * u[1])]
    ong("N1", 268, 40, 3); ong("N2", 275, 40, -5); ong("N3", 280, 30, 0); ong("N4", 90, 40, 0)
    nhan["N9"] = [(0.0, R)]; n4 = nhan["N4"]; ong("N4", 90, 300, 0, (-5, 12)); segs[-4:] = [(*q[:6], "tam_op") for q in segs[-4:]]; nhan["N4"] = n4      # tấm ốp gia cường rộng hơn ống
    r = O(parts=O(segs=segs), r={"center": (0, 0), "shell_out": R})
    ds, thieu, lon = N.tim(r, 1.0, nhan); g = {n["ten"]: n for n in ds}
    assert thieu == ["N9"] and not lon and [round(g[t]["goc"], 6) for t in ("N1", "N2", "N3", "N4")] == [268, 275, 280, 90] and abs(g["N3"]["od"] - 30) < 1e-6 and abs(g["N4"]["od"] - 40) < 1e-6
    c = {q[3]: (q[2], q[4]) for q in N.chuoi_cung(ds, R)}; k = math.pi / 180 * R
    assert "N4" not in c and c["N1"][0] == "270°" and abs(c["N1"][1] - 2 * k) < 1e-6 and abs(c["N2"][1] - 5 * k) < 1e-6 and c["N3"][0] == "N2" and abs(c["N3"][1] - 5 * k) < 1e-6

def test_phieu_kiem_soat():
    """số trên phiếu = số đang hiện trên sketch; dung sai theo bảng ISO 13920; không làm tròn hai lần; nozzle schedule lệch OD phải báo"""
    import tempfile, openpyxl
    from sketchqc import phieu as F
    assert [F.iso_b(v) for v in (30, 31, 400, 401, 1000, 2000, 4000, 7300, 8301, 22934)] == [1, 2, 2, 3, 3, 4, 6, 8, 10, 16] and F.iso_g(4000) == 11 and F.iso_g(7300) == 16
    d = {"H": 2000.0, "OD_top": 3000.0, "rows": [["A1", "ID landing bar đáy, 0°", 2900.0], ["A9", "Chu vi đáy (OD)", 9424.8], ["A11", "Cao tổng tại 0°", 2000.0], ["A12", "Cao tổng tại 90°", 2000.0], ["A19", "tim → mặt ngoài cùng (…)", 1879.4], ["A20", "Bề rộng (đường kính) thân", 503.5], ["A21", "N1: cung trên mặt ngoài vỏ từ đường 0° đến tim N1", 254.8], ["N1", "N1: cao tim từ đáy landing bar", 900], ["P1", "PLUMB 0°", ""], ["L1", "LEVEL 0°", ""]],
         "rings": [{"codes": ["TED1"]}], "warnings": [], "evidence": [{"name": "OD", "source": "a", "value": 1, "check": "b", "check_value": 5, "ok": False}],
         "nozzles": [{"ten": "N1", "goc": 10, "od": 44.0, "rong": [44.0]}, {"ten": "N2", "goc": 90, "od": 273.0, "rong": [273.0, 526.0]}, {"ten": "N3", "goc": 90, "od": 500.0, "rong": [500.0]}]}
    sc = [{"t": "dim", "name": "A1", "v": 2900}, {"t": "dim", "name": "A11", "v": 2000}, {"t": "dim", "name": "A19", "v": 1880}, {"t": "text", "s": "A9 – CIRCUMFERENCE (BOTTOM OD 3000) = 9425 mm"}, {"t": "text", "s": "N1  10°  OD 44  EL 900  ARC 0°-N1 = 255"}]
    D = {q[0]: q for q in F.diem_do(d, sc)}
    assert [D[k][2] for k in ("A1", "A9", "A11", "A12", "A19", "A20", "A21", "N1")] == [2900, 9425, 2000, 2000, 1880, 503.5, 255, 900]
    assert [D[k][5] for k in ("A1", "A9", "A12", "A19", "A20", "A21", "N1", "P1", "L1")] == ["ID", "CHU_VI", "CAO", "TIM", "RONG", "CUNG", "CAO_DO", "PLUMB", "LEVEL"] and D["P1"][3] == 9 and D["P1"][4] == "max"
    assert F._gon(["A1", "A2", "A3", "A5", "N1"]) == "A1~A3, A5, N1"
    g = tempfile.mkdtemp(); assert F.doc_dung_sai(g) == {}; p = os.path.join(g, "DUNG_SAI_DU_AN.xlsx"); wb = openpyxl.load_workbook(p); wb.active["C2"] = "±5"; wb.save(p); assert F.doc_dung_sai(g) == {"ID": 5.0} and F.diem_do(d, sc, {"ID": 5.0})[0][3::3] == (5.0, "dự án")
    q = os.path.join(g, "noz.xlsx"); wb = openpyxl.Workbook(); ws = wb.active; ws.append(["TED"]); ws.append(["NOZ. NO.", "DESCRIPTION", "SIZE & RATING", "MATERIAL", "CON", "OD (mm)", "CHIỀU DÀY DANH NGHĨA (mm)"])
    for r in (["N1", "TE", '1" 3000# B16.11', "A105", "SW", 33.4, 5.69], ["N2", "VB", '10" STD', "A106", "BE", 273.1, 9.27], ["N3", "X", '24" STD', "A106", "BE", 610, 9.53]): ws.append(r)
    wb.save(q); V = {r[0]: r for r in F.vat_tu(d, [{"code": "TED1", "profile": "PL16X100", "length": 10}, {"code": "XXTJS1", "profile": "PL1X1", "length": 1}], F.doc_nozzle(q)) if len(r) > 1}
    assert V["Vành 1"][9] == 16 and "Khớp hình" in V["N2"][10] and "LỆCH" in V["N3"][10] and "Khớp nối" in V["N1"][10] and abs(V["N2"][8] - 254.56) < 1e-6 and not any("TJS" in r[2] for r in V.values())

def test_con_lech_tam():
    """bốn phía của côn lệch tâm khác nhau; đồng tâm thì bằng nhau; ID landing bar đo từ tâm đầu nhỏ"""
    import math
    from sketchqc import cone, core
    d = cone.lech_tam(1000, 1500, 980, 1100, 2000, 10, (0.0, -100.0))      # tâm đầu lớn dời về 180°
    assert [round(d["lech"][a], 1) for a in (0, 180)] == [300.0, 500.0] and abs(d["lech"][90] - (math.sqrt(1500 ** 2 - 100 ** 2) - 1100)) < 1e-6 and abs(d["lech"][90] - d["lech"][270]) < 1e-9
    assert abs(d["cheo"][0] - math.hypot(2380, 2010)) < 1e-6 and abs(d["cheo"][180] - math.hypot(2580, 2010)) < 1e-6 and abs(d["cheo"][90] - math.hypot(2480, 2010)) < 1e-6 and d["thuoc"][90] > d["cheo"][90]
    z = cone.lech_tam(1000, 1500, 980, 1100, 2000, 10, (0.0, 0.0)); assert len({round(v, 6) for v in z["lech"].values()}) == 1 and len({round(v, 6) for v in z["cheo"].values()}) == 1
    g = core.Geo(); g.arcs = [("Part", 0, 0, 20, 0, 360, True, "a"), ("Part", 0, -2, 30, 0, 360, True, "b")]
    e, c = cone._lech_tam(g, 50, 1000, (0, -2)); assert e == (0, -100) and c == (0, 0)

def test_co_ao():
    """cổ áo: mép xa đo tới mặt trong vỏ, cao độ từ mặt trên landing bar, góc hai bên theo hướng nhìn của mặt cắt; thiếu dữ liệu thì không nhận"""
    import math
    from types import SimpleNamespace as N
    from sketchqc import coao, core
    a = {"nhanh": "TED9", "body_w": 2000.0, "b0": -1000.0, "b1": 1000.0, "reach": 4000.0, "offset": 0.0, "angle": 90, "axis": "-x"}
    r1, r2, r3 = (N(view_num=n, apps=q, r={"shell_in": 1985.9, "lb_out": 2150}) for n, q in (("1", []), ("2", [a]), ("3", [])))
    g = core.Geo(); g.segs = [("Part", 0, 0, 40, 0, 0, "x"), ("Part", 0, 0.2, 40, 0.2, 0, "x")]
    m = N(rings=[r1, r2, r3], OD_top=4000.0, nhanh=[("TED9", 2000.0, 2000.0, 1520.0)], items=[{"code": "TED9", "profile": "PD2000X10"}], ga={"geo": g, "cuts": []}, scale_ga=100, yb_ga=0.0, band_x=(0, 4000))
    core.CUTS_GOC[:] = [[("1", (0, 0), (10, 0), (0, -1)), ("3", (0, 50), (10, 50), (0, -1))]]
    k = coao.tim(m); assert (k["lb"], k["tim_mat_tren"], k["qua_than"], k["trai"], k["phai"], k["doi"]) == (20.0, 1500.0, 5986.0, 0, 180, 270) and abs(k["cheo"] - math.hypot(5986, 990)) < 1e-6
    core.CUTS_GOC[:] = [[(n, p, q, (0, 1)) for n, p, q, u in core.CUTS_GOC[0]]]; assert coao.tim(m)["trai"] == 180      # nhìn từ dưới lên thì đảo trái phải
    core.CUTS_GOC[:] = []; assert coao.tim(m) is None
    i = iter(range(19, 60)); coao.dat_ten(k, lambda: f"A{next(i)}"); D = coao.dong(k); assert len(D) == 13 and D[-1][:1] == ["A31"] and D[-1][2] == 6283.2

def _mat_cat_thu(goc0=90, guong=False):
    """mặt cắt Tekla giả: vỏ 3 tấm cung, khe 60°~120° có tấm khép; chữ 0° đặt tại goc0"""
    import ezdxf, math
    d = ezdxf.new(); ms = d.modelspace(); P = lambda r, a: (100 + r * math.cos(math.radians(a + 90)), 50 + r * math.sin(math.radians(a + 90)))
    def khoi(ten, ve): b = d.blocks.new(ten); ve(b); ms.add_blockref(ten, (0, 0))
    def tam(b, a, z):
        for r in (40, 39.7): b.add_arc((100, 50), r, a + 90 + goc0, z + 90 + goc0)
        for g in (a, z): b.add_line(P(39.7, g + goc0), P(40, g + goc0))
    for i, (a, z) in enumerate(((120, 240), (240, 360), (0, 60), (60.5, 119.5))): khoi(f"Part-1-{i} - 77", lambda b: tam(b, a, z))
    for i, (t, g) in enumerate((("00TED1", 180), ("00TED2", 300), ("00TED3", 30), ("00TED9", 90))):
        def ve(b):
            q = P(40, g + goc0); e = P(46, g + goc0); b.add_line(e, q); [b.add_line(q, (q[0] + x, q[1] + 1)) for x in (-.4, .4)]; b.add_text(t, height=1, dxfattribs={"insert": e})
        khoi(f"Mark-1-{i} - 77", ve)
    for a in (0, 90, 180, 270): khoi(f"Text-1-{a} - 77", lambda b: b.add_text(f"{a}°", height=1, dxfattribs={"insert": P(44, (-a if guong else a) + goc0)}))
    khoi("Unknown-1-t - 77", lambda b: [b.add_text(t, height=1, dxfattribs={"insert": (90 + 6 * i, -10)}) for i, t in enumerate(("SECTION:", "7", "-", "7"))]); khoi("Unknown-1-s - 77", lambda b: [b.add_text(t, height=1, dxfattribs={"insert": (90 + 6 * i, -13)}) for i, t in enumerate(("SCALE:", "1:50"))])
    return d

def test_goc_theo_ban_ve():
    """0° nằm bên trái trên bản vẽ → xoay cho lên đỉnh, cung và mark đi theo; hình gương thì báo, không lật; xoay không làm đổi số đo"""
    import math
    from sketchqc import core, huong
    d = _mat_cat_thu(90); V = core.group_views(d); vid = next(iter(V)); assert huong.doc_goc(d, V[vid], 50)[:2] == ("xoay", 1)
    it = [{"code": f"TED{i}"} for i in (1, 2, 3)]; f = lambda: sorted((round(a[3], 3), round((a[5] - a[4]) % 360, 2)) for a in core.walk_view(d, core.group_views(d)[vid], kinds=("Part",)).arcs); t = f()
    assert huong.dung_goc([d], it)[vid][1:] == ("xoay", 1); assert huong.doc_goc(d, core.group_views(d)[vid], 50)[0] == "dung" and f() == t
    a = max((a for a in core.walk_view(d, core.group_views(d)[vid], kinds=("Part",)).arcs if a[3] == 40), key=lambda a: a[1]); assert math.dist(a[1:3], (100, 50)) < 1e-6
    huong.dung_goc([d], it); assert huong.doc_goc(d, core.group_views(d)[vid], 50)[0] == "dung"      # gọi lại không xoay thêm
    g = _mat_cat_thu(0, True); V = core.group_views(g); assert huong.doc_goc(g, V[next(iter(V))], 50)[0] == "guong"

def test_vanh_ho():
    """tấm khép không có trong checklist → vành hở, dây cung đo giữa hai mép tấm vành; có trong checklist → vành kín"""
    from types import SimpleNamespace as N
    from sketchqc import core, huong
    d = _mat_cat_thu(0); vid = next(iter(core.group_views(d))); r = N(view_id=vid, view_num="7", parts=core.walk_view(d, core.group_views(d)[vid], kinds=("Part",)), r={"center": (5000.0, 2500.0), "shell_out": 2000.0})
    m = N(items=[{"code": f"TED{i}"} for i in (1, 2, 3)], rings=[r], scale_sec=50, sec_docs_=[d]); huong.vanh_ho(m); h = r.ho
    assert h["ma"] == "TED9" and abs(h["a0"] - 60) < 0.05 and abs(h["a1"] - 120) < 0.05 and any("-3 " in t for t in h["tops"]) and len([t for t in h["tops"] if t.startswith("Part")]) == 1
    m.items.append({"code": "TED9"}); huong.vanh_ho(m); assert r.ho is None

def test_sua_sketch():
    """xoá điểm thì số tự dồn ở hình, bảng, chữ, tờ in; A1~A18 không xoá được; đo thêm ra đúng số; hoàn tác trả về nguyên trạng; dựng lại thì áp lại đúng điểm"""
    import tempfile, shutil, os, sys
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import du_an_gia
    from sketchqc import sua
    assert sua.doi_chu("A19~A24 ON RAYS, A30", {"A20": "A19", "A24": "A20", "A30": "A21"}) == "A19~A20 ON RAYS, A21"
    assert sua.doi_chu("A31 CIRCUMFERENCE = 9", {}, {"A31"}) is None and sua.doi_chu("ID A1~A4", {"A20": "A19"}) == "ID A1~A4"
    d = tempfile.mkdtemp(); _, ra = du_an_gia.tao(d); K = "SECTION 1"; x0 = sua.xem(ra, K); S = lambda x: {q["ten"]: q["so"] for q in x["diem"]}
    try: sua.ap_dung(ra, K, ["A4"]); raise AssertionError("A4 xoá được")
    except ValueError: pass
    goc = {x: open(sua.goc(ra, K) + x, "rb").read() for x in (".json", ".scene.json", ".to.json")}; shutil.copytree(ra, d + "/goc")
    doi, _ = sua.ap_dung(ra, K, ["A20", "P1"]); x = sua.xem(ra, K); a, b = S(x0), S(x)
    assert doi == {"A21": "A20", "A22": "A21", "P2": "P1", "P3": "P2", "P4": "P3"} and len(b) == len(a) - 2 and (b["A19"], b["A20"], b["A21"]) == (a["A19"], a["A21"], a["A22"]) and b["A4"] == a["A4"]
    the = {n[-1] if n[0] not in "LT" else n[6] if n[0] == "L" else n[8] for n in x["net"]}; assert "A22" not in the and "A21" in the and "P4" not in the
    _, moi = sua.ap_dung(ra, K, them=[{"kieu": "thang", "p1": [0, 0], "p2": [300, 400]}, {"kieu": "ngang", "p1": [0, 0], "p2": [300, 400]}]); b = S(sua.xem(ra, K)); assert moi == ["A22", "A23"] and (b["A22"], b["A23"]) == (500, 300)
    sua.hoan_tac(ra, K); sua.hoan_tac(ra, K); assert all(open(sua.goc(ra, K) + x, "rb").read() == v for x, v in goc.items()) and not os.path.exists(sua._nho(ra, K))
    sua.ap_dung(ra, K, ["A20"], [{"kieu": "dung", "p1": [0, 0], "p2": [300, 400]}]); kq = S(sua.xem(ra, K))
    for x in sua.DUOI: shutil.copy2(d + "/goc/SKETCH_SECTION_1" + x, ra)      # như vừa dựng lại từ đầu
    sua.ap_lai(ra, K, lambda s: None); assert S(sua.xem(ra, K)) == kq
    shutil.rmtree(d)

def test_may_tinh_ngam():
    """giao thức với giao diện: trả lời đúng id, lỗi thành câu tiếng Việt, chữ không lẫn kênh"""
    import io, json
    from sketchqc import may
    ra = io.StringIO(); import sys; cu = sys.stdout
    try: may.chay(['{"id":1,"lenh":"chao"}\n', '{"id":2,"lenh":"nap"}\n', '{"id":3,"lenh":"xyz"}\n', 'hỏng\n'], ra)
    finally: sys.stdout = cu
    L = [json.loads(x) for x in ra.getvalue().splitlines()]; assert L[0]["id"] == 1 and L[0]["ok"] and [q["ok"] for q in L if "id" in q][1:] == [False] * 3 and "checklist" in L[1]["loi"]

def test_dung_tu_ban_ve_tekla_gia():
    """GA + mặt cắt + tờ chi tiết giả → dựng trọn hai section, mọi số phải đúng đáp số đặt trước; GA có hai ống cạnh nhau không được lấy nhầm"""
    import tempfile, shutil, os, sys, json
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import du_an_gia, tekla_gia as G
    from sketchqc import core
    import ezdxf
    d = tempfile.mkdtemp(); pkl, ra = du_an_gia.tao(d); p = core.load_pkl(pkl); im = lambda s: None; bv = lambda x: os.path.join(d, "ban_ve", x)
    ga = core.ga_cached(bv("GA_gia.dxf"), os.path.join(d, "nho"), log=im); docs = [ezdxf.readfile(bv(x)) for x in ("MAT_CAT_gia.dxf", "FLASH_BELL_gia.dxf")]
    for k, v in G.DAP.items():
        q = core.run_section(k, p, docs, lambda: ga, ra, log=im); S = {r[0]: r[2] for r in q["rows"]}; assert q["verified"] and (q["H"], q["OD_top"], q["ID_bot_lb"]) == (v["H"], v["OD"], v["ID"]), (k, q["evidence"])
        assert {S[f"A{i}"] for i in (1, 2, 3, 4)} == {v["ID"]} and {S[f"A{i}"] for i in (5, 6, 7, 8)} == {v["OD"]} and {S[f"A{i}"] for i in (11, 12, 13, 14)} == {v["H"]}
    B = G.BELL; R = {r[1]: r[2] for r in q["rows"] if r[0][0] == "A" and int(r[0][1:]) > 18}; co = lambda *t: next(v for k_, v in R.items() if all(x in k_ for x in t))
    for n, x, g in B["nz"]: assert co(f"Nozzle {n} ", f"góc bell {g}°") == x
    assert co("Cao tim") == B["cao"] and co("tim ống → mút") == B["mat"] + B["khe"] + B["L"] and co("→ mút chỏm") and co("mép phía 0°") == co("mép phía 180°") == B["mat"] and co("OD thân bell") == B["od"]
    q = core.run_section("SECTION 4", p, docs[:1], lambda: ga, ra, log=im); assert not q["verified"] and any("tờ chi tiết" in e["name"] and e["ok"] is False for e in q["evidence"])      # thiếu tờ chi tiết: không đoán nozzle
    shutil.rmtree(d)

def test_checklist_rieng_mot_section():
    """checklist chỉ có một section, không có cột section → tên lấy từ tên file; tên file không có số thì báo cách đặt lại"""
    import tempfile, os, openpyxl
    from sketchqc import core
    d = tempfile.mkdtemp(); w = openpyxl.Workbook(); s = w.active; s.title = "Sheet"; s.append(["Member No", "Type", "Section", "Length [mm]", "Weight [kg]"])
    for i in (1, 2): s.append([f"TED900{i}", "TED", "PL12X1500", 4000, 500])
    w.save(d + "/sec_7.xlsx"); w.save(d + "/danh muc.xlsx"); p = core.load_pkl(d + "/sec_7.xlsx"); assert list(p) == ["SECTION 7"] and len(p["SECTION 7"]) == 2
    try: core.load_pkl(d + "/danh muc.xlsx"); raise AssertionError("phải báo thiếu tên section")
    except ValueError as e: assert "tên file" in str(e)

def test_tam_khep_va_co_ao_2_nua():
    """tấm nằm trên mặt vỏ → tấm khép, đo dây cung hai mép; hai nửa vươn ra khỏi thân và khớp GA → cổ áo; GA không khớp → không nhận"""
    import math
    from types import SimpleNamespace as N
    from sketchqc import core, tam_rieng as T
    d = _mat_cat_thu(0); vid = next(iter(core.group_views(d))); r = N(view_id=vid, view_num="7", codes=["TED1"], parts=core.walk_view(d, core.group_views(d)[vid], kinds=("Part",)), r={"center": (5000.0, 2500.0), "shell_out": 2000.0}, apps=[])
    m = N(items=[{"code": "TED9", "profile": "PL12X1000"}], rings=[r], scale_sec=50, sec_docs_=[d], nhanh=[], OD_top=4000.0); core.BRANCH[:] = ["TED9~9"]
    assert T.tam_khep(m) == ["TED9~9"]; h = r.khep[0]; assert abs(h["a0"] - 60.5) < 0.05 and abs(h["a1"] - 119.5) < 0.05
    hop = lambda g, t, x0, y0, x1, y1: g.segs.extend([("Part", x0, y0, x1, y0, 0, t), ("Part", x1, y0, x1, y1, 0, t), ("Part", x1, y1, x0, y1, 0, t), ("Part", x0, y1, x0, y0, 0, t)])
    def dung(vuon_ga):
        p = core.Geo(); hop(p, "a", .2, 30, 20, 60); hop(p, "b", -20, 30, -.2, 60); g = core.Geo(); hop(g, "x", 30, 11, vuon_ga, 51)
        v = N(view_id="1", view_num="2", codes=["TED1"], parts=p, r={"center": (0.0, 0.0), "shell_out": 2000.0}, apps=[])
        return N(items=[{"code": f"TED{i}", "profile": "PL12X1000"} for i in (5, 6)], rings=[v], nhanh=[], OD_top=4000.0, H=5000.0, cx_ga=0.0, yb_ga=0.0, ga={"geo": g}, co_ao_2=None), v
    core.BRANCH[:] = ["TED5~6"]; m, v = dung(60); el = T.co_ao_2_nua(m, 50, 50)
    assert len(el) == 1 and (el[0]["height"], el[0]["body_w"], el[0]["reach"]) == (1550.0, 2000.0, 3000.0) and v.apps[0]["angle"] == 0 and m.co_ao_2["day"] == 12 and m.nhanh[0][2] == 2000.0
    m, v = dung(60); m.nhanh = [("TED7", 2000.0, 2000.0, 1550.0)]; assert T.co_ao_2_nua(m, 50, 50) == [] and v.apps == []      # có ống nhánh riêng thì nhường
    m, v = dung(61); assert T.co_ao_2_nua(m, 50, 50) == [] and m.co_ao_2 is None; core.BRANCH.clear()

def test_ky_hieu_cat_mot_dau():
    """ký hiệu cắt chỉ có một đầu: hướng nhìn theo cạnh có mũi tên"""
    import ezdxf
    from sketchqc import core
    d = ezdxf.new(); b = d.blocks.new("SectionMark-1 - 5")
    for q in (((10, 5), (10, 10)), ((10, 5), (5, 5)), ((6.5, 5.7), (6.5, 4.3)), ((6.5, 4.3), (5, 5)), ((5, 5), (6.5, 5.7))): b.add_line(*q)
    b.add_text("14", height=3, dxfattribs={"insert": (3, 6)}); d.modelspace().add_blockref("SectionMark-1 - 5", (0, 0))
    assert core.cut_marks(d, list(d.modelspace())) == [("14", (10.0, 5.0), (10.0, 10.0), (-1.0, 0.0))]

if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"): f(); print("DAT", k)
