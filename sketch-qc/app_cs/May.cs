using System.Collections.Concurrent;
using System.Diagnostics;
using System.IO;
using System.IO.Compression;
using System.Reflection;
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;
namespace SketchQC;

/// <summary>Bộ tính sketch chạy ngầm. Mỗi lệnh là một dòng JSON, trả lời khớp theo id.</summary>
public sealed class May : IDisposable
{
    readonly Process p; readonly ConcurrentDictionary<int, TaskCompletionSource<JsonNode?>> cho = new(); int id; bool dong;
    public event Action<JsonNode>? SuKien;
    public event Action<string>? Chet;
    static readonly UTF8Encoding Utf8 = new(false);

    public May()
    {
        var (f, a, thu) = Tim();
        p = new Process { StartInfo = new(f, a) { UseShellExecute = false, CreateNoWindow = true, RedirectStandardInput = true, RedirectStandardOutput = true, RedirectStandardError = true, StandardInputEncoding = Utf8, StandardOutputEncoding = Utf8, StandardErrorEncoding = Utf8, WorkingDirectory = thu }, EnableRaisingEvents = true };
        p.StartInfo.Environment["PYTHONUTF8"] = "1";
        var loi = new StringBuilder();
        p.ErrorDataReceived += (_, e) => { if (e.Data != null) lock (loi) { if (loi.Length > 4000) loi.Remove(0, 2000); loi.AppendLine(e.Data); } };
        p.Start(); p.BeginErrorReadLine();
        Task.Run(async () =>
        {
            while (await p.StandardOutput.ReadLineAsync() is { } s)
            {
                JsonNode? n; try { n = JsonNode.Parse(s); } catch (JsonException) { continue; }
                if (n?["su_kien"] != null) { SuKien?.Invoke(n); continue; }
                if (n?["id"]?.GetValue<int>() is int i && cho.TryRemove(i, out var t))
                { if (n["ok"]!.GetValue<bool>()) t.SetResult(n["kq"]); else t.SetException(new InvalidOperationException(n["loi"]!.GetValue<string>())); }
            }
            string cuoi; lock (loi) cuoi = loi.ToString().Trim();
            foreach (var t in cho.Values) t.TrySetException(new InvalidOperationException("Bộ tính đã dừng. " + cuoi.Split('\n').LastOrDefault()));
            cho.Clear(); if (!dong) Chet?.Invoke(cuoi);
        });
    }

    public Task<JsonNode?> Goi(string lenh, JsonObject? k = null)
    {
        if (p.HasExited) throw new InvalidOperationException("Bộ tính đã dừng. Đóng và mở lại app.");
        var t = new TaskCompletionSource<JsonNode?>(TaskCreationOptions.RunContinuationsAsynchronously); int i = Interlocked.Increment(ref id); cho[i] = t;
        k ??= new(); k["id"] = i; k["lenh"] = lenh;
        lock (p) { p.StandardInput.WriteLine(k.ToJsonString()); p.StandardInput.Flush(); }
        return t.Task;
    }

    /// <summary>Bộ tính nhúng trong app, giải nén một lần cho mỗi bản. Khi phát triển: biến SQC_MAY trỏ tới python.</summary>
    static (string, string, string) Tim()
    {
        if (Environment.GetEnvironmentVariable("SQC_MAY") is { Length: > 0 } py) return (py, "-m sketchqc.may", Environment.GetEnvironmentVariable("SQC_NGUON") ?? ".");
        var a = Assembly.GetExecutingAssembly(); using var s = a.GetManifestResourceStream("may_tinh.zip") ?? throw new FileNotFoundException("App thiếu bộ tính, tải lại SketchQC2.exe.");
        string goc = Path.Combine(Kho.ThuMuc, "may"), d = Path.Combine(goc, $"{a.ManifestModule.ModuleVersionId:N}"), f = Path.Combine(d, "may_tinh.exe");
        if (!File.Exists(f))      // giải nén ra chỗ tạm rồi mới đổi tên, để lần mở bị ngắt giữa chừng không để lại bộ tính thiếu file
        {
            string tam = d + "." + Environment.ProcessId; ZipFile.ExtractToDirectory(s, tam);
            try { Directory.Move(tam, d); } catch (IOException) when (File.Exists(f)) { Directory.Delete(tam, true); }
            foreach (var cu in Directory.GetDirectories(goc)) if (cu != d) try { Directory.Delete(cu, true); } catch (Exception e) when (e is IOException or UnauthorizedAccessException) { }
        }
        return (f, "", d);
    }

    public void Dispose()
    {
        dong = true;
        try { p.StandardInput.Close(); if (!p.WaitForExit(300)) p.Kill(true); } catch (Exception e) when (e is InvalidOperationException or IOException) { }
        p.Dispose();
    }
}
