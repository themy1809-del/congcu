using System.Globalization;
using System.Text.Json.Nodes;
using System.Windows;
using System.Windows.Input;
using System.Windows.Media;
namespace SketchQC;

/// <summary>Bàn vẽ: xem sketch 1:1 (mm), lăn chuột phóng to, kéo để dời, bấm chọn điểm đo, đo thêm điểm mới có bắt điểm.</summary>
public sealed class Ban : FrameworkElement
{
    sealed record Chu(Point P, double H, double Goc, bool Giua, string S, bool Dam, string? Ten);
    sealed record Nhom(StreamGeometry G, double Net, bool Tim);
    readonly List<Nhom> nen = new(); readonly List<Chu> chu = new();
    readonly Dictionary<string, List<(Point a, Point b)>> doan = new(); readonly Dictionary<string, StreamGeometry> hinh = new(); readonly Dictionary<string, StreamGeometry> dac = new();
    readonly Dictionary<(int, int), List<Point>> luoi = new(); const double O = 250;
    double tl = 0.05; Vector doi; Point? keo; bool daKeo; string? luot, chon; Rect vung = Rect.Empty;
    public string CheDo { get; private set; } = "";          // "" = xem; thang | ngang | dung = đang đo thêm
    readonly List<Point> diem = new(); Point? bat; Point chuot;
    public event Action<string?>? Chon; public event Action<string, Point, Point, Point>? DoXong; public event Action<string>? Nhac;
    static readonly Brush Muc = B("#1B2529"), Mo = B("#8A9A9E"), So = B("#0B5C7A"), Cam = B("#B9470A"), Nhat = B("#F6E3D8"), Vien = B("#CBD5D7"), Man80 = B("#D8FFFFFF");
    static Brush B(string s) { var b = (Brush)new BrushConverter().ConvertFromString(s)!; b.Freeze(); return b; }
    static readonly Typeface Thuong = new(new FontFamily("Arial"), FontStyles.Normal, FontWeights.Normal, FontStretches.Normal), Dam = new(new FontFamily("Arial"), FontStyles.Normal, FontWeights.Bold, FontStretches.Normal);

    public Ban() { Focusable = true; ClipToBounds = true; SnapsToDevicePixels = true; }

    public string? DangChon { get => chon; set { if (chon == value) return; chon = value; InvalidateVisual(); } }

