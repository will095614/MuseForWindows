# fix-bridge — Check, Fix, and Install Windows Bridge

## When to use

Use this when the user's Windows connection has a problem, such as "fix my Windows connection," "why is Tray yellow," or "cannot connect to Jupyter," or when checking/fixing Tailscale's 180-day key expiry. For first-time or new-PC setup ("set up on another PC / reinstall Tray"), follow `docs/setup-muse-local.md` (Part 1) + `docs/install-steps.md` (summarized below).

## Reporting to the user

Follow these instructions strictly, but do not recite them: in progress and final reports, say only what happened, what it means for the user, and anything needing their attention or decision, in plain language. Never say you acted "because/per/according to" a named rule, skill, or doc section, and do not explain which rule required a step. Unless the user asks for more detail, leave out programming jargon and internal evidence (hashes, filenames, PIDs, exit codes, segment/PASS counts, log tails) — still collect and verify that evidence internally before reporting. If something is blocked or needs consent, explain plainly what is blocked, the effect or risk, and what you need from them, without citing the rule behind it. Only if the user asks why/how or asks for more detail do you explain further (rule references only if they ask about the rules themselves). Plain does not mean terse: give the complete picture in plain words -- the result, what it means for the user, and the next step -- without programming jargon or citing rules. Explain the underlying reason only when the user follows up asking why; until then, state the outcome and what happens next, and expand on request.

Here that means: what works now, what is still broken and what that prevents, and anything the user must do at the PC.

## Inputs

- Symptom or description of the connectivity issue (for example, Tray icon color or unable to log in to Jupyter); if the remote channel is already down, the user will need to provide local status from the PC.
- If taking the installation branch: target PC environment status.

## Required procedure

### 1. Check (run `check-all` or isolate in order)

- **Standard diagnostic entry point:** When the PC or remote channel is accessible, start with the 5-segment health check script (`scripts/check-all.ps1` on the Windows PC, or `scripts/check-all.py` from remote/PC—use `python` or `py` on Windows), which checks `Tailscale`, `Jupyter`, `Tray`, `Kernels`, and `agy CLI` in order and pinpoints the break point. Whenever Muse invokes `check-all` or diagnostic commands remotely via local Jupyter, run them strictly headless (`creationflags=subprocess.CREATE_NO_WINDOW` and `-NoProfile -WindowStyle Hidden` for PowerShell) so zero PowerShell windows pop up on the user's screen.
- **Manual 4-stage connectivity isolation order (especially when remote access is already down):**
  1. Whether Tailscale is connected (do not curl/ping the tailnet IP directly, as that returns a false failure signal; test by logging in via `jupyter/driver.py` instead).
  2. Whether Jupyter login succeeds (`jupyter/driver.py`).
  3. Tray status (remotely check the Tray process, `<MuseForWindows>\MuseBridge\Tray\heartbeat-*.txt`, `<MuseForWindows>\MuseBridge\Tray\tray.log`, and `<MuseForWindows>\MuseBridge\Tray\failure_budget.json`, or ask the user to report whether the tray icon is green / yellow / red / gray).
  4. Kernel count (default warning/fail threshold >10).
- **Stage 5 — Hidden-window audit (zero PowerShell pop-ups; run when the PC/repo is reachable):** the headless rule is only real if it is checked, not just written. Run `python scripts/check-docs.py` and confirm the `Headless spawns` segment passes (it scans every shipped `.py`/`.ps1`/`.cs` spawn for `CREATE_NO_WINDOW` / `-WindowStyle Hidden` / `UseShellExecute = false` + `CreateNoWindow = true` / WMI `ShowWindow = 0`). Then check what actually ran on the PC: read the `Windows PowerShell` event log (Id 400, last 24 hours) headlessly and list every `HostApplication` that lacks `-WindowStyle Hidden` with its time and full command line. Classify each entry:
  - A launch without Hidden that **Muse caused** is a defect to fix at its source (add `creationflags=subprocess.CREATE_NO_WINDOW`, plus `-NoProfile -WindowStyle Hidden` for PowerShell, plus `Win32_ProcessStartup` `ShowWindow = [uint16]0` for WMI).
  - Child `powershell -NoProfile -Command ...` entries spawned inside the user's own visibly launched `RunLocalMuse.bat` window are expected (user-launched, not Muse-caused); report them as `RunLocalMuse.bat` entries rather than defects.
  - A launch from the user's IDE or another app (for example a `LanguageMode` probe) is reported to the user as not Muse's, not silently ignored. Never report the bridge healthy while a Muse-caused visible window is unexplained.
