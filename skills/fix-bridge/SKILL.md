# fix-bridge — Check, Fix, and Install Windows Bridge

## When to use

Use this when the user's Windows connection has a problem, such as "fix my Windows connection," "why is Tray yellow," or "cannot connect to Jupyter," or when checking/fixing Tailscale's 180-day key expiry. For first-time or new-PC setup ("set up on another PC / reinstall Tray"), follow `docs/setup-muse-local.md` (Part 1) + `docs/install-steps.md` (summarized below).

## Inputs

- Symptom or description of the connectivity issue (for example, Tray icon color or unable to log in to Jupyter); if the remote channel is already down, the user will need to provide local status from the PC.
- If taking the installation branch: target PC environment status.

## Required procedure

### 1. Check (run `check-all` or isolate in order)

- **Standard diagnostic entry point:** When the PC or remote channel is accessible, start with the 5-segment health check script (`scripts/check-all.ps1` on the Windows PC, or `scripts/check-all.py` from remote/PC—use `python` or `py` on Windows), which checks `Tailscale`, `Jupyter`, `Tray`, `Kernels`, and `agy CLI` in order and pinpoints the break point. Whenever Muse invokes `check-all` or diagnostic commands remotely via local Jupyter, run them strictly headless (`creationflags=subprocess.CREATE_NO_WINDOW` and `-NoProfile -WindowStyle Hidden` for PowerShell) so zero PowerShell windows pop up on the user's screen.
- **Manual 4-stage isolation order (especially when remote access is already down):**
  1. Whether Tailscale is connected (do not curl/ping the tailnet IP directly, as that returns a false failure signal; test by logging in via `jupyter/driver.py` instead).
  2. Whether Jupyter login succeeds (`jupyter/driver.py`).
  3. Tray status (remotely check the Tray process, `<MuseForWindows>\MuseBridge\Tray\heartbeat-*.txt`, `<MuseForWindows>\MuseBridge\Tray\tray.log`, and `<MuseForWindows>\MuseBridge\Tray\failure_budget.json`, or ask the user to report whether the tray icon is green / yellow / red / gray).
  4. Kernel count (default warning/fail threshold >10).
