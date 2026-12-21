// O pacote da loja precisa começar por um .exe próprio: este só abre o programa com o Python que vai junto.
using System;
using System.Diagnostics;
using System.IO;
using System.Reflection;

[assembly: AssemblyTitle("AI Dubber")]
[assembly: AssemblyProduct("AI Dubber")]

static class Abrir {
    [STAThread]
    static void Main() {
        string pasta = AppDomain.CurrentDomain.BaseDirectory;
        var p = new ProcessStartInfo(Path.Combine(pasta, @"python\pythonw.exe"), "\"" + Path.Combine(pasta, "programa", "app.py") + "\"");
        p.UseShellExecute = false;
        p.WorkingDirectory = pasta;
        Process.Start(p);
    }
}
