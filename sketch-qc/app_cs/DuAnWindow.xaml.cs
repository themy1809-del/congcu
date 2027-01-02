using System.IO;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;
using Microsoft.Win32;
namespace SketchQC;

public partial class DuAnWindow : Window
{
    readonly DuAn d; readonly HashSet<string> trung; readonly Dictionary<string, TextBox> o = new();
    const string Ve = "Bản vẽ DXF, DWG|*.dxf;*.dwg", Bang = "Excel|*.xlsx";
    public DuAnWindow(DuAn d, bool moi, IEnumerable<string> ten)
    {
        InitializeComponent(); this.d = d; trung = ten.ToHashSet(StringComparer.CurrentCultureIgnoreCase); Title = moi ? "Thêm dự án" : "Bản vẽ nạp của " + d.Ten; oTen.Text = d.Ten;
        O("pkl", "Checklist hoặc PKL (Excel)", "", d.Pkl, Bang); O("ga", "Bản vẽ GA", "Cần cho section thân ống.", d.Ga, Ve); O("cat", "Các tờ mặt cắt", "Chọn được nhiều tờ một lúc. Nạp cả tờ có hình nhìn thẳng vào miệng nhánh nếu có.", string.Join("; ", d.MatCat), Ve, true);
        O("noz", "Nozzle schedule (không bắt buộc)", "", d.Nozzle, Bang); O("ra", "Thư mục lưu kết quả", "", d.KetQua, "");
        Loaded += (_, _) => { if (moi) oTen.Focus(); };
    }
    void O(string k, string nhan, string phu, string v, string loai, bool nhieu = false)
    {
        pO.Children.Add(new TextBlock { Text = nhan }); if (phu != "") pO.Children.Add(new TextBlock { Text = phu, FontSize = 12, TextWrapping = TextWrapping.Wrap, Foreground = (Brush)FindResource("Mo") });
        var g = new DockPanel { Margin = new(0, 4, 0, 14) }; var b = new Button { Content = "Chọn", Margin = new(8, 0, 0, 0) }; DockPanel.SetDock(b, Dock.Right); var t = o[k] = new TextBox { Text = v }; System.Windows.Automation.AutomationProperties.SetName(t, nhan); g.Children.Add(b); g.Children.Add(t); pO.Children.Add(g);
        b.Click += (_, _) =>
        {
            if (loai == "") { var f = new OpenFolderDialog { Title = nhan }; if (f.ShowDialog(this) == true) t.Text = f.FolderName; }
            else { var f = new OpenFileDialog { Title = nhan, Filter = loai, Multiselect = nhieu }; if (f.ShowDialog(this) == true) t.Text = string.Join("; ", f.FileNames); }
        };
    }
    static List<string> Tach(string s) => s.Split(';', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries).Select(x => x.Trim('"')).ToList();
    void Luu(object s, RoutedEventArgs e)
    {
        string g(string k) => o[k].Text.Trim().Trim('"'); var cat = Tach(g("cat")); string ten = oTen.Text.Trim();
        var thieu = new[] { g("pkl"), g("ga"), g("noz") }.Concat(cat).Where(f => f != "" && !File.Exists(f)).Select(Path.GetFileName).ToList();
        string loi = ten == "" ? "Nhập tên dự án." : trung.Contains(ten) ? "Đã có dự án tên này, đặt tên khác." : g("pkl") == "" ? "Chọn file checklist." : cat.Count == 0 ? "Chọn ít nhất một tờ mặt cắt." : g("ra") == "" ? "Chọn thư mục lưu kết quả." : thieu.Count > 0 ? "Không thấy file: " + string.Join(", ", thieu) : "";
        if (loi != "") { tLoi.Text = loi; return; }
        (d.Ten, d.Pkl, d.Ga, d.MatCat, d.Nozzle, d.KetQua) = (ten, g("pkl"), g("ga"), cat, g("noz"), g("ra")); DialogResult = true;
    }
}
