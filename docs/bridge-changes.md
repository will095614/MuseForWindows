# Changing the Bridge Safely

> **Covers:** what must be true before you touch Tray, Jupyter, Tailscale, the scheduled tasks, or the firewall rules; how to pause, restart, and undo; switching modes.
> **Does not cover:** finding a fault ([fix-bridge](../skills/fix-bridge/SKILL.md)), the update sequence ([update-all](../skills/update-all/SKILL.md)), or ordinary work ([local-work.md](local-work.md)).
> **Read when:** you are about to restart, replace, or reconfigure any part of the bridge.

The bridge is your only way in. If you break it while the user is away, nobody can fix it until they are back at the PC.

## Check first

Do not start until every line is true.

**For an update or a planned change**

1. `scripts/check-all` passes. An update on top of a fault hides the fault.
2. A backup exists outside the install folder, and you have opened it to check.
3. No long task is running, and no kernel is busy with work.
4. The user agreed to this change.

**For a repair**

The bridge is already broken, so it cannot pass. Instead:

1. You know which part is failing: Tailscale, Jupyter, Tray, or kernels. Work in that order, because a later part fails when an earlier one is down.
2. You change only that part. Leave working parts alone.
3. No long task would be killed. If one would, ask first.

## Never cut your own connection

Stopping Jupyter, Tray, the watchdog, or Tailscale from a kernel ends the only channel you have. Use one of these instead:

- **User at the PC (best):** ask them to right-click Tray and choose **Restart Jupyter**, or **Exit** for work on Tray itself.
- **Remote:** start a separate hidden script through WMI (see [local-work.md](local-work.md#long-tasks)). It must have its own `try`/`finally` that puts Tray, files, and the watchdog back, and must write a result file you read after reconnecting.

If the bridge does not come back, use [fix-bridge](../skills/fix-bridge/SKILL.md) or ask the user to look at the PC.

## Pause the watchdog

Write an ISO-8601 UTC time to `<MuseForWindows>\MuseBridge\Tray\watchdog_pause_until.txt`. It expires by itself after 15 minutes at most. Remove it when you finish.

Never use `Disable-ScheduledTask`: that removes the thing that would bring the bridge back. Never write the pause file anywhere else.

## Change settings without losing any

`MuseBridgeTray.settings.json` holds the user's choices. Read the file, change only the key you need, and write it back with every other key intact. Never recreate it from a template, and never edit the JSON by hand.

## Who can write to the install folder

The scheduled tasks run programs from this folder, so anyone who can write there can run code at the next start. Only the user's account, Administrators, and SYSTEM should have write access. `scripts/check-all` checks this. Check again after moving or restoring the folder, and never install into a shared folder.

## Switch between full and sandbox

Only the user decides this.

1. Explain what changes: administrator rights, which folder Jupyter shows, and which actions need a yes. Get their choice.
2. The user exits Tray from its menu. This also disconnects Tailscale.
3. Change only `Mode` in the settings file. For sandbox, create the workspace folder and confirm the Windows account can write to it and to `MuseBridge\Tray`. If the install is in `C:\MuseForWindows` and it cannot, point `SandboxDir` at a folder it can write to, or move the install to `%USERPROFILE%\MuseForWindows`.
4. In an administrator PowerShell, repeat [Step 6](install-steps.md#step-6-create-three-scheduled-tasks-requires-administrator-powershell) with the commands for the new mode.
5. Start Tray with `RunLocalMuse.bat` and run `scripts/check-all`.

**What Windows really enforces in sandbox:** no administrator rights, the folder Jupyter serves, and inbound port 8888 limited to the tailnet. If Tray is started as administrator in sandbox mode, it refuses to start Jupyter. **What it does not enforce:** kernel code can still read and write the user's other files, and asking first is a rule you follow, not a lock. A separate non-admin Windows account with its own folder permissions is the stronger choice.

## Done when

`scripts/check-all` passes again, the pause file is gone, and you have signed in from the cloud side. If a change failed, the backup is restored and the user knows what happened.
