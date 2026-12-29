# Sketch QC – hướng dẫn cho Claude Code

Trả lời người dùng bằng **tiếng Việt**. Đọc `README.md` cùng thư mục trước khi sửa code.

## Dự án là gì
App dựng sketch đo nghiệm thu QC cho section ống/duct thép từ PKL (xlsx) + GA (DXF) + SECTIONS (DXF Tekla).
- `sketchqc/core.py` – lõi: đọc PKL, phân tích GA/mặt cắt, vẽ DXF 1:1, xuất PDF/JSON/scene.json
- `sketchqc/app.py` – giao diện Windows (tkinter), dự án ghi nhớ ở `~/.sketchqc/`
- `../cong-cu/sketch-qc.html` – web xem/chỉnh nhãn/thêm điểm đo/ghi số đo
- `.github/workflows/build-sketchqc.yml` – đóng gói `SketchQC.exe` (release tag `sketchqc-latest`) mỗi lần đẩy `main`

## Quy tắc đo (người dùng đã chốt – không tự đổi)
- A1–A4: ID trong landing bar vành đáy, 0/45/90/135°. A5–A8: OD vỏ vành đỉnh. A9/A10: chu vi đáy/đỉnh.
- A11–A14: cao TỔNG section tại 0/90/180/270° (không đo rời từng vành).
- A15–A18: chéo chữ X, từ góc mép trong landing bar lên góc ngoài đỉnh đối diện.
- Góc: 0° = đỉnh hình, ngược chiều kim đồng hồ.
- Cấu kiện đơn giản: 1 hình chiếu đứng, nhãn gộp 2 góc. Có nozzle/gối: đo thêm từ A19. (28/12: người dùng yêu cầu GOM 1 hình chiếu đứng vì GA chỉ có 1 hướng nhìn — hình B chỉ là bản chép; chỉ tách 2 hình khi có dữ liệu hướng nhìn thứ hai thật.)
- Ô nhãn 2 cột (tên | góc) CHỈ ở hình chiếu đứng; A1–A8 ô 1 cột, đặt sát số dim.
- PLUMB P1–P4 và LEVEL L1–L8: 2 vòng tròn riêng (nhãn trong vòng, góc ngoài vòng, tiêu đề dưới hình).
- TJS (kẹp không lắp thử) và mark của section khác: bỏ khỏi sketch. Giữ mặt cắt Tekla gốc trên layer `TEKLA-GOC`.
- Sketch 1:1 (1 đơn vị = 1 mm). PDF: mỗi mặt cắt 1 trang, toàn màu đen.
- QC vẽ thêm phải đồng bộ cỡ chữ/dim: dim style `SKETCH-QC`, block `NHAN_QC`, `NHAN_QC_GOC`.

- (28/12) Luôn tối thiểu 2 mặt cắt, ghi rõ tên: MẶT CẮT BOTTOM (đo ID landing bar A1–A4) và MẶT CẮT TOP (đo OD A5–A8). Mặt cắt TOP luôn BỎ landing bar, chỉ còn vỏ. Nozzle/gối không vẽ trên 2 hình này mà tách riêng 1 mặt cắt để đo A19+.

## Mẫu đo theo loại cấu kiện (28/12, bản 0.8)
- `core.run_section` chọn mẫu theo mã trong section: có TED → thân ống (`build_model` + `draw_section`, cần GA); không TED nhưng có RSD → vành riser (`ring.build_ring`, KHÔNG cần GA, tự tìm mặt cắt bằng + mặt cắt đứng có mark RSD trên mọi tờ đã nạp); loại khác → báo "chưa có mẫu đo", không tự bịa.
- Mẫu vành riser (GREGORY 15A/9A/11A…, người dùng xác nhận "cơ bản như vậy"): A1–A4 ID vỏ, A5–A8 OD vỏ, A9/A10 chu vi, A11–A14 cao vỏ, A15–A18 chéo, A19/A20 cao mép dưới/trên đai SLR, A21 OD ngoài SLR.
- `load_pkl` đọc được cả PKL (sheet PKL, cột Note6) và checklist (sheet Checklist, cột "SECTION Note2", không có cột profile).
- Thêm loại mới (co, gối trượt, khớp giãn nở): viết 1 module mẫu + 1 nhánh trong `run_section`, sau khi người dùng chốt cách đo.

