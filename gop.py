import io, base64
apps=[('mp','Marking Pro','Đánh dấu bản vẽ, đo, weld map','cong-cu/marking-pro.html'),
      ('kt','Tính toán xưởng','Khai triển, ống, thép, hình học','cong-cu/tinh-toan.html'),
      ('t3','Thép 3D','Dựng khung kết cấu thép','cong-cu/thep-3d.html'),
      ('n3','Nhà 3D','Vẽ mặt bằng 2D, dựng phối cảnh 3D','cong-cu/nha-3d.html'),
      ('cad','Vẽ CAD 2D','Vẽ sketch 2D kiểu CAD, mở và xuất DXF','cong-cu/ve-cad.html'),
      ('vt','Vật tư','Đọc chữ dập, tra Schedule, so với bản vẽ','cong-cu/vat-tu.html'),
      ('kc','Kiểm kết cấu thép','Dầm, cột, mối hàn, bu lông, sơn','cong-cu/ket-cau.html'),
      ('ds','Dung sai & tiêu chuẩn','Nhập số đo, báo đạt hay không','cong-cu/dung-sai.html'),
      ('nt','Nghiệm thu ống','Từng bước có ảnh, lấy dấu, phiếu đo','cong-cu/nghiem-thu.html'),
      ('tc','Tra tiêu chuẩn','Chữ dập, mác thép, mặt bích, nozzle','cong-cu/tra-cuu.html'),
      ('kx','Bản vẽ khai triển','17 bài khai triển, xuất tờ A3 có bảng cung để lấy dấu','cong-cu/khai-trien.html'),
      ('pl','Phiếu lỗi','Khoanh lỗi trên ảnh, theo dõi tới khi đóng','cong-cu/phieu-loi.html'),
      ('ck','Cơ khí máy','21 bài: gia công lỗ, lắp ghép, ren, vòng bi, căn trục','cong-cu/co-khi.html'),
      ('kh1','Kỹ thuật hàn','Kiểm thông số theo WPS, nhiệt lượng, nung trước, đọc ký hiệu, mã que, chứng chỉ thợ, co ngót.','cong-cu/ky-thuat-han.html'),
      ('kh2','Đo kích thước','Hai đường chéo, cong, xoắn, phẳng, bán kính lốc, cao độ, bù nhiệt, cộng dồn dung sai.','cong-cu/do-kich-thuoc.html'),
      ('kh3','Sơn','Cấp làm sạch, nhám, điểm sương, màng ướt, DFT, lượng sơn, giờ sơn lớp kế, lỗ kim, bám dính.','cong-cu/son.html'),
      ('kh4','NDE','Chọn RT, UT, MT, PT; tỉ lệ kiểm, Ug, IQI, số phim, định vị lỗi UT, tỉ lệ sửa theo thợ.','cong-cu/nde.html'),
      ('kh5','Đóng hàng','Packing list, shipping mark, xếp xe và container, trọng tâm, dây cẩu, chằng buộc, kê gỗ.','cong-cu/dong-hang.html'),
      ('dc','Dụng cụ đo QC','Tập đọc thước, chọn dụng cụ, sổ hiệu chuẩn','cong-cu/dung-cu-do.html'),
      ('kh','Kiểm mối hàn','Nhập số đo, báo ACCEPT hay không','cong-cu/kiem-moi-han.html'),
      ('bh','Bài học lỗi','Lỗi hàn, kích thước hay gặp và cách tránh','cong-cu/bai-hoc.html'),
      ('pdf','PDF xưởng','Gộp, tách, sắp trang, đóng dấu PDF','cong-cu/pdf-xuong.html'),
      ('k3d','Khối 3D','Dựng khối đặc, xuất STEP / STL','cong-cu/khoi-3d.html')]
