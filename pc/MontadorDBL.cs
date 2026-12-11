// Montador de times DBL: instalador, atualizador e lançador para Windows.
// Na primeira vez, se copia para %LOCALAPPDATA%\Programs\MontadorDBL, extrai o catálogo
// embutido e cria atalhos. A cada abertura, confere o manifest.json do GitHub e baixa
// só os arquivos que mudaram (conferindo o sha256), e se atualiza quando sai .exe novo.
// Depois abre o app (arquivos locais) numa janela própria do Edge.
// Desinstala por Configurações > Aplicativos.
using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.IO.Compression;
using System.Net;
using System.Reflection;
using System.Security.Cryptography;
using System.Text;
using System.Threading;
using System.Web.Script.Serialization;
using System.Windows.Forms;
using Microsoft.Win32;

[assembly: AssemblyTitle("Montador de times DBL")]
[assembly: AssemblyProduct("Montador de times DBL")]
[assembly: AssemblyVersion("5.0.0.0")]

static class Programa
{
    // Aumente quando publicar um .exe novo: quem já instalou recebe sozinho.
    const string Versao = "5";
    const string Nome = "Montador de times DBL";
    // Endereço do repositório (arquivos crus). Trocado por compilar.ps1.
    const string RepoPadrao = "__REPO__";