- If stage 1 or stage 2 is already unreachable (remote channel down), guide the user to act locally on the PC (checking the tray icon color, inspecting logs in `<MuseForWindows>\MuseBridge\Tray\`, restarting Tray, or manually running Desktop `Start MuseBridge.bat`).
- **Check 180-day Tailscale key expiry:** Tailscale machine keys expire after 180 days by default and silently drop the tunnel. If a working tunnel suddenly drops months later (or during routine bridge checks), open `https://login.tailscale.com/admin/machines` in the cloud browser (using credentials saved in the chat password card + user 2FA if prompted) and verify that **both** devices (Windows PC + Muse VM) show `Key expiry disabled`.

### 2. Fix (only fix the broken stage)

- **Tailscale 180-day key expiry fix:** If either device in `https://login.tailscale.com/admin/machines` shows an expiry date or expired key instead of `Key expiry disabled`, click **Disable key expiry** on each missing device (both Windows PC and Muse VM), then verify Tailscale reconnects on the PC and re-test `jupyter/driver.py` login.
- **Tray restart & "Needs attention" red icon recovery:**
  - If the Tray icon is **red** with **"Needs attention"** (24-hour auto-restart failure budget exhausted after 10 failures recorded in `<MuseForWindows>\MuseBridge\Tray\failure_budget.json`), clearing the failure budget requires **manually restarting Jupyter** from the Tray right-click menu (**"Restart Jupyter"**)—auto-restarts alone will remain blocked until a manual restart clears it. Always inspect `<MuseForWindows>\MuseBridge\Tray\tray.log` and `jupyter.log` inside `<MuseForWindows>\MuseBridge\Tray\` first to see why it failed.
  - Operations that interrupt connectivity (such as killing/restarting Jupyter or Tray) **must never be driven directly from a kernel**; launch them headless via a WMI standalone script (`Win32_ProcessStartup` `ShowWindow = [uint16]0` + `-WindowStyle Hidden`) with `try`/`finally` cleanup, or guide the user to do it locally from the tray icon (see `docs/setup-muse-local.md`). All non-interactive remote fixes run inside a kernel must use `creationflags=subprocess.CREATE_NO_WINDOW`.
- **Scheduled task / watchdog fix:** Re-run the command group for that scheduled task in Step 6 of `docs/install-steps.md` (for the watchdog, re-run the `Set-ScheduledTask` line with `$TrayExe = "$MuseRoot\MuseBridge\Tray\MuseBridgeTray.exe"`), then verify settings with `Get-ScheduledTask` (`DisallowStartIfOnBatteries=False`, `StopIfGoingOnBatteries=False`, `ExecutionTimeLimit=PT0S`, and `LogonType=S4U` for Boot and Watchdog). If those settings drift, a laptop will not start on battery and the task gets killed after 72 hours.
- **`MuseBridgeTray.settings.json` missing or `UserProfile` wrong:** When Jupyter password login fails after pre-login boot, re-run the settings-file line from Step 5 of `docs/install-steps.md` to write `<MuseForWindows>\MuseBridge\Tray\MuseBridgeTray.settings.json` using the `$env:USERPROFILE` from installation; do not hand-write the JSON.
- **Clear `user_stopped.flag`:** Remove `<MuseForWindows>\MuseBridge\Tray\user_stopped.flag` (or start Tray via `MuseBridge-Login` / reboot, which clears it automatically).
- **Pause the watchdog:** Write `<MuseForWindows>\MuseBridge\Tray\watchdog_pause_until.txt` (ISO-8601 UTC, auto-expires after at most 15 minutes); **do not use `Disable-ScheduledTask`**, as that cuts off your own remote channel.
- **Kernel Python not in `<MuseForWindows>\jupyter-env` (mixed with Anaconda, etc.):** Follow the kernelspec fix in Step 3 of `docs/install-steps.md`—run `& "$MuseRoot\jupyter-env\Scripts\jupyter.exe" kernelspec list` to see where `python3` points; if it points outside, move `%APPDATA%\jupyter\kernels\python3` to `%APPDATA%\jupyter\python3-kernelspec.bak` (reversible; do not just rename inside `kernels`), then confirm `python3` points under `<MuseForWindows>\jupyter-env`. Already-running kernels are unaffected; newly created ones use the native environment.
- **Clean up idle kernels:** Preview with `python jupyter/cleanup-kernels.py --dry-run`, verify no long task is inside a kernel (all long tasks via `jupyter/wmi-run.ps1`), and run `python jupyter/cleanup-kernels.py --i-confirm-long-tasks-are-wmi` (see `docs/setup-muse-local.md`).

### 3. Re-verify

- After fixing, **run the check workflow (`scripts/check-all.ps1` / `scripts/check-all.py`) again**.
- Only report it as fixed once it passes; if it fails, report which stage is still broken instead of claiming it is fixed.

## Tray semantics (do not confuse these when fixing)

- Icon: green = normal (`Jupyter running, Tailscale connected`), yellow = `"Starting"` or Tailscale disconnected, red = startup failed / port 8888 occupied / unable to obtain Tailscale address / `"Needs attention"` (24-hour auto-restart failure limit reached in `failure_budget.json`), gray = Jupyter stopped.
- Tray `"Exit (stop Jupyter & Tailscale)"` shows a confirmation dialog warning that disconnecting Tailscale (`tailscale down`) cuts off Muse AND any other Tailscale work on this PC (no per-peer disconnect exists), then stops Jupyter, writes `<MuseForWindows>\MuseBridge\Tray\user_stopped.flag`, and runs `tailscale down`.
- When `<MuseForWindows>\MuseBridge\Tray\user_stopped.flag` exists, watchdog and all auto-recovery paths (`tailscale up`, `sc start Tailscale`, Jupyter restarts in both headless and UI modes) stay paused until the user starts Tray manually or reboots (both `MuseBridge-Boot` and `MuseBridge-Login` clear the flag when starting).
- The watchdog checks every minute and restarts Tray only after two consecutive unchanged heartbeats; if Jupyter crashes, it auto-restarts in about 7 seconds; logs rotate past 1 MB.

## Installation branch: first-time or new-PC setup

The authoritative installation workflow lives in `docs/setup-muse-local.md` (Part 1), paired with the per-step commands in `docs/install-steps.md` (Steps 1–10). Each PC uses its own independent password and Tailscale IP, never shared between PCs:

- Confirm first that the user is sitting at their Windows PC (stop if on a phone) and keep all files inside **one** top-level `MuseForWindows` folder (`C:\MuseForWindows` or `%USERPROFILE%\MuseForWindows`).
- Walk through Part 1 of `docs/setup-muse-local.md` (single-folder layout, Step 0, Steps 1–10 overview, upgrading from legacy layouts, and text-file password handoff) alongside the exact commands in `docs/install-steps.md`.
- When fixing a failing setup or reinstall step, re-run only the broken step and state clearly which step number it is—do not re-run everything from scratch.
- Once Step 10 (`scripts/check-all.ps1`) prints `Result: PASS`, follow the final setup step in `docs/setup-muse-local.md` to ask the user whether to run `call-init` and/or `fix-bridge` (do not run them automatically).

## Self-check / acceptance

- After a fix, `scripts/check-all.ps1` / `scripts/check-all.py` passes (or clearly reports which stage is still broken); whenever Tailscale / tunnel connectivity was checked, fixed, or installed, both Tailscale devices (Windows PC + Muse VM) are verified to show `Key expiry disabled`.
- After installation, Tray turns green, Jupyter login succeeds, `check-all` prints `Result: PASS`, and the reboot verification passes: cold boot starts headless before sign-in, Tray takes over and turns green after sign-in, clicking `"Exit (stop Jupyter & Tailscale)"` stops Jupyter + Tailscale and keeps watchdog/auto-recovery paused until manual start or reboot, and it returns automatically after a reboot.
