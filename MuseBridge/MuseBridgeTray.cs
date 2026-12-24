// MuseBridgeTray.cs - MuseBridge runtime (system tray icon + watchdog)
// Reads environment settings at runtime from MuseBridgeTray.settings.json in the same
// directory (<MuseForWindows>\MuseBridge\Tray\; install step 5 must write the UserProfile
// from install time so Jupyter runs with the right user folders on pre-login S4U startup, with no
// hardcoded personal paths in source); unspecified keys or a missing file use built-in
// defaults (unified single-folder layout: Tray in <MuseForWindows>\MuseBridge\Tray,
// Jupyter auto-derived at <MuseForWindows>\jupyter-env from Tray's own directory, port 8888, root C:\).
//
// Icon: Green = Jupyter running and Tailscale connected; Yellow = starting / Tailscale disconnected;
//       Red = Jupyter crashed, port in use, Tailscale IP unavailable, failure budget exhausted, or sandbox mode running elevated; Gray = Jupyter stopped.
// Watchdog: invoked every minute by scheduled task MuseBridge-Watchdog with --watchdog; restarts
// Tray only after two consecutive unchanged heartbeats; maintenance pause uses watchdog_pause_until.txt
// (ISO-8601 UTC, max 15 min; pause requests over 15 min are clamped to 15 min and logged,
// not silently deleted); user_stopped.flag prevents watchdog, headless, and UI auto-recovery from restarting Jupyter or reconnecting Tailscale.
// "Exit (stop Jupyter & Tailscale)" prompts for confirmation, stops Jupyter, writes user_stopped.flag, and runs "tailscale down".
// Jupyter binds to the Tailscale IPv4 address (refuses to start if unavailable, never falls back
// to 0.0.0.0); if the port is in use, verifies whether it is our Jupyter or shows a conflict state.
// Heartbeat and watchdog state files are written separately by headless/UI mode (filename includes mode, content includes PID).
// Failure budget is stored in failure_budget.json (written on the first recorded failure); hitting the
// 24h auto-restart failure limit (10) enters the "Needs attention" state until a user restarts manually.
// "View command log" shows muse-commands.log, written by jupyter/muse_command_log.py and jupyter/wmi-run.ps1.
// Logs rotate over 1MB (.1 backup). Jupyter auto-restarts within seconds after a crash;
// 3 consecutive quick failures trigger a 10-minute cooldown before retrying.
// Build: compile with .NET Framework csc.exe (built into Windows 10/11 via .NET Framework 4.x, no Visual Studio needed)
//   Run from <MuseForWindows>\MuseBridge (after creating the Tray\ subfolder):
//   C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe /target:winexe /out:Tray\MuseBridgeTray.exe /reference:C:\Windows\Microsoft.NET\Framework64\v4.0.30319\System.Windows.Forms.dll /reference:C:\Windows\Microsoft.NET\Framework64\v4.0.30319\System.Drawing.dll /reference:C:\Windows\Microsoft.NET\Framework64\v4.0.30319\System.Web.Extensions.dll /reference:C:\Windows\Microsoft.NET\Framework64\v4.0.30319\System.Management.dll MuseBridgeTray.cs
//   (All four references must use full paths; filenames alone fail to compile. Verified locally with this command.)

using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Management;
using System.Net;
using System.Net.Sockets;
using System.Runtime.InteropServices;
using System.Security.AccessControl;
using System.Security.Principal;
using System.Text;
using System.Threading;
using System.Web.Script.Serialization;
using System.Windows.Forms;
using Microsoft.Win32;

namespace MuseBridgeTray
{
    static class Program
    {
        static Mutex trayMutex;
        static Mutex headlessMutex;
        static Mutex uiActiveMutex;

        [STAThread]
        static void Main(string[] args)
        {
            Application.SetUnhandledExceptionMode(UnhandledExceptionMode.ThrowException);
            AppDomain.CurrentDomain.UnhandledException += delegate(object s, UnhandledExceptionEventArgs e)
            {
                try { Core.Log("tray.log", "Unhandled exception: " + e.ExceptionObject); } catch { }
                try { Core.Log("headless.log", "Unhandled exception: " + e.ExceptionObject); } catch { }
                Environment.Exit(1);
            };

            if (args.Length > 0 && args[0] == "--watchdog")
            {
                Core.ProcessMode = "watchdog";
                WatchdogCheck();
                return;
            }

            bool headless = args.Length > 0 && args[0] == "--headless";
            Core.ProcessMode = headless ? "headless" : "ui";
            if (headless)
            {
                bool createdH;
                headlessMutex = CreateTrayMutex("MuseBridgeHeadlessMutex", out createdH);
                if (headlessMutex != null && !createdH) return;
                int headlessRc = Headless.Run();
                GC.KeepAlive(headlessMutex);
                if (headlessRc != 0) Environment.Exit(headlessRc);
                return;
            }

            bool created;
            trayMutex = CreateTrayMutex("MuseBridgeTrayMutex", out created);
            if (trayMutex != null && !created) return;
            bool createdUi;
            uiActiveMutex = CreateTrayMutex("MuseBridgeUIActive", out createdUi);

            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            Application.Run(new TrayApp());
            GC.KeepAlive(trayMutex);
            GC.KeepAlive(uiActiveMutex);
        }

        // Single-instance mutex. Global\ needs the SeCreateGlobalPrivilege
        // privilege, which a non-elevated tray does not have: creating it
        // throws UnauthorizedAccessException and the tray would crash-loop
        // on every start. Try Global\ first (so a boot headless instance
        // and a login UI instance in different sessions still see each
        // other when possible), fall back to Local\ on access denial.
        // If even Local\ cannot be created, return null and run without the
        // single-instance guard rather than crashing.
        static Mutex CreateTrayMutex(string baseName, out bool created)
        {
            created = false;
            Mutex m = TryCreateTrayMutex("Global\\" + baseName, out created);
            if (m != null) return m;
            // Global\ failed (usually UnauthorizedAccessException for a
            // non-elevated tray); fall back to Local\.
            m = TryCreateTrayMutex("Local\\" + baseName, out created);
            if (m == null)
            {
                try { Core.Log("tray.log", "Could not create mutex " + baseName + " (access denied in both Global and Local namespaces); running without single-instance guard"); } catch { }
            }
            return m;
        }

        // Returns null when the mutex cannot be created or opened at all.
        // On AbandonedMutexException the previous owner died holding the
        // mutex; re-open it and take ownership with a non-blocking WaitOne.
        static Mutex TryCreateTrayMutex(string fullName, out bool created)
        {
            created = false;
            try
            {
                return new Mutex(true, fullName, out created);
            }
            catch (UnauthorizedAccessException)
            {
                return null;
            }
            catch (AbandonedMutexException)
            {
                try
                {
                    Mutex m = Mutex.OpenExisting(fullName);
                    created = m.WaitOne(0);
                    return m;
                }
                catch { return null; }
            }
            catch { return null; }
        }

        static int RunSchtasks(string task)
        {
            ProcessStartInfo psi = new ProcessStartInfo(@"C:\Windows\System32\schtasks.exe",
                "/run /tn \"" + task + "\"");
            psi.UseShellExecute = false;
            psi.CreateNoWindow = true;
            using (Process sp = Process.Start(psi))
            {
                sp.WaitForExit(15000);
                try { return sp.ExitCode; } catch { return -1; }
            }
        }

        static HashSet<int> UiTrayPids(int self)
        {
            HashSet<int> set = new HashSet<int>();
            foreach (Process p in Process.GetProcessesByName("MuseBridgeTray"))
            {
                if (p.Id == self) continue;
                // Only trays from this same install folder count; when the
                // exe path cannot be read, include the pid (fail-open for
                // detection — a missed fresh tray only delays the restart
                // check by one cycle, it never kills anything).
                try { if (p.SessionId > 0 && IsSameBaseDirOrUnknown(p)) set.Add(p.Id); } catch { }
                p.Dispose();
            }
            return set;
        }

        // Strict check for the kill path: when the exe path cannot be read
        // the process is NOT treated as ours, so it is never killed.
        static bool IsSameBaseDir(Process p)
        {
            try
            {
                string file = p.MainModule.FileName;
                if (string.IsNullOrEmpty(file)) return false;
                string dir = Path.GetDirectoryName(file);
                return string.Equals(dir, Core.BaseDir, StringComparison.OrdinalIgnoreCase);
            }
            catch { return false; }
        }

        static bool IsSameBaseDirOrUnknown(Process p)
        {
            try
            {
                string file = p.MainModule.FileName;
                if (string.IsNullOrEmpty(file)) return true;
                string dir = Path.GetDirectoryName(file);
                return string.Equals(dir, Core.BaseDir, StringComparison.OrdinalIgnoreCase);
            }
            catch { return true; }
        }

        static bool WatchdogPaused()
        {
            try
            {
                string path = Path.Combine(Core.BaseDir, "watchdog_pause_until.txt");
                if (!File.Exists(path)) return false;
                DateTime until;
                string text = File.ReadAllText(path).Trim();
                if (!DateTime.TryParse(text, null,
                    System.Globalization.DateTimeStyles.AdjustToUniversal | System.Globalization.DateTimeStyles.AssumeUniversal, out until))
                {
                    File.Delete(path);
                    return false;
                }
                DateTime now = DateTime.UtcNow;
                if (now < until)
                {
                    // A pause longer than 15 minutes is clamped to now+15min
                    // and written back, instead of deleting the pause file
                    // (the old behaviour silently un-paused maintenance and
                    // let the watchdog restart the tray mid-work).
                    if ((until - now).TotalMinutes > 15)
                    {
                        DateTime clamped = now.AddMinutes(15);
                        try
                        {
                            File.WriteAllText(path, clamped.ToString("o"));
                            Core.Log("watchdog.log", "Watchdog pause clamped to 15 minutes (requested until " + text + ")");
                        }
                        catch { }
                    }
                    return true;
                }
                File.Delete(path);
                return false;
            }
            catch { return false; }
        }

        static void WatchdogCheck()
        {
            try
            {
                if (WatchdogPaused()) return;
                if (Core.IsUserStopped()) return;

                int self = Process.GetCurrentProcess().Id;
                List<Process> others = new List<Process>();
                foreach (Process p in Process.GetProcessesByName("MuseBridgeTray"))
                {
                    if (p.Id == self) continue;
                    // Kill scope: only trays launched from this same BaseDir.
                    // A tray from another install (different folder) is
                    // never killed from here.
                    if (!IsSameBaseDir(p)) { p.Dispose(); continue; }
                    others.Add(p);
                }

                if (others.Count > 0)
                {
                    // Per-mode heartbeats (heartbeat-ui.txt /
                    // heartbeat-headless.txt, content "pid=<pid> mode=<mode>
                    // <ISO-8601 UTC>") so the boot headless tray and the
                    // login UI tray never overwrite each other's heartbeat.
                    // Each mode gets its own two-strike state file
                    // (watchdog_hb_state-<mode>.txt); a stale tray is killed
                    // only on the second consecutive strike for its own mode.
                    // Two-strike: a tray that merely slept/woke refreshes its
                    // heartbeat within seconds of waking, so by the next run
                    // the timestamp has changed and no kill happens.
                    foreach (string mode in new string[] { "ui", "headless" })
                    {
                        int hbPid;
                        long hbTicks;
                        double hbAge;
                        if (!Core.TryReadHeartbeat(mode, out hbPid, out hbTicks, out hbAge)) continue;
                        Process target = null;
                        foreach (Process p in others) { if (p.Id == hbPid) { target = p; break; } }
                        if (target == null) continue;
                        double procAge = 0;
                        try { procAge = (DateTime.Now - target.StartTime).TotalSeconds; } catch { }
                        string statePath = Path.Combine(Core.BaseDir, "watchdog_hb_state-" + mode + ".txt");
                        if (procAge <= 120 || hbAge <= 150)
                        {
                            try { File.WriteAllText(statePath, hbTicks.ToString()); } catch { }
                            continue;
                        }
                        long seenTicks = 0;
                        bool struckBefore = false;
                        try
                        {
                            if (File.Exists(statePath))
                            {
                                string[] parts = File.ReadAllText(statePath).Trim().Split(' ');
                                long.TryParse(parts[0], out seenTicks);
                                struckBefore = parts.Length > 1 && parts[1] == "struck";
                            }
                        }
                        catch { }
                        if (!(struckBefore && seenTicks == hbTicks))
                        {
                            try { File.WriteAllText(statePath, hbTicks.ToString() + " struck"); } catch { }
                            Core.Log("watchdog.log", "Tray heartbeat stale (" + mode + " pid " + hbPid + ", " + (int)hbAge + "s), first strike, waiting one cycle");
                            continue;
                        }
                        Core.Log("watchdog.log", "Tray heartbeat stale (" + mode + " pid " + hbPid + ", " + (int)hbAge + "s) on two consecutive checks, restarting tray");
                        try { target.Kill(); } catch { }
                        try { target.WaitForExit(5000); } catch { }
                        try { File.Delete(statePath); } catch { }
                        Thread.Sleep(2000);
                    }

                    // Fallback: a tray with no per-mode heartbeat file at all
                    // (crashed before its first write, or an older build still
                    // writing the legacy heartbeat.txt). Same two-strike rule
                    // against the combined heartbeat age, tracked in the
                    // legacy watchdog_hb_state.txt.
                    List<Process> unmatched = new List<Process>();
                    foreach (Process p in others)
                    {
                        bool matched = false;
                        foreach (string mode in new string[] { "ui", "headless" })
                        {
                            int hbPid; long t; double a;
                            if (Core.TryReadHeartbeat(mode, out hbPid, out t, out a) && hbPid == p.Id) matched = true;
                        }
                        if (!matched) unmatched.Add(p);
                    }
                    if (unmatched.Count > 0)
                    {
                        double hbAge = Core.HeartbeatAgeSeconds();
                        long hbTicks = 0;
                        try { hbTicks = File.GetLastWriteTimeUtc(Path.Combine(Core.BaseDir, "heartbeat.txt")).Ticks; } catch { }
                        string statePath = Path.Combine(Core.BaseDir, "watchdog_hb_state.txt");
                        long seenTicks = 0;
                        bool struckBefore = false;
                        try
                        {
                            if (File.Exists(statePath))
                            {
                                string[] parts = File.ReadAllText(statePath).Trim().Split(' ');
                                long.TryParse(parts[0], out seenTicks);
                                struckBefore = parts.Length > 1 && parts[1] == "struck";
                            }
                        }
                        catch { }
                        bool stale = false;
                        foreach (Process p in unmatched)
                        {
                            double age = 0;
                            try { age = (DateTime.Now - p.StartTime).TotalSeconds; } catch { }
                            if (age > 120 && hbAge > 150) stale = true;
                        }
                        if (!stale)
                        {
                            try { File.WriteAllText(statePath, hbTicks.ToString()); } catch { }
                        }
                        else if (!(struckBefore && seenTicks == hbTicks))
                        {
                            try { File.WriteAllText(statePath, hbTicks.ToString() + " struck"); } catch { }
                            Core.Log("watchdog.log", "Tray heartbeat stale (" + (int)hbAge + "s, no per-mode file), first strike, waiting one cycle");
                        }
                        else
                        {
                            Core.Log("watchdog.log", "Tray heartbeat stale (" + (int)hbAge + "s, no per-mode file) on two consecutive checks, restarting tray");
                            foreach (Process p in unmatched)
                            {
                                try { p.Kill(); } catch { }
                                try { p.WaitForExit(5000); } catch { }
                            }
                            try { File.Delete(statePath); } catch { }
                            Thread.Sleep(2000);
                        }
                    }
                }

                // A tray from this BaseDir is still running (healthy, or
                // already struck once and waiting a cycle): do not start
                // another one via the scheduled tasks.
                if (others.Count > 0)
                {
                    bool anyAlive = false;
                    foreach (Process p in others)
                    {
                        try { if (!p.HasExited) anyAlive = true; } catch { anyAlive = true; }
                    }
                    if (anyAlive) return;
                }

                if (Core.IsUserStopped()) return;

                // Try the UI tray first; the interactive task only starts when
                // the user actually has a logon session. Require a NEW Session>0
                // tray PID (not a pre-existing dying one) within 15s.
                HashSet<int> before = UiTrayPids(self);
                int rc = RunSchtasks("MuseBridge-Login");
                for (int i = 0; i < 15; i++)
                {
                    Thread.Sleep(1000);
                    HashSet<int> now = UiTrayPids(self);
                    bool fresh = false;
                    foreach (int pid in now) { if (!before.Contains(pid)) fresh = true; }
                    if (fresh)
                    {
                        Core.Log("watchdog.log", "Tray missing, started MuseBridge-Login (UI)");
                        return;
                    }
                }
                if (Core.HasBootTask)
                {
                    Core.Log("watchdog.log", "Tray missing, UI task did not start (schtasks rc=" + rc + "), starting MuseBridge-Boot");
                    RunSchtasks("MuseBridge-Boot");
                }
                else
                {
                    Core.Log("watchdog.log", "Tray missing, UI task did not start (schtasks rc=" + rc + "); no Boot task installed, waiting for next cycle");
                }
            }
            catch (Exception ex)
            {
                try { Core.Log("watchdog.log", "WatchdogCheck error: " + ex.Message); } catch { }
            }
        }
    }