    public void Nap(JsonArray? net)
    {
        nen.Clear(); chu.Clear(); doan.Clear(); hinh.Clear(); dac.Clear(); luoi.Clear(); chon = luot = null; Huy();
        var gom = new Dictionary<(double, bool), (StreamGeometry g, StreamGeometryContext c)>(); var rieng = new Dictionary<string, (StreamGeometry g, StreamGeometryContext c)>(); var toi = new Dictionary<string, (StreamGeometry g, StreamGeometryContext c)>();
        static (StreamGeometry, StreamGeometryContext) Moi() { var g = new StreamGeometry(); return (g, g.Open()); }
        foreach (var n in net ?? new JsonArray())
        {
            var a = n!.AsArray(); double d(int i) => a[i]!.GetValue<double>(); string? ten = (a[0]!.GetValue<string>() is "L" or "T" ? a[a[0]!.GetValue<string>() == "L" ? 6 : 8] : a[^1])?.GetValue<string>();
            StreamGeometryContext But(double w, bool tim = false)
            {
                if (ten != null) { if (!rieng.TryGetValue(ten, out var r)) rieng[ten] = r = Moi(); return r.c; }
                if (!gom.TryGetValue((w, tim), out var q)) gom[(w, tim)] = q = Moi(); return q.c;
            }
            void Doan(Point p, Point q) { if (ten == null) return; if (!doan.TryGetValue(ten, out var l)) doan[ten] = l = new(); l.Add((p, q)); }
            void Bat(Point p) { if (ten != null) return; var k = ((int)Math.Floor(p.X / O), (int)Math.Floor(p.Y / O)); if (!luoi.TryGetValue(k, out var l)) luoi[k] = l = new(); l.Add(p); }
            switch (a[0]!.GetValue<string>())
            {
                case "L": { Point p = new(d(1), d(2)), q = new(d(3), d(4)); var c = But(d(5), d(7) == 1); c.BeginFigure(p, false, false); c.LineTo(q, true, false); Doan(p, q); Bat(p); Bat(q); break; }
                case "P":
                    {
                        var P = a[1]!.AsArray().Select(x => new Point(x![0]!.GetValue<double>(), x[1]!.GetValue<double>())).ToList(); if (P.Count < 2) break; bool kin = d(2) == 1; var c = But(d(3)); c.BeginFigure(P[0], false, kin);
                        for (int i = 1; i < P.Count; i++) { c.LineTo(P[i], true, false); Doan(P[i - 1], P[i]); }
                        if (kin) Doan(P[^1], P[0]); P.ForEach(Bat); break;
                    }
                case "C":
                    {
                        Point o = new(d(1), d(2)); double r = d(3); var c = But(d(4)); Point p = new(o.X + r, o.Y), q = new(o.X - r, o.Y); c.BeginFigure(p, false, true); c.ArcTo(q, new Size(r, r), 0, false, SweepDirection.Clockwise, true, false); c.ArcTo(p, new Size(r, r), 0, false, SweepDirection.Clockwise, true, false);
                        Bat(o); Bat(p); Bat(q); Bat(new(o.X, o.Y + r)); Bat(new(o.X, o.Y - r)); break;
                    }
                case "A":
                    {
                        Point o = new(d(1), d(2)); double r = d(3), g0 = d(4), q0 = ((d(5) - g0) % 360 + 360) % 360; if (q0 == 0) q0 = 360; Point T(double g) => new(o.X + r * Math.Cos(g * Math.PI / 180), o.Y + r * Math.Sin(g * Math.PI / 180));
                        // hệ toạ độ mm có trục y hướng lên; chiều dương của cung là Clockwise theo cách gọi của WPF (trục y xuống)
                        var c = But(d(6)); c.BeginFigure(T(g0), false, false); int k = (int)Math.Ceiling(q0 / 170); for (int i = 1; i <= k; i++) c.ArcTo(T(g0 + q0 * i / k), new Size(r, r), 0, false, SweepDirection.Clockwise, true, false);
                        Bat(T(g0)); Bat(T(g0 + q0)); Bat(o); foreach (var g in new[] { 0, 90, 180, 270 }) if (((g - g0) % 360 + 360) % 360 <= q0) Bat(T(g)); break;
                    }
                case "S":
                    {
                        var P = a[1]!.AsArray().Select(x => new Point(x![0]!.GetValue<double>(), x[1]!.GetValue<double>())).ToList(); string k = ten ?? ""; if (!toi.TryGetValue(k, out var t)) toi[k] = t = Moi(); t.c.BeginFigure(P[0], true, true); t.c.PolyLineTo(P.Skip(1).ToList(), false, false); break;
                    }
                case "T":
                    {
                        var z = new Chu(new(d(1), d(2)), d(3), d(4), d(5) == 1, a[6]!.GetValue<string>(), d(7) == 1, ten); chu.Add(z);
                        if (ten != null) { double w = z.S.Length * z.H * 0.42, r = z.Goc * Math.PI / 180; var v = new Vector(Math.Cos(r) * w, Math.Sin(r) * w); var m = z.Giua ? z.P : z.P + v; Doan(m - v, m + v); }
                        break;
                    }
            }
        }
        foreach (var (k, v) in gom) { v.c.Close(); v.g.Freeze(); nen.Add(new(v.g, k.Item1, k.Item2)); }
        foreach (var (k, v) in rieng) { v.c.Close(); v.g.Freeze(); hinh[k] = v.g; }
        foreach (var (k, v) in toi) { v.c.Close(); v.g.Freeze(); dac[k] = v.g; }
        InvalidateVisual();
    }

    // ------------------------------------------------------------ nhìn
    public void Nhin(Rect r)
    {
        vung = r; if (r.IsEmpty || ActualWidth < 20 || ActualHeight < 20) return;
        tl = Math.Min((ActualWidth - 24) / r.Width, (ActualHeight - 24) / r.Height); doi = new(ActualWidth / 2 - (r.X + r.Width / 2) * tl, ActualHeight / 2 + (r.Y + r.Height / 2) * tl); InvalidateVisual();
    }
    public void NhinDiem(string ten)
    {
        if (!doan.TryGetValue(ten, out var l) || l.Count == 0) return; var m = Man(new((l.Min(q => Math.Min(q.a.X, q.b.X)) + l.Max(q => Math.Max(q.a.X, q.b.X))) / 2, (l.Min(q => Math.Min(q.a.Y, q.b.Y)) + l.Max(q => Math.Max(q.a.Y, q.b.Y))) / 2));
        if (m.X > 0 && m.Y > 0 && m.X < ActualWidth && m.Y < ActualHeight) return; doi += new Vector(ActualWidth / 2 - m.X, ActualHeight / 2 - m.Y); InvalidateVisual();
    }
    protected override void OnRenderSizeChanged(SizeChangedInfo i) { base.OnRenderSizeChanged(i); Nhin(vung); }
    Point Man(Point p) => new(p.X * tl + doi.X, -p.Y * tl + doi.Y);
    Point That(Point p) => new((p.X - doi.X) / tl, -(p.Y - doi.Y) / tl);

