#!/usr/bin/env python3
"""Is it safe to change the bridge now? Run this on the PC before you do.

    python scripts/bridge-gate.py --for update --backup <backup-folder>
    python scripts/bridge-gate.py --for repair --part Jupyter

An update needs a healthy bridge, a real backup, and no work in progress.
A repair starts with a broken bridge, so it needs a part that is really
failing, and no work in progress.

Exit code 0: go ahead. 3: stop, and the reason is printed. 1: the check
itself could not run. It catches mistakes. It cannot stop someone who
chooses to ignore it.
"""
import argparse
import datetime
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TRAY_DIR = os.path.join(ROOT, "MuseBridge", "Tray")
sys.path.insert(0, os.path.join(ROOT, "jupyter"))
import driver

PARTS = ("Tailscale", "Jupyter", "Tray", "Kernels")
# Backed up copies must equal the files in use now.
BACKUP_FILES = (
    os.path.join(TRAY_DIR, "MuseBridgeTray.settings.json"),
    os.path.join(ROOT, "jupyter", "config.json"),
    os.path.join(ROOT, "RunLocalMuse.bat"),
)
_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def _run_headless(cmd, timeout):
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                          errors="replace", timeout=timeout, stdin=subprocess.DEVNULL,
                          creationflags=_NO_WINDOW)


def health():
    """{part: PASS/FAIL/SKIP} from the normal health check."""
    proc = _run_headless(
        [sys.executable, os.path.join(ROOT, "scripts", "check-all.py")], timeout=300)
    found = dict((name, state) for state, name in re.findall(
        r"^\[(PASS|FAIL|SKIP)\] (.+?) - ", proc.stdout, re.MULTILINE))
    if not all(p in found for p in PARTS):
        raise RuntimeError((proc.stdout + proc.stderr).strip()[-1500:])
    return found, proc.stdout


def backup_problem(folder):
    """None if the folder is a usable backup, else the reason it is not."""
    if not folder:
        return "no backup folder was given (--backup)"
    folder = os.path.realpath(folder)
    if not os.path.isdir(folder):
        return "the backup folder does not exist: %s" % folder
    root = os.path.realpath(ROOT)
    if os.path.normcase(folder + os.sep).startswith(os.path.normcase(root + os.sep)):
        return "the backup is inside the install folder, so it could be lost with it"
    copies = {}
    for dp, _, names in os.walk(folder):
        for n in names:
            copies.setdefault(n.lower(), []).append(os.path.join(dp, n))
    for path in BACKUP_FILES:
        if not os.path.exists(path):
            continue
        with open(path, "rb") as f:
            current = f.read()
        same = False
        for copy in copies.get(os.path.basename(path).lower(), []):
            with open(copy, "rb") as f:
                same = same or f.read() == current
        if not same:
            return "the backup has no current copy of %s" % os.path.basename(path)
    return None


def processes():
    """Running processes on Windows: [{pid, name, command, started (UTC)}]."""
    script = (
        "[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false); "
        "Get-CimInstance Win32_Process | ForEach-Object { [pscustomobject]@{ "
        "pid = $_.ProcessId; name = $_.Name; command = \"$($_.CommandLine)\"; "
        "started = if ($_.CreationDate) { $_.CreationDate.ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ') } else { '' } } } "
        "| ConvertTo-Json -Compress")
    proc = _run_headless(["powershell.exe", "-NoProfile", "-NonInteractive",
                          "-WindowStyle", "Hidden", "-Command", script], timeout=60)
    if proc.returncode != 0:
        raise RuntimeError("could not list processes: %s" % proc.stderr.strip()[-300:])
    data = json.loads(proc.stdout)
    return data if isinstance(data, list) else [data]


def running_tasks(procs):
    """Long tasks started with wmi-run.ps1, and agy runs."""
    found = []
    for p in procs:
        name = (p.get("name") or "").lower()
        cmd = p.get("command") or ""
        if name in ("powershell.exe", "pwsh.exe", "agy.exe") and not cmd:
            # Windows hides this from a window with fewer rights. Not
            # knowing must not look the same as "nothing is running".
            raise RuntimeError(
                "process %s (%s) belongs to a higher-rights session and could not be "
                "inspected; run this check from a kernel or an administrator window"
                % (p["pid"], name))
        # Match the program, not only the text: a search or an editor can
        # have these words in its command line too.
        if name in ("powershell.exe", "pwsh.exe") and re.search(
                r"-File\s+(?:\"[^\"]*|\S*)\bwmi-run\.ps1", cmd, re.IGNORECASE):
            found.append("a long task (process %s)" % p["pid"])
        elif name == "agy.exe" and re.search(r"\s-p\b", cmd):
            found.append("an agy run (process %s)" % p["pid"])
    # Tasks started without -Wait leave no watcher, only their record.
    alive = {}
    for p in procs:
        alive[p["pid"]] = p.get("started") or ""
    for t in recorded_tasks():
        if _same_time(alive.get(t.get("pid")), t.get("t")):
            found.append("a long task (process %s)" % t["pid"])
    return found


