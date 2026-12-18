# MuseForWindows

*Built with Muse, Gemini 4 Neon xhigh, and Orchestrator Neon*

> **Using this with Muse?** Paste this repo's URL (or upload the ZIP) to your Muse. **If you are Muse**, read the entry guide and global rules in [docs/muse-guide.md](docs/muse-guide.md) first before starting setup or running any workflow.

## What is MuseForWindows?

MuseForWindows lets your cloud Muse securely connect to a local JupyterLab instance on your Windows PC over Tailscale so it can read/write files, run commands, and help you automate work on your machine.

- **Single channel:** Muse connects only to JupyterLab on your Windows PC over an encrypted Tailscale tunnel.
- **Direct local work:** Small scripts, file edits, and shell commands are run directly and **headless** by Muse through local Jupyter without popping up PowerShell windows on your desktop or burning separate coding quotas.
- **Separate AI quota pools:** Hard coding tasks can be dispatched to local `agy -p`, simple/vision questions to web Gemini, and pure text conversations to AI Studio Playground—never mixed together.
- **Setup takes ~20–30 minutes at your Windows PC:** A phone can only view instructions and cannot perform installation.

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
│   ├── config.example.json
│   └── config.json                (gitignored) Local Tailscale IP & password file path
├── docs/                          Technical docs, install steps, and Muse's operating guide
├── scripts/                       Health check and repo check scripts (check-all.ps1 / check-all.py / check-docs.py)
└── skills/                        Skills Muse follows for routing, setup, and repair
```

## How it works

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

         │ Hard coding (tasks Muse cannot do directly)
         ▼
┌─────────────────┐
│  agy -p         │  (consumes the agy Pro pool)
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
│  AI Studio      │  (consumes AI Studio subscription quota)
│  Playground     │
└─────────────────┘
```

| Quota pool | Used for | Quota consumed |
|---|---|---|
| **Muse** | Planning, verification, reporting, and everyday local work via Jupyter | Muse subscription |
| **agy Pro pool** | Hard coding tasks that Muse cannot do directly | agy Pro pool |
| **web Gemini** | Quick Q&A, tasks without local-file dependencies, and image reading | web Gemini quota |
| **AI Studio Playground** | Pure conversation tasks (no app building or local files) | AI Studio subscription (`No API key selected`) |

See [docs/architecture.md](docs/architecture.md) and [docs/quota-routing.md](docs/quota-routing.md) for details.

## Getting started