## Tự kiểm (bắt buộc giữ)
`core.self_check` chạy trước khi xuất mọi sketch thân ống; không đạt thì KHÔNG xuất. Mỗi mục là 1 nhận xét của người dùng ngày 28/12: số dim quay ngược, chữ mark đè ô, thiếu tiêu đề TOP/BOTTOM, TOP còn landing bar, còn trục Tekla, hơn 1 hình chiếu đứng / nhãn sai kiểu ô, hình chiếu đứng mất landing bar, thiếu PLUMB/LEVEL, nozzle/gối chưa tách mặt cắt / dim tấm ốp / dim trùng. Người dùng nhận xét lỗi mới → thêm 1 mục kiểm vào đây, không chỉ sửa code.

## DWG (bản 0.9)
`core.read_any` nhận .dwg: `dwg_to_dxf` chép file sang thư mục tạm, chạy `accoreconsole.exe` của AutoCAD cài trên máy với script DXFOUT (V 2013, 16 số lẻ), ghi nhớ kết quả ở `~/.sketchqc/dxf`. CHƯA chạy thử trên Windows thật (môi trường viết code là Linux) — lỗi đầu tiên cần xem là cú pháp script DXFOUT và mã hoá stdout.

## GREGORY (28/12) – việc đang dở
- DWG tự đổi bằng accoreconsole ĐÃ CHẠY ĐƯỢC trên máy người dùng (3–5 s/tờ).
- Vành riser: 7A, 9A, 11A, 13A, 15A chạy được. 3A/5A có 2 mã RSD (mẫu hiện chỉ nhận 1); 17A lỗi `min() empty` (chưa tìm ra vành trong mặt cắt đứng).
- Thân ống GREGORY (bản 0.10): GA SH-1103 tỷ lệ 1:160 vẽ ống NẰM NGANG, nhãn vành nằm trên dải riêng và không chắc nằm trong vành. `build_model` tự nhận (nhãn trải theo x), xoay GA (`ga_rot`), thử các trạm đo giữa 2 đường vòng quanh nhãn và nhận trạm cho chiều dài khớp tổng cao tấm PKL (−5…+60 mm). OD/bề dày đọc từ ghi chú mặt cắt "O.D. Ø4965X14 THK"; tỷ lệ GA lấy theo tiêu đề hình. ĐÃ CHẠY: Section 5B (H 341 = tấm 327 + LB 14, OD 4965, ID LB 4924.9), Section 14 (H 2111, OD 7585.2). CHƯA CHẠY: 2, 4, 6, 8, 10, 12, 16 (không bắt được biên vỏ hoặc chiều dài — nghi đoạn côn/chuyển cỡ). Checklist trên máy người dùng mới hơn bản đã gửi (có Section 5B = TED7526–7529).

