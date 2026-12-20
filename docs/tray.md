# Tray behavior specification (tray)

This document specifies MuseBridgeTray behavior: icon states, scheduled tasks, watchdog, pause file, and exit semantics.

**Headless requirement:** every child process Tray spawns internally (`schtasks`, `tailscale`, `sc`, Jupyter, `taskkill`, etc.) must use `UseShellExecute = false` with `CreateNoWindow = true` so no console window ever flashes on the user's desktop. The only visible launches are the browser pages the user explicitly clicks in the Tray menu (Open JupyterLab / Open admin console).

## Prerequisites / inputs

- Tray (`MuseBridgeTray.exe`) has been compiled and installed to `<MuseForWindows>\MuseBridge\Tray\MuseBridgeTray.exe` (default `C:\MuseForWindows\MuseBridge\Tray\MuseBridgeTray.exe` or `%USERPROFILE%\MuseForWindows\MuseBridge\Tray\MuseBridgeTray.exe`) following Step 5 of `docs/install-steps.md`, and `<MuseForWindows>\MuseBridge\Tray\MuseBridgeTray.settings.json` has been written with `ConvertTo-Json` (recording the install-time `UserProfile`—required so Jupyter can find `.jupyter\jupyter_server_config.json` when launched pre-login via S4U—and `Mode`: `"full"` default or `"sandbox"`, plus optional `RootDir` in full mode / `SandboxDir` in sandbox mode).
- Scheduled tasks and firewall rules are created (see the "Scheduled tasks and firewall" section of [docs/setup-muse-local.md](setup-muse-local.md)).

## Steps / rules / output

### Icon states

The Tray icon indicates status by color:

| Color | Meaning |
|---|---|
| green | Running normally |
| yellow | "Starting", or Tailscale is not connected |
| red | Startup failed, port 8888 is in use, unable to obtain Tailscale address, 24-hour auto-restart failure limit reached, or sandbox mode launched elevated (Jupyter blocked) |
| gray | Stopped (Jupyter stopped; clicking `"Exit (stop Jupyter & Tailscale)"` confirms, disconnects Tailscale, hides the icon, and writes `user_stopped.flag`) |

### Context menu

Right-clicking the Tray icon displays this streamlined menu:

```text
Status: Jupyter running, Tailscale connected
─────────────────
Restart Jupyter
Open JupyterLab
─────────────────
Restart Tailscale service
Open admin console
─────────────────
Exit (stop Jupyter & Tailscale)
```

- **Status line (disabled):** Single line showing combined Jupyter and Tailscale status.
- **Restart Jupyter:** Clears `failure_budget.json`, kills the running Jupyter tree, and restarts Jupyter bound to the current Tailscale IP.
- **Open JupyterLab:** Opens `http://<tailscale-ip>:<Port>` in the default browser (also runs on Tray double-click).
- **Restart Tailscale service:** Runs `sc stop Tailscale` and `sc start Tailscale` (if Tray is not elevated, shows a prompt instead of attempting privileged service calls; in sandbox mode, Tray runs Limited and instructs the user to restart Tailscale from an administrator PowerShell rather than launching Tray elevated). Once Tailscale comes back online, Tray verifies whether Jupyter's bound IP still matches the current Tailscale IP and automatically restarts Jupyter to rebind if the IP changed or health checks fail.
- **Open admin console:** Opens `https://login.tailscale.com/admin/machines` in the default browser.
- **Exit (stop Jupyter & Tailscale):** Prompts for confirmation, then stops Jupyter, writes `user_stopped.flag`, and runs `tailscale down` (see **Exit semantics** below).

### Scheduled tasks

| Scheduled task | Trigger | Notes |
|---|---|---|
| `MuseBridge-Login` | 30 seconds after login | Launches Tray |
| `MuseBridge-Boot` | S4U, pre-login headless | Starts Jupyter at boot without waiting for login |
| `MuseBridge-Watchdog` | Every minute | Runs the watchdog (`--watchdog`), also runs pre-login via S4U; 1-minute repeating trigger with no repetition duration, `-Principal` S4U (`Highest` in full mode, `Limited` in sandbox mode), with `-Settings` |

All scheduled tasks that exist run with `-RunLevel` matching `Mode` (`Highest` in full mode, `Limited` in sandbox mode) and the same `-Settings` (`MuseBridge-Boot` may be absent only when `"HasBootTask": false` is set in `MuseBridgeTray.settings.json`) (`New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit ([TimeSpan]::Zero)`): they can start on battery, keep running when unplugged, and have no 72-hour execution limit. When inspected with `Get-ScheduledTask`, each must show `DisallowStartIfOnBatteries=False StopIfGoingOnBatteries=False ExecutionTimeLimit=PT0S` and the `RunLevel` matching `Mode`.

### Watchdog and automatic restart

