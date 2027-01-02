using System.Diagnostics;
using System.IO;
using System.Text.Json.Nodes;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows.Media;
namespace SketchQC;

public record DongSection(string Ten, string Tt, string Loai, double? Cao, double? Od, string Loi)
{
    public string TrangThai => Tt switch { "dat" => "Đạt", "soat" => "Cần soát", "dung" => "Dừng", "dang" => "Đang dựng", _ => "Chưa dựng" };
    public Brush Mau => (Brush)new BrushConverter().ConvertFromString(Tt switch { "dat" => "#8FD3A9", "soat" => "#F0C070", "dung" => "#F2A097", "dang" => "#FFFFFF", _ => "#8FABB1" })!;
    public string Phu => Tt == "dung" ? Loi : Cao is { } c ? $"{Loai}, cao {c:0}" + (Od is { } o ? $", OD {o:0}" : "") : Loai;
}
public record DongDiem(string Ten, string MoTa, string So, bool Xoa);

public partial class MainWindow : Window
{
    readonly Kho kho; readonly May tinh, hinh;      // tinh: dựng section (lâu); hinh: xem và sửa, không phải chờ bên kia
    readonly List<DongSection> ds = new(); JsonNode? dang; string loc = "", nutViec = ""; bool dangDung, imLang; int lan;
    DuAn? Da => cbDuAn.SelectedItem as DuAn;

    public MainWindow(Kho? k = null)
    {
        InitializeComponent(); kho = k ?? Kho.Doc(); tinh = new(); hinh = new();
        tinh.SuKien += n => Dispatcher.BeginInvoke(() => SuKien(n)); hinh.SuKien += n => Dispatcher.BeginInvoke(() => SuKien(n));
        foreach (var m in new[] { tinh, hinh }) m.Chet += s => Dispatcher.BeginInvoke(() => { Ghi(s); Bao("Bộ tính đã dừng. Đóng và mở lại app. Chi tiết trong Nhật ký."); });
        ban.Chon += t => { dsDiem.SelectedItem = dsDiem.Items.Cast<DongDiem>().FirstOrDefault(d => d.Ten == t); if (dsDiem.SelectedItem != null) dsDiem.ScrollIntoView(dsDiem.SelectedItem); };
        ban.Nhac += s => { tNhac.Text = s; oNhac.Visibility = s == "" ? Visibility.Collapsed : Visibility.Visible; };
        ban.DoXong += async (kieu, a, b, vt) => await Sua(new() { ["them"] = new JsonArray(new JsonObject { ["kieu"] = kieu, ["p1"] = Cap(a), ["p2"] = Cap(b), ["vt"] = Cap(vt) }) });
        Closed += (_, _) => { tinh.Dispose(); hinh.Dispose(); };
        Loaded += async (_, _) => { NapDuAn(kho.Cuoi); if (Da == null) ManTrong(); await Task.CompletedTask; };
        VeLoc(); HienChiTiet();
    }
    static JsonArray Cap(Point p) => new(p.X, p.Y);

    // ------------------------------------------------------------ dự án
    void NapDuAn(string ten) { imLang = true; cbDuAn.ItemsSource = null; cbDuAn.ItemsSource = kho.Ds; imLang = false; cbDuAn.SelectedItem = kho.Ds.FirstOrDefault(d => d.Ten == ten) ?? kho.Ds.FirstOrDefault(); nutSuaDa.IsEnabled = Da != null; }
    async void DoiDuAn(object s, SelectionChangedEventArgs e) { if (!imLang && Da != null) await MoDuAn(); }
    public async Task<bool> MoDuAn()
    {
        if (Da is not { } d) return false;
        ds.Clear(); dang = null; HienSection(); HienChiTiet(); Bao("Đang đọc checklist...");
        try
        {
            var t = tinh.Goi("nap", d.Lenh()); var r = await hinh.Goi("nap", d.Lenh()); await t; if (Da != d) return false;
            ds.AddRange(r!["section"]!.AsArray().Select(x => Dong(x!))); kho.Cuoi = d.Ten; kho.Ghi(); Bao($"{ds.Count} section trong checklist."); HienSection(); ManTrong(); return true;
        }
        catch (InvalidOperationException ex) { Bao("Chưa mở được dự án: " + ex.Message); ManTrong("Chưa mở được dự án", ex.Message, "Sửa bản vẽ nạp", "sua"); return false; }
    }
    void ThemDuAn(object s, RoutedEventArgs e) => HopDuAn(new DuAn(), true);
    void SuaDuAn(object s, RoutedEventArgs e) { if (Da != null) HopDuAn(Da, false); }
    void HopDuAn(DuAn d, bool moi)
    {
        if (dangDung) { Bao("Đang dựng section, xong rồi hãy đổi bản vẽ nạp."); return; }
        var w = new DuAnWindow(d, moi, kho.Ds.Where(x => x != d).Select(x => x.Ten)) { Owner = this }; if (w.ShowDialog() != true) return;
        if (moi) kho.Ds.Add(d); kho.Ghi(); var cu = Da; NapDuAn(d.Ten); if (cu == Da) _ = MoDuAn();
    }
    static DongSection Dong(JsonNode x) => new(x["ten"]!.GetValue<string>(), x["tt"]!.GetValue<string>(), x["loai"]?.GetValue<string>() ?? "", x["cao"]?.GetValue<double>(), x["od"]?.GetValue<double>(), x["loi"]?.GetValue<string>() ?? "");

