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

def test_cheo_section30():
    # Section 30 VIOLA: ID landing bar 7248.62, OD 7300.15, H 3950 → chéo 8277.6 (đã đối chiếu sketch tay 27/12/2026)
    d = math.hypot(7248.62 / 2 + 7300.15 / 2, 3950)
    assert abs(d - 8277.6) < 0.6

def test_parse_sections():
    assert parse_sections("30, 29 31-33") == ["SECTION 30", "SECTION 29", "SECTION 31", "SECTION 32", "SECTION 33"]
    assert parse_sections("section 5") == ["SECTION 5"]

def test_nozzle_tu_dim():
    # số liệu hộp bao lấy từ mặt cắt 61 Section 29 VIOLA (mm, so với tim): thân ống, mặt bích, cụm ngoài, PCL, tai 45° (không phải nozzle)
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

if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"): f(); print("DAT", k)
