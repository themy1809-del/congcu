# -*- coding: utf-8 -*-
"""QUY TẮC SOI BẢN VẼ – phần app đọc được và QC sửa được, không nằm chìm trong code.
Mặc định ở DEFAULT; mỗi dự án có file <thư mục kết quả>/quy_tac.json ghi đè/bổ sung. QC sửa bằng Notepad hoặc bằng nút trong app."""
import os, re, json

DEFAULT = {
    "_huong_dan": "Sửa file này rồi dựng lại section. 'vai_tro_ma': chữ đầu mã → vai trò (than = tấm thân ống, riser, dai, manhole, bo = không đưa vào sketch). "
                  "'ma_rieng': quy định riêng cho từng mã hoặc dãy mã, vd \"TED1009-1010\": \"nhanh\" (tấm nhánh, không phải vành) | \"vanh\" | \"bo\".",
    "vai_tro_ma": {"TED": "than", "RSD": "riser", "SLR": "dai", "MHO": "manhole", "TJS": "bo"},
    "ma_rieng": {},
    "mau_tong_quat": True,
    "nhanh_lech_truc_mm": 1500,          # mũi tên nhãn lệch trục thân ống quá mức này → tấm nhánh
    "con_ghi_chu": r"\(\s*(\d+(?:\.\d+)?)\s*[xX×]\s*(\d+(?:\.\d+)?)\s*\)\s*[xX×]\s*(\d+(?:\.\d+)?)",   # ghi chú Tekla 'Ø(3425x2126)x12' = đoạn côn
    "cao_so_voi_pkl_mm": [-35, 100],      # chiều cao đo trên GA được lệch tổng cao tấm PKL trong khoảng này
}

TRINH_TU = [  # trình tự soi 1 section – app ghi lại từng bước vào 'Các bước suy luận'
    "1. Đọc checklist: mã của section, tách theo vai trò (thân / riser / đai / manhole)",
    "2. GA: tìm nhãn từng mã, đi theo MŨI TÊN DẪN tới đúng tấm; mũi tên chỉ ra ngoài thân = tấm nhánh",
    "3. Tờ mặt cắt: chọn mặt cắt có mark trùng mã của từng vành; vành có landing bar = BOTTOM, vành cuối = TOP",
    "4. Đọc ghi chú Tekla trên mặt cắt: 1 đường kính = ống thẳng, Ø(AxB) = đoạn côn → chọn mẫu đo",
    "5. Đo theo mẫu: A1–A4, A5–A8, chu vi, cao, chéo, nozzle/gối từ A19",
    "6. Kiểm chứng từng số với nguồn thứ hai; lệch → CẦN SOÁT",
    "7. Không khớp quy tắc nào → DỪNG và nói rõ thiếu gì",
]

def path_for(out_dir): return os.path.join(out_dir, "quy_tac.json")

def load(out_dir=None) -> dict:
    r = json.loads(json.dumps(DEFAULT))
    p = path_for(out_dir) if out_dir else None
    if p and os.path.exists(p):
        try:
            u = json.load(open(p, encoding="utf-8"))
            for k, v in u.items():
                if isinstance(v, dict) and isinstance(r.get(k), dict): r[k].update(v)
                else: r[k] = v
        except Exception as ex:
            r["_loi"] = f"file quy_tac.json sai định dạng ({ex}) – đang dùng quy tắc mặc định"
    return r

def save(out_dir, rules: dict) -> str:
    os.makedirs(out_dir, exist_ok=True); p = path_for(out_dir)
    json.dump({k: v for k, v in rules.items() if k != "_loi"}, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=2); return p

def ensure_file(out_dir) -> str:
    p = path_for(out_dir)
    if not os.path.exists(p): save(out_dir, load(None))
    return p

def _num(code): 
    d = re.sub(r"\D", "", re.sub(r"^\d+", "", str(code)))
    return int(d) if d else None
def _pre(code): 
    m = re.search(r"[A-Za-z]+", str(code)); return m.group(0).upper() if m else ""

def special(rules: dict, code) -> str:
    """vai trò riêng của 1 mã theo 'ma_rieng' ('' nếu không có). Khoá dạng 'TED1009' hoặc 'TED1009-1010' / 'TED1009~1010'."""
    pre, n = _pre(code), _num(code)
    for key, role in (rules.get("ma_rieng") or {}).items():
        m = re.match(r"\s*([A-Za-z]+)\s*(\d+)\s*(?:[-~]\s*(?:[A-Za-z]+)?\s*(\d+))?\s*$", str(key))
        if not m or m.group(1).upper() != pre or n is None: continue
        a = int(m.group(2)); b = int(m.group(3)) if m.group(3) else a
        if a <= n <= b: return str(role).lower()
    return ""

def role(rules: dict, code) -> str:
    s = special(rules, code)
    if s: return {"nhánh": "nhanh", "bỏ": "bo", "vành": "vanh"}.get(s, s)
    return (rules.get("vai_tro_ma") or {}).get(_pre(code), "khac")

