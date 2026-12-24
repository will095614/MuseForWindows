# fix-bridge: Find and Repair a Broken Connection

> **Covers:** finding which part of the bridge is broken, repairing only that part, and proving it works.
> **Does not cover:** a first install ([setup-muse-local.md](../../docs/setup-muse-local.md)), updates ([update-all](../update-all/SKILL.md)), or the rules for touching the bridge ([bridge-changes.md](../../docs/bridge-changes.md)).
> **Read when:** Muse cannot connect, Tray is yellow or red, or the user asks for a health check.

**Tell the user:** what works now, what is still broken and what that stops them doing, and anything they must do at the PC.

## 1. Find the broken part

**If you can reach the PC,** run the health check hidden: `scripts/check-all.ps1` on the PC, or `scripts/check-all.py` from your side (that one skips the parts only Windows can see).

**If you cannot,** ask the user for the icon colour and the end of `tray.log`. Have them click the **^** arrow by the clock first. If they are away from the PC, stop and agree on a time; do not keep asking questions they cannot answer.

Work in this order and stop at the first failure. Later parts fail when an earlier one is down.

1. **Tailscale.** Is the PC on, awake, and Connected? ([what counts as a test](../../docs/tailscale.md#test-the-connection))
2. **Jupyter.** Does `jupyter/driver.py` sign in?
3. **Tray.** Is it running, is the heartbeat file fresh, and is `failure_budget.json` at its limit?
4. **Kernels.** Are there more than 10?

If it worked for months and then stopped without warning, look at [key expiry](../../docs/tailscale.md#turn-off-key-expiry) first.

## 2. Repair only that part

Run the safety check in [bridge-changes.md](../../docs/bridge-changes.md#check-first) before you change anything. If Jupyter and Tray both fail, start with Tray, because Tray starts Jupyter.

| Fault | Repair |
|---|---|
| Key expired, or expiry is on | [Turn off key expiry](../../docs/tailscale.md#turn-off-key-expiry) on both machines |
| The PC's address changed | [Point both sides at it](../../docs/tailscale.md#the-pcs-address-changed) |
| Connected but unreachable | [These causes](../../docs/tailscale.md#connected-but-still-not-reachable) |
| Sign-in fails with the right password | [Check in this order](../../docs/jupyter.md#sign-in-fails-with-the-right-password) |
| The PC passes but Muse fails | Muse's own copy is old: [pair again](../../docs/install-steps.md#step-9-pair-with-muse). Also check `websocket-client`. |
| Red icon | Read the log for the cause, then the user chooses **Restart Jupyter** ([details](../../docs/tray.md#red-icon)) |
| Nothing restarts after Exit | That is normal. The user starts Tray, or restarts the PC. |
| Task missing or wrong | Repeat that task's commands in [Step 6](../../docs/install-steps.md#step-6-create-three-scheduled-tasks-requires-administrator-powershell) for the recorded mode |
| Kernel uses another Python (Anaconda) | [Step 3](../../docs/install-steps.md#step-3-create-the-virtual-environment-and-install-jupyterlab), without touching the other Python |
| Too many kernels | [Kernel cleanup](../../docs/jupyter.md#kernel-cleanup) |
| Sandbox running as administrator | Correct Step 6 to `Limited`, exit Tray, and start it without administrator rights |

**Wrong or missing `UserProfile`** (programs look in the wrong user folder when nobody has signed in to Windows): change that key and no other. Do it while the user is signed in, because before that Windows reports the wrong folder.

```powershell
$p = '<MuseForWindows>\MuseBridge\Tray\MuseBridgeTray.settings.json'
$s = if (Test-Path $p) { (Get-Content $p -Raw -Encoding UTF8).TrimStart([char]0xFEFF) | ConvertFrom-Json } else { [pscustomobject]@{} }
$s | Add-Member -NotePropertyName UserProfile -NotePropertyValue $env:USERPROFILE -Force
$s | ConvertTo-Json | Set-Content $p -Encoding utf8
```

If sandbox mode refuses a repair that needs administrator rights, tell the user. Do not raise the rights to get past it.

## 3. Prove it works

1. Run the health check again.
2. Sign in from your side with `jupyter/driver.py`.
3. If Tailscale was involved, confirm **both** machines show **Key expiry disabled**.

Say it is fixed only when these pass. Otherwise say which part is still broken.

## Did anything pop up on the user's screen?

Check this in a full health check, or when the user complains about windows.

1. Run `python scripts/check-docs.py`; the `Headless spawns` line must pass.
2. Read event 400 in the `Windows PowerShell` log for the last 24 hours, and list the commands that ran without `-WindowStyle Hidden`.
   - Started by Muse: a fault. Fix the code that started it.
   - Started inside the user's own `RunLocalMuse.bat` window: normal.
   - Started by another program, such as an editor: tell the user it was not Muse.

## Done when

The health check passes, you signed in from your side, and the user knows what was wrong and that it works again.
