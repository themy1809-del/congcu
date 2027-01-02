# Sketch QC – dựng sketch đo nghiệm thu từ bản vẽ Tekla

Nạp **PKL** (xlsx) + **GA** (hình chiếu đứng) + **SECTIONS** (các mặt cắt) → xuất cho từng section:

| File | Nội dung |
|---|---|
| `SKETCH_SECTION_xx.dxf` | Sketch 1:1 (1 đơn vị = 1 mm): mặt cắt đáy/đỉnh với A1–A8, hình chiếu đứng với A11–A18, PLUMB P1–P4, LEVEL L1–L8, mặt cắt Tekla gốc (layer `TEKLA-GOC`), tiêu đề + cảnh báo |
| `SKETCH_SECTION_xx.json` | Số liệu thiết kế + bảng điểm đo (để nạp vào web `cong-cu/sketch-qc.html`) |
| `SKETCH_SECTION_xx.png/.svg` | Ảnh xem nhanh |

Mọi số đo lấy từ hình học bản vẽ (cung tròn mặt cắt, đường ngang GA), **không nhập tay**. Tool tự kiểm:
bề rộng vỏ GA so với OD mặt cắt, chiều cao tấm theo PKL so với GA — lệch thì ghi cảnh báo lên sketch.


## Mới ở bản 0.23
- **Đọc thẳng file DWG, không cần AutoCAD.** Bộ đọc gắn sẵn (ACadSharp, giấy phép MIT). Có đối tượng hình nào không đọc được thì app bỏ kết quả và chuyển sang AutoCAD nếu máy có.
- **Suy luận theo giả thuyết** (`suyluan.py`): GA nhiều hình, ống nằm nghiêng, côn không ghi chú, thân có ống nhánh, vỏ vẽ bằng đoạn thẳng. Giả thuyết chỉ được nhận khi số đo khớp nguồn thứ hai.
- **Công thức chiều cao** tấm + landing bar, khớp trong 3 mm. Mép tấm thấy rõ trên GA thắng công thức.
- **AI miễn phí chạy trên máy** (Ollama): nút "Sửa sketch bằng lời…" rồi "AI trên máy (miễn phí)". Lần đầu cài Ollama và gõ `ollama pull qwen3:8b`. Chỉ gọi 127.0.0.1, bỏ qua model chạy trên mạng.
- **Mẫu đã học**: sửa xong một section thì lưu làm mẫu; section cùng kiểu, kể cả dự án khác, tự làm theo. Kho mẫu `~/.sketchqc/mau_hoc.json` không chứa số đo.

## Quy tắc nhãn (cố định mọi section)

- **A1–A4** ID trong landing bar vành đáy, 4 hướng 0°/45°/90°/135° · **A5–A8** OD vỏ vành đỉnh, 4 hướng
- **A9 / A10** chu vi đáy / đỉnh (tính từ OD)
- **A11–A14** chiều cao tổng section tại 0°/90°/180°/270° · **A15–A18** đường chéo chữ X, từ góc mép trong landing bar lên góc ngoài đỉnh đối diện
- Góc: **0° = đỉnh hình, ngược chiều kim đồng hồ** (90° trái, 180° đáy, 270° phải)
- Cấu kiện đơn giản (không nozzle/gối) → 1 hình chiếu đứng, nhãn gộp 2 góc (A11 0°/A12 90° …); có nozzle/gối → 2 hình chiếu + cảnh báo "đo bổ sung A19+"
- Kẹp **TJS** không lắp thử → bỏ khỏi sketch; mark của section khác (vd slip ring) cũng bỏ
- PLUMB và LEVEL là 2 vòng tròn riêng

## Đồng bộ khi QC vẽ thêm điểm đo trong AutoCAD

File DXF đã đặt sẵn **dim style `SKETCH-QC` hiện hành** (chữ 125, mũi tên 100, DIMLFAC 1), text style `ARIAL-BOLD`, layer `SKETCH-QC`, chiều cao chữ 100.
Vẽ thêm: `DIM` bình thường → chèn block **`NHAN_QC`** (1 ô) hoặc **`NHAN_QC_GOC`** (tên | góc) bằng `INSERT`, tỷ lệ 1, đặt sát số dim, đánh số tiếp A19, A20… **Không SCALE hình, không đổi DIMSCALE/DIMLFAC.**