def recorded_tasks():
    """Tasks in the command record that were started without a watcher."""
    tasks = []
    for name in ("muse-commands.log.1", "muse-commands.log"):
        try:
            with open(os.path.join(TRAY_DIR, "command-log", name), encoding="utf-8", errors="replace") as f:
                for line in f:
                    if '"nowait"' in line:
                        try:
                            tasks.append(json.loads(line))
                        except ValueError:
                            pass
        except OSError:
            pass
    return tasks


def _same_time(started, recorded):
    """Process numbers are reused, so the start time must match too."""
    try:
        a, b = (datetime.datetime.fromisoformat(str(x).replace("Z", "+00:00"))
                for x in (started, recorded))
    except ValueError:
        return False
    return abs((b - a).total_seconds()) < 60


def busy_kernels(my_kernel):
    """How many kernels are running code, apart from the one running this."""
    opener, cj, base = driver.login_session(driver.load_config())
    busy = [k.get("id") for k in driver.list_kernels(opener, cj, base=base)
            if k.get("execution_state") == "busy"]
    if my_kernel in busy:
        busy.remove(my_kernel)
    elif not my_kernel and busy and os.environ.get("JPY_PARENT_PID"):
        # Started from a kernel, which is busy because it waits for us.
        busy.pop()
    return len(busy)


def main():
    ap = argparse.ArgumentParser(description="Check whether the bridge may be changed now.")
    ap.add_argument("--for", dest="purpose", required=True, choices=("update", "repair"))
    ap.add_argument("--backup", help="Backup folder. Needed for an update.")
    ap.add_argument("--part", choices=PARTS, help="The part to repair. Needed for a repair.")
    ap.add_argument("--my-kernel", default=None,
                    help="ID of the kernel running this check (k.kernel_id), so it is not counted.")
    ap.add_argument("--user-agreed-to-stop-tasks", action="store_true",
                    help="The user was told which work will stop, and agreed.")
    args = ap.parse_args()
    if args.purpose == "repair" and not args.part:
        ap.error("--for repair needs --part")
    if os.name != "nt":
        print("ERROR:", driver.explain(
            "This check must run on the Windows PC.", "Nothing was checked.",
            "Run it through a kernel on the PC."))
        sys.exit(1)

    stops, notes = [], []
    try:
        found, report = health()
        failing = [p for p in PARTS if found[p] == "FAIL"]
        if args.purpose == "update":
            if failing:
                stops.append("The bridge is not healthy: %s failed. Repair it first." % ", ".join(failing))
            elif any(found[p] == "SKIP" for p in PARTS):
                stops.append("Part of the health check did not run, so the bridge may not be healthy.")
            problem = backup_problem(args.backup)
            if problem:
                stops.append("There is no usable backup: %s." % problem)
        elif args.part not in failing:
            stops.append("%s is working, so it does not need a repair. Failing now: %s."
                         % (args.part, ", ".join(failing) or "nothing"))
        elif len(failing) > 1:
            notes.append("Also failing: %s. Tray starts Jupyter, so if both fail, start with Tray."
                         % ", ".join(p for p in failing if p != args.part))

        work = running_tasks(processes())
        if found["Jupyter"] == "PASS":
            busy = busy_kernels(args.my_kernel)
            if busy:
                work.append("%d kernel(s) running code" % busy)
        else:
            notes.append("Jupyter is not answering, so running kernels could not be counted.")
        if work and args.user_agreed_to_stop_tasks:
            notes.append("The user agreed that this may stop: %s." % ", ".join(work))
        elif work:
            stops.append("Work is in progress and could be lost: %s. Wait, or ask the user." % ", ".join(work))
    except Exception as e:
        print("ERROR:", driver.explain(
            "The safety check could not finish.", "It is not known whether a change is safe.",
            "Do not change the bridge. Solve this first.", str(e)))
        sys.exit(1)

    for n in notes:
        print("Note: " + n)
    if stops:
        print("STOP. Do not change the bridge yet.")
        for s in stops:
            print("  - " + s)
        sys.exit(3)
    print("GO. The %s may start. Change only %s, and confirm the user agreed." % (
        args.purpose, args.part if args.part else "what this update needs"))


if __name__ == "__main__":
    main()
