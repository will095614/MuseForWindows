# MuseForWindows or MuseUnleashed?

> **Covers:** a full comparison of the two projects, to help you choose one.
> **Does not cover:** installing either of them.
> **Read when:** you are deciding which to use. This page is for people, not for Muse.

This repository (`MuseForWindows`) is preserved as the original **guide-first, source-only** edition. If you prefer a guided Windows Setup Wizard instead of running manual PowerShell steps, check out the newer companion repository **[MuseUnleashed](https://github.com/will095614/MuseUnleashed)** (`MuseUnleashed-Setup.exe`). Both connect Muse over Tailscale to a local JupyterLab helper on your Windows PC, and both work with web, mobile, or desktop Muse:

| Area | `MuseForWindows` (this repo — guide-first) | `MuseUnleashed` (newer installer & Companion App) |
|---|---|---|
| **Best for** | People who like reading docs and running every PowerShell command themselves with Muse walking them through | Everyday users who want a guided app that installs, checks, pairs, and repairs cleanly in minutes |
| **How you install** | No `.exe` installer — download/clone the repo and follow 10 manual steps guided by Muse (~20–30 minutes) | Run **`MuseUnleashed-Setup.exe`** (English & Traditional Chinese wizard; checks official digital signatures before installing missing Python or Tailscale). Source-only backup script `scripts/install-fallback.bat` is also included |
| **If setup stops midway** | Note which step failed and ask Muse to help fix and re-run that PowerShell command | Saves your progress automatically after each step (no passwords stored). Re-opening Setup detects the pause and lets you **Resume** right where you stopped — even jumping straight back to pairing — or **Change settings & reinstall from scratch** |
| **Web / mobile / desktop Muse** | Connects cloud Muse over Tailscale (no dependency on the desktop app) | Official Meta Muse Windows app is explicitly **optional** — web and mobile Muse work completely without taking extra `C:` drive space, and the desktop app coexists smoothly if installed |
| **Connecting your PC to Muse** | One script makes one file; you upload it to Muse in chat | Built-in **one-time PC-approved pairing**: paste a password-free message into Muse, match the 6-character code on both screens, and click **Approve & Connect Once** (includes **Refresh Code**, auto-close after one delivery, and file-attachment fallback) |
| **Daily system tray tool** | Compact system tray icon with a right-click menu and a searchable command log, plus a separate browser tutorial | Fixed-size 5-tab **MuseUnleashed Companion App** (Overview, Check & Repair, Connect / Re-pair, Searchable Masked Logs, Guide & About). Closing the window hides it to the tray without stopping your connection |
| **Health checks & repair** | Run `scripts/check-all.ps1` or ask Muse to follow the `fix-bridge` skill | Built-in **Check & Repair** tab with visual 6-segment results, one-click local repair, safe idle-kernel cleanup, and secret-free diagnostic copy (`fix-bridge` is retired into the app) |
| **Updating & changing settings** | Paste the repo link in chat and run `update-all` | Re-run `MuseUnleashed-Setup.exe` anytime to **Update**, **Repair**, **Connect / Re-pair**, **Switch Mode**, **Reset Password**, **Reinstall from scratch**, or **Uninstall** (with external backup and automatic rollback if an update fails) |
| **Password & settings isolation** | Uses your setup password file, and keeps the bridge's Jupyter settings in its own folder, separate from any Jupyter you already use | Automatically generates a locked 36-character random password stored with strict NTFS permissions outside your workspace, isolates Jupyter settings inside `MuseBridge\JupyterConfig` (never touches `~/.jupyter`), and keeps your existing password during updates and repairs |
| **Standard (Sandbox) vs. Full mode** | Both Full (admin) and Sandbox (non-admin) supported; neither is a full OS jail since code runs as your Windows user | Same honest boundary, plus explicit mode choice on first run (never pre-selected), `SandboxContentsManager` blocking symlink/NTFS-junction escapes, and full permission cleanup whenever you switch modes |
| **Optional Google tools** | `agy`, web Gemini, and AI Studio have their own documents, which Muse reads only when you ask for one of them | Separated into an **Optional Google Pack** — the core Windows bridge has zero Google dependency, and Muse asks **once** after pairing whether you want any optional channels |
| **Pasting only the repo link in Muse** | Muse reads the guides and walks you through the full manual setup list in chat | Muse replies briefly (2–4 plain sentences) confirming it is ready and simply waits for you to paste the pairing message once Setup reaches **"Connect Your Muse"** |
| **Releases & upgrading** | Source code and docs only (no prebuilt `.exe` binaries) | GitHub Actions builds `MuseUnleashed-Setup.exe` automatically on every push with `SHA256SUMS.txt` and `build-info.json`. Existing `MuseForWindows` installs upgrade **in place** without moving your folder |

**Which one should I pick?**
- **New user?** Try **[MuseUnleashed](https://github.com/will095614/MuseUnleashed)** for the guided `.exe` Setup Wizard and 5-tab Companion App.
- **Already using `MuseForWindows`?** Keep going if it works well for you, or run `MuseUnleashed-Setup.exe` anytime to upgrade in place without moving your folder or resetting your password.
- **Prefer inspecting and running every step manually from source?** Stay right here and follow **Getting started** below.