    static readonly string Pasta = Path.Combine(
        Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "Programs", "MontadorDBL");
    static string Catalogo { get { return Path.Combine(Pasta, "catalogo"); } }
    static string ExeInstalado { get { return Path.Combine(Pasta, "MontadorDBL.exe"); } }
    static string AtalhoDesktop { get { return Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory), Nome + ".lnk"); } }
    static string AtalhoMenu { get { return Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Programs), Nome + ".lnk"); } }
    const string ChaveDesinstalar = @"Software\Microsoft\Windows\CurrentVersion\Uninstall\MontadorDBL";

    static string Repo
    {
        get
        {
            // Para testes: um arquivo "repo.txt" na pasta do app troca o endereço.
            string f = Path.Combine(Pasta, "repo.txt");
            string r = File.Exists(f) ? File.ReadAllText(f).Trim() : RepoPadrao;
            return r.EndsWith("/") ? r : r + "/";
        }
    }

    [STAThread]
    static void Main(string[] args)
    {
        Application.EnableVisualStyles();
        Application.SetCompatibleTextRenderingDefault(false);
        ServicePointManager.SecurityProtocol = (SecurityProtocolType)3072; // TLS 1.2
        if (args.Length > 0 && args[0] == "/desinstalar") { Desinstalar(); return; }

        try { File.Delete(Path.Combine(Pasta, "MontadorDBL.old.exe")); } catch { }

        bool foraDaPasta = !string.Equals(Path.GetFullPath(Application.ExecutablePath), Path.GetFullPath(ExeInstalado), StringComparison.OrdinalIgnoreCase);
        string arqVersao = Path.Combine(Pasta, "versao.txt");
        bool desatualizado = !File.Exists(arqVersao) || File.ReadAllText(arqVersao).Trim() != Versao;

        if (foraDaPasta || desatualizado)
        {
            try { Instalar(foraDaPasta); }
            catch (Exception e)
            {
                MessageBox.Show("Não consegui instalar:\n" + e.Message, Nome, MessageBoxButtons.OK, MessageBoxIcon.Error);
                return;
            }
            if (foraDaPasta)
                MessageBox.Show("Pronto! O " + Nome + " foi instalado.\n\nCriei um atalho na Área de Trabalho e no Menu Iniciar. " +
                    "O catálogo se atualiza sozinho. Pode apagar este arquivo baixado se quiser.", Nome, MessageBoxButtons.OK, MessageBoxIcon.Information);
        }

        Atualizando.Rodar(Atualizar);
        EscreverAviso();
        Abrir();
    }

    // ---------------- instalação ----------------

    static void Instalar(bool copiarExe)
    {
        Directory.CreateDirectory(Pasta);
        if (copiarExe) File.Copy(Application.ExecutablePath, ExeInstalado, true);
        try { if (Directory.Exists(Path.Combine(Pasta, "offline"))) Directory.Delete(Path.Combine(Pasta, "offline"), true); } catch { }

        // Só usa o catálogo embutido se ele for mais novo que o que já está no PC.
        using (Stream s = Assembly.GetExecutingAssembly().GetManifestResourceStream("catalogo.zip"))
        using (ZipArchive z = new ZipArchive(s, ZipArchiveMode.Read))
        {
            string embutido;
            using (StreamReader r = new StreamReader(z.GetEntry("manifest.json").Open(), Encoding.UTF8)) embutido = r.ReadToEnd();
            string local = Path.Combine(Catalogo, "manifest.json");
            string gLocal = File.Exists(local) ? Texto(Json(File.ReadAllText(local, Encoding.UTF8)), "gerado") : "";
            if (string.CompareOrdinal(Texto(Json(embutido), "gerado"), gLocal) > 0)
            {
                string tmp = Path.Combine(Pasta, "_catalogo_novo");
                if (Directory.Exists(tmp)) Directory.Delete(tmp, true);
                z.ExtractToDirectory(tmp);
                if (Directory.Exists(Catalogo)) Directory.Delete(Catalogo, true);
                Directory.Move(tmp, Catalogo);
            }
        }

        CriarAtalho(AtalhoDesktop);
        Directory.CreateDirectory(Path.GetDirectoryName(AtalhoMenu));
        CriarAtalho(AtalhoMenu);
        using (RegistryKey k = Registry.CurrentUser.CreateSubKey(ChaveDesinstalar))
        {
            k.SetValue("DisplayName", Nome);
            k.SetValue("DisplayIcon", ExeInstalado + ",0");
            k.SetValue("DisplayVersion", Versao);
            k.SetValue("Publisher", "Feito com Claude");
            k.SetValue("InstallLocation", Pasta);
            k.SetValue("UninstallString", "\"" + ExeInstalado + "\" /desinstalar");
            k.SetValue("NoModify", 1, RegistryValueKind.DWord);
            k.SetValue("NoRepair", 1, RegistryValueKind.DWord);
        }
        File.WriteAllText(Path.Combine(Pasta, "versao.txt"), Versao);
    }

    static void CriarAtalho(string caminho)
    {
        Type t = Type.GetTypeFromProgID("WScript.Shell");
        object shell = Activator.CreateInstance(t);
        object lnk = t.InvokeMember("CreateShortcut", BindingFlags.InvokeMethod, null, shell, new object[] { caminho });
        Type lt = lnk.GetType();
        lt.InvokeMember("TargetPath", BindingFlags.SetProperty, null, lnk, new object[] { ExeInstalado });
        lt.InvokeMember("WorkingDirectory", BindingFlags.SetProperty, null, lnk, new object[] { Pasta });
        lt.InvokeMember("IconLocation", BindingFlags.SetProperty, null, lnk, new object[] { ExeInstalado + ",0" });
        lt.InvokeMember("Description", BindingFlags.SetProperty, null, lnk, new object[] { "Monte seu time de Dragon Ball Legends" });
        lt.InvokeMember("Save", BindingFlags.InvokeMethod, null, lnk, null);
    }

    // ---------------- atualização ----------------

    static string appAtualizado = null;

    // Baixa só o que mudou. Se qualquer coisa falhar, o catálogo antigo fica como está.
    static void Atualizar(Action<string> progresso)
    {
        if (Repo.StartsWith("__")) return;
        string textoRemoto;
        try { textoRemoto = Encoding.UTF8.GetString(Baixar(Repo + "catalogo/manifest.json?t=" + DateTime.UtcNow.Ticks, 6000)); }
        catch { return; } // sem internet: abre o que tem
        Dictionary<string, object> remoto = Json(textoRemoto);

        AtualizarExe(remoto, progresso);

        string arqLocal = Path.Combine(Catalogo, "manifest.json");
        Dictionary<string, object> local = File.Exists(arqLocal) ? Json(File.ReadAllText(arqLocal, Encoding.UTF8)) : new Dictionary<string, object>();
        if (Texto(remoto, "versao") == Texto(local, "versao") && Texto(local, "versao") != "") return;

        Dictionary<string, object> arquivos = (Dictionary<string, object>)remoto["arquivos"];
        List<string> mudar = new List<string>();
        foreach (KeyValuePair<string, object> a in arquivos)
        {
            string p = Path.Combine(Catalogo, a.Key.Replace('/', '\\'));
            if (!File.Exists(p) || Sha256(File.ReadAllBytes(p)) != (string)a.Value) mudar.Add(a.Key);
        }

        string tmp = Path.Combine(Pasta, "_baixando");
        if (Directory.Exists(tmp)) Directory.Delete(tmp, true);
        try
        {
            for (int i = 0; i < mudar.Count; i++)
            {
                progresso(string.Format("Atualizando o catálogo… {0} de {1}", i + 1, mudar.Count));
                byte[] b = Baixar(Repo + "catalogo/" + Uri.EscapeUriString(mudar[i]), 30000);
                if (Sha256(b) != (string)arquivos[mudar[i]]) throw new Exception("arquivo corrompido: " + mudar[i]);
                string destino = Path.Combine(tmp, mudar[i].Replace('/', '\\'));
                Directory.CreateDirectory(Path.GetDirectoryName(destino));
                File.WriteAllBytes(destino, b);
            }
            // Tudo baixado e conferido: agora troca.
            foreach (string m in mudar)
            {
                string destino = Path.Combine(Catalogo, m.Replace('/', '\\'));
                Directory.CreateDirectory(Path.GetDirectoryName(destino));
                if (File.Exists(destino)) File.Delete(destino);
                File.Move(Path.Combine(tmp, m.Replace('/', '\\')), destino);
            }
            foreach (string f in Directory.GetFiles(Catalogo, "*", SearchOption.AllDirectories))
            {
                string rel = f.Substring(Catalogo.Length + 1).Replace('\\', '/');
                if (rel != "manifest.json" && rel != "aviso.js" && !arquivos.ContainsKey(rel)) File.Delete(f);
            }
            File.WriteAllText(arqLocal, textoRemoto, new UTF8Encoding(false));
        }
        catch { }
        finally { try { if (Directory.Exists(tmp)) Directory.Delete(tmp, true); } catch { } }
    }

    static void AtualizarExe(Dictionary<string, object> remoto, Action<string> progresso)
    {
        try
        {
            Dictionary<string, object> exe = remoto.ContainsKey("exe") ? remoto["exe"] as Dictionary<string, object> : null;
            if (exe == null || Convert.ToInt32(exe["versao"]) <= int.Parse(Versao)) return;
            progresso("Atualizando o app…");
            byte[] b = Baixar(Repo + "pc/MontadorDBL.exe?t=" + DateTime.UtcNow.Ticks, 60000);
            if (Sha256(b) != (string)exe["sha256"]) return;
            string novo = Path.Combine(Pasta, "MontadorDBL.new.exe"), velho = Path.Combine(Pasta, "MontadorDBL.old.exe");
            File.WriteAllBytes(novo, b);
            if (File.Exists(velho)) File.Delete(velho);
            File.Move(ExeInstalado, velho); // dá para renomear o .exe em uso
            File.Move(novo, ExeInstalado);
            appAtualizado = Convert.ToString(exe["versao"]);
        }
        catch { }
    }

    // aviso.js: o app lê para mostrar as novidades e saber onde conferir atualizações.
    static void EscreverAviso()
    {
        try
        {
            string arq = Path.Combine(Catalogo, "manifest.json");
            Dictionary<string, object> m = File.Exists(arq) ? Json(File.ReadAllText(arq, Encoding.UTF8)) : new Dictionary<string, object>();
            string texto = Texto(m, "novidades");
            if (appAtualizado != null) texto = (texto + " App atualizado para a versão " + appAtualizado + ".").Trim();
            var aviso = new Dictionary<string, object>();
            aviso["versao"] = Texto(m, "versao") + (appAtualizado != null ? "+app" + appAtualizado : "");
            aviso["texto"] = texto;
            aviso["remoto"] = Repo.StartsWith("__") ? "" : Repo + "catalogo/manifest.json";
            aviso["base"] = Texto(m, "versao");
            string js = "window.__DBL_AVISO=" + new JavaScriptSerializer().Serialize(aviso) + ";\n";
            File.WriteAllText(Path.Combine(Catalogo, "aviso.js"), js, new UTF8Encoding(false));
        }
        catch { }
    }

    static byte[] Baixar(string url, int timeoutMs)
    {
        var req = (HttpWebRequest)WebRequest.Create(url);
        req.Timeout = timeoutMs;
        req.ReadWriteTimeout = timeoutMs;
        req.UserAgent = "MontadorDBL/" + Versao;
        req.AutomaticDecompression = DecompressionMethods.GZip | DecompressionMethods.Deflate;
        using (var resp = (HttpWebResponse)req.GetResponse())
        using (var s = resp.GetResponseStream())
        using (var ms = new MemoryStream())
        {
            s.CopyTo(ms);
            return ms.ToArray();
        }
    }

    static string Sha256(byte[] b)
    {
        using (var h = SHA256.Create())
        {
            var sb = new StringBuilder();
            foreach (byte x in h.ComputeHash(b)) sb.Append(x.ToString("x2"));
            return sb.ToString();
        }
    }

    static Dictionary<string, object> Json(string s)
    {
        var js = new JavaScriptSerializer { MaxJsonLength = int.MaxValue };
        return js.Deserialize<Dictionary<string, object>>(s);
    }

    static string Texto(Dictionary<string, object> d, string k)
    {
        return d != null && d.ContainsKey(k) && d[k] != null ? Convert.ToString(d[k]) : "";
    }

    // ---------------- abrir / desinstalar ----------------

    static string AcharEdge()
    {
        foreach (RegistryKey raiz in new[] { Registry.CurrentUser, Registry.LocalMachine })
        {
            using (RegistryKey k = raiz.OpenSubKey(@"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\msedge.exe"))
            {
                string p = k == null ? null : k.GetValue("") as string;
                if (!string.IsNullOrEmpty(p) && File.Exists(p)) return p;
            }
        }
        foreach (Environment.SpecialFolder f in new[] { Environment.SpecialFolder.ProgramFilesX86, Environment.SpecialFolder.ProgramFiles })
        {
            string p = Path.Combine(Environment.GetFolderPath(f), @"Microsoft\Edge\Application\msedge.exe");
            if (File.Exists(p)) return p;
        }
        return null;
    }

    static void Abrir()
    {
        string url = new Uri(Path.Combine(Catalogo, "index.html")).AbsoluteUri;
        string edge = AcharEdge();
        if (edge == null)
        {
            // Sem Edge: abre no navegador padrão (o app funciona igual).
            Process.Start(new ProcessStartInfo(url) { UseShellExecute = true });
            return;
        }
        string perfil = Path.Combine(Pasta, "perfil");
        Process.Start(new ProcessStartInfo(edge,
            "--app=\"" + url + "\" --user-data-dir=\"" + perfil + "\" --no-first-run --no-default-browser-check --window-size=1300,900")
            { UseShellExecute = false });
    }

    static void Desinstalar()
    {
        if (MessageBox.Show("Remover o " + Nome + " deste PC?\n\nApaga os atalhos, a pasta do app e os times salvos nele.", Nome, MessageBoxButtons.YesNo, MessageBoxIcon.Question) != DialogResult.Yes) return;
        try { File.Delete(AtalhoDesktop); } catch { }
        try { File.Delete(AtalhoMenu); } catch { }
        try { Registry.CurrentUser.DeleteSubKey(ChaveDesinstalar, false); } catch { }
        Process.Start(new ProcessStartInfo("cmd.exe", "/c timeout /t 3 /nobreak >nul & rmdir /s /q \"" + Pasta + "\"")
            { CreateNoWindow = true, UseShellExecute = false, WindowStyle = ProcessWindowStyle.Hidden });
        MessageBox.Show(Nome + " removido.", Nome, MessageBoxButtons.OK, MessageBoxIcon.Information);
    }
}