## Bộ suy luận – R1 đã làm (bản 0.11, 28/12)
- `core.cross_check`: mỗi sketch thân ống ghi `evidence` (OD ↔ ghi chú O.D./bề rộng GA; bề dày ↔ PLxx; chiều dài ↔ tổng cao tấm PKL −5…+60; khối lượng tấm PKL ↔ thép tính từ hình học 0.90×vỏ … 1.08×vỏ + 1.15×landing bar). Lệch → tiêu đề và cảnh báo "CẦN SOÁT", `verified: false` (vẫn xuất để QC soát). Vành riser: khối lượng RSD checklist ↔ vành hình học 0.85–1.25.
- Kết quả: VIOLA 28/29/31 đạt; 27 và 30 lệch chiều cao (1950↔1980, 3950↔3960). NGƯỜI DÙNG ĐÃ CHỐT 28/12: Section 27 cao 1950 (số GA đúng, tổng tấm PKL 1980 không phải chiều cao lắp). Section 30 cao 3950 (cũng đã chốt 28/12). Kết luận: chiều cao lắp lấy theo GA; tổng cao tấm PKL có thể lớn hơn 10–30 mm, không phải lỗi (0.11.1: dung sai kiểm chéo chiều dài đổi thành −35…+60). Cao tim gối nhỏ Section 29 = 3643 (app đúng, sketch tay 3649 sai) – đã chốt 28/12. GREGORY 15A đạt; 9A và 11A LỆCH khối lượng ~4 lần → sketch 2 section này chưa đủ chi tiết của RSD.
- `sketchqc/ai.py` + nút "Hỏi AI về kết quả…": tuỳ chọn, hỏi đồng ý trước, chỉ gửi nhật ký + evidence dạng chữ tới API Anthropic (model claude-sonnet-5-6), khoá API chỉ giữ trong phiên. CHƯA thử gọi thật (không có khoá).
- Thiết kế đầy đủ R1–R5 nằm trong Claude Doc "Thiết kế app Sketch QC" (mục Bộ suy luận). Còn lại: dim Tekla có sẵn làm nguồn kiểm, nhận loại cấu kiện bằng hình học, hỏi QC bằng hình, bộ đề kiểm tra lưu trên máy.

- 0.12 (28/12): thêm kiểm đường chéo bằng Pythagoras (ID landing bar, OD, H; ±1) và `tekla_dim_values` – đọc số trong [ ] của block StraightDimension theo view, ghi `tekla` vào từng dim trong JSON + 1 dòng evidence (chỉ thông tin, ok=None). Thực tế VIOLA: Tekla chỉ dim OD và vài kích thước nozzle (4–8 trên 12–33 số) → dim Tekla KHÔNG đủ làm nguồn thứ 2 cho A1–A4, cao, chéo, cao độ gối. Chưa làm: so theo điểm gốc dim, trang "Bảng kiểm chứng" trong PDF, R4.

## Giao diện 0.13 (28/12)
`app.py` viết lại theo bản thiết kế người dùng đã duyệt (Design canvas "Sketch QC – giao diện mới"): thanh bên (dự án, 1 Nạp bản vẽ, 2 Dựng sketch), bảng mọi section của PKL với trạng thái ĐẠT / CẦN SOÁT / DỪNG / chưa dựng (đọc lại từ .json trong thư mục kết quả khi mở), khung chi tiết kiểm chứng, nút Mở PDF / Mở trong AutoCAD / Hỏi AI, nhật ký thu gọn. Lõi `core.py` và mọi quy tắc đo KHÔNG đổi. Đã thử trong Linux bằng xvfb + python3.12 (chạy Section 29 qua giao diện, chụp màn hình). CHƯA thử trên Windows. "Bộ đề kiểm tra" và "Lựa chọn đã nhớ" mới là nhãn mờ (R4, R3 chưa làm).

## GREGORY – đoạn côn (0.13.1, 28/12)
Ghi chú Tekla trên mặt cắt cho biết: MỌI section chẵn 2–16 là ĐOẠN CÔN ("O.D. Ø(3425x2126)x12 THK"…), section lẻ là ống thẳng. Section 2 gồm 2 đoạn côn nối tiếp (Ø2126→3425, Ø3434→4055). `core.cone_notes` đọc ghi chú này; `run_section` DỪNG với thông báo rõ khi gặp côn (chưa có mẫu đo côn – chờ người dùng chốt cách đo). SAI ĐÃ PHÁT HIỆN: Section 14 trước đây app dựng theo mẫu ống thẳng (OD 7585) dù là côn Ø7585→8110 → sketch đó sai ở đầu lớn, đã báo người dùng bỏ.

