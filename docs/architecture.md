# Architecture (architecture)

This document gives the big picture of MuseForWindows: four quota pools, a single channel (local Jupyter), Tray, and the watchdog.

## Prerequisites / inputs

- You have read [README.md](../README.md) and [muse-guide.md](muse-guide.md) and understand that this project uses only the local Jupyter path.
- You know about the four quota pools: Muse (Muse subscription), the agy Pro pool, web Gemini quota, and AI Studio Playground subscription quota.
- You know your placeholder values: `<tailscale-ip>`, `<github-username>`, `<workspace-path>`, which go into local config files and never into the repo.

## Steps / rules / output

### Overall architecture

```
Muse (cloud: task breakdown + verification + reporting)
  │
  ├── Tailscale encrypted tunnel ──► Windows PC
  │                                    ├─ MuseBridgeTray (Tray: watchdog, heartbeat, icon, log rotation)
  │                                    ├─ JupyterLab (local runtime, port 8888; 8889 is not automatic failover, only a fallback port when manually changing Tray Port settings; update firewall rules to match)
  │                                    ├─ Tailscale (used only to connect to Jupyter on the local PC)
  │                                    └─ agy -p (dispatched via local WMI; only for hard coding; consumes the agy Pro pool)
  │
  ├── Cloud browser ───────────────► web Gemini (simple tasks / vision; consumes the web quota)
  │
  └── Cloud browser ───────────────► AI Studio Playground (pure conversation; consumes the AI Studio subscription quota)
```

### Four quota pools

Each of the four quota pools is consumed independently and never mixed:

- **Muse pool**: Muse handles task breakdown, verification, reporting, and local work (executed directly via local Jupyter) without consuming the other three pools.
- **agy Pro pool**: Only for hard coding (large refactors, complex logic, batch tasks) that Muse cannot do directly itself.
- **Web Gemini pool**: Only for simple tasks that do not depend on local files, and vision tasks.
- **AI Studio Playground pool**: Only for pure conversation tasks (no app writing, no dependency on local files), using subscription quota (No API key selected) without binding a paid key.

For which tasks go to which pool and what to check before dispatching, see [quota-routing.md](quota-routing.md).

### One channel: local Jupyter

- JupyterLab on the PC is the sole local execution channel. **All automated local work Muse executes on the PC runs strictly headless/hidden** (`creationflags=subprocess.CREATE_NO_WINDOW` for kernel subprocesses; `Win32_ProcessStartup` `ShowWindow = 0` + `-WindowStyle Hidden` for detached WMI tasks and `agy -p`) so PowerShell/console windows never pop up on the user's desktop. By default its root directory (`RootDir`) is `C:\`, or the user can restrict `"RootDir"` in `<MuseForWindows>\MuseBridge\Tray\MuseBridgeTray.settings.json` to their Windows user directory (e.g., `"C:\\Users\\<your-username>"`) or another folder—inform the user that narrowing `RootDir` shortens Muse's reach to that directory when browsing/managing files via Jupyter's Contents API.
- By default, Muse performs local work directly via Jupyter; agy is only an escalation channel for hard coding, not the default.
- Connections go over Tailscale at `<tailscale-ip>:8888`. Port 8889 is not automatic failover: Tray binds to a single port (`--ServerApp.port_retries=0`) and the firewall opens only 8888; 8889 is only a fallback port when manually changing Tray's `Port` setting (if changed, update the firewall rules to match).
- The login flow lives in `jupyter/driver.py` (sanitized of secrets; reads local config files instead of hardcoding IPs or passwords).
- The Jupyter password is read from a local file each time and never saved elsewhere; password handoff uses a text file and is never pasted into chat.

### MuseBridge and Tray (two-in-one)