    static class Core
    {
        // ---- MuseBridge settings ----
        // MuseBridgeTray.settings.json next to this exe, written by install
        // step 5 (docs/install-steps.md) with the install-time UserProfile,
        // and by hand when overriding other built-in defaults:
        //   { "JupyterExe": "<venv>\\Scripts\\jupyter.exe",
        //     "UserProfile": "<user profile dir>", "Port": 8888,
        //     "HasBootTask": true|false, "TailscaleExe": "<path>",
        //     "RootDir": "<jupyter root dir>",
        //     "Mode": "full"|"sandbox", "SandboxDir": "<workspace dir>" }
        // Mode defaults to "full" (the original design: highest-privilege
        // tasks, root C:\). "sandbox" is a subset chosen at install time:
        // tasks run Limited (not elevated) and Jupyter's root is locked to
        // SandboxDir (default <MuseForWindows>\workspace). RootDir only
        // limits Jupyter's file browser / Contents API; kernel code still
        // runs as the signed-in user and can read and write that user's
        // files, so sandbox is not a filesystem jail (see docs/bridge-changes.md).
        // Missing file / missing keys fall back to the defaults below, so the
        // tray also runs standalone. No personal path is compiled in.
        public static readonly string BaseDir = InitBaseDir();
        public static readonly string JupyterExe = InitJupyterExe();
        public static readonly string TailscaleExe = InitTailscaleExe();
        public static readonly string UserProfile = InitUserProfile();
        public static readonly int Port = InitPort();
        public static readonly bool HasBootTask = InitHasBootTask();
        public static readonly string Mode = InitMode();
        public static readonly bool Sandbox = Mode == "sandbox";
        public static readonly string SandboxDir = InitSandboxDir();
        public static readonly string RootDir = InitRootDir();
        public static readonly bool IsElevated = InitIsElevated();

        // "headless" for the boot instance, "ui" for the login tray,
        // "watchdog" for --watchdog runs. Set by Program.Main; used to keep
        // heartbeat/state files per process.
        public static string ProcessMode = "ui";

        // Last reason Jupyter was refused to start (Tailscale address
        // unknown). Empty when the last start attempt was fine.
        public static string BindFailureReason = "";
        public static string LastJupyterBindIp = "";

        public static string UserStoppedFlagPath()
        {
            return Path.Combine(BaseDir, "user_stopped.flag");
        }

        public static bool IsUserStopped()
        {
            try { return File.Exists(UserStoppedFlagPath()); }
            catch { return false; }
        }

        public static void InvalidateBindIpCache()
        {
            cachedBindIp = null;
            cachedBindIpSec = -10000;
        }

        public static string GetListeningIp()
        {
            try
            {
                System.Net.IPEndPoint[] listeners =
                    System.Net.NetworkInformation.IPGlobalProperties.GetIPGlobalProperties().GetActiveTcpListeners();
                foreach (System.Net.IPEndPoint ep in listeners)
                {
                    if (ep.Port == Port && ep.AddressFamily == AddressFamily.InterNetwork)
                        return ep.Address.ToString();
                }
            }
            catch { }
            return null;
        }

        public static void DisconnectTailscale(string logFile)
        {
            // Wait briefly if an EnsureTailscale call is unwinding after user_stopped.flag was written.
            for (int i = 0; i < 25; i++)
            {
                if (Thread.VolatileRead(ref tsBusy) == 0) break;
                Thread.Sleep(200);
            }
            Log(logFile, "Running tailscale down");
            RunCapture(TailscaleExe, "down", 30000);
            InvalidateBindIpCache();
        }

        static string InitBaseDir()
        {
            try
            {
                string dir = AppDomain.CurrentDomain.BaseDirectory;
                if (!string.IsNullOrEmpty(dir)) return dir.TrimEnd('\\');
            }
            catch { }
            return Directory.GetCurrentDirectory();
        }

        static Dictionary<string, object> settingsCache;
        static bool settingsLoaded = false;

        static Dictionary<string, object> Settings()
        {
            if (!settingsLoaded)
            {
                settingsLoaded = true;
                try
                {
                    string path = Path.Combine(BaseDir, "MuseBridgeTray.settings.json");
                    if (File.Exists(path))
                    {
                        JavaScriptSerializer ser = new JavaScriptSerializer();
                        settingsCache = ser.Deserialize<Dictionary<string, object>>(
                            File.ReadAllText(path));
                    }
                }
                catch { settingsCache = null; }
            }
            return settingsCache;
        }

        static string SettingString(string key, string fallback)
        {
            try
            {
                Dictionary<string, object> d = Settings();
                if (d == null) return fallback;
                object v;
                if (d.TryGetValue(key, out v) && v != null) return v.ToString();
            }
            catch { }
            return fallback;
        }

        static string InitTailscaleExe()
        {
            string fromSettings = SettingString("TailscaleExe", null);
            if (!string.IsNullOrEmpty(fromSettings) && File.Exists(fromSettings)) return fromSettings;
            // PATH first (a user install or a newer installer location).
            try
            {
                string pathEnv = Environment.GetEnvironmentVariable("PATH");
                if (!string.IsNullOrEmpty(pathEnv))
                {
                    foreach (string dir in pathEnv.Split(';'))
                    {
                        if (string.IsNullOrEmpty(dir)) continue;
                        try
                        {
                            string cand = Path.Combine(dir.Trim(), "tailscale.exe");
                            if (File.Exists(cand)) return cand;
                        }
                        catch { }
                    }
                }
            }
            catch { }
            // Registry: the uninstall entry's InstallLocation, best effort.
            // (Key may not exist on every install; the hardcoded fallback
            // below still applies.)
            try
            {
                using (RegistryKey key = Registry.LocalMachine.OpenSubKey(
                    @"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\Tailscale"))
                {
                    if (key != null)
                    {
                        object loc = key.GetValue("InstallLocation");
                        if (loc != null)
                        {
                            string cand = Path.Combine(loc.ToString(), "tailscale.exe");
                            if (File.Exists(cand)) return cand;
                        }
                        object uninst = key.GetValue("UninstallString");
                        if (uninst != null)
                        {
                            string s = uninst.ToString().Trim().Trim('"');
                            string dir = Path.GetDirectoryName(s);
                            if (!string.IsNullOrEmpty(dir))
                            {
                                string cand = Path.Combine(dir, "tailscale.exe");
                                if (File.Exists(cand)) return cand;
                            }
                        }
                    }
                }
            }
            catch { }
            return @"C:\Program Files\Tailscale\tailscale.exe";
        }

        static string InitMode()
        {
            string m = SettingString("Mode", null);
            if (!string.IsNullOrEmpty(m) &&
                m.Trim().Equals("sandbox", StringComparison.OrdinalIgnoreCase))
                return "sandbox";
            return "full";
        }

        static string InitSandboxDir()
        {
            string fromSettings = SettingString("SandboxDir", null);
            if (!string.IsNullOrWhiteSpace(fromSettings)) return fromSettings.Trim();
            try
            {
                return Path.GetFullPath(Path.Combine(BaseDir, @"..\..\workspace"));
            }
            catch { return @"C:\MuseForWindows\workspace"; }
        }

        static string InitRootDir()
        {
            if (Sandbox)
            {
                // Sandbox locks the served root to the workspace folder,
                // whatever RootDir says; create it so Jupyter can start.
                try { Directory.CreateDirectory(SandboxDir); } catch { }
                return SandboxDir;
            }
            string fromSettings = SettingString("RootDir", null);
            if (!string.IsNullOrWhiteSpace(fromSettings)) return fromSettings.Trim();
            return @"C:\";
        }

        [DllImport("advapi32.dll", SetLastError = true)]
        static extern bool GetTokenInformation(
            IntPtr TokenHandle,
            int TokenInformationClass,
            out uint TokenInformation,
            uint TokenInformationLength,
            out uint ReturnLength);

        const int TokenElevationClass = 20;

        static bool InitIsElevated()
        {
            try
            {
                using (WindowsIdentity id = WindowsIdentity.GetCurrent())
                {
                    WindowsPrincipal p = new WindowsPrincipal(id);
                    if (p.IsInRole(WindowsBuiltInRole.Administrator)) return true;
                    uint elevated;
                    uint retLen;
                    if (GetTokenInformation(id.Token, TokenElevationClass, out elevated, 4, out retLen) && elevated != 0)
                        return true;
                }
            }
            catch { }
            return false;
        }

        public static bool IsSandboxElevationViolation()
        {
            return Sandbox && IsElevated;
        }

        public const string SandboxElevatedMessage =
            "Mode is \"sandbox\" but MuseBridgeTray is running elevated (administrator token); refusing to start Jupyter. " +
            "Fix the scheduled tasks to -RunLevel Limited (docs/install-steps.md Step 6), exit Tray, and restart Tray non-elevated.";

        static string InitJupyterExe()
        {
            string fromSettings = SettingString("JupyterExe", null);
            if (!string.IsNullOrEmpty(fromSettings)) return fromSettings;
            // Unified single-folder layout (strict; never silently launch another folder's venv):
            //   <MuseForWindows>\MuseBridge\Tray\MuseBridgeTray.exe
            //   <MuseForWindows>\jupyter-env\Scripts\jupyter.exe
            try
            {
                return Path.GetFullPath(Path.Combine(BaseDir, @"..\..\jupyter-env\Scripts\jupyter.exe"));
            }
            catch
            {
                return @"C:\MuseForWindows\jupyter-env\Scripts\jupyter.exe";
            }
        }

        static string InitUserProfile()
        {
            string fromSettings = SettingString("UserProfile", null);
            if (!string.IsNullOrEmpty(fromSettings)) return fromSettings;
            string profile = Environment.GetEnvironmentVariable("USERPROFILE");
            return string.IsNullOrEmpty(profile) ? "" : profile;
        }

        static int InitPort()
        {
            string raw = SettingString("Port", null);
            int port;
            if (!string.IsNullOrEmpty(raw) && int.TryParse(raw, out port)
                && port > 0 && port < 65536) return port;
            return 8888;
        }

        static bool InitHasBootTask()
        {
            try
            {
                Dictionary<string, object> d = Settings();
                if (d == null) return true;
                object v;
                if (d.TryGetValue("HasBootTask", out v) && v is bool) return (bool)v;
            }
            catch { }
            return true;
        }

        static readonly object logLock = new object();
        static readonly long startTimestamp = Stopwatch.GetTimestamp();

        public static double NowSec()
        {
            return (Stopwatch.GetTimestamp() - startTimestamp) / (double)Stopwatch.Frequency;
        }

        static readonly Dictionary<string, int> logWriteCounts = new Dictionary<string, int>();

        public static void Log(string logFile, string msg)
        {
            try
            {
                lock (logLock)
                {
                    File.AppendAllText(Path.Combine(BaseDir, logFile),
                        DateTime.Now.ToString("yyyy-MM-dd HH:mm:ss") + " " + msg + "\r\n");
                    int c;
                    logWriteCounts.TryGetValue(logFile, out c);
                    c++;
                    if (c >= 100)
                    {
                        c = 0;
                        RotateLog(logFile, 1024 * 1024);
                    }
                    logWriteCounts[logFile] = c;
                }
            }
            catch { }
        }

        public static void RotateLog(string logFile, long maxBytes)
        {
            try
            {
                string path = Path.Combine(BaseDir, logFile);
                FileInfo fi = new FileInfo(path);
                if (fi.Exists && fi.Length > maxBytes)
                {
                    string old = path + ".1";
                    if (File.Exists(old)) File.Delete(old);
                    File.Move(path, old);
                }
            }
            catch { }
        }

        // Heartbeat file per process mode: heartbeat-ui.txt for the login
        // tray, heartbeat-headless.txt for the boot instance. Content
        // "pid=<pid> mode=<mode> <ISO-8601 UTC>" so the watchdog can tell
        // which process wrote it. The two processes never overwrite each
        // other. The legacy heartbeat.txt is no longer written.
        public static string HeartbeatFileName(string mode)
        {
            return "heartbeat-" + mode + ".txt";
        }

        public static void WriteHeartbeat()
        {
            try
            {
                File.WriteAllText(Path.Combine(BaseDir, HeartbeatFileName(ProcessMode)),
                    "pid=" + Process.GetCurrentProcess().Id + " mode=" + ProcessMode + " " +
                    DateTime.UtcNow.ToString("o"));
            }
            catch { }
        }

        // Reads one mode's heartbeat file. Returns false when the file is
        // missing or unreadable.
        public static bool TryReadHeartbeat(string mode, out int pid, out long ticks, out double ageSeconds)
        {
            pid = -1;
            ticks = 0;
            ageSeconds = 999999;
            try
            {
                string path = Path.Combine(BaseDir, HeartbeatFileName(mode));
                if (!File.Exists(path)) return false;
                ticks = File.GetLastWriteTimeUtc(path).Ticks;
                ageSeconds = (DateTime.UtcNow - File.GetLastWriteTimeUtc(path)).TotalSeconds;
                string text = File.ReadAllText(path);
                foreach (string part in text.Split(' '))
                {
                    if (part.StartsWith("pid=")) int.TryParse(part.Substring(4), out pid);
                }
                return true;
            }
            catch { return false; }
        }

        // Freshest heartbeat across both modes (plus the legacy file, kept
        // as a fallback for mixed old/new builds during upgrade).
        public static double HeartbeatAgeSeconds()
        {
            double best = 999999;
            foreach (string mode in new string[] { "ui", "headless" })
            {
                int pid; long ticks; double age;
                if (TryReadHeartbeat(mode, out pid, out ticks, out age) && age < best) best = age;
            }
            try
            {
                string path = Path.Combine(BaseDir, "heartbeat.txt");
                if (File.Exists(path))
                {
                    double age = (DateTime.UtcNow - File.GetLastWriteTimeUtc(path)).TotalSeconds;
                    if (age < best) best = age;
                }
            }
            catch { }
            return best;
        }

