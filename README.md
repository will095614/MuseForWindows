# MuseForWindows

*Built with Muse, Gemini 4 Neon xhigh, and Orchestrator Neon* (build credit only, not a recommended model setting; your available models are recorded by `call-init`)

> **Using this with Muse?** Paste this repo's URL (or upload the ZIP) to your Muse. **If you are Muse**, read the entry guide and global rules in [docs/muse-guide.md](docs/muse-guide.md) first before starting setup or running any workflow.

![Muse, on your Windows PC — ask from your phone, Muse does the work on your PC](docs/images/how-it-works.png)

*Phone status bar in the image above: "Every iPhone Status Bar / Indicator" by Anashkin Andrey (Figma Community), licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).*

## What is MuseForWindows?

MuseForWindows lets your cloud Muse securely connect to a local JupyterLab instance on your Windows PC over Tailscale so it can read/write files, run commands, and help you automate work on your machine.

- **Single channel:** Muse connects only to JupyterLab on your Windows PC over an encrypted Tailscale tunnel.
- **Direct local work:** Small scripts, file edits, and shell commands are run directly and **headless** by Muse through local Jupyter without popping up PowerShell windows on your desktop or burning separate coding quotas.
- **Separate AI quota pools:** Coding tasks the user chooses to dispatch go to local `agy -p`, simple/vision questions to web Gemini, and pure text conversations to AI Studio Playground—never mixed together. Muse does not judge task difficulty; whether a task goes to agy is the user's call, based on the output quality they want.
- **Setup takes ~20–30 minutes at your Windows PC:** A phone can only view instructions and cannot perform installation.

## Looking for the newer `.exe` installer? (`MuseForWindows` vs. `MuseUnleashed`)