    // ------------------------------------------------------------ danh sách
    void VeLoc()
    {
        foreach (var (k, t) in new[] { ("", "Tất cả"), ("dat", "Đạt"), ("soat", "Cần soát"), ("dung", "Dừng"), ("chua", "Chưa dựng") })
        { var r = new RadioButton { Content = t, Tag = k, GroupName = "loc", Style = (Style)FindResource("Loc"), IsChecked = k == "" }; r.Checked += (_, _) => { loc = k; HienSection(); }; pLoc.Children.Add(r); }
    }
    void LocLai(object s, TextChangedEventArgs e) => HienSection();
    void HienSection()
    {
        var giu = dsSection.SelectedItems.Cast<DongSection>().Select(x => x.Ten).ToHashSet(); string t = oTim.Text.Trim().ToUpperInvariant().Replace("SECTION", "").Trim(); imLang = true;
        dsSection.ItemsSource = ds.Where(x => (loc == "" || x.Tt == loc) && (t == "" || x.Ten.Replace("SECTION", "").Trim().StartsWith(t))).ToList();
        foreach (DongSection x in dsSection.Items) if (giu.Contains(x.Ten)) dsSection.SelectedItems.Add(x);
        imLang = false; foreach (RadioButton r in pLoc.Children) { var k = (string)r.Tag; int n = ds.Count(x => k == "" || x.Tt == k); r.Content = r.Content.ToString()!.Split(" (")[0] + (ds.Count > 0 ? $" ({n})" : ""); }
        NutDung();
    }
    void NutDung() { int n = dsSection.SelectedItems.Count; nutDung.IsEnabled = n > 0 && !dangDung; nutDung.Content = dangDung ? "Đang dựng..." : n > 1 ? $"Dựng {n} section đã chọn" : n == 1 ? ((DongSection)dsSection.SelectedItem).Tt == "chua" ? "Dựng section này" : "Dựng lại section này" : "Chọn section để dựng"; }
    async void ChonSection(object s, SelectionChangedEventArgs e) { if (imLang) return; NutDung(); if (dsSection.SelectedItems.Count == 1) await Xem(((DongSection)dsSection.SelectedItem).Ten); }
    void DungDup(object s, MouseButtonEventArgs e) { if (nutDung.IsEnabled && dsSection.SelectedItem is DongSection { Tt: "chua" }) Dung(s, e); }