- **Single-folder local layout rule**: All local files stay inside **one** top-level `MuseForWindows` folder (default `C:\MuseForWindows`, or `%USERPROFILE%\MuseForWindows` for a single-user install): `MuseBridge\` holds source files, `MuseBridge\Tray\` holds Tray's compiled exe, settings, and logs, `jupyter-env\` holds the isolated Python venv and JupyterLab, and `jupyter\config.json` holds local connection settings. There are no separate `C:\MuseBridge` or `C:\jupyter-env` folders at `C:\` root.
- `MuseBridgeTray.exe` is the runtime executable: green/yellow/red/gray tray icon, waits for Tailscale, auto-restarts on crash (~7 seconds), watchdog checks every minute, restarts only after two consecutive unchanged heartbeats, and rotates logs over 1 MB.
- Install step by step following `docs/install-steps.md`: Step 1 installs Python, Step 2 installs Tailscale (including permanent key expiry), Step 3 creates the venv + installs JupyterLab, Step 4 sets the password, Step 5 compiles Tray and writes `MuseBridgeTray.settings.json` (hardcoding the current user profile directory, required), Step 6 creates three scheduled tasks (all with `-Settings`), Step 7 creates three firewall rules, Step 8 creates the desktop `.bat`, Step 9 fills in `config.json`, and Step 10 runs `check-all` for the acceptance check.
- The legacy MuseBridge Startup folder shortcut (auto-starting a black console `.bat` window) is deprecated in favor of Tray headless auto-start; the desktop `.bat` is kept only as a manual fallback.

### Installation: one path

There is only one installation method, regardless of user or edition: everyone installs on their own Windows PC as an administrator of that PC, following `docs/install-steps.md` step by step.

- Administrator kernel, venv at `<MuseForWindows>\jupyter-env` (default `C:\MuseForWindows\jupyter-env`, or `%USERPROFILE%\MuseForWindows\jupyter-env`).
- Three scheduled tasks: 30 seconds after login, pre-login headless via S4U, and per-minute watchdog (all with highest privileges and `-Settings`: can start on battery, do not stop when unplugged, no 72-hour limit).
- Three system firewall rules: `MuseBridge-Allow-Tailnet`, `MuseBridge-Block-LAN`, `MuseBridge-Block-Public`.

Installing on another PC works the exact same way: the same `docs/install-steps.md` and the same steps; each PC has its own independent password and Tailscale IP, never shared between PCs.

### Scheduled tasks

- `MuseBridge-Login`: Launches Tray 30 seconds after login.
- `MuseBridge-Boot`: Starts headless before login via S4U.
- `MuseBridge-Watchdog`: Runs the watchdog every minute.
- All three scheduled tasks include `-Settings` (`AllowStartIfOnBatteries`, `DontStopIfGoingOnBatteries`, `ExecutionTimeLimit ([TimeSpan]::Zero)`): can start on battery, keep running when unplugged, and have no 72-hour limit (the watchdog is created with `schtasks.exe` and then updated via `Set-ScheduledTask` with the same settings and `-Principal` switched to S4U so it also runs before login).

### Watchdog and state files

- The watchdog checks the heartbeat every minute and restarts only after two consecutive unchanged heartbeats.
- Maintenance pauses use `watchdog_pause_until.txt` (ISO-8601 UTC; automatically expires after a maximum of 15 minutes).
- Clicking `"Exit (stop Jupyter & Tailscale)"` in Tray opens a confirmation dialog warning that disconnecting Tailscale cuts off Muse as well as any other Tailscale work on this PC (`tailscale down` leaves the entire tailnet); once confirmed, it stops Jupyter, writes `user_stopped.flag`, and runs `tailscale down`. While `user_stopped.flag` exists, watchdog and all headless/UI auto-recovery paths (`tailscale up`, `sc start Tailscale`, Jupyter restarts) stay skipped until manual Tray start or reboot (`MuseBridge-Boot` and `MuseBridge-Login` clear the flag when they start).
- For detailed behavior, see [tray.md](tray.md).

## Self-check / acceptance

- Can diagram (or describe) the full chain: Muse → Tailscale → Tray → Jupyter, plus the three dispatch branches (agy, web Gemini, AI Studio Playground).
- Can state what each of the four quota pools consumes and the rule that they are never mixed.
- Can state the single installation path: administrator kernel, venv at `<MuseForWindows>\jupyter-env`, Tray in `<MuseForWindows>\MuseBridge\Tray`, three scheduled tasks, and three firewall rules.
- Acceptance path: cold boot (starts Jupyter headless while at the Windows login screen → after login, Tray takes over and turns green → manually click "Exit" → watchdog does not bring it back → automatically comes back after reboot).