This repository (`MuseForWindows`) is preserved as the original **guide-first, source-only** edition. If you prefer a guided Windows Setup Wizard instead of running manual PowerShell steps, check out the newer companion repository **[MuseUnleashed](https://github.com/will095614/MuseUnleashed)** (`MuseUnleashed-Setup.exe`). Both connect Muse over Tailscale to a local JupyterLab helper on your Windows PC, and both work with web, mobile, or desktop Muse:

| Area | `MuseForWindows` (this repo — guide-first) | `MuseUnleashed` (newer installer & Companion App) |
|---|---|---|
| **Best for** | People who like reading docs and running every PowerShell command themselves with Muse walking them through | Everyday users who want a guided app that installs, checks, pairs, and repairs cleanly in minutes |
| **How you install** | No `.exe` installer — download/clone the repo and follow 10 manual steps guided by Muse (~20–30 minutes) | Run **`MuseUnleashed-Setup.exe`** (English & Traditional Chinese wizard; checks official digital signatures before installing missing Python or Tailscale). Source-only backup script `scripts/install-fallback.bat` is also included |
| **If setup stops midway** | Note which step failed and ask Muse to help fix and re-run that PowerShell command | Saves your progress automatically after each step (no passwords stored). Re-opening Setup detects the pause and lets you **Resume** right where you stopped — even jumping straight back to pairing — or **Change settings & reinstall from scratch** |
| **Web / mobile / desktop Muse** | Connects cloud Muse over Tailscale (no dependency on the desktop app) | Official Meta Muse Windows app is explicitly **optional** — web and mobile Muse work completely without taking extra `C:` drive space, and the desktop app coexists smoothly if installed |
| **Connecting your PC to Muse** | Manual password/file handoff following the chat guide | Built-in **one-time PC-approved pairing**: paste a password-free message into Muse, match the 6-character code on both screens, and click **Approve & Connect Once** (includes **Refresh Code**, auto-close after one delivery, and file-attachment fallback) |
| **Daily system tray tool** | Compact system tray icon with right-click menu plus a separate browser tutorial | Fixed-size 5-tab **MuseUnleashed Companion App** (Overview, Check & Repair, Connect / Re-pair, Searchable Masked Logs, Guide & About). Closing the window hides it to the tray without stopping your connection |
| **Health checks & repair** | Run `scripts/check-all.ps1` or ask Muse to follow the `fix-bridge` skill | Built-in **Check & Repair** tab with visual 6-segment results, one-click local repair, safe idle-kernel cleanup, and secret-free diagnostic copy (`fix-bridge` is retired into the app) |
| **Updating & changing settings** | Paste the repo link in chat and run `update-all` | Re-run `MuseUnleashed-Setup.exe` anytime to **Update**, **Repair**, **Connect / Re-pair**, **Switch Mode**, **Reset Password**, **Reinstall from scratch**, or **Uninstall** (with external backup and automatic rollback if an update fails) |
| **Password & settings isolation** | Uses your setup password file; older layouts could share `~/.jupyter` settings | Automatically generates a locked 36-character random password stored with strict NTFS permissions outside your workspace, isolates Jupyter settings inside `MuseBridge\JupyterConfig` (never touches `~/.jupyter`), and keeps your existing password during updates and repairs |
| **Standard (Sandbox) vs. Full mode** | Both Full (admin) and Sandbox (non-admin) supported; neither is a full OS jail since code runs as your Windows user | Same honest boundary, plus explicit mode choice on first run (never pre-selected), `SandboxContentsManager` blocking symlink/NTFS-junction escapes, and full permission cleanup whenever you switch modes |
| **Optional Google tools** | `agy`, web Gemini, and AI Studio are woven into the main README, docs, and skills | Separated into an **Optional Google Pack** — the core Windows bridge has zero Google dependency, and Muse asks **once** after pairing whether you want any optional channels |
| **Pasting only the repo link in Muse** | Muse reads the guides and walks you through the full manual setup list in chat | Muse replies briefly (2–4 plain sentences) confirming it is ready and simply waits for you to paste the pairing message once Setup reaches **"Connect Your Muse"** |
| **Releases & upgrading** | Source code and docs only (no prebuilt `.exe` binaries) | GitHub Actions builds `MuseUnleashed-Setup.exe` automatically on every push with `SHA256SUMS.txt` and `build-info.json`. Existing `MuseForWindows` installs upgrade **in place** without moving your folder |

**Which one should I pick?**
- **New user?** Try **[MuseUnleashed](https://github.com/will095614/MuseUnleashed)** for the guided `.exe` Setup Wizard and 5-tab Companion App.
- **Already using `MuseForWindows`?** Keep going if it works well for you, or run `MuseUnleashed-Setup.exe` anytime to upgrade in place without moving your folder or resetting your password.
- **Prefer inspecting and running every step manually from source?** Stay right here and follow **Getting started** below.

## Local folder structure

Everything on your Windows PC lives inside **one** top-level `MuseForWindows` folder—by default `C:\MuseForWindows`, or `%USERPROFILE%\MuseForWindows` if you prefer a per-user install without adding folders to `C:\`. There are no scattered `C:\MuseBridge` or `C:\jupyter-env` folders.

```text
<MuseForWindows>/                  (default C:\MuseForWindows, or %USERPROFILE%\MuseForWindows)
├── MuseBridge/                    Bridge source & end-user tutorial
│   ├── MuseBridgeTray.cs          Tray + watchdog C# source (compiled locally)
│   ├── MuseBridge-Tutorial.html   Browser-friendly tutorial
│   └── Tray/                      (gitignored) Tray runtime: MuseBridgeTray.exe, settings, logs, flags
├── jupyter-env/                   (gitignored) Isolated Python venv + JupyterLab
├── jupyter/
│   ├── driver.py                  Login / Contents API client used by Muse
│   ├── kernel.py                  Kernel execution client (headless rules apply)
│   ├── wmi-run.ps1                Detached WMI long-task launcher + status file
│   ├── cleanup-kernels.py         Fallback idle-kernel sweep (preview with --dry-run)
│   ├── config.example.json
│   └── config.json                (gitignored) Local Tailscale IP & password file path
├── examples/                      Optional extras (e.g. disk-cleanup.md)
├── docs/                          Technical docs, install steps, and Muse's operating guide
├── scripts/                       Health check and repo check scripts (check-all.ps1 / check-all.py / check-docs.py)
├── skills/                        Skills Muse follows for routing, setup, and repair
├── workspace/                     (gitignored) Default Jupyter root when using sandbox mode
└── RunLocalMuse.bat               (gitignored) Visible manual start & channel check (no call-init)
```

## How it works

![Architecture: Muse chat and Muse cloud VM connect through Tailscale to your Windows PC and JupyterLab](docs/images/architecture.png)

```text
┌─────────────────┐      Tailscale      ┌─────────────────────────────┐
│  Muse           │ ◄─────────────────► │  Your Windows PC            │
│  (Cloud)        │  encrypted tunnel   │                             │
│                 │                     │  ┌───────────────────────┐  │
│  Plan + Verify  │                     │  │ MuseBridge\Tray       │  │
│  + Report       │                     │  │ (Tray, watchdog)      │  │
│                 │                     │  └───────────┬───────────┘  │
│                 │                     │              │              │
│                 │                     │  ┌───────────▼───────────┐  │
│                 │                     │  │ JupyterLab            │  │
│                 │                     │  │ (local runtime)       │  │
│                 │                     │  └───────────────────────┘  │
└────────┬────────┘                     └─────────────────────────────┘

Muse chooses one of three parallel dispatch branches only when needed:

         │ Coding tasks the user chooses to dispatch
         ▼
┌─────────────────┐
│  agy -p         │  (consumes the agy pool)
│  headless       │
└─────────────────┘

         │ Simple / image-reading tasks
         ▼
┌─────────────────┐
│  web Gemini     │  (consumes web Gemini quota)
└─────────────────┘

         │ Pure conversation tasks
         ▼
┌─────────────────┐
│  AI Studio      │  (uses the AI Studio billing mode recorded by call-init)
│  Playground     │
└─────────────────┘
```

| Quota pool | Used for | Quota consumed |
|---|---|---|
| **Muse** | Planning, verification, reporting, and everyday local work via Jupyter | Muse subscription |
| **agy pool** | Coding tasks the user chooses to dispatch to agy | agy pool |
| **web Gemini** | Quick Q&A, tasks without local-file dependencies, and image reading | web Gemini quota |
| **AI Studio Playground** | Pure conversation tasks (no app building or local files) | AI Studio billing mode recorded by `call-init` (subscription quota, your own API key, or paid project) |

See [docs/architecture.md](docs/architecture.md) and [docs/quota-routing.md](docs/quota-routing.md) for details.

One thing to know: most of the default setup today is tied to Google's plans, since the three dispatch channels (`agy`, web Gemini, and AI Studio) are all Google services. Rules for other providers will be added over time, so the same setup can work with different subscriptions and accounts.

## Getting started

![Getting started in three steps: paste the link and pick full or sandbox mode, follow the instructions, then use Muse like you always do](docs/images/getting-started.png)

Already installed? Paste the link again and ask Muse to update.

1. **Sit at your Windows PC** (with administrator access, a [Tailscale](https://login.tailscale.com/) account; the [Antigravity CLI (`agy`)](docs/install-steps.md#prerequisites--inputs) is optional, only for the agy dispatch channel).
2. **Put this repo in one folder** on your PC—either download the ZIP from GitHub and extract to `C:\MuseForWindows` (or `%USERPROFILE%\MuseForWindows`; if extraction creates an inner `MuseForWindows-master` folder, move its contents up into the root), or clone it with git:

```powershell
git clone https://github.com/will095614/MuseForWindows.git C:\MuseForWindows
```

3. **Share the repo with Muse and follow the 10-step setup.** Paste `https://github.com/will095614/MuseForWindows` (or upload the ZIP) in chat so Muse reads [docs/muse-guide.md](docs/muse-guide.md) and [docs/setup-muse-local.md](docs/setup-muse-local.md) and walks you through [docs/install-steps.md](docs/install-steps.md) step by step—or open [MuseBridge/MuseBridge-Tutorial.html](MuseBridge/MuseBridge-Tutorial.html) in your browser for a visual guide.

When installation finishes, run `scripts/check-all.ps1` to verify the bridge segments report `PASS` (the optional `agy CLI` segment reports `SKIP` when agy is not installed), and you will see the green circular MuseBridge icon in your Windows system tray.

## What Muse can do (Skills)

Muse reads the 6 skills under `skills/` directly—no separate skill installation is needed:

| Skill | Purpose |
|---|---|
| `update-all` | Updates an existing install to the latest repo: checks new commits, sweeps all docs/skills/scripts for drift, backs up, applies without overwriting your settings/config/password, and verifies (rolls back on failure) |
| `fix-bridge` | Runs `scripts/check-all` and end-to-end connectivity repair (including 180-day Tailscale key expiry), and directs first-time or new-PC installation to [docs/setup-muse-local.md](docs/setup-muse-local.md) |
| `call-init` | Initializes and tests optional `agy` (including extra account labels), web Gemini, and AI Studio upfront, records the live model inventory and AI Studio billing mode to cloud-workspace `models.md`, and clears login/permission walls |
| `call-agy` | Dispatches user-chosen coding tasks to local `agy -p` via WMI, checks progress on a 5-min loop, and verifies with `EXIT` files |
| `call-gemini-web` | Dispatches tasks to web Gemini in the cloud browser (transfers PC images via Jupyter first) with 5-min progress checks for long runs |
| `call-ai-studio` | Dispatches pure text conversations to AI Studio Playground using the billing mode recorded by `call-init` and mainstream Gemini LLM models, with conditional System instructions check |

First-time PC installation workflow and everyday local PC operations (Jupyter connection, kernel cleanup, WMI long tasks) live in the guide document [docs/setup-muse-local.md](docs/setup-muse-local.md) rather than a skill.

## Things to know upfront

A few parts of this setup can look unusual at first glance. Here is why it is designed this way and what the trade-offs are, so you can decide whether to install it:

- **The tray executable is compiled locally and unsigned.** Releases include no `.exe`, only the C# source code in [MuseBridge/MuseBridgeTray.cs](MuseBridge/MuseBridgeTray.cs). During Step 5, Windows' built-in `csc.exe` compiles `MuseBridgeTray.exe` directly on your PC into `<MuseForWindows>\MuseBridge\Tray\`. It is unsigned because code-signing certificates are paid; you can inspect the exact source code before compiling.
- **Full mode vs sandbox mode.** During installation you choose **full** (original design: highest-privilege tasks, elevated Jupyter kernel, default root `C:\`) or **sandbox** (Limited non-elevated tasks, Jupyter's served root locked to `<MuseForWindows>\workspace`, and Muse confirms before file deletes, system changes, or software installs). **Sandbox is not a filesystem jail:** `RootDir`/`SandboxDir` only limits Jupyter's file browser and Contents API, while kernel code still runs as your signed-in Windows user and can read and write your user files (the hard OS boundary is the non-elevated Limited token). You can switch modes later; see [docs/setup-muse-local.md](docs/setup-muse-local.md).
- **Administrator privileges.** Creating the scheduled tasks and firewall rules (Steps 6–7) requires administrator privileges in both modes. In **full mode**, the Jupyter kernel also runs elevated so Muse can install tools, adjust settings, and restart services on your PC; in **sandbox mode**, the tasks and Jupyter kernel run **Limited** (non-elevated). Only install this on your own personal PC—never on someone else's or a work/company machine.
- **Pre-login boot startup.** The `MuseBridge-Boot` scheduled task brings the bridge up after a reboot before anyone signs in, so Windows Update reboots do not lock Muse out. If you prefer to sign in manually after every reboot, you can skip `MuseBridge-Boot` and add `"HasBootTask": false` to `<MuseForWindows>\MuseBridge\Tray\MuseBridgeTray.settings.json` so `check-all` does not flag it missing.
- **Plaintext password file for handoff.** The Jupyter driver needs the raw password to log in, so the `jupyter-password.txt` handoff file is plaintext. Keep it only in a private folder on your PC (you can delete it after verification) and in Muse's workspace—never commit it to git or paste it in chat. Jupyter binds only to your Tailscale IP, and firewall rules block LAN and public networks. For an extra layer of network restriction, you can also configure Tailscale ACLs so only your Muse device can reach port 8888 on this PC. To revoke access, delete the file and reset your Jupyter password.
- **Jupyter's root directory is `C:\` by default in full mode.** This lets Muse browse and manage files anywhere on `C:\` through Jupyter. If you prefer, you can narrow `RootDir` to your Windows user folder or a specific directory by adding `"RootDir": "C:\\Users\\<your-username>"` (or `"C:\\your-folder"`) to `<MuseForWindows>\MuseBridge\Tray\MuseBridgeTray.settings.json` (in sandbox mode, Tray locks the served root to `<MuseForWindows>\workspace` / `SandboxDir`). Note that `RootDir`/`SandboxDir` only narrows Jupyter's file browser and Contents API—it is not a filesystem jail for code executed inside a kernel.
- **Tray right-click controls and `"Exit (stop Jupyter & Tailscale)"`.** The Tray menu lets you `Restart Jupyter`, `Open JupyterLab`, `Restart Tailscale service`, `Open admin console`, or `Exit (stop Jupyter & Tailscale)`. Choosing Exit shows a confirmation dialog warning that `tailscale down` leaves the entire tailnet—cutting off Muse as well as any other Tailscale work on this PC—then stops Jupyter, runs `tailscale down`, and writes `user_stopped.flag` to keep watchdog and auto-recovery paused until you start Tray manually or reboot.
- **Separate manuals for Muse.** Muse's entry index and global rules live in [docs/muse-guide.md](docs/muse-guide.md), and the setup workflow + daily local operations live in [docs/setup-muse-local.md](docs/setup-muse-local.md), while you manually run every installation command on your own PC—Muse cannot execute setup before you connect the bridge.

## Documentation

- [docs/muse-guide.md](docs/muse-guide.md) — **Muse's entry guide** (entry routing, Who does what, quota overview, 6 skills reference, global safety boundaries, Placeholders)
- [docs/setup-muse-local.md](docs/setup-muse-local.md) — **Setup workflow & daily local operations** (single-folder layout, Step 0, setup overview, password handoff, optional post-setup `call-init`/`fix-bridge` prompt, and post-install Jupyter/WMI/kernel operations)
- [docs/install-steps.md](docs/install-steps.md) — Detailed per-step Windows PC installation commands, failure fixes, and uninstall guide (Steps 1–10)
- [MuseBridge/MuseBridge-Tutorial.html](MuseBridge/MuseBridge-Tutorial.html) — Visual end-user tutorial, Daily use tray icon guide, and FAQ
- [docs/architecture.md](docs/architecture.md) — Architecture, single-folder layout, quota pools for the channels you enable, and watchdog design
- [docs/quota-routing.md](docs/quota-routing.md) — Task routing decision tree and pre-dispatch rules
- [docs/tray.md](docs/tray.md) — Tray menu, icon states, scheduled tasks, watchdog, and `Exit (stop Jupyter & Tailscale)` semantics
- [docs/tailscale.md](docs/tailscale.md) — Tailscale setup, key expiry, and firewall rules
- [docs/jupyter.md](docs/jupyter.md) — Driver, kernel discipline, and WMI long-running tasks
- [docs/call-agy.md](docs/call-agy.md) / [docs/call-gemini-web.md](docs/call-gemini-web.md) / [docs/browser.md](docs/browser.md) — Dispatch channel details
- [docs/desktop-automation.md](docs/desktop-automation.md) — Experimental notes (not included in initial release)

## License and security

- **License:** MIT License — see [LICENSE](LICENSE) (Copyright (c) 2026 will095614).
- **Security:** See [SECURITY.md](SECURITY.md). Never commit passwords, tokens, IPs, or API keys.
- **No prebuilt binaries / no cross-machine guarantee:** Releases contain only source code and documentation; each PC has a different Python, Tailscale, and firewall environment, so verify with `scripts/check-all.ps1` and the troubleshooting docs.

## If something goes wrong

Most problems are one step failing, not the whole setup. Note which step you were on and the exact error text, then tell Muse both. Muse should fix and re-run only that step, not start over. If Windows warns about the tray program, check Windows Security's protection history first: the program is compiled on your own PC from the source in this repo and is unsigned, so a warning can appear. Do not turn off Defender or SmartScreen to get past it. If the tray icon seems missing, click the small ^ arrow near the clock first; Windows often hides new icons there. If Muse cannot connect after everything reported PASS, the copy of the settings on Muse's side is often the stale one, so ask Muse to check that side before changing anything on the PC.
