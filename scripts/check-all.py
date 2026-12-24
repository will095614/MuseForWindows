#!/usr/bin/env python3
"""One-click health check for the local Jupyter bridge, segment by segment.

Python twin of check-all.ps1: same five segments, same PASS / FAIL /
SKIP reporting, same exit code (0 when no segment fails, 1 when any
segment fails). The result line says PASS only when every segment
passed; any skipped segment is named in the result line, never
silently counted as a pass.
Run it on the PC, or from any machine that reaches the PC over Tailscale
(it uses jupyter/driver.py for the Jupyter segments). From a remote
machine (non-Windows), the PC-only segments - Tailscale, Tray and
agy CLI - report SKIP instead of a false FAIL; Jupyter and Kernels are
the segments that prove the tunnel and the server from there.

Segments, in order:
  1. Tailscale   - client running and backend up
  2. Jupyter     - login page answers and login succeeds (config.json)
  3. Tray        - MuseBridgeTray process, running Tray/Jupyter process
                   privilege levels (elevated in sandbox = FAIL), scheduled
                   tasks, firewall rules, venv and native kernelspec,
                   install-folder ACL (PC only; SKIP elsewhere - the Tray
                   only exists on the PC)
  4. Kernels     - kernel count on the server (fails when above threshold)
  5. agy CLI     - optional channel; SKIP when agy is not installed,
                   FAIL only when installed but not responding

NOTE: web-Gemini and AI Studio logins are NOT checked here. They live
in the cloud browser and are confirmed separately there, never from
this machine.

Requires jupyter/config.json (copy jupyter/config.example.json and fill
in your own values first). Only the standard library is used, plus
jupyter/driver.py from this repo.
"""
import argparse
import csv
import ctypes
import datetime
import io
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import time


# Headless-only: never pop a console window on the user's desktop.
_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform == "win32" else 0


def _run_headless(*args, **kwargs):
    if _NO_WINDOW:
        kwargs["creationflags"] = (kwargs.get("creationflags") or 0) | _NO_WINDOW
    if "input" not in kwargs:
        kwargs.setdefault("stdin", subprocess.DEVNULL)
    return subprocess.run(*args, **kwargs)

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
TRAY_DIR = os.path.join(REPO_ROOT, "MuseBridge", "Tray")
VENV_DIR = os.path.join(REPO_ROOT, "jupyter-env")
VENV_PYTHON = os.path.join(VENV_DIR, "Scripts", "python.exe")
VENV_JUPYTER = os.path.join(VENV_DIR, "Scripts", "jupyter.exe")
TRAY_EXE = os.path.join(TRAY_DIR, "MuseBridgeTray.exe")
TRAY_SETTINGS = os.path.join(TRAY_DIR, "MuseBridgeTray.settings.json")

sys.path.insert(0, os.path.join(REPO_ROOT, "jupyter"))
import driver

RESULTS = {}


# What a failure means for the user, and what to do. Keep the wording the
# same as $Advice in check-all.ps1.
ADVICE = {
    "Tailscale": (
        "The private connection is down, so Muse cannot reach this PC.",
        "Open Tailscale, sign in if it asks, and wait until it says Connected. "
        "If it is not installed, do Step 2 of docs/install-steps.md."),
    "Jupyter": (
        "Muse cannot run commands or open files on this PC.",
        "If the Tray icon is missing, double-click RunLocalMuse.bat. Otherwise choose "
        "Restart Jupyter in the Tray menu. If the password was changed, run scripts/pair.ps1 again."),
    "Tray": (
        "The bridge may work now, but may not start by itself or recover from a problem.",
        "Fix the items above one at a time, then run this check again."),
    "Kernels": (
        "New work may fail to start.",
        "Run python jupyter/cleanup-kernels.py --dry-run. It removes only kernels Muse left "
        "behind. If the others are piling up, close unused Notebooks."),
    "agy CLI": (
        "The bridge still works. Only the optional agy channel is affected.",
        "Sign in to agy again. See docs/google/accounts.md."),
}


def segment(name, state, detail):
    RESULTS[name] = state
    print("[%s] %s - %s" % (state, name, detail))
    if state == "FAIL" and "Next step:" not in detail:
        means, next_step = ADVICE[name]
        print("  What it means: %s" % means)
        print("  Next step: %s" % next_step)


def check_tailscale():
    """Tailscale client up? Checked via `tailscale status --json`.

    Only meaningful on the PC itself. From a remote machine the local
    Tailscale client is the PC's, not this machine's, so this reports
    SKIP there; the Jupyter login below is the proof the tunnel works.
    """
    if platform.system() != "Windows":
        segment("Tailscale", "SKIP",
                "not on the PC; the Tailscale client lives there - "
                "the Jupyter login below proves the tunnel works")
        return
    exe = shutil.which("tailscale")
    if not exe and platform.system() == "Windows":
        fallback = r"C:\Program Files\Tailscale\tailscale.exe"
        if os.path.exists(fallback):
            exe = fallback
    if not exe:
        segment("Tailscale", "FAIL", "Tailscale is not installed, or this window cannot find it")
        return
    try:
        proc = _run_headless(
            [exe, "status", "--json"], capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=30
        )
    except Exception as e:
        segment("Tailscale", "FAIL", "tailscale status --json failed: %s" % e)
        return
    if proc.returncode != 0:
        segment("Tailscale", "FAIL", "tailscale status --json exited %d" % proc.returncode)
        return
    try:
        data = json.loads(proc.stdout)
    except Exception as e:
        segment("Tailscale", "FAIL", "tailscale status --json invalid JSON: %s" % e)
        return
    state = data.get("BackendState")
    online = (data.get("Self") or {}).get("Online") is True
    if state == "Running" and online:
        segment("Tailscale", "PASS", "client up (BackendState=Running, Self.Online=true)")
    else:
        segment("Tailscale", "FAIL",
                "Tailscale is not connected (BackendState=%s, Self.Online=%s)" % (state, online))