// Janelinha "Atualizando…": só aparece se a atualização demorar mais que meio segundo.
class Atualizando : Form
{
    readonly Label rotulo;

    Atualizando()
    {
        Text = "Montador de times DBL";
        FormBorderStyle = FormBorderStyle.FixedToolWindow;
        StartPosition = FormStartPosition.CenterScreen;
        ClientSize = new Size(360, 90);
        BackColor = Color.FromArgb(20, 32, 74);
        ForeColor = Color.White;
        Font = new Font("Segoe UI", 11f);
        ShowInTaskbar = true;
        Opacity = 0;
        rotulo = new Label { Text = "Procurando atualizações…", Dock = DockStyle.Fill, TextAlign = ContentAlignment.MiddleCenter };
        Controls.Add(rotulo);
    }

    public static void Rodar(Action<Action<string>> trabalho)
    {
        var f = new Atualizando();
        var t = new Thread(() =>
        {
            try { trabalho(msg => { try { f.BeginInvoke((Action)(() => f.rotulo.Text = msg)); } catch { } }); }
            catch { }
            try { f.BeginInvoke((Action)f.Close); } catch { }
        });
        t.IsBackground = true;
        var mostrar = new System.Windows.Forms.Timer { Interval = 500 };
        mostrar.Tick += delegate { mostrar.Stop(); f.Opacity = 1; };
        f.Load += delegate { t.Start(); mostrar.Start(); };
        Application.Run(f);
    }
}