        // ---------- 24h failure budget / needs-attention state ----------
        // Persistent state file: failure_budget.json next to the exe.
        // Fields:
        //   windowStartUtc : ISO-8601 UTC start of the current 24h window
        //   failureCount   : auto-restart failures recorded in this window
        //   budgetLimit    : failures allowed per window (10)
        //   needsAttention : true once failureCount reaches budgetLimit
        //   lastFailureUtc : ISO-8601 UTC of the most recent failure
        //   lastKind       : kind of the most recent failure
        //   ("crash" = Jupyter exited 3x quickly, "health-restart" = 3x
        //   unresponsive restarts in 10 min)
        // When needsAttention is true the tray shows the "attention" state
        // and the headless instance stops auto-starting Jupyter. Only a
        // user action (Restart Jupyter in the tray menu) clears it
        // via ClearFailureBudget(). A new 24h window resets the count.
        public const string FailureBudgetFile = "failure_budget.json";
        public const int FailureBudgetLimit = 10;
        static readonly object budgetLock = new object();

        static Dictionary<string, object> LoadFailureBudget()
        {
            try
            {
                string path = Path.Combine(BaseDir, FailureBudgetFile);
                if (!File.Exists(path)) return null;
                JavaScriptSerializer ser = new JavaScriptSerializer();
                return ser.Deserialize<Dictionary<string, object>>(File.ReadAllText(path));
            }
            catch { return null; }
        }

        static void SaveFailureBudget(Dictionary<string, object> d)
        {
            try
            {
                JavaScriptSerializer ser = new JavaScriptSerializer();
                File.WriteAllText(Path.Combine(BaseDir, FailureBudgetFile), ser.Serialize(d));
            }
            catch { }
        }

        public static bool NeedsAttention()
        {
            lock (budgetLock)
            {
                Dictionary<string, object> d = LoadFailureBudget();
                if (d == null) return false;
                object v;
                if (!d.TryGetValue("needsAttention", out v) || !(v is bool) || !(bool)v) return false;
                // A stale window no longer counts: the next RecordFailure
                // resets it, and the state is reported as clear.
                if (d.TryGetValue("windowStartUtc", out v) && v != null)
                {
                    DateTime start;
                    if (DateTime.TryParse(v.ToString(), null,
                        System.Globalization.DateTimeStyles.RoundtripKind, out start) &&
                        (DateTime.UtcNow - start).TotalHours >= 24) return false;
                }
                return true;
            }
        }

        public static void RecordFailure(string kind)
        {
            lock (budgetLock)
            {
                Dictionary<string, object> d = LoadFailureBudget();
                DateTime now = DateTime.UtcNow;
                int count = 0;
                DateTime windowStart = now;
                if (d != null)
                {
                    object v;
                    if (d.TryGetValue("windowStartUtc", out v) && v != null)
                    {
                        DateTime parsed;
                        if (DateTime.TryParse(v.ToString(), null,
                            System.Globalization.DateTimeStyles.RoundtripKind, out parsed))
                            windowStart = parsed;
                    }
                    if ((now - windowStart).TotalHours < 24 &&
                        d.TryGetValue("failureCount", out v) && v != null)
                    {
                        try { count = Convert.ToInt32(v); } catch { count = 0; }
                    }
                    else
                    {
                        // New window: reset the count and the attention flag.
                        windowStart = now;
                        count = 0;
                    }
                }
                else
                {
                    d = new Dictionary<string, object>();
                }
                count++;
                d["windowStartUtc"] = windowStart.ToString("o");
                d["failureCount"] = count;
                d["budgetLimit"] = FailureBudgetLimit;
                d["needsAttention"] = count >= FailureBudgetLimit;
                d["lastFailureUtc"] = now.ToString("o");
                d["lastKind"] = kind;
                SaveFailureBudget(d);
                if (count >= FailureBudgetLimit)
                {
                    Log("tray.log", "Failure budget exhausted: " + count + "/" + FailureBudgetLimit +
                        " auto-restart failures in 24h (last: " + kind + "); needs attention, auto-start paused until the user restarts Jupyter");
                    Log("headless.log", "Failure budget exhausted: " + count + "/" + FailureBudgetLimit +
                        " auto-restart failures in 24h (last: " + kind + "); needs attention, auto-start paused until the user restarts Jupyter");
                }
            }
        }

        public static void ClearFailureBudget()
        {
            lock (budgetLock)
            {
                try { File.Delete(Path.Combine(BaseDir, FailureBudgetFile)); } catch { }
            }
        }

        public static string RunCapture(string exe, string args, int timeoutMs)
        {
            try
            {
                ProcessStartInfo psi = new ProcessStartInfo(exe, args);
                psi.UseShellExecute = false;
                psi.CreateNoWindow = true;
                psi.RedirectStandardOutput = true;
                psi.RedirectStandardError = true;
                StringBuilder sb = new StringBuilder();
                using (Process p = new Process())
                {
                    p.StartInfo = psi;
                    p.OutputDataReceived += delegate(object s, DataReceivedEventArgs e)
                    { if (e.Data != null) { lock (sb) sb.AppendLine(e.Data); } };
                    p.ErrorDataReceived += delegate(object s, DataReceivedEventArgs e)
                    { if (e.Data != null) { lock (sb) sb.AppendLine(e.Data); } };
                    p.Start();
                    p.BeginOutputReadLine();
                    p.BeginErrorReadLine();
                    if (!p.WaitForExit(timeoutMs))
                    {
                        try { p.Kill(); } catch { }
                        p.WaitForExit(3000);
                    }
                    else
                    {
                        p.WaitForExit();
                    }
                    try { p.CancelOutputRead(); } catch { }
                    try { p.CancelErrorRead(); } catch { }
                    try { p.StandardOutput.Close(); } catch { }
                    try { p.StandardError.Close(); } catch { }
                }
                lock (sb) return sb.ToString();
            }
            catch { return ""; }
        }

        // ---------- Tailscale ----------

        static Dictionary<string, object> ParseStatus(string json)
        {
            if (string.IsNullOrEmpty(json)) return null;
            try
            {
                JavaScriptSerializer ser = new JavaScriptSerializer();
                ser.MaxJsonLength = 4 * 1024 * 1024;
                return ser.Deserialize<Dictionary<string, object>>(json);
            }
            catch { return null; }
        }

        public static string GetStatusJson()
        {
            return RunCapture(TailscaleExe, "status --json", 10000);
        }

        public static string GetBackendState(string json)
        {
            Dictionary<string, object> d = ParseStatus(json);
            if (d == null) return string.IsNullOrEmpty(json) ? "(no response)" : "(unknown)";
            object v;
            if (d.TryGetValue("BackendState", out v) && v != null) return v.ToString();
            return "(unknown)";
        }

        public static bool IsOnline(string json)
        {
            Dictionary<string, object> d = ParseStatus(json);
            if (d == null) return false;
            object v;
            if (!d.TryGetValue("BackendState", out v) || v == null || v.ToString() != "Running") return false;
            object selfObj;
            if (!d.TryGetValue("Self", out selfObj)) return false;
            Dictionary<string, object> self = selfObj as Dictionary<string, object>;
            if (self == null) return false;
            object online;
            if (!self.TryGetValue("Online", out online)) return false;
            return online is bool && (bool)online;
        }

        public static bool CheckTailscale()
        {
            return IsOnline(GetStatusJson());
        }

        // The Tailscale IPv4 address of this machine, from
        // `tailscale status --json` (Self.TailscaleIPs, first IPv4 entry).
        // Returns null when Tailscale is not responding or reports no IPv4
        // address. Jupyter is bound to this address; there is no fallback
        // to 0.0.0.0 anywhere in the tray.
        public static string GetTailscaleIPv4()
        {
            try
            {
                Dictionary<string, object> d = ParseStatus(GetStatusJson());
                if (d == null) return null;
                object selfObj;
                if (!d.TryGetValue("Self", out selfObj)) return null;
                Dictionary<string, object> self = selfObj as Dictionary<string, object>;
                if (self == null) return null;
                object ipsObj;
                if (!self.TryGetValue("TailscaleIPs", out ipsObj)) return null;
                ArrayList ips = ipsObj as ArrayList;
                if (ips == null) return null;
                foreach (object ip in ips)
                {
                    if (ip == null) continue;
                    string s = ip.ToString();
                    if (!string.IsNullOrEmpty(s) && s.IndexOf('.') >= 0 && s.IndexOf(':') < 0) return s;
                }
                return null;
            }
            catch { return null; }
        }

        static string cachedBindIp = null;
        static double cachedBindIpSec = -10000;

        // Cached bind address. A found address is cached for 5 minutes; a
        // miss (Tailscale down) is cached for 60 seconds so a failing
        // lookup does not stall every start/health check with a 10s
        // `tailscale status` call.
        public static string GetBindIp()
        {
            double now = NowSec();
            if (cachedBindIp != null)
            {
                if (now - cachedBindIpSec < 300) return cachedBindIp;
            }
            else if (now - cachedBindIpSec < 60 && cachedBindIpSec > -10000)
            {
                return null;
            }
            string ip = GetTailscaleIPv4();
            cachedBindIp = ip;
            cachedBindIpSec = now;
            return ip;
        }

        static int tsBusy = 0;
        static double lastNeedsLoginLogSec = -10000;

        public static bool EnsureTailscale(string logFile)
        {
            if (IsUserStopped())
            {
                Log(logFile, "user_stopped.flag present; skipping EnsureTailscale");
                return false;
            }
            if (Interlocked.CompareExchange(ref tsBusy, 1, 0) != 0)
            {
                // Another repair is already running; just report current state.
                return CheckTailscale();
            }
            try
            {
                if (IsUserStopped())
                {
                    Log(logFile, "user_stopped.flag present; skipping EnsureTailscale");
                    return false;
                }
                string json = GetStatusJson();
                if (IsOnline(json)) { cachedBindIp = null; cachedBindIpSec = -10000; return true; }

                string state = GetBackendState(json);
                if (state == "(no response)" || state == "(unknown)")
                {
                    // Service repair via sc.exe needs admin rights. A
                    // non-elevated tray must not attempt it: the calls
                    // fail, and the tray must say so plainly instead of
                    // silently looping.
                    if (!IsElevated)
                    {
                        Log(logFile, "Tailscale service not responding (" + state + ") and tray is not elevated; skipping service repair (sc.exe needs admin). Start Tailscale once as admin, or sign in again.");
                        return false;
                    }
                    if (IsUserStopped()) { Log(logFile, "user_stopped.flag detected during EnsureTailscale; aborting"); return false; }
                    Log(logFile, "Tailscale service not responding (" + state + "), starting service");
                    RunCapture("sc.exe", "start Tailscale", 20000);
                    Thread.Sleep(3000);
                    if (IsUserStopped()) { Log(logFile, "user_stopped.flag detected during EnsureTailscale; aborting"); return false; }
                    json = GetStatusJson();
                    if (IsOnline(json)) { Log(logFile, "Tailscale online after service start"); cachedBindIp = null; cachedBindIpSec = -10000; return true; }
                    state = GetBackendState(json);
                    if (state == "(no response)" || state == "(unknown)")
                    {
                        if (IsUserStopped()) { Log(logFile, "user_stopped.flag detected during EnsureTailscale; aborting"); return false; }
                        Log(logFile, "Tailscale service still down, resetting start type to auto");
                        RunCapture("sc.exe", "config Tailscale start= auto", 15000);
                        if (IsUserStopped()) { Log(logFile, "user_stopped.flag detected during EnsureTailscale; aborting"); return false; }
                        RunCapture("sc.exe", "start Tailscale", 20000);
                        Thread.Sleep(3000);
                        if (IsUserStopped()) { Log(logFile, "user_stopped.flag detected during EnsureTailscale; aborting"); return false; }
                        json = GetStatusJson();
                        if (IsOnline(json)) { Log(logFile, "Tailscale online after service config reset"); cachedBindIp = null; cachedBindIpSec = -10000; return true; }
                        state = GetBackendState(json);
                    }
                }

                if (state == "NeedsLogin")
                {
                    if (NowSec() - lastNeedsLoginLogSec > 600)
                    {
                        lastNeedsLoginLogSec = NowSec();
                        Log(logFile, "Tailscale needs login (BackendState=NeedsLogin); manual sign-in required");
                    }
                    return false;
                }

                if (IsUserStopped()) { Log(logFile, "user_stopped.flag detected during EnsureTailscale; aborting"); return false; }
                Log(logFile, "Tailscale not online (BackendState=" + state + "), running tailscale up");
                RunCapture(TailscaleExe, "up", 30000);
                string lastState = "";
                for (int i = 0; i < 45; i++)
                {
                    if (IsUserStopped()) { Log(logFile, "user_stopped.flag detected during EnsureTailscale; aborting"); return false; }
                    Thread.Sleep(2000);
                    if (IsUserStopped()) { Log(logFile, "user_stopped.flag detected during EnsureTailscale; aborting"); return false; }
                    json = GetStatusJson();
                    if (IsOnline(json)) { Log(logFile, "Tailscale online"); cachedBindIp = null; cachedBindIpSec = -10000; return true; }
                    string st = GetBackendState(json);
                    if (st != lastState) { Log(logFile, "Tailscale BackendState=" + st); lastState = st; }
                    if (st == "NeedsLogin") break;
                }
                Log(logFile, "Tailscale still not online after 90s (BackendState=" + GetBackendState(json) + ")");
                return false;
            }
            finally
            {
                Interlocked.Exchange(ref tsBusy, 0);
            }
        }

        // ---------- Jupyter ----------

        public static bool PortListening()
        {
            try
            {
                // No socket is created: ask the OS for the listener table.
                // (Socket connect probes leak GC-deferred Event handles and
                // leave TIME_WAIT entries at 20 checks/min.)
                System.Net.IPEndPoint[] listeners =
                    System.Net.NetworkInformation.IPGlobalProperties.GetIPGlobalProperties().GetActiveTcpListeners();
                foreach (System.Net.IPEndPoint ep in listeners)
                {
                    if (ep.Port == Port) return true;
                }
                return false;
            }
            catch { return false; }
        }

        public static int FindPidByPort()
        {
            string s = RunCapture("netstat.exe", "-ano", 15000);
            string[] lines = s.Split(new string[] { "\r\n", "\n" }, StringSplitOptions.RemoveEmptyEntries);
            string preferredAddr = !string.IsNullOrEmpty(cachedBindIp) ? (cachedBindIp + ":" + Port) : null;
            int fallbackPid = -1;
            foreach (string line in lines)
            {
                string[] parts = line.Split(new char[] { ' ' }, StringSplitOptions.RemoveEmptyEntries);
                if (parts.Length >= 5 && parts[0] == "TCP" &&
                    parts[1].EndsWith(":" + Port) && parts[3] == "LISTENING")
                {
                    int pid;
                    if (int.TryParse(parts[4], out pid))
                    {
                        if (preferredAddr != null &&
                            string.Equals(parts[1], preferredAddr, StringComparison.OrdinalIgnoreCase))
                            return pid;
                        if (fallbackPid <= 0) fallbackPid = pid;
                    }
                }
            }
            return fallbackPid;
        }

        // Read `home = ...` from the venv's pyvenv.cfg (if present) so we can
        // recognize the base Python interpreter launched by the venv shim
        // without trusting arbitrary executables outside the venv.
        static string GetVenvBaseHome(string venvDir)
        {
            try
            {
                if (string.IsNullOrEmpty(venvDir)) return null;
                string cfg = Path.Combine(venvDir, "pyvenv.cfg");
                if (!File.Exists(cfg)) return null;
                foreach (string raw in File.ReadAllLines(cfg))
                {
                    int eq = raw.IndexOf('=');
                    if (eq <= 0) continue;
                    if (string.Equals(raw.Substring(0, eq).Trim(), "home", StringComparison.OrdinalIgnoreCase))
                    {
                        string val = raw.Substring(eq + 1).Trim();
                        if (!string.IsNullOrEmpty(val))
                            return Path.GetFullPath(val).TrimEnd('\\');
                    }
                }
            }
            catch { }
            return null;
        }