def check_jupyter(config):
    """Jupyter login page answers and login succeeds. Returns the base URL
    on success, else None (also stored for the kernel segment)."""
    try:
        opener, cj, base = driver.login_session(config)
    except (FileNotFoundError, ValueError, RuntimeError) as e:
        segment("Jupyter", "FAIL", str(e))
        return None
    except Exception as e:
        segment("Jupyter", "FAIL", "login failed: %s" % e)
        return None
    segment("Jupyter", "PASS", "login ok on %s" % base)
    return (opener, cj, base)


# Install-folder ACL constants (locale-independent Windows SIDs and access mask).
# Write/control bits: WriteData(0x2) | AppendData(0x4) | WriteExtendedAttrs(0x10)
# | DeleteChild(0x40) | WriteAttrs(0x100) | Delete(0x10000)
# | ChangePermissions(0x40000) | TakeOwnership(0x80000)
# | GENERIC_ALL(0x10000000) | GENERIC_WRITE(0x40000000).
_ACL_WRITE_MASK = 0x500D0156
_ACL_ALLOWED_SYSTEM_SIDS = frozenset((
    "S-1-5-18",  # NT AUTHORITY\SYSTEM
    "S-1-5-32-544",  # BUILTIN\Administrators
    # NT SERVICE\TrustedInstaller (standard Windows servicing ACE inherited from C:\)
    "S-1-5-80-956008885-3418522649-1831038044-1853292631-2271478464",
))
_ACL_CREATOR_OWNER_SID = "S-1-3-0"


def _win_query_process_image(pid):
    """Return full executable path for pid via QueryFullProcessImageNameW, or None."""
    if sys.platform != "win32":
        return None
    import ctypes.wintypes as wt
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
    k32.OpenProcess.restype = wt.HANDLE
    k32.CloseHandle.argtypes = [wt.HANDLE]
    k32.CloseHandle.restype = wt.BOOL
    k32.QueryFullProcessImageNameW.argtypes = [
        wt.HANDLE, wt.DWORD, wt.LPWSTR, ctypes.POINTER(wt.DWORD),
    ]
    k32.QueryFullProcessImageNameW.restype = wt.BOOL
    h = k32.OpenProcess(0x1000, False, int(pid))
    if not h:
        return None
    try:
        buf = ctypes.create_unicode_buffer(1024)
        sz = wt.DWORD(1024)
        if k32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(sz)):
            return buf.value
        return None
    finally:
        k32.CloseHandle(h)


def _win_check_process_elevation(pid):
    """Return 'elevated', 'limited', 'access_denied', 'exited', or 'error:<n>'."""
    if sys.platform != "win32":
        return "error:non-windows"
    import ctypes.wintypes as wt
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    adv = ctypes.WinDLL("advapi32", use_last_error=True)
    k32.OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
    k32.OpenProcess.restype = wt.HANDLE
    k32.CloseHandle.argtypes = [wt.HANDLE]
    k32.CloseHandle.restype = wt.BOOL
    adv.OpenProcessToken.argtypes = [wt.HANDLE, wt.DWORD, ctypes.POINTER(wt.HANDLE)]
    adv.OpenProcessToken.restype = wt.BOOL
    adv.GetTokenInformation.argtypes = [
        wt.HANDLE, wt.DWORD, ctypes.c_void_p, wt.DWORD, ctypes.POINTER(wt.DWORD),
    ]
    adv.GetTokenInformation.restype = wt.BOOL

    h_proc = k32.OpenProcess(0x1000, False, int(pid))
    if not h_proc:
        err = ctypes.get_last_error()
        if err == 87:
            return "exited"
        if err == 5:
            return "access_denied"
        return "error:%d" % err
    h_tok = wt.HANDLE()
    try:
        if not adv.OpenProcessToken(h_proc, 0x0008, ctypes.byref(h_tok)):
            err = ctypes.get_last_error()
            return "access_denied" if err == 5 else "error:%d" % err
        elev = wt.DWORD(0)
        ret_len = wt.DWORD(0)
        if not adv.GetTokenInformation(
            h_tok, 20, ctypes.byref(elev), ctypes.sizeof(elev), ctypes.byref(ret_len)
        ):
            err = ctypes.get_last_error()
            return "access_denied" if err == 5 else "error:%d" % err
        return "elevated" if elev.value != 0 else "limited"
    finally:
        if h_tok.value:
            k32.CloseHandle(h_tok)
        k32.CloseHandle(h_proc)