    async void Dung(object s, RoutedEventArgs e) => await DungNgay(dsSection.SelectedItems.Cast<DongSection>().Select(x => x.Ten).ToArray());
    public async Task DungNgay(string[] chon)
    {
        if (chon.Length == 0 || dangDung) return; dangDung = true; NutDung(); thanh.Visibility = Visibility.Visible; thanh.IsIndeterminate = true; tTienDo.Text = "Đang đọc bản vẽ. Lần đầu có thể mất vài phút."; cbDuAn.IsEnabled = false;
        try { await tinh.Goi("dung", new() { ["section"] = new JsonArray(chon.Select(x => (JsonNode)x!).ToArray()) }); var k = ds.Where(x => chon.Contains(x.Ten)).ToList(); Bao($"Xong {chon.Length} section: {k.Count(x => x.Tt == "dat")} đạt, {k.Count(x => x.Tt == "soat")} cần soát, {k.Count(x => x.Tt == "dung")} dừng."); }
        catch (InvalidOperationException ex) { Bao("Chưa dựng được: " + ex.Message); }
        dangDung = false; thanh.Visibility = Visibility.Collapsed; thanh.IsIndeterminate = false; tTienDo.Text = ""; cbDuAn.IsEnabled = true; HienSection();
        if (dsSection.SelectedItem is DongSection d) await Xem(d.Ten);
    }
    void SuKien(JsonNode n)
    {
        if (n["su_kien"]!.GetValue<string>() == "nhat_ky") { var c = n["chu"]!.GetValue<string>(); Ghi(c); if (dangDung && c.StartsWith("Đang đọc")) tTienDo.Text = c; return; }
        var x = Dong(n); int i = ds.FindIndex(q => q.Ten == x.Ten); if (i >= 0) ds[i] = x; int thu = n["thu"]!.GetValue<int>(), tong = n["tong"]!.GetValue<int>();
        if (x.Tt == "dang") { tTienDo.Text = $"Đang dựng {x.Ten} ({thu}/{tong})"; if (tong > 1) { thanh.IsIndeterminate = false; thanh.Maximum = tong; thanh.Value = thu - 1; } }
        HienSection();
    }