- The watchdog checks the heartbeat once per minute.
- Only after two consecutive unchanged heartbeats does it kill a hung Tray and restart Tray via the scheduled task (if Jupyter itself becomes unresponsive or crashes, Tray's health check restarts Jupyter automatically).
- When Jupyter crashes, it restarts automatically in about 7 seconds.
- Log files rotate automatically when they exceed 1 MB.

### Maintenance pause

- To pause the watchdog during maintenance, use `watchdog_pause_until.txt` containing an ISO-8601 UTC timestamp; capped at 15 minutes and expires automatically.
- **Do not pause by disabling the scheduled task (Disable-ScheduledTask)**: that cuts off your remote channel and you will not be able to restore it remotely.

### "Needs attention" state (red icon)

A red icon indicates one clear thing to the user: **Tray thinks Jupyter has a problem that needs your attention**. Five conditions turn it red: repeated Jupyter startup failures, port 8888 occupied by another program, unable to obtain a Tailscale IPv4 address (Tray refuses to fall back to `0.0.0.0`), reaching the 24-hour automatic restart failure limit (cleared only by a manual restart), or `"Mode": "sandbox"` accidentally running with an elevated (administrator) token (Tray fails closed, refuses to start Jupyter, logs the error, and displays an error dialog; in `--headless` boot mode, Headless logs the error and exits non-zero without starting Jupyter). When you see a red icon, follow these steps in order (all available by right-clicking the tray icon):

1. Open `<MuseForWindows>\MuseBridge\Tray\tray.log` or `jupyter.log` to see what reason is recorded.
2. Right-click Tray → `"Restart Jupyter"` and wait for the icon to turn back to green.
3. If that still fails, reboot the PC; Tray will come back automatically after reboot, then check the icon color again.

Do not try to guess which internal file or field Tray uses to record state -- the icon color and the right-click menu are the entire interface.

### Exit semantics

- Clicking `"Exit (stop Jupyter & Tailscale)"` opens a **confirmation dialog** warning that stopping and disconnecting Tailscale (`tailscale down`) cuts off your Muse VM connection **and disconnects any other Tailscale work running on this PC** (Tailscale has no per-peer disconnect command; `down` leaves the entire tailnet). Nothing is stopped if you cancel.
- After confirmation: stops Jupyter, writes `<MuseForWindows>\MuseBridge\Tray\user_stopped.flag`, runs `tailscale down`, hides the tray icon, and exits Tray.
- While `user_stopped.flag` exists, **both** the watchdog and every auto-recovery path (`EnsureTailscale` calling `tailscale up` / `sc start Tailscale`, plus Jupyter auto-restart in both headless and UI modes) remain skipped.
- Auto-recovery stays paused until the user manually restarts Tray (or the boot/login scheduled tasks `MuseBridge-Boot` / `MuseBridge-Login` run on reboot and clear `user_stopped.flag`).

### Verification procedure (full cold-boot path)

Cold boot → while at the Windows login screen, Jupyter starts headless before login → after login, Tray takes over and turns green → manually click `"Exit (stop Jupyter & Tailscale)"` and confirm → Jupyter stops, `tailscale down` runs, `user_stopped.flag` blocks watchdog and auto-recovery → automatically comes back after reboot.

## Self-check / acceptance

- Icon color matches actual state (green when normal; yellow when `"Starting"` or Tailscale is disconnected).
- Context menu matches the streamlined 4-group layout (`Restart Jupyter` / `Open JupyterLab`, `Restart Tailscale service` / `Open admin console`, and `Exit (stop Jupyter & Tailscale)`).
- `<MuseForWindows>\MuseBridge\Tray\MuseBridgeTray.settings.json` exists and `UserProfile` matches the user profile directory from installation time.
- All three scheduled tasks exist (or Login + Watchdog with `"HasBootTask": false`) with the right triggers, `-RunLevel` matching `Mode` (`Highest` in full mode, `Limited` in sandbox mode), and `-Settings` (`DisallowStartIfOnBatteries=False`, `StopIfGoingOnBatteries=False`, `ExecutionTimeLimit=PT0S`).
- The watchdog runs every minute; it restarts only after two consecutive unchanged heartbeats, not after a single one.
- Maintenance pauses use `watchdog_pause_until.txt`, which automatically expires after 15 minutes.
- After clicking `"Exit (stop Jupyter & Tailscale)"` and confirming, Jupyter stops, `tailscale down` runs, and watchdog + auto-recovery do not restart Jupyter or reconnect Tailscale until manual Tray start or reboot.
- Every step of the verification procedure above passes: full cold-boot path (including pre-login headless).

## More failure routes

- **Icon not visible:** Click the ^ overflow arrow near the clock first. Only if the icon is truly absent double-click `RunLocalMuse.bat` in the MuseForWindows folder root; double-clicking the exe when Tray already runs exits silently.
- **Red icon / port in use:** Read the log. If port 8888 is taken, identify the owner (`Get-NetTCPConnection -LocalPort 8888`) before restarting; restarting into the same conflict fails again. Do not kill an unknown process to free the port.
- **Task never ran:** Check `Get-ScheduledTaskInfo` LastRunTime/LastTaskResult. Test boot autostart with Restart, not shutdown plus power-on (Fast Startup).