def _evaluate_process_privileges(mode, proc_records):
    """Evaluate running Tray/Jupyter process privilege states.

    proc_records: list of (pid, label, state) tuples where state is one of
    'elevated', 'limited', 'access_denied', 'exited', or 'error:<n>'.
    Returns (problems_list, summary_string).
    """
    problems = []
    observed = []
    for pid, label, state in proc_records:
        if state == "exited":
            continue
        if state not in observed:
            observed.append(state)
        if mode == "sandbox":
            if state == "elevated":
                problems.append(
                    "sandbox mode violation: running %s (PID %d) is elevated "
                    "(admin token; expected Limited) - fix Step 6 task RunLevel "
                    "to Limited and restart Tray non-elevated" % (label, pid)
                )
            elif state == "access_denied":
                problems.append(
                    "sandbox mode violation/unverified: cannot inspect privilege "
                    "token of running %s (PID %d) (access denied - likely running "
                    "elevated or under another account; re-run check-all as "
                    "administrator to confirm or restart Tray non-elevated)"
                    % (label, pid)
                )
            elif state != "limited":
                problems.append(
                    "sandbox mode: could not verify privilege level of running "
                    "%s (PID %d) (%s)" % (label, pid, state)
                )
    summary = ("process privilege: %s" % "/".join(observed)) if observed else ""
    return problems, summary


def _evaluate_install_folder_acl(entries, allowed_user_sids):
    """Evaluate ACL rules for install directories and return violation strings.

    Assumptions (robust on normal single-user installs under both
    C:\\MuseForWindows and %USERPROFILE%\\MuseForWindows):
      - Locale-independent: checks Windows SIDs and raw Win32 access masks.
      - Expected write principals: SYSTEM (S-1-5-18), Administrators
        (S-1-5-32-544), TrustedInstaller (S-1-5-80-...), current user SID,
        and the UserProfile owner SID from MuseBridgeTray.settings.json.
      - Inherited standard entries that do not grant write to existing objects
        pass: read/execute-only ACEs (e.g. Users:(RX), ALL APPLICATION
        PACKAGES:(RX)) and CREATOR OWNER (S-1-3-0) when inherit_only is True.
      - Any other Allow ACE with write/modify/append/delete/change-permissions/
        take-ownership bits fails.
    """
    allowed = set(_ACL_ALLOWED_SYSTEM_SIDS)
    for s in allowed_user_sids or ():
        if s:
            allowed.add(str(s))
    findings = []
    seen = set()
    for item in entries:
        if str(item.get("access_type", "")).lower() != "allow":
            continue
        mask = int(item.get("rights_mask", 0)) & 0xFFFFFFFF
        if (mask & _ACL_WRITE_MASK) == 0:
            continue
        sid = str(item.get("sid", ""))
        if sid in allowed:
            continue
        if sid == _ACL_CREATOR_OWNER_SID and bool(item.get("inherit_only")):
            continue
        path = str(item.get("path", ""))
        key = (path.lower(), sid)
        if key in seen:
            continue
        seen.add(key)
        account = str(item.get("account") or "")
        principal = ("%s (%s)" % (account, sid)) if (account and account != sid) else sid
        rights_text = str(item.get("rights_text") or "")
        if not rights_text or re.match(r"^-?\d+$", rights_text):
            rights_text = "0x%08X" % mask
        findings.append("%s grants write (%s) to %s" % (path, rights_text, principal))
    return findings


def _collect_windows_acls(dirs, settings_user_profile=None):
    """Collect locale-independent ACL entries and owner SIDs via PowerShell Get-Acl."""
    ps_script = (
        "[Console]::OutputEncoding = [System.Text.Encoding]::UTF8; "
        "$dirs = ConvertFrom-Json $env:MUSE_ACL_DIRS; "
        "$allowedUsers = @(); "
        "try { $u = [System.Security.Principal.WindowsIdentity]::GetCurrent().User.Value; if ($u) { $allowedUsers += $u } } catch {}; "
        "$up = $env:MUSE_USER_PROFILE; "
        "if ($up -and (Test-Path -LiteralPath $up)) { "
        "  try { $os = (Get-Acl -LiteralPath $up).GetOwner([System.Security.Principal.SecurityIdentifier]).Value; "
        "    if ($os -and $os -match '^S-1-5-21-.*-\\d+$' -and $allowedUsers -notcontains $os) { $allowedUsers += $os } "
        "  } catch {} "
        "}; "
        "$entries = @(); "
        "foreach ($d in @($dirs)) { "
        "  $acl = Get-Acl -LiteralPath $d -ErrorAction Stop; "
        "  foreach ($r in $acl.GetAccessRules($true, $true, [System.Security.Principal.SecurityIdentifier])) { "
        "    $sid = $r.IdentityReference.Value; "
        "    $acct = ''; "
        "    try { $acct = $r.IdentityReference.Translate([System.Security.Principal.NTAccount]).Value } catch {}; "
        "    $mask = [uint32]($r.FileSystemRights.value__ -band 0xFFFFFFFFL); "
        "    $inhOnly = (($r.PropagationFlags -band [System.Security.AccessControl.PropagationFlags]::InheritOnly) -ne 0); "
        "    $entries += [ordered]@{ path=$d; sid=$sid; account=$acct; rights_mask=$mask; rights_text=\"$($r.FileSystemRights)\"; access_type=\"$($r.AccessControlType)\"; is_inherited=[bool]$r.IsInherited; inherit_only=[bool]$inhOnly }; "
        "  } "
        "}; "
        "ConvertTo-Json -Depth 4 -Compress @{ allowed_user_sids=$allowedUsers; entries=$entries }"
    )
    env = dict(os.environ)
    env["MUSE_ACL_DIRS"] = json.dumps(list(dirs))
    env["MUSE_USER_PROFILE"] = str(settings_user_profile or "")
    res = _run_headless(
        ["powershell", "-NoProfile", "-NonInteractive", "-WindowStyle", "Hidden", "-Command", ps_script],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        timeout=30, env=env,
    )
    if res.returncode != 0:
        err = (res.stderr or res.stdout or "Get-Acl failed").strip()
        raise RuntimeError(err)
    data = json.loads((res.stdout or "{}").strip() or "{}")
    return data.get("entries") or [], data.get("allowed_user_sids") or []