## 0.14 (28/12) – định vị vành bằng MŨI TÊN DẪN của nhãn GA
Chạy toàn bộ GREGORY bằng 0.13: 35 section, 1 đạt, 4 cần soát, 30 dừng → người dùng phàn nàn "app chỉ nhận lại cái Claude đã làm". Nguyên nhân gốc: app dò vị trí vành trên GA theo CHỮ nhãn (nằm ở dải riêng), GA lại có nhiều hình chiếu → dò sai. Sửa: `analyze_ga` lưu `tips` = đầu mũi tên dẫn của từng nhãn (điểm nằm trên chính tấm); `build_model` (ống nằm ngang) thử cách này trước (`by_tip`), `ga_band(x_hint)` chọn cặp mép vỏ chứa mũi tên. Nhãn có mũi tên lệch trục > 1500 mm = tấm NHÁNH riser → không tính là vành, `model.branch`, evidence "Nhánh riser" ok=False (luôn CẦN SOÁT). Nhãn gõ nhầm (TED7542~TED75444) được cắt chữ số thừa. Đỉnh section: nếu không có đường vòng rộng đúng OD thì lấy đường rộng ≥ 85% OD đầu tiên trong ±80 mm quanh chiều cao PKL.
Kết quả: GREGORY 3, 5, 7, 9, 13, 15, 17, 18 DỰNG ĐƯỢC thân ống (đều CẦN SOÁT vì nhánh riser chưa đo; mọi section lẻ là ống thẳng có nhánh riser + manhole). Còn dừng: 1 (không nhận ra vỏ Ø2126x10), 11 (vành TED7569~7572 không thấy mặt cắt có mark), 8 đoạn côn, vành riser nhiều mã RSD (19–27, 3A, 5A), 17A. H đo lớn hơn tổng tấm PKL 42–94 mm (landing bar + khe/khớp nối) – chờ người dùng xác nhận 1 section. VIOLA 27–31 không đổi. Biến môi trường SQC_DEBUG=1 in thông tin dò GA.

## 0.15 (28/12) – quy trình chống lặp lỗi (người dùng đã đồng ý)
- TRƯỚC MỖI LẦN PHÁT HÀNH phải chạy cả dự án: `python -m sketchqc --pkl … --ga … --sections … --section all --out …` cho VIOLA và GREGORY, so bảng đạt/cần soát/dừng với bản trước, gửi người dùng. Bản làm section đang đạt thành dừng/đổi số → không phát hành. Mốc 0.15 GREGORY (35 section): 1 đạt, 12 cần soát, 22 dừng (37%). VIOLA 27–31: 5 đạt.
- Sửa theo NHÓM nguyên nhân (xem `BAO_CAO_DU_AN.txt` do `qa.write_report` ghi vào thư mục kết quả sau mỗi lần chạy trong app), nhóm nhiều section trước: vành riser nhiều mã RSD (11), đoạn côn (8, chờ cách đo), nhánh riser (8 đang cần soát, chờ cách đo), Section 1, 11, 17A.
- `sketchqc/qa.py`: `approve` (nút "Duyệt section này vào bộ đề" – khoá mọi số đo vào `<kết quả>/_da_duyet/`, trên máy QC, không lên GitHub), `run_baseline` (nút "3 · Chạy bộ đề" – dựng lại section đã duyệt, lệch ≥ 0.5 mm / đổi số điểm đo = TRƯỢT), app nhắc chạy khi mở bản mới. Đã thử trong xvfb: duyệt VIOLA 28, 29 → bộ đề 2/2 khớp.