    // ------------------------------------------------------------ xem và sửa
    public async Task Xem(string ten)
    {
        int l = ++lan; var x = ds.FirstOrDefault(d => d.Ten == ten); if (x == null) return;
        if (x.Tt is "chua" or "dang" or "dung") { dang = null; HienChiTiet(); tTen.Text = ten; ManTrong(); return; }
        try { var r = await hinh.Goi("xem", new() { ["section"] = ten }); if (l == lan) Hien(r!, true); }
        catch (InvalidOperationException ex) { dang = null; HienChiTiet(); tTen.Text = ten; ManTrong("Chưa mở được sketch", ex.Message, "Dựng lại section này", "dung"); }
    }
    void Hien(JsonNode r, bool veLai)
    {
        dang = r; pTrong.Visibility = Visibility.Collapsed; ban.Nap(r["net"]?.AsArray()); var x = ds.FirstOrDefault(d => d.Ten == (string)r["section"]!); tTen.Text = (string)r["section"]!; tPhu.Text = x?.Phu ?? "";
        int cu = Math.Max(0, pTo.Children.Cast<RadioButton>().ToList().FindIndex(b => b.IsChecked == true)); pTo.Children.Clear();
        foreach (var t in r["to"]!.AsArray())
        {
            var b = t!["box"]!.AsArray().Select(z => z!.GetValue<double>()).ToArray(); var v = new Rect(new Point(b[0], b[1]), new Point(b[2], b[3]));
            var n = new RadioButton { Content = Hoa((string)t["ten"]!), GroupName = "to", Style = (Style)FindResource("Tab"), ToolTip = (string?)t["phu"] }; n.Checked += (_, _) => ban.Nhin(v); pTo.Children.Add(n);
        }
        if (pTo.Children.Count > 0) ((RadioButton)pTo.Children[veLai ? 0 : Math.Min(cu, pTo.Children.Count - 1)]).IsChecked = true;
        HienChiTiet();
    }
    static readonly string[] GiuHoa = { "BOTTOM", "TOP", "PLUMB", "LEVEL", "SECTION", "ELEVATION", "A", "B" };
    static string Hoa(string s) { var t = s.Split(' ').Select(w => GiuHoa.Contains(w) ? w : w.ToLowerInvariant()).ToArray(); if (t[0].Length > 0) t[0] = char.ToUpper(t[0][0]) + t[0][1..]; return string.Join(' ', t); }
    static (int, int) ThuTu(string ten) => ("APL".IndexOf(ten[0]), int.TryParse(ten[1..], out var n) ? n : 0);
    void HienChiTiet()
    {
        bool co = dang != null; if (!co) { ban.Nap(null); pTo.Children.Clear(); tTen.Text = ""; tPhu.Text = ""; }
        dsDiem.ItemsSource = dang?["diem"]?.AsArray().Select(d => new DongDiem((string)d!["ten"]!, (string?)d["mota"] ?? "", d["so"]?.GetValue<double>().ToString("0") ?? "", d["xoa"]!.GetValue<bool>())).OrderBy(d => ThuTu(d.Ten)).ToList();
        pMo.IsEnabled = co; oSua.IsEnabled = co && dang!["sua_duoc"]!.GetValue<bool>(); nutHoan.IsEnabled = co && dang!["sua"]!.GetValue<bool>(); nutXoa.IsEnabled = false;
        tSua.Text = co && !oSua.IsEnabled ? "Sketch này dựng bằng bản cũ. Dựng lại section để sửa được." : "A1 đến A18 là điểm cố định. Xoá điểm khác thì số phía sau tự dồn lên."; VeChu();
    }
    void VeChu()
    {
        if (pChu == null) return; pChu.Children.Clear(); if (dang == null) return;
        void T(string s, string mau = "Muc", double co = 13, bool dam = false, double tren = 0) => pChu.Children.Add(new TextBlock { Text = s, TextWrapping = TextWrapping.Wrap, Foreground = (Brush)FindResource(mau), FontSize = co, FontWeight = dam ? FontWeights.SemiBold : FontWeights.Normal, Margin = new(0, tren, 0, 0) });
        if (tabKiem.IsChecked == true)
        {
            var k = dang["kiem"]!.AsArray().OrderBy(e => e!["ok"] is { } o ? o.GetValue<bool>() ? 2 : 0 : 1).ToList(); if (k.Count == 0) T("Section này chưa có mục kiểm chéo.", "Mo");
            foreach (var e in k)
            {
                bool? ok = e!["ok"]?.GetValue<bool>(); T((string)e["name"]!, "Muc", 13, true, 12); T(ok == true ? "Khớp" : ok == false ? "Lệch, QC phải soát" : "Chưa có nguồn thứ hai để so", ok == true ? "Dat" : ok == false ? "Dung" : "Soat", 12);
                T($"{e["value"]} ({e["source"]})" + (e["check_value"] is { } c ? $"\n{c} ({e["check"]})" : ""), "Mo", 12); if ((string?)e["note"] is { Length: > 0 } g) T(g, "Muc", 12, false, 2);
            }
            foreach (var c in dang["canhbao"]!.AsArray()) T((string)c!, "Soat", 12, false, 12);
        }
        if (tabBuoc.IsChecked == true) foreach (var b in dang["buoc"]!.AsArray()) T((string)b!, "Muc", 12, false, 8);
    }
    void DoiTab(object s, RoutedEventArgs e) { if (oChu == null) return; bool d = tabDiem.IsChecked == true; dsDiem.Visibility = oSua.Visibility = d ? Visibility.Visible : Visibility.Collapsed; oChu.Visibility = d ? Visibility.Collapsed : Visibility.Visible; VeChu(); }
    void ChonDiem(object s, SelectionChangedEventArgs e) { var d = dsDiem.SelectedItem as DongDiem; ban.DangChon = d?.Ten; if (d != null) ban.NhinDiem(d.Ten); nutXoa.IsEnabled = d?.Xoa == true; nutXoa.Content = d != null ? $"Xoá {d.Ten}" : "Xoá điểm"; }
    void DoThem(object s, RoutedEventArgs e) => ban.DoThem((string)((Button)s).Tag);
    async void XoaDiem(object s, RoutedEventArgs e) => await XoaNgay();
    public async Task XoaNgay() { if (dsDiem.SelectedItem is DongDiem { Xoa: true } d) await Sua(new() { ["xoa"] = new JsonArray(d.Ten) }); }
    public async Task Sua(JsonObject k)
    {
        if (dang == null) return; int l = ++lan; var ten = (string)dang["section"]!; k["section"] = ten; oSua.IsEnabled = false; Bao("Đang sửa và in lại PDF...");
        try
        {
            var r = await hinh.Goi("sua", k); if (l == lan) Hien(r!, false); var doi = r!["doi"]!.AsObject(); var moi = r["moi"]!.AsArray().Select(x => (string)x!).ToList();
            Bao((moi.Count > 0 ? "Đã thêm " + string.Join(", ", moi) + "." : "Đã xoá.") + (doi.Count > 0 ? " Đổi số: " + string.Join(", ", doi.Take(8).Select(x => $"{x.Key} thành {x.Value}")) + (doi.Count > 8 ? "..." : ".") : "") + " PDF, DXF và phiếu đã cập nhật.");
            if (moi.Count > 0) dsDiem.SelectedItem = dsDiem.Items.Cast<DongDiem>().FirstOrDefault(d => d.Ten == moi[0]);
        }
        catch (InvalidOperationException ex) { oSua.IsEnabled = true; Bao("Chưa sửa được: " + ex.Message); }
    }
    async void HoanTac(object s, RoutedEventArgs e) => await HoanTacNgay();
    public async Task HoanTacNgay()
    {
        if (dang == null) return; int l = ++lan; oSua.IsEnabled = false; Bao("Đang hoàn tác...");
        try { var r = await hinh.Goi("hoan_tac", new() { ["section"] = (string)dang["section"]! }); if (l == lan) Hien(r!, false); Bao("Đã hoàn tác bước sửa gần nhất."); }
        catch (InvalidOperationException ex) { oSua.IsEnabled = true; Bao("Chưa hoàn tác được: " + ex.Message); }
    }

