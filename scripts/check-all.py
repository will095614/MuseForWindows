#!/usr/bin/env python3
"""One-click health check for the local Jupyter bridge, segment by segment.

Python twin of check-all.ps1: same five segments, same PASS / FAIL /
SKIP reporting, same exit code (0 when no segment fails, 1 when any
segment fails). The result line says PASS only when every segment
passed; any skipped segment is named in the result line, never
silently counted as a pass.
Run it on the PC, or from any machine that reaches the PC over Tailscale
(it uses jupyter/driver.py for the Jupyter segments).

Segments, in order:
  1. Tailscale   - client running and backend up
  2. Jupyter     - login page answers and login succeeds (config.json)
  3. Tray        - MuseBridgeTray process, scheduled tasks, firewall
                   rules and venv (PC only; SKIP elsewhere - the Tray
                   only exists on the PC)
  4. Kernels     - kernel count on the server (fails when above threshold)
  5. agy CLI     - agy command present and responding to --help

NOTE: web-Gemini login is NOT checked here. It lives in the cloud
browser and is confirmed separately there, never from this machine.

Requires jupyter/config.json (copy jupyter/config.example.json and fill
in your own values first). Only the standard library is used, plus
jupyter/driver.py from this repo.
"""
import argparse
import json
import os
import platform
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "jupyter"))
import driver

RESULTS = {}


def segment(name, state, detail):
    RESULTS[name] = state
    print("[%s] %s - %s" % (state, name, detail))


def check_tailscale():
    """Tailscale client up? Checked via `tailscale status --json`."""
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
    """Tray process + scheduled tasks + firewall rules + venv. Single
    install: bridge root C:\\MuseBridge, venv C:\\jupyter-env, all three
    scheduled tasks and all three firewall rules are required. Only
    meaningful on the PC itself; elsewhere this reports SKIP rather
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
        required = ("MuseBridge-Login", "MuseBridge-Boot", "MuseBridge-Watchdog")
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

    venv_ok = os.path.isdir(r"C:\jupyter-env")

    tray_dir = r"C:\MuseBridge"
    notes = []
    if os.path.exists(os.path.join(tray_dir, "watchdog_pause_until.txt")):
        notes.append("watchdog paused")
    if os.path.exists(os.path.join(tray_dir, "user_stopped.flag")):
        notes.append("user stopped flag present")
    detail = ""
    if notes:
        detail = "; " + "; ".join(notes)

    problems = []
    if not running:
        problems.append("MuseBridgeTray process not running")
    if missing_tasks:
        problems.append("scheduled task(s) missing: %s" % ", ".join(missing_tasks))
    if missing_fw:
        problems.append("firewall rule(s) missing: %s" % ", ".join(missing_fw))
    if not venv_ok:
        problems.append(r"venv missing: C:\jupyter-env")
    if not problems:
        segment("Tray", "PASS",
                "MuseBridgeTray running; tasks: %s; firewall rules: %s; venv: C:\\jupyter-env%s"
                % (", ".join(found), ", ".join(fw_rules), detail))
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
                "  (preview first with --dry-run)"
                % (count, warn_above))
    else:
        segment("Kernels", "PASS", "%d kernel(s) on server" % count)


def check_agy():
    """agy CLI present and responding to --help."""
    exe = shutil.which("agy")
    if not exe:
        segment("agy CLI", "FAIL", "agy command not found on PATH")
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
        segment("agy CLI", "FAIL", "agy found but --help did not succeed")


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
