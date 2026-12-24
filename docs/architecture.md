# How It Fits Together

> **Covers:** the parts of the bridge, where they live on the PC, and how it starts and recovers.
> **Does not cover:** steps to install or repair anything.
> **Read when:** you or the user want the overall picture.

## The path

```text
Muse (cloud)
  |
  |  Tailscale: a private, encrypted tunnel
  v
Windows PC
  |- MuseBridgeTray   starts Jupyter, watches it, shows the icon
  |- JupyterLab       runs commands and reads and writes files (port 8888)
  `- WMI tasks        long work that outlives a Jupyter kernel
```

Jupyter is the only way in. Tailscale is used only to reach it. The web, mobile, and desktop versions of Muse all use this same path, and none of them has to be open on the PC.

Muse does the work itself. The Google channels ([google/routing.md](google/routing.md)) are optional extras that the user calls by name; the bridge does not depend on them.

## One folder

```text
<MuseForWindows>\               C:\MuseForWindows or %USERPROFILE%\MuseForWindows
|- MuseBridge\                  Tray source and the browser tutorial
|  `- Tray\                     (local) Tray program, settings, logs, password file, state files
|- jupyter\                     connection helpers used by Muse
|  `- config.json               (local) address and password file path
|- jupyter-env\                 (local) Python environment and JupyterLab
|- scripts\                     health check, pairing, safety check, document check
|- docs\, skills\               instructions for Muse
|- workspace\                   (local) the folder Jupyter shows in sandbox mode
`- RunLocalMuse.bat             (local) manual start with a progress window
```

Files marked (local) are never committed. Deleting the folder removes the program; the tasks, firewall rules, and password hash are removed in [Uninstall](install-steps.md#uninstall).

## Two modes

| | Full | Sandbox |
|---|---|---|
| Kernel and tasks | Administrator | No administrator rights |
| Folder Jupyter shows | `C:\`, or a narrower `RootDir` | `workspace\` (`SandboxDir`) |
| Deleting, installing, changing settings | Ask, unless already requested | Always ask |

Neither mode is a filesystem jail. Details and switching: [bridge-changes.md](bridge-changes.md#switch-between-full-and-sandbox).

## Starting and recovering

- **Before sign-in:** `MuseBridge-Boot` starts Jupyter with no window, so the PC is reachable at the Windows sign-in screen.
- **After sign-in:** `MuseBridge-Login` starts Tray 30 seconds later, and Tray takes over.
- **All the time:** `MuseBridge-Watchdog` looks every minute and restarts Tray after two checks with no sign of life. Tray restarts Jupyter about 7 seconds after a crash.
- **What ran:** every command is written to a [log on the PC](tray.md#command-log) that the user can open from Tray.
- **When the user chooses Exit:** Jupyter and Tailscale both stop, and nothing restarts them until the user starts Tray or the PC restarts.

More: [tray.md](tray.md).