tabs='<button class="tb" role="tab" data-a="home" aria-selected="true">Trang chủ</button>'+''.join('<button class="tb" role="tab" data-a="%s" aria-selected="false" title="%s">%s</button>'%(a[0],a[2],a[1]) for a in apps)
data=''.join('<script type="application/octet-stream" id="src_%s">%s</script>\n'%(a[0],base64.b64encode(io.open(a[3],'rb').read().replace(b'</head>',b'<style>#qcxbar-el,header .lg,header .hb a{display:none!important}</style></head>',1)).decode()) for a in apps)
html='''<!DOCTYPE html>
<html lang="vi"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Bộ công cụ QC xưởng — Marking · Tính toán · Thép 3D · Nhà 3D</title>
<style>
  html,body{height:100%;margin:0} body{display:flex;flex-direction:column;background:#1e2126;color:#e6e9ee;font:14px/1.4 "Segoe UI",Arial,sans-serif}
  .bar{display:flex;align-items:center;gap:6px;padding:6px 10px;background:#15171b;border-bottom:1px solid #3a4048;flex-wrap:wrap}
  .bar b{margin-right:8px} .v{font-size:11px;color:#a3adba;border:1px solid #3a4048;border-radius:20px;padding:1px 8px;margin-right:8px}
  .tb{background:#282c33;color:#e6e9ee;border:1px solid #3a4048;border-radius:8px;padding:7px 14px;cursor:pointer;min-height:36px;font:inherit}
  .tb[aria-selected=true]{background:#2f6fd6;border-color:#4c8dff;color:#fff;font-weight:600}
  .tb:focus-visible{outline:2px solid #4c8dff;outline-offset:2px}
  #stage{flex:1;position:relative;min-height:0} #stage iframe{position:absolute;inset:0;width:100%;height:100%;border:0;background:#1e2126}
  #home{position:absolute;inset:0;overflow:auto;padding:28px 18px}
  #home h1{font-size:22px;margin:0 0 4px;text-align:center} #home p.sub{color:#a3adba;text-align:center;margin:0 0 22px}
  .cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(270px,1fr));gap:16px;max-width:1100px;margin:0 auto}
  .cd{background:#282c33;border:1px solid #3a4048;border-radius:14px;padding:18px;text-align:left;color:#e6e9ee;cursor:pointer;font:inherit;display:flex;flex-direction:column;gap:8px;min-height:230px}
  .cd:hover{border-color:#4c8dff;background:#2d323a} .cd:focus-visible{outline:2px solid #4c8dff;outline-offset:2px}
  .cd svg{width:54px;height:54px;color:#6ea4ff} .cd h2{font-size:18px;margin:0} .cd span{color:#a3adba;font-size:13px;line-height:1.5}
  .cd b.go{margin-top:auto;color:#6ea4ff;font-size:14px}
  .foot{max-width:1100px;margin:22px auto 0;color:#a3adba;font-size:12.5px;text-align:center;line-height:1.6}
  @media (pointer:coarse){.tb{min-height:44px}}
</style></head><body>
<div class="bar" role="tablist" aria-label="Chọn công cụ"><b>Bộ công cụ QC xưởng</b><span class="v" title="Bản gộp 02/01/2027: Kỹ thuật hàn, Đo kích thước, Sơn, NDE, Đóng hàng 1.0 · Marking Pro 5.5 · Tính toán xưởng 5.0 · Bản vẽ khai triển 2.1 · Dụng cụ đo QC 1.0 · Cơ khí máy 1.0 · Phiếu lỗi 1.0 · Kiểm mối hàn 1.0">gộp 02/01</span>__TABS__</div>
<div id="stage"><div id="home">
  <h1>Bộ công cụ QC xưởng</h1><p class="sub">Chọn công cụ muốn dùng. Tất cả chạy ngay trên máy, không cần mạng, không gửi dữ liệu đi đâu.</p>
  <div class="cards">
    <button class="cd" data-a="mp"><svg viewBox="0 0 48 48" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="6" y="8" width="36" height="30" rx="3"/><path d="M12 30h14M12 30v-4M26 30v-4"/><circle cx="33" cy="18" r="5"/><path d="M29 22l-7 6"/></svg>
      <h2>Vẽ marking bản vẽ</h2><span>Marking Pro 5.5 — mở ảnh / PDF bản vẽ rồi đánh dấu, chèn thêm ảnh, lịch sử mở lại sửa tiếp: kích thước đúng tỉ lệ, sai lệch (+1) (−1), vết cắt A-A, ký hiệu hàn, weld map có trạng thái, dấu ĐẠT / NCR, so sánh 2 Rev, ghép và tách trang PDF, đánh số mối hàn hàng loạt, phiếu từng mối hàn, chi tiết vát mép, xuất PNG / PDF.</span><b class="go">Mở Marking Pro →</b></button>
    <button class="cd" data-a="t3"><svg viewBox="0 0 48 48" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M8 40V18l16-8 16 8v22"/><path d="M8 18l16 8 16-8M24 26v16M8 30l16 8 16-8"/></svg>
      <h2>Vẽ 3D kết cấu thép</h2><span>Thép 3D 1.0 — dựng khung theo lưới trục và cao độ: cột, dầm, giằng, bản mã, số mối hàn, kích thước; xoay xem 3D, thống kê chiều dài và khối lượng, xuất ảnh và bảng.</span><b class="go">Mở Thép 3D →</b></button>
    <button class="cd" data-a="kt"><svg viewBox="0 0 48 48" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="9" y="5" width="30" height="38" rx="4"/><rect x="14" y="10" width="20" height="8" rx="1.5"/><path d="M15 25h3M23 25h3M31 25h3M15 31h3M23 31h3M31 31h3M15 37h3M23 37h3M31 37h3"/></svg>
      <h2>Công cụ tính toán</h2><span>Tính toán xưởng 5.0 — 142 phép tính và bảng tra: <b>sketch kiểm tra có phiếu đo</b>, khai triển ống / nón / cút / vuông ra tròn, đường ống, khối lượng thép, hàn &amp; QC, hình học 2D và không gian, tiêu chuẩn (ASME VIII, ISO 13920), bảng tra, máy tính khoa học.</span><b class="go">Mở công cụ tính toán →</b></button>
    <button class="cd" data-a="n3"><svg viewBox="0 0 48 48" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M6 24L24 9l18 15"/><path d="M11 21v19h26V21"/><path d="M20 40V29h8v11M30 25h4v4h-4z"/></svg>
      <h2>Vẽ nhà 2D lên 3D</h2><span>Nhà 3D 2.0 — vẽ mặt bằng nhiều tầng, tự nhận phòng + diện tích, cửa đi, cửa sổ, cầu thang, nội thất, đường đo, ảnh nền để vẽ đè, 5 kiểu mái; phối cảnh 3D dựng ngay bên cạnh, xuất ảnh, OBJ, bảng phòng.</span><b class="go">Mở Nhà 3D →</b></button>
    <button class="cd" data-a="cad"><svg viewBox="0 0 48 48" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M7 41h34M7 41V7"/><path d="M13 35l9-18 8 10 9-14"/><circle cx="22" cy="17" r="2.5"/><circle cx="30" cy="27" r="2.5"/></svg>
      <h2>Vẽ sketch kiểu CAD</h2><span>Vẽ CAD 2D 1.1 — đường, chữ nhật, tròn, cung, kích thước, chữ; sao chép, đối xứng, xoay, cắt xén, bo góc; vẽ theo số gõ vào (1500, 1500&lt;30, @200,100), bắt điểm, khoá vuông góc, ba kiểu nét; mở file DXF (kể cả bản khai triển từ công cụ tính toán) và xuất DXF, ảnh.</span><b class="go">Mở Vẽ CAD 2D →</b></button>
    <button class="cd" data-a="vt"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.3" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 7h11a5 5 0 0 1 0 10H4z"/><ellipse cx="4" cy="12" rx="2" ry="5"/><path d="M10 12l2 2 4-4"/></svg>
      <h2>Kiểm vật tư</h2><span>Vật tư 1.1 — đọc chữ dập trên ống, cap, mặt bích; đo chu vi và chiều dày ra Schedule; so với dòng vật tư trên bản vẽ: đúng, sai hay chờ xử lý; kiểm MTC và soát cả danh sách.</span><b class="go">Mở Vật tư →</b></button>
    <button class="cd" data-a="kc"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.3" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 4h14M5 20h14M12 4v16"/><path d="M15 12l2 2 4-4"/></svg>
      <h2>Kiểm kết cấu thép</h2><span>Kiểm kết cấu thép 1.0 — 14 bước có ảnh mô phỏng 3D từ nhận thép tới lắp dựng; mức lỗi mối hàn; lỗ, lực căng, góc xoay bu lông; chấm chiều dày sơn, độ nghiêng cột; phiếu đo dầm, cột tự tính dung sai.</span><b class="go">Mở Kiểm kết cấu →</b></button>
    <button class="cd" data-a="nt"><svg viewBox="0 0 48 48" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M6 18v14M6 20h26v10H6M32 13v24M40 13v24"/><path d="M14 10l3 3 7-7"/></svg>
      <h2>Nghiệm thu ống, mặt bích</h2><span>Nghiệm thu ống 1.1 — 13 bước có ảnh mô phỏng 3D từ kiểm ống tới thử áp; gá fit-up với 5 cách gông; phân biệt và kiểm ống, bích, coupling, nozzle; tính chiều dài cắt, chia lỗ bích; phiếu đo có hình, tự báo đạt hay không; dung sai, hỏi đáp.</span><b class="go">Mở Nghiệm thu ống →</b></button>
    <button class="cd" data-a="tc"><svg viewBox="0 0 48 48" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="24" cy="24" r="18"/><circle cx="24" cy="24" r="6.5"/><path d="M24 11.5h.01M24 36.5h.01M11.5 24h.01M36.5 24h.01"/></svg>
      <h2>Tra mặt bích, nozzle</h2><span>Tra tiêu chuẩn 1.2 — gõ chữ dập, tên bích hay mác thép là biết ngay; ảnh các kiểu bích và kiểu mặt; mặt bích Class 150 đến 600, đo bích ra cỡ và class, 18 kiểu nozzle kèm điểm QC cần kiểm, tính cắt ống cổ nozzle, olet, gioăng, áp suất theo nhiệt độ.</span><b class="go">Mở Tra tiêu chuẩn →</b></button>
    <button class="cd" data-a="pdf"><svg viewBox="0 0 48 48" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 6h17l9 9v27H12z"/><path d="M29 6v9h9"/><path d="M18 26h12M18 33h12M18 19h6"/></svg>
      <h2>Gộp, tách, đóng dấu PDF</h2><span>PDF xưởng 1.0 — nạp nhiều PDF và ảnh, kéo thả sắp lại trang, xoay, xoá, nhân đôi; gộp thành một hồ sơ hoặc tách từng trang; đóng dấu chữ tiếng Việt (ĐÃ KIỂM, ACC…) và đánh số trang; lấy chữ của trang. File không rời khỏi máy.</span><b class="go">Mở PDF xưởng →</b></button>
    <button class="cd" data-a="k3d"><svg viewBox="0 0 48 48" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M24 6l16 9v18L24 42 8 33V15z"/><path d="M24 24l16-9M24 24v18M24 24L8 15"/></svg>
      <h2>Dựng khối 3D, xuất STEP</h2><span>Khối 3D xưởng 1.0 — nhập kích thước là dựng khối đặc cấu kiện (thân có nhánh, nón lệch tâm, co vát, vuông ra tròn, ống có họng chờ…), xoay xem, xuất STEP / STL / GLB, bản vẽ hình chiếu. Dùng bộ máy Sculta, giấy phép GPL-3.0.</span><b class="go">Mở Khối 3D →</b></button>
    <button class="cd" data-a="ds"><svg viewBox="0 0 48 48" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="8" y="6" width="32" height="36" rx="3"/><path d="M15 16h18M15 24h18M15 32h11"/></svg>
      <h2>Dung sai &amp; tiêu chuẩn</h2><span>Nhập số đo, báo đạt hay không.</span><b class="go">Mở Dung sai &amp; tiêu chuẩn →</b></button>
    <button class="cd" data-a="kx"><svg viewBox="0 0 48 48" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="8" y="6" width="32" height="36" rx="3"/><path d="M15 16h18M15 24h18M15 32h11"/></svg>
      <h2>Bản vẽ khai triển</h2><span>17 bài khai triển, xuất tờ A3 có bảng cung để lấy dấu.</span><b class="go">Mở Bản vẽ khai triển →</b></button>
    <button class="cd" data-a="pl"><svg viewBox="0 0 48 48" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="8" y="6" width="32" height="36" rx="3"/><path d="M15 16h18M15 24h18M15 32h11"/></svg>
      <h2>Phiếu lỗi</h2><span>Khoanh lỗi trên ảnh, theo dõi tới khi đóng.</span><b class="go">Mở Phiếu lỗi →</b></button>
    <button class="cd" data-a="ck"><svg viewBox="0 0 48 48" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="8" y="6" width="32" height="36" rx="3"/><path d="M15 16h18M15 24h18M15 32h11"/></svg>
      <h2>Cơ khí máy</h2><span>21 bài: gia công lỗ, lắp ghép, ren, vòng bi, căn trục.</span><b class="go">Mở Cơ khí máy →</b></button>
    <button class="cd" data-a="kh1"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M15 3l4 4-9 9-4-4z"/><path d="M6 12l-2 6M3 21h18"/></svg>
      <h2>Kỹ thuật hàn</h2><span>Kiểm thông số theo WPS, nhiệt lượng, nung trước, đọc ký hiệu, mã que, chứng chỉ thợ, co ngót.</span><b class="go">Mở</b></button>
    <button class="cd" data-a="kh2"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 5v14M20 5v14M4 12h16M7 9l-3 3 3 3M17 9l3 3-3 3"/></svg>
      <h2>Đo kích thước</h2><span>Hai đường chéo, cong, xoắn, phẳng, bán kính lốc, cao độ, bù nhiệt, cộng dồn dung sai.</span><b class="go">Mở</b></button>
    <button class="cd" data-a="kh3"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 4h13v6H4zM17 7h3v5h-8v3"/><path d="M10 15h4v6h-4z"/></svg>
      <h2>Sơn</h2><span>Cấp làm sạch, nhám, điểm sương, màng ướt, DFT, lượng sơn, giờ sơn lớp kế, lỗ kim, bám dính.</span><b class="go">Mở</b></button>
    <button class="cd" data-a="kh4"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 17h18M5 17v-4h5v4M9 13l6-8"/><path d="M15 9a4 4 0 0 1 4 4M15 5a8 8 0 0 1 6 5"/></svg>
      <h2>NDE</h2><span>Chọn RT, UT, MT, PT; tỉ lệ kiểm, Ug, IQI, số phim, định vị lỗi UT, tỉ lệ sửa theo thợ.</span><b class="go">Mở</b></button>
    <button class="cd" data-a="kh5"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 8l9-4 9 4v9l-9 4-9-4z"/><path d="M3 8l9 4 9-4M12 12v9"/></svg>
      <h2>Đóng hàng</h2><span>Packing list, shipping mark, xếp xe và container, trọng tâm, dây cẩu, chằng buộc, kê gỗ.</span><b class="go">Mở</b></button>
    <button class="cd" data-a="dc"><svg viewBox="0 0 48 48" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="8" y="6" width="32" height="36" rx="3"/><path d="M15 16h18M15 24h18M15 32h11"/></svg>
      <h2>Dụng cụ đo QC</h2><span>Tập đọc thước, chọn dụng cụ, sổ hiệu chuẩn.</span><b class="go">Mở Dụng cụ đo QC →</b></button>
    <button class="cd" data-a="kh"><svg viewBox="0 0 48 48" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="8" y="6" width="32" height="36" rx="3"/><path d="M15 16h18M15 24h18M15 32h11"/></svg>
      <h2>Kiểm mối hàn</h2><span>Nhập số đo, báo ACCEPT hay không.</span><b class="go">Mở Kiểm mối hàn →</b></button>
    <button class="cd" data-a="bh"><svg viewBox="0 0 48 48" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="8" y="6" width="32" height="36" rx="3"/><path d="M15 16h18M15 24h18M15 32h11"/></svg>
      <h2>Bài học lỗi</h2><span>Lỗi hàn, kích thước hay gặp và cách tránh.</span><b class="go">Mở Bài học lỗi →</b></button>
  </div>
  <div class="foot">Mỗi công cụ giữ nguyên việc đang làm khi anh chuyển qua lại bằng thanh trên cùng. Kết quả tính là hình học lý thuyết — kiểm lại trước khi cắt thép.</div>
</div></div>
__DATA__
<script>
"use strict";
(function(){ const st=document.getElementById('stage'), fr={};
  const home=document.getElementById('home');
  function open(a){ document.querySelectorAll('.tb').forEach(b=>b.setAttribute('aria-selected',b.dataset.a===a));
    if(a==='home'){ for(const k in fr) fr[k].style.display='none'; home.style.display='block'; return; }
    home.style.display='none';
    if(!fr[a]){ const b64=document.getElementById('src_'+a).textContent, bin=atob(b64), u=new Uint8Array(bin.length); for(let i=0;i<bin.length;i++) u[i]=bin.charCodeAt(i);
      const f=document.createElement('iframe'); f.title=document.querySelector('.tb[data-a="'+a+'"]').textContent; f.setAttribute('allow','clipboard-read; clipboard-write');
      f.srcdoc=new TextDecoder('utf-8').decode(u); st.appendChild(f); fr[a]=f; }
    for(const k in fr) fr[k].style.display=(k===a)?'block':'none';
    setTimeout(()=>{ try{ fr[a].contentWindow.focus(); fr[a].contentWindow.dispatchEvent(new Event('resize')); }catch(e){} },60); }
  document.querySelector('.bar').addEventListener('click',e=>{ const b=e.target.closest('.tb'); if(b) open(b.dataset.a); });
  home.addEventListener('click',e=>{ const b=e.target.closest('.cd'); if(b) open(b.dataset.a); });
  open('home'); window.__bct={open,fr};
})();
</script></body></html>'''.replace('__TABS__',tabs).replace('__DATA__',data)
io.open('ban-gop/Bo-Cong-Cu-QC.html','w',encoding='utf-8').write(html); print(len(html))
