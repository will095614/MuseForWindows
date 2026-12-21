# Installation Steps

This project has no installer; everything is done manually by following the steps below. This document is the single entry point for setting up a Windows PC: follow it in order from start to finish. Setup is only complete once Step 10 passes the acceptance check.

## Most important rule: stop if any step fails

- **If a step fails, stop immediately and do not continue to later steps.** Later steps assume earlier steps succeeded; skipping a failed step only makes problems harder to diagnose.
- Each section covers four things: (a) commands to paste, (b) what success looks like, (c) common failures and fixes, and (d) which step to re-run after fixing.
- After fixing an issue, **re-run only the step that failed** (specified in that section's (d)); you do not need to start over from Step 1.
- There is one setup path with one choice up front: **full mode or sandbox mode** (next section). Everyone then follows the same steps; only the task privilege level (Step 6) and the Jupyter root (Step 5) differ by mode. The other documented exception is pre-login boot: if you prefer to sign in manually after every reboot, you may skip the `MuseBridge-Boot` task in Step 6 and add `"HasBootTask": false` to `MuseBridgeTray.settings.json` (see README) so `check-all` does not flag it missing.

## Prerequisites / inputs

- A Windows PC where you are an administrator (you can right-click and choose "Run as administrator", and click "Yes" on UAC prompts).
- The project files placed inside **one** top-level `MuseForWindows` folder on the PC — default `C:\MuseForWindows`, or `%USERPROFILE%\MuseForWindows` (`$env:USERPROFILE\MuseForWindows`) for a single-user setup without touching the `C:\` root (containing `MuseBridge/`, `jupyter/`, and `scripts/`). All runtime files (`MuseBridge\Tray\`) and the Python virtual environment (`jupyter-env\`) will also be created inside this same folder; there are no separate `C:\MuseBridge` or `C:\jupyter-env` folders.
- A PowerShell window. **Steps 6 and 7 always require an administrator PowerShell** (press `Win + X` → "Windows PowerShell (Admin)" or "Terminal (Admin)"; if neither option appears, search for PowerShell in the Start menu → right-click → "Run as administrator"). Steps 3 and 5 write inside your `MuseForWindows` folder and only require administrator privileges if `MuseForWindows` is placed directly under `C:\` (using an administrator PowerShell for the entire setup is easiest).
- **Antigravity CLI (`agy`) — optional:** only needed for the agy dispatch channel; the local bridge installs and passes without it (Step 10 reports the agy segment as `SKIP`). Install it before you begin only if you want that channel. Paste the official install command in PowerShell (installs to `%LOCALAPPDATA%\agy\bin`):

  ```powershell
  irm https://antigravity.google/cli/install.ps1 | iex
  ```

  After installation, **close PowerShell and open a new window** (PATH changes only take effect in a new window), then verify:

  ```powershell
  agy --version
  ```

  If it prints a version number, it is installed. Next, run `agy` for the first time and follow the prompt to sign in once with your Google account in your browser (the login credentials are stored on your PC and used for all future task dispatches; if the login expires, see [docs/call-agy.md](call-agy.md) for recovery). After signing in, run `agy models`; your credentials are valid only if the model list loads. If you keep multiple Google accounts for `agy` (separate quota pools), tell Muse during setup or `call-init` so their account labels (never credentials) can be recorded in `models.md`.
  - **If `agy` is not found after installing:** Close PowerShell and open a new window (PATH hasn't refreshed yet). If it is still not found, check whether `%LOCALAPPDATA%\agy\bin\agy.exe` exists; if it does, add that folder to your PATH and reopen PowerShell.
- Throughout this guide, `<MuseForWindows>` (set to `$MuseRoot = "C:\MuseForWindows"` by default, or `"$env:USERPROFILE\MuseForWindows"` for a single-user install), `<tailscale-ip>`, and `8888` are fixed conventions: keep `MuseBridge\Tray` and `jupyter-env` inside `<MuseForWindows>`, keep port `8888`, and replace `<tailscale-ip>` with your own Tailscale IP.

## Choose a mode first: full or sandbox

Ask the user which mode they want before Step 1; do not choose for them. The mode is recorded as `"Mode"` in `MuseBridgeTray.settings.json` (Step 5) and can be switched later (see "Switching modes" in [docs/setup-muse-local.md](setup-muse-local.md)).

| | Full (original design) | Sandbox (subset) |
|---|---|---|
| Scheduled tasks | Highest privileges | Limited (not elevated) |
| Jupyter root | Whole `C:\` (narrowable via `RootDir`) | Locked to `<MuseForWindows>\workspace` (`SandboxDir`) |
| Kernel | Runs elevated | Runs as the signed-in user, no admin rights |
| High-risk actions | Follows [docs/muse-guide.md](muse-guide.md) safety rules (confirm destructive/system/credential actions unless requested) | Explicit user confirmation required before any file delete, system change, or software install |
| Network | Inbound port 8888 restricted to Tailnet by Windows Firewall rules | Same inbound rules + optional Tailscale ACL ([docs/tailscale.md](tailscale.md)); outbound restraint to Tailscale and user-approved destinations is a document-level rule |

Be honest about the boundary: sandbox is **not** a filesystem jail. `RootDir`/`SandboxDir` only limits Jupyter's file browser and Contents API; kernel code still runs as the signed-in user and can read and write any files that user account can access. The hard OS boundary is the Limited (non-elevated) token: no admin rights, no system-wide changes. The confirmation rule and outbound network restraint are document-level constraints Muse follows, not OS or Windows Firewall enforcement. For a stronger boundary, run sandbox under a dedicated non-admin Windows account with NTFS ACLs on the workspace folder.

Sandbox notes: install under `%USERPROFILE%\MuseForWindows` (writing under `C:\` needs admin); Steps 6-7 still need one administrator PowerShell to create tasks/firewall rules, but the tasks themselves run Limited; Tray repairs that need admin (restarting the Tailscale service) will fail in sandbox and must be reported, not worked around.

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

At least one of them prints `Python 3.11` or newer (recommended; `Python 3.9` or newer is the minimum floor), such as `Python 3.12.4`. As long as either `py` or `python` works, you are fine — use whichever one works in Step 3. Also, the path printed by the third command **must not contain `anaconda` or `miniconda`**: this setup uses native Jupyter and does not mix in other environments.

### (c) Common failures and fixes

- **Running `python --version` prints `Python was not found... Microsoft Store`, or opens the Microsoft Store window:** That is a built-in Windows app shortcut, not an actual Python installation. Close the Store and install real Python as follows:
  1. Open <https://www.python.org/downloads/> and download the latest Python installer.
  2. **During installation, make sure to check "Add python.exe to PATH"** (at the bottom of the installer window); otherwise Python will not be found later.
  3. After installation, **close PowerShell and open a new window** (PATH only takes effect in a new window), then re-run the three commands in this step.
- **Both commands report not found (`py` / `python` is not recognized as an internal or external command):** Same as above — install from python.org following the three steps above.
- **Version is Python 3.8 or older:** Too old to use. Install Python 3.11 or newer from python.org (you can install right over it), reopen PowerShell, and check again. (Python 3.9–3.10 meets the minimum, but Python 3.11+ is recommended so pip installs current JupyterLab 4.x / jupyter_server 2.x.)
- **Path contains `anaconda` or `miniconda` (the PC only has Anaconda's Python):** Do not use it to create the virtual environment in Step 3. The virtual environment's base would be tied to Anaconda, so if Anaconda is later removed, Jupyter will break, and kernels can easily mix with the Anaconda environment. Install native Python from python.org as described above (check "Add python.exe to PATH"), reopen PowerShell, re-run the three commands in this step, and verify that the path no longer contains `anaconda` or `miniconda` before continuing. You do not need to uninstall Anaconda itself; leaving it installed will not interfere.

### (d) Re-running after a failure

After fixing, re-run **Step 1**. You must pass this before moving to Step 2.

---

## Step 2: Check Tailscale

### (a) Commands

First make sure you have a Tailscale account and are signed in and connected, then paste (the second line keeps Tailscale connected in the background; `tailscale set` changes only the preference named, so it does not clobber any other Tailscale flags you already set, unlike `tailscale up`; if it reports insufficient permissions, run it in an administrator PowerShell):

```powershell
tailscale ip -4
tailscale set --unattended=true
```

Once connected, **ask your Muse to set the Tailscale keys on both devices to never expire** (see the section on disabling key expiry for both devices in [docs/tailscale.md](tailscale.md)): just tell Muse, and Muse will open a browser to the Tailscale admin console and disable key expiry for both your Windows PC and the Muse VM.

### (b) What success looks like

- `tailscale ip -4` prints a `100.x.x.x` IP address, such as `100.64.1.23`. This is your Tailscale IP — **write it down**, as you will need it when filling out `config.json` in Step 9.
- `tailscale set --unattended=true` prints no error messages.
- Both devices (Windows PC + Muse VM) show `Key expiry disabled` in the Tailscale admin console.

### (c) Common failures and fixes

- **No Tailscale account yet:** Sign up for a free account before continuing: register at <https://login.tailscale.com/>, then download and install. Do not install first only to find you have no account to sign in with.
- **`tailscale` not found (Tailscale is not installed, or PATH hasn't refreshed after installing):** Download and install from <https://tailscale.com/download>. If you just installed it and the command is still not found, **close PowerShell and open a new window**, sign in to your Tailscale account, wait until it shows Connected, and re-run this step.
- **Installed, but shows Logged out:** No need to reinstall — just sign in. Run `tailscale login` or open the Tailscale app and sign in to your account, wait until it shows Connected, and re-run this step.
- **Signed in, but `tailscale ip -4` prints no IP (not connected yet):** Check your network connection, make sure the Tailscale service is running, wait until it shows Connected, and re-run this step.
- **`tailscale set --unattended=true` reports insufficient permissions or fails:** Re-run that line in an administrator PowerShell. If it still fails, it will not block the remaining steps; just remember to manually verify later that Tailscale stays connected.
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

**About package versions:** `jupyterlab` and `ipykernel` are intentionally not pinned to exact versions (this project has no version numbers and tracks current releases), so two PCs installed on different days may get different patch/minor versions. The trade-off is that a future upstream release could change behaviour or carry a known vulnerability until you update. Check periodically (for example when running the `update-all` skill, or every few months): run `& "$MuseRoot\jupyter-env\Scripts\python.exe" -m pip list --outdated`, review what would change, then upgrade deliberately with `& "$MuseRoot\jupyter-env\Scripts\python.exe" -m pip install --upgrade jupyterlab ipykernel`, restart Jupyter from the Tray menu, and re-run Step 10 `check-all` before relying on the bridge again. If an upgrade breaks login or kernels, reinstalling the previous known-good version (`pip install jupyterlab==<previous> ipykernel==<previous>`) is the rollback; note the versions you rolled back from/to in your own records, not in the repo.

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

Everything for Tray runtime lives inside `<MuseForWindows>\MuseBridge\Tray\`. Open PowerShell (as administrator if `$MuseRoot` is under `C:\`) and compile `MuseBridgeTray.exe` directly into `MuseBridge\Tray\`, then write the Tray config file (**required — do not skip**).

**Paste exactly one of the two blocks below — the one for the mode you chose above. Each block is complete as written; do not edit the `Mode` value by hand.** Pasting the full-mode block records `"Mode": "full"`; pasting the sandbox block records `"Mode": "sandbox"` and creates the workspace folder. If you paste the wrong block, re-run this step with the correct one before continuing.

#### Full mode

```powershell
$MuseRoot = "C:\MuseForWindows"   # or "$env:USERPROFILE\MuseForWindows"
New-Item -ItemType Directory -Force -Path "$MuseRoot\MuseBridge\Tray" | Out-Null
& C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe /target:winexe "/out:$MuseRoot\MuseBridge\Tray\MuseBridgeTray.exe" /reference:C:\Windows\Microsoft.NET\Framework64\v4.0.30319\System.Windows.Forms.dll /reference:C:\Windows\Microsoft.NET\Framework64\v4.0.30319\System.Drawing.dll /reference:C:\Windows\Microsoft.NET\Framework64\v4.0.30319\System.Web.Extensions.dll /reference:C:\Windows\Microsoft.NET\Framework64\v4.0.30319\System.Management.dll "$MuseRoot\MuseBridge\MuseBridgeTray.cs"
@{ UserProfile = $env:USERPROFILE; Mode = "full" } | ConvertTo-Json | Set-Content -Path "$MuseRoot\MuseBridge\Tray\MuseBridgeTray.settings.json" -Encoding utf8
Get-Content "$MuseRoot\MuseBridge\Tray\MuseBridgeTray.settings.json"
Test-Path "$MuseRoot\MuseBridge\Tray\MuseBridgeTray.exe"
```

#### Sandbox mode

```powershell
$MuseRoot = "$env:USERPROFILE\MuseForWindows"   # or "C:\MuseForWindows"
New-Item -ItemType Directory -Force -Path "$MuseRoot\MuseBridge\Tray" | Out-Null
New-Item -ItemType Directory -Force -Path "$MuseRoot\workspace" | Out-Null
& C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe /target:winexe "/out:$MuseRoot\MuseBridge\Tray\MuseBridgeTray.exe" /reference:C:\Windows\Microsoft.NET\Framework64\v4.0.30319\System.Windows.Forms.dll /reference:C:\Windows\Microsoft.NET\Framework64\v4.0.30319\System.Drawing.dll /reference:C:\Windows\Microsoft.NET\Framework64\v4.0.30319\System.Web.Extensions.dll /reference:C:\Windows\Microsoft.NET\Framework64\v4.0.30319\System.Management.dll "$MuseRoot\MuseBridge\MuseBridgeTray.cs"
@{ UserProfile = $env:USERPROFILE; Mode = "sandbox"; SandboxDir = "$MuseRoot\workspace" } | ConvertTo-Json | Set-Content -Path "$MuseRoot\MuseBridge\Tray\MuseBridgeTray.settings.json" -Encoding utf8
Get-Content "$MuseRoot\MuseBridge\Tray\MuseBridgeTray.settings.json"
Test-Path "$MuseRoot\MuseBridge\Tray\MuseBridgeTray.exe"
Test-Path "$MuseRoot\workspace"
```

**All four references (`/reference`) must use full paths; passing filenames alone will fail to compile.** Also do not run just `csc /target:winexe` without references — it will not compile.

Why the Tray config file is mandatory: when the PC boots before you sign in, Step 6's Boot scheduled task starts Tray first. In that S4U environment, Windows does not necessarily tell Tray where your user profile directory is, so Jupyter cannot find your password config file (`.jupyter\jupyter_server_config.json`), resulting in Tray and Jupyter running while password login fails. Writing your user profile path into `<MuseForWindows>\MuseBridge\Tray\MuseBridgeTray.settings.json` during installation solves this — because you are signed in during installation, `$env:USERPROFILE` is guaranteed to be right.

The `Get-Content` command prints the file contents (`ConvertTo-Json` outputs multi-line indented JSON, not a single line), which should contain `"UserProfile": "C:\\Users\\<your-username>"` (with your own username). **Do not type the JSON by hand** — `ConvertTo-Json` handles backslash escaping automatically, whereas typing by hand can easily miss a `\` and break the file.

**Full mode:** by default Jupyter's root directory (`RootDir`) is `C:\`. If you want to narrow Jupyter's file browser and Contents API to your Windows user directory or a specific folder, add `"RootDir": "C:\\Users\\<your-username>"` (or `"C:\\your-folder"`) to `MuseBridgeTray.settings.json`—note that this shortens Muse's reach through Jupyter's file tree/Contents API, while kernel code still runs with Windows process permissions (`RootDir` is not a filesystem jail). (`Mode` absent defaults to `"full"` so existing installs are unchanged — which is why the sandbox block above writes `Mode` explicitly; never delete that key from a sandbox install's settings.)

**Sandbox mode:** Tray locks Jupyter's served root to `SandboxDir` (written above as `<MuseForWindows>\workspace`) whatever `RootDir` says. To use a different workspace folder, change the `SandboxDir` value in the sandbox block before pasting it, and create that folder instead of `<MuseForWindows>\workspace`.

### (b) What success looks like

- Compilation finishes with no error messages and `Test-Path "$MuseRoot\MuseBridge\Tray\MuseBridgeTray.exe"` prints `True`.
- The config file `<MuseForWindows>\MuseBridge\Tray\MuseBridgeTray.settings.json` exists, `UserProfile` points to your user profile folder (`C:\Users\<your-username>`), and `Mode` matches your chosen mode (`"full"` or `"sandbox"`). In sandbox mode, `<MuseForWindows>\workspace` (or your custom `SandboxDir`) also exists as a directory. Verify this from the JSON output printed by `Get-Content` above.

### (c) Common failures and fixes

- **`csc.exe` not found:** Check whether `C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe` exists. If the system lacks .NET Framework 4.x, install .NET Framework 4.8 Runtime (or enable .NET Framework 4.8 in "Turn Windows features on or off") and re-run this step.
- **Compile error says an assembly cannot be found:** Usually one of the `/reference` paths was mistyped or omitted. Paste the entire command above again verbatim without removing any references.
- **Overwrite failed (file is locked) when recompiling over an existing `MuseBridgeTray.exe`:** Tray is currently running; exit it first before overwriting it. Right-click the Tray icon and choose `"Exit (stop Jupyter & Tailscale)"` and confirm: this stops Jupyter, writes `user_stopped.flag` (so the watchdog and auto-recovery will not bring it back), and runs `tailscale down` (which also disconnects other Tailscale work on this PC until Tray is restarted). If you run `Stop-Process -Force` directly without writing that flag, the watchdog may restart Tray mid-compile and lock the file again. Wait a few seconds after exiting, then re-run the `csc.exe` compile command and restart Tray via `MuseBridge-Login` or by double-clicking `RunLocalMuse.bat` in the MuseForWindows folder root. (When updating to a newer version in the future, you do not need to rewrite the config file — `UserProfile` does not change unless you switched Windows accounts.)
- **Jupyter password login fails after pre-login boot:** First check whether `<MuseForWindows>\MuseBridge\Tray\MuseBridgeTray.settings.json` is still there and whether `UserProfile` inside it is your user profile folder (check with `Get-Content`). If it is missing or wrong, repair it while interactively signed in by reading the existing JSON and updating **only** the `UserProfile` key (preserving `Mode`, `SandboxDir`, `RootDir`, `HasBootTask`, `Port`, etc. — do not re-run the create-from-scratch command over an existing file, and **do not type the JSON by hand**): `$p = "$MuseRoot\MuseBridge\Tray\MuseBridgeTray.settings.json"; $s = if (Test-Path $p) { (Get-Content $p -Raw -Encoding UTF8).TrimStart([char]0xFEFF) | ConvertFrom-Json } else { [pscustomobject]@{} }; $s | Add-Member -NotePropertyName UserProfile -NotePropertyValue $env:USERPROFILE -Force; $s | ConvertTo-Json | Set-Content $p -Encoding utf8`, then restart Tray.

### (d) Re-running after a failure

After fixing, re-run **Step 5**. `Test-Path` must print `True` and `UserProfile` in the config file must be your user profile folder before moving to Step 6.

---

## Step 6: Create three scheduled tasks (requires administrator PowerShell)

> **This step must be run in an administrator PowerShell.** Creating pre-login scheduled tasks will fail in a regular PowerShell.

### (a) Commands

First set `$MuseRoot` and `$TrayExe` in your administrator PowerShell window, then paste the three groups of commands in order (each group re-sets `$MuseRoot`/`$TrayExe`, so re-running a single group in a fresh window also works). If you chose `"HasBootTask": false` (skip pre-login boot), skip the second group (`MuseBridge-Boot`) entirely. **All three scheduled tasks must include `-Settings`**: without it, Windows defaults to "do not start on battery, stop if switching to battery, and kill long-running tasks after 72 hours" — meaning Tray will not start when a laptop is on battery, and the Boot long-running task gets killed every three days (the watchdog will rescue it, but anything running mid-task cannot be rescued). **Note: the time limit must be written as `([TimeSpan]::Zero)`; writing `(TimeSpan.Zero)` causes an error** (PowerShell does not recognize that syntax, verified in testing), so do not omit the square brackets.

**Paste exactly one of the two sets below — the one for the mode you chose above. Each set is complete as written; do not edit the `-RunLevel` word by hand.** The full-mode set registers all three tasks at `-RunLevel Highest`; the sandbox set registers all three at `-RunLevel Limited`. `check-all` verifies the run level matches the recorded `Mode`, but it cannot tell which mode you originally chose — pasting the wrong set is only caught by the verification in (b) below, so check `RunLevel` there against your chosen mode.

#### Full mode (`-RunLevel Highest`)

First group: Start Tray 30 seconds after sign-in (MuseBridge-Login, `-RunLevel Highest`):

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

Second group: Start Jupyter headless at boot before sign-in (MuseBridge-Boot, `-RunLevel Highest`):

```powershell
$MuseRoot = "C:\MuseForWindows"   # or "$env:USERPROFILE\MuseForWindows"
$TrayExe = "$MuseRoot\MuseBridge\Tray\MuseBridgeTray.exe"
$actionBoot = New-ScheduledTaskAction -Execute $TrayExe -Argument "--headless"
$triggerBoot = New-ScheduledTaskTrigger -AtStartup
$principalBoot = New-ScheduledTaskPrincipal -UserId $env:USERNAME -LogonType S4U -RunLevel Highest
$settingsBoot = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit ([TimeSpan]::Zero)
Register-ScheduledTask -TaskName "MuseBridge-Boot" -Action $actionBoot -Trigger $triggerBoot -Principal $principalBoot -Settings $settingsBoot -Force
```

Third group: Watchdog checks the Tray heartbeat every minute (MuseBridge-Watchdog, `-RunLevel Highest`):

```powershell
$MuseRoot = "C:\MuseForWindows"   # or "$env:USERPROFILE\MuseForWindows"
$TrayExe = "$MuseRoot\MuseBridge\Tray\MuseBridgeTray.exe"
$actionWatchdog = New-ScheduledTaskAction -Execute $TrayExe -Argument "--watchdog"
$triggerWatchdog = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes 1)
$principalWatchdog = New-ScheduledTaskPrincipal -UserId $env:USERNAME -LogonType S4U -RunLevel Highest
$settingsWatchdog = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit ([TimeSpan]::Zero)
Register-ScheduledTask -TaskName "MuseBridge-Watchdog" -Action $actionWatchdog -Trigger $triggerWatchdog -Principal $principalWatchdog -Settings $settingsWatchdog -Force
```

#### Sandbox mode (`-RunLevel Limited`)

First group: Start Tray 30 seconds after sign-in (MuseBridge-Login, `-RunLevel Limited`):

```powershell
$MuseRoot = "$env:USERPROFILE\MuseForWindows"   # or "C:\MuseForWindows"
$TrayExe = "$MuseRoot\MuseBridge\Tray\MuseBridgeTray.exe"
$action = New-ScheduledTaskAction -Execute $TrayExe
$trigger = New-ScheduledTaskTrigger -AtLogOn
$trigger.Delay = "PT30S"
$principal = New-ScheduledTaskPrincipal -UserId $env:USERNAME -LogonType Interactive -RunLevel Limited
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit ([TimeSpan]::Zero)
Register-ScheduledTask -TaskName "MuseBridge-Login" -Action $action -Trigger $trigger -Principal $principal -Settings $settings -Force
```

Second group: Start Jupyter headless at boot before sign-in (MuseBridge-Boot, `-RunLevel Limited`):

```powershell
$MuseRoot = "$env:USERPROFILE\MuseForWindows"   # or "C:\MuseForWindows"
$TrayExe = "$MuseRoot\MuseBridge\Tray\MuseBridgeTray.exe"
$actionBoot = New-ScheduledTaskAction -Execute $TrayExe -Argument "--headless"
$triggerBoot = New-ScheduledTaskTrigger -AtStartup
$principalBoot = New-ScheduledTaskPrincipal -UserId $env:USERNAME -LogonType S4U -RunLevel Limited
$settingsBoot = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit ([TimeSpan]::Zero)
Register-ScheduledTask -TaskName "MuseBridge-Boot" -Action $actionBoot -Trigger $triggerBoot -Principal $principalBoot -Settings $settingsBoot -Force
```

Third group: Watchdog checks the Tray heartbeat every minute (MuseBridge-Watchdog, `-RunLevel Limited`):

```powershell
$MuseRoot = "$env:USERPROFILE\MuseForWindows"   # or "C:\MuseForWindows"
$TrayExe = "$MuseRoot\MuseBridge\Tray\MuseBridgeTray.exe"
$actionWatchdog = New-ScheduledTaskAction -Execute $TrayExe -Argument "--watchdog"
$triggerWatchdog = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes 1)
$principalWatchdog = New-ScheduledTaskPrincipal -UserId $env:USERNAME -LogonType S4U -RunLevel Limited
$settingsWatchdog = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit ([TimeSpan]::Zero)
Register-ScheduledTask -TaskName "MuseBridge-Watchdog" -Action $actionWatchdog -Trigger $triggerWatchdog -Principal $principalWatchdog -Settings $settingsWatchdog -Force
```

The watchdog trigger is a one-time trigger with a 1-minute `RepetitionInterval` and no `RepetitionDuration`: omitting the duration means it repeats indefinitely (verified: the created trigger's `Repetition.Duration` is empty), so no intermediate placeholder task is needed. It uses the exact executable action (`$TrayExe --watchdog` — avoiding `schtasks /tr` path-quoting bugs if `$MuseRoot` contains spaces), the exact same `-Settings` as the two tasks above, and an S4U `-Principal` (matching MuseBridge-Boot): without S4U, the watchdog only runs after a user signs in, leaving nobody to rescue Boot if it crashes before sign-in.

### (b) What success looks like

All groups complete without errors (two groups if you skipped Boot with `"HasBootTask": false`). Next, verify that the scheduled tasks actually exist by pasting:

```powershell
schtasks /query /tn MuseBridge-Login
schtasks /query /tn MuseBridge-Boot
schtasks /query /tn MuseBridge-Watchdog
```

Each must print task information (task name, status, etc.); the `MuseBridge-Boot` query is expected to fail only if you skipped Boot with `"HasBootTask": false`. **If any other task cannot be found, creation failed** and the step is not complete. Next, verify that the settings on the scheduled tasks were actually changed (not left at Windows defaults) by pasting (drop `"MuseBridge-Boot",` from the list if you skipped Boot):

```powershell
Get-ScheduledTask -TaskName "MuseBridge-Login","MuseBridge-Boot","MuseBridge-Watchdog" | ForEach-Object { $_.TaskName + ": DisallowStartIfOnBatteries=" + $_.Settings.DisallowStartIfOnBatteries + " StopIfGoingOnBatteries=" + $_.Settings.StopIfGoingOnBatteries + " ExecutionTimeLimit=" + $_.Settings.ExecutionTimeLimit + " LogonType=" + $_.Principal.LogonType + " RunLevel=" + $_.Principal.RunLevel }
```

Every line must show `DisallowStartIfOnBatteries=False StopIfGoingOnBatteries=False ExecutionTimeLimit=PT0S` plus the `RunLevel` matching your chosen mode (`RunLevel=Highest` in full mode, `RunLevel=Limited` in sandbox mode), and the MuseBridge-Boot (if created) and MuseBridge-Watchdog lines must also show `LogonType=S4U`. If you see `True`, `PT72H`, or the wrong `RunLevel`, that group's `-Settings` or `-Principal` did not get applied; if Boot/Watchdog does not show `S4U`, `-Principal` was not switched properly and it will not run before sign-in. Either way, the step is not complete.

### (c) Common failures and fixes

- **Error says insufficient permissions / access denied:** You are not using an administrator PowerShell. Close the current window, reopen PowerShell as administrator, and re-run this step.
- **Settings check shows a task still has default values (`DisallowStartIfOnBatteries=True` or `ExecutionTimeLimit=PT72H`):** That task's `-Settings` was not applied. Re-run that task's command group from this step (each group re-sets `$MuseRoot`/`$TrayExe`, so it works in a fresh administrator window) and check settings again. Note that you check `DisallowStartIfOnBatteries` (which must be `False`), not `AllowStartIfOnBatteries` (that property does not exist and always prints blank).
- **A scheduled task already exists (when re-running this step):** All three groups use `Register-ScheduledTask -Force`, which overwrites an existing task of the same name — no need to delete it first.
- **`schtasks /query` cannot find a task you just created:** The creation command may have failed silently. Re-run that task's command group and query again; if it still cannot be found, verify you are running as administrator and that `<MuseForWindows>\MuseBridge\Tray\MuseBridgeTray.exe` exists (the Step 5 verification).
- **Tray does not start automatically after reboot:** First confirm the scheduled tasks exist (see (b) of this section; Boot only if you did not set `"HasBootTask": false`); then check whether the exe from Step 5 is in `<MuseForWindows>\MuseBridge\Tray\` and whether the manual fallback file from Step 8 can launch Tray.

### (d) Re-running after a failure

After fixing, re-run **Step 6** (you can re-run just the failed group — each group re-sets `$MuseRoot`/`$TrayExe` — as long as the `schtasks /query` checks pass and the tasks' settings checks show `DisallowStartIfOnBatteries=False StopIfGoingOnBatteries=False ExecutionTimeLimit=PT0S`). The required scheduled tasks (all three, or Login + Watchdog with `"HasBootTask": false`) must be present with the right settings before moving to Step 7.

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

## Step 8: Create `RunLocalMuse.bat` in the MuseForWindows folder

### (a) Commands

Create a new file named `RunLocalMuse.bat` in the **root of your MuseForWindows folder** (for example `C:\MuseForWindows\RunLocalMuse.bat`, next to `MuseBridge\` and `jupyter-env\` — not on the Desktop) with the contents below. The file finds its own folder (`%~dp0`), so there is no path line to edit wherever you placed `MuseForWindows`. Paste into Notepad and save; choose encoding "UTF-8 (without BOM)" and CRLF line endings. **Do not save as UTF-8 with BOM**: Windows Notepad's default UTF-8 includes a BOM, which causes `cmd.exe` to fail on the first line `@echo off`. If Notepad does not offer a no-BOM option, use VS Code / Notepad++ with UTF-8 without BOM, or write the file from PowerShell with the `WriteAllText` snippet after the bat contents below — Muse cannot write it for you at this point, because the bridge is not connected yet.

Double-clicking `RunLocalMuse.bat` opens a visible window with a progress bar that shows what it is doing step by step: checking Tailscale, starting Tray and Jupyter (reading `Mode` from `MuseBridgeTray.settings.json`—in full mode, launching non-elevated from File Explorer shows a UAC prompt, click **Yes**; in sandbox mode, it launches Tray directly without administrator privileges and no UAC prompt), waiting for Tailscale to connect, waiting for Jupyter (reading any custom `Port` from `MuseBridgeTray.settings.json`, default `8888`), and checking the channel link. When it says **Done**, close the window; the headless setup and channel link stay ready and Muse works headless from there. This file does **not** run `call-init`; that is done by Muse in chat.

```bat
@echo off
chcp 65001 >nul
setlocal
rem RunLocalMuse.bat lives in the MuseForWindows folder root.
rem Double-click it to bring the local bridge up: it shows a progress bar
rem and what it is doing, step by step. When it says Done, close the window;
rem the headless setup and channel link stay ready for Muse.
rem This file does NOT run call-init; that is done by Muse in chat.
set "MUSE_ROOT=%~dp0"
if "%MUSE_ROOT:~-1%"=="\" set "MUSE_ROOT=%MUSE_ROOT:~0,-1%"
title RunLocalMuse - starting local Muse bridge
echo ============================================
echo  RunLocalMuse
echo  Starting the local Muse bridge on this PC.
echo ============================================
echo.
call :progress 1 "Checking Tailscale..."
set "TS_EXE="
for /f "usebackq delims=" %%i in (`powershell -NoProfile -Command "$c = Get-Command tailscale -ErrorAction SilentlyContinue; if ($c) { $c.Source } elseif (Test-Path 'C:\Program Files\Tailscale\tailscale.exe') { 'C:\Program Files\Tailscale\tailscale.exe' }" 2^>nul`) do set "TS_EXE=%%i"
if "%TS_EXE%"=="" (
    echo [ERROR] Tailscale was not found. Install and sign in to Tailscale first, then run this file again.
    pause
    exit /b 1
)
set "TS_STATE="
for /f "usebackq delims=" %%i in (`powershell -NoProfile -Command "try { (& $env:TS_EXE status --json 2>$null | ConvertFrom-Json).BackendState } catch { '' }" 2^>nul`) do set "TS_STATE=%%i"
if /i "%TS_STATE%"=="NeedsLogin" (
    echo [ERROR] Tailscale needs sign-in (or key expired^). Open Tailscale and sign in first, then run this file again.
    pause
    exit /b 1
)
if /i not "%TS_STATE%"=="Running" (
    powershell -NoProfile -Command "$p = Start-Process -FilePath $env:TS_EXE -ArgumentList 'up' -PassThru -WindowStyle Hidden; if (-not $p.WaitForExit(15000)) { try { $p.Kill() } catch {} }" >nul 2>&1
)
call :progress 2 "Starting Tray and Jupyter..."
if not exist "%MUSE_ROOT%\MuseBridge\Tray\MuseBridgeTray.exe" (
    echo [ERROR] MuseBridgeTray.exe was not found in %MUSE_ROOT%\MuseBridge\Tray\. Complete Step 5 first.
    pause
    exit /b 1
)
set "M_MODE=full"
for /f "usebackq delims=" %%i in (`powershell -NoProfile -Command "$p = Join-Path $env:MUSE_ROOT 'MuseBridge\Tray\MuseBridgeTray.settings.json'; if (Test-Path -LiteralPath $p) { try { $m = ((Get-Content -LiteralPath $p -Raw -Encoding UTF8).TrimStart([char]0xFEFF) | ConvertFrom-Json).Mode; if ($m -is [string] -and $m.Trim().ToLower() -eq 'sandbox') { 'sandbox' } } catch {} }" 2^>nul`) do set "M_MODE=%%i"
tasklist /FI "IMAGENAME eq MuseBridgeTray.exe" 2>nul | find /I "MuseBridgeTray.exe" >nul
if not errorlevel 1 (
    echo Tray is already running.
) else (
    schtasks /run /tn "MuseBridge-Login" >nul 2>&1
    if errorlevel 1 (
        if /i "%M_MODE%"=="sandbox" (
            echo Sandbox mode: launching Tray directly without administrator privileges...
            powershell -NoProfile -Command "try { Start-Process -FilePath (Join-Path $env:MUSE_ROOT 'MuseBridge\Tray\MuseBridgeTray.exe') -ErrorAction Stop } catch { exit 1 }" >nul 2>&1
            if errorlevel 1 (
                echo [ERROR] Could not start Tray in sandbox mode. Check permissions on %MUSE_ROOT%\MuseBridge\Tray\MuseBridgeTray.exe.
                pause
                exit /b 1
            )
        ) else (
            echo Scheduled task requires elevation; launching Tray directly (click Yes on the UAC prompt^)...
            powershell -NoProfile -Command "try { Start-Process -FilePath (Join-Path $env:MUSE_ROOT 'MuseBridge\Tray\MuseBridgeTray.exe') -Verb RunAs -ErrorAction Stop } catch { exit 1 }" >nul 2>&1
            if errorlevel 1 (
                echo [ERROR] Could not start Tray (UAC prompt cancelled or access denied^). Click Yes on the prompt and try again.
                pause
                exit /b 1
            )
        )
    )
)
call :progress 3 "Waiting for Tailscale to connect..."
set /a TS_TRIES=0
:ts_wait
powershell -NoProfile -Command "try { if ((& $env:TS_EXE status --json 2>$null | ConvertFrom-Json).Self.Online -eq $true) { exit 0 } else { exit 1 } } catch { exit 1 }" >nul 2>&1
if not errorlevel 1 goto ts_ok
set /a TS_TRIES+=1
if %TS_TRIES% GEQ 20 (
    echo [ERROR] Timed out waiting for Tailscale. Check your network, confirm Tailscale shows Connected, then run this file again.
    pause
    exit /b 1
)
timeout /t 3 /nobreak >nul
goto ts_wait
:ts_ok
set "TS_IP="
for /f "usebackq delims=" %%i in (`powershell -NoProfile -Command "$ip = & $env:TS_EXE ip -4 2>$null | Select-Object -First 1; if ($ip) { $ip.Trim() }" 2^>nul`) do set "TS_IP=%%i"
if "%TS_IP%"=="" (
    echo [ERROR] Could not get the Tailscale IP. Jupyter binds only to the Tailscale IP, not 127.0.0.1, so there is no local fallback address.
    pause
    exit /b 1
)
set "J_PORT=8888"
for /f "usebackq delims=" %%i in (`powershell -NoProfile -Command "$p = Join-Path $env:MUSE_ROOT 'MuseBridge\Tray\MuseBridgeTray.settings.json'; if (Test-Path -LiteralPath $p) { try { $v = ((Get-Content -LiteralPath $p -Raw -Encoding UTF8).TrimStart([char]0xFEFF) | ConvertFrom-Json).Port; if (($v -is [int] -or $v -is [long]) -and $v -ge 1 -and $v -le 65535) { $v } } catch {} }" 2^>nul`) do set "J_PORT=%%i"
echo Tailscale connected: %TS_IP% (port %J_PORT%)
call :progress 4 "Waiting for Jupyter to be ready..."
set /a J_TRIES=0
:j_wait
powershell -NoProfile -Command "try { if ((Invoke-WebRequest -Uri ('http://' + $env:TS_IP + ':' + $env:J_PORT + '/login') -UseBasicParsing -TimeoutSec 3).StatusCode -eq 200) { exit 0 } else { exit 1 } } catch { exit 1 }" >nul 2>&1
if not errorlevel 1 goto j_ok
set /a J_TRIES+=1
if %J_TRIES% GEQ 30 (
    echo [ERROR] Timed out waiting for Jupyter on port %J_PORT%. Check the Tray icon and log:
    echo   %MUSE_ROOT%\MuseBridge\Tray\tray.log
    pause
    exit /b 1
)
timeout /t 3 /nobreak >nul
goto j_wait
:j_ok
call :progress 5 "Checking the channel link..."
powershell -NoProfile -Command "try { $t = Get-Process -Name 'MuseBridgeTray' -ErrorAction SilentlyContinue; if (-not $t) { exit 1 }; $r = Invoke-WebRequest -Uri ('http://' + $env:TS_IP + ':' + $env:J_PORT + '/login') -UseBasicParsing -TimeoutSec 5; if ($r.StatusCode -eq 200 -and ($r.Content -match '_xsrf|Jupyter' -or $r.Headers['Server'] -match 'Tornado')) { exit 0 } else { exit 1 } } catch { exit 1 }" >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Channel link check failed (Tray not running or Jupyter login page invalid^). Run this file again; if it keeps failing, ask Muse to run fix-bridge.
    pause
    exit /b 1
)
echo.
echo [####################] 100%%
echo Done. The headless setup and channel link are ready.
echo You can close this window now; Muse works headless from here.
pause
endlocal
exit /b 0

:progress
if %~1==1 echo [####----------------] 20%% %~2
if %~1==2 echo [########------------] 40%% %~2
if %~1==3 echo [############--------] 60%% %~2
if %~1==4 echo [################----] 80%% %~2
if %~1==5 echo [##################--] 90%% %~2
exit /b 0
```

PowerShell alternative that guarantees UTF-8 without BOM and CRLF (paste the bat contents above between the `@'` and `'@` markers; adjust `$MuseRoot` if your folder is elsewhere):

```powershell
$MuseRoot = "C:\MuseForWindows"   # or "$env:USERPROFILE\MuseForWindows"
$bat = @'
<paste the bat contents above here>
'@
[System.IO.File]::WriteAllText("$MuseRoot\RunLocalMuse.bat", ($bat -replace "`r?`n", "`r`n") + "`r`n", (New-Object System.Text.UTF8Encoding($false)))
```

Also, if an older version was installed previously, the Startup folder may still have an old startup shortcut (the old approach of running a black-window bat at startup has been retired), and the Desktop (including OneDrive-redirected Desktops) may still have the old `Start MuseBridge.bat` (or its legacy Chinese filename). Delete them:

```powershell
Remove-Item "$env:APPDATA\Microsoft\Windows\Start Menu\Programs\Startup\MuseBridge.lnk" -Force -ErrorAction SilentlyContinue
foreach ($n in "Start MuseBridge.bat","啟動 MuseBridge.bat") { Remove-Item (Join-Path ([Environment]::GetFolderPath("Desktop")) $n) -Force -ErrorAction SilentlyContinue }
```

(If those files do not exist, the commands above print no error and simply skip them.)

### (b) What success looks like

`RunLocalMuse.bat` sits in the root of your MuseForWindows folder. Double-click it once to verify: the progress bar walks through Tailscale, Tray/Jupyter, and the channel check, then shows **Done**; close the window. Tray also starts automatically after boot, so you do not need to click it every day — it is the manual start/repair entry when the Tray icon is missing or the bridge looks down. **Never put it in the Startup folder**, or an extra console window will open every time you boot.

### (c) Common failures and fixes

- **Garbled text after double-clicking the bat, or an error on the very first line (near `@echo off`):** The file encoding or line endings are wrong. Re-save it in Notepad with encoding set to "UTF-8 (without BOM)" and CRLF line endings. UTF-8 with BOM causes `cmd.exe` to error on the first line; if Notepad does not have a no-BOM option, save with VS Code or Notepad++, or use the PowerShell `WriteAllText` snippet in (a) (Muse cannot write the file yet — the bridge connects only after Step 10).
- **The bat stops at "Checking Tailscale" or times out waiting for Tailscale:** Check Step 2 to make sure Tailscale is installed, signed in, and shows Connected, then run the bat again.
- **The bat stops with `[ERROR] Could not get the Tailscale IP`:** Tailscale is not connected yet. Confirm Tailscale shows Connected, then re-run this file. Do not change the IP to `127.0.0.1` — Jupyter does not bind to that address, so changing it will never connect.
- **The bat times out waiting for Jupyter:** Check the Tray icon status in the bottom-right corner and `<MuseForWindows>\MuseBridge\Tray\tray.log`. Usually this means the Step 4 password wasn't set properly, the Step 5 exe is missing, or the Step 6 scheduled tasks weren't created. Go back and check the corresponding step rather than just re-running the bat.

### (d) Re-running after a failure

After fixing, re-run **Step 8** (just re-save / re-write the file). `RunLocalMuse.bat` must be in place in the MuseForWindows folder root before moving to Step 9.

---

## Step 9: Fill in `config.json` and hand over the password to Muse

### (a) Commands

Generate `jupyter\config.json` on your PC with PowerShell `ConvertTo-Json` — **do not hand-write the JSON in a text editor**: a Windows path typed with single backslashes (`C:\MuseForWindows\...`) is invalid JSON and fails parsing immediately, the same trap Step 5 warns about for the Tray settings file. This `config.json` on your PC is used by Step 10's `check-all.ps1` to verify local login, while Muse's workspace will also have its own `config.json` pointing to the password file path on Muse's side. Paste in PowerShell (replace `<tailscale-ip>` with your Step 2 IP, and adjust `$MuseRoot` / the password file path if yours differ):

```powershell
$MuseRoot = "C:\MuseForWindows"   # or "$env:USERPROFILE\MuseForWindows"
[ordered]@{
  host = "<tailscale-ip>"
  password_file = "$MuseRoot\MuseBridge\Tray\jupyter-password.txt"
  ports = @(8888)
} | ConvertTo-Json | Set-Content -Path "$MuseRoot\jupyter\config.json" -Encoding utf8
Get-Content "$MuseRoot\jupyter\config.json"
```

`ConvertTo-Json` escapes backslashes correctly for you. (`jupyter\config.example.json` shows the same shape for reference; do not edit it directly.) The fields mean:

- `host`: Enter the Tailscale IP (`100.x.x.x`, inside `100.64.0.0/10`) you noted in Step 2, or your PC's full Tailscale MagicDNS FQDN (`*.ts.net`) — do not leave the `<tailscale-ip>` placeholder. `jupyter/driver.py` and `scripts/check-all` enforce this allowlist and reject any other IP or hostname (such as LAN IPs, `127.0.0.1`, `localhost`, bare short hostnames, or public domains) before connecting or sending login data.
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

First start Tray (if the green MuseBridge icon is not already in the bottom-right corner) by pasting in an **administrator PowerShell** (running `schtasks /run` from a regular PowerShell typically fails with `ERROR: Access is denied`; Task Scheduler launches `MuseBridge-Login` at the `RunLevel` configured in Step 6—`Highest` in full mode, `Limited` in sandbox mode—or double-click `RunLocalMuse.bat`, which respects `Mode` and launches Tray non-elevated in sandbox mode):

```powershell
schtasks /run /tn "MuseBridge-Login"
```

Wait a few seconds until the Tray icon in the bottom-right corner turns **green**, then in PowerShell at your `MuseForWindows` root directory (`cd C:\MuseForWindows` or `cd "$env:USERPROFILE\MuseForWindows"`) paste (`check-all.ps1` automatically checks `MuseBridge\Tray` and `jupyter-env` inside that folder):

```powershell
powershell -ExecutionPolicy Bypass -NoProfile -File scripts\check-all.ps1
```

It checks five segments in order: Tailscale → Jupyter login → Tray (process, actual running Tray/Jupyter process privilege levels, scheduled tasks and `-Settings`/`RunLevel`, firewall rules, venv executables and native kernelspec, Tray files, install-folder ACL, watchdog heartbeat) → kernel count → agy CLI. Each segment prints PASS / FAIL / SKIP, followed by a Summary at the end.

### (b) What success looks like

At the end it prints:

```text
Result: PASS - all segments ok.
```

Or, if you did not install the optional `agy` CLI:

```text
Result: PASS (with skipped segment(s): agy CLI) - not every segment ran.
```

Setup is complete when all four bridge segments (`Tailscale`, `Jupyter`, `Tray`, `Kernels`) print `PASS` and `agy CLI` prints either `PASS` or `SKIP` (optional). **If any single segment is FAIL, or any bridge segment is SKIP, installation is not complete**, even if all other segments passed.

### (c) Common failures and fixes

- **`Config not found`, or `host` / `password_file` is still a placeholder:** Go back to Step 9: `jupyter\config.json` has not been created or completed.
- **Tailscale segment FAIL:** Go back to Step 2 (Tailscale not connected) or Step 7 (blocked by firewall).
- **Jupyter segment FAIL:** Go back to Step 4 (password or hash location) or Step 3 (JupyterLab not installed properly).
- **Tray segment FAIL:** Depending on which item the FAIL message mentions, go back to Step 3 (incomplete venv or kernelspec pointing outside), Step 5 (exe missing from `<MuseForWindows>\MuseBridge\Tray\`, invalid `Mode`, or missing `SandboxDir` directory in sandbox mode), Step 6 (missing scheduled task, wrong `-Settings`/`RunLevel` for `Mode`, or Tray/Jupyter running elevated in sandbox mode—exit Tray, fix Step 6 to `-RunLevel Limited`, and restart non-elevated), Step 7 (missing firewall rule), or the **Install-folder permissions** failure route below if an unexpected write grant (such as Everyone, Users, or Authenticated Users) is reported.
- **A non-`agy` segment prints SKIP:** When running `check-all.ps1` on a Windows PC, if the `Jupyter` segment fails, the `Kernels` segment prints `SKIP`; when running `check-all.py` on a non-Windows machine (run with `python scripts/check-all.py`, or `py scripts/check-all.py` on Windows), the `Tailscale`, `Tray`, and `agy CLI` segments print `SKIP`. Any skipped **bridge** segment (`Tailscale`, `Jupyter`, `Tray`, `Kernels`) was not verified and must be verified on the Windows PC.
- **`agy CLI` segment SKIP (optional — bridge still complete):** `agy` is not installed; the optional `agy` dispatch channel stays disabled and bridge setup is still complete. If you want the `agy` channel later, install it following the "Antigravity CLI (`agy`)" item under Prerequisites / inputs (`irm https://antigravity.google/cli/install.ps1 | iex`, then run `agy --version` to verify) and re-run `call-init`. If `agy CLI` prints **FAIL** (`agy` is installed but `--help` failed) or task dispatch fails due to an expired login, re-sign in via `agy login --no-browser` or interactively on the PC (see [docs/call-agy.md](call-agy.md)).
- **Kernel count exceeds limit (`Kernels` segment FAIL):** By default, having more than 10 kernels reports **FAIL** (and prints a cleanup command). Preview first with `--dry-run`, verify that all long-running tasks have been moved to WMI, and then run `python jupyter/cleanup-kernels.py --i-confirm-long-tasks-are-wmi` to clean up (if only `py` works on your PC, replace `python` with `py`; see `docs/jupyter.md` for details).

### (d) Re-running after a failure

After fixing the step corresponding to the failing segment, re-run **Step 10**. Setup is not complete until it outputs `Result: PASS`.

---

## Once the acceptance check passes

- A round Tray icon appears in the bottom-right corner and turns **green** (green = Jupyter running, Tailscale connected).
- Double-clicking the Tray icon opens JupyterLab.
- Give your Muse the Tailscale IP (`100.x.x.x` from Step 2) and port `8888`, and Muse can connect using `config.json` from Step 9.
- After a reboot, Tray starts on its own (`MuseBridge-Boot` starts headless before sign-in; `MuseBridge-Login` starts the UI 30 seconds after sign-in), so you do not need to click `RunLocalMuse.bat` from Step 8.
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
- `<MuseForWindows>\RunLocalMuse.bat` (manual start script) and any legacy Desktop `Start MuseBridge.bat`
- `<MuseForWindows>\workspace` (if you used sandbox mode—only delete if the user confirms they do not need any files saved inside it)

Only run the following if the user says yes:

```powershell
$MuseRoot = "C:\MuseForWindows"   # or "$env:USERPROFILE\MuseForWindows"
Remove-Item "$MuseRoot\MuseBridge\Tray" -Recurse -Force -ErrorAction SilentlyContinue
Remove-Item "$MuseRoot\jupyter-env" -Recurse -Force -ErrorAction SilentlyContinue
Remove-Item "$MuseRoot\RunLocalMuse.bat" -Force -ErrorAction SilentlyContinue
foreach ($n in "Start MuseBridge.bat","啟動 MuseBridge.bat") { Remove-Item (Join-Path ([Environment]::GetFolderPath("Desktop")) $n) -Force -ErrorAction SilentlyContinue }
```

(The fourth command also removes the legacy Desktop launchers from older installs. To remove everything completely including the repo itself, delete the entire `$MuseRoot` folder with `Remove-Item $MuseRoot -Recurse -Force`, plus legacy `C:\MuseBridge` or `C:\jupyter-env` if cleaning up an older installation.)

If the user says no, remove only the program, scheduled tasks, and firewall rules, keeping the data above; if they reinstall later, Step 3 will detect the existing virtual environment and Step 5 will overwrite Tray.

---

## Self-check / acceptance (for Muse)

- [ ] Steps 1–10 are all complete, and (b) verification in every step passed.
- [ ] Step 10 `scripts/check-all.ps1` printed `Result: PASS - all segments ok.` (or `Result: PASS (with skipped segment(s): agy CLI) - not every segment ran.` when optional `agy` is not installed).
- [ ] The Tray icon is green, and double-clicking it opens JupyterLab.
- [ ] Tailscale keys on both devices are set to never expire (see [docs/tailscale.md](tailscale.md); the admin console shows Key expiry disabled).
- [ ] `jupyter\config.json` is not staged for commit (it contains your IP and password file path).

**Tailscale plan/admin fallback:** a personal free plan is usually enough; on an organization tailnet, device approval and key-expiry rules follow the admin's policy. If disabling key expiry is unavailable, record the expiry date and tell the user instead of working around the policy (see `docs/tailscale.md`).

## Extra failure routes (any step)

- **Destination folder already exists / clone fails:** If `git clone` says the destination already exists and is not empty, stop. Check whether that folder is already this repo (look for `docs/install-steps.md`). If it is, treat it as an upgrade, not a fresh install. Do not delete the folder to force the clone. If git is not installed, use the ZIP method instead of installing tools mid-setup without asking.
- **SmartScreen, Defender quarantine, or the tray exe disappears:** Open Windows Security > Virus & threat protection > Protection history. If the blocked item is `MuseBridgeTray.exe` built in Step 5 from this repo's source, restore that one item and re-run the failed step. Never turn off Defender, SmartScreen, or Smart App Control globally to get past the block. If Smart App Control blocks the unsigned exe with no "Run anyway", stop and tell the user; that is a managed/strict Windows setting, not something to bypass.
- **Scripts disabled and Bypass does not help:** Run `Get-ExecutionPolicy -List`. If `MachinePolicy` or `UserPolicy` has a value, Group Policy controls this PC. Stop and ask the user (or their admin); do not edit the registry to work around it. This project is for a personal PC.
- **Wrong account in the admin window:** Before Steps 4-6, run `whoami` in the administrator PowerShell and confirm it is the same account that is signed in to Windows. If the admin window belongs to a different account, profile paths, the password hash, settings, and scheduled tasks will land in the wrong profile. Stop and re-open PowerShell elevated as the signed-in user.
- **Python version:** Python 3.11 or newer is recommended (Python 3.9 is the minimum floor; 3.8 or older is too old). Older versions such as 3.9–3.10 can install an older JupyterLab whose config fields and behaviour differ from these steps; if version-related oddities appear on Python below 3.11, upgrade to Python 3.11+ and rebuild `jupyter-env` instead of patching around it.
- **pip SSL or network errors:** If pip reports `CERTIFICATE_VERIFY_FAILED`, first check the Windows clock is correct and whether the PC is behind a company/school proxy. Do not add `--trusted-host` as a first move; that disables certificate checking. If the error is no space or a path error, free space or use the `%USERPROFILE%` location, then re-run Step 3 only.
- **Tailscale says Connected but nothing connects:** Run `tailscale status` and `tailscale netcheck` on the PC. A device waiting for admin approval, the Tailscale service stopped/not Automatic, "allow incoming connections" off, another VPN conflicting, or UDP blocked (relay-only, very slow) each need a different fix. Do not reinstall Tailscale or re-run Step 2 blindly.
- **Firewall rules correct but still unreachable:** After Step 7, check `Get-NetConnectionProfile`. If the Tailscale adapter is classified Public, the Block-Public rule can block the tailnet too; set that network to Private, then continue. If a third-party firewall is installed, its rules also apply; check there before changing these three rules.
- **Fixing settings without wiping them:** When repairing `UserProfile` or any key in `MuseBridgeTray.settings.json`, read the existing JSON, change only that key, and write it back. Re-running the create-from-scratch command wipes `Mode`, `SandboxDir`, `RootDir`, `HasBootTask`, and `Port`.
- **Task exists but never ran:** Check `Get-ScheduledTaskInfo` (LastRunTime / LastTaskResult) before re-running Step 6. To test boot autostart, use Restart, not shutdown-then-power-on; Fast Startup can skip the full boot path.
- **Port 8888 already in use:** Find the owner first, for example `Get-NetTCPConnection -LocalPort 8888`. If it is an old Jupyter from this project, stop that. If it is another program, stop and ask the user; changing the port means changing Tray settings, firewall rules, and both config files together. Never kill an unknown PID just to free the port.
- **Password correct but login still fails:** Check in order: the password file is exactly one line with no BOM and no trailing spaces; the password hash is in the profile Tray actually reads; `jupyter_server_config.py` and `.json` are not both present overriding each other. Only reset the password after those checks.
- **Upgrading:** Use the `update-all` skill (`skills/update-all/SKILL.md`), or manually back up `MuseBridge\Tray\` settings, `jupyter\config.json`, and `RunLocalMuse.bat` first, stop Tray with its Exit menu if recompiling `MuseBridgeTray.exe`, update repo files (and sync `RunLocalMuse.bat` UTF-8 without BOM + CRLF / remove any legacy Desktop bat per Step 8), recompile Tray (Step 5) if `MuseBridgeTray.cs` changed, and run Step 10. If `git pull` says local changes would be overwritten, stop and ask; do not discard changes with `git restore` to force the pull. If the upgrade fails, restore the backup instead of improvising.
- **Moving the folder or renaming the Windows account:** Moving the folder requires rebuilding the Python venv (Step 3, because Windows venv wrappers and kernelspec embed absolute paths) and rewriting settings, scheduled tasks, and config (Steps 5, 6, and 9); `RunLocalMuse.bat` finds its own folder via `%~dp0`, so Step 8 needs no path edit.
- **Second PC:** Each PC gets its own IP and password. On Muse's side keep the second PC's `config.json` and password file under different names/folder so they do not overwrite the first PC's.
- **Local check-all PASS but Muse cannot connect:** Check Muse's own copies first (its `config.json`, password file, and that `websocket-client` is installed on Muse's side). Do not change PC settings that just passed.
- **ARM64 Windows:** Stop and confirm the `csc.exe` path and Python architecture on that machine before following x64 paths. Do not force the x64 commands.

- **Install-folder permissions (privilege-escalation surface):** In full mode, the scheduled tasks run with highest privileges and execute files inside the install folder (`MuseBridgeTray.exe`, the `jupyter-env` venv, settings); in sandbox mode they run Limited as your user, where write access still lets another process run code as your user at the next task start. Anyone or any low-integrity process that can write those files could get code run at the next task start. This is inherent to the single-folder design; `scripts/check-all` automatically checks the install-folder ACL (failing if unexpected principals such as Everyone, Users, or Authenticated Users have write/modify access, while allowing your own account, Administrators, SYSTEM, and standard Windows inherited read-only / TrustedInstaller / InheritOnly CREATOR OWNER entries). You can also inspect manually in PowerShell with `icacls "<MuseForWindows>"` and `icacls "<MuseForWindows>\MuseBridge\Tray"` and remove any broad write grants (unless you deliberately added them). Do not install into a folder shared with other users. Re-check after moving the folder or restoring from backup, since ACLs may not survive the copy.

### Complete removal checklist

Removing the PC side does not remove everything. For a full removal also: delete the password file and `config.json` copies on Muse's side; reset or delete the Jupyter password hash under the user profile's `.jupyter` folder; remove the device from the Tailscale admin console (uninstalling locally does not remove the tailnet device record); and ask the user before removing Python or Tailscale themselves, since other work may use them. If the folder will not delete because files are locked, find the locking process first instead of force-deleting.