## 0.16 (28/12) – quy tắc soi nạp được + các bước suy luận
- `sketchqc/rules.py`: quy tắc mặc định + file `<kết quả>/quy_tac.json` của từng dự án (vai trò theo chữ đầu mã, `ma_rieng` cho từng mã/dãy mã: nhanh | vanh | bo, ngưỡng lệch trục của nhánh, mẫu ghi chú côn, khoảng cao so với PKL). `core.RULES` đặt trước khi chạy. Nút "Dạy app: mã này là…" và "Mở file quy tắc" trong app.
- `core.run_section` bọc `_run_section`, ghi `TRACE` (các bước 1 checklist → 2 GA → 3 mặt cắt → 4 ghi chú → 5 đo → 6 kiểm chứng → 7 dừng) vào `trace` của .json hoặc `ex.trace`; app hiện trong khung chi tiết. Đã thử: dạy sai 1 mã thì kết quả đổi theo.
- CHƯA tham số hoá hết: nhiều chỗ trong core vẫn viết cứng "TED"/"RSD" (dự án có mã thân khác TED chưa chạy được chỉ bằng sửa quy_tac.json).
- Chạy cả dự án trước phát hành: GREGORY giữ nguyên 1 đạt / 12 cần soát / 22 dừng; VIOLA 27–31 5 đạt.
- Người dùng muốn app "xuất hết, không vướng": đường đi là thêm MẪU ĐO cho từng loại (côn, nhánh riser cắt lượn, cụm riser Ø2126 có đoạn chuyển tiếp) — mỗi loại cần 1 sketch tay mẫu hoặc cách đo do người dùng chốt.

## Bộ mẫu 7 sketch cũ của VIOLA (file `VIOLA_-MỚI_NHẤT_4-10-2026.dwg`, chỉ mở được qua AutoCAD trên máy người dùng) – VIỆC PHẢI LÀM KHI MÁY KẾT NỐI
Người dùng nói 29/12: trong 7 section mẫu có loại CÔN LỆCH TÂM, và loại CỔ ÁO (Section 7 và 11 của bộ mẫu) BẮT BUỘC 2 HÌNH CHIẾU ĐỨNG (khác quy tắc "gom 1 hình" của ống thẳng). Trước đây mới chỉ học cách trình bày (ô nhãn, PLUMB/LEVEL) từ file này, CHƯA rút quy tắc đo theo loại. Khi có AutoCAD: mở chỉ đọc, liệt kê 7 section thuộc loại gì, đọc từng dim (tên điểm, 2 điểm gốc, góc), viết quy tắc bằng lời gửi người dùng xác nhận rồi mới viết mẫu đo. Côn GREGORY là côn ĐỒNG TÂM (đã kiểm Section 2) – hỏi người dùng đo có khác côn lệch tâm không.