def check_tray(config_ports=None):
    """Tray process + running process privilege levels + scheduled tasks +
    firewall rules + venv + Tray files + task -Settings + install-folder ACL +
    watchdog heartbeat. Single unified layout:
    bridge runtime <repo>\\MuseBridge\\Tray, venv <repo>\\jupyter-env,
    all three scheduled tasks and all three firewall rules are required.
    Only meaningful on the PC itself; elsewhere this reports SKIP rather
    than a false FAIL."""
    if platform.system() != "Windows":
        segment("Tray", "SKIP", "not on the PC; Tray state can only be checked there")
        return
    try:
        proc = _run_headless(
            ["tasklist", "/FO", "CSV", "/NH", "/FI", "IMAGENAME eq MuseBridgeTray.exe"],
            capture_output=True, text=True, errors="replace", timeout=30,
        )
        tray_pids = []
        for row in csv.reader(io.StringIO(proc.stdout or "")):
            if len(row) >= 2 and row[0].strip().lower() == "musebridgetray.exe":
                try:
                    pid = int(row[1].strip())
                except ValueError:
                    continue
                img = _win_query_process_image(pid)
                if img and os.path.normcase(os.path.normpath(img)) != os.path.normcase(os.path.normpath(TRAY_EXE)):
                    continue
                tray_pids.append(pid)
        running = len(tray_pids) > 0
        # HasBootTask=false in settings.json means the user deliberately
        # skipped the pre-login Boot task (README risk section); do not
        # flag it missing then.
        has_boot = True
        mode = "full"
        tray_port = 8888
        settings_user_profile = None
        tray_settings_problems = []
        try:
            with open(TRAY_SETTINGS, "r", encoding="utf-8-sig") as f:
                _settings = json.load(f)
            if not isinstance(_settings, dict):
                tray_settings_problems.append(
                    "MuseBridgeTray.settings.json top level must be a JSON object")
            else:
                if _settings.get("HasBootTask") is False:
                    has_boot = False
                _mode = _settings.get("Mode")
                if _mode is not None:
                    if isinstance(_mode, str) and _mode.strip().lower() in ("full", "sandbox"):
                        mode = _mode.strip().lower()
                    else:
                        tray_settings_problems.append(
                            "settings Mode must be 'full' or 'sandbox': %r"
                            % (_mode,))
                if mode == "sandbox":
                    _sb = _settings.get("SandboxDir")
                    _effective_sb = (
                        _sb.strip()
                        if isinstance(_sb, str) and _sb.strip()
                        else os.path.join(REPO_ROOT, "workspace")
                    )
                    if not os.path.isdir(_effective_sb):
                        tray_settings_problems.append(
                            "settings SandboxDir directory does not exist: %s"
                            % (_effective_sb,))
                if _settings.get("UserProfile"):
                    settings_user_profile = str(_settings.get("UserProfile"))
                for _key in ("JupyterExe", "RootDir", "UserProfile"):
                    _val = _settings.get(_key)
                    if _val and not os.path.exists(str(_val)):
                        tray_settings_problems.append(
                            "settings %s path does not exist: %s" % (_key, _val))
                _port = _settings.get("Port")
                if _port is not None:
                    if not (
                        isinstance(_port, int) and not isinstance(_port, bool)
                        and 1 <= _port <= 65535
                    ):
                        tray_settings_problems.append(
                            "settings Port is not a valid port: %r" % (_port,))
                    else:
                        tray_port = _port
        except FileNotFoundError:
            pass
        except Exception as e:
            tray_settings_problems.append(
                "MuseBridgeTray.settings.json is not valid JSON (%s); "
                "Tray silently falls back to defaults" % e)
        required = (("MuseBridge-Login", "MuseBridge-Boot",
                     "MuseBridge-Watchdog") if has_boot else
                    ("MuseBridge-Login", "MuseBridge-Watchdog"))
        found = []
        for name in required:
            t = _run_headless(
                ["schtasks", "/query", "/tn", name],
                capture_output=True, text=True, errors="replace", timeout=30,
            )
            if t.returncode == 0:
                found.append(name)
        missing_tasks = [n for n in required if n not in found]

        fw_rules = ("MuseBridge-Allow-Tailnet", "MuseBridge-Block-LAN", "MuseBridge-Block-Public")
        missing_fw = []
        # Prefer locale-independent Get-NetFirewallRule (Enabled is True/False
        # on all Windows UI languages); fall back to netsh if unavailable.
        fw_ps = (
            "Get-NetFirewallRule -DisplayName "
            + ",".join("'%s'" % r for r in fw_rules)
            + " -ErrorAction SilentlyContinue | "
            "ForEach-Object { $_.DisplayName + '=' + $_.Enabled }"
        )
        fw_res = _run_headless(
            ["powershell", "-NoProfile", "-NonInteractive", "-WindowStyle", "Hidden", "-Command", fw_ps],
            capture_output=True, text=True, errors="replace", timeout=30,
        )
        if fw_res.returncode == 0:
            fw_map = {}
            for ln in (fw_res.stdout or "").splitlines():
                if "=" in ln:
                    k, v = ln.strip().split("=", 1)
                    # Multiple rules with same name: enabled if any is True.
                    if k not in fw_map or v.strip().lower() == "true":
                        fw_map[k] = v.strip().lower()
            for rule in fw_rules:
                if rule not in fw_map:
                    missing_fw.append(rule)
                elif fw_map[rule] != "true":
                    missing_fw.append(rule + " (present but not enabled)")
        else:
            for rule in fw_rules:
                f = _run_headless(
                    ["netsh", "advfirewall", "firewall", "show", "rule", "name=%s" % rule],
                    capture_output=True, text=True, errors="replace", timeout=30,
                )
                _out = f.stdout or ""
                if f.returncode != 0 or "No rules match" in _out:
                    missing_fw.append(rule)
                else:
                    m = re.search(r"^\s*Enabled\s*:\s*(\S+)", _out, re.MULTILINE)
                    if m and m.group(1).lower() in ("no", "false"):
                        missing_fw.append(rule + " (present but not enabled)")
    except Exception as e:
        segment("Tray", "FAIL", "tray check failed: %s" % e)
        return

    # A venv folder alone proves nothing (step 3 of install-steps.md):
    # the executables inside it must answer. Same for the Tray files.
    venv_ok = os.path.isfile(VENV_PYTHON) and os.path.isfile(VENV_JUPYTER)

    # Native kernel: the python3 kernelspec must resolve inside the
    # venv (install-steps.md step 3). A user-level kernelspec left by
    # another environment (e.g. Anaconda) shadows the venv's own spec
    # and the kernel silently runs that environment's Python.
    kernelspec_problem = None
    if venv_ok:
        try:
            ks = _run_headless(
                [VENV_JUPYTER, "kernelspec", "list", "--json"],
                env=dict(os.environ, JUPYTER_PREFER_ENV_PATH="1"),  # as Tray does
                capture_output=True, text=True, errors="replace",
                timeout=30,
            )
            if ks.returncode != 0:
                kernelspec_problem = (
                    "jupyter kernelspec list failed (exit %d); "
                    "re-run install-steps.md step 3" % ks.returncode)
            else:
                spec = (json.loads(ks.stdout or "{}")
                        .get("kernelspecs", {}).get("python3", {}))
                resource_dir = spec.get("resource_dir") or ""
                argv = (spec.get("spec") or {}).get("argv") or []
                argv0 = argv[0] if argv else ""
                venv_prefix = (os.path.normcase(os.path.normpath(VENV_DIR))
                               .replace("/", "\\").rstrip("\\") + "\\")
                res_norm = resource_dir.replace("/", "\\").lower()
                argv0_norm = argv0.replace("/", "\\").lower()
                if not res_norm.startswith(venv_prefix.lower()):
                    kernelspec_problem = (
                        "kernel python3 points outside the venv: %s "
                        "(kernel would run another environment's Python, "
                        "e.g. Anaconda; re-run install-steps.md step 3 "
                        "kernelspec fix)"
                        % (resource_dir or "not registered"))
                elif (argv0 and argv0.lower() not in ("python", "python3")
                      and not argv0_norm.startswith(venv_prefix.lower())):
                    kernelspec_problem = (
                        "kernel python3 argv points outside the venv: %s "
                        "(re-run install-steps.md step 3 kernelspec fix)"
                        % argv0)
                else:
                    # A venv created from Anaconda's Python still reports
                    # a native resource_dir; check its base prefix too.
                    bp = _run_headless(
                        [VENV_PYTHON, "-c",
                         "import sys; print(sys.base_prefix)"],
                        capture_output=True, text=True, errors="replace",
                        timeout=30,
                    )
                    base_prefix = (bp.stdout or "").strip()
                    if ("anaconda" in base_prefix.lower()
                            or "miniconda" in base_prefix.lower()):
                        kernelspec_problem = (
                            "venv base is Anaconda/Miniconda: %s "
                            "(rebuild the venv with native Python, "
                            "install-steps.md steps 1 and 3)" % base_prefix)
        except Exception as e:
            kernelspec_problem = "could not check kernelspec: %s" % e
    tray_exe_ok = os.path.isfile(TRAY_EXE)
    tray_settings_ok = os.path.isfile(TRAY_SETTINGS)

    # Task -Settings: all three tasks must have the battery/timeout
    # settings from step 6 (DisallowStartIfOnBatteries=False,
    # StopIfGoingOnBatteries=False, ExecutionTimeLimit=PT0S).
    # Get-ScheduledTask returns ExecutionTimeLimit as the ISO-8601
    # duration string PT0S for TimeSpan.Zero, not 00:00:00.
    # Skipped when a task is missing - that problem is already reported.
    settings_ok = True
    settings_detail = ""
    if not missing_tasks:
        try:
            task_names = ",".join("'%s'" % n for n in required)
            ps = (
                "Get-ScheduledTask -TaskName " + task_names +
                " -ErrorAction Stop | "
                "ForEach-Object { $_.TaskName + ':' + "
                "$_.Settings.DisallowStartIfOnBatteries + ',' + "
                "$_.Settings.StopIfGoingOnBatteries + ',' + "
                "$_.Settings.ExecutionTimeLimit + ',' + "
                "$_.Principal.LogonType + ',' + $_.Principal.RunLevel }"
            )
            sp = _run_headless(
                ["powershell", "-NoProfile", "-NonInteractive", "-WindowStyle", "Hidden", "-Command", ps],
                capture_output=True, text=True, errors="replace", timeout=30,
            )
            lines = [ln.strip() for ln in (sp.stdout or "").splitlines()
                     if ln.strip()]
            # Full mode tasks run Highest; sandbox tasks must run Limited
            # (a sandbox install whose tasks are Highest is not sandboxed).
            _runlevel = "Limited" if mode == "sandbox" else "Highest"
            def _bad(ln):
                name = ln.split(":", 1)[0]
                if name in ("MuseBridge-Watchdog", "MuseBridge-Boot"):
                    return not ln.endswith(
                        ":False,False,PT0S,S4U," + _runlevel)
                return (":False,False,PT0S," not in ln
                        or not ln.endswith("," + _runlevel))
            bad = [ln for ln in lines if _bad(ln)]
            if sp.returncode != 0 or len(lines) != len(required) or bad:
                settings_ok = False
                settings_detail = (
                    "task -Settings/RunLevel wrong (expected RunLevel=%s for mode '%s'): %s"
                    % (_runlevel, mode, "; ".join(bad))
                    if bad
                    else "task -Settings wrong: could not read task settings"
                )
        except Exception as e:
            settings_ok = False
            settings_detail = "could not read task settings: %s" % e

    # Watchdog heartbeat: the Tray writes heartbeat-ui.txt /
    # heartbeat-headless.txt; the newest one must be fresh (5 min).
    tray_dir = TRAY_DIR
    hb_age = None
    for hb in (os.path.join(tray_dir, "heartbeat-ui.txt"),
               os.path.join(tray_dir, "heartbeat-headless.txt")):
        if os.path.exists(hb):
            age = time.time() - os.path.getmtime(hb)
            if hb_age is None or age < hb_age:
                hb_age = age
    hb_problem = None
    if hb_age is not None and hb_age < -60:
        hb_problem = ("heartbeat timestamp is in the future (%d s); "
                      "check the Windows clock" % int(-hb_age))
    elif hb_age is None:
        hb_problem = ("no heartbeat file "
                      "(heartbeat-ui.txt / heartbeat-headless.txt)")
    elif hb_age > 300:
        hb_problem = "heartbeat stale (newest is %d s old)" % int(hb_age)

    notes = []
    if os.path.exists(os.path.join(tray_dir, "watchdog_pause_until.txt")):
        notes.append("watchdog paused")
    if os.path.exists(os.path.join(tray_dir, "user_stopped.flag")):
        notes.append("user stopped flag present")
    if not os.path.exists(os.path.join(
            TRAY_DIR, "jupyter-home", "config", "jupyter_server_config.json")):
        notes.append("still shares settings with the user's own Jupyter "
                     "(bridge-changes.md, Rebuild Tray)")
    try:
        with open(os.path.join(VENV_DIR, "etc", "ipython", "ipython_kernel_config.py"),
                  encoding="utf-8", errors="replace") as f:
            recording = "muse_command_log" in f.read()
    except OSError:
        recording = False
    if not recording:
        notes.append("command record is off (optional; install-steps.md step 3 turns it on)")
    detail = ""
    if notes:
        detail = "; " + "; ".join(notes)

    # failure_budget.json: the Tray writes it on the FIRST auto-restart
    # failure (needsAttention stays false until 10 failures in 24h). It
    # is not auto-deleted on recovery; only a manual Tray restart/start
    # clears it. Mere existence is not a failure.
    # Only fail when needsAttention is true and the window is fresh.
    budget_problem = None
    budget_path = os.path.join(tray_dir, "failure_budget.json")
    if os.path.exists(budget_path):
        try:
            with open(budget_path, "r", encoding="utf-8") as f:
                budget = json.load(f)
            stale = False
            ws = budget.get("windowStartUtc")
            if ws:
                try:
                    s = str(ws).replace("Z", "+00:00")
                    if "." in s:
                        # C# "o" format writes 7 fractional digits;
                        # older Pythons reject them, so drop the fraction
                        # (sub-second precision is irrelevant to a 24h
                        # window).
                        dot = s.index(".")
                        tz = ""
                        for j in range(dot + 1, len(s)):
                            if s[j] in "+-":
                                tz = s[j:]
                                break
                        s = s[:dot] + tz
                    start = datetime.datetime.fromisoformat(s)
                    if start.tzinfo is None:
                        start = start.replace(tzinfo=datetime.timezone.utc)
                    stale = ((datetime.datetime.now(datetime.timezone.utc)
                              - start).total_seconds() >= 24 * 3600)
                except ValueError:
                    stale = False
            if budget.get("needsAttention") is True and not stale:
                budget_problem = (
                    "failure budget exhausted (%s/%s auto-restart failures "
                    "in 24h): Tray needs attention - restart Jupyter from "
                    "the tray to clear it"
                    % (budget.get("failureCount"), budget.get("budgetLimit")))
        except Exception as e:
            budget_problem = ("failure_budget.json is unreadable (%s); "
                              "restart Jupyter from the tray to reset it" % e)

    # Process privilege check: inspect actual token elevation of running
    # Tray and Jupyter processes (not only scheduled-task RunLevel settings).
    proc_priv_problems = []
    proc_priv_summary = ""
    try:
        targets = {}
        for tpid in tray_pids:
            targets[tpid] = "MuseBridgeTray"

        venv_prefix_norm = os.path.normcase(os.path.normpath(VENV_DIR)).rstrip("\\") + "\\"
        check_ports = [tray_port]
        for cp in (config_ports or ()):
            if cp not in check_ports:
                check_ports.append(cp)

        # Source 1: processes listening on configured Jupyter port(s).
        ns = _run_headless(
            ["netstat", "-ano"], capture_output=True, text=True,
            errors="replace", timeout=20,
        )
        for ln in (ns.stdout or "").splitlines():
            parts = ln.strip().split()
            if len(parts) >= 5 and parts[0] == "TCP" and parts[3] == "LISTENING":
                if any(parts[1].endswith(":%d" % cp) for cp in check_ports):
                    try:
                        lpid = int(parts[4])
                    except ValueError:
                        continue
                    if lpid <= 0 or lpid in targets:
                        continue
                    img = _win_query_process_image(lpid)
                    img_norm = os.path.normcase(os.path.normpath(img)) if img else ""
                    base_name = os.path.basename(img_norm) if img_norm else ""
                    if (
                        not img
                        or img_norm.startswith(venv_prefix_norm)
                        or base_name.startswith("jupyter")
                        or base_name in ("python.exe", "pythonw.exe")
                    ):
                        targets[lpid] = "Jupyter"

        # Source 2: Win32_Process entries referencing this install's venv (best effort).
        wmi_ps = (
            "[Console]::OutputEncoding = [System.Text.Encoding]::UTF8; "
            "Get-CimInstance Win32_Process -Filter "
            "\"Name='jupyter-lab.exe' OR Name='jupyter.exe' OR Name='python.exe' OR Name='pythonw.exe'\" "
            "-ErrorAction Stop | ForEach-Object { "
            "ConvertTo-Json -Compress @{ pid=$_.ProcessId; name=$_.Name; exe=$_.ExecutablePath; cmd=$_.CommandLine } }"
        )
        wmi_res = _run_headless(
            ["powershell", "-NoProfile", "-NonInteractive", "-WindowStyle", "Hidden", "-Command", wmi_ps],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=20,
        )
        if wmi_res.returncode == 0:
            for ln in (wmi_res.stdout or "").splitlines():
                ln = ln.strip()
                if not ln:
                    continue
                try:
                    wp = json.loads(ln)
                except Exception:
                    continue
                wpid = int(wp.get("pid") or 0)
                if wpid <= 0 or wpid in targets:
                    continue
                ep = os.path.normcase(os.path.normpath(wp.get("exe") or "")) if wp.get("exe") else ""
                cl = str(wp.get("cmd") or "")
                cl_lower = cl.lower()
                in_venv = ep.startswith(venv_prefix_norm) or (venv_prefix_norm in cl_lower)
                wname = str(wp.get("name") or "").lower()
                if in_venv and (wname.startswith("jupyter") or "jupyter" in cl_lower or "ipykernel" in cl_lower):
                    targets[wpid] = "Jupyter"

        proc_records = [
            (pid, label, _win_check_process_elevation(pid))
            for pid, label in targets.items()
        ]
        proc_priv_problems, proc_priv_summary = _evaluate_process_privileges(mode, proc_records)
    except Exception as e:
        if mode == "sandbox":
            proc_priv_problems.append(
                "could not check running Tray/Jupyter process privilege levels: %s" % e
            )

    # Install-folder ACL check (repo root, Tray dir, venv dir).
    acl_problems = []
    try:
        acl_dirs = [REPO_ROOT]
        if os.path.isdir(TRAY_DIR):
            acl_dirs.append(TRAY_DIR)
        if os.path.isdir(VENV_DIR):
            acl_dirs.append(VENV_DIR)
        acl_entries, allowed_user_sids = _collect_windows_acls(
            acl_dirs, settings_user_profile=settings_user_profile
        )
        acl_findings = _evaluate_install_folder_acl(acl_entries, allowed_user_sids)
        if acl_findings:
            acl_problems.append(
                'install-folder ACL unsafe: %s - restrict write access to your own '
                'account, Administrators, and SYSTEM (inspect with icacls "%s", '
                'remove broad write grants such as Everyone/Users/Authenticated '
                'Users, or install under %%USERPROFILE%%\\MuseForWindows)'
                % ("; ".join(acl_findings), REPO_ROOT)
            )
    except Exception as e:
        acl_problems.append("could not verify install-folder ACL: %s" % e)

    problems = []
    if not running:
        problems.append("Tray is not running (double-click RunLocalMuse.bat)")
    if missing_tasks:
        problems.append("scheduled task(s) missing: %s (install-steps.md step 6)" % ", ".join(missing_tasks))
    if missing_fw:
        problems.append("firewall rule(s) missing: %s (install-steps.md step 7)" % ", ".join(missing_fw))
    if not venv_ok:
        problems.append("Python environment incomplete: %s or jupyter.exe missing "
                        "(install-steps.md step 3)" % VENV_PYTHON)
    if kernelspec_problem:
        problems.append(kernelspec_problem)
    if not tray_exe_ok:
        problems.append("MuseBridgeTray.exe missing: %s (install-steps.md step 5)" % TRAY_DIR)
    for _sp in tray_settings_problems:
        problems.append(_sp)
    if not tray_settings_ok:
        problems.append("MuseBridgeTray.settings.json missing: %s "
                        "(re-run install-steps.md step 5 to rewrite it)" % TRAY_DIR)
    if not settings_ok:
        problems.append(settings_detail
                        + " (re-run install-steps.md step 6 for that task)")
    for _pp in proc_priv_problems:
        problems.append(_pp)
    for _ap in acl_problems:
        problems.append(_ap)
    if hb_problem:
        problems.append(hb_problem
                        + " (Tray may be stuck; check %s)" % os.path.join(TRAY_DIR, "tray.log"))
    if budget_problem:
        problems.append(budget_problem)
    if not problems:
        priv_part = ("; " + proc_priv_summary) if proc_priv_summary else ""
        segment("Tray", "PASS",
                "MuseBridgeTray running (mode: %s%s); tasks: %s (settings ok); firewall "
                "rules: %s; venv executables ok; kernelspec native; "
                "Tray files ok; install-folder ACL ok; heartbeat "
                "fresh (%d s)%s"
                % (mode, priv_part, ", ".join(found), ", ".join(fw_rules), int(hb_age), detail))
    else:
        segment("Tray", "FAIL", "%d problem(s) found%s\n  - %s"
                % (len(problems), detail, "\n  - ".join(problems)))


