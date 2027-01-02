using System.IO;
using System.Text.Json;
using System.Text.Json.Nodes;
namespace SketchQC;

public class DuAn
{
    public string Ten { get; set; } = ""; public string Pkl { get; set; } = ""; public string Ga { get; set; } = "";
    public List<string> MatCat { get; set; } = new(); public string Nozzle { get; set; } = ""; public string KetQua { get; set; } = "";
    public JsonObject Lenh() => new() { ["ten"] = Ten, ["pkl"] = Pkl, ["ga"] = Ga, ["mat_cat"] = new JsonArray(MatCat.Select(x => (JsonNode)x!).ToArray()), ["nozzle"] = Nozzle, ["ket_qua"] = KetQua };
    public override string ToString() => Ten;
}

public class Kho
{
    public string Cuoi { get; set; } = ""; public List<DuAn> Ds { get; set; } = new();
    public static readonly string ThuMuc = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "SketchQC2");
    static string F => Path.Combine(ThuMuc, "du_an.json");
    public static Kho Doc()
    {
        try { if (File.Exists(F)) return JsonSerializer.Deserialize<Kho>(File.ReadAllText(F)) ?? new(); }
        catch (JsonException) { File.Copy(F, F + ".hong", true); }
        return TuBanCu();
    }
    public void Ghi() { Directory.CreateDirectory(ThuMuc); File.WriteAllText(F + ".tam", JsonSerializer.Serialize(this, new JsonSerializerOptions { WriteIndented = true })); File.Move(F + ".tam", F, true); }
    /// <summary>lần đầu mở: lấy các dự án đã nhớ ở SketchQC bản cũ</summary>
    static Kho TuBanCu()
    {
        var k = new Kho(); string cu = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.UserProfile), ".sketchqc", "projects.json");
        try
        {
            if (!File.Exists(cu) || JsonNode.Parse(File.ReadAllText(cu)) is not { } n) return k;
            foreach (var (ten, d) in n["projects"]!.AsObject())
            {
                string g(string q) => d![q]?.GetValue<string>() ?? "";
                k.Ds.Add(new DuAn { Ten = ten, Pkl = g("pkl"), Ga = g("ga"), MatCat = g("sections").Split(';', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries).ToList(), Nozzle = g("nozzles"), KetQua = g("out") });
            }
            k.Cuoi = n["last"]?.GetValue<string>() ?? "";
        }
        catch (Exception e) when (e is JsonException or InvalidOperationException or IOException) { }
        return k;
    }
}