## QUY TẮC ĐO RÚT TỪ SKETCH MẪU CỦA NGƯỜI DÙNG (29/12) – nguồn chuẩn để viết mẫu đo, số trong mẫu dùng để KIỂM app
Dữ liệu: `/home/claude/mau/` (viola.pkl, viola_blk.pkl, greg.pkl; script scan.py/tab.py/draw.py). DXF mẫu trên máy người dùng: `Downloads\SKETCH_QC_APP\_mau\VIOLA_7_SKETCH_MAU.dxf` (7 sketch: sec3, 4, 5, 7, 8, 11, 12) và `Sketch_tong_GREGORY.dxf` (sec 1, 4, 8, 10, 12, 14, 16, 19, 20, 21). KHÔNG commit các file này.
1. CÔN ĐỒNG TÂM (GREGORY sec 4, 8, 10, 12, 14, 16; ảnh người dùng gửi): 1 hình chiếu đứng, nhãn gộp 2 góc. A1–A4 ID trong landing bar đầu NHỎ (đáy, "TOB") ; A5–A8 OD đầu LỚN; A9 chu vi đáy đo cách TOB 20 mm (ghi kèm OD tại đó), A10 chu vi đỉnh; A11–A14 cao theo trục (dim thẳng đứng); A15–A18 chéo góc trong landing bar đáy → góc ngoài đỉnh đối diện; A19–A22 khoảng lệch ngang giữa mép ngoài đỉnh và mép ngoài tấm đáy tại 0/90/180/270. SỐ KIỂM Section 4 (Ø4055→4965 dày 14): A1–A4 4007,0; A5–A8 4965,4; cao 1981,0; chéo 4909,6/4909,8; lệch ngang 295,0; chu vi đáy 12767 (OD 4064).
2. CÔN LỆCH TÂM (VIOLA mẫu sec3): như côn đồng tâm nhưng BẮT BUỘC 2 hình chiếu đứng (0–180 và 90–270) vì 2 phía khác nhau. Số mẫu: ID đáy 3560, OD đỉnh 4288, cao 2000 ×4, chéo 4410/4410 và 4567/4255, lệch ngang 248/248 và 430/80, chu vi A9 11331.
3. CỔ ÁO = thân ống có nhánh lớn (VIOLA mẫu sec7, sec11; GREGORY các section lẻ có nhánh riser): 2 hình chiếu đứng (nhìn ngang thấy nhánh thò ra; nhìn thẳng vào miệng nhánh) + 1 mặt cắt bằng qua nhánh + BOTTOM (ID) + TOP (OD) + PLUMB/LEVEL. Sec7 mẫu: A1–A4 ID 5112; A5–A8 OD 5160; A11–A14 cao 5970 (2 số mỗi hình chiếu); A15–A18 chéo 7875; A19–A22 đường kính miệng nhánh 3200 tại 4 hướng; A23, A24 = 5200 (mép mặt nhánh → trục thân, 2 bên); A25, A26 chéo trên mặt bằng 7927; A27 = 7766 (mặt nhánh → mép xa thân ống, theo tim); A28, A29 = 2089 (cao tới nhánh, 2 bên); thêm dim 100 (đoạn thẳng cổ nhánh). Sec11 mẫu cùng bố cục: 5852/5900, 5970, 8377, 3200, 5200, 8290, 8136, 2090.
4. Ống thẳng có gối/nozzle (VIOLA mẫu sec5, 8, 12): mẫu vẽ 2 hình chiếu đứng + mặt cắt gối riêng. (Người dùng 28/12 lại yêu cầu gom 1 hình cho section đơn giản – giữ như hiện tại, hỏi lại nếu cần.)
5. Chưa đọc chi tiết: GREGORY sec 19, 20, 21 (cụm riser), sec 1 (NGƯỜI DÙNG XÁC NHẬN 29/12 "sec 1 đây": ảnh /mnt/user-data/uploads/145154f4-image.png là sketch mẫu Section 1 – ống có đầu cắt xiên 45°, nozzle Ø600, 2 gối; dim 8308, 9371, 7245, chéo 7301, 8543, 906, 991, 1363, 600, 1948, 6479).
6. RISER CẮT XIÊN 45° (ảnh người dùng gửi 29/12, mã 04RSD7528, file ảnh /mnt/user-data/uploads/f93c4527-image.png): 1 hình chiếu đứng + vòng LEVEL L1–L8 (không thấy vòng PLUMB, không thấy mặt cắt A1–A8 trong ảnh). A11 = 3888 cao tổng; A12 = 5300 chiều dài mặt cắt xiên; A13/A14 (0°/180°) = 2141 bề rộng đáy; A15/A16 (0°/180°) = 2418 cao tới mép trên mặt xiên phía phải; A17/A18 (0°/180°) = 1877 từ tim nozzle nhỏ tới mép phải; A19/A20 (0°/180°) = 2154 cao tim nozzle nhỏ; A21 = 100; A22 = 1168 (đoạn theo phương xiên ở chân mặt cắt); A23 = 960 cao chi tiết nhỏ bên trái; A24 = 2037 từ tai cẩu tới mép phải; A25 = đo TỪ TÂM RA (người dùng nói 29/12: "a25 từ tâm ra"; trên ảnh nhãn A25 nằm cạnh đường nét đứt ngang từ tim ra mép phải – cần xác định tâm nào khi đọc được file gốc). Các điểm còn lại CHƯA được người dùng xác nhận.
VIỆC TIẾP: viết mẫu côn đồng tâm trước (8 section GREGORY), kiểm bằng số Section 4 ở trên; rồi cổ áo; rồi cụm riser.

