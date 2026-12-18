# Installation Steps

This project has no installer; everything is done manually by following the steps below. This document is the single entry point for setting up a Windows PC: follow it in order from start to finish. Setup is only complete once Step 10 passes the acceptance check.

## Most important rule: stop if any step fails

- **If a step fails, stop immediately and do not continue to later steps.** Later steps assume earlier steps succeeded; skipping a failed step only makes problems harder to diagnose.
- Each section covers four things: (a) commands to paste, (b) what success looks like, (c) common failures and fixes, and (d) which step to re-run after fixing.
- After fixing an issue, **re-run only the step that failed** (specified in that section's (d)); you do not need to start over from Step 1.
- There is only one setup path: everyone follows the exact same full set of steps on their Windows PC, with no tiers or alternative modes.

## Prerequisites / inputs

- A Windows PC where you are an administrator (you can right-click and choose "Run as administrator", and click "Yes" on UAC prompts).
- The project files placed inside **one** top-level `MuseForWindows` folder on the PC — default `C:\MuseForWindows`, or `%USERPROFILE%\MuseForWindows` (`$env:USERPROFILE\MuseForWindows`) for a single-user setup without touching the `C:\` root (containing `MuseBridge/`, `jupyter/`, and `scripts/`). All runtime files (`MuseBridge\Tray\`) and the Python virtual environment (`jupyter-env\`) will also be created inside this same folder; there are no separate `C:\MuseBridge` or `C:\jupyter-env` folders.
- A PowerShell window. **Steps 6 and 7 always require an administrator PowerShell** (press `Win + X` → "Windows PowerShell (Admin)" or "Terminal (Admin)"; if neither option appears, search for PowerShell in the Start menu → right-click → "Run as administrator"). Steps 3 and 5 write inside your `MuseForWindows` folder and only require administrator privileges if `MuseForWindows` is placed directly under `C:\` (using an administrator PowerShell for the entire setup is easiest).
- **Antigravity CLI (`agy`)**: Step 10's acceptance check tests for it, and you cannot pass without it, so install it before you begin (don't wait until Step 10 to find out it's missing). Paste the official install command in PowerShell (installs to `%LOCALAPPDATA%\agy\bin`):

  ```powershell
  irm https://antigravity.google/cli/install.ps1 | iex
  ```

  After installation, **close PowerShell and open a new window** (PATH changes only take effect in a new window), then verify:

  ```powershell
  agy --version
  ```

  If it prints a version number, it is installed. Next, run `agy` for the first time and follow the prompt to sign in once with your Google account in your browser (the login credentials are stored on your PC and used for all future task dispatches; if the login expires, task dispatch will fail — see [docs/call-agy.md](call-agy.md) for recovery). After signing in, run `agy models`; your credentials are valid only if the model list loads.
  - **If `agy` is not found after installing:** Close PowerShell and open a new window (PATH hasn't refreshed yet). If it is still not found, check whether `%LOCALAPPDATA%\agy\bin\agy.exe` exists; if it does, add that folder to your PATH and reopen PowerShell.
- Throughout this guide, `<MuseForWindows>` (set to `$MuseRoot = "C:\MuseForWindows"` by default, or `"$env:USERPROFILE\MuseForWindows"` for a single-user install), `<tailscale-ip>`, and `8888` are fixed conventions: keep `MuseBridge\Tray` and `jupyter-env` inside `<MuseForWindows>`, keep port `8888`, and replace `<tailscale-ip>` with your own Tailscale IP.

---

## Step 1: Check Python

### (a) Commands

Paste in PowerShell:

```powershell
py --version
python --version
py -c "import sys; print(sys.executable)"
```

The third line prints the actual Python executable path used by `py` (if `py` does not work, replace `py` with `python` in the third line).

### (b) What success looks like

At least one of them prints `Python 3.9` or newer, such as `Python 3.12.4`. As long as either `py` or `python` works, you are fine — use whichever one works in Step 3. Also, the path printed by the third command **must not contain `anaconda` or `miniconda`**: this setup uses native Jupyter and does not mix in other environments.

### (c) Common failures and fixes

- **Running `python --version` prints `Python was not found... Microsoft Store`, or opens the Microsoft Store window:** That is a built-in Windows app shortcut, not an actual Python installation. Close the Store and install real Python as follows:
  1. Open <https://www.python.org/downloads/> and download the latest Python installer.
  2. **During installation, make sure to check "Add python.exe to PATH"** (at the bottom of the installer window); otherwise Python will not be found later.
  3. After installation, **close PowerShell and open a new window** (PATH only takes effect in a new window), then re-run the three commands in this step.
- **Both commands report not found (`py` / `python` is not recognized as an internal or external command):** Same as above — install from python.org following the three steps above.
- **Version is Python 3.8 or older:** Too old to use. Install a newer version from python.org (you can install right over it), reopen PowerShell, and check again.
- **Path contains `anaconda` or `miniconda` (the PC only has Anaconda's Python):** Do not use it to create the virtual environment in Step 3. The virtual environment's base would be tied to Anaconda, so if Anaconda is later removed, Jupyter will break, and kernels can easily mix with the Anaconda environment. Install native Python from python.org as described above (check "Add python.exe to PATH"), reopen PowerShell, re-run the three commands in this step, and verify that the path no longer contains `anaconda` or `miniconda` before continuing. You do not need to uninstall Anaconda itself; leaving it installed will not interfere.

### (d) Re-running after a failure

After fixing, re-run **Step 1**. You must pass this before moving to Step 2.

---

## Step 2: Check Tailscale

### (a) Commands

First make sure you have a Tailscale account and are signed in and connected, then paste (the second line keeps Tailscale connected in the background; if it reports insufficient permissions, run it in an administrator PowerShell):

```powershell
tailscale ip -4
tailscale up --unattended=true
```

Once connected, **ask your Muse to set the Tailscale keys on both devices to never expire** (see the section on disabling key expiry for both devices in [docs/tailscale.md](tailscale.md)): just tell Muse, and Muse will open a browser to the Tailscale admin console and disable key expiry for both your Windows PC and the Muse VM.

### (b) What success looks like

- `tailscale ip -4` prints a `100.x.x.x` IP address, such as `100.64.1.23`. This is your Tailscale IP — **write it down**, as you will need it when filling out `config.json` in Step 9.
- `tailscale up --unattended=true` prints no error messages.
- Both devices (Windows PC + Muse VM) show `Key expiry disabled` in the Tailscale admin console.

### (c) Common failures and fixes

- **No Tailscale account yet:** Sign up for a free account before continuing: register at <https://login.tailscale.com/>, then download and install. Do not install first only to find you have no account to sign in with.
- **`tailscale` not found (Tailscale is not installed, or PATH hasn't refreshed after installing):** Download and install from <https://tailscale.com/download>. If you just installed it and the command is still not found, **close PowerShell and open a new window**, sign in to your Tailscale account, wait until it shows Connected, and re-run this step.
- **Installed, but shows Logged out:** No need to reinstall — just sign in. Run `tailscale login` or open the Tailscale app and sign in to your account, wait until it shows Connected, and re-run this step.
- **Signed in, but `tailscale ip -4` prints no IP (not connected yet):** Check your network connection, make sure the Tailscale service is running, wait until it shows Connected, and re-run this step.
- **`tailscale up --unattended=true` reports insufficient permissions or fails:** Re-run that line in an administrator PowerShell. If it still fails, it will not block the remaining steps; just remember to manually verify later that Tailscale stays connected.
- **Forgot to disable key expiry:** Tailscale device keys expire after 180 days by default, and on the day a key expires the tunnel silently disconnects. **Both devices (Windows PC + Muse VM) must be set to never expire** — see [docs/tailscale.md](tailscale.md) for instructions.

### (d) Re-running after a failure

After fixing, re-run **Step 2**. You must have a `100.x.x.x` IP before moving to Step 3.

---

## Step 3: Create the virtual environment and install JupyterLab

### (a) Commands

Paste in PowerShell (`py` is whichever command you verified works in Step 1; if `py` does not work, replace it with `python`). Keep `$MuseRoot` set to your single `MuseForWindows` folder:

```powershell
$MuseRoot = "C:\MuseForWindows"   # or "$env:USERPROFILE\MuseForWindows"
py -m venv "$MuseRoot\jupyter-env"
& "$MuseRoot\jupyter-env\Scripts\python.exe" -m pip install --quiet --upgrade pip
& "$MuseRoot\jupyter-env\Scripts\python.exe" -m pip install --quiet jupyterlab ipykernel
& "$MuseRoot\jupyter-env\Scripts\python.exe" -m ipykernel install --prefix "$MuseRoot\jupyter-env" --name python3
```

The first command sets the single root folder, the second creates the virtual environment inside it, the third upgrades pip, the fourth installs JupyterLab and ipykernel, and the fifth registers the virtual environment's Python as a kernel (registered inside the virtual environment rather than the user directory). The initial download and installation take a few minutes; having no output for a while is normal, so wait for it to finish.

The point of this step is native Jupyter: both the server and the kernel run from `<MuseForWindows>\jupyter-env`, without mixing in Jupyter from other environments (such as Anaconda).

### (b) What success looks like

All commands complete with no errors. Next, verify that the virtual environment is intact and the kernel is native by pasting:

```powershell
& "$MuseRoot\jupyter-env\Scripts\python.exe" --version
& "$MuseRoot\jupyter-env\Scripts\jupyter.exe" --version
& "$MuseRoot\jupyter-env\Scripts\jupyter.exe" kernelspec list
```

The first two commands must both print version numbers, such as `Python 3.12.4` and `jupyter core : 5.x`. **Both must respond for the install to count as complete** — simply having the folder exist is not enough. The third command lists where kernels are registered; the path on the `python3` line **must be under `<MuseForWindows>\jupyter-env`** (for example, `C:\MuseForWindows\jupyter-env\share\jupyter\kernels\python3`). If it points outside (such as `C:\Users\<your-username>\AppData\Roaming\jupyter\kernels\python3` or an Anaconda path), the kernel will use a different environment — follow the fix in (c) below.

### (c) Common failures and fixes

- **`py -m venv` errors (for example, permission denied):** If `$MuseRoot` is under `C:\`, re-run this step in an administrator PowerShell (or place `MuseForWindows` under `$env:USERPROFILE\MuseForWindows`).
- **pip install fails (network error, timeout):** Check your network connection and re-run the `pip` / `ipykernel` lines; you do not need to recreate the virtual environment.
- **`<MuseForWindows>\jupyter-env` already exists, but `Scripts\python.exe` or `Scripts\jupyter.exe` is missing, or `--version` fails:** This is an incomplete, half-built virtual environment — **do not assume it works just because the folder exists**. Delete the whole `jupyter-env` folder and rebuild it (set `$MuseRoot` first if you opened a new PowerShell window):

  ```powershell
  $MuseRoot = "C:\MuseForWindows"   # or "$env:USERPROFILE\MuseForWindows"
  Remove-Item "$MuseRoot\jupyter-env" -Recurse -Force
  py -m venv "$MuseRoot\jupyter-env"
  & "$MuseRoot\jupyter-env\Scripts\python.exe" -m pip install --quiet --upgrade pip
  & "$MuseRoot\jupyter-env\Scripts\python.exe" -m pip install --quiet jupyterlab ipykernel
  & "$MuseRoot\jupyter-env\Scripts\python.exe" -m ipykernel install --prefix "$MuseRoot\jupyter-env" --name python3
  ```

  After deleting and rebuilding, re-run the three verification commands in (b) of this section.
- **`kernelspec list` shows `python3` pointing outside `<MuseForWindows>\jupyter-env`:** Usually an older environment like Anaconda previously registered a kernel of the same name in the user directory (`%APPDATA%\jupyter\kernels\python3`), shadowing this one. Fix it by moving that registration folder out of the `kernels` folder to disable it (moving is reversible and deletes no files; do not merely rename it inside `kernels`, because a renamed folder will still be registered as another kernel; Anaconda's own Jupyter uses its built-in kernels and is unaffected), then check again:

  ```powershell
  Move-Item "$env:APPDATA\jupyter\kernels\python3" "$env:APPDATA\jupyter\python3-kernelspec.bak"
  & "$MuseRoot\jupyter-env\Scripts\jupyter.exe" kernelspec list
  ```

  After moving it, `python3` should point under `<MuseForWindows>\jupyter-env`. If it points somewhere else (not the user directory above), do not blindly change it — show the `kernelspec list` output to Muse first so you can confirm which environment registered it before taking action. Already-running kernels are unaffected; newly created kernels will use the native environment.
- **Virtual environment already exists and both `--version` commands work:** Skip creating it, run the `jupyterlab ipykernel` and `ipykernel install` lines (confirming JupyterLab and ipykernel are installed and the kernel is registered inside the virtual environment), then run the three verification commands in (b) of this section.

### (d) Re-running after a failure

After fixing, re-run **Step 3** (including deleting and rebuilding if incomplete). Both `--version` commands must work and `python3` in `kernelspec list` must be under `<MuseForWindows>\jupyter-env` before moving to Step 4.

---

## Step 4: Set the Jupyter login password

### (a) Commands

Paste in PowerShell (set `$MuseRoot` first if you opened a new window):

```powershell
$MuseRoot = "C:\MuseForWindows"   # or "$env:USERPROFILE\MuseForWindows"
& "$MuseRoot\jupyter-env\Scripts\jupyter.exe" lab password
```

It will ask you to enter a password (**no characters are shown while typing**) and enter it twice (the second time is confirmation). Choose a password of **at least 8 characters** (`jupyter lab password` itself does not block short passwords, so for security make sure yours is 8 characters or longer). This password is stored only on your PC; Muse uses it to log in on every connection, so keep a record of it.

### (b) What success looks like

After the two entries match, it prints `Wrote hashed password to ...` without errors. Next, verify that the hash was actually written by pasting:

```powershell
& "$MuseRoot\jupyter-env\Scripts\jupyter.exe" --config-dir
```

It prints the Jupyter configuration directory (typically `C:\Users\<your-username>\.jupyter`). Open `jupyter_server_config.json` in that directory and confirm it contains `IdentityProvider` → `hashed_password` with a value starting with `argon2:` or `sha1:`. **The password is only considered set once the hash appears in this file** — simply finishing the command is not enough.

Version reference (writing to the wrong file means Jupyter cannot read the password and login will keep failing):

| jupyter_server version | Where the hash is written |
|---|---|
| 2 or higher | `IdentityProvider.hashed_password` in `jupyter_server_config.json` |
| 1.x | `ServerApp.password` in `jupyter_server_config.json` |
| jupyter_server not installed (legacy notebook) | `NotebookApp.password` in `jupyter_notebook_config.json` |

Check version: `& "$MuseRoot\jupyter-env\Scripts\python.exe" -c "import jupyter_server; print(jupyter_server.__version__)"`.

### (c) Common failures and fixes

- **The two passwords entered do not match:** Re-run the command in this step and enter it again.
- **You set a short password under 8 characters:** `jupyter lab password` will not reject it with an error, but for security please re-run this step and set a password of at least 8 characters.
- **The hash does not appear in the config file:** `jupyter lab password` may not have written it. Check the version table above, inspect the corresponding file and field, and if it wrote to the wrong location, re-run this step.
- **Forgot the password or want to change it:** Re-running this step is the password-reset procedure — you do not need to redo other steps. **After changing the password, you must also hand over the password file to Muse again** (see Step 9 and the "Password handoff" section in [docs/setup-muse-local.md](setup-muse-local.md)), otherwise Muse will not be able to log in; the new password only takes effect after Jupyter restarts (restart Tray or reboot the PC).

### (d) Re-running after a failure

After fixing, re-run **Step 4**. The hash must pass verification before moving to Step 5.

---

## Step 5: Compile Tray (MuseBridgeTray.exe) and write the config file

### (a) Commands

Prerequisite: .NET Framework's `csc.exe` on the PC (Windows 10 / 11 normally includes .NET Framework 4.x with `csc.exe` built in, so Visual Studio is not required; if it is missing, install .NET Framework 4.8).

Everything for Tray runtime lives inside `<MuseForWindows>\MuseBridge\Tray\`. Open PowerShell (as administrator if `$MuseRoot` is under `C:\`) and compile `MuseBridgeTray.exe` directly into `MuseBridge\Tray\`, then write the Tray config file (**required — do not skip**):

```powershell
$MuseRoot = "C:\MuseForWindows"   # or "$env:USERPROFILE\MuseForWindows"
New-Item -ItemType Directory -Force -Path "$MuseRoot\MuseBridge\Tray" | Out-Null
& C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe /target:winexe "/out:$MuseRoot\MuseBridge\Tray\MuseBridgeTray.exe" /reference:C:\Windows\Microsoft.NET\Framework64\v4.0.30319\System.Windows.Forms.dll /reference:C:\Windows\Microsoft.NET\Framework64\v4.0.30319\System.Drawing.dll /reference:C:\Windows\Microsoft.NET\Framework64\v4.0.30319\System.Web.Extensions.dll /reference:C:\Windows\Microsoft.NET\Framework64\v4.0.30319\System.Management.dll "$MuseRoot\MuseBridge\MuseBridgeTray.cs"
@{ UserProfile = $env:USERPROFILE } | ConvertTo-Json | Set-Content -Path "$MuseRoot\MuseBridge\Tray\MuseBridgeTray.settings.json" -Encoding utf8
Get-Content "$MuseRoot\MuseBridge\Tray\MuseBridgeTray.settings.json"
Test-Path "$MuseRoot\MuseBridge\Tray\MuseBridgeTray.exe"
```

**All four references (`/reference`) must use full paths; passing filenames alone will fail to compile.** Also do not run just `csc /target:winexe` without references — it will not compile.

Why the Tray config file is mandatory: when the PC boots before you sign in, Step 6's Boot scheduled task starts Tray first. In that S4U environment, Windows does not necessarily tell Tray where your user profile directory is, so Jupyter cannot find your password config file (`.jupyter\jupyter_server_config.json`), resulting in Tray and Jupyter running while password login fails. Writing your user profile path into `<MuseForWindows>\MuseBridge\Tray\MuseBridgeTray.settings.json` during installation solves this — because you are signed in during installation, `$env:USERPROFILE` is guaranteed to be right.

The `Get-Content` command prints the file contents (`ConvertTo-Json` outputs multi-line indented JSON, not a single line), which should contain `"UserProfile": "C:\\Users\\<your-username>"` (with your own username). **Do not type the JSON by hand** — `ConvertTo-Json` handles backslash escaping automatically, whereas typing by hand can easily miss a `\` and break the file.

(Optional) By default Jupyter's root directory (`RootDir`) is `C:\`. If you want to restrict Muse's file access to your Windows user directory or a specific folder, add `"RootDir": "C:\\Users\\<your-username>"` (or `"C:\\your-folder"`) to `MuseBridgeTray.settings.json`—note that this shortens Muse's reach so Jupyter's file browser and Contents API can only access files inside that directory.

### (b) What success looks like

- Compilation finishes with no error messages and `Test-Path "$MuseRoot\MuseBridge\Tray\MuseBridgeTray.exe"` prints `True`.
- The config file `<MuseForWindows>\MuseBridge\Tray\MuseBridgeTray.settings.json` exists, and its `UserProfile` points to your user profile folder (`C:\Users\<your-username>`). Verify this from the JSON output printed by `Get-Content` above.

### (c) Common failures and fixes

- **`csc.exe` not found:** Check whether `C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe` exists. If the system lacks .NET Framework 4.x, install .NET Framework 4.8 Runtime (or enable .NET Framework 4.8 in "Turn Windows features on or off") and re-run this step.
- **Compile error says an assembly cannot be found:** Usually one of the `/reference` paths was mistyped or omitted. Paste the entire command above again verbatim without removing any references.
- **Overwrite failed (file is locked) when recompiling over an existing `MuseBridgeTray.exe`:** Tray is currently running; exit it first before overwriting it. Right-click the Tray icon and choose `"Exit (stop Jupyter & Tailscale)"` and confirm: this stops Jupyter, writes `user_stopped.flag` (so the watchdog and auto-recovery will not bring it back), and runs `tailscale down` (which also disconnects other Tailscale work on this PC until Tray is restarted). If you run `Stop-Process -Force` directly without writing that flag, the watchdog may restart Tray mid-compile and lock the file again. Wait a few seconds after exiting, then re-run the `csc.exe` compile command and restart Tray via `MuseBridge-Login` or `Start MuseBridge.bat`. (When updating to a newer version in the future, you do not need to rewrite the config file — `UserProfile` does not change unless you switched Windows accounts.)
- **Jupyter password login fails after pre-login boot:** First check whether `<MuseForWindows>\MuseBridge\Tray\MuseBridgeTray.settings.json` is still there and whether `UserProfile` inside it is your user profile folder (check with `Get-Content`). If it is wrong or missing, re-run the config-writing command from this step (`@{ UserProfile = $env:USERPROFILE } | ConvertTo-Json | ...`) and restart Tray. **Do not type the JSON by hand** — it is easy to miss a backslash.

### (d) Re-running after a failure

After fixing, re-run **Step 5**. `Test-Path` must print `True` and `UserProfile` in the config file must be your user profile folder before moving to Step 6.

---

## Step 6: Create three scheduled tasks (requires administrator PowerShell)

> **This step must be run in an administrator PowerShell.** Creating pre-login scheduled tasks will fail in a regular PowerShell.

### (a) Commands

First set `$MuseRoot` and `$TrayExe` in your administrator PowerShell window, then paste the three groups of commands in order. **All three scheduled tasks must include `-Settings`**: without it, Windows defaults to "do not start on battery, stop if switching to battery, and kill long-running tasks after 72 hours" — meaning Tray will not start when a laptop is on battery, and the Boot long-running task gets killed every three days (the watchdog will rescue it, but anything running mid-task cannot be rescued). **Note: the time limit must be written as `([TimeSpan]::Zero)`; writing `(TimeSpan.Zero)` causes an error** (PowerShell does not recognize that syntax, verified in testing), so do not omit the square brackets.

First group: Start Tray 30 seconds after sign-in (MuseBridge-Login, highest privileges):

```powershell
$MuseRoot = "C:\MuseForWindows"   # or "$env:USERPROFILE\MuseForWindows"
$TrayExe = "$MuseRoot\MuseBridge\Tray\MuseBridgeTray.exe"
$action = New-ScheduledTaskAction -Execute $TrayExe
$trigger = New-ScheduledTaskTrigger -AtLogOn
$trigger.Delay = "PT30S"
$principal = New-ScheduledTaskPrincipal -UserId $env:USERNAME -LogonType Interactive -RunLevel Highest
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit ([TimeSpan]::Zero)
Register-ScheduledTask -TaskName "MuseBridge-Login" -Action $action -Trigger $trigger -Principal $principal -Settings $settings -Force
```

Second group: Start Jupyter headless at boot before sign-in (MuseBridge-Boot, S4U, highest privileges):

```powershell
$actionBoot = New-ScheduledTaskAction -Execute $TrayExe -Argument "--headless"
$triggerBoot = New-ScheduledTaskTrigger -AtStartup
$principalBoot = New-ScheduledTaskPrincipal -UserId $env:USERNAME -LogonType S4U -RunLevel Highest
$settingsBoot = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit ([TimeSpan]::Zero)
Register-ScheduledTask -TaskName "MuseBridge-Boot" -Action $actionBoot -Trigger $triggerBoot -Principal $principalBoot -Settings $settingsBoot -Force
```

Third group: Watchdog checks the Tray heartbeat every minute (MuseBridge-Watchdog, highest privileges):

```powershell
schtasks.exe /create /tn MuseBridge-Watchdog /tr 'cmd.exe /c exit 0' /sc minute /mo 1 /rl HIGHEST /f
Set-ScheduledTask -TaskName "MuseBridge-Watchdog" -Action (New-ScheduledTaskAction -Execute $TrayExe -Argument "--watchdog") -Principal (New-ScheduledTaskPrincipal -UserId $env:USERNAME -LogonType S4U -RunLevel Highest) -Settings (New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit ([TimeSpan]::Zero))
```

The watchdog still uses `schtasks.exe` to create the task because `/sc minute` is the only one-liner that expresses "run every minute forever with no end date"; PowerShell's repeating trigger requires separately specifying a finite `RepetitionDuration`, which is more awkward. Immediately afterward, `Set-ScheduledTask` sets the exact executable action (`$TrayExe --watchdog` — cleanly avoiding `schtasks /tr` path-quoting bugs if `$MuseRoot` contains spaces), applies the exact same `-Settings` as the two tasks above, and switches `-Principal` to S4U (matching MuseBridge-Boot): without S4U, the watchdog only runs after a user signs in, leaving nobody to rescue Boot if it crashes before sign-in.

### (b) What success looks like

All three groups complete without errors. Next, verify that all three scheduled tasks actually exist by pasting:

```powershell
schtasks /query /tn MuseBridge-Login
schtasks /query /tn MuseBridge-Boot
schtasks /query /tn MuseBridge-Watchdog
```

All three must print task information (task name, status, etc.). **If any cannot be found, creation failed** and the step is not complete. Next, verify that the settings on all three scheduled tasks were actually changed (not left at Windows defaults) by pasting:

```powershell
Get-ScheduledTask -TaskName "MuseBridge-Login","MuseBridge-Boot","MuseBridge-Watchdog" | ForEach-Object { $_.TaskName + ": DisallowStartIfOnBatteries=" + $_.Settings.DisallowStartIfOnBatteries + " StopIfGoingOnBatteries=" + $_.Settings.StopIfGoingOnBatteries + " ExecutionTimeLimit=" + $_.Settings.ExecutionTimeLimit + " LogonType=" + $_.Principal.LogonType }
```

All three lines must show `DisallowStartIfOnBatteries=False StopIfGoingOnBatteries=False ExecutionTimeLimit=PT0S`, and the MuseBridge-Boot and MuseBridge-Watchdog lines must also show `LogonType=S4U`. If you see `True` or `PT72H`, that group's `-Settings` did not get applied; if Boot/Watchdog does not show `S4U`, `-Principal` was not switched properly and it will not run before sign-in. Either way, the step is not complete.

### (c) Common failures and fixes

- **Error says insufficient permissions / access denied:** You are not using an administrator PowerShell. Close the current window, reopen PowerShell as administrator, and re-run this step.
- **Settings check shows a task still has default values (`DisallowStartIfOnBatteries=True` or `ExecutionTimeLimit=PT72H`):** That task's `-Settings` was not applied. Re-run that task's command group from this step (for the watchdog, re-run the `Set-ScheduledTask` line) and check settings again. Note that you check `DisallowStartIfOnBatteries` (which must be `False`), not `AllowStartIfOnBatteries` (that property does not exist and always prints blank).
- **A scheduled task already exists (when re-running this step):** The commands above include `-Force` (for the first two) and `/f` (for the watchdog), which overwrite an existing task of the same name — no need to delete it first.
- **`schtasks /query` cannot find a task you just created:** The creation command may have failed silently. Re-run that task's command group and query again; if it still cannot be found, verify you are running as administrator and that `<MuseForWindows>\MuseBridge\Tray\MuseBridgeTray.exe` exists (the Step 5 verification).
- **Tray does not start automatically after reboot:** First confirm all three scheduled tasks exist (see (b) of this section); then check whether the exe from Step 5 is in `<MuseForWindows>\MuseBridge\Tray\` and whether the manual fallback file from Step 8 can launch Tray.

### (d) Re-running after a failure

After fixing, re-run **Step 6** (you can re-run just the failed group, as long as all three `schtasks /query` checks pass and all three tasks' settings checks show `DisallowStartIfOnBatteries=False StopIfGoingOnBatteries=False ExecutionTimeLimit=PT0S`). All three scheduled tasks must be present with the right settings before moving to Step 7.

---

## Step 7: Create three firewall rules (requires administrator PowerShell)

> **This step must be run in an administrator PowerShell.** Creating system firewall rules will fail in a regular PowerShell.

### (a) Commands

Paste the three rules in order. Each deletes any existing rule of the same name before creating the new one (to avoid keeping old, incorrect rules), and all three use port 8888. Note: port 8889 is not an automatic fallback — Tray binds to only one port (8888 by default; it never automatically falls back to 8889), and these three rules only open 8888; 8889 is only a spare port if you manually change Tray's `Port` setting in the future, in which case you must return to this step to update the rules accordingly.

First rule: Allow Tailnet only (MuseBridge-Allow-Tailnet):

```powershell
Remove-NetFirewallRule -DisplayName "MuseBridge-Allow-Tailnet" -ErrorAction SilentlyContinue
New-NetFirewallRule -DisplayName "MuseBridge-Allow-Tailnet" -Direction Inbound -LocalPort 8888 -Protocol TCP -RemoteAddress "100.64.0.0/10","127.0.0.1" -Action Allow
```

Second rule: Block LAN (MuseBridge-Block-LAN):

```powershell
Remove-NetFirewallRule -DisplayName "MuseBridge-Block-LAN" -ErrorAction SilentlyContinue
New-NetFirewallRule -DisplayName "MuseBridge-Block-LAN" -Direction Inbound -LocalPort 8888 -Protocol TCP -RemoteAddress "10.0.0.0/8","172.16.0.0/12","192.168.0.0/16" -Action Block
```

Third rule: Block Public networks (MuseBridge-Block-Public):

```powershell
Remove-NetFirewallRule -DisplayName "MuseBridge-Block-Public" -ErrorAction SilentlyContinue
New-NetFirewallRule -DisplayName "MuseBridge-Block-Public" -Direction Inbound -LocalPort 8888 -Protocol TCP -RemoteAddress Any -Action Block -Profile Public
```

### (b) What success looks like

All three complete with no errors. Next, verify that all three rules actually exist by pasting:

```powershell
Get-NetFirewallRule -DisplayName "MuseBridge-*"
```

All three rules must appear in the list. Key items to verify:

- `MuseBridge-Allow-Tailnet` is Allow, with remote addresses including `100.64.0.0/10` and `127.0.0.1`.
- `MuseBridge-Block-LAN` is Block, with remote addresses covering the three private LAN ranges (`10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`) and **excluding** the `100.64.0.0/10` Tailnet range.
- `MuseBridge-Block-Public` is Block and **applies only to the Public profile**.

### (c) Common failures and fixes

- **Error says insufficient permissions:** You are not using an administrator PowerShell. Close the window, reopen as administrator, and re-run this step.
- **Rule created, but `Get-NetFirewallRule` cannot find it:** Creation failed. Re-run that rule's commands from this step; if it is still not found, check that PowerShell is running as administrator.
- **Why Block-Public must be scoped to the Public profile:** In Windows Firewall, Block takes precedence over Allow. If Block-Public were not restricted by profile, it would block Tailscale traffic as well, and Muse would be unable to connect. The Tailscale network adapter uses the Private profile, so Block-Public scoped only to the Public profile will not block the Tailnet. **Do not remove `-Profile Public`, and do not change Block-Public to apply to all profiles.**
- **Why Block-LAN lists only the three private ranges:** For the same reason — Block takes precedence over Allow. `100.64.0.0/10` must never appear in this list, or the Tailnet will be blocked by your own Block rule.

### (d) Re-running after a failure

After fixing, re-run **Step 7** (re-running just the failed rule is fine, as long as `Get-NetFirewallRule` shows all three). All three firewall rules must be present before moving to Step 8.

---

## Step 8: Create the desktop manual fallback launcher

### (a) Commands

Create a new file on your Desktop named `Start MuseBridge.bat` with the contents below (if you placed `MuseForWindows` somewhere other than `C:\MuseForWindows`, such as `%USERPROFILE%\MuseForWindows`, update the `set "MUSE_ROOT=..."` line near the top; paste into Notepad and save; choose encoding "UTF-8 (without BOM)" and CRLF line endings. **Do not save as UTF-8 with BOM**: Windows Notepad's default UTF-8 includes a BOM, which causes `cmd.exe` to fail on the first line `@echo off`; if Notepad does not offer a no-BOM option, save it using VS Code or Notepad++ with UTF-8 without BOM, or ask Muse to write the file for you):

```bat
@echo off
chcp 65001 >nul
setlocal
rem Change MUSE_ROOT if you placed MuseForWindows in another folder (e.g. %USERPROFILE%\MuseForWindows)
set "MUSE_ROOT=C:\MuseForWindows"
title Start MuseBridge (Manual Fallback)
echo ============================================
echo  MuseBridge Manual Fallback Launcher
echo  You do not need to run this normally: Tray starts automatically at boot.
echo  Use this only if the Tray icon is missing and you want to start it manually.
echo ============================================
echo.
rem --- 1. Start Tray (prefer the scheduled task; fall back to launching the exe directly) ---
schtasks /run /tn "MuseBridge-Login" >nul 2>&1
if errorlevel 1 (
    echo Scheduled task failed to start; launching Tray directly...
    powershell -NoProfile -Command "Start-Process '%MUSE_ROOT%\MuseBridge\Tray\MuseBridgeTray.exe' -Verb RunAs"
) else (
    echo Tray started via MuseBridge-Login.
)
echo.
rem --- 2. Wait for Tailscale to connect (check Self.Online only; look up tailscale in PATH first, then default install path) ---
echo Waiting for Tailscale to connect...
set /a TS_TRIES=0
:ts_wait
powershell -NoProfile -Command "$c = Get-Command tailscale -ErrorAction SilentlyContinue; $e = if ($c) { $c.Source } elseif (Test-Path 'C:\Program Files\Tailscale\tailscale.exe') { 'C:\Program Files\Tailscale\tailscale.exe' }; if ($e -and ((& $e status --json | ConvertFrom-Json).Self.Online -eq $true)) { exit 0 } else { exit 1 }" >nul 2>&1
if not errorlevel 1 goto ts_ok
set /a TS_TRIES+=1
if %TS_TRIES% GEQ 20 (
    echo [WARN] Timed out waiting for Tailscale to connect. Check your network or start Tailscale manually.
    goto jupyter_wait
)
timeout /t 3 /nobreak >nul
goto ts_wait
:ts_ok
echo Tailscale connected.
echo.
rem --- 3. Get the Tailscale IPv4 address and wait for Jupyter to be ready (Jupyter binds only to the Tailscale IP, not 127.0.0.1) ---
:jupyter_wait
set "TS_IP="
for /f "usebackq delims=" %%i in (`powershell -NoProfile -Command "$c = Get-Command tailscale -ErrorAction SilentlyContinue; $e = if ($c) { $c.Source } elseif (Test-Path 'C:\Program Files\Tailscale\tailscale.exe') { 'C:\Program Files\Tailscale\tailscale.exe' } else { $null }; if ($e) { $ip = & $e ip -4 2>$null | Select-Object -First 1; if ($ip) { $ip.Trim() } }" 2^>nul`) do set "TS_IP=%%i"
if "%TS_IP%"=="" (
    echo [ERROR] Could not get Tailscale IP: Tailscale may not be connected yet, or step 2 timed out.
    echo Make sure Tailscale shows Connected, then re-run this file. Jupyter binds only to the Tailscale IP, not 127.0.0.1, so falling back to 127.0.0.1 will never connect.
    pause
    exit /b 1
)
echo Waiting for Jupyter to be ready (http://%TS_IP%:8888)...
set /a J_TRIES=0
:j_wait
powershell -NoProfile -Command "try { if ((Invoke-WebRequest -Uri http://%TS_IP%:8888/login -UseBasicParsing -TimeoutSec 3).StatusCode -eq 200) { exit 0 } else { exit 1 } } catch { exit 1 }" >nul 2>&1
if not errorlevel 1 goto j_ok
set /a J_TRIES+=1
if %J_TRIES% GEQ 30 (
    echo [WARN] Timed out waiting for Jupyter to become ready. Check the Tray icon status and log:
    echo   %MUSE_ROOT%\MuseBridge\Tray\tray.log
    pause
    exit /b 1
)
timeout /t 3 /nobreak >nul
goto j_wait
:j_ok
echo Jupyter is ready.
echo.
rem --- 4. Open browser ---
echo Opening JupyterLab...
start "" "http://%TS_IP%:8888/lab"
echo Done. You can close this window.
timeout /t 3 /nobreak >nul
endlocal
```

Also, if an older version was installed previously, the Startup folder may still have an old startup shortcut (the old approach of running a black-window bat at startup has been retired). Delete it:

```powershell
Remove-Item "$env:APPDATA\Microsoft\Windows\Start Menu\Programs\Startup\MuseBridge.lnk" -Force -ErrorAction SilentlyContinue
```

(If that file does not exist, the command above prints no error and simply skips it.)

### (b) What success looks like

`Start MuseBridge.bat` appears on your Desktop. **This file is only a manual fallback; you do not normally need to click it** — Tray starts automatically after boot. Only click it if the Tray icon is missing and you want to start it manually. **Never put it in the Startup folder**, or an extra black console window will open every time you boot.

### (c) Common failures and fixes

- **Garbled text after double-clicking the bat, or an error on the very first line (near `@echo off`):** The file encoding or line endings are wrong. Re-save it in Notepad with encoding set to "UTF-8 (without BOM)" and CRLF line endings. UTF-8 with BOM causes `cmd.exe` to error on the first line; if Notepad does not have a no-BOM option, save with VS Code or Notepad++, or ask Muse to write the file for you.
- **The bat says Tailscale is still not connected:** Check Step 2 to make sure Tailscale is signed in and shows Connected. If Tailscale is not connected, the bat waits for a while and skips ahead, though the Jupyter check will still wait.
- **The bat stops with `[ERROR] Could not get Tailscale IP`:** Tailscale is not connected yet (or step 2 timed out). Confirm Tailscale shows Connected, then re-run this file. Do not change the IP to `127.0.0.1` — Jupyter does not bind to that address, so changing it will never connect.
- **The bat says Jupyter is still not ready:** Check the Tray icon status in the bottom-right corner and `<MuseForWindows>\MuseBridge\Tray\tray.log`. Usually this means the Step 4 password wasn't set properly, the Step 5 exe is missing, or the Step 6 scheduled tasks weren't created. Go back and check the corresponding step rather than just re-running the bat.

### (d) Re-running after a failure

After fixing, re-run **Step 8** (just re-save the file). The desktop file must be in place before moving to Step 9.

---

## Step 9: Fill in `config.json` and hand over the password to Muse

### (a) Commands

In the `jupyter` folder of this repo on your PC, copy `config.example.json` to `config.json` (do not edit `config.example.json` directly), then fill in your own values (this `config.json` on your PC is used by Step 10's `check-all.ps1` to verify local login, while Muse's workspace will also have its own `config.json` pointing to the password file path on Muse's side):

```powershell
Copy-Item jupyter\config.example.json jupyter\config.json
```

(Run from the repo root directory.) Then open `jupyter\config.json` in a text editor and fill in:

```json
{
  "host": "<tailscale-ip>",
  "password_file": "<password-file-path>",
  "ports": [8888]
}
```

- `host`: Enter the Tailscale IP (`100.x.x.x`) you noted in Step 2 — do not leave the `<tailscale-ip>` placeholder.
- `password_file`: Enter the full path to the password file (see Password handoff below; for running Step 10 on your PC, use the path to `jupyter-password.txt` on your PC, whereas on Muse's side it uses the path to `jupyter-password.txt` inside Muse's workspace). `config.json` only stores the file path, not the password itself. **Store the password file on your PC safely**: put it somewhere only you can access (such as `<MuseForWindows>\MuseBridge\Tray\jupyter-password.txt` — e.g. `C:\MuseForWindows\MuseBridge\Tray\jupyter-password.txt` or `%USERPROFILE%\MuseForWindows\MuseBridge\Tray\jupyter-password.txt` — or any private folder accessible only to you), not on the Desktop and not in synced or shared folders like OneDrive or Dropbox. Step 10's `check-all.ps1` uses this password file on your PC to verify login, so do not delete it before the acceptance check passes; you can remove it afterward if you want, though running `check-all.ps1` again later will fail the Jupyter segment because the password file is missing — if that happens, just recreate the file from your Step 4 password and update the path in `config.json`.
- `ports`: Keep `[8888]` as is (only change it to `[8889]` if you manually changed Tray's `Port` setting in Step 5 and updated the Step 7 firewall rules to match).

### (b) What success looks like

`jupyter\config.json` exists, `host` is your real Tailscale IP, `password_file` points to a real existing password file, and neither field is still a `<...>` placeholder. **Never commit `config.json` to the repo** (it contains your IP and password file path).

### (c) Password handoff (do not skip steps)

**Never paste the Jupyter password directly into chat.** There is only one proper way to hand it over: use a text-file handoff (these 7 steps match the "Password handoff" section in [docs/setup-muse-local.md](setup-muse-local.md) — follow them in numbered order and do not skip any):

1. **Who set the password:** The password you set yourself on the PC in Step 4 (no characters were shown while typing; entered twice). It exists only on your PC and is never printed or written to any plain text file.
2. **You create a separate password file:** On your PC, create a new plain text file named `jupyter-password.txt` whose contents are **only that single line containing the password** and nothing else.
3. **Upload it to Muse as an attachment:** Use Muse's file upload feature to send `jupyter-password.txt` as an attachment to your Muse. **Do not type or paste the password into the chat box**, and do not take a screenshot of the password.
4. **How Muse stores it after receiving it:** Muse saves it inside its own workspace (for example, `jupyter-password.txt` alongside `jupyter/config.json`) and writes that full path into the `password_file` field of `jupyter/config.json`.
5. **How Muse uses it afterward:** Each time Muse connects and logs in, it reads the file specified by `password_file`. **Never paste the password back into chat**, and never write it into the repo, logs, or any file to be committed.
6. **If you forget or need to change the password:** Follow Step 4 to set a new password, then repeat items 2–4 of this section to recreate the file, upload it, and update the path in `config.json` (if the filename and path haven't changed, the path doesn't need editing).
7. **To delete the password file:** Delete `jupyter-password.txt` in Muse's workspace and clear or update the `password_file` field in `jupyter/config.json`. You must also reset the Jupyter password on your PC (see item 6 of this section / Step 4) for the old password to actually become invalid — merely deleting the file without changing the password still allows login with the old password.

### (d) Re-running after a failure

After fixing, re-run **Step 9**. `config.json` must be filled in and the password file handed over to Muse before moving to Step 10.

---

## Step 10: Run `scripts/check-all` to verify

### (a) Commands

First start Tray (if the green MuseBridge icon is not already in the bottom-right corner) by pasting in PowerShell:

```powershell
schtasks /run /tn "MuseBridge-Login"
```

Wait a few seconds until the Tray icon in the bottom-right corner turns **green**, then in PowerShell at your `MuseForWindows` root directory (`cd C:\MuseForWindows` or `cd "$env:USERPROFILE\MuseForWindows"`) paste (`check-all.ps1` automatically checks `MuseBridge\Tray` and `jupyter-env` inside that folder):

```powershell
powershell -ExecutionPolicy Bypass -NoProfile -File scripts\check-all.ps1
```

It checks five segments in order: Tailscale → Jupyter login → Tray (process, scheduled tasks and `-Settings`, firewall rules, venv executables and native kernelspec, Tray files, watchdog heartbeat) → kernel count → agy CLI. Each segment prints PASS / FAIL / SKIP, followed by a Summary at the end.

### (b) What success looks like

At the end it prints:

```text
Result: PASS - all segments ok.
```

Setup is only complete when all five segments print PASS. **If any single segment is FAIL, installation is not complete**, even if all other segments passed.

### (c) Common failures and fixes

- **`Config not found`, or `host` / `password_file` is still a placeholder:** Go back to Step 9: `jupyter\config.json` has not been created or completed.
- **Tailscale segment FAIL:** Go back to Step 2 (Tailscale not connected) or Step 7 (blocked by firewall).
- **Jupyter segment FAIL:** Go back to Step 4 (password or hash location) or Step 3 (JupyterLab not installed properly).
- **Tray segment FAIL:** Depending on which item the FAIL message mentions, go back to Step 3 (incomplete venv or kernelspec pointing outside), Step 5 (exe missing from `<MuseForWindows>\MuseBridge\Tray\`), Step 6 (missing scheduled task or Tray not started), or Step 7 (missing firewall rule).
- **A segment prints SKIP:** When running `check-all.ps1` on a Windows PC, if the `Jupyter` segment fails, the `Kernels` segment prints `SKIP`; when running `check-all.py` on a non-Windows machine (run with `python scripts/check-all.py`, or `py scripts/check-all.py` on Windows), the `Tailscale`, `Tray`, and `agy CLI` segments print `SKIP`. SKIP is not a FAIL, but the Summary will say "PASS (with skipped segment(s))" — meaning not every segment was verified and you must verify any skipped segment separately.
- **`agy CLI` segment FAIL:** The `agy` command was not found in the PC's PATH, or `agy --help` failed. Install it first following the "Antigravity CLI (`agy`)" item under Prerequisites / inputs (`irm https://antigravity.google/cli/install.ps1 | iex`, then run `agy --version` to verify). If task dispatch fails later due to an expired login, sign in interactively again with `agy` on the PC and re-dispatch (see [docs/call-agy.md](call-agy.md)).
- **Kernel count exceeds limit (`Kernels` segment FAIL):** By default, having more than 10 kernels reports **FAIL** (and prints a cleanup command). Preview first with `--dry-run`, verify that all long-running tasks have been moved to WMI, and then run `python jupyter/cleanup-kernels.py --i-confirm-long-tasks-are-wmi` to clean up (if only `py` works on your PC, replace `python` with `py`; see `docs/jupyter.md` for details).

### (d) Re-running after a failure

After fixing the step corresponding to the failing segment, re-run **Step 10**. Setup is not complete until it outputs `Result: PASS`.

---

## Once the acceptance check passes

- A round Tray icon appears in the bottom-right corner and turns **green** (green = Jupyter running, Tailscale connected).
- Double-clicking the Tray icon opens JupyterLab.
- Give your Muse the Tailscale IP (`100.x.x.x` from Step 2) and port `8888`, and Muse can connect using `config.json` from Step 9.
- After a reboot, Tray starts on its own (`MuseBridge-Boot` starts headless before sign-in; `MuseBridge-Login` starts the UI 30 seconds after sign-in), so you do not need to click the desktop bat from Step 8.
- Next, see the final setup step in [docs/setup-muse-local.md](setup-muse-local.md) to ask the user whether they would like to run `call-init` (initialize dispatch channels) and/or `fix-bridge` (bridge health verification) now—do not run either automatically.

---

## Uninstall

To completely remove MuseBridge, follow these steps in order. **Everything must be run in an administrator PowerShell.**

### Always remove: the three scheduled tasks and three firewall rules

Delete the three scheduled tasks first, then stop Tray and delete the firewall rules. **Do not reverse this order**: if you stop Tray first, the watchdog will bring it back within 1 minute and the remaining cleanup will be undone.

```powershell
schtasks /delete /tn "MuseBridge-Login" /f
schtasks /delete /tn "MuseBridge-Boot" /f
schtasks /delete /tn "MuseBridge-Watchdog" /f

Get-Process -Name "MuseBridgeTray" -ErrorAction SilentlyContinue | Stop-Process -Force
Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like '*\jupyter-env\*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }

Remove-NetFirewallRule -DisplayName "MuseBridge-Allow-Tailnet" -ErrorAction SilentlyContinue
Remove-NetFirewallRule -DisplayName "MuseBridge-Block-LAN" -ErrorAction SilentlyContinue
Remove-NetFirewallRule -DisplayName "MuseBridge-Block-Public" -ErrorAction SilentlyContinue
```

Verify after deletion:

```powershell
schtasks /query /tn MuseBridge-Login
schtasks /query /tn MuseBridge-Boot
schtasks /query /tn MuseBridge-Watchdog
Get-NetFirewallRule -DisplayName "MuseBridge-*"
```

All three scheduled task queries must report "cannot find" (meaning they have been deleted), and the firewall query should print no rules.

### Ask the user before removing: data

After deleting the scheduled tasks and firewall rules, **ask the user whether they also want to delete the data**, and wait for their answer before proceeding:

- `<MuseForWindows>\MuseBridge\Tray` (Tray executable, config file, logs)
- `<MuseForWindows>\jupyter-env` (virtual environment and JupyterLab)
- `Start MuseBridge.bat` on the Desktop

Only run the following if the user says yes:

```powershell
$MuseRoot = "C:\MuseForWindows"   # or "$env:USERPROFILE\MuseForWindows"
Remove-Item "$MuseRoot\MuseBridge\Tray" -Recurse -Force -ErrorAction SilentlyContinue
Remove-Item "$MuseRoot\jupyter-env" -Recurse -Force -ErrorAction SilentlyContinue
foreach ($n in "Start MuseBridge.bat","啟動 MuseBridge.bat") { Remove-Item (Join-Path ([Environment]::GetFolderPath("Desktop")) $n) -Force -ErrorAction SilentlyContinue }
```

(The third command also removes the legacy Chinese filename from older installs. To remove everything completely including the repo itself, delete the entire `$MuseRoot` folder with `Remove-Item $MuseRoot -Recurse -Force`, plus legacy `C:\MuseBridge` or `C:\jupyter-env` if cleaning up an older installation.)

If the user says no, remove only the program, scheduled tasks, and firewall rules, keeping the data above; if they reinstall later, Step 3 will detect the existing virtual environment and Step 5 will overwrite Tray.

---

## Self-check / acceptance (for Muse)

- [ ] Steps 1–10 are all complete, and (b) verification in every step passed.
- [ ] Step 10 `scripts/check-all.ps1` printed `Result: PASS - all segments ok.`.
- [ ] The Tray icon is green, and double-clicking it opens JupyterLab.
- [ ] Tailscale keys on both devices are set to never expire (see [docs/tailscale.md](tailscale.md); the admin console shows Key expiry disabled).
- [ ] `jupyter\config.json` is not staged for commit (it contains your IP and password file path).
