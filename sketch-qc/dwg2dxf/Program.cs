// Đổi DWG → DXF bằng thư viện mã nguồn mở ACadSharp (MIT, https://github.com/DomCR/ACadSharp). File gốc chỉ đọc.
// Mã thoát: 0 = xong; 2 = có đối tượng HÌNH bị bỏ qua (app sẽ không dùng kết quả, tránh mất nét); 1 = lỗi.
using ACadSharp.IO;
var bo = new SortedDictionary<string, int>();
void N(object s, NotificationEventArgs e) { if (e.NotificationType == NotificationType.None) return; var m = e.Message ?? ""; if (m.Length > 160) m = m.Substring(0, 160); bo[e.NotificationType + ": " + m] = bo.GetValueOrDefault(e.NotificationType + ": " + m) + 1; }
try
{
    var doc = DwgReader.Read(args[0], N);
    using (var w = new DxfWriter(args[1], doc, false)) { w.OnNotification += N; w.Write(); }
    // đối tượng không phải hình (kiểu hiển thị, từ điển, bảng kiểu) bỏ qua được
    bool hinh = bo.Keys.Any(k => k.StartsWith("Error") || (k.Contains("Entit", StringComparison.OrdinalIgnoreCase) && !k.Contains("NonGraphical", StringComparison.OrdinalIgnoreCase)));
    foreach (var k in bo) Console.WriteLine($"{k.Value} {k.Key}");
    return hinh ? 2 : 0;
}
catch (Exception ex) { Console.Error.WriteLine(ex.GetType().Name + ": " + ex.Message); return 1; }