    // ------------------------------------------------------------ khác
    void ManTrong(string? a = null, string b = "", string nut = "", string viec = "")
    {
        if (dang != null && a == null) return; var x = dsSection.SelectedItem as DongSection;
        if (a == null) (a, b, nut, viec) = kho.Ds.Count == 0 ? ("Bắt đầu với một dự án", "Nạp checklist, bản vẽ GA và các tờ mặt cắt một lần. Lần sau chỉ cần chọn section.", "Thêm dự án", "them")
            : x is { Tt: "dung" } ? ($"{x.Ten} chưa dựng được", x.Loi, "", "") : x is { Tt: "dang" } ? ($"Đang dựng {x.Ten}", "", "", "") : x != null ? ($"{x.Ten} chưa dựng", "App đọc checklist, GA và mặt cắt rồi dựng sketch đo.", "Dựng section này", "dung") : ("Chọn một section ở danh sách bên trái", "Giữ Ctrl để chọn nhiều section và dựng một lượt.", "", "");
        tTrong1.Text = a; tTrong2.Text = b; nutTrong.Content = nut; nutTrong.Visibility = nut == "" ? Visibility.Collapsed : Visibility.Visible; nutViec = viec; pTrong.Visibility = Visibility.Visible;
    }
    void NutTrong(object s, RoutedEventArgs e) { if (nutViec == "them") ThemDuAn(s, e); else if (nutViec == "sua") SuaDuAn(s, e); else Dung(s, e); }
    void MoFile(object s, RoutedEventArgs e)
    {
        if (Da is not { } d || dang == null) return; var mau = (string)((Button)s).Tag; var f = mau == "" ? d.KetQua : Path.Combine(d.KetQua, mau.Replace("*", ((string)dang["section"]!).Replace(' ', '_')));
        if (mau != "" && !File.Exists(f)) { Bao("Chưa có file này. Dựng lại section để tạo."); return; }
        try { Process.Start(new ProcessStartInfo(f) { UseShellExecute = true }); } catch (System.ComponentModel.Win32Exception) { Bao("Máy chưa có phần mềm mở được " + Path.GetFileName(f)); }
    }
    void Phim(object s, KeyEventArgs e)
    {
        if (e.Key == Key.Escape && ban.CheDo != "") { ban.Huy(); e.Handled = true; }
        else if (e.OriginalSource is TextBox) return;
        else if (e.Key == Key.Delete && nutXoa.IsEnabled && oSua.IsEnabled) { XoaDiem(s, e); e.Handled = true; }
        else if (e.Key == Key.Z && Keyboard.Modifiers == ModifierKeys.Control && nutHoan.IsEnabled && oSua.IsEnabled) { HoanTac(s, e); e.Handled = true; }
    }
    void Bao(string s) => tBao.Text = s;
    void Ghi(string s) { if (s.TrimStart().StartsWith("note")) return; tNhatKy.AppendText(s + "\n"); tNhatKy.ScrollToEnd(); }
    void BatNhatKy(object s, RoutedEventArgs e) => oNhatKy.Visibility = oNhatKy.Visibility == Visibility.Visible ? Visibility.Collapsed : Visibility.Visible;
}
