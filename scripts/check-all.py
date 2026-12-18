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
  3. Tray        - MuseBridgeTray process, scheduled tasks, firewall
                   rules, venv and native kernelspec (PC only; SKIP
                   elsewhere - the Tray only exists on the PC)
  4. Kernels     - kernel count on the server (fails when above threshold)
  5. agy CLI     - agy command present and responding to --help

NOTE: web-Gemini and AI Studio logins are NOT checked here. They live
in the cloud browser and are confirmed separately there, never from
this machine.

Requires jupyter/config.json (copy jupyter/config.example.json and fill
in your own values first). Only the standard library is used, plus
jupyter/driver.py from this repo.
"""
import argparse
import datetime
import json
import os
import platform
import shutil
import subprocess
import sys
import time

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


def segment(name, state, detail):
    RESULTS[name] = state
    print("[%s] %s - %s" % (state, name, detail))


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
        segment("Tailscale", "FAIL", "tailscale command not found on PATH")
        return
    try:
        proc = subprocess.run(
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
                "tailscale not online (BackendState=%s, Self.Online=%s)" % (state, online))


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


def check_tray():
    """Tray process + scheduled tasks + firewall rules + venv + Tray
    files + task -Settings + watchdog heartbeat. Single unified layout:
    bridge runtime <repo>\\MuseBridge\\Tray, venv <repo>\\jupyter-env,
    all three scheduled tasks and all three firewall rules are required.
    Only meaningful on the PC itself; elsewhere this reports SKIP rather
    than a false FAIL."""
    if platform.system() != "Windows":
        segment("Tray", "SKIP", "not on the PC; Tray state can only be checked there")
        return
    try:
        proc = subprocess.run(
            ["tasklist", "/FI", "IMAGENAME eq MuseBridgeTray.exe"],
            capture_output=True, text=True, errors="replace", timeout=30,
        )
        running = "musebridgetray.exe" in (proc.stdout or "").lower()
        # HasBootTask=false in settings.json means the user deliberately
        # skipped the pre-login Boot task (README risk section); do not
        # flag it missing then.
        has_boot = True
        try:
            with open(TRAY_SETTINGS, "r", encoding="utf-8-sig") as f:
                if json.load(f).get("HasBootTask") is False:
                    has_boot = False
        except Exception:
            pass
        required = (("MuseBridge-Login", "MuseBridge-Boot",
                     "MuseBridge-Watchdog") if has_boot else
                    ("MuseBridge-Login", "MuseBridge-Watchdog"))
        found = []
        for name in required:
            t = subprocess.run(
                ["schtasks", "/query", "/tn", name],
                capture_output=True, text=True, errors="replace", timeout=30,
            )
            if t.returncode == 0:
                found.append(name)
        missing_tasks = [n for n in required if n not in found]

        fw_rules = ("MuseBridge-Allow-Tailnet", "MuseBridge-Block-LAN", "MuseBridge-Block-Public")
        missing_fw = []
        for rule in fw_rules:
            f = subprocess.run(
                ["netsh", "advfirewall", "firewall", "show", "rule", "name=%s" % rule],
                capture_output=True, text=True, errors="replace", timeout=30,
            )
            if f.returncode != 0 or "No rules match" in (f.stdout or ""):
                missing_fw.append(rule)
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
            ks = subprocess.run(
                [VENV_JUPYTER, "kernelspec", "list", "--json"],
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
                    bp = subprocess.run(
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
                "$_.Principal.LogonType }"
            )
            sp = subprocess.run(
                ["powershell", "-NoProfile", "-Command", ps],
                capture_output=True, text=True, errors="replace", timeout=30,
            )
            lines = [ln.strip() for ln in (sp.stdout or "").splitlines()
                     if ln.strip()]
            def _bad(ln):
                name = ln.split(":", 1)[0]
                if name in ("MuseBridge-Watchdog", "MuseBridge-Boot"):
                    return not ln.endswith(":False,False,PT0S,S4U")
                return ":False,False,PT0S," not in ln
            bad = [ln for ln in lines if _bad(ln)]
            if sp.returncode != 0 or len(lines) != len(required) or bad:
                settings_ok = False
                settings_detail = ("task -Settings wrong: %s"
                                   % ("; ".join(bad) if bad
                                      else "could not read task settings"))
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
    if hb_age is None:
        hb_problem = ("no heartbeat file "
                      "(heartbeat-ui.txt / heartbeat-headless.txt)")
    elif hb_age > 300:
        hb_problem = "heartbeat stale (newest is %d s old)" % int(hb_age)

    notes = []
    if os.path.exists(os.path.join(tray_dir, "watchdog_pause_until.txt")):
        notes.append("watchdog paused")
    if os.path.exists(os.path.join(tray_dir, "user_stopped.flag")):
        notes.append("user stopped flag present")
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
        except Exception:
            pass

    problems = []
    if not running:
        problems.append("MuseBridgeTray process not running")
    if missing_tasks:
        problems.append("scheduled task(s) missing: %s" % ", ".join(missing_tasks))
    if missing_fw:
        problems.append("firewall rule(s) missing: %s" % ", ".join(missing_fw))
    if not venv_ok:
        problems.append("venv incomplete: %s or jupyter.exe missing "
                        "(a folder alone is not a venv)" % VENV_PYTHON)
    if kernelspec_problem:
        problems.append(kernelspec_problem)
    if not tray_exe_ok:
        problems.append("MuseBridgeTray.exe missing: %s" % TRAY_DIR)
    if not tray_settings_ok:
        problems.append("MuseBridgeTray.settings.json missing: %s "
                        "(re-run install-steps.md step 5 to rewrite it)" % TRAY_DIR)
    if not settings_ok:
        problems.append(settings_detail
                        + " (re-run install-steps.md step 6 for that task)")
    if hb_problem:
        problems.append(hb_problem
                        + " (Tray may be stuck; check %s)" % os.path.join(TRAY_DIR, "tray.log"))
    if budget_problem:
        problems.append(budget_problem)
    if not problems:
        segment("Tray", "PASS",
                "MuseBridgeTray running; tasks: %s (settings ok); firewall "
                "rules: %s; venv executables ok; kernelspec native; "
                "Tray files ok; heartbeat "
                "fresh (%d s)%s"
                % (", ".join(found), ", ".join(fw_rules), int(hb_age), detail))
    else:
        segment("Tray", "FAIL", "%s (found tasks: %s)%s"
                % ("; ".join(problems), ", ".join(found), detail))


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
                "%d kernels on server (above warn level %d); clean up with: "
                "python jupyter/cleanup-kernels.py --i-confirm-long-tasks-are-wmi"
                " (or py if python is not on PATH)"
                "  (preview first with --dry-run)"
                % (count, warn_above))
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
        segment("agy CLI", "FAIL",
                "agy command not found on PATH - install Antigravity CLI "
                "first (see docs/install-steps.md prerequisites: "
                "irm https://antigravity.google/cli/install.ps1 | iex, "
                "then agy --version)")
        return
    try:
        proc = subprocess.run(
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
                "agy found but --help did not succeed (if login expired, "
                "re-login interactively on the PC first - "
                "see docs/call-agy.md)")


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

    try:
        config = driver.load_config(args.config)
    except (FileNotFoundError, ValueError) as e:
        print("ERROR:", e)
        sys.exit(1)

    check_tailscale()
    session = check_jupyter(config)
    check_tray()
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
        print("Result: FAIL - fix the failing segment(s) above.")
        sys.exit(1)
    if skipped:
        print("Result: PASS (with skipped segment(s): %s) - not every segment ran."
              % ", ".join(skipped))
        sys.exit(0)
    print("Result: PASS - all segments ok.")
    sys.exit(0)


if __name__ == "__main__":
    main()
