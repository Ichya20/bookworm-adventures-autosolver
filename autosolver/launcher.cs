using System;
using System.Diagnostics;
using System.IO;
using System.Net;
using System.Windows.Forms;

static class Program
{
    [STAThread]
    static void Main()
    {
        string baseDir = AppDomain.CurrentDomain.BaseDirectory;
        string appPy = Path.Combine(baseDir, "autosolver", "app.py");
        if (!File.Exists(appPy))
        {
            MessageBox.Show(
                "Could not find autosolver\\app.py at:\n" + appPy,
                "Lex Auto-Solver",
                MessageBoxButtons.OK,
                MessageBoxIcon.Error
            );
            return;
        }

        // Fast single-instance check using .running_port (avoids Windows loopback SYN retry lag).
        string portFile = Path.Combine(baseDir, "autosolver", ".running_port");
        if (File.Exists(portFile))
        {
            try
            {
                string rawPort = File.ReadAllText(portFile).Trim();
                int port;
                if (int.TryParse(rawPort, out port) && port >= 1024 && port <= 65535)
                {
                    HttpWebRequest req = (HttpWebRequest)WebRequest.Create("http://127.0.0.1:" + port + "/api/show");
                    req.Method = "POST";
                    req.Timeout = 400;
                    req.ContentLength = 0;
                    using (HttpWebResponse resp = (HttpWebResponse)req.GetResponse())
                    {
                        if ((int)resp.StatusCode == 200)
                        {
                            return;
                        }
                    }
                }
            }
            catch
            {
                // Stale port file; proceed to start a fresh instance.
            }
        }

        string pyw = @"C:\WINDOWS\pyw.exe";
        string args = "\"" + appPy + "\" --app-lifecycle";
        if (!File.Exists(pyw))
        {
            string fallback = @"C:\Program Files (x86)\pythonw.exe";
            pyw = File.Exists(fallback) ? fallback : "pythonw.exe";
        }

        try
        {
            ProcessStartInfo psi = new ProcessStartInfo
            {
                FileName = pyw,
                Arguments = args,
                WorkingDirectory = baseDir,
                UseShellExecute = false,
                CreateNoWindow = true,
                WindowStyle = ProcessWindowStyle.Hidden
            };
            Process.Start(psi);
        }
        catch (Exception ex)
        {
            MessageBox.Show(
                "Failed to launch Lex Auto-Solver:\n" + ex.Message,
                "Lex Auto-Solver",
                MessageBoxButtons.OK,
                MessageBoxIcon.Error
            );
        }
    }
}