def check_kernels(session, warn_above):
    """Kernel count on the server."""
    if session is None:
        segment("Kernels", "SKIP", "skipped: Jupyter login failed above")
        return
    opener, cj, base = session
    try:
        kernels = driver.list_kernels(opener, cj, base=base)
    except Exception as e:
        segment("Kernels", "FAIL", "could not list kernels: %s" % e)
        return
    count = len(kernels)
    if count > warn_above:
        segment("Kernels", "FAIL",
                "%d kernels are open, more than the limit of %d" % (count, warn_above))
    else:
        segment("Kernels", "PASS", "%d kernel(s) on server" % count)


def check_agy():
    """agy CLI present and responding to --help.

    agy is installed on the PC, not on a remote machine, so from
    anywhere else this reports SKIP rather than a false FAIL.
    """
    if platform.system() != "Windows":
        segment("agy CLI", "SKIP",
                "agy is installed on the PC, not on this machine")
        return
    exe = shutil.which("agy")
    if not exe:
        # An already-running Jupyter/WMI/S4U process may inherit a stale
        # PATH or empty LOCALAPPDATA; check LOCALAPPDATA first, then the
        # UserProfile recorded in MuseBridgeTray.settings.json.
        local_app_data = os.environ.get("LOCALAPPDATA", "")
        if local_app_data:
            candidate = os.path.join(local_app_data, "agy", "bin", "agy.exe")
            if os.path.isfile(candidate):
                exe = candidate
    if not exe and os.path.isfile(TRAY_SETTINGS):
        try:
            with open(TRAY_SETTINGS, "r", encoding="utf-8-sig") as f:
                _up = (json.load(f) or {}).get("UserProfile")
            if _up:
                candidate = os.path.join(str(_up), "AppData", "Local", "agy", "bin", "agy.exe")
                if os.path.isfile(candidate):
                    exe = candidate
        except Exception:
            pass
    if not exe:
        segment("agy CLI", "SKIP",
                "agy is not installed. It is optional; the bridge does not need it")
        return
    try:
        proc = _run_headless(
            [exe, "--help"], capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=30
        )
    except Exception as e:
        segment("agy CLI", "FAIL", "agy --help failed: %s" % e)
        return
    if proc.returncode == 0 and (proc.stdout or proc.stderr):
        segment("agy CLI", "PASS", "agy found at %s and answers --help" % exe)
    else:
        segment("agy CLI", "FAIL",
                "agy is installed but does not answer")