def add_prefix(out_dir, pre: str, role_: str) -> dict:
    """nhớ vai trò cho cả nhóm mã theo chữ đầu, vd RPD = bo"""
    r = load(out_dir); r.setdefault("vai_tro_ma", {})[_pre(pre)] = role_; save(out_dir, r); return r

def add_special(out_dir, key: str, role_: str) -> dict:
    r = load(out_dir); r.setdefault("ma_rieng", {})[key.strip().upper().replace(" ", "")] = role_; save(out_dir, r); return r


# ----------------------------------------------------------------------------- SỔ QUY TẮC ĐÃ HỌC
# (nhóm, quy tắc, trạng thái) – 'khoa': app tự làm và tự kiểm, sai thì không xuất hoặc gắn CẦN SOÁT; 'lam': app tự làm; 'chua': app CHƯA làm được, còn dựng tay
SO_QUY_TAC = [
    ("Nhãn đo", "A1–A4 ID trong landing bar đáy; A5–A8 OD đỉnh; A9, A10 chu vi; A11–A14 cao tổng 0/90/180/270°; A15–A18 chéo; phụ kiện từ A19", "khoa"),
    ("Nhãn đo", "0° ở đỉnh hình, ngược chiều kim đồng hồ; ô nhãn 2 cột chỉ ở hình chiếu đứng; số không quay ngược", "khoa"),
    ("Hình", "Tối thiểu 2 mặt cắt ghi rõ BOTTOM và TOP; TOP bỏ landing bar; nozzle/gối tách mặt cắt riêng; PLUMB và LEVEL là 2 vòng riêng", "khoa"),
    ("Hình", "Hình chiếu đứng còn đủ landing bar; không dim trùng; không dim tấm ốp ôm vỏ; nhãn không đè nhau, không đè ô mã tấm", "khoa"),
    ("Số đo", "ID landing bar đo đường kính qua tâm ống theo cặp hướng đối diện, không lấy 2 lần bán kính cung Tekla", "khoa"),
    ("Số đo", "Landing bar là vòng vắt qua vỏ; vòng nhỏ nhất có vòng ngoài đi kèm là mép landing bar, không phải mép vỏ; nhiều vòng giống nhau thì CẦN SOÁT", "khoa"),
    ("Số đo", "Số có ghi trên bản vẽ phải hiện đúng như bản vẽ (không để làm tròn lệch 1 mm)", "khoa"),
    ("Số đo", "Số trên sketch là số nguyên, làm tròn một lần từ giá trị gốc; chu vi tính theo OD ghi trên bản vẽ", "lam"),
    ("Số đo", "Mỗi số chính có 2 nguồn; lệch thì gắn CẦN SOÁT; thiếu nguồn thì dừng và nói rõ", "khoa"),
    ("CAD", "Hình 1:1, 1 đơn vị = 1 mm; kiểu dim SKETCH-QC là kiểu hiện hành để đo thêm ra đúng cỡ chữ, đúng số", "khoa"),
    ("CAD", "Mỗi hình một tờ A3 có khung tên, tỷ lệ in chẵn, in màu đen; có sẵn trong Layout của DXF và trong PDF; tờ in không cắt mất mã tấm", "khoa"),
    ("Trình bày", "Nét dim, nét dẫn, đường tim luôn mảnh hơn nét cấu kiện, cả trong CAD và khi in", "khoa"),
    ("Trình bày", "Vết cắt trên hình chiếu đứng: nét ngắn, mũi tên nhỏ, tên mặt cắt; không bong bóng, không số tờ; vị trí lấy từ ký hiệu cắt trên GA", "lam"),
    ("Trình bày", "Dưới mỗi hình cắt ghi rõ tên MẶT CẮT xx-xx; hình chiếu đứng có đường tim", "khoa"),
    ("Trình bày", "Góc đi theo cấu kiện: hình xoay thì nhãn góc xoay theo, một nozzle chỉ có một góc trên mọi tờ", "lam"),
    ("Trình bày", "Chữ trên sketch (DXF, PDF) bằng tiếng Anh; chu vi ghi kèm OD: CIRCUMFERENCE (BOTTOM OD …) = …", "khoa"),
    ("CAD", "Xoá nhãn đo trong AutoCAD thì số tự dồn (A từ A19, P, L từ 1; A1–A18 cố định), ô vuông mất theo; app tự cài lệnh khi mở", "lam"),
    ("Số đo", "Nozzle nhỏ: đọc nhãn N… trên mặt cắt, theo mũi tên tìm đúng nozzle; ghi góc, OD, cao độ và cung trên mặt ngoài vỏ nối tiếp từ đường góc gần nhất; nhãn nào không tìm ra thì cảnh báo", "khoa"),
    ("Số đo", "Cao độ nozzle nhỏ chỉ ghi khi số cái ở mỗi cao độ trên GA khớp số nozzle của từng mặt cắt; không khớp thì để trống cho QC đo", "khoa"),
    ("Số đo", "Mặt cổ manhole = dim tổng trừ dim đoạn ghi trên bản vẽ (vd 4130 − 250), khớp hình trong 1 mm", "khoa"),
    ("Hình", "Hình trải phẳng cho nhóm nozzle nhỏ sát nhau, nhìn từ ngoài vào; cùng nhãn A với mặt cắt; chỉ vẽ khi biết đủ cao độ và hướng nhìn", "khoa"),
    ("Số đo", "Mỗi section kèm phiếu kiểm soát kích thước (PDF, Excel): số lấy đúng số trên sketch, dung sai ISO 13920 đề xuất hoặc theo DUNG_SAI_DU_AN.xlsx, điểm cần kỹ thuật chốt", "khoa"),
    ("Hình", "Không vẽ đĩa manhole/rupture disc (nhãn RPD) và ống lắp sau bình (nhãn mã không thuộc section); giữ cổ, mặt bích hàn liền vỏ để đo", "khoa"),
    ("Loại cấu kiện", "Ống thẳng, có hoặc không có nozzle/gối; côn đồng tâm; vành riser 1–3 đoạn; ống đầu cắt xiên 45°; co vuông lắp nằm ngang; co riser có hộp cánh hướng dòng", "lam"),
    ("Suy luận", "Không công thức nào khớp thì chọn mặt cắt theo mã, lấy dim có sẵn trên bản vẽ thành điểm đo A19…, luôn CẦN SOÁT", "khoa"),
    ("Suy luận", "Sửa sketch bằng lời: AI chỉ ra lệnh chọn mặt cắt, chi tiết, dim; số do app đo; lệnh lạ hoặc lệnh kèm số bị chặn", "khoa"),
    ("Loại cấu kiện", "Côn lệch tâm: ID landing bar đo từ tâm đầu nhỏ; 2 hình chiếu đứng; lệch ngang đo tại 4 vạch của landing bar; độ lệch tâm phải khớp kích thước ghi trên bản vẽ", "khoa"),
    ("Loại cấu kiện", "Cổ áo (thân có 1 nhánh lớn): 2 hình chiếu đứng, 13 điểm đo miệng nhánh; mép xa đo tới mặt trong vỏ, cao độ đo từ mặt trên landing bar; thiếu dữ liệu thì đo như nozzle thường", "khoa"),
    ("Loại cấu kiện", "Ống có bình ngang (flash bell): cao tim trên hình đứng, hình qua bell đo tim ống đến 2 mép vành tăng cứng và OD, hình dọc bell đo mọi nozzle từ mặt vành kèm góc BELL; chưa nạp tờ chi tiết thì báo CẦN SOÁT, không đoán", "khoa"),
    ("Loại cấu kiện", "Flash bell: cung trên vỏ bell từ đỉnh/đáy tới tim nozzle, độ nhô và OD từng nozzle", "chua"),
    ("Góc", "Góc nozzle trên bình chỉ nhận khi tim nozzle trùng trục qua tâm bình (lệch tối đa 2 mm) hoặc hai chi tiết cùng cho một góc; không thì báo chưa đọc được", "khoa"),
    ("GA", "GA có hai ống cùng OD đứng cạnh nhau: lấy ống mà nhãn chỉ vào", "khoa"),
    ("GA", "Hình chiếu đứng giữ cả cung và vòng tròn nguyên của GA, không chỉ nét thẳng", "lam"),
    ("Loại cấu kiện", "Cổ áo cuốn từ 2 nửa: OD miệng và độ vươn phải khớp giữa mặt cắt và GA; ống nối tiếp ở miệng thuộc section khác, không đo", "khoa"),
    ("Loại cấu kiện", "Tấm khép nằm trên mặt vỏ: đo dây cung giữa hai mép đứng, không gọi nhầm là nhánh", "lam"),
    ("CAD", "Xoá, đo thêm, hoàn tác điểm đo ngay trong app 2; dựng lại section thì áp lại đúng các sửa đổi của QC", "khoa"),
    ("Loại cấu kiện", "Vành hở có tấm khép, ống nghiêng 45° trên GA: tấm khép của section khác không vẽ như đã lắp; đo dây cung giữa hai mép tấm vành; ghi điểm nào đo sau khi khép", "khoa"),
    ("Góc", "Đọc chữ 0°/90°/180°/270° trên từng mặt cắt; 0° không ở trên thì xoay cả hình, góc đi theo cấu kiện; hình gương thì không tự lật, báo CẦN SOÁT", "khoa"),
    ("Hình", "Cổ áo: hình nhìn vào miệng nhánh chép nét Tekla từ tờ GA đã nạp, chỉ nhận khi khớp vòng nhánh, hai mép vỏ và mọi cao độ vành", "khoa"),
    ("Bảng kèm", "Bảng check vật tư nozzle (OD, ID, T theo mm và inch) từ checklist và nozzle schedule; OD lệch hình vẽ thì báo", "lam"),
]