    protected override void OnRender(DrawingContext v)
    {
        v.DrawRectangle(Brushes.White, null, new(0, 0, ActualWidth, ActualHeight)); var mt = new MatrixTransform(tl, 0, 0, -tl, doi.X, doi.Y); double dpi = VisualTreeHelper.GetDpi(this).PixelsPerDip;
        Pen But(Brush b, double px) => new(b, px / tl) { LineJoin = PenLineJoin.Round };
        v.PushTransform(mt);
        foreach (var n in nen) { var p = But(n.Tim ? Mo : Muc, n.Net >= 35 ? 1.5 : n.Net >= 20 ? 1.1 : 0.8); if (n.Tim) p.DashStyle = new(new double[] { 14, 4, 3, 4 }, 0); v.DrawGeometry(null, p, n.G); }
        foreach (var (k, g) in hinh) if (k != chon && k != luot) v.DrawGeometry(null, But(Muc, 0.8), g);
        foreach (var (k, g) in dac) if (k != chon && k != luot) v.DrawGeometry(Muc, null, g);
        foreach (var k in new[] { luot, chon }) if (k != null) { if (hinh.TryGetValue(k, out var g)) v.DrawGeometry(null, But(Cam, k == chon ? 2.2 : 1.4), g); if (dac.TryGetValue(k, out var s)) v.DrawGeometry(Cam, null, s); }
        v.Pop();
        foreach (var c in chu)
        {
            double cao = c.H * tl; if (cao < 2.2) continue; var m = Man(c.P); if (m.X < -600 || m.Y < -600 || m.X > ActualWidth + 600 || m.Y > ActualHeight + 600) continue;
            bool noi = c.Ten != null && (c.Ten == chon || c.Ten == luot); var f = new FormattedText(c.S, CultureInfo.InvariantCulture, FlowDirection.LeftToRight, c.Dam ? Dam : Thuong, cao / 0.716, noi ? Cam : c.Ten != null ? So : Muc, dpi);
            v.PushTransform(new RotateTransform(-c.Goc, m.X, m.Y)); double y = f.Baseline;
            v.DrawText(f, c.Giua ? new(m.X - f.Width / 2, m.Y - y + cao / 2) : new(m.X, m.Y - y)); v.Pop();
        }
        if (!vung.IsEmpty)      // làm mờ hình của tờ khác
        {
            Point a = Man(vung.BottomLeft), b = Man(vung.TopRight); var ngoai = new GeometryGroup { FillRule = FillRule.EvenOdd }; ngoai.Children.Add(new RectangleGeometry(new(-5, -5, ActualWidth + 10, ActualHeight + 10))); ngoai.Children.Add(new RectangleGeometry(new(a, b))); v.DrawGeometry(Man80, null, ngoai);
        }
        if (CheDo == "") return;
        var but = new Pen(Cam, 1.6); var P = diem.Select(Man).ToList(); var moc = bat is { } z ? Man(z) : chuot;
        if (bat != null) v.DrawRectangle(Nhat, but, new(moc.X - 5, moc.Y - 5, 10, 10));
        foreach (var q in P) v.DrawEllipse(Cam, null, q, 3.5, 3.5);
        if (P.Count == 0) return;
        Point a0 = diem[0], b0 = P.Count > 1 ? diem[1] : bat ?? That(chuot); v.DrawLine(new(Cam, 1.2) { DashStyle = DashStyles.Dash }, P[0], Man(b0));
        double so = CheDo == "ngang" ? Math.Abs(a0.X - b0.X) : CheDo == "dung" ? Math.Abs(a0.Y - b0.Y) : (a0 - b0).Length; var t = new FormattedText($"{Math.Floor(so + 0.5):0} mm", CultureInfo.InvariantCulture, FlowDirection.LeftToRight, Dam, 14, Cam, dpi);
        var o = new Rect(chuot.X + 16, chuot.Y + 12, t.Width + 12, t.Height + 6); v.DrawRectangle(Brushes.White, new(Vien, 1), o); v.DrawText(t, new(o.X + 6, o.Y + 3));
    }