        // Verify that a specific PID is OUR Jupyter running from this install's
        // venv: the executable must live inside this venv (or be the base
        // python.exe / pythonw.exe pointed to by pyvenv.cfg when the venv
        // launcher shim delegates to base Python), AND the command line must
        // reference this venv / JupyterExe and invoke Jupyter. A look-alike
        // binary that merely puts venvDir in its arguments, another install's
        // Jupyter (e.g. Anaconda), or a non-Jupyter process returns false.
        public static bool IsOurJupyterPid(int pid, out string ownerExe)
        {
            ownerExe = null;
            if (pid <= 0) return false;
            try
            {
                string fullJupyterExe = Path.GetFullPath(JupyterExe);
                string venvDir = Path.GetDirectoryName(Path.GetDirectoryName(fullJupyterExe));
                if (!string.IsNullOrEmpty(venvDir)) venvDir = venvDir.TrimEnd('\\');
                string venvPrefix = !string.IsNullOrEmpty(venvDir) ? (venvDir + Path.DirectorySeparatorChar) : null;
                string venvScriptsPrefix = !string.IsNullOrEmpty(venvDir)
                    ? (Path.Combine(venvDir, "Scripts") + Path.DirectorySeparatorChar)
                    : null;
                string venvBaseHome = GetVenvBaseHome(venvDir);

                using (ManagementObjectSearcher searcher = new ManagementObjectSearcher(
                    "SELECT ExecutablePath, CommandLine FROM Win32_Process WHERE ProcessId = " + pid))
                {
                    foreach (ManagementObject mo in searcher.Get())
                    {
                        object ep = mo["ExecutablePath"];
                        object cl = mo["CommandLine"];
                        ownerExe = ep != null ? ep.ToString() : null;
                        string cmd = cl != null ? cl.ToString() : "";
                        if (string.IsNullOrEmpty(ownerExe)) return false;

                        string normExe = Path.GetFullPath(ownerExe);
                        string exeDir = Path.GetDirectoryName(normExe);
                        if (!string.IsNullOrEmpty(exeDir)) exeDir = exeDir.TrimEnd('\\');
                        string exeName = Path.GetFileName(normExe);

                        bool exeInVenv = venvPrefix != null &&
                            normExe.StartsWith(venvPrefix, StringComparison.OrdinalIgnoreCase);
                        bool exeIsPython =
                            string.Equals(exeName, "python.exe", StringComparison.OrdinalIgnoreCase) ||
                            string.Equals(exeName, "pythonw.exe", StringComparison.OrdinalIgnoreCase);
                        bool exeIsVenvBasePython = exeIsPython && (
                            string.IsNullOrEmpty(venvBaseHome) ||
                            string.Equals(exeDir, venvBaseHome, StringComparison.OrdinalIgnoreCase));

                        if (!exeInVenv && !exeIsVenvBasePython) return false;

                        // Direct venv jupyter launcher executable (e.g. jupyter-lab.exe / jupyter.exe).
                        if (venvScriptsPrefix != null &&
                            normExe.StartsWith(venvScriptsPrefix, StringComparison.OrdinalIgnoreCase) &&
                            exeName.StartsWith("jupyter", StringComparison.OrdinalIgnoreCase))
                            return true;

                        bool cmdHasVenv =
                            (venvPrefix != null && cmd.IndexOf(venvPrefix, StringComparison.OrdinalIgnoreCase) >= 0) ||
                            cmd.IndexOf(fullJupyterExe, StringComparison.OrdinalIgnoreCase) >= 0;
                        bool cmdIsJupyter =
                            cmd.IndexOf("jupyter-lab", StringComparison.OrdinalIgnoreCase) >= 0 ||
                            cmd.IndexOf("jupyter.exe", StringComparison.OrdinalIgnoreCase) >= 0 ||
                            cmd.IndexOf("jupyterlab", StringComparison.OrdinalIgnoreCase) >= 0 ||
                            cmd.IndexOf("jupyter_server", StringComparison.OrdinalIgnoreCase) >= 0 ||
                            (venvScriptsPrefix != null &&
                             cmd.IndexOf(venvScriptsPrefix + "jupyter", StringComparison.OrdinalIgnoreCase) >= 0);

                        return (exeInVenv || cmdHasVenv) && cmdIsJupyter;
                    }
                }
            }
            catch { }
            return false;
        }

        public static bool IsOurJupyterPid(int pid)
        {
            string ignored;
            return IsOurJupyterPid(pid, out ignored);
        }

        public static bool JupyterProcessExists()
        {
            try
            {
                Process[] a = Process.GetProcessesByName("jupyter-lab");
                bool found = a.Length > 0;
                foreach (Process p in a) p.Dispose();
                if (found) return true;
                Process[] b = Process.GetProcessesByName("jupyter");
                found = b.Length > 0;
                foreach (Process p in b) p.Dispose();
                return found;
            }
            catch { }
            return false;
        }

        // Unauthenticated GET probe of one Jupyter endpoint on the Tailscale
        // bind address. Returns false when no bind address is known
        // (Tailscale down): probing 127.0.0.1 instead would be a false
        // negative, because Jupyter never binds localhost, and a false
        // negative here is what used to kill a healthy Jupyter. Callers
        // that need to tell "cannot probe" from "probed and unhealthy"
        // must check GetBindIp() themselves before calling this.
        // True when the response looks like a Jupyter server:
        // HTTP 200 with a Tornado Server header, or a body containing
        // _xsrf / Jupyter (login page) or started / kernels (api/status).
        static bool ProbeHttp(string path)
        {
            try
            {
                string host = GetBindIp();
                if (string.IsNullOrEmpty(host)) return false;
                HttpWebRequest req = (HttpWebRequest)WebRequest.Create(
                    "http://" + host + ":" + Port + path);
                req.Timeout = 4000;
                req.Method = "GET";
                req.KeepAlive = false;
                req.Proxy = null;
                using (HttpWebResponse resp = (HttpWebResponse)req.GetResponse())
                {
                    if (resp.StatusCode != HttpStatusCode.OK) return false;
                    string server = resp.Headers["Server"];
                    if (server != null && server.IndexOf("Tornado", StringComparison.OrdinalIgnoreCase) >= 0)
                        return true;
                    using (StreamReader sr = new StreamReader(resp.GetResponseStream()))
                    {
                        char[] buf = new char[8192];
                        int n = sr.Read(buf, 0, buf.Length);
                        string body = new string(buf, 0, n);
                        return body.IndexOf("_xsrf", StringComparison.OrdinalIgnoreCase) >= 0 ||
                               body.IndexOf("Jupyter", StringComparison.OrdinalIgnoreCase) >= 0 ||
                               body.IndexOf("started", StringComparison.OrdinalIgnoreCase) >= 0 ||
                               body.IndexOf("kernels", StringComparison.OrdinalIgnoreCase) >= 0;
                    }
                }
            }
            catch (WebException ex)
            {
                if (ex.Response != null)
                {
                    using (HttpWebResponse resp = (HttpWebResponse)ex.Response)
                    {
                        return resp.StatusCode == HttpStatusCode.OK;
                    }
                }
                return false;
            }
            catch { return false; }
        }

        // Healthy means BOTH the owning process on our port is verified to be
        // OUR Jupyter from this install's venv AND /login responds like Jupyter.
        // Checking ownership here ensures MonitorLoop/Headless never flip Tray
        // back to green when a look-alike service or another install's Jupyter
        // holds the port.
        public static bool JupyterHealthy()
        {
            int ownerPid; string ownerExe;
            if (!PortOwnerIsOurJupyter(out ownerPid, out ownerExe)) return false;
            return ProbeHttp("/login");
        }

        // Identity of the process listening on our port: PID plus its
        // executable path and command line (via WMI). The HTTP probes alone
        // only prove the listener answers like Jupyter; a look-alike local
        // service could fake those answers and harvest the login password
        // from whoever connects next. Adoption and health checks therefore
        // also require the owning process to be our Jupyter from this
        // install's venv (IsOurJupyterPid). Anything else -- unknown PID, WMI
        // failure, executable outside the venv -- is NOT adopted and NOT
        // reported healthy: the caller reports a port conflict and the user
        // removes the owner. No password is ever sent by Tray itself; this
        // guards adoption and status so Muse is never pointed at a fake endpoint.
        public static bool PortOwnerIsOurJupyter(out int ownerPid, out string ownerExe)
        {
            ownerPid = FindPidByPort();
            ownerExe = null;
            if (ownerPid <= 0) return false;
            return IsOurJupyterPid(ownerPid, out ownerExe);
        }

        // Is the process listening on our port really OUR Jupyter? Both
        // checks must pass: the owning process runs from this install's
        // venv (PortOwnerIsOurJupyter) AND it answers like Jupyter on
        // /api/status or /login. A non-Jupyter process, another install's
        // Jupyter, or a look-alike service fails and must NOT be adopted.
        public static bool IsOurJupyter()
        {
            int ownerPid; string ownerExe;
            if (!PortOwnerIsOurJupyter(out ownerPid, out ownerExe)) return false;
            if (ProbeHttp("/api/status")) return true;
            return ProbeHttp("/login");
        }

        // Returns the started cmd process, or null when an existing/starting
        // Jupyter was adopted (adopted=true) instead of starting a duplicate.
        // When the port is already held by something that is NOT our Jupyter,
        // conflict=true and nothing is adopted or started: the caller must
        // show the conflict state and tell the user how to find the owner
        // (netstat -ano).
        public static Process StartJupyterGuarded(string logFile, out bool adopted, out bool conflict)
        {
            adopted = false;
            conflict = false;
            if (IsSandboxElevationViolation())
            {
                Log(logFile, "ERROR: " + SandboxElevatedMessage);
                return null;
            }
            if (IsUserStopped())
            {
                Log(logFile, "user_stopped.flag present; skipping Jupyter start");
                return null;
            }
            if (PortListening())
            {
                if (string.IsNullOrEmpty(GetBindIp()))
                {
                    // Tailscale is down: the port is listening but we
                    // cannot tell whose Jupyter it is (ProbeHttp needs
                    // the bind IP). Neither adopt nor call it a conflict;
                    // the monitor loop retries once Tailscale recovers.
                    Log(logFile, "Port " + Port + " is listening but no Tailscale bind IP is available; cannot verify whose Jupyter it is, skipping adoption (not a conflict)");
                    return null;
                }
                if (IsOurJupyter())
                {
                    Log(logFile, "Adopted existing Jupyter on port " + Port + " (verified: owner process in this install venv + /api/status or /login probe)");
                    adopted = true;
                    return null;
                }
                int ownerPid = FindPidByPort();
                conflict = true;
                Log(logFile, "Port " + Port + " is held by a process that is not our Jupyter (pid " +
                    (ownerPid > 0 ? ownerPid.ToString() : "unknown") +
                    "); not adopting. Find the owner with: netstat -ano | findstr :" + Port);
                return null;
            }
            if (JupyterProcessExists())
            {
                Log(logFile, "Jupyter process exists but port not listening yet, waiting");
                for (int i = 0; i < 20; i++)
                {
                    Thread.Sleep(1000);
                    if (PortListening())
                    {
                        if (string.IsNullOrEmpty(GetBindIp()))
                        {
                            Log(logFile, "Port " + Port + " is listening but no Tailscale bind IP is available; cannot verify whose Jupyter it is, skipping adoption (not a conflict)");
                            return null;
                        }
                        if (IsOurJupyter())
                        {
                            Log(logFile, "Adopted existing Jupyter on port " + Port);
                            adopted = true;
                            return null;
                        }
                        int ownerPid = FindPidByPort();
                        conflict = true;
                        Log(logFile, "Port " + Port + " is held by a process that is not our Jupyter (pid " +
                            (ownerPid > 0 ? ownerPid.ToString() : "unknown") +
                            "); not adopting. Find the owner with: netstat -ano | findstr :" + Port);
                        return null;
                    }
                    if (!JupyterProcessExists()) break;
                }
            }
            return StartJupyterProcess(logFile);
        }

        // Backwards-compatible overload (no conflict reporting).
        public static Process StartJupyterGuarded(string logFile, out bool adopted)
        {
            bool conflict;
            return StartJupyterGuarded(logFile, out adopted, out conflict);
        }

        // ---- The bridge's own Jupyter and IPython settings ----
        // Kept in Tray\jupyter-home so the bridge and the user's own Jupyter
        // never share a password, settings, or extensions, and so deleting
        // the install folder leaves nothing behind.
        public const string JupyterHomeName = "jupyter-home";
        const string ServerConfigName = "jupyter_server_config.json";

        // Returns the folder, or null to go on using the shared one (only
        // when an older install keeps its password where it cannot be read
        // from here; switching anyway would lock Muse out).
        public static string PrepareJupyterHome(string baseDir, string sharedConfigDir, string logFile)
        {
            try
            {
                string home = Path.Combine(baseDir, JupyterHomeName);
                string config = Path.Combine(home, "config");
                Directory.CreateDirectory(home);
                MakePrivate(home);
                Directory.CreateDirectory(config);
                Directory.CreateDirectory(Path.Combine(home, "runtime"));
                Directory.CreateDirectory(Path.Combine(home, "ipython"));

                string own = Path.Combine(config, ServerConfigName);
                string section, key, hash;
                if (ReadPasswordHash(own, out section, out key, out hash)) return home;

                // First start after an update: bring the password over, so
                // nobody has to set it or pair again. The user's own file is
                // only read, and only the password is taken from it.
                if (ReadPasswordHash(Path.Combine(sharedConfigDir, ServerConfigName), out section, out key, out hash))
                {
                    if (File.Exists(own)) { Log(logFile, "Bridge settings have no password; still using " + sharedConfigDir); return null; }
                    Dictionary<string, object> inner = new Dictionary<string, object>();
                    inner[key] = hash;
                    Dictionary<string, object> outer = new Dictionary<string, object>();
                    outer[section] = inner;
                    File.WriteAllText(own, new JavaScriptSerializer().Serialize(outer), new UTF8Encoding(false));
                    Log(logFile, "Copied the Jupyter password setting into the bridge's own folder");
                    return home;
                }
                if (File.Exists(Path.Combine(sharedConfigDir, "jupyter_server_config.py")))
                {
                    Log(logFile, "Jupyter is set up in jupyter_server_config.py; still using " + sharedConfigDir +
                        ". Set a password with install step 4 to separate the bridge.");
                    return null;
                }
                Log(logFile, "No Jupyter password is set. Do install step 4.");
                return home;
            }
            catch (Exception ex)
            {
                Log(logFile, "Could not prepare the bridge's own Jupyter folder, using the shared one: " + ex.GetType().Name);   // the message can quote the password setting
                return null;
            }
        }

        // Jupyter Server 2 keeps the hash in IdentityProvider.hashed_password,
        // older versions in ServerApp.password.
        static bool ReadPasswordHash(string file, out string section, out string key, out string hash)
        {
            section = key = hash = null;
            if (!File.Exists(file)) return false;
            Dictionary<string, object> root = new JavaScriptSerializer().DeserializeObject(File.ReadAllText(file)) as Dictionary<string, object>;
            if (root == null) return false;
            string[,] places = { { "IdentityProvider", "hashed_password" }, { "PasswordIdentityProvider", "hashed_password" }, { "ServerApp", "password" } };
            for (int i = 0; i < places.GetLength(0); i++)
            {
                object inner, value;
                if (!root.TryGetValue(places[i, 0], out inner)) continue;
                Dictionary<string, object> d = inner as Dictionary<string, object>;
                if (d == null || !d.TryGetValue(places[i, 1], out value) || !(value is string) || ((string)value).Length == 0) continue;
                section = places[i, 0];
                key = places[i, 1];
                hash = (string)value;
                return true;
            }
            return false;
        }

