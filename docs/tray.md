# Tray

> **Covers:** what the Tray icon and menu mean, the scheduled tasks, automatic recovery, and what Exit does.
> **Does not cover:** step-by-step repair ([fix-bridge](../skills/fix-bridge/SKILL.md)) or safe restarts ([bridge-changes.md](bridge-changes.md)).
> **Read when:** the user asks about the icon or menu, or you need to know how the bridge should behave.

Tray (`MuseBridgeTray.exe`) is the small round icon near the clock. It starts Jupyter, watches it, and brings it back. If the icon seems missing, click the **^** arrow first, because Windows hides new icons there.

## Icon

| Colour | Meaning |
|---|---|
| Green | Working |
| Yellow | Starting, or Tailscale is not connected |
| Red | Needs attention |
| Gray | Jupyter is stopped |

## Menu

```text
Status: Jupyter running, Tailscale connected
-----------------
Restart Jupyter
Open JupyterLab
-----------------
Restart Tailscale service
Open admin console
-----------------
Exit (stop Jupyter & Tailscale)
```

- **Restart Jupyter** clears the failure count and starts Jupyter again on the current address. Every kernel is lost, including any running work.
- **Open JupyterLab** opens it in the user's browser. Double-clicking the icon does the same.
- **Restart Tailscale service** needs administrator rights. In sandbox mode Tray does not have them, so the user does this from an administrator PowerShell. Never start Tray as administrator to get around it. If the address changed, Tray restarts Jupyter on the new one.
- **Open admin console** opens the Tailscale machines page.

## Exit

Exit asks first, because it turns the whole bridge off. After a yes it stops Jupyter, writes `user_stopped.flag`, and runs `tailscale down`.

**That disconnects this PC from its entire Tailscale network,** not only from Muse. Other work that reaches this PC through Tailscale stops too. Tailscale has no way to disconnect a single device.

While the flag exists, nothing restarts by itself: not the watchdog, not Jupyter, not Tailscale. It ends when the user starts Tray or the PC restarts.

## Red icon

One of these happened:

- Jupyter failed to start several times.
- Another program is using port 8888.
- Tailscale has no address. Tray never falls back to listening on every network.
- The limit of 10 automatic restarts in 24 hours was reached. Only **Restart Jupyter** clears it.
- Sandbox mode was started as administrator. Tray refuses to run Jupyter that way.

What the user does:

1. Look at the end of `tray.log` or `jupyter.log` in `<MuseForWindows>\MuseBridge\Tray\`.
2. Choose **Restart Jupyter**.
3. If it is still red, restart the PC.

For a port conflict, find the owner first (`Get-NetTCPConnection -LocalPort 8888`). Never stop a program you do not recognise.

## Scheduled tasks

| Task | When | Does |
|---|---|---|
| `MuseBridge-Login` | 30 seconds after sign-in | Starts Tray |
| `MuseBridge-Boot` | At startup, before sign-in | Starts Jupyter with no window |
| `MuseBridge-Watchdog` | Every minute, also before sign-in | Restarts a stuck Tray |

- They run as administrator (`Highest`) in full mode and without those rights (`Limited`) in sandbox mode.
- They start on battery, keep running when unplugged, and have no time limit. `Get-ScheduledTask` must show `DisallowStartIfOnBatteries=False`, `StopIfGoingOnBatteries=False`, and `ExecutionTimeLimit=PT0S`.
- `MuseBridge-Boot` may be missing only if the user chose to sign in by hand after each restart and `"HasBootTask": false` is set.

If a task never ran, read `LastRunTime` and `LastTaskResult` with `Get-ScheduledTaskInfo`. To test startup, use **Restart**; shutting down and turning on again can skip it.

## Automatic recovery

- Jupyter crashes: Tray restarts it in about 7 seconds.
- Tray hangs: the watchdog restarts it after two checks in a row with no change.
- Logs over 1 MB are rotated. They are in `<MuseForWindows>\MuseBridge\Tray\`: `tray.log`, `jupyter.log`, `watchdog.log`, and `headless.log` (before sign-in).
- During maintenance, use the [pause file](bridge-changes.md#pause-the-watchdog).

## For anyone changing the code

Every program Tray starts must be hidden: `UseShellExecute = false` and `CreateNoWindow = true`. The only visible things are what the user clicks. `scripts/check-docs.py` checks this.

A full test: restart the PC, confirm Jupyter answers at the Windows sign-in screen, sign in and see green, choose Exit and confirm nothing returns, then restart and see it come back.