1. **Sit at your Windows PC** (with administrator access, a free [Tailscale](https://login.tailscale.com/) account, and the [Antigravity CLI (`agy`)](docs/install-steps.md#prerequisites--inputs) installed).
2. **Put this repo in one folder** on your PC—either download the ZIP from GitHub and extract to `C:\MuseForWindows` (or `%USERPROFILE%\MuseForWindows`), or clone it with git:

```powershell
git clone https://github.com/will095614/MuseForWindows.git C:\MuseForWindows
```

3. **Share the repo with Muse and follow the 10-step setup.** Paste `https://github.com/will095614/MuseForWindows` (or upload the ZIP) in chat so Muse reads [docs/muse-guide.md](docs/muse-guide.md) and [docs/setup-muse-local.md](docs/setup-muse-local.md) and walks you through [docs/install-steps.md](docs/install-steps.md) step by step—or open [MuseBridge/MuseBridge-Tutorial.html](MuseBridge/MuseBridge-Tutorial.html) in your browser for a visual guide.

When installation finishes, run `scripts/check-all.ps1` to verify all five segments (`Tailscale`, `Jupyter`, `Tray`, `Kernels`, `agy CLI`) report `PASS`, and you will see the green circular MuseBridge icon in your Windows system tray.

## What Muse can do (Skills)

Muse reads the 5 skills under `skills/` directly—no separate skill installation is needed:

| Skill | Purpose |
|---|---|
| `fix-bridge` | Runs `scripts/check-all` and end-to-end connectivity repair (including 180-day Tailscale key expiry), and directs first-time or new-PC installation to [docs/setup-muse-local.md](docs/setup-muse-local.md) |
| `call-init` | Initializes and tests `agy`, web Gemini, and AI Studio login walls upfront |
| `call-agy` | Dispatches hard coding tasks to local `agy -p` via WMI, checks progress on a 5-min loop, and verifies with `EXIT` files |
| `call-gemini-web` | Dispatches tasks to web Gemini in the cloud browser (transfers PC images via Jupyter first) with 5-min progress checks for long runs |
| `call-ai-studio` | Dispatches pure text conversations to AI Studio Playground using free quota and mainstream Gemini LLM models, with conditional System instructions check |

First-time PC installation workflow and everyday local PC operations (Jupyter connection, kernel cleanup, WMI long tasks) live in the guide document [docs/setup-muse-local.md](docs/setup-muse-local.md) rather than a skill.

## Things to know upfront

A few parts of this setup can look unusual at first glance. Here is why it is designed this way and what the trade-offs are, so you can decide whether to install it:

- **The tray executable is compiled locally and unsigned.** Releases include no `.exe`, only the C# source code in [MuseBridge/MuseBridgeTray.cs](MuseBridge/MuseBridgeTray.cs). During Step 5, Windows' built-in `csc.exe` compiles `MuseBridgeTray.exe` directly on your PC into `<MuseForWindows>\MuseBridge\Tray\`. It is unsigned because code-signing certificates are paid; you can inspect the exact source code before compiling.
- **Administrator privileges.** Creating the scheduled tasks and firewall rules requires administrator privileges, and the Jupyter kernel also runs elevated so Muse can install tools, adjust settings, and restart services on your PC. Only install this on your own personal PC—never on someone else's or a work/company machine.
- **Pre-login boot startup.** The `MuseBridge-Boot` scheduled task brings the bridge up after a reboot before anyone signs in, so Windows Update reboots do not lock Muse out. If you prefer to sign in manually after every reboot, you can skip `MuseBridge-Boot` and add `"HasBootTask": false` to `<MuseForWindows>\MuseBridge\Tray\MuseBridgeTray.settings.json` so `check-all` does not flag it missing.
- **Plaintext password file for handoff.** The Jupyter driver needs the raw password to log in, so the `jupyter-password.txt` handoff file is plaintext. Keep it only in a private folder on your PC (you can delete it after verification) and in Muse's workspace—never commit it to git or paste it in chat. Jupyter binds only to your Tailscale IP, and firewall rules block LAN and public networks. For an extra layer of network restriction, you can also configure Tailscale ACLs so only your Muse device can reach port 8888 on this PC. To revoke access, delete the file and reset your Jupyter password.
- **Jupyter's root directory is `C:\` by default.** This lets Muse access files anywhere on `C:\`. If you prefer, you can restrict access to your Windows user folder or a specific directory by adding `"RootDir": "C:\\Users\\<your-username>"` (or `"C:\\your-folder"`) to `<MuseForWindows>\MuseBridge\Tray\MuseBridgeTray.settings.json`, at the cost that Muse's reach is shortened to only that directory when browsing/managing files via Jupyter.
- **Tray right-click controls and `"Exit (stop Jupyter & Tailscale)"`.** The Tray menu lets you `Restart Jupyter`, `Open JupyterLab`, `Restart Tailscale service`, `Open admin console`, or `Exit (stop Jupyter & Tailscale)`. Choosing Exit shows a confirmation dialog warning that `tailscale down` leaves the entire tailnet—cutting off Muse as well as any other Tailscale work on this PC—then stops Jupyter, runs `tailscale down`, and writes `user_stopped.flag` to keep watchdog and auto-recovery paused until you start Tray manually or reboot.
- **Separate manuals for Muse.** Muse's entry index and global rules live in [docs/muse-guide.md](docs/muse-guide.md), and the setup workflow + daily local operations live in [docs/setup-muse-local.md](docs/setup-muse-local.md), while you manually run every installation command on your own PC—Muse cannot execute setup before you connect the bridge.

## Documentation

- [docs/muse-guide.md](docs/muse-guide.md) — **Muse's entry guide** (entry routing, Who does what, quota overview, 5 skills reference, global safety boundaries, Placeholders)
- [docs/setup-muse-local.md](docs/setup-muse-local.md) — **Setup workflow & daily local operations** (single-folder layout, Step 0, setup overview, password handoff, optional post-setup `call-init`/`fix-bridge` prompt, and post-install Jupyter/WMI/kernel operations)
- [docs/install-steps.md](docs/install-steps.md) — Detailed per-step Windows PC installation commands, failure fixes, and uninstall guide (Steps 1–10)
- [MuseBridge/MuseBridge-Tutorial.html](MuseBridge/MuseBridge-Tutorial.html) — Visual end-user tutorial, Daily use tray icon guide, and FAQ
- [docs/architecture.md](docs/architecture.md) — Architecture, single-folder layout, four quota pools, and watchdog design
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