        // Only this account, Administrators, and SYSTEM. The folder holds the
        // password hash and the keys of running kernels.
        static void MakePrivate(string dir)
        {
            if (Directory.GetAccessControl(dir).AreAccessRulesProtected) return;
            DirectorySecurity rules = new DirectorySecurity();
            rules.SetAccessRuleProtection(true, false);
            foreach (SecurityIdentifier who in new SecurityIdentifier[] {
                WindowsIdentity.GetCurrent().User,
                new SecurityIdentifier(WellKnownSidType.LocalSystemSid, null),
                new SecurityIdentifier(WellKnownSidType.BuiltinAdministratorsSid, null) })
            {
                rules.AddAccessRule(new FileSystemAccessRule(who, FileSystemRights.FullControl,
                    InheritanceFlags.ContainerInherit | InheritanceFlags.ObjectInherit, PropagationFlags.None, AccessControlType.Allow));
            }
            Directory.SetAccessControl(dir, rules);
        }

        static void UseOwnSettings(ProcessStartInfo psi, string logFile)
        {
            string shared = psi.EnvironmentVariables["JUPYTER_CONFIG_DIR"];
            if (string.IsNullOrEmpty(shared)) shared = Path.Combine(psi.EnvironmentVariables["USERPROFILE"] ?? "", ".jupyter");
            string home = PrepareJupyterHome(BaseDir, shared, logFile);
            if (home != null)
            {
                psi.EnvironmentVariables["JUPYTER_CONFIG_DIR"] = Path.Combine(home, "config");
                psi.EnvironmentVariables["JUPYTER_RUNTIME_DIR"] = Path.Combine(home, "runtime");
                psi.EnvironmentVariables["IPYTHONDIR"] = Path.Combine(home, "ipython");
                // Settings the user made for their own Jupyter.
                foreach (string name in new string[] { "JUPYTER_CONFIG_PATH", "JUPYTER_NO_CONFIG", "JUPYTER_TOKEN", "JUPYTERLAB_SETTINGS_DIR", "JUPYTERLAB_WORKSPACES_DIR" })
                    psi.EnvironmentVariables.Remove(name);
            }
            // The python3 kernel always comes from jupyter-env, even if
            // another Python registered one of the same name for this user.
            psi.EnvironmentVariables["JUPYTER_PREFER_ENV_PATH"] = "1";
        }

        static double lastBindFailLogSec = -10000;

        static Process StartJupyterProcess(string logFile)
        {
            if (IsSandboxElevationViolation())
            {
                Log(logFile, "ERROR: " + SandboxElevatedMessage);
                return null;
            }
            if (IsUserStopped())
            {
                Log(logFile, "user_stopped.flag present; skipping Jupyter start");
                return null;
            }
            RotateLog("jupyter.log", 5 * 1024 * 1024);

            // Bind to the Tailscale IPv4 address. If it cannot be
            // determined, refuse to start: silently falling back to
            // 0.0.0.0 would expose Jupyter on every network (including
            // public Wi-Fi). The caller reports BindFailureReason to the
            // user; the log line is throttled to once a minute.
            string bindIp = GetBindIp();
            if (string.IsNullOrEmpty(bindIp))
            {
                BindFailureReason = "Could not determine the Tailscale IPv4 address (tailscale status gave no address); Jupyter was not started, and will not fall back to 0.0.0.0.";
                if (NowSec() - lastBindFailLogSec > 60)
                {
                    lastBindFailLogSec = NowSec();
                    Log(logFile, "Refusing to start Jupyter: " + BindFailureReason);
                }
                return null;
            }
            BindFailureReason = "";

            // Redirect output straight to the log file via cmd, so Jupyter's
            // output handles survive tray restarts (no pipe orphaning).
            // The served root is passed explicitly with
            // --ServerApp.root_dir instead of relying on WorkingDirectory.
            // Double trailing backslashes before the closing quote so Windows
            // CommandLineToArgvW does not treat \" (e.g. "C:\") as an escaped quote.
            string quotedRootDir = RootDir;
            int trailingSlashes = 0;
            for (int i = quotedRootDir.Length - 1; i >= 0 && quotedRootDir[i] == '\\'; i--) trailingSlashes++;
            if (trailingSlashes > 0) quotedRootDir += new string('\\', trailingSlashes);
            string cmdArgs = "/c \"\"" + JupyterExe + "\" lab --ip=" + bindIp + " --port=" + Port +
                " --no-browser --ServerApp.port_retries=0 --ServerApp.root_dir=\"" + quotedRootDir +
                "\" >> \"" +
                Path.Combine(BaseDir, "jupyter.log") + "\" 2>&1\"";
            ProcessStartInfo psi = new ProcessStartInfo("cmd.exe", cmdArgs);
            psi.WorkingDirectory = BaseDir;
            psi.UseShellExecute = false;
            psi.CreateNoWindow = true;

            string profile = Environment.GetEnvironmentVariable("USERPROFILE");
            if (!string.IsNullOrEmpty(UserProfile) && !string.Equals(profile, UserProfile, StringComparison.OrdinalIgnoreCase))
            {
                psi.EnvironmentVariables["USERPROFILE"] = UserProfile;
                psi.EnvironmentVariables["HOME"] = UserProfile;
                psi.EnvironmentVariables["APPDATA"] = UserProfile + @"\AppData\Roaming";
                psi.EnvironmentVariables["LOCALAPPDATA"] = UserProfile + @"\AppData\Local";
                psi.EnvironmentVariables["HOMEDRIVE"] = UserProfile.Length >= 2
                    ? UserProfile.Substring(0, 2) : "C:";
                psi.EnvironmentVariables["HOMEPATH"] = UserProfile.Length > 2
                    ? UserProfile.Substring(2) : @"\Users\Default";
                psi.EnvironmentVariables["TEMP"] = UserProfile + @"\AppData\Local\Temp";
                psi.EnvironmentVariables["TMP"] = UserProfile + @"\AppData\Local\Temp";
                Log(logFile, "Adjusted child env USERPROFILE to " + UserProfile +
                    " (was " + (profile == null ? "(null)" : profile) + ")");
            }
            try { UseOwnSettings(psi, logFile); }
            catch (Exception ex)
            {
                // Jupyter must still start: without it nobody can reach this PC.
                Log(logFile, "Could not set the bridge's own Jupyter settings, using the shared ones: " + ex.GetType().Name);
            }

            Process p = new Process();
            p.StartInfo = psi;
            p.EnableRaisingEvents = true;
            p.Exited += delegate(object s, EventArgs e)
            { Log(logFile, "Jupyter process exited"); };
            p.Start();
            LastJupyterBindIp = bindIp;
            Log(logFile, "Jupyter started, pid " + p.Id);
            return p;
        }

        public static void KillPidTree(int pid, string logFile)
        {
            if (pid <= 0) return;
            Log(logFile, "Killing pid " + pid);
            RunCapture("taskkill.exe", "/PID " + pid + " /T /F", 20000);
        }

        // Kill whoever owns the Jupyter port, but only if it is really OUR
        // Jupyter from this install's venv. Returns false when a foreign
        // process (including another install's Jupyter) holds the port.
        public static bool KillPortOwnerIfJupyter(string logFile)
        {
            int pid = FindPidByPort();
            if (pid <= 0) return true;
            if (!IsOurJupyterPid(pid))
            {
                Log(logFile, "Port " + Port + " held by non-ours pid " + pid + "; not killing");
                return false;
            }
            KillPidTree(pid, logFile);
            return true;
        }

        public static bool UiActiveExists()
        {
            // The UI tray creates this mutex in Global\ when it can, Local\
            // when it cannot (non-elevated); check both namespaces first.
            foreach (string ns in new string[] { "Global\\", "Local\\" })
            {
                try
                {
                    Mutex m = Mutex.OpenExisting(ns + "MuseBridgeUIActive");
                    m.Close();
                    return true;
                }
                catch (UnauthorizedAccessException) { }
                catch { }
            }
            // Cross-session non-elevated fallback (sandbox mode): a Limited
            // Session 0 S4U headless instance cannot see a Limited Session 1
            // UI tray's Local\ mutex, and neither has SeCreateGlobalPrivilege
            // for Global\. Fall back to checking whether heartbeat-ui.txt
            // names a live interactive MuseBridgeTray process in Session > 0.
            try
            {
                int uiPid; long ticks; double age;
                int self = Process.GetCurrentProcess().Id;
                if (TryReadHeartbeat("ui", out uiPid, out ticks, out age) &&
                    uiPid > 0 && uiPid != self && age >= -60 && age < 120)
                {
                    using (Process p = Process.GetProcessById(uiPid))
                    {
                        if (!p.HasExited &&
                            p.SessionId > 0 &&
                            string.Equals(p.ProcessName, "MuseBridgeTray", StringComparison.OrdinalIgnoreCase))
                            return true;
                    }
                }
            }
            catch { }
            return false;
        }
    }

    static class Headless
    {
        const string LogFile = "headless.log";

        public static int Run()
        {
            Directory.CreateDirectory(Core.BaseDir);
            Core.RotateLog(LogFile, 1024 * 1024);
            Core.Log(LogFile, "Headless started (boot mode; Mode=" + Core.Mode + ", RootDir=" + Core.RootDir + ", Elevated=" + Core.IsElevated + ")");
            if (Core.IsSandboxElevationViolation())
            {
                Core.Log(LogFile, "ERROR: " + Core.SandboxElevatedMessage);
                try { Console.Error.WriteLine("ERROR: " + Core.SandboxElevatedMessage); } catch { }
                return 1;
            }
            try { File.Delete(Core.UserStoppedFlagPath()); } catch { }
            Core.WriteHeartbeat();
            bool tsOk = false;
            Thread tsThread = new Thread((ThreadStart)delegate
            {
                if (Core.IsUserStopped()) return;
                tsOk = Core.EnsureTailscale(LogFile);
            });
            tsThread.IsBackground = true; tsThread.Start();

            Process child = null;
            double lastStartSec = -10000;
            double runningSinceSec = -1;
            int crashCount = 0;
            int healthRestartCount = 0;
            double healthRestartWindowSec = -10000;
            bool blocked = false;
            double blockedAtSec = 0;
            int unhealthyStreak = 0;
            int cycle = 0;
            bool portConflict = false;
            int conflictPid = -1;
            double uiSeenSec = -1;
            bool attentionLogged = false;

            while (true)
            {
                Core.WriteHeartbeat();
                cycle++;
                if (Core.IsUserStopped())
                {
                    Core.Log(LogFile, "User stop flag present, headless exiting");
                    return 0;
                }
                // 24h failure budget exhausted: stop auto-starting until the
                // user clears it from the tray. Heartbeat and UI handover
                // below still run.
                if (Core.NeedsAttention())
                {
                    if (!attentionLogged)
                    {
                        attentionLogged = true;
                        Core.Log(LogFile, "Failure budget exhausted (24h); needs attention — headless will not auto-start Jupyter until the user restarts it from the tray");
                    }
                }
                if (cycle % 12 == 0)
                {
                    Thread t = new Thread((ThreadStart)delegate
                    {
                        if (Core.IsUserStopped()) return;
                        bool ok = Core.CheckTailscale();
                        if (!ok && !Core.IsUserStopped()) ok = Core.EnsureTailscale(LogFile);
                        tsOk = ok;
                    });
                    t.IsBackground = true; t.Start();
                }

                if (blocked && Core.NowSec() - blockedAtSec >= 600)
                {
                    blocked = false;
                    crashCount = 0;
                    healthRestartCount = 0;
                    Core.Log(LogFile, "Auto-start cooldown over, retrying");
                }

                bool listening = Core.PortListening();
                if (!listening) portConflict = false;
                bool healthy = false;
                if (listening)
                {
                    bool due = portConflict ? (cycle % 12 == 0) : (cycle % 3 == 0 || unhealthyStreak > 0);
                    if (due)
                    {
                        healthy = Core.JupyterHealthy();
                        if (healthy)
                        {
                            unhealthyStreak = 0;
                            portConflict = false;
                            conflictPid = -1;
                            if (runningSinceSec < 0) runningSinceSec = Core.NowSec();
                            if (Core.NowSec() - runningSinceSec > 300) crashCount = 0;
                        }
                        else if (string.IsNullOrEmpty(Core.GetBindIp()))
                        {
                            // No bind IP (Tailscale down): the probe
                            // could not run, so this is not a real
                            // failure. Do not count it toward the
                            // unhealthy streak, or a healthy Jupyter
                            // would be killed after three such skips.
                            Core.Log(LogFile, "No Tailscale bind IP; skipping health probe this cycle");
                        }
                        else
                        {
                            unhealthyStreak++;
                            if (!portConflict)
                                Core.Log(LogFile, "Jupyter unhealthy streak=" + unhealthyStreak);
                            if (unhealthyStreak >= 3)
                            {
                                unhealthyStreak = 0;
                                int ownerPid = Core.FindPidByPort();
                                if (ownerPid > 0 && !Core.IsOurJupyterPid(ownerPid))
                                {
                                    if (!portConflict || conflictPid != ownerPid)
                                        Core.Log(LogFile, "Port " + Core.Port + " held by process not matching our Jupyter venv (pid " + ownerPid + "); backing off");
                                    portConflict = true;
                                    conflictPid = ownerPid;
                                }
                                else if (!blocked && !Core.NeedsAttention() && !Core.IsUserStopped())
                                {
                                    double nowSec = Core.NowSec();
                                    if (nowSec - healthRestartWindowSec > 600)
                                    {
                                        healthRestartWindowSec = nowSec;
                                        healthRestartCount = 0;
                                    }
                                    healthRestartCount++;
                                    if (healthRestartCount >= 3)
                                    {
                                        blocked = true;
                                        blockedAtSec = nowSec;
                                        Core.RecordFailure("health-restart");
                                        Core.Log(LogFile, "Auto-start blocked after 3 quick failures, retry in 10 min");
                                    }
                                    else
                                    {
                                        Core.Log(LogFile, "Jupyter unresponsive, restarting it");
                                    }
                                    Core.KillPortOwnerIfJupyter(LogFile);
                                    child = null;
                                    runningSinceSec = -1;
                                    listening = false;
                                }
                            }
                        }
                    }
                }
                else
                {
                    runningSinceSec = -1;
                }

                bool uiActive = Core.UiActiveExists();
                if (uiActive && uiSeenSec < 0) uiSeenSec = Core.NowSec();

                if (!listening && !uiActive)
                {
                    bool childExited = false;
                    try { childExited = (child != null && child.HasExited); } catch { }
                    if (childExited)
                    {
                        if (Core.NowSec() - lastStartSec < 60) crashCount++;
                        child = null;
                        Core.Log(LogFile, "Jupyter exited, crashCount=" + crashCount);
                        if (crashCount >= 3)
                        {
                            blocked = true;
                            blockedAtSec = Core.NowSec();
                            Core.RecordFailure("crash");
                            Core.Log(LogFile, "Auto-start blocked after 3 quick failures, retry in 10 min");
                        }
                    }
                    if (!blocked && !Core.NeedsAttention() && !Core.IsUserStopped() && child == null)
                    {
                        try
                        {
                            bool adopted;
                            bool conflict;
                            child = Core.StartJupyterGuarded(LogFile, out adopted, out conflict);
                            if (conflict)
                            {
                                portConflict = true;
                                conflictPid = Core.FindPidByPort();
                            }
                            else if (!adopted) lastStartSec = Core.NowSec();
                        }
                        catch (Exception ex)
                        {
                            Core.Log(LogFile, "StartJupyter failed: " + ex.Message);
                            crashCount++;
                            if (crashCount >= 3) { blocked = true; blockedAtSec = Core.NowSec(); Core.RecordFailure("crash"); }
                        }
                    }
                }

                // Hand over to the UI tray as soon as it exists: exit when
                // Jupyter is up, crash-blocked, no child is mid-start, or a
                // 30s grace has passed. Never keep starting Jupyter behind
                // the UI tray's back.
                if (uiActive)
                {
                    bool childGone = false;
                    try { childGone = (child == null || child.HasExited); } catch { childGone = true; }
                    if (listening || blocked || childGone || Core.NowSec() - uiSeenSec > 30)
                    {
                        Core.Log(LogFile, "UI instance detected, handing over and exiting");
                        return 0;
                    }
                }

                Thread.Sleep(5000);
            }
        }
    }