- If stage 1 or stage 2 is already unreachable (remote channel down), guide the user to act locally on the PC (checking the tray icon color, inspecting logs in `<MuseForWindows>\MuseBridge\Tray\`, restarting Tray, or manually running `RunLocalMuse.bat` in the MuseForWindows folder root (progress bar; close the window when it says Done)).
- **Check 180-day Tailscale key expiry:** Tailscale machine keys expire after 180 days by default and silently drop the tunnel. If a working tunnel suddenly drops months later (or during routine bridge checks), open `https://login.tailscale.com/admin/machines` in the cloud browser (using credentials saved in the chat password card + user 2FA if prompted) and verify that **both** devices (Windows PC + Muse VM) show `Key expiry disabled`.

### 2. Fix (only fix the broken stage)

- **Tailscale 180-day key expiry fix:** If either device in `https://login.tailscale.com/admin/machines` shows an expiry date or expired key instead of `Key expiry disabled`, click **Disable key expiry** on each missing device (both Windows PC and Muse VM), then verify Tailscale reconnects on the PC and re-test `jupyter/driver.py` login.
- **Tray restart & "Needs attention" red icon recovery:**
  - If the Tray icon is **red** with **"Needs attention"** (24-hour auto-restart failure budget exhausted after 10 failures recorded in `<MuseForWindows>\MuseBridge\Tray\failure_budget.json`), clearing the failure budget requires **manually restarting Jupyter** from the Tray right-click menu (**"Restart Jupyter"**)—auto-restarts alone will remain blocked until a manual restart clears it. Always inspect `<MuseForWindows>\MuseBridge\Tray\tray.log` and `jupyter.log` inside `<MuseForWindows>\MuseBridge\Tray\` first to see why it failed.
  - Operations that interrupt connectivity (such as killing/restarting Jupyter or Tray) **must never be driven directly from a kernel**; launch them headless via a WMI standalone script (`Win32_ProcessStartup` `ShowWindow = [uint16]0` + `-WindowStyle Hidden`) with `try`/`finally` cleanup, or guide the user to do it locally from the tray icon (see `docs/setup-muse-local.md`). All non-interactive remote fixes run inside a kernel must use `creationflags=subprocess.CREATE_NO_WINDOW`.
- **Scheduled task / watchdog fix:** Re-run the command group for that scheduled task in Step 6 of `docs/install-steps.md` with `-RunLevel` matching the recorded `Mode` (`Highest` in full mode, `Limited` in sandbox mode; each group re-sets `$MuseRoot`/`$TrayExe`), then verify settings with `Get-ScheduledTask` (`DisallowStartIfOnBatteries=False`, `StopIfGoingOnBatteries=False`, `ExecutionTimeLimit=PT0S`, `RunLevel` matching `Mode`, and `LogonType=S4U` for Boot and Watchdog). With `"HasBootTask": false`, a missing `MuseBridge-Boot` is expected, not a failure. If those settings drift, a laptop will not start on battery and the task gets killed after 72 hours.
- **`MuseBridgeTray.settings.json` missing or `UserProfile` wrong:** When Jupyter password login fails after pre-login boot, repair `<MuseForWindows>\MuseBridge\Tray\MuseBridgeTray.settings.json` by reading the existing file first and updating only the `UserProfile` key, preserving every other key (`Mode`, `SandboxDir`, `RootDir`, `HasBootTask`, `Port`, ...); never re-run Step 5's create-from-scratch line over an existing file, which would silently wipe those customizations, and do not hand-write the JSON. Do this while the user is interactively signed in (or confirm the real `C:\Users\<username>` path with them): in a pre-login S4U session `$env:USERPROFILE` may point at `systemprofile`, which is exactly the failure being repaired. Example (run headless if Muse runs it): `$p = '<MuseForWindows>\MuseBridge\Tray\MuseBridgeTray.settings.json'; $s = if (Test-Path $p) { (Get-Content $p -Raw -Encoding UTF8).TrimStart([char]0xFEFF) | ConvertFrom-Json } else { [pscustomobject]@{} }; $s | Add-Member -NotePropertyName UserProfile -NotePropertyValue $env:USERPROFILE -Force; $s | ConvertTo-Json | Set-Content $p -Encoding utf8`.
- **Clear `user_stopped.flag`:** Remove `<MuseForWindows>\MuseBridge\Tray\user_stopped.flag` (or start Tray via `MuseBridge-Login` / reboot, which clears it automatically).
- **Pause the watchdog:** Write `<MuseForWindows>\MuseBridge\Tray\watchdog_pause_until.txt` (ISO-8601 UTC, auto-expires after at most 15 minutes); **do not use `Disable-ScheduledTask`**, as that cuts off your own remote channel.
- **Kernel Python not in `<MuseForWindows>\jupyter-env` (mixed with Anaconda, etc.):** Follow the kernelspec fix in Step 3 of `docs/install-steps.md`—run `& "$MuseRoot\jupyter-env\Scripts\jupyter.exe" kernelspec list` to see where `python3` points; if it points outside, move `%APPDATA%\jupyter\kernels\python3` to `%APPDATA%\jupyter\python3-kernelspec.bak` (reversible; do not just rename inside `kernels`), then confirm `python3` points under `<MuseForWindows>\jupyter-env`. Already-running kernels are unaffected; newly created ones use the native environment.
- **Clean up leaked idle kernels (fallback; `JupyterKernel.close()` auto-deletes its own kernel, so accumulation means something leaked):** Preview with `python jupyter/cleanup-kernels.py --dry-run`, verify no long task is inside a kernel (all long tasks via `jupyter/wmi-run.ps1`), and run `python jupyter/cleanup-kernels.py --i-confirm-long-tasks-are-wmi` (see `docs/setup-muse-local.md`).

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

## More failure routes

- If the bridge is down and the user is not at the PC, stop and agree a time. Ask them, once back, for the tray icon colour (check the ^ overflow area first) and the tail of `tray.log`; do not loop questions they cannot answer remotely.
- Local check-all PASS but remote login fails: check Muse's own config/password copies and `websocket-client` before touching PC settings.
- On kernel `execute()` timeout, `jupyter/kernel.py` automatically sends `k.interrupt()` and waits briefly to confirm the kernel returns to `idle`; if `idle` cannot be confirmed, it reports clearly that the code may still be running and never claims it stopped—check `k.state()`, then restart or close only your own kernel before re-running.
- **Mode check (`full` vs `sandbox`):** `check-all` reports the recorded `Mode` and fails when scheduled-task run levels or actual running Tray/Jupyter process privilege levels do not match it (or `SandboxDir` is missing in sandbox mode, or install-folder ACLs grant unexpected write access). In sandbox mode, Tray/Headless fail closed if launched elevated (refusing to start Jupyter and surfacing an error), and Tray repairs needing admin (such as restarting the Tailscale service) are refused; report that instead of elevating around it. Switching modes is always a user decision (see [docs/setup-muse-local.md](../../docs/setup-muse-local.md)).
