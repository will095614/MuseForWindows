# Google Channels: Accounts and Sign-in

> **Covers:** signing in to web Gemini and AI Studio, using several Google accounts, installing agy, switching agy accounts, and blocked sign-ins.
> **Does not cover:** choosing a channel or model ([routing.md](routing.md)), or the Tailscale console ([tailscale.md](../tailscale.md)).
> **Read when:** a Google channel needs a sign-in, an account switch, or a first install.

## Sign in from the cloud browser

Your cloud browser is a separate machine. It does not have the user's sign-ins, and signing in on the user's own browser does not help it.

1. The user enters their Google account and password in the **chat password card**. It goes to secure storage; you never see it.
2. You sign in with it in the cloud browser. Never ask for a password in chat, and never tell the user to type it into the cloud browser.
3. The user completes 2-step verification and clicks any permission screen. Explain what the screen grants, then wait.

The sign-in stays in the cloud browser's default profile. Check it before every dispatch, along with the model and level selectors, because both can reset.

## More than one Google account

Channels may use different accounts. Record each one in `models.md` by **label only**, never credentials.

- **web Gemini and AI Studio:** add the second account in the same browser profile (account picture, then **Add another account**). Switch there or with the `/u/<n>` number in the address, record that number, and check the name on screen before each dispatch.
- **Models belong to an account.** A list checked on one account says nothing about another.

## Install agy (optional)

The user does this in their own PowerShell window. Without it the bridge still works and the health check shows `SKIP`.

1. Install, then open a new PowerShell window:

   ```powershell
   irm https://antigravity.google/cli/install.ps1 | iex
   ```

2. Confirm it answers:

   ```powershell
   agy --version
   ```

3. Run `agy` once and sign in, then run `agy models`. The sign-in works only if the list loads.

If `agy` is not found, look for `%LOCALAPPDATA%\agy\bin\agy.exe` and call it by that path. Before anyone has signed in to Windows, `LOCALAPPDATA` can be wrong; use the `UserProfile` value in `MuseBridgeTray.settings.json` plus `\AppData\Local\agy\bin\agy.exe`. If Jupyter must restart to notice a fresh install, ask the user to do it from the Tray menu.

## Switch agy accounts

agy holds one sign-in at a time, so switching means signing out and in again. Some users keep several accounts because each has its own quota.

Tested on agy 1.6.1:

| Command | Does |
|---|---|
| `agy login --status` | Shows the current account. Exit 0: signed in. Exit 1: signed out. |
| `agy logout` | Removes the saved sign-in. |
| `agy login --no-browser` | Prints a web address and waits for a code, without opening a browser on the PC. |
| `agy usage --json` | Shows remaining quota. Use when the user asks or a quota error appears. |

**Steps** (run hidden, and keep one kernel open the whole time):

1. Run `agy logout`.
2. Start the sign-in and read its output until the web address appears. It waits for input, so do not use `subprocess.run()`, and do not let a `with` block close the kernel yet:

   ```python
   proc = subprocess.Popen([agy_exe, "login", "--no-browser"], stdin=subprocess.PIPE,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                           creationflags=subprocess.CREATE_NO_WINDOW)
   ```

3. Open the address in the cloud browser and sign in as above. The page shows a code.
4. In the same kernel, write the code and a newline to `proc.stdin`, close it, and wait for `proc.wait(timeout=60)` to return `0`.
5. Close the kernel in a `finally`, even if something failed.
6. Confirm with `agy login --status` and `agy models`, and update that account in `models.md`.

This was tested from start to finish on 2026-12-21. No 2-step check appeared in that run; if one does, it shows in the cloud browser and the user completes it. If any step behaves differently, end `proc`, close the kernel, and report it. Do not improvise, and never copy or swap agy's token file.

The user may also sign in on the PC themselves. If the remote way fails and they are away, agree on a time.

## Blocked sign-ins

Try once, then stop. Repeated attempts can lock the account for longer.

- **2-step or passkey prompt:** prefer a phone confirmation. A passkey on the user's phone cannot reach a cloud browser, so choose **Try another way**. Accept a one-time code only if the user offers it. Never ask for a backup recovery code, and never create a passkey on the cloud machine.
- **Codes rejected or not arriving:** switch to another method. Only the newest code is valid.
- **Unusual activity, or "this browser or app may not be secure":** stop, and say what the screen shows. The user can clear the security check from a device they normally use; then try once more, or mark the channel not enabled. Never disguise the browser.
- **Work or school account:** follow the organisation's rules. Ask whether to use a personal account or leave the channel off.
- **Not offered on this plan:** mark it not enabled. Everything else still works.
