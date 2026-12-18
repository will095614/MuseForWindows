# Setup and Local Operations Guide (setup-muse-local)

This guide is the single authoritative entry point and workflow for **installing MuseForWindows on a Windows PC** (Part 1) and **operating on the PC afterward** (Part 2).

How this guide pairs with [docs/install-steps.md](install-steps.md):

- **`docs/setup-muse-local.md` (this file)** owns the overall installation workflow (single-folder layout, Step 0, setup overview, scheduled tasks & firewall overview, upgrading, password handoff, and the post-setup follow-up prompt) plus all post-install daily local PC operations.
- **[docs/install-steps.md](install-steps.md)** holds the detailed per-step PowerShell commands, expected success output, common failure fixes for **Steps 1–10**, and the full **Uninstall** procedure. Follow its commands step by step rather than improvising or duplicating them here. For a visual walkthrough aimed at end users, see [MuseBridge/MuseBridge-Tutorial.html](../MuseBridge/MuseBridge-Tutorial.html).

---

## Part 1: Installation and setup (first-time or new PC)

Before starting installation, confirm with the user that they are sitting in front of their Windows PC (see the first check in [docs/muse-guide.md](muse-guide.md)). If they are on a phone, stop and wait until they are at the PC.

### Single-folder local layout rule

All local project files, runtime artifacts, and the Python virtual environment must stay inside **one** top-level `MuseForWindows` folder (default `C:\MuseForWindows`, or `%USERPROFILE%\MuseForWindows` / `$env:USERPROFILE\MuseForWindows` for a single-user setup without touching the `C:\` root):

- `<MuseForWindows>\MuseBridge\` — Repo source files (`MuseBridgeTray.cs`, `MuseBridge-Tutorial.html`).
- `<MuseForWindows>\MuseBridge\Tray\` — Gitignored Tray runtime folder (`MuseBridgeTray.exe`, `MuseBridgeTray.settings.json`, logs `tray.log`/`jupyter.log`/`watchdog.log`/`headless.log`, `heartbeat-*.txt`, `watchdog_*.txt`, `failure_budget.json`, `user_stopped.flag`, and the suggested PC copy of `jupyter-password.txt`).
- `<MuseForWindows>\jupyter-env\` — Gitignored Python virtual environment and JupyterLab (`Scripts\python.exe`, `Scripts\jupyter.exe`, `share\jupyter\kernels\python3`).
- `<MuseForWindows>\jupyter\config.json` — Gitignored local connection config file.
- Optional `RootDir` restriction: JupyterLab serves `C:\` by default, or the user can set `"RootDir": "C:\\Users\\<your-username>"` (or another directory) in `<MuseForWindows>\MuseBridge\Tray\MuseBridgeTray.settings.json`—always inform the user that narrowing `RootDir` shortens Muse's reach to that directory when browsing/managing files via Jupyter.

Never instruct the user to create separate `C:\MuseBridge` or `C:\jupyter-env` folders at the `C:\` root.

### Step 0: Put the files on the PC

Before running installation steps, the repo files must be placed inside that single top-level `MuseForWindows` folder on the Windows PC—either `C:\MuseForWindows` (default) or `%USERPROFILE%\MuseForWindows` (`$env:USERPROFILE\MuseForWindows`, for a single-user location). Choose one of the two methods below.

Method A: Download ZIP (no git required).

1. On the PC, open the repo's GitHub page (https://github.com/will095614/MuseForWindows).
2. Click the green `<> Code` button, select `Download ZIP`, and save it to Desktop.
3. Right-click the ZIP file, choose "Extract All", and extract it to `C:\MuseForWindows` (or `%USERPROFILE%\MuseForWindows`). If extracting creates an extra `MuseForWindows-main` subfolder inside, move all files and subfolders inside it up into the root of `MuseForWindows`.

Method B: git clone (if the user is comfortable with git).

1. Open PowerShell on the PC.
2. Paste one of these commands (if installing from someone else's fork, replace `will095614` with that fork's username):

```powershell
# Default location:
git clone https://github.com/will095614/MuseForWindows.git C:\MuseForWindows

# Or single-user location:
git clone https://github.com/will095614/MuseForWindows.git "$env:USERPROFILE\MuseForWindows"
```

Once done, verify that `<MuseForWindows>\docs\install-steps.md` exists before proceeding.

### Installation overview

Run **Steps 1–10** in [docs/install-steps.md](install-steps.md) in order. The user runs every command manually on their own Windows PC while Muse guides and checks each step's result alongside them. If a step fails, fix and re-run just that step instead of starting over.

- **Prerequisite — Antigravity CLI (`agy`):** Before starting, the user must install the Antigravity CLI (`agy`) and sign in once interactively (`agy --version` and `agy models` must work); Step 10 verifies it and will fail without it (see "Prerequisites / inputs" in [docs/install-steps.md](install-steps.md)).
- **Administrator PowerShell:** Open PowerShell as administrator (`Win + X` → "Windows PowerShell (Admin)" or "Terminal (Admin)", or search PowerShell in Start → "Run as administrator") and `cd` into `$MuseRoot` (`C:\MuseForWindows` or `"$env:USERPROFILE\MuseForWindows"`).

Overview of the 10 steps (exact commands live in [docs/install-steps.md](install-steps.md); using `$MuseRoot` = `C:\MuseForWindows` or `$env:USERPROFILE\MuseForWindows`):

1. **Install Python:** Check whether Python is already installed, and install standard Python from python.org manually if not (do not build the environment with Anaconda's Python).
2. **Install Tailscale and disable key expiry on both devices:** If not yet installed, sign up for a free account first and install it manually. Once connected, Muse opens the Tailscale admin console (`https://login.tailscale.com/admin/machines`) in the cloud browser using password-card credentials (+ user 2FA if prompted) and disables key expiry on both the Windows PC and the Muse VM (see [docs/tailscale.md](tailscale.md)); otherwise keys expire after 180 days by default and silently drop the tunnel.
3. **Create a venv and install JupyterLab:** Create `<MuseForWindows>\jupyter-env`, install JupyterLab + `ipykernel`, and register the native `python3` kernelspec inside `jupyter-env` without mixing in Jupyter from other environments (such as Anaconda).
4. **Set the Jupyter password:** User sets the password directly on their PC; see [Password handoff](#password-handoff) for sharing it via text file.
5. **Compile Tray and write its settings file:** Compile `MuseBridge\MuseBridgeTray.cs` locally using `csc.exe` into `<MuseForWindows>\MuseBridge\Tray\MuseBridgeTray.exe` (no prebuilt `.exe` is shipped in releases), and write the user's profile directory (plus optional `"RootDir"`) into `<MuseForWindows>\MuseBridge\Tray\MuseBridgeTray.settings.json`—required so pre-login S4U startup can find `.jupyter\jupyter_server_config.json`.
6. **Create three scheduled tasks:** `MuseBridge-Login`, `MuseBridge-Boot`, and `MuseBridge-Watchdog` (details below).
7. **Create three firewall rules:** `MuseBridge-Allow-Tailnet`, `MuseBridge-Block-LAN`, and `MuseBridge-Block-Public` (details below).
8. **Create the Desktop fallback bat file (`Start MuseBridge.bat`):** Manual fallback only; never place it in Windows Startup.
9. **Configure both `config.json` files and hand off the password:** Never fill in only one copy—one copy lives on the PC at `<MuseForWindows>\jupyter\config.json` (used by Step 10 `scripts/check-all.ps1`, pointing `password_file` to the PC copy such as `<MuseForWindows>\MuseBridge\Tray\jupyter-password.txt`), and Muse's copy sits next to `driver.py` (pointing `password_file` to `jupyter-password.txt` in Muse's workspace). Never commit either `config.json` (already in `.gitignore`).
10. **Run `scripts/check-all.ps1` to verify:** Checks `Tailscale`, `Jupyter`, `Tray`, `Kernels`, and `agy CLI`. Installation is complete only when all five segments report `PASS` (`Result: PASS`).

On Muse's side, `jupyter/kernel.py` requires `websocket-client`: run `pip install websocket-client` inside Muse's own runtime environment (not on the Windows PC), otherwise `JupyterKernel()` raises `ModuleNotFoundError`.

What success looks like: all Step 10 `check-all` checks pass, the round MuseBridge Tray icon appears in the bottom-right system tray and turns **green** (`Jupyter running, Tailscale connected`), and double-clicking it opens JupyterLab. A yellow icon means it is starting or still waiting for Tailscale. The Tray right-click menu provides `Restart Jupyter`, `Open JupyterLab`, `Restart Tailscale service`, `Open admin console`, and `Exit (stop Jupyter & Tailscale)` (which asks for confirmation because `tailscale down` leaves the whole tailnet and disconnects any other Tailscale work on the PC too, then writes `user_stopped.flag` to pause all auto-recovery until manual Tray restart or reboot). See [docs/tray.md](tray.md) and "Daily use" in [MuseBridge/MuseBridge-Tutorial.html](../MuseBridge/MuseBridge-Tutorial.html).

#### Scheduled tasks and firewall

Create these following Steps 6 and 7 of [docs/install-steps.md](install-steps.md):

- `MuseBridge-Login`: Starts Tray (`<MuseForWindows>\MuseBridge\Tray\MuseBridgeTray.exe`) 30 seconds after user sign-in (`Interactive`, `Highest`).
- `MuseBridge-Boot`: Starts Jupyter headless before sign-in via `S4U` (`Highest`).
- `MuseBridge-Watchdog`: Runs `--watchdog` every minute via `S4U` (`Highest`).
- All three scheduled tasks use `-Settings`: allowed to start on battery (`AllowStartIfOnBatteries`), do not stop when switching to battery (`DontStopIfGoingOnBatteries`), and have no 72-hour limit (`ExecutionTimeLimit ([TimeSpan]::Zero)`).
- Three firewall rules govern port `8888`: `MuseBridge-Allow-Tailnet` allows the Tailnet range (`100.64.0.0/10`) and localhost (`127.0.0.1`); `MuseBridge-Block-LAN` blocks private LAN subnets; `MuseBridge-Block-Public` blocks the Public network profile.

#### Upgrading from an older version

- Delete any legacy Startup folder shortcut (`MuseBridge.lnk`) first: the old console-window batch autostart is retired and replaced by Tray headless autostart.
- If migrating from a previous install that used separate `C:\MuseBridge` or `C:\jupyter-env` folders at the `C:\` root, follow the Uninstall instructions in [docs/install-steps.md](install-steps.md) once the new single-folder `<MuseForWindows>` install is verified, and keep the Desktop bat file only as a manual fallback. Recreate the Step 6 scheduled tasks pointing to `<MuseForWindows>\MuseBridge\Tray\MuseBridgeTray.exe`.

### Password handoff

Never paste the Jupyter password into chat. Use only text-file handoff and follow these numbered steps (matching Step 9(c) of [docs/install-steps.md](install-steps.md)):

1. The user sets the password themselves. During Step 4 of [docs/install-steps.md](install-steps.md), the user types it directly (no characters echoed, entered twice). The password stays only on their own PC, is never printed, and is not written to any file by that command.
2. The user creates a separate password file. On their own PC, they create a plain text file named `jupyter-password.txt` containing only the password on a single line, nothing else. The user creates this file themselves; Muse does not create it for them.
3. Upload as an attachment. Using Muse's file upload feature, the user attaches `jupyter-password.txt` to their own Muse. Do not type or paste the password into the chat box, and do not send a screenshot.
4. Muse receives and saves it. Muse stores the file in its own workspace (for example, as `jupyter-password.txt` alongside `jupyter/config.json`) and puts its full path into `password_file` in `jupyter/config.json`. `config.json` contains only the file path, never the password itself.
5. How Muse uses it afterward. On every login, Muse reads the file pointed to by `password_file`; `jupyter/driver.py` re-reads the file on each login and never caches the password elsewhere. Never paste the password back into chat, and never write it into the repo, logs, or any file to be committed.
6. Forgot or changing the password. Re-run Step 4 of [docs/install-steps.md](install-steps.md) to set a new password (no other steps need to be repeated). Then repeat steps 2 through 4 of this section to create the new file, upload it, and update the path in `config.json` (if the filename and path did not change, the path can stay as-is).
7. Removing the password file. Delete `jupyter-password.txt` from Muse's workspace and clear or update `password_file` in `jupyter/config.json`. At the same time, reset the Jupyter password on the PC (item 6 above). Deleting only the file without changing the password leaves the old password still valid for login.

### Final setup step: Ask about optional follow-ups (call-init and fix-bridge)

Once installation and Step 10 (`scripts/check-all.ps1`) acceptance have passed (`Result: PASS`), **stop and ask the user whether they would like to run either or both of the optional follow-up skills below—never run them automatically:**

- **`call-init`** ([skills/call-init/SKILL.md](../skills/call-init/SKILL.md)): Initializes and verifies all three dispatch channels (`agy`, web Gemini, AI Studio Playground) upfront—checking `agy --version` / `agy models` (without consuming task quota), signing in to web Gemini and AI Studio in the cloud browser using password-card credentials (+ user 2FA / consent clicks), verifying AI Studio free quota (`No API key selected`) and Playground System instructions (writing the chat-only default only if empty; asking before overwriting custom text), and running minimal foreground test messages so later dispatches do not stall mid-run.
- **`fix-bridge`** ([skills/fix-bridge/SKILL.md](../skills/fix-bridge/SKILL.md)): Runs a full end-to-end bridge health check (`scripts/check-all.ps1` / `scripts/check-all.py`, remote `jupyter/driver.py` login verification from Muse's side, Tray/watchdog status, kernel count, and verifying 180-day Tailscale key expiry is disabled on both Windows PC and Muse VM) and repairs any broken stage if found.

Ask the user clearly which option they prefer—**run `call-init` only**, **run `fix-bridge` only**, **run both**, or **skip both for now**—and wait for their reply before proceeding.

---

## Part 2: Daily local operations (after installation)

Follow this section **after installation is complete** whenever Muse needs to work directly on the user's Windows PC (such as "run this on my PC", "check the files on my PC", running local commands/scripts, managing WMI long tasks, or cleaning up kernels). **Local work defaults to running directly via local Jupyter following these rules; only hard coding tasks that Muse cannot handle directly escalate to `call-agy`.**

### Inputs for daily local work

- Commands, scripts, or file paths to read/write on the local Windows PC.
- Connection config file (`jupyter/config.json`, containing `<tailscale-ip>` and port) and local password file path (no plaintext password).
- Muse's own runtime environment must have `websocket-client` installed (`pip install websocket-client`); otherwise `JupyterKernel()` in `jupyter/kernel.py` raises `ModuleNotFoundError` (see [docs/jupyter.md](jupyter.md)).

### Headless-only execution rule (no visible PowerShell windows)

**All** local work that Muse runs on the user's Windows PC—short kernel commands, file/system checks, diagnostics, repairs, WMI long tasks, and `agy -p` dispatches—must run strictly **headless / hidden**. Repeatedly flashing PowerShell or console windows disrupts the user's desktop experience (and manually closing a visible window aborts the running command).

- **Inside Jupyter kernels (short tasks, checks, repairs):**
  - Prefer pure Python stdlib (`os`, `pathlib`, `shutil`, `json`, etc.) whenever possible so no console child process is created.
  - Whenever spawning any external process (`powershell.exe`, `cmd.exe`, `git`, `agy`, `tailscale`, `taskkill`, `schtasks`, `sc`, etc.) via Python `subprocess`, **always** pass `creationflags=subprocess.CREATE_NO_WINDOW` (and `-NoProfile -WindowStyle Hidden` when calling `powershell.exe`):
    ```python
    import subprocess
    subprocess.run(
        ["powershell.exe", "-NoProfile", "-WindowStyle", "Hidden", "-Command", "..."],
        creationflags=subprocess.CREATE_NO_WINDOW,
        capture_output=True,
        text=True,
    )
    ```
  - Never call `os.system()` or `Start-Process` without `-WindowStyle Hidden`.
- **Detached WMI launches (`Win32_Process Create`):**
  - Always pass **both** `Win32_ProcessStartup` (`ShowWindow = [uint16]0`) **and** `-WindowStyle Hidden` on `powershell.exe`. Passing `-WindowStyle Hidden` alone still flashes a brief PowerShell window at startup, whereas `ShowWindow = 0` keeps the process hidden from frame 0.
- *(Only manual setup steps or interactive CLI sign-in commands run directly by the user appear in the user's own terminal.)*

### Connection and RootDir

- JupyterLab on the PC connects over Tailscale at `<tailscale-ip>:8888` (`8889` is only a manual backup port, not an automatic fallback).
- **JupyterLab root directory (`RootDir`):** By default `RootDir` is `C:\`, OR the user may restrict `RootDir` in `<MuseForWindows>\MuseBridge\Tray\MuseBridgeTray.settings.json` to their Windows user directory (for example, `"RootDir": "C:\\Users\\<your-username>"`) or a specific folder (for example, `"RootDir": "C:\\Users\\<your-username>\\MuseForWindows"`). Always inform the user of the trade-off: **narrowing `RootDir` shortens Muse's reach** — through JupyterLab's file tree / Contents API, Muse can only browse and manage files inside that configured directory and cannot reach paths outside it (though elevated code executed in a kernel still runs with Windows process privileges).
- Log in using `jupyter/driver.py`; read the password from the local file each time without saving a copy elsewhere.
- Directly running `curl` or `ping` against the tailnet IP always fails—that is a false signal and proves nothing; **the only valid connectivity test is logging in with `jupyter/driver.py`**, and a successful login proves it is connected. Clarification on what "the runtime environment's proxy" means: `jupyter/driver.py` reads the runtime's `HTTPS_PROXY` environment variable; only when the proxy hostname is the known runtime egress proxy (`hatch-egress-proxy`) does it rewrite the port to `3130`, while any other custom proxy is used as-is; when `HTTPS_PROXY` is unset, connections go directly without a proxy. The proxy is purely an internal connection mechanism in the driver, not a separate kind of test.

### Running tasks and periodic progress monitoring

- **Short tasks / quick tests** (finish quickly, do not need to outlive the kernel): run directly inside the kernel as a **foreground priority task** without creating a recurring timer.
- **Long tasks** (take a long time or need to keep running in the background): launch via WMI `Win32_Process Create` using the repo's built-in `jupyter/wmi-run.ps1` (pass both `Win32_ProcessStartup` with `ShowWindow = [uint16]0` and `-WindowStyle Hidden` on PowerShell so no window flashes, and pass `-Command`, `-LogFile`, `-StatusFile`, and `-Wait` with the script itself launched detached via WMI; default `-TimeoutMinutes 120`, writes UTF-8 without BOM to `wmi-task-status.json`). Without `-Wait`, `wmi-task-status.json` stays on `running` forever without `finished_at_utc` or `exit_code`.
  ```powershell
  $si = New-CimInstance -ClassName Win32_ProcessStartup -Property @{ ShowWindow = [uint16]0 } -ClientOnly
  $res = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{ CommandLine = 'powershell.exe -NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File "<MuseForWindows>\jupyter\wmi-run.ps1" -Command "python <work-path>\job.py" -LogFile "<work-path>\job.log" -StatusFile "<work-path>\wmi-task-status.json" -Wait'; ProcessStartupInformation = $si }
  # Confirm $res.ReturnValue -eq 0; monitor <work-path>\wmi-task-status.json (PID + started_at_utc + exit_code)
  ```
- **Periodic progress monitoring rule:** For any WMI long task, set up **Muse's built-in recurring timer / scheduled loop (default: every 5 minutes)** to read the status file / log tail, verify PID liveness, and send detailed progress reports to the user. **Clear / cancel Muse's built-in timer immediately when the task finishes, fails, or is killed.**
- **PID-recycling check:** Windows reuses PIDs, so before assuming a status file's PID is still running, verify both that the PID exists AND that the process start time matches `started_at_utc` (within clock/scheduling lag; `wmi-run.ps1` enforces this automatically when waiting).

### Kernel cleanup discipline (most important)

- Every `JupyterKernel()` call in `jupyter/kernel.py` creates a new kernel—use `with JupyterKernel() as k:` or call `k.close()` when finished, otherwise unclosed or orphaned kernels accumulate on the server until kernel creation starts returning HTTP 500.
- **Threshold:** `scripts/check-all` warns/fails above **10 kernels** by default.
- **Hard constraint:** Deleting a kernel kills its **entire detached process tree**. Any long-running task started from inside a kernel dies with the kernel. Always launch long tasks via `jupyter/wmi-run.ps1`, never inside a kernel, and confirm no unmigrated long task is still running in a kernel before cleaning up.
- **Cleanup procedure using `jupyter/cleanup-kernels.py`:**
  1. **Always preview first (dry-run):** `python jupyter/cleanup-kernels.py --dry-run` (replace `python` with `py` on Windows if `python` is not on PATH; pass `--config <path>` if `config.json` is not next to `driver.py`).
  2. **Execute cleanup with mandatory confirmation flag:** `python jupyter/cleanup-kernels.py --i-confirm-long-tasks-are-wmi` (the script refuses to delete anything with exit code 2 unless `--i-confirm-long-tasks-are-wmi` is passed).
  3. **Retention behavior:** Keeps all `busy` kernels plus `--keep` most recently active `idle` kernels (default `--keep 3`), deleting older `idle` kernels oldest-first. The script exits non-zero if any DELETE call fails so a partial failure is never mistaken for a clean sweep.
- Check the kernel count after finishing a task and remind the user / clean up if it is growing high.

### Reading and writing local files

- You can read and write files on the PC (within `RootDir` when using the Jupyter Contents API), read status files, and pull back logs and results.
- Read secrets (password files, tokens) only for logging in; never copy them, paste them into chat, or write them into the repo.

### Destructive operations and watchdog pause path

- Operations that cut off the remote channel—such as killing Jupyter, stopping Tray, or stopping the watchdog—**must not be driven from a kernel**: once the channel drops, there is no way to recover remotely.
- Run this kind of test on the PC using a standalone script launched via WMI that includes its own `try`/`finally` cleanup (to restore Tray, restore files, and re-enable the watchdog) and writes an acceptance check file, which Muse reads afterward (if remote connectivity does not recover, run `fix-bridge` or ask the user to verify locally).
- When pausing the watchdog, write `<MuseForWindows>\MuseBridge\Tray\watchdog_pause_until.txt` (default `C:\MuseForWindows\MuseBridge\Tray\watchdog_pause_until.txt`, or `%USERPROFILE%\MuseForWindows\MuseBridge\Tray\watchdog_pause_until.txt`; ISO-8601 UTC timestamp, auto-expires after at most 15 minutes); never write it in the repo root or legacy `C:\MuseBridge\`, and do not use `Disable-ScheduledTask`.

### Tunnel drop recovery

If the Tailscale tunnel drops while a task is running on the PC (PC went to sleep, network dropped, or Tailscale disconnected on its own), do not rush to re-run the task—follow this order:

1. **Wait briefly**: Wait for Tailscale to return to Connected first (after a laptop wakes up or network returns, Tailscale usually reconnects on its own).
2. **Re-check**: Log in with `jupyter/driver.py` to confirm the channel has returned.
3. **Read the status file before deciding whether to re-run**: If a long task was running, read `wmi-task-status.json` (and verify the PID + `started_at_utc` match, not a recycled PID) to see whether the task is still running, has already finished, or actually vanished.
4. **Re-dispatch only if the task actually vanished**: If the status file shows the task is still running or already completed, do not re-dispatch (re-dispatching would run it twice); only re-dispatch if the status file cannot be read or clearly shows the task is gone.

### Hung WMI task kill path

If a WMI long task exceeds its expected duration / hangs:

1. Kill the entire process tree with `taskkill /PID <PID> /T /F` (never use `Stop-Process -Id <PID>` alone, which leaves child processes alive).
2. Verify both the parent PID and its child processes are gone.
3. Clear Muse's built-in recurring timer (if active) and report the failure with elapsed time and log tail.

---

## Self-check / acceptance

- **Setup (Part 1):** Confirmed user is at the Windows PC, kept all files inside one top-level `MuseForWindows` folder (`C:\MuseForWindows` or `%USERPROFILE%\MuseForWindows`), guided Steps 1–10 via [docs/install-steps.md](install-steps.md), completed text-file password handoff without pasting secrets in chat, disabled Tailscale 180-day key expiry on both devices, verified `scripts/check-all.ps1` printed `Result: PASS`, and **asked the user whether to run `call-init` and/or `fix-bridge` without running them automatically**.
- **Daily local operations (Part 2):** All local commands and WMI launches ran strictly headless (`CREATE_NO_WINDOW` / `ShowWindow = 0` + `-WindowStyle Hidden`) without popping up PowerShell/console windows; task result reported and kernel count checked (previewed with `--dry-run` and cleaned with `--i-confirm-long-tasks-are-wmi` if needed); long WMI tasks have a status file (`wmi-task-status.json` with PID / start / end / `exit_code`), used Muse's 5-minute built-in check loop with detailed progress reports, and cleared the timer on completion/kill; short tasks ran in foreground without a timer; if `RootDir` was narrowed, informed the user that Muse's reach is shortened to that directory; watchdog pause files written only inside `<MuseForWindows>\MuseBridge\Tray\`.
