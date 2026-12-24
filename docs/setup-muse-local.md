# Setting Up a PC

> **Covers:** guiding a user through a first install or a new PC, who does which step, and what to ask at the end.
> **Does not cover:** the commands themselves ([install-steps.md](install-steps.md)), daily work ([local-work.md](local-work.md)), or updating ([update-all](../skills/update-all/SKILL.md)).
> **Read when:** the bridge is not installed on this PC yet, or Muse must be paired with it again.

## Before you start

1. Ask whether the user is sitting at their Windows PC. If not, stop until they are. Setup takes about 20 to 30 minutes and cannot be done from a phone.
2. Confirm it is their own personal PC and that they can approve administrator prompts.
3. If they have doubts about the design, show them "Good to know first" in the [README](../README.md) and let them decide.
4. Ask which mode they want, **full** or **sandbox**, using the table in [install-steps.md](install-steps.md#choose-a-mode-first-full-or-sandbox). Do not choose for them.

You cannot run anything on the PC until the bridge works. The user pastes every command themselves, so they can see and check each one. You explain, wait for the result, and check it together.

| You do | The user does |
|---|---|
| Explain each step and check the result they report | Paste the commands and approve the Windows prompts |
| Turn off key expiry in the Tailscale console, from your cloud browser | Create the Tailscale account, enter its sign-in in the password card, and complete any 2-step check |
| Import the uploaded pairing file and test the connection | Choose the Jupyter password, run the pairing script, and upload the file it makes |
| Say which step failed and repeat only that one | Report back after each step |

## Step 0: Put the files on the PC

Everything lives in **one** folder: `C:\MuseForWindows`, or `%USERPROFILE%\MuseForWindows` for an install that stays out of `C:\` (use this one for sandbox). Never create a separate `C:\MuseBridge` or `C:\jupyter-env`. What goes where: [architecture.md](architecture.md#one-folder).

**With a ZIP:** on [the GitHub page](https://github.com/will095614/MuseForWindows), choose **Code**, then **Download ZIP**, and extract it to that folder. If the files end up inside an extra `MuseForWindows-master` folder, move them up one level.

**With git:**

```powershell
# Default location:
git clone https://github.com/will095614/MuseForWindows.git C:\MuseForWindows

# Or single-user location:
git clone https://github.com/will095614/MuseForWindows.git "$env:USERPROFILE\MuseForWindows"
```

Go on only when `<MuseForWindows>\docs\install-steps.md` exists. If the folder already contains this project, this is an update, not an install.

## Steps 1 to 10

Follow [install-steps.md](install-steps.md) in order. If a step fails, fix and repeat only that step.

| Step | Result |
|---|---|
| 1 | Python is installed (from python.org, not Anaconda) |
| 2 | Tailscale is connected, and **key expiry is off on both machines** |
| 3 | JupyterLab runs from its own environment in `jupyter-env` |
| 4 | The user has set a Jupyter password |
| 5 | Tray is compiled on this PC and its settings, including the mode, are saved |
| 6 | Three scheduled tasks exist |
| 7 | Three firewall rules exist |
| 8 | `RunLocalMuse.bat` is in the main folder |
| 9 | The PC is paired: one script on the PC, one file uploaded, one command on Muse's side |
| 10 | `scripts/check-all.ps1` passes |

On your own side, install `websocket-client` (`pip install websocket-client`). Without it you cannot run code on the PC.

**Success:** Step 10 prints `Result: PASS` and the round Tray icon is green. A skipped `agy CLI` line is normal, because that tool is optional.

## After it passes

Stop and ask which of these the user wants. Do not run either one by yourself.

- **[fix-bridge](../skills/fix-bridge/SKILL.md):** a full check of the connection from both ends.
- **[call-init](../skills/call-init/SKILL.md):** prepares the optional Google channels. Mention it only as an option for people who use them.

## Coming from an older layout

If this PC has a separate `C:\MuseBridge` or `C:\jupyter-env`:

1. Install into the single folder and make it pass Step 10.
2. Create the Step 6 tasks again so they point to the new folder.
3. Remove the old Desktop launcher and the `MuseBridge.lnk` Startup shortcut ([Step 8](install-steps.md#step-8-create-runlocalmusebat-in-the-museforwindows-folder)).
4. Ask before deleting the old folders.

## More than one PC

Each PC has its own address and password. On your side, keep each PC's `config.json` and password file in a separate folder so one never overwrites another.

## Keep packages up to date

This project does not pin versions, so nobody updates JupyterLab for the user. Every few months, or during `update-all`:

1. Look at `jupyter-env\Scripts\python.exe -m pip list --outdated` and read the security notes for JupyterLab, jupyter_server, and ipykernel.
2. With the user's yes, upgrade: `-m pip install --upgrade jupyterlab ipykernel`. Never do it in the background or during a task.
3. Restart Jupyter from Tray, run `scripts/check-all`, and sign in from your side.
4. If something broke, go back to the previous version and tell the user.