## SketchQC2.exe (app mới, C#)
Nạp bản vẽ một lần cho mỗi dự án, chọn section bên trái rồi bấm Dựng. Xem sketch ngay trong app: lăn chuột để phóng to, kéo để dời, bấm đúp để về cả tờ.
- **Xoá điểm đo**: bấm vào điểm, nhấn Delete. Số phía sau tự dồn lên ở hình, bảng, PDF và phiếu. A1 đến A18 cố định.
- **Đo thêm**: chọn Thẳng, Ngang hoặc Đứng, bấm hai điểm rồi bấm chỗ đặt số.
- **Hoàn tác**: Ctrl+Z. Dựng lại section thì app áp lại các sửa đổi đã lưu (`SUA_SECTION_x.json`).
Mã giao diện ở `app_cs/` (WPF, .NET 8); bộ tính là gói Python này, chạy ngầm qua `python -m sketchqc.may`. `SketchQC.exe` là bản cũ, vẫn dùng được.

## Phiếu kiểm soát kích thước và bảng vật tư
Dựng sketch xong, app lập luôn `QC_KICH_THUOC_SECTION_x.pdf` (in A3) và `.xlsx` (gõ số đo, tự báo ĐẠT / KHÔNG).
- Dung sai: lần đầu app tạo `DUNG_SAI_DU_AN.xlsx` trong thư mục kết quả. Điền dung sai dự án vào cột C rồi xuất lại; ô để trống thì dùng ISO 13920 cấp B / G và ghi là đề xuất.
- Nạp thêm nozzle schedule (bước 1) thì bảng vật tư tự điền quy cách, vật liệu, OD, ID, T.

## Xoá điểm đo mà số vẫn liên tục (tự cài vào AutoCAD)
Khi mở app (và mỗi lần xuất sketch), app tự cài lệnh vào AutoCAD của máy (`%APPDATA%\Autodesk\ApplicationPlugins\QC_DON_SO.bundle`). Mở lại AutoCAD là dùng được:
- Xoá nhãn A19 trở đi, nhãn P (plumb), L (level) bằng Delete: các số sau tự dồn lên, ô vuông tự mất theo.
- `QCXOA`: bấm vào nhãn, xoá nhãn + ô + dim rồi dồn. `QCDON`: dồn lại bằng tay. `QCTUDONG`: tắt/bật tự dồn.

Máy không dùng app: bấm đúp `CAI_DON_SO_AUTOCAD.bat` (cùng trang phát hành) một lần, rồi mở lại AutoCAD.

A1–A18 cố định, không đổi số. Bảng số cũ → số mới ghi vào `<tên bản vẽ>_DOI_SO.txt`. Muốn gỡ: xoá thư mục `QC_DON_SO.bundle`.

Chữ trên sketch (DXF, PDF) là tiếng Anh; giao diện app là tiếng Việt.

## Cách dùng nhanh nhất – app Windows (không cần cài gì)

1. Tải **`SketchQC.exe`** ở mục *Releases* của repo (tag `sketchqc-latest`, build tự động bằng GitHub Actions).
2. Mở app → đặt tên **Dự án**, chọn PKL, GA, SECTIONS (DXF; có thể nhiều tờ) → **Lưu dự án** (nạp 1 lần, app ghi nhớ; GA được phân tích 1 lần rồi lưu cache). Từ đó chỉ **gõ số section** (`30`, `29,30`, `31-35`) rồi Enter.
   Mỗi section ra: `.dxf` (sketch CAD 1:1), **`.pdf` – mỗi mặt cắt 1 trang A3, toàn bộ nét/chữ màu đen**, `.json`, `.scene.json`, `.png`.