## 0.17 (29/12) – MẪU CÔN ĐỒNG TÂM (`sketchqc/cone.py`), người dùng bảo "nạp vào app"
`run_section`: 1 ghi chú côn → `cone.build_cone`; ≥ 2 → dừng (Section 2 có 2 đoạn côn nối tiếp, chưa có mẫu). Đường kính/landing bar lấy từ cung trên mặt cắt (1 mặt cắt thấy cả 2 đầu), cao theo trục lấy trên GA: đi theo mũi tên nhãn tới tấm côn, landing bar = 2 đường vẽ suốt sát nhau (≤ 40 mm) ở đầu nhỏ rộng ≈ OD ngoài landing bar, đỉnh = đường suốt đầu tiên phía kia. H = mặt trên landing bar → đỉnh; chéo tính từ mặt DƯỚI landing bar; A9 = π × round(OD danh nghĩa đầu nhỏ + 2×20×độ dốc). Kiểm chứng: OD 2 đầu ↔ ghi chú Tekla, bề dày ↔ PL, KHỐI LƯỢNG tấm TED checklist ↔ côn + landing bar tính từ hình học ±3% (khớp 0,0–1,0% ở cả 7 section → xác nhận luôn chiều cao). Hình chiếu đứng DỰNG TỪ SỐ ĐO (không chép nét Tekla).
SO VỚI SKETCH MẪU CỦA NGƯỜI DÙNG: Sec 4 khớp (4007,0/4965,4/1981,0/4909,8/295,2/12767); Sec 8 app 5685,7 – mẫu 5686,2~5687,0, còn lại khớp (1980/6368,8/138,2/18039); Sec 10 ID 6357,0 – mẫu 6357,9; Sec 12 6967,4 – mẫu 6967,9; Sec 14 khớp; Sec 16 ID 8051,9 – mẫu 8053,9 (LỆCH 2 mm, chéo 8560,5 – mẫu 8561,3, lệch ngang 28,9 – mẫu 29,9) → đã báo người dùng, chưa rõ nguyên nhân (app lấy bán kính cung Tekla; mẫu bắt điểm tay). Chưa áp `self_check` cho mẫu côn. GREGORY cả dự án: 8 đạt / 12 cần soát / 15 dừng (57%).

## 0.17.1 (29/12) – Section 2 (2 đoạn côn nối tiếp)
`cone.measure2` đã viết (đoạn A có landing bar đầu nhỏ; đoạn B có landing bar riêng tại mối nối: GA 114,468–114,556; A cao 2035,8; B tới 120,462) nhưng Section 2 vẫn DỪNG CÓ CHỦ Ý: cung trên mặt cắt không khớp ghi chú Tekla – mặt cắt 12 có Ø3412,9 / Ø3438,1 trong khi ghi chú Ø3425; mặt cắt 13 có Ø4065,4 trong khi ghi chú Ø4055 (lệch 10–13 mm) → theo quy tắc lệch ≥ 1 mm thì dừng, chờ người dùng cho biết số đúng. Nếu sau này chạy được thì kết quả luôn CẦN SOÁT (`unapproved`) vì chưa có sketch mẫu cho côn 2 đoạn. Section 1 = ống có đầu cắt xiên 45° + nozzle Ø600 + 2 gối (có sketch mẫu "sec 1" trong file GREGORY, chưa đọc chi tiết) – chưa có mẫu đo.

## 0.17.2 (29/12) – Section 2 dựng được (CẦN SOÁT)
Người dùng gửi lại ảnh thông báo dừng → app tự phân xử: khi cung trên mặt cắt khác ghi chú Tekla, `cone.measure2.settle` đo thêm BIÊN DẠNG côn trên GA (đầu mút các đường sinh xiên tại cao độ đó); cung khớp GA trong 3 mm thì lấy theo hình vẽ + evidence ok=False ghi rõ ghi chú Tekla khác; ba nguồn không khớp thì dừng. Section 2: mối nối 3438,1 (GA 3438,1; ghi chú 3425), đỉnh 4065,4 (GA 4067,1; ghi chú 4055), cao tổng 2994,9 = 2035,8 + 959,1 (đoạn B gồm cả landing bar mối nối 14), ID landing bar 2082, chéo 4298,5. Khối lượng lệch −7% vì chưa cộng landing bar thứ hai ở mối nối (~205 kg → sẽ khớp). CHƯA có sketch mẫu của người dùng cho côn 2 đoạn; đỉnh Ø4065 phải nối với Section 3 Ø4055 – chờ người dùng xác nhận.

