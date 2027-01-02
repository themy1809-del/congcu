using System.IO;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;
using System.Windows.Media.Imaging;
namespace SketchQC;

/// <summary>Tự chạy thử trên máy dựng (GitHub): mở dự án giả, xem, xoá điểm, hoàn tác, đo thêm, chụp từng màn hình. Mã thoát 0 = đạt.</summary>
static class TuThu
{
    public static async Task Chay(string pkl, string ketQua, string anh)
    {
        try
        {
            Application.Current.ShutdownMode = ShutdownMode.OnExplicitShutdown; Directory.CreateDirectory(anh); var trong = new MainWindow(new Kho()); trong.Show(); await Task.Delay(1500); Chup(trong, anh, "1_mo_dau"); trong.Close();
            var d = new DuAn { Ten = "Du an thu", Pkl = pkl, KetQua = ketQua, Ga = Path.Combine(Path.GetDirectoryName(pkl)!, "ban_ve", "GA_gia.dxf"), MatCat = { Path.Combine(Path.GetDirectoryName(pkl)!, "ban_ve", "MAT_CAT_gia.dxf"), Path.Combine(Path.GetDirectoryName(pkl)!, "ban_ve", "FLASH_BELL_gia.dxf") } }; var k = new Kho { Ds = { d }, Cuoi = d.Ten }; var w = new MainWindow(k); w.Show();
            var ds = (ListBox)w.FindName("dsSection"); await Cho(() => ds.Items.Count > 0, "danh sách section"); Chup(w, anh, "2_danh_sach");
            ds.SelectedItem = ds.Items.Cast<DongSection>().First(x => x.Ten == "SECTION 1"); var diem = (ListBox)w.FindName("dsDiem"); await Cho(() => diem.Items.Count > 0, "sketch"); await Task.Delay(600); Chup(w, anh, "3_xem");
            string[] Ten() => diem.Items.Cast<DongDiem>().Select(x => x.Ten).ToArray(); int n = Ten().Length; var ban = (Ban)w.FindName("ban");
            ((RadioButton)((Panel)w.FindName("pTo")).Children[2]).IsChecked = true; await Task.Delay(300); diem.SelectedItem = diem.Items.Cast<DongDiem>().First(x => x.Ten == "A19"); await Task.Delay(300); Chup(w, anh, "4_chon_diem");
            string so20 = diem.Items.Cast<DongDiem>().First(x => x.Ten == "A20").So; await w.XoaNgay(); await Task.Delay(300); Dung(Ten().Length == n - 1, "xoá A19"); Dung(diem.Items.Cast<DongDiem>().First(x => x.Ten == "A19").So == so20, "A20 dồn lên A19"); Chup(w, anh, "5_xoa_don_so");
            await w.HoanTacNgay(); Dung(Ten().Length == n, "hoàn tác");
            ban.DoThem("thang"); var P = ban.DiemBat.Where(p => { var m = ban.ManHinh(p); return m.X > 60 && m.Y > 60 && m.X < ban.ActualWidth - 60 && m.Y < ban.ActualHeight - 60; }).OrderBy(p => p.X + p.Y).ToList(); Dung(P.Count > 1, "có điểm để bắt");
            ban.Bam(ban.ManHinh(P[0])); ban.Bam(ban.ManHinh(P[^1])); await Task.Delay(200); Chup(w, anh, "6_dang_do"); ban.Bam(new((ban.ManHinh(P[0]).X + ban.ManHinh(P[^1]).X) / 2, (ban.ManHinh(P[0]).Y + ban.ManHinh(P[^1]).Y) / 2));
            await Cho(() => Ten().Length == n + 1, "đo thêm"); await Task.Delay(300); Chup(w, anh, "7_do_them"); double that = (P[0] - P[^1]).Length; var moi = diem.Items.Cast<DongDiem>().First(x => x.Ten == "A23"); Dung(moi.So == Math.Floor(that + 0.5).ToString("0"), $"số đo thêm {moi.So} đúng {that}");
            var nut = (Button)w.FindName("nutDung");      // dựng thật từ bản vẽ: section 3 thân ống, section 4 có flash bell
            foreach (var (ten, diemCuoi, so) in new[] { ("SECTION 3", "A11", "3000"), ("SECTION 4", "A27", "4602") })
            {
                ds.SelectedItem = ds.Items.Cast<DongSection>().First(x => x.Ten == ten); await Task.Delay(300); Dung(nut.IsEnabled, "nút dựng bật"); nut.RaiseEvent(new RoutedEventArgs(System.Windows.Controls.Primitives.ButtonBase.ClickEvent));
                await Cho(() => ds.Items.Cast<DongSection>().First(x => x.Ten == ten) is { Tt: "dat" or "soat" or "dung" } && nut.IsEnabled, "dựng " + ten); var q = ds.Items.Cast<DongSection>().First(x => x.Ten == ten); Dung(q.Tt == "dat", $"{ten} phải đạt: {q.Tt} {q.Loi}");
                await Cho(() => diem.Items.Cast<DongDiem>().Any(x => x.Ten == diemCuoi), "hiện " + ten); await Task.Delay(600); Dung(diem.Items.Cast<DongDiem>().First(x => x.Ten == diemCuoi).So == so, $"{ten} {diemCuoi} = {so}"); Chup(w, anh, "dung_" + ten.Replace(' ', '_'));
            }
            ((RadioButton)w.FindName("tabKiem")).IsChecked = true; await Task.Delay(200); Chup(w, anh, "8_kiem_cheo");
            var h = new DuAnWindow(d, false, Array.Empty<string>()) { WindowStartupLocation = WindowStartupLocation.CenterScreen }; h.Show(); await Task.Delay(300); Chup(h, anh, "9_du_an"); h.Close(); w.Close();
            File.WriteAllText(Path.Combine(anh, "ket_qua.txt"), "DAT"); Environment.Exit(0);
        }
        catch (Exception e) { File.WriteAllText(Path.Combine(anh, "ket_qua.txt"), e.ToString()); Environment.Exit(1); }
    }
    static void Dung(bool b, string s) { if (!b) throw new InvalidOperationException("TRƯỢT: " + s); }
    static async Task Cho(Func<bool> f, string s) { for (int i = 0; i < 300; i++) { if (f()) return; await Task.Delay(200); } throw new TimeoutException("TRƯỢT, chờ quá lâu: " + s); }
    static void Chup(Window w, string d, string ten)
    {
        w.UpdateLayout(); var r = (FrameworkElement)w.Content; var v = new DrawingVisual(); using (var c = v.RenderOpen()) { var o = new Rect(0, 0, r.ActualWidth, r.ActualHeight); c.DrawRectangle(w.Background, null, o); c.DrawRectangle(new VisualBrush(r) { Stretch = Stretch.None, AlignmentX = AlignmentX.Left, AlignmentY = AlignmentY.Top }, null, o); }
        var b = new RenderTargetBitmap((int)r.ActualWidth, (int)r.ActualHeight, 96, 96, PixelFormats.Pbgra32); b.Render(v); var p = new PngBitmapEncoder(); p.Frames.Add(BitmapFrame.Create(b)); using var f = File.Create(Path.Combine(d, ten + ".png")); p.Save(f);
    }
}