    // One command in the record written by jupyter/muse_command_log.py and
    // jupyter/wmi-run.ps1 (one JSON object per line; a start and an end).
    class CommandEntry
    {
        public string Id = "";
        public DateTime StartUtc;
        public string Source = "";
        public string Kind = "";
        public string Code = "";
        public bool Cut;
        public bool Silent;
        public int Pid;
        public bool Ended;
        public bool? Ok;
        public long Ms = -1;
        public string Error = "";
        public bool StillRunning;
        public bool NotWatched;   // a long task started without -Wait

        public string Result
        {
            get
            {
                if (!Ended) return StillRunning ? "Running" : NotWatched ? "Ended, not watched" : "No end recorded";
                if (Ok == true) return "OK";
                if (Ok == null) return "Unknown";
                return Error.Length > 0 ? "Failed: " + Error : "Failed";
            }
        }

        public string Took
        {
            get
            {
                if (!Ended || Ms < 0) return "";
                if (Ms < 1000) return Ms + " ms";
                if (Ms < 60000) return (Ms / 1000.0).ToString("0.0", System.Globalization.CultureInfo.InvariantCulture) + " s";
                return (Ms / 60000) + " min " + ((Ms / 1000) % 60) + " s";
            }
        }

        public string FirstLine
        {
            get
            {
                string[] lines = Code.Replace("\r", "").Split('\n');
                string first = "";
                foreach (string l in lines) { if (l.Trim().Length > 0) { first = l.Trim(); break; } }
                if (first.Length > 300) first = first.Substring(0, 300);
                return lines.Length > 1 ? first + "   (+" + (lines.Length - 1) + " lines)" : first;
            }
        }
    }

    static class CommandLog
    {
        // Private to this account; made by muse_command_log.py --install.
        public const string FolderName = "command-log";
        public const string FileName = "muse-commands.log";

        public static List<CommandEntry> Load(string dir)
        {
            List<CommandEntry> list = new List<CommandEntry>();
            Dictionary<string, CommandEntry> byId = new Dictionary<string, CommandEntry>();
            JavaScriptSerializer json = new JavaScriptSerializer();
            foreach (string name in new string[] { FileName + ".1", FileName })
            {
                string path = Path.Combine(dir, name);
                if (!File.Exists(path)) continue;
                // Share everything: the kernels keep writing while this is open.
                using (FileStream fs = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete))
                using (StreamReader r = new StreamReader(fs, Encoding.UTF8))
                {
                    string line;
                    while ((line = r.ReadLine()) != null)
                    {
                        try { AddLine(json.DeserializeObject(line) as Dictionary<string, object>, list, byId); }
                        catch { }   // a half-written or damaged line
                    }
                }
            }
            foreach (CommandEntry c in list) { if (!c.Ended) c.StillRunning = IsRunning(c); }
            list.Reverse();
            return list;
        }

        static void AddLine(Dictionary<string, object> d, List<CommandEntry> list, Dictionary<string, CommandEntry> byId)
        {
            if (d == null) return;
            string id = Text(d, "id");
            string ev = Text(d, "ev");
            if (id.Length == 0) return;
            if (ev == "start")
            {
                CommandEntry c = new CommandEntry();
                c.Id = id;
                c.StartUtc = DateTime.Parse(Text(d, "t"), System.Globalization.CultureInfo.InvariantCulture,
                    System.Globalization.DateTimeStyles.AdjustToUniversal | System.Globalization.DateTimeStyles.AssumeUniversal);
                c.Source = Text(d, "who");
                c.Kind = Text(d, "kind") == "task" ? "Long task" : "Command";
                c.Code = Text(d, "code");
                c.Cut = d.ContainsKey("cut");
                c.Silent = d.ContainsKey("silent");
                c.NotWatched = d.ContainsKey("nowait");
                object pid;
                if (d.TryGetValue("pid", out pid) && pid != null) c.Pid = Convert.ToInt32(pid);
                byId[id] = c;
                list.Add(c);
            }
            else if (ev == "end")
            {
                CommandEntry c;
                if (!byId.TryGetValue(id, out c)) return;   // its start was rotated away
                object ok, ms;
                c.Ended = true;
                if (d.TryGetValue("ok", out ok) && ok is bool) c.Ok = (bool)ok;
                if (d.TryGetValue("ms", out ms) && ms != null) c.Ms = Convert.ToInt64(ms);
                c.Error = Text(d, "error");
            }
        }

        static string Text(Dictionary<string, object> d, string key)
        {
            object v;
            return d.TryGetValue(key, out v) && v != null ? Convert.ToString(v, System.Globalization.CultureInfo.InvariantCulture) : "";
        }

