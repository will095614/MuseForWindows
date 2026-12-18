# Local Jupyter (jupyter)

This document explains how to use local Jupyter: driver/kernel, ports, kernel cleanup, and WMI long tasks.

## Prerequisites / inputs

- Python, Tailscale, and JupyterLab are installed on the Windows PC (installed following Steps 1-3 of `docs/install-steps.md`).
- The local config file (`jupyter/config.json`) has `<tailscale-ip>` and the password file path `password_file` filled in (only the path, never the password itself; the password is read from a local file each time and not saved elsewhere).
- On Muse's side, running `kernel.py` requires the `websocket-client` package: `pip install websocket-client` (installed in Muse's own runtime environment, not on the Windows PC; without it, `JupyterKernel()` raises `ModuleNotFoundError`).
- Single installation path: administrator kernel, venv at `<MuseForWindows>\jupyter-env` (default `C:\MuseForWindows\jupyter-env`, or `%USERPROFILE%\MuseForWindows\jupyter-env`).

## Steps / rules / output

### Connection

- JupyterLab address: `<tailscale-ip>:8888`. Port 8889 is not automatic failover: Tray binds to a single port (`--ServerApp.port_retries=0`) and the firewall opens only 8888; 8889 is only a fallback port when manually changing Tray's `Port` setting (`ports` in `config.json` only controls Muse's attempt order; if you change Tray's port, update the firewall rules to match).
- Connections go through `jupyter/driver.py` (sanitized of secrets; reads local config files instead of hardcoding IPs or passwords). The login flow (XSRF + cookie) is hardcoded in the script.
- JupyterLab's root directory (`RootDir`) is `C:\` by default, or the user can restrict it in `<MuseForWindows>\MuseBridge\Tray\MuseBridgeTray.settings.json` to their Windows user directory (e.g., `"RootDir": "C:\\Users\\<your-username>"`) or another folder—inform the user that narrowing `RootDir` shortens Muse's reach (Muse can only browse/manage files inside that directory via Jupyter's Contents API, though elevated kernel code still runs with Windows process privileges).
- When connection fails, isolate the issue using `fix-bridge`'s check order: Tailscale → Jupyter → Tray → kernel count.

### Kernel usage

- Each `JupyterKernel()` creates a new kernel. Call `close()` (or use `with JupyterKernel() as k:`) to delete it when done; any unclosed or interrupted kernels remain on the server until swept with `cleanup-kernels.py`.
- Run short tasks directly in a kernel; use WMI for long tasks (see the next section) so long tasks do not tie up kernels.
- **Headless-only execution inside kernels:** All local commands executed via Jupyter kernels must run headless without popping up PowerShell/console windows—prefer pure Python stdlib (`os`, `pathlib`, `shutil`, etc.), always pass `creationflags=subprocess.CREATE_NO_WINDOW` (plus `-NoProfile -WindowStyle Hidden` for PowerShell) on any `subprocess` call, and never use `os.system()`.

### Kernel cleanup

- Accumulating too many kernels causes HTTP 500 errors (`scripts/check-all` warns/fails above **10 kernels** by default); idle kernels must be cleaned up periodically.
- Cleanup tool: `jupyter/cleanup-kernels.py`.
  1. **Preview first:** `python jupyter/cleanup-kernels.py --dry-run` (use `py` on Windows if `python` is not on PATH; optional `--config <path>`).
  2. **Confirm and run:** `python jupyter/cleanup-kernels.py --i-confirm-long-tasks-are-wmi` (the script refuses with exit code 2 unless this flag is passed).
  3. **Retention rule:** Keeps all `busy` kernels plus `--keep` most recently active `idle` kernels (default `--keep 3`), deleting older `idle` kernels oldest-first, and exits non-zero if any DELETE fails.
- **Cleaning up a kernel kills its entire detached process tree**: long tasks launched from a kernel will be killed along with it. Therefore, always run long tasks via WMI, not via a kernel, and confirm no unmigrated long task is still running inside a kernel before running cleanup.

### WMI long tasks

- Launch long tasks using WMI `Win32_Process Create`, decoupled from kernels so kernel cleanup will not kill them.
- Tool: `jupyter/wmi-run.ps1`, which starts a long task and writes a status file (PID / start time; end time and `exit_code` are written only when `-Wait` is passed, and since `-Wait` blocks the caller, launch `wmi-run.ps1 -Wait` itself detached via WMI passing both `Win32_ProcessStartup` `ShowWindow = [uint16]0` and `-WindowStyle Hidden`—and `wmi-run.ps1` sets `ShowWindow = 0` for its child so zero PowerShell windows flash on the user's desktop; default `-TimeoutMinutes 120`, UTF-8 without BOM).
- Monitor long WMI tasks using Muse's built-in 5-minute recurring check loop (sending detailed progress reports and clearing the timer as soon as the task ends), verify PID + `started_at_utc` match to avoid PID-recycling bugs, and kill hung WMI trees with `taskkill /PID <PID> /T /F`.

### Passwords

- Jupyter password handoff uses a text file and is never pasted into chat; read from the local file each time and never saved elsewhere.
- Secrets such as passwords, IPs, and accounts must never enter the repo; use placeholders and local config files instead.

## Self-check / acceptance

- The driver can log in to `<tailscale-ip>:8888` (try 8889 only if Tray's `Port` setting was changed to 8889, and update firewall rules to match) and run commands after login.
- Kernel count stays within a reasonable range; after cleaning up idle kernels, the service remains healthy with no HTTP 500 errors.
- Long tasks run via WMI + status file and survive kernel cleanup (verification: kernel cleanup does not interrupt WMI long tasks).
- All local kernel commands and WMI launches ran strictly headless (`CREATE_NO_WINDOW` / `ShowWindow = 0` + `-WindowStyle Hidden`) with zero visible PowerShell or console windows popped up.
- Neither passwords nor IPs appear in any file in the repo.