    // ------------------------------------------------------------ chuột
    public void DoThem(string kieu) { Huy(); CheDo = kieu; Cursor = Cursors.Cross; Focus(); NhacBuoc(); InvalidateVisual(); }
    public void Huy() { CheDo = ""; diem.Clear(); bat = null; Cursor = null; Nhac?.Invoke(""); InvalidateVisual(); }
    void NhacBuoc() => Nhac?.Invoke(diem.Count switch { 0 => "Bấm điểm đo thứ nhất. Esc để thôi.", 1 => "Bấm điểm đo thứ hai.", _ => "Bấm chỗ đặt số đo." });
    Point? TimBat(Point m)
    {
        var w = That(m); double r = 12 / tl; Point? g = null; double xa = r; int n = (int)Math.Ceiling(r / O), cx = (int)Math.Floor(w.X / O), cy = (int)Math.Floor(w.Y / O); if (n > 60) return null;
        for (int i = cx - n; i <= cx + n; i++) for (int j = cy - n; j <= cy + n; j++) if (luoi.TryGetValue((i, j), out var l)) foreach (var p in l) { double d = (p - w).Length; if (d < xa) { xa = d; g = p; } }
        return g;
    }
    string? Trung(Point m)
    {
        var w = That(m); string? g = null; double xa = 7 / tl;
        foreach (var (k, l) in doan) foreach (var (a, b) in l) { var ab = b - a; double d2 = ab.LengthSquared, t = d2 == 0 ? 0 : Math.Clamp((w - a) * ab / d2, 0, 1), d = (w - (a + ab * t)).Length; if (d < xa) { xa = d; g = k; } }
        return g;
    }
    public void Bam(Point m)
    {
        if (CheDo == "") { chon = Trung(m); Chon?.Invoke(chon); InvalidateVisual(); return; }
        if (diem.Count < 2) { if (TimBat(m) is not { } p) { Nhac?.Invoke("Chưa bắt được điểm nào ở đó. Phóng to rồi bấm đúng đầu nét."); return; } if (diem.Count == 1 && (p - diem[0]).Length < 1) return; diem.Add(p); NhacBuoc(); InvalidateVisual(); return; }
        var (k, a, b) = (CheDo, diem[0], diem[1]); var vt = That(m); Huy(); DoXong?.Invoke(k, a, b, vt);
    }
    public Point ManHinh(Point p) => Man(p);
    public IEnumerable<Point> DiemBat => luoi.Values.SelectMany(x => x);
    protected override void OnMouseWheel(MouseWheelEventArgs e) { var m = e.GetPosition(this); var w = That(m); tl = Math.Clamp(tl * Math.Pow(1.2, e.Delta / 120.0), 0.002, 20); doi = new(m.X - w.X * tl, m.Y + w.Y * tl); InvalidateVisual(); }
    protected override void OnMouseDown(MouseButtonEventArgs e)
    {
        Focus(); if (e.ChangedButton == MouseButton.Left && e.ClickCount == 2 && CheDo == "") { Nhin(vung); return; }
        if (e.ChangedButton is MouseButton.Left or MouseButton.Middle) { keo = e.GetPosition(this); daKeo = false; CaptureMouse(); }
    }
    protected override void OnMouseMove(MouseEventArgs e)
    {
        var m = e.GetPosition(this); chuot = m;
        if (keo is { } k) { if (!daKeo && (m - k).Length < 4) return; daKeo = true; doi += m - k; keo = m; InvalidateVisual(); return; }
        if (CheDo != "") { bat = diem.Count < 2 ? TimBat(m) : null; InvalidateVisual(); return; }
        var t = Trung(m); if (t != luot) { luot = t; Cursor = t != null ? Cursors.Hand : null; InvalidateVisual(); }
    }
    protected override void OnMouseUp(MouseButtonEventArgs e) { if (keo == null) return; ReleaseMouseCapture(); keo = null; if (!daKeo && e.ChangedButton == MouseButton.Left) Bam(e.GetPosition(this)); }
    protected override void OnLostMouseCapture(MouseEventArgs e) => keo = null;
}