3. Bấm **Mở trình xem / chỉnh (web)** → kéo `SKETCH_SECTION_xx.scene.json` + `SKETCH_SECTION_xx.json` vào:
   - kéo ô nhãn để dời; **＋ Thêm điểm đo** rồi click 2 điểm (tự bắt dính tâm, 8 hướng, góc, trung điểm nét); đặt tên tự động A19, A20…
   - **Lưu điều chỉnh** → file `.adjust.json` để vào thư mục kết quả → **Chạy** lại → DXF có đúng nhãn/điểm đo đã chỉnh.
   - **Lưu làm mẫu kiểu này** → các section cùng chữ ký (vd `2v-simple-OD7300`) tự áp dụng (để file vào `templates/`).
   - ghi số đo thực tế, dung sai → **Xuất Excel** / **In PDF**.

## Cài đặt từ mã nguồn (Windows, 1 lần)

1. Cài Python 3.11+ từ python.org (tick *Add python.exe to PATH*).
2. Tải thư mục `sketch-qc` này về máy.

## Chạy

```bat
run.bat PKL.xlsx SH3103_GA.dxf SH3111_SECTIONS.dxf 30 29
```
hoặc
```bash
pip install -r requirements.txt
python -m sketchqc --pkl PKL.xlsx --ga GA.dxf --sections SECTIONS.dxf --section 30 --section 29 --out out
```

**Bản vẽ DWG**: xuất DXF từ AutoCAD (`DXFOUT`, chọn 2013, 6 chữ số) hoặc `pip install ezdwg` để tool đọc DWG trực tiếp.

Kết quả trong `out/`. Mở `out/SKETCH_SECTION_30.dxf` bằng AutoCAD để in/ghi thêm; mở `cong-cu/sketch-qc.html` (trình duyệt) rồi kéo file `.json` + `.png` vào để ghi số đo thực tế và xuất phiếu Excel/PDF. Web không gửi dữ liệu đi đâu.

## Đã đối chiếu

| Section | H | OD đỉnh | ID LB đáy | Chéo | So với sketch dựng tay 27/12/2026 |
|---|---|---|---|---|---|
| 30 (MC 63+64) | 3950 | 7300.15 | 7248.62 | 8278 | khớp |
| 29 (MC 61+62, 2 nozzle RPD) | 4000 | 7300.15 | 7248.62 | 8302 | khớp |

## Giới hạn hiện tại (Phase 1)

- Section có nozzle/gối: tool vẽ 2 hình chiếu + A1–A18, **chưa tự dim nozzle** (A19+ QC thêm trong CAD theo quy tắc trên).
- Section nằm trên nhiều tờ SECTIONS: nạp đúng tờ chứa mặt cắt của section đó.
- Chiều cao vành khi PKL và GA lệch (vd PL16X1980 nhưng GA 1930 do slip ring): tool lấy GA và cảnh báo — QC xác nhận.

## Kiểm tra

```bash
python tests/test_rules.py
```

## Bản 0.22

- **Co riser** (ống đứng + hộp cánh hướng dòng cắt 45° + ống ngang) và **vành riser 1–3 đoạn chồng nhau**: có công thức riêng.
- **Côn lệch tâm** (`cone.py`): tự nhận khi tâm hai đầu lệch quá 3 mm; bốn phía có số chéo và lệch ngang riêng, đối chiếu độ lệch tâm với kích thước ghi trên bản vẽ.
- **Cổ áo** (`coao.py`): thân ống có một nhánh lớn; hai hình chiếu đứng, miệng nhánh, chéo trên mặt bằng, chu vi miệng.
- **Mẫu tổng quát**: section không khớp công thức nào thì app chọn mặt cắt theo mã, biến các dim có sẵn trên bản vẽ thành điểm đo A19, A20… Luôn gắn CẦN SOÁT. Tắt bằng `"mau_tong_quat": false` trong `quy_tac.json`.
- **Sửa sketch bằng lời…**: QC gõ yêu cầu, AI phân tích hồ sơ dạng chữ và trả về lệnh, app đo lại và vẽ lại. Không có khoá API thì bấm *Chép prompt + hồ sơ*, dán vào Claude, rồi dán khối JSON trả lời về app. AI không được ghi số đo; lệnh lạ hoặc lệnh kèm số bị chặn. Lệnh lưu ở `SKETCH_….lenh.json`, lần dựng sau tự áp lại.
- Vết cắt BOTTOM/TOP trên hình chiếu đứng, đường tim, nét dim mảnh hơn nét cấu kiện.
