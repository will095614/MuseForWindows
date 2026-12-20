# Architecture (architecture)

This document gives the big picture of MuseForWindows: quota pools for enabled channels, a single channel (local Jupyter), Tray, and the watchdog.

## Prerequisites / inputs

- You have read [README.md](../README.md) and [muse-guide.md](muse-guide.md) and understand that this project uses only the local Jupyter path.
- You know which dispatch channels are enabled for this user (recorded by `call-init` in cloud-workspace `models.md`): Muse itself, plus any of agy, web Gemini, and AI Studio Playground the user's accounts provide.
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
  │                                    └─ agy -p (dispatched via local WMI when the user chooses; consumes the agy pool)
  │
  ├── Cloud browser ───────────────► web Gemini (user-chosen Q&A / vision; consumes the web quota)
  │
  └── Cloud browser ───────────────► AI Studio Playground (pure conversation; uses the AI Studio billing mode recorded by call-init)
```

### Quota pools (enabled channels only)

Each enabled channel's quota is consumed independently and never mixed. Channels the user does not have stay disabled and are never routed to:

- **Muse pool**: Muse handles task breakdown, verification, reporting, and local work (executed directly via local Jupyter) without consuming the other enabled pools.
- **agy pool**: For coding tasks the user chooses to dispatch to agy. Muse does not judge task difficulty, and there is no compute-escalation rule: whether a task goes to agy is the user's call, based on the output quality they want. Default local work runs directly via local Jupyter; dispatch to agy when the user asks for it.
- **Web Gemini pool**: For non-local Q&A and vision tasks that the user chooses to dispatch there. The user picks this channel deliberately and judges reply quality themselves; Muse must not second-guess whether a task is "too hard", refuse to dispatch, or push an upgrade (see [call-gemini-web.md](call-gemini-web.md) and [quota-routing.md](quota-routing.md)).
- **AI Studio Playground pool**: Only for pure conversation tasks (no app writing, no dependency on local files), using the billing mode recorded by `call-init` (subscription quota with no key selected, the user's own API key, or a paid project the user set up). Muse never creates new charges on its own.

For which tasks go to which pool and what to check before dispatching, see [quota-routing.md](quota-routing.md).

### One channel: local Jupyter

- JupyterLab on the PC is the sole local execution channel. **All automated local work Muse executes on the PC runs strictly headless/hidden** (`creationflags=subprocess.CREATE_NO_WINDOW` for kernel subprocesses; `Win32_ProcessStartup` `ShowWindow = 0` + `-WindowStyle Hidden` for detached WMI tasks and `agy -p`) so PowerShell/console windows never pop up on the user's desktop. In full mode, its root directory (`RootDir`) is `C:\` by default, or the user can narrow `"RootDir"` in `<MuseForWindows>\MuseBridge\Tray\MuseBridgeTray.settings.json` to their Windows user directory (e.g., `"C:\\Users\\<your-username>"`) or another folder; in sandbox mode (`"Mode": "sandbox"`), Tray locks the served root to `SandboxDir` (default `<MuseForWindows>\workspace`) regardless of `RootDir`. Always clarify the boundary: `RootDir`/`SandboxDir` only limits Jupyter's file browser and Contents API—it is not a filesystem jail for kernel code execution.
- By default, Muse performs local work directly via Jupyter. Muse does not judge task difficulty, and there is no compute-escalation rule: whether a task goes to agy is the user's call, based on the output quality they want. Default local work runs directly via local Jupyter; dispatch to agy when the user asks for it.
- Connections go over Tailscale at `<tailscale-ip>:8888`. Port 8889 is not automatic failover: Tray binds to a single port (`--ServerApp.port_retries=0`) and the firewall opens only 8888; 8889 is only a fallback port when manually changing Tray's `Port` setting (if changed, update the firewall rules to match).
- The login flow lives in `jupyter/driver.py` (sanitized of secrets; reads local config files instead of hardcoding IPs or passwords).
- The Jupyter password is read from a local file each time and never saved elsewhere; password handoff uses a text file and is never pasted into chat.

### MuseBridge and Tray (two-in-one)

- **Single-folder local layout rule**: All local files stay inside **one** top-level `MuseForWindows` folder (default `C:\MuseForWindows`, or `%USERPROFILE%\MuseForWindows` for a single-user install): `MuseBridge\` holds source files, `MuseBridge\Tray\` holds Tray's compiled exe, settings, and logs, `jupyter-env\` holds the isolated Python venv and JupyterLab, and `jupyter\config.json` holds local connection settings. There are no separate `C:\MuseBridge` or `C:\jupyter-env` folders at `C:\` root.
- `MuseBridgeTray.exe` is the runtime executable: green/yellow/red/gray tray icon, waits for Tailscale, auto-restarts on crash (~7 seconds), watchdog checks every minute, restarts only after two consecutive unchanged heartbeats, and rotates logs over 1 MB.
- Install step by step following `docs/install-steps.md`: Step 1 installs Python, Step 2 installs Tailscale (including disabling key expiry on both devices), Step 3 creates the venv + installs JupyterLab, Step 4 sets the password, Step 5 compiles Tray and writes `MuseBridgeTray.settings.json` (hardcoding the current user profile directory, required), Step 6 creates three scheduled tasks (all with `-Settings`; Boot may be skipped with `"HasBootTask": false`), Step 7 creates three firewall rules, Step 8 creates `RunLocalMuse.bat` in the MuseForWindows folder root, Step 9 fills in `config.json`, and Step 10 runs `check-all` for the acceptance check.
- The legacy MuseBridge Startup folder shortcut (auto-starting a black console `.bat` window) is deprecated in favor of Tray headless auto-start; `RunLocalMuse.bat` in the MuseForWindows folder root is the manual start entry (progress bar, then close the window; it does not run call-init).

### Installation: one setup path (full or sandbox mode)

Everyone follows the same 10-step setup in `docs/install-steps.md` on their own Windows PC (using an administrator PowerShell for Steps 6–7), with one upfront mode choice recorded as `"Mode"` in `MuseBridgeTray.settings.json`:

- **Full mode (original design, default):** elevated kernel and scheduled tasks (`-RunLevel Highest`), Jupyter root `C:\` (narrowable via `RootDir`), venv at `<MuseForWindows>\jupyter-env` (default `C:\MuseForWindows\jupyter-env`, or `%USERPROFILE%\MuseForWindows\jupyter-env`).
- **Sandbox mode (reduced-privilege subset):** non-elevated tasks and kernel (`-RunLevel Limited`), Jupyter served root locked to `<MuseForWindows>\workspace` (`SandboxDir`), and explicit user confirmation before deletes, system changes, or installs. Sandbox is **not** a filesystem jail: kernel code still runs as the signed-in user and can read and write that user's files; the hard OS boundary is the Limited (non-elevated) token.
- Three scheduled tasks: 30 seconds after login, pre-login headless via S4U, and per-minute watchdog (all with `-Settings`: can start on battery, do not stop when unplugged, no 72-hour limit, and `-RunLevel` matching `Mode`). Sole exception: `MuseBridge-Boot` may be skipped together with `"HasBootTask": false` in `MuseBridgeTray.settings.json` for manual sign-in after every reboot.
- Three system firewall rules: `MuseBridge-Allow-Tailnet`, `MuseBridge-Block-LAN`, `MuseBridge-Block-Public`.

Installing on another PC works the exact same way: the same `docs/install-steps.md` and the same steps; each PC has its own independent password and Tailscale IP, never shared between PCs.

### Scheduled tasks

- `MuseBridge-Login`: Launches Tray 30 seconds after login.
- `MuseBridge-Boot`: Starts headless before login via S4U (skippable only with `"HasBootTask": false`).
- `MuseBridge-Watchdog`: Runs the watchdog every minute.
- All scheduled tasks that exist include `-Settings` (`AllowStartIfOnBatteries`, `DontStopIfGoingOnBatteries`, `ExecutionTimeLimit ([TimeSpan]::Zero)`): can start on battery, keep running when unplugged, and have no 72-hour limit (the watchdog uses a 1-minute repeating trigger with no repetition duration and an S4U principal so it also runs before login).

### Watchdog and state files

- The watchdog checks the heartbeat every minute and restarts only after two consecutive unchanged heartbeats.
- Maintenance pauses use `watchdog_pause_until.txt` (ISO-8601 UTC; automatically expires after a maximum of 15 minutes).
- Clicking `"Exit (stop Jupyter & Tailscale)"` in Tray opens a confirmation dialog warning that disconnecting Tailscale cuts off Muse as well as any other Tailscale work on this PC (`tailscale down` leaves the entire tailnet); once confirmed, it stops Jupyter, writes `user_stopped.flag`, and runs `tailscale down`. While `user_stopped.flag` exists, watchdog and all headless/UI auto-recovery paths (`tailscale up`, `sc start Tailscale`, Jupyter restarts) stay skipped until manual Tray start or reboot (`MuseBridge-Boot` and `MuseBridge-Login` clear the flag when they start).
- For detailed behavior, see [tray.md](tray.md).

## Self-check / acceptance

- Can diagram (or describe) the full chain: Muse → Tailscale → Tray → Jupyter, plus the three dispatch branches (agy, web Gemini, AI Studio Playground).
- Can state what each enabled channel consumes and the rule that they are never mixed.
- Can state the installation setup and mode difference: full mode (elevated tasks/kernel, root `C:\`) vs sandbox mode (Limited tasks/kernel, root locked to `SandboxDir`, not a filesystem jail), venv at `<MuseForWindows>\jupyter-env`, Tray in `<MuseForWindows>\MuseBridge\Tray`, three scheduled tasks (Boot skippable with `"HasBootTask": false`), and three firewall rules.
- Acceptance path: cold boot (starts Jupyter headless while at the Windows login screen → after login, Tray takes over and turns green → manually click "Exit" → watchdog does not bring it back → automatically comes back after reboot).
