"""Chữ trên sketch giao ra bằng tiếng Anh (người dùng chốt 31/12). Giao diện app và phiếu trong app vẫn tiếng Việt.
Dịch theo cụm, cụm dài trước; còn sót chữ có dấu thì con_viet() báo."""
import re
CUM = [
 (r"Flash bell (\S+) đo theo một mẫu đã chốt; QC duyệt lần đầu cho loại này", r"Flash bell \1 measured with one approved template; QC to approve first use"),
 (r"(Flash bell \S+): tim ống → mặt vành", r"\1: duct CL → ring face"), (r"(Flash bell \S+): cao tim", r"\1: CL height"), (r"(Flash bell \S+): tim ống → mút", r"\1: duct CL → tip"), (r"(Flash bell \S+): mặt vành → mút", r"\1: ring face → tip"), (r"(Flash bell \S+): tờ chi tiết chưa nạp", r"\1: detail sheet not loaded"),
 (r"(Nozzle \S+) trên bell", r"\1 on bell"), (r"Nozzle trên bell chưa đọc được", "Nozzles on bell not readable"), (r"tất cả", "all"),
 (r"Nozzle có nhãn trên mặt cắt nhưng app chưa tìm ra hình: (.*?) — QC đo bổ sung", r"Nozzles labelled on section but not located by app: \1 — QC to measure"),
 (r"Nozzle chưa đọc được cao độ trên GA: (.*?) — QC đo cao bổ sung", r"Nozzle elevations not readable on GA: \1 — QC to measure height"),
 (r"Checklist không có chiều cao tấm → chiều dài section lấy theo đường vòng trên GA, QC đối chiếu", "Checklist has no plate heights → section length taken from GA ring lines, QC to verify"),
 (r"Bề rộng vỏ trong GA (\S+) ≠ OD mặt cắt (\S+)", r"Shell width in GA \1 ≠ section OD \2"),
 (r"(\d+) cụm nozzle/gối ở hướng 0°/180° không thấy cao độ trên hình chiếu GA — QC đo cao bổ sung", r"\1 nozzle/support groups at 0°/180° have no elevation on the GA view — QC to measure height"),
 (r"2 ĐOẠN CÔN NỐI TIẾP \(mẫu CHƯA được duyệt\)", "2 CONES IN SERIES (template NOT approved yet)"),
 (r"ống xoay nằm ngang", "duct rotated horizontal"),
 (r"CHI TIẾT", "DETAIL"),
 (r"CẦN SOÁT \(kiểm chứng chéo lệch\)", "CHECK REQUIRED (cross-check mismatch)"), (r"CẦN SOÁT – kiểm chứng chéo lệch:", "CHECK REQUIRED – cross-check mismatch:"),
 (r"CẦN SOÁT – section có NHÁNH riser: tấm (.*?) thuộc nhánh, CHƯA được đo trong sketch này \(sketch mới đo thân ống (.*?)\)", r"CHECK REQUIRED – section has a RISER BRANCH: plates \1 belong to the branch, NOT measured in this sketch (only main duct \2 is measured)"),
 (r"CẦN SOÁT", "CHECK REQUIRED"), (r"Công thức chiều cao \(tấm \+ landing bar\)", "Height formula (plates + landing bar)"), (r"Chiều dài/cao section", "Section length/height"),
 (r"ID landing bar: cung không cùng bán kính", "Landing bar ID: arcs have different radii"), (r"Nhánh riser", "Riser branch"), (r"chưa có", "missing"), (r"không có", "none"),
 (r"Khối lượng tấm vỏ \(kg\)", "Shell plate weight (kg)"), (r"Tấm vỏ missing trong sketch", "Shell plates not in sketch"),
 (r"Có chi tiết ngoài vỏ \(nozzle/gối/khác\): (.*?) → đo bổ sung từ (A\d+) trên mặt cắt tách riêng \(tự dim phần nhô ra khỏi vỏ; chi tiết khác QC kiểm tra thêm\)", r"Parts outside the shell (nozzle/support/other): \1 → measured from \2 on a separate section (projection from shell dimensioned automatically; QC to check other parts)"),
 (r"GA vẽ ống nghiêng, hình chiếu đứng đã xoay (\S+°) \(trục ống thành phương đứng\); BOTTOM = đầu có landing bar", r"GA shows an inclined duct, elevation rotated \1 (duct axis vertical); BOTTOM = end with landing bar"),
 (r"GA vẽ ống nằm ngang: hình chiếu đứng trong sketch đã xoay (\S+°) \(trục ống thành phương đứng\); BOTTOM = đầu có landing bar", r"GA shows a horizontal duct: elevation rotated \1 (duct axis vertical); BOTTOM = end with landing bar"),
 (r"GA: bề rộng tấm vỏ (\S+) ≠ OD (\S+) — tim hình chiếu lấy theo cặp đường biên, QC kiểm tra cao độ nozzle", r"GA: shell plate width \1 ≠ OD \2 — centerline taken from the outer edges, QC to verify nozzle elevations"),
 (r"Không xác định được hướng nhìn hình chiếu GA so với mặt cắt — góc của nozzle trên hình chiếu đứng để trống", "GA view direction relative to the section could not be determined — nozzle angle on the elevation left blank"),
 (r"PKL: tổng cao tấm (.*?) mm, GA đo H tổng = (\S+) mm \(tính từ đáy landing bar\) — QC xác nhận", r"PKL: total plate height \1 mm, GA total H = \2 mm (from underside of landing bar) — QC to confirm"),
 (r"Vành giữa có nozzle/gối \(mặt cắt (.*?)\) missing hình mặt cắt trong sketch — QC bổ sung", r"Middle ring has nozzle/support (section \1) with no section view in this sketch — QC to add"),
 (r"QC VẼ THÊM ĐIỂM ĐO: DIM \(style SKETCH-QC đã hiện hành, 1 đơn vị = 1 mm, không đổi DIMSCALE/DIMLFAC\) → chèn block NHAN_QC \(1 ô\) hoặc NHAN_QC_GOC \(tên \| góc\) bằng lệnh INSERT, tỷ lệ 1, đặt sát số dim; đánh số tiếp (A\d+), (A\d+)… Không scale hình\.",
  r"TO ADD MEASURING POINTS: DIM (style SKETCH-QC is current, 1 unit = 1 mm, do not change DIMSCALE/DIMLFAC) → INSERT block NHAN_QC (1 cell) or NHAN_QC_GOC (name | angle) at scale 1 next to the value; continue numbering \1, \2… Do not scale the drawing."),
 (r", đo cách đáy côn (\S+) mm \(OD tại đó = (.*?)\)", r", measured \1 mm above cone bottom (OD there = \2)"),
 (r"HÌNH CHIẾU BẰNG \(nhìn từ trên, co nằm ngang trên gối\)", "PLAN VIEW (from above, elbow lying on supports)"), (r"HÌNH CHIẾU BẰNG", "PLAN VIEW"),
 (r"HÌNH CHIẾU ĐỨNG \(cao theo GA, đường kính theo mặt cắt (.*?)\)", r"ELEVATION (height from GA, diameter from section \1)"), (r"HÌNH CHIẾU ĐỨNG \(nét GA, ống xoay nằm ngang\)", "ELEVATION (GA linework, duct rotated horizontal)"), (r"HÌNH CHIẾU ĐỨNG", "ELEVATION"),
 (r"TEKLA GỐC \(THAM CHIẾU, KHÔNG ĐO\)", "TEKLA ORIGINAL (REFERENCE ONLY)"), (r"MẶT CẮT NOZZLE/GỐI VÀNH", "NOZZLE/SUPPORT SECTION, RING"), (r"MẶT CẮT NOZZLE/GỐI", "NOZZLE/SUPPORT SECTION"), (r"\(đo từ tim\)", "(measured from center)"),
 (r"MẶT CẮT GỐI \(mặt cắt (.*?), nhìn vuông góc mặt cắt xiên\)", r"SUPPORT SECTION (section \1, view normal to miter plane)"), (r"MẶT CẮT GỐI", "SUPPORT SECTION"), (r"MẶT CẮT GỐC", "ORIGINAL SECTION"),
 (r"Vành hở", "Open ring"), (r"OD đầu lớn: kích thước và ghi chú trên bản vẽ khác nhau", "Large end OD: dimension and note on drawing differ"), (r"OD đầu nhỏ: kích thước và ghi chú trên bản vẽ khác nhau", "Small end OD: dimension and note on drawing differ"), (r"Góc trên mặt cắt", "Angles on section"), (r"góc chạy cùng chiều kim đồng hồ", "angles run clockwise"), (r"Hình B \(nhìn vào miệng nhánh\) đang dựng từ số đo, chưa có đường viền tấm cổ áo – nạp thêm tờ GA có hình nhìn thẳng vào miệng nhánh để app chép nét Tekla", "Elevation B is built from measured values without the collar outline: load the GA sheet that shows the branch mouth"),
 (r"MẶT CẮT BOTTOM", "BOTTOM SECTION"), (r"MẶT CẮT TOP", "TOP SECTION"), (r"MẶT CẮT", "SECTION"), (r"mặt cắt", "section"), (r"Mặt cắt", "Section"),
 (r"đầu nhỏ", "small end"), (r"đầu lớn, chỉ vỏ", "large end, shell only"), (r"đầu ống", "duct end"), (r"miệng ống ngang", "horizontal duct end"), (r"\(ống ngang\)", "(horizontal duct)"), (r"MIỆNG", "END"),
 (r"ĐO ID LANDING BAR", "LANDING BAR ID"), (r"ĐO ID", "ID"), (r"ĐO OD", "OD"),
 (r"ĐOẠN CÔN ĐỒNG TÂM", "CONCENTRIC CONE"), (r"ĐOẠN CÔN LỆCH TÂM", "ECCENTRIC CONE"), (r"ỐNG Ø(\S+) ĐẦU CẮT XIÊN", r"PIPE Ø\1 MITERED END"), (r"số đo theo GA đang nạp", "values from the loaded GA"),
 (r"dày (\d)", r"thk \1"), (r"ID landing bar đáy", "bottom landing bar ID"), (r"ID vỏ", "shell ID"), (r"OD vỏ", "shell OD"), (r"OD đỉnh", "top OD"), (r"chu vi", "circumference"), (r"cao tổng", "total height"), (r"cao vỏ", "shell height"),
 (r"lệch ngang mép đỉnh – mép landing bar", "horizontal offset top edge – landing bar edge"), (r"cao (\S+) tại", r"height \1 at"), (r" tại ", " at "), (r"chéo", "diagonal"),
 (r"0° = đỉnh khi co nằm trên gối", "0° = top when elbow rests on supports"), (r"0° (?:= đỉnh hình|ở đỉnh hình), ngược chiều kim đồng hồ", "0° at top of view, counter-clockwise"),
 (r"cao mép dưới/trên SLR", "height of SLR bottom/top edge"), (r"OD ngoài SLR", "SLR outer OD"), (r"TJS bỏ", "TJS excluded"), (r"TỈ LỆ", "SCALE"), (r"TỶ LỆ IN A3", "SCALE (A3)"), (r", độ thẳng đứng trên H", ", verticality over H"), (r" trên H = ", " over H = "), (r", đỉnh côn", ", cone top"), (r", đỉnh tấm vành", ", top of ring plate"),
 (r"SKETCH ĐO NGHIỆM THU QC", "QC INSPECTION SKETCH"), (r"DỰ ÁN", "PROJECT"), (r"CẤU KIỆN", "MEMBER"), (r"BẢN VẼ GỐC", "REFERENCE DWG"), (r"QUY ƯỚC", "CONVENTION"), (r"NGƯỜI ĐO", "MEASURED BY"), (r"QC KIỂM", "QC CHECKED"), (r"NGÀY", "DATE"), (r"TỜ", "SHEET"),
 (r"cắt từ", "cut from"), (r"\bbỏ\b", "excluding"), (r"\bVỎ\b", "SHELL"), (r"\bvỏ\b", "shell"), (r"\bcao\b", "height"), (r"\bCÔN\b", "CONE"), (r"\bcôn\b", "cone"), (r"\bCAO\b", "HEIGHT"), (r"\bvà\b", "and"), (r" và GA", " and GA"), (r"\bGỐI\b", "SUPPORT"), (r"\bgối\b", "support"), (r"\bđáy\b", "bottom"), (r"\bđỉnh\b", "top"),
]
_C = [(re.compile(a), b) for a, b in CUM]
DAU = re.compile(r"[àáảãạăằắẳẵặâầấẩẫậđèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵ]", re.I)
def con_viet(s): return bool(DAU.search(s))
def en(s):
    if not s or not con_viet(s): return s
    for a, b in _C: s = a.sub(b, s)
    return s
def dich(doc):
    """dịch mọi chữ do app vẽ (không đụng block Tekla); trả về danh sách câu còn sót tiếng Việt"""
    sot = []
    for L in [doc.modelspace()] + [l for l in doc.layouts if l.name != "Model"]:
        for e in L.query("TEXT MTEXT"):
            t = e.dxf.text if e.dxftype() == "TEXT" else e.text
            if not con_viet(t): continue
            u = en(t)
            if e.dxftype() == "TEXT": e.dxf.text = u
            else: e.text = u
            if con_viet(u): sot.append(u)
    for ten in ("NHAN_QC", "NHAN_QC_GOC"):
        if ten in doc.blocks:
            for a in doc.blocks.get(ten).query("ATTDEF"): a.dxf.prompt = {"TEN": "Point name (A19, A20...)", "GOC": "Angle (0, 90...)"}.get(a.dxf.tag, a.dxf.prompt)
    return sot