def main():
    parser = argparse.ArgumentParser(
        description="One-click health check: Tailscale, Jupyter, Tray, kernels, agy CLI."
    )
    parser.add_argument(
        "--config", default=None,
        help="Path to config.json (default: config.json next to driver.py).",
    )
    parser.add_argument(
        "--kernel-warn-above", type=int, default=10,
        help="Kernel count above which the Kernels segment fails (default: 10).",
    )
    args = parser.parse_args()
    if args.kernel_warn_above < 0:
        parser.error("--kernel-warn-above must be zero or more.")

    try:
        config = driver.load_config(args.config)
    except (FileNotFoundError, ValueError) as e:
        print("ERROR:", e)
        sys.exit(1)

    check_tailscale()
    session = check_jupyter(config)
    check_tray(config_ports=config.get("_resolved_ports"))
    check_kernels(session, args.kernel_warn_above)
    check_agy()

    print()
    print("Summary:")
    for name, state in RESULTS.items():
        print("  %s: %s" % (name, state))
    skipped = [name for name, state in RESULTS.items() if state == "SKIP"]
    if "FAIL" in RESULTS.values():
        if skipped:
            print("Skipped segment(s): %s" % ", ".join(skipped))
        print("Result: FAIL - follow the next step under the first [FAIL] above, then run this again.")
        sys.exit(1)
    if skipped:
        print("Result: PASS (with skipped segment(s): %s) - not every segment ran."
              % ", ".join(skipped))
        sys.exit(0)
    print("Result: PASS - all segments ok.")
    sys.exit(0)


if __name__ == "__main__":
    main()