## Quy tắc bắt buộc
- **Không được sai số**: số đo lấy từ hình học bản vẽ, không nhập tay. Lệch ≥ 1 mm so với giá trị đối chiếu → dừng, báo người dùng.
- **Bản vẽ khách hàng là mật**: không commit DXF/DWG/PKL/PDF sketch vào repo, không gửi ra dịch vụ ngoài.
- File GA/SECTIONS gốc chỉ đọc. Không lưu/đóng/ghi đè file CAD khi người dùng chưa yêu cầu; xoá phải cho xem trước.
- Xong phần nào: chạy `python tests/test_rules.py`, rồi commit + đẩy `main` (người dùng muốn tự đẩy GitHub).

## Dữ liệu test (trên máy người dùng, KHÔNG có trong repo)
- `C:\Users\Admin\Downloads\viola_parts\SH3103_GA.dxf`, `SH3111_SECTIONS.dxf`
- `C:\Users\Admin\Downloads\SKETCH_QC_APP\PKL_VIOLA.xlsx`
- Chạy: `python -m sketchqc --pkl PKL --ga GA --sections SEC --section "30 29" --out out`
- Giá trị đối chiếu (khớp sketch dựng tay): Section 30 → H 3950, OD 7300.15, ID LB 7248.62, chéo 8278. Section 29 → H 4000, chéo 8302.

## Việc đang dở
1. (ĐÃ VIẾT 28/12, bản 0.4) Tự dim nozzle/gối A19+: `find_appendages` tìm cụm Part nhô khỏi vỏ > 100 mm theo 4 hướng chính trên mặt cắt (tim → mặt bích, tim → mút ngoài, bề rộng thân, lệch tim) và trên hình chiếu GA (cao tim từ đáy landing bar). Chi tiết nhỏ trong phạm vi landing bar bị bỏ qua. Section 29 khớp sketch tay (3879.4 / 4415.9 / 3782.6 / 762 / cao 983, 2983). CÒN THIẾU: nozzle ở hướng 0°/180° chưa có cao độ (GA chỉ 1 hướng nhìn); vành giữa (section ≥ 3 vành) chưa có hình mặt cắt; Section 31 (gối 180°, tấm ốp 90°) CHƯA đối chiếu; nhãn A19+ có thể chồng nhau, QC kéo trên web.
2. (ĐÃ SỬA 28/12) Section 31: vỏ = tấm trong cùng đúng bề dày PKL, đỉnh neo theo tổng cao tấm PKL ±80 mm. H 4000, OD 7300.15, chéo 8302 – CHƯA đối chiếu sketch tay.
3. Nhiều tờ SECTIONS (section 28, 32 ở tờ 3110/3112–3114): code nhận nhiều tờ nhưng chưa thử.
4. Chưa thử: giao diện `SketchQC.exe` trên máy thật, nút Xuất Excel của web, PDF sau khi có `.adjust.json`.
5. Chờ người dùng xác nhận: vành 64 cao 1930 (H tổng 3950) dù PKL ghi PL16X1980.
6. (ĐÃ SỬA 28/12) Lỗi biến `y2` bị vòng lặp chép hình chiếu B ghi đè → dim cao/chéo của section 2 hình chiếu vẽ sai vị trí. Tim hình chiếu GA nay lấy theo mép tấm vỏ (trước lệch ~14 mm).

## AutoCAD
Thao tác trực tiếp trong AutoCAD (dựng/sửa DWG, xuất DXF từ DWG) đang làm ở phiên chat Claude có AutoCAD MCP, không phải ở đây — cần thì nhờ người dùng chuyển lời.
