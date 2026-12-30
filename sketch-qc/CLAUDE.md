# Sketch QC – hướng dẫn cho Claude Code

Trả lời người dùng bằng **tiếng Việt**. Đọc `README.md` và `GLOSSARY.md` trước khi sửa code.

**Kho này CÔNG KHAI.** Không ghi tên dự án, tên khách hàng, mã cấu kiện thật hay số đo thật vào code, ghi chú, bài kiểm hay lời commit. Ghi chú theo dự án và số mẫu nằm ở file riêng trên máy người dùng: `Downloads\SKETCH_QC_APP\_mau\GHI_CHU_DU_AN.md` và `so_mau.json`. Đọc hai file đó trước khi sửa mẫu đo.

## Cấu trúc
- `sketchqc/core.py` – đọc checklist, phân tích GA/mặt cắt, mẫu ống thẳng, vẽ và xuất DXF/PDF/JSON; cửa vào là `run_section`
- `sketchqc/cone.py` – mẫu đoạn côn; `sketchqc/miter.py` – ống đầu cắt xiên 45° và co vuông vỏ ghép tấm (lắp nằm ngang trên gối); `sketchqc/side.py` – hình chiếu đứng thứ hai nhìn cạnh để đo cao độ; `sketchqc/ring.py` – mẫu vành riser
- `sketchqc/rules.py` – quy tắc soi sửa được theo dự án; `sketchqc/qa.py` – chạy cả dự án, báo cáo, bộ đề
- `sketchqc/app.py` – giao diện Windows (tkinter); `sketchqc/ai.py` – trợ lý AI tuỳ chọn, chỉ gửi chữ khi người dùng đồng ý
- `.github/workflows/build-sketchqc.yml` – đóng gói `SketchQC.exe` mỗi lần đẩy `main`

## Quy tắc đo (người dùng đã chốt, không tự đổi)
- A1–A4 ID trong landing bar đáy (0/45/90/135°); A5–A8 OD đỉnh; A9/A10 chu vi đáy/đỉnh; A11–A14 cao tổng tại 0/90/180/270°; A15–A18 chéo từ góc trong landing bar đáy lên góc ngoài đỉnh đối diện; phụ kiện từ A19.
- 0° = đỉnh hình, ngược chiều kim đồng hồ. Ô nhãn 2 cột chỉ ở hình chiếu đứng.
- Tối thiểu 2 mặt cắt ghi rõ BOTTOM và TOP; TOP bỏ landing bar; nozzle/gối tách mặt cắt riêng; PLUMB và LEVEL là 2 vòng riêng.
- Ống thẳng và côn đồng tâm: 1 hình chiếu đứng. Cổ áo và côn lệch tâm: 2 hình chiếu đứng.
- ID landing bar: đường kính qua tâm ống theo cặp hướng đối diện. Landing bar là vòng vắt qua vỏ (`core.analyze_ring_view`).
- Số có ghi trên bản vẽ phải hiện đúng như bản vẽ (`Sketch.shown`); mọi số trên sketch là số nguyên, làm tròn một lần từ giá trị gốc (không làm tròn hai lần).
- Kiểu dim hiện hành luôn là `SKETCH-QC`, hệ số đo 1; không để kiểu dim mặc định của ezdxf trong file.
- Mỗi hình một tờ A3 có khung tên (`sketchqc/khung.py`): Layout trong DXF và trang PDF dựng từ cùng danh sách tờ.
- Sổ quy tắc cho QC xem trong app: `rules.SO_QUY_TAC`. Thêm quy tắc hoặc làm được loại mới thì sửa trạng thái ở đó, không ghi 'khoa' khi chưa có mục trong `self_check` hoặc kiểm chứng.
- Chiều cao lấy theo GA. Sketch 1:1. PDF mỗi hình 1 trang, màu đen.

## Cách làm bắt buộc
1. **Bài kiểm trước, code sau.** Loại mới hoặc lỗi mới: thêm số trong sketch mẫu của người dùng vào `so_mau.json`, chạy `tests/test_so_mau.py` cho báo TRƯỢT, rồi mới sửa. Số kỳ vọng phải từ nguồn độc lập, không lấy số app tự sinh.
2. **Lỗi khó:** có một lệnh tái hiện đúng lỗi rồi mới đoán nguyên nhân; sửa ở gốc, rồi rà xem nhóm khác có dính cùng nguyên nhân không.
3. **Hỏi cách đo một lượt:** gom mọi câu của một loại, mỗi câu kèm đề xuất để người dùng chỉ cần trả lời "đúng". Tự tra được thì không hỏi.
4. **Trước khi phát hành:** `python tests/test_rules.py`, `tests/test_so_mau.py`, chạy `--section all` cho mọi dự án và so từng số với bản đang phát hành.
5. Lệch từ 1 mm mà không có nguồn thứ hai phân xử thì dừng và nói rõ; suy luận thì gắn CẦN SOÁT.
6. Người dùng nhận xét lỗi mới: thêm một mục vào `core.self_check`, không chỉ sửa code.
7. Bản vẽ khách hàng là mật; file gốc chỉ đọc; không lưu/đóng/ghi đè file CAD khi chưa được yêu cầu.
