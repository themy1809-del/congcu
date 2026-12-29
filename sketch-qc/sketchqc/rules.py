# -*- coding: utf-8 -*-
"""QUY TẮC SOI BẢN VẼ – phần app đọc được và QC sửa được, không nằm chìm trong code.
Mặc định ở DEFAULT; mỗi dự án có file <thư mục kết quả>/quy_tac.json ghi đè/bổ sung. QC sửa bằng Notepad hoặc bằng nút trong app."""
import os, re, json

DEFAULT = {
    "_huong_dan": "Sửa file này rồi dựng lại section. 'vai_tro_ma': chữ đầu mã → vai trò (than = tấm thân ống, riser, dai, manhole, bo = không đưa vào sketch). "
                  "'ma_rieng': quy định riêng cho từng mã hoặc dãy mã, vd \"TED1009-1010\": \"nhanh\" (tấm nhánh, không phải vành) | \"vanh\" | \"bo\".",
    "vai_tro_ma": {"TED": "than", "RSD": "riser", "SLR": "dai", "MHO": "manhole", "TJS": "bo"},
    "ma_rieng": {},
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

def add_special(out_dir, key: str, role_: str) -> dict:
    r = load(out_dir); r.setdefault("ma_rieng", {})[key.strip().upper().replace(" ", "")] = role_; save(out_dir, r); return r