        // The process that ran the command still exists, and is not a newer
        // process that was given the same number.
        static bool IsRunning(CommandEntry c)
        {
            if (c.Pid <= 0) return false;
            try
            {
                using (Process p = Process.GetProcessById(c.Pid))
                    return p.StartTime.ToUniversalTime() <= c.StartUtc.AddSeconds(5);
            }
            catch { return false; }
        }
    }

    // "View command log": read-only. It never changes the record.
    class CommandLogForm : Form
    {
        readonly string dir;
        readonly TextBox search = new TextBox();
        readonly ComboBox source = new ComboBox();
        readonly CheckBox problems = new CheckBox();
        readonly Button refresh = new Button();
        readonly Button copy = new Button();
        readonly ListView view = new ListView();
        readonly TextBox detail = new TextBox();
        readonly Label note = new Label();
        List<CommandEntry> all = new List<CommandEntry>();
        List<CommandEntry> shown = new List<CommandEntry>();
        bool loading;

        public CommandLogForm(string baseDir)
        {
            dir = baseDir;
            Text = "MuseBridge - Command log";
            Font = SystemFonts.MessageBoxFont;
            ClientSize = new Size(1000, 640);
            MinimumSize = new Size(640, 420);
            StartPosition = FormStartPosition.CenterScreen;
            KeyPreview = true;

            FlowLayoutPanel bar = new FlowLayoutPanel();
            bar.Dock = DockStyle.Top;
            bar.AutoSize = true;
            bar.WrapContents = true;
            bar.Padding = new Padding(8, 8, 8, 4);
            Label find = new Label();
            find.Text = "&Search";
            find.AutoSize = true;
            find.Margin = new Padding(0, 6, 4, 0);
            search.Width = 280;
            search.TabIndex = 0;
            search.AccessibleName = "Search";
            source.DropDownStyle = ComboBoxStyle.DropDownList;
            source.Items.AddRange(new object[] { "Everything", "Muse only", "Notebooks only" });
            source.SelectedIndex = 0;
            source.Width = 130;
            source.Margin = new Padding(12, 3, 0, 0);
            source.AccessibleName = "Show commands from";
            problems.Text = "&Problems only";
            problems.AutoSize = true;
            problems.Margin = new Padding(12, 5, 0, 0);
            refresh.Text = "&Refresh";
            refresh.AutoSize = true;
            refresh.Margin = new Padding(12, 1, 0, 0);
            copy.Text = "&Copy command";
            copy.AutoSize = true;
            copy.Margin = new Padding(6, 1, 0, 0);
            copy.Enabled = false;
            bar.Controls.AddRange(new Control[] { find, search, source, problems, refresh, copy });

            view.Dock = DockStyle.Fill;
            view.View = View.Details;
            view.FullRowSelect = true;
            view.HideSelection = false;
            view.MultiSelect = false;
            view.VirtualMode = true;
            view.AccessibleName = "Commands";
            view.Columns.Add("Time", 140);
            view.Columns.Add("From", 80);
            view.Columns.Add("Type", 80);
            view.Columns.Add("Result", 170);
            view.Columns.Add("Took", 80);
            view.Columns.Add("Command", 420);
            view.RetrieveVirtualItem += delegate(object s, RetrieveVirtualItemEventArgs e) { e.Item = Row(shown[e.ItemIndex]); };
            view.SelectedIndexChanged += delegate { ShowDetail(); };
            view.Resize += delegate { FitLastColumn(); };

            detail.Dock = DockStyle.Fill;
            detail.Multiline = true;
            detail.ReadOnly = true;
            detail.ScrollBars = ScrollBars.Both;
            detail.WordWrap = false;
            detail.BackColor = SystemColors.Window;
            detail.Font = new Font("Consolas", 10f);
            detail.MaxLength = 0;
            detail.AccessibleName = "Full command";

            SplitContainer split = new SplitContainer();
            split.Dock = DockStyle.Fill;
            split.Orientation = Orientation.Horizontal;
            split.Panel1.Controls.Add(view);
            split.Panel2.Controls.Add(detail);

            note.Dock = DockStyle.Bottom;
            note.AutoSize = false;
            note.Height = 26;
            note.TextAlign = ContentAlignment.MiddleLeft;
            note.Padding = new Padding(8, 0, 8, 0);
            note.AutoEllipsis = true;

            Controls.Add(split);
            Controls.Add(bar);
            Controls.Add(note);
            Load += delegate { split.SplitterDistance = Math.Max(100, split.Height * 6 / 10); FitLastColumn(); Reload(); };

            search.TextChanged += delegate { ApplyFilter(); };
            source.SelectedIndexChanged += delegate { ApplyFilter(); };
            problems.CheckedChanged += delegate { ApplyFilter(); };
            refresh.Click += delegate { Reload(); };
            copy.Click += delegate
            {
                CommandEntry c = Selected();
                if (c == null || c.Code.Length == 0) return;
                try { Clipboard.SetText(c.Code); note.Text = "Copied."; }
                catch { note.Text = "Another program is using the clipboard. Try again."; }
            };
            KeyDown += delegate(object s, KeyEventArgs e)
            {
                if (e.KeyCode == Keys.F5) { Reload(); e.Handled = true; }
                else if (e.KeyCode == Keys.Escape) { Close(); e.Handled = true; }
            };
        }

        void FitLastColumn()
        {
            int used = 0;
            for (int i = 0; i < view.Columns.Count - 1; i++) used += view.Columns[i].Width;
            view.Columns[view.Columns.Count - 1].Width = Math.Max(200, view.ClientSize.Width - used);
        }

        static ListViewItem Row(CommandEntry c)
        {
            ListViewItem item = new ListViewItem(c.StartUtc.ToLocalTime().ToString("yyyy-MM-dd HH:mm:ss"));
            item.SubItems.Add(c.Source);
            item.SubItems.Add(c.Kind);
            item.SubItems.Add(c.Result);
            item.SubItems.Add(c.Took);
            item.SubItems.Add(c.FirstLine);
            if (IsProblem(c)) item.ForeColor = Color.Firebrick;
            return item;
        }

        static bool IsProblem(CommandEntry c)
        {
            return c.Ended ? c.Ok != true : !c.StillRunning && !c.NotWatched;
        }

        CommandEntry Selected()
        {
            if (view.SelectedIndices.Count == 0) return null;
            int i = view.SelectedIndices[0];
            return i >= 0 && i < shown.Count ? shown[i] : null;
        }

        void Reload()
        {
            if (loading) return;
            loading = true;
            refresh.Enabled = false;
            note.Text = "Loading...";
            ThreadPool.QueueUserWorkItem(delegate
            {
                List<CommandEntry> loaded = null;
                string error = null;
                try { loaded = CommandLog.Load(dir); }
                catch (Exception ex) { error = ex.Message; }
                try
                {
                    BeginInvoke(new Action(delegate
                    {
                        loading = false;
                        refresh.Enabled = true;
                        if (error != null)
                        {
                            note.Text = "The log could not be read. Muse's work is not affected. Choose Refresh to try again. (" + error + ")";
                            return;
                        }
                        all = loaded;
                        ApplyFilter();
                    }));
                }
                catch (InvalidOperationException) { }   // the window was closed
            });
        }

        void ApplyFilter()
        {
            string[] words = search.Text.Split(new char[] { ' ' }, StringSplitOptions.RemoveEmptyEntries);
            CommandEntry keep = Selected();
            List<CommandEntry> next = new List<CommandEntry>();
            foreach (CommandEntry c in all)
            {
                if (source.SelectedIndex == 1 && c.Source != "Muse") continue;
                if (source.SelectedIndex == 2 && c.Source == "Muse") continue;
                if (problems.Checked && !IsProblem(c)) continue;
                bool match = true;
                foreach (string w in words)
                {
                    if (c.Code.IndexOf(w, StringComparison.CurrentCultureIgnoreCase) < 0 &&
                        c.Result.IndexOf(w, StringComparison.CurrentCultureIgnoreCase) < 0) { match = false; break; }
                }
                if (match) next.Add(c);
            }
            view.SelectedIndices.Clear();
            view.VirtualListSize = 0;
            shown = next;
            view.VirtualListSize = shown.Count;
            int at = -1;
            if (keep != null) at = shown.FindIndex(delegate(CommandEntry c) { return c.Id == keep.Id; });
            if (at < 0 && shown.Count > 0) at = 0;
            if (at >= 0) { view.SelectedIndices.Add(at); view.EnsureVisible(at); }
            view.Invalidate();
            ShowDetail();
            note.Text = all.Count == 0
                ? "No commands recorded yet. If Muse has already worked on this PC, ask Muse to run update-all to turn this on."
                : shown.Count + " of " + all.Count + " commands. Output is not recorded. Passwords are hidden when recognised.";
        }

        void ShowDetail()
        {
            CommandEntry c = Selected();
            copy.Enabled = c != null && c.Code.Length > 0;
            if (c == null)
            {
                detail.Text = all.Count > 0 && shown.Count == 0 ? "Nothing matches. Clear the search or the filters." : "";
                return;
            }
            string text = c.Code.Replace("\r\n", "\n").Replace("\n", "\r\n").Replace("\0", "");
            if (c.Cut) text += "\r\n\r\n[The rest of this command was too long to record.]";
            if (c.Silent) text = "[Sent as a background request.]\r\n\r\n" + text;
            detail.Text = text;
            detail.Select(0, 0);
        }
    }

    class TrayApp : ApplicationContext
    {
        const string LogFile = "tray.log";

        NotifyIcon tray;
        Control uiMarshaler;
        ToolStripMenuItem statusItem;
        System.Windows.Forms.Timer timer;
        volatile Process jupyterProc;
        volatile bool desiredRunning = true;
        volatile bool starting = false;
        volatile bool exiting = false;
        volatile bool exitConfirmOpen = false;
        volatile bool sandboxDialogOpen = false;
        readonly bool sandboxElevationBlocked = Core.IsSandboxElevationViolation();
        int tsRestartActive = 0;
        int seqActive = 0;
        volatile bool monListening = false;
        volatile bool monTsOk = false;
        volatile bool monPortConflict = false;
        int monUnhealthyStreak = 0;
        int lastConflictPid = -1;
        int healthRestartCount = 0;
        double healthRestartWindowSec = -10000;
        int tickErrors = 0;
        volatile bool tailscaleOk = false;
        volatile bool autoStartBlocked = false;
        volatile bool bindFailed = false;
        double lastBindRetrySec = -10000;
        double blockedAtSec = 0;
        double lastStartSec = -10000;
        double runningSinceSec = -1;
        bool portConflict = false;
        int tick = 0;
        volatile int crashCount = 0;
        string lastState = "";
        string lastText = "";

        static readonly Icon iconGreen = MakeIcon(Color.FromArgb(46, 204, 113));
        static readonly Icon iconGold = MakeIcon(Color.Gold);
        static readonly Icon iconRed = MakeIcon(Color.FromArgb(231, 76, 60));
        static readonly Icon iconGray = MakeIcon(Color.Gray);

        [DllImport("user32.dll", SetLastError = true)]
        static extern bool DestroyIcon(IntPtr hIcon);

        static Icon MakeIcon(Color c)
        {
            using (Bitmap bmp = new Bitmap(32, 32))
            {
                using (Graphics g = Graphics.FromImage(bmp))
                {
                    g.SmoothingMode = System.Drawing.Drawing2D.SmoothingMode.AntiAlias;
                    using (SolidBrush b = new SolidBrush(c))
                        g.FillEllipse(b, 3, 3, 26, 26);
                    using (Pen p = new Pen(Color.FromArgb(60, 60, 60), 2))
                        g.DrawEllipse(p, 3, 3, 26, 26);
                }
                IntPtr h = bmp.GetHicon();
                Icon icon = (Icon)Icon.FromHandle(h).Clone();
                DestroyIcon(h);
                return icon;
            }
        }

        static Icon IconFor(string state)
        {
            if (state == "running") return iconGreen;
            if (state == "crashed" || state == "conflict" || state == "attention" || state == "bindfailed" || state == "sandboxelevated") return iconRed;
            if (state == "stopped") return iconGray;
            return iconGold;
        }

        public TrayApp()
        {
            Directory.CreateDirectory(Core.BaseDir);
            Core.RotateLog(LogFile, 1024 * 1024);
            Core.Log(LogFile, "Tray started (Mode=" + Core.Mode + ", RootDir=" + Core.RootDir + ", Elevated=" + Core.IsElevated + ")");
            if (!sandboxElevationBlocked)
            {
                try { File.Delete(Core.UserStoppedFlagPath()); } catch { }
            }
            else
            {
                Core.Log(LogFile, "ERROR: " + Core.SandboxElevatedMessage);
            }
            Core.WriteHeartbeat();
            CleanupRuntimeFiles();

            tray = new NotifyIcon();
            tray.Icon = sandboxElevationBlocked ? iconRed : iconGold;
            tray.Text = sandboxElevationBlocked
                ? "MuseBridge: ERROR sandbox mode elevated; Jupyter blocked"
                : "MuseBridge: starting";
            tray.Visible = true;
            tray.DoubleClick += delegate { OpenBrowser(); };

            ContextMenuStrip menu = new ContextMenuStrip();
            statusItem = new ToolStripMenuItem(sandboxElevationBlocked
                ? "Status: ERROR - sandbox mode running elevated; Jupyter blocked"
                : "Status: Starting");
            statusItem.Enabled = false;
            menu.Items.Add(statusItem);
            menu.Items.Add(new ToolStripSeparator());
            menu.Items.Add("Restart Jupyter", null, delegate { RestartJupyter(); });
            menu.Items.Add("Open JupyterLab", null, delegate { OpenBrowser(); });
            menu.Items.Add("View command log", null, delegate { ShowCommandLog(); });
            menu.Items.Add(new ToolStripSeparator());
            menu.Items.Add("Restart Tailscale service", null, delegate { RestartTailscaleService(); });
            menu.Items.Add("Open admin console", null, delegate { OpenAdminConsole(); });
            menu.Items.Add(new ToolStripSeparator());
            menu.Items.Add("Exit (stop Jupyter & Tailscale)", null, delegate { ExitApp(); });
            tray.ContextMenuStrip = menu;

            uiMarshaler = new Control();
            IntPtr handle = uiMarshaler.Handle;

            timer = new System.Windows.Forms.Timer();
            timer.Interval = 3000;
            timer.Tick += OnTick;
            timer.Start();

            if (sandboxElevationBlocked)
            {
                desiredRunning = false;
                lastState = "sandboxelevated";
                lastText = "ERROR: sandbox mode running elevated; Jupyter blocked";
                ShowBalloon("MuseBridge - Sandbox Error",
                    "Tray was started as administrator, which sandbox mode does not allow. Exit Tray and start RunLocalMuse.bat normally.", 6000);
                uiMarshaler.BeginInvoke(new Action(delegate { ShowSandboxElevationDialog(); }));
                return;
            }

            Thread mon = new Thread(MonitorLoop);
            mon.IsBackground = true;
            mon.Start();

            Thread t = new Thread(StartSequence);
            t.IsBackground = true;
            t.Start();
        }

        void ShowSandboxElevationDialog()
        {
            if (exiting || sandboxDialogOpen) return;
            sandboxDialogOpen = true;
            try
            {
                MessageBox.Show(
                    Core.SandboxElevatedMessage + "\n\n" +
                    "Jupyter has NOT been started to preserve sandbox isolation.\n" +
                    "Check tray.log for details.",
                    "MuseBridge - Sandbox Elevation Error",
                    MessageBoxButtons.OK,
                    MessageBoxIcon.Error);
            }
            finally
            {
                sandboxDialogOpen = false;
            }
        }

        void CleanupRuntimeFiles()
        {
            try
            {
                // Only the bridge's own folder: the user's Jupyter has its own.
                string dir = Path.Combine(Core.BaseDir, Core.JupyterHomeName, "runtime");
                if (!Directory.Exists(dir)) return;
                DateTime cutoff = DateTime.Now.AddDays(-7);
                foreach (string pattern in new string[] { "jpserver-*.json", "kernel-*.json", "jpserver-*-open.html" })
                {
                    foreach (string f in Directory.GetFiles(dir, pattern))
                    {
                        try
                        {
                            if (File.GetLastWriteTime(f) < cutoff) File.Delete(f);
                        }
                        catch { }
                    }
                }
            }
            catch { }
        }

        void SetState(string state, string text, bool balloon)
        {
            // ExitApp disposes the tray; a health callback still in
            // flight must not touch it afterwards.
            if (exiting) return;
            if (uiMarshaler.InvokeRequired)
            {
                uiMarshaler.BeginInvoke(new Action(delegate { SetState(state, text, balloon); }));
                return;
            }
            if (state != lastState)
            {
                tray.Icon = IconFor(state);
                Core.Log(LogFile, "State -> " + state + " (" + text + ")");
                if (balloon)
                {
                    tray.BalloonTipTitle = "MuseBridge";
                    tray.BalloonTipText = text;
                    tray.ShowBalloonTip(4000);
                }
            }
            if (text != lastText)
            {
                tray.Text = text.Length > 63 ? text.Substring(0, 63) : text;
                statusItem.Text = "Status: " + text;
            }
            lastState = state;
            lastText = text;
        }

        void ShowBalloon(string title, string text, int timeoutMs)
        {
            if (exiting) return;
            if (uiMarshaler.InvokeRequired)
            {
                uiMarshaler.BeginInvoke(new Action(delegate { ShowBalloon(title, text, timeoutMs); }));
                return;
            }
            tray.BalloonTipTitle = title;
            tray.BalloonTipText = text;
            tray.ShowBalloonTip(timeoutMs);
        }

        void StartSequence()
        {
            if (exiting || sandboxElevationBlocked || Core.IsUserStopped()) return;
            if (Interlocked.Exchange(ref seqActive, 1) == 1) return;
            try
            {
                if (exiting || Core.IsUserStopped()) return;
                starting = true;
                SetState("starting", "Starting: checking Tailscale", false);
                tailscaleOk = Core.EnsureTailscale(LogFile);
                if (exiting || Core.IsUserStopped()) return;
                if (Core.PortListening())
                {
                    // Verify before adopting: a foreign process on the port
                    // is a conflict, not our Jupyter. With no bind IP
                    // (Tailscale down) we cannot verify at all, so neither
                    // adopt nor flag a conflict; the monitor retries later.
                    if (string.IsNullOrEmpty(Core.GetBindIp()))
                    {
                        Core.Log(LogFile, "Port " + Core.Port + " is listening but no Tailscale bind IP is available; cannot verify whose Jupyter it is, waiting for Tailscale (not a conflict)");
                    }
                    else if (Core.IsOurJupyter())
                    {
                        monListening = true;
                        bindFailed = false;
                        Core.Log(LogFile, "Existing Jupyter detected on port " + Core.Port + ", monitoring");
                    }
                    else
                    {
                        int ownerPid = Core.FindPidByPort();
                        portConflict = true;
                        bindFailed = false;
                        Core.Log(LogFile, "Port " + Core.Port + " held by non-Jupyter pid " + ownerPid + "; not adopting. Find the owner with: netstat -ano | findstr :" + Core.Port);
                    }
                }
                else if (desiredRunning && !Core.NeedsAttention() && !Core.IsUserStopped())
                {
                    StartJupyter();
                    Process jp = jupyterProc;
                    for (int i = 0; i < 30; i++)
                    {
                        if (exiting || Core.IsUserStopped()) break;
                        if (jp == null) break;
                        if (Core.PortListening()) { monListening = true; break; }
                        bool exited = false;
                        try { exited = (jp != null && jp.HasExited); } catch { }
                        if (exited) break;
                        Thread.Sleep(1000);
                    }
                }
            }
            finally
            {
                starting = false;
                Interlocked.Exchange(ref seqActive, 0);
            }
        }

        void StartJupyter()
        {
            if (sandboxElevationBlocked)
            {
                Core.Log(LogFile, "ERROR: " + Core.SandboxElevatedMessage);
                return;
            }
            try
            {
                bool alive = false;
                try { alive = (jupyterProc != null && !jupyterProc.HasExited); } catch { }
                if (alive)
                {
                    Core.Log(LogFile, "Jupyter process already running, skip duplicate start");
                    return;
                }
                Core.Log(LogFile, "Starting Jupyter");
                bool adopted;
                bool conflict;
                jupyterProc = Core.StartJupyterGuarded(LogFile, out adopted, out conflict);
                if (conflict)
                {
                    portConflict = true;
                    bindFailed = false;
                    Core.Log(LogFile, "Port " + Core.Port + " held by another program; showing conflict state");
                }
                else if (!adopted)
                {
                    lastStartSec = Core.NowSec();
                    if (jupyterProc == null && !string.IsNullOrEmpty(Core.BindFailureReason))
                    {
                        bindFailed = true;
                        Core.Log(LogFile, "Jupyter not started: " + Core.BindFailureReason);
                    }
                    else bindFailed = false;
                }
                else bindFailed = false;
            }
            catch (Exception ex)
            {
                Core.Log(LogFile, "StartJupyter failed: " + ex.Message);
                bindFailed = false;
                crashCount++;
                if (crashCount >= 3)
                {
                    Core.RecordFailure("crash");
                    autoStartBlocked = true;
                    blockedAtSec = Core.NowSec();
                    Core.Log(LogFile, "Auto-start blocked after 3 quick failures, retry in 10 min");
                }
            }
        }

        void KillJupyter()
        {
            int pid = -1;
            try
            {
                if (jupyterProc != null && !jupyterProc.HasExited) pid = jupyterProc.Id;
            }
            catch { }
            if (pid > 0)
            {
                Core.KillPidTree(pid, LogFile);
            }
            else
            {
                Core.KillPortOwnerIfJupyter(LogFile);
            }
            jupyterProc = null;
        }

        void RestartJupyter()
        {
            if (exiting || Core.IsUserStopped()) return;
            if (sandboxElevationBlocked)
            {
                Core.Log(LogFile, "Restart Jupyter refused: " + Core.SandboxElevatedMessage);
                ShowSandboxElevationDialog();
                return;
            }
            desiredRunning = true;
            crashCount = 0;
            healthRestartCount = 0;
            autoStartBlocked = false;
            bindFailed = false;
            portConflict = false;
            Core.ClearFailureBudget();
            starting = true;
            Thread t = new Thread((ThreadStart)delegate
            {
                KillJupyter();
                Thread.Sleep(2000);
                StartSequence();
            });
            t.IsBackground = true; t.Start();
        }

        void RestartTailscaleService()
        {
            if (exiting || Core.IsUserStopped()) return;
            if (sandboxElevationBlocked)
            {
                Core.Log(LogFile, "Restart Tailscale service refused: " + Core.SandboxElevatedMessage);
                ShowSandboxElevationDialog();
                return;
            }
            if (!Core.IsElevated)
            {
                Core.Log(LogFile, "Restart Tailscale service skipped: tray is not running with administrator privileges (Mode=" + Core.Mode + ")");
                string msg = Core.Sandbox
                    ? "Restarting the Tailscale Windows service (sc stop/start Tailscale) requires administrator privileges.\n\n" +
                      "MuseBridge Tray is running in sandbox mode (Limited privileges), so it cannot restart the service directly. " +
                      "Please restart the Tailscale service from an administrator PowerShell."
                    : "Restarting the Tailscale Windows service (sc stop/start Tailscale) requires administrator privileges.\n\n" +
                      "MuseBridge Tray is not running elevated, so it cannot restart the service directly. " +
                      "Please restart Tailscale from an administrator PowerShell, or exit and launch Tray as administrator.";
                MessageBox.Show(
                    msg,
                    "MuseBridge - Administrator Required",
                    MessageBoxButtons.OK,
                    MessageBoxIcon.Warning);
                return;
            }
            if (Interlocked.CompareExchange(ref tsRestartActive, 1, 0) != 0)
            {
                ShowBalloon("MuseBridge", "Tailscale service restart is already in progress.", 3000);
                return;
            }
            Thread t = new Thread((ThreadStart)delegate
            {
                try
                {
                    Core.Log(LogFile, "User requested Tailscale service restart");
                    SetState("tsdown", "Restarting Tailscale service...", false);
                    Core.RunCapture("sc.exe", "stop Tailscale", 30000);
                    for (int i = 0; i < 15; i++)
                    {
                        if (exiting || Core.IsUserStopped()) return;
                        string q = Core.RunCapture("sc.exe", "query Tailscale", 5000);
                        if (q.IndexOf("STOPPED", StringComparison.OrdinalIgnoreCase) >= 0) break;
                        Thread.Sleep(1000);
                    }
                    if (exiting || Core.IsUserStopped()) return;

                    Core.RunCapture("sc.exe", "start Tailscale", 30000);
                    Core.InvalidateBindIpCache();

                    string json = "";
                    bool online = false;
                    bool tsUpTried = false;
                    for (int i = 0; i < 30; i++)
                    {
                        if (exiting || Core.IsUserStopped()) return;
                        Thread.Sleep(2000);
                        if (exiting || Core.IsUserStopped()) return;
                        json = Core.GetStatusJson();
                        if (Core.IsOnline(json))
                        {
                            online = true;
                            break;
                        }
                        string st = Core.GetBackendState(json);
                        if (st == "NeedsLogin") break;
                        if (st == "Stopped" && !tsUpTried)
                        {
                            tsUpTried = true;
                            Core.RunCapture(Core.TailscaleExe, "up", 30000);
                        }
                    }

                    if (exiting || Core.IsUserStopped()) return;
                    if (online)
                    {
                        Core.InvalidateBindIpCache();
                        tailscaleOk = true;
                        monTsOk = true;
                        string newIp = Core.GetBindIp();
                        string boundIp = Core.GetListeningIp();
                        if (string.IsNullOrEmpty(boundIp)) boundIp = Core.LastJupyterBindIp;
                        bool listening = Core.PortListening();
                        if (!string.IsNullOrEmpty(newIp) && listening)
                        {
                            if ((!string.IsNullOrEmpty(boundIp) && !string.Equals(boundIp, newIp, StringComparison.OrdinalIgnoreCase)) || !Core.JupyterHealthy())
                            {
                                Core.Log(LogFile, "Tailscale restarted; Jupyter bind IP (" + (string.IsNullOrEmpty(boundIp) ? "unknown" : boundIp) + ") no longer valid for " + newIp + "; restarting Jupyter to rebind");
                                ShowBalloon("MuseBridge", "Tailscale restarted with IP " + newIp + "; restarting Jupyter to rebind.", 4000);
                                if (!exiting && !Core.IsUserStopped())
                                {
                                    uiMarshaler.BeginInvoke(new Action(delegate { RestartJupyter(); }));
                                }
                            }
                            else
                            {
                                Core.Log(LogFile, "Tailscale service restarted; Jupyter bind IP " + newIp + " is still valid");
                                SetState("running", "Jupyter running, Tailscale connected", false);
                                ShowBalloon("MuseBridge", "Tailscale service restarted (IP " + newIp + ").", 4000);
                            }
                        }
                        else if (!listening && desiredRunning && !Core.NeedsAttention() && !Core.IsUserStopped())
                        {
                            Core.Log(LogFile, "Tailscale service restarted; starting Jupyter");
                            StartSequence();
                        }
                    }
                    else
                    {
                        tailscaleOk = false;
                        monTsOk = false;
                        string state = Core.GetBackendState(json);
                        Core.Log(LogFile, "Tailscale service restarted but not online yet (BackendState=" + state + ")");
                        ShowBalloon("MuseBridge", "Tailscale service restarted, but status is not online yet (" + state + ").", 5000);
                    }
                }
                catch (Exception ex)
                {
                    Core.Log(LogFile, "RestartTailscaleService error: " + ex.Message);
                    ShowBalloon("MuseBridge", "Tailscale could not be restarted. Open Tailscale from the Start menu. (" + ex.Message + ")", 5000);
                }
                finally
                {
                    Interlocked.Exchange(ref tsRestartActive, 0);
                }
            });
            t.IsBackground = true; t.Start();
        }

        void OpenAdminConsole()
        {
            try
            {
                Process.Start("https://login.tailscale.com/admin/machines");
            }
            catch (Exception ex)
            {
                Core.Log(LogFile, "OpenAdminConsole failed: " + ex.Message);
            }
        }

        void ExitApp()
        {
            if (exiting || exitConfirmOpen) return;
            DialogResult choice;
            exitConfirmOpen = true;
            try
            {
                choice = MessageBox.Show(
                    "Exit MuseBridge (stop Jupyter & Tailscale)?\n\n" +
                    "This will stop Jupyter and run \"tailscale down\", which:\n" +
                    "1. Disconnects this PC from your Muse VM.\n" +
                    "2. Disconnects any other Tailscale work or connections running on this PC (Tailscale has no command to disconnect only a single node; \"down\" leaves the entire tailnet).\n\n" +
                    "Auto-recovery will stay paused until you start MuseBridge Tray manually or reboot.",
                    "Confirm Exit - MuseBridge",
                    MessageBoxButtons.YesNo,
                    MessageBoxIcon.Warning,
                    MessageBoxDefaultButton.Button2);
            }
            finally
            {
                exitConfirmOpen = false;
            }
            if (choice != DialogResult.Yes) return;

            exiting = true;
            desiredRunning = false;
            timer.Stop();
            try { File.WriteAllText(Core.UserStoppedFlagPath(), DateTime.Now.ToString("yyyy-MM-dd HH:mm:ss")); } catch { }
            Core.Log(LogFile, "Tray exiting (user confirmed stop Jupyter & Tailscale)");
            Thread t = new Thread((ThreadStart)delegate
            {
                KillJupyter();
                Core.DisconnectTailscale(LogFile);
                uiMarshaler.BeginInvoke(new Action(delegate
                {
                    tray.Visible = false;
                    // Release the tray icon and its menu explicitly;
                    // Application.Exit alone leaves them undisposed.
                    // (The static color icons are shared and are
                    // intentionally not disposed here.)
                    try { if (tray.ContextMenuStrip != null) tray.ContextMenuStrip.Dispose(); } catch { }
                    try { tray.Dispose(); } catch { }
                    Application.Exit();
                }));
            });
            t.IsBackground = true; t.Start();
        }

        CommandLogForm commandLog;

        void ShowCommandLog()
        {
            if (exiting) return;
            try
            {
                if (commandLog == null || commandLog.IsDisposed)
                {
                    commandLog = new CommandLogForm(Path.Combine(Core.BaseDir, CommandLog.FolderName));
                    commandLog.Icon = iconGreen;
                    commandLog.Show();
                }
                if (commandLog.WindowState == FormWindowState.Minimized)
                    commandLog.WindowState = FormWindowState.Normal;
                commandLog.Activate();
            }
            catch (Exception ex)
            {
                Core.Log(LogFile, "Command log window failed: " + ex.Message);
                ShowBalloon("MuseBridge", "The command log could not be opened. The bridge is not affected.", 5000);
            }
        }

        void OpenBrowser()
        {
            if (sandboxElevationBlocked)
            {
                ShowSandboxElevationDialog();
                return;
            }
            try
            {
                // Jupyter binds to the Tailscale address, not localhost.
                // With no bind IP (Tailscale down), opening 127.0.0.1
                // would only show a dead page: tell the user instead.
                string host = Core.GetBindIp();
                if (string.IsNullOrEmpty(host))
                {
                    tray.BalloonTipTitle = "MuseBridge";
                    tray.BalloonTipText = "JupyterLab cannot be opened, because Tailscale is not connected. Open Tailscale and sign in.";
                    tray.ShowBalloonTip(5000);
                    return;
                }
                Process.Start("http://" + host + ":" + Core.Port);
            }
            catch { }
        }

        void MonitorLoop()
        {
            double nextPort = 0;
            double nextHealth = 0;
            double nextTs = 30;
            while (!exiting)
            {
                try
                {
                    double now = Core.NowSec();
                    if (now >= nextPort)
                    {
                        monListening = Core.PortListening();
                        if (!monListening) { monPortConflict = false; lastConflictPid = -1; }
                        nextPort = now + 3;
                    }

                    if (monListening && now >= nextHealth)
                    {
                        bool healthy = Core.JupyterHealthy();
                        if (healthy)
                        {
                            monUnhealthyStreak = 0;
                            monPortConflict = false;
                            lastConflictPid = -1;
                            uiMarshaler.BeginInvoke(new Action(delegate { OnHealthOk(); }));
                            nextHealth = now + 15;
                        }
                        else if (string.IsNullOrEmpty(Core.GetBindIp()))
                        {
                            // No bind IP (Tailscale down): the probe
                            // could not run. Skip this cycle without
                            // touching the streak; nextHealth still
                            // advances so the monitor does not spin.
                            Core.Log(LogFile, "No Tailscale bind IP; skipping health probe this cycle");
                            nextHealth = now + 15;
                        }
                        else
                        {
                            monUnhealthyStreak++;
                            if (!monPortConflict)
                                Core.Log(LogFile, "Jupyter unhealthy streak=" + monUnhealthyStreak);
                            if (monUnhealthyStreak >= 3)
                            {
                                monUnhealthyStreak = 0;
                                int ownerPid = Core.FindPidByPort();
                                bool ownerIsJupyter = ownerPid <= 0 || Core.IsOurJupyterPid(ownerPid);
                                if (!ownerIsJupyter)
                                {
                                    monPortConflict = true;
                                    if (lastConflictPid != ownerPid)
                                    {
                                        lastConflictPid = ownerPid;
                                        Core.Log(LogFile, "Port " + Core.Port + " held by process not matching our Jupyter venv (pid " + ownerPid + "); backing off. Find the owner with: netstat -ano | findstr :" + Core.Port);
                                    }
                                    nextHealth = now + 60;
                                }
                                else
                                {
                                    nextHealth = now + 15;
                                }
                                int op = ownerPid;
                                bool oij = ownerIsJupyter;
                                if (!exiting && !Core.IsUserStopped())
                                {
                                    uiMarshaler.BeginInvoke(new Action(delegate { OnHealthRestart(op, oij); }));
                                }
                            }
                            else
                            {
                                nextHealth = now + 1;
                            }
                        }
                    }

                    if (now >= nextTs)
                    {
                        nextTs = now + 60;
                        Thread t = new Thread((ThreadStart)delegate
                        {
                            if (exiting || Core.IsUserStopped()) return;
                            bool ok = Core.CheckTailscale();
                            if (!ok && desiredRunning && !exiting && !Core.IsUserStopped() && Thread.VolatileRead(ref tsRestartActive) == 0)
                                ok = Core.EnsureTailscale(LogFile);
                            monTsOk = ok;
                            tailscaleOk = ok;
                        });
                        t.IsBackground = true; t.Start();
                    }
                }
                catch (Exception ex)
                {
                    Core.Log(LogFile, "MonitorLoop error: " + ex.Message);
                }
                Thread.Sleep(250);
            }
        }

        void OnHealthOk()
        {
            if (exiting) return;
            portConflict = false;
            if (runningSinceSec < 0) runningSinceSec = Core.NowSec();
            if (Core.NowSec() - runningSinceSec > 300) crashCount = 0;
        }

        // The tray tooltip shows at most 63 characters, so status texts say
        // what is wrong and what to do; tray.log has the detail.
        string ConflictText()
        {
            return "Port " + Core.Port + " is used by another app. Close it, then Restart Jupyter";
        }

        void OnHealthRestart(int ownerPid, bool ownerIsJupyter)
        {
            if (exiting || !desiredRunning || Core.IsUserStopped()) return;
            if (ownerPid > 0 && !ownerIsJupyter)
            {
                portConflict = true;
                Core.Log(LogFile, "Port " + Core.Port + " held by non-Jupyter pid " + ownerPid + "; find the owner with: netstat -ano | findstr :" + Core.Port);
                SetState("conflict", ConflictText(), true);
                return;
            }
            portConflict = false;
            if (starting) return;
            if (autoStartBlocked || Core.NeedsAttention()) return;
            double now = Core.NowSec();
            if (now - healthRestartWindowSec > 600)
            {
                healthRestartWindowSec = now;
                healthRestartCount = 0;
            }
            healthRestartCount++;
            if (healthRestartCount >= 3)
            {
                autoStartBlocked = true;
                blockedAtSec = now;
                Core.RecordFailure("health-restart");
                Core.Log(LogFile, "Auto-start blocked after 3 quick failures, retry in 10 min");
                SetState("crashed", "Jupyter keeps stopping. Trying again in 10 minutes", true);
                Thread tk = new Thread((ThreadStart)delegate { KillJupyter(); });
                tk.IsBackground = true; tk.Start();
                return;
            }
            Core.Log(LogFile, "Jupyter unresponsive, restarting it");
            starting = true;
            SetState("starting", "Jupyter stopped answering. Restarting it", true);
            Thread tr = new Thread((ThreadStart)delegate
            {
                KillJupyter();
                Thread.Sleep(2000);
                StartSequence();
            });
            tr.IsBackground = true; tr.Start();
        }

        void OnTick(object sender, EventArgs e)
        {
            try
            {
                OnTickInner();
                tickErrors = 0;
            }
            catch (Exception ex)
            {
                tickErrors++;
                Core.Log(LogFile, "OnTick error (" + tickErrors + "): " + ex.Message);
                if (tickErrors >= 3)
                {
                    Core.Log(LogFile, "Too many tick errors, exiting for watchdog restart");
                    Environment.Exit(1);
                }
            }
        }

        void OnTickInner()
        {
            // ExitApp stops the timer, but a WM_TIMER already queued
            // could still run once afterwards; do not start anything.
            if (exiting) return;
            if (sandboxElevationBlocked)
            {
                tick++;
                if (tick % 3 == 0) Core.WriteHeartbeat();
                SetState("sandboxelevated", "ERROR: sandbox mode running elevated; Jupyter blocked", false);
                return;
            }
            if (Core.IsUserStopped())
            {
                SetState("stopped", "Jupyter stopped", false);
                return;
            }
            tick++;
            if (tick % 3 == 0) Core.WriteHeartbeat();

            if (autoStartBlocked && Core.NowSec() - blockedAtSec >= 600)
            {
                autoStartBlocked = false;
                crashCount = 0;
                healthRestartCount = 0;
                Core.Log(LogFile, "Auto-start cooldown over, retrying");
            }

            bool listening = monListening;

            if (!desiredRunning)
            {
                SetState("stopped", "Jupyter stopped", false);
                return;
            }

            // Tailscale address could not be determined: Jupyter was refused
            // to start (never 0.0.0.0). Show it plainly and retry once a
            // minute in case Tailscale comes back.
            if (bindFailed)
            {
                SetState("bindfailed", "Tailscale is not connected. Open Tailscale and sign in", true);
                if (Core.NowSec() - lastBindRetrySec > 60)
                {
                    lastBindRetrySec = Core.NowSec();
                    Thread t = new Thread(StartSequence);
                    t.IsBackground = true; t.Start();
                }
                return;
            }

            // 24h failure budget exhausted: no more auto-starts until the
            // user restarts Jupyter from the tray menu.
            if (Core.NeedsAttention())
            {
                SetState("attention", "Needs attention: right-click and choose Restart Jupyter", true);
                return;
            }

            if (starting)
            {
                SetState("starting", "Starting", false);
                return;
            }

            if (autoStartBlocked)
            {
                SetState("crashed", "Jupyter keeps stopping. Trying again in 10 minutes", false);
                return;
            }

            if (listening)
            {
                if (portConflict || monPortConflict)
                {
                    SetState("conflict", ConflictText(), false);
                }
                else if (tailscaleOk)
                    SetState("running", "Jupyter running, Tailscale connected", false);
                else
                    SetState("tsdown", "Jupyter running, Tailscale disconnected", true);
                return;
            }

            runningSinceSec = -1;
            portConflict = false;

            bool childExited = false;
            try { childExited = (jupyterProc != null && jupyterProc.HasExited); } catch { }
            if (childExited)
            {
                if (Core.NowSec() - lastStartSec < 60) crashCount++;
                jupyterProc = null;
                Core.Log(LogFile, "Jupyter exited, crashCount=" + crashCount);
                if (crashCount >= 3)
                {
                    autoStartBlocked = true;
                    blockedAtSec = Core.NowSec();
                    Core.RecordFailure("crash");
                    Core.Log(LogFile, "Auto-start blocked after 3 quick failures, retry in 10 min");
                    SetState("crashed", "Jupyter keeps stopping. Trying again in 10 minutes", true);
                    return;
                }
            }

            if (autoStartBlocked)
            {
                SetState("crashed", "Jupyter keeps stopping. Trying again in 10 minutes", false);
                return;
            }

            if (!starting)
            {
                SetState("starting", "Starting", true);
                Thread t = new Thread(StartSequence);
                t.IsBackground = true; t.Start();
            }
        }

    }
}
