using System.Windows;
namespace SketchQC;

public partial class App : Application
{
    protected override void OnStartup(StartupEventArgs e)
    {
        base.OnStartup(e);
        DispatcherUnhandledException += (_, x) => { MessageBox.Show(x.Exception.Message, "Sketch QC", MessageBoxButton.OK, MessageBoxImage.Warning); x.Handled = true; };
        if (e.Args.Length == 4 && e.Args[0] == "--thu") { DispatcherUnhandledException += (_, x) => Environment.Exit(3); _ = TuThu.Chay(e.Args[1], e.Args[2], e.Args[3]); return; }
        new MainWindow().Show();
    }
}
