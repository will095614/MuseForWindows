# Tailscale

> **Covers:** the private connection between Muse and the PC: key expiry, testing, firewall rules, a changed address, and account limits.
> **Does not cover:** installing it ([Step 2](install-steps.md#step-2-check-tailscale)), or Jupyter sign-in faults ([jupyter.md](jupyter.md)).
> **Read when:** installing, or when the PC cannot be reached.

Tailscale has one job here: letting Muse reach Jupyter on the PC. The user needs a Tailscale account before installing; the free personal plan is normally enough.

## Turn off key expiry

Each machine's key expires after 180 days by default, and the connection then stops with no warning. Do this right after installing, on **both** machines: the Windows PC and Muse's own machine. One is not enough.

You do this for the user:

1. Open `https://login.tailscale.com/admin/machines` in the cloud browser. Sign in with the credentials from the chat password card; the user completes any 2-step check.
2. For each of the two machines, choose **Disable key expiry**.
3. Confirm both show **Key expiry disabled**.

**If the option is missing or refused,** the network belongs to an organisation, or the user is only a member. Do not work around it. Note the expiry date, tell the user, and plan to sign in again before then, or ask the administrator.

**If a key has already expired,** a restart does not help. At the PC (never through the tunnel, because it disconnects for a moment), run `tailscale up --unattended --force-reauth`. An administrator can also use **Temporarily extend key** to gain a little time. Then turn off expiry.

## Test the connection

- **From Muse's cloud, `ping` and `curl` to the PC always fail.** That says nothing about the tunnel.
- **The only valid test is signing in with `jupyter/driver.py`.** If it works, the tunnel works.
- If it fails, look at the PC: is it on, awake, and does Tailscale say Connected? Then look at Jupyter.
- To find the address, run `tailscale ip -4` on the PC.
- Tailscale should stay connected with nobody signed in. Step 2 sets this with `tailscale set --unattended=true`, which changes only that setting.

A sleeping PC cannot be reached. Closing a laptop lid always drops the connection, and it returns after waking. If a task was running, follow [this order](local-work.md#if-the-connection-drops-mid-task).

## Firewall rules

[Step 7](install-steps.md#step-7-create-three-firewall-rules-requires-administrator-powershell) creates three rules for port 8888. Do not change them by hand.

| Rule | Effect |
|---|---|
| `MuseBridge-Allow-Tailnet` | Allows Tailscale addresses (`100.64.0.0/10`) and the PC itself |
| `MuseBridge-Block-LAN` | Blocks the home or office network |
| `MuseBridge-Block-Public` | Blocks public networks |

If Windows shows its own firewall question, allow **Private** networks only, never Public.

If the tunnel is down, the PC is simply unreachable. Never open Jupyter to the home network or the internet to get around that.

## The PC's address changed

Jupyter listens only on the address it started with, so changing a setting alone is not enough.

1. Ask the user to choose **Restart Jupyter** in Tray, so it uses the new address.
2. Ask them to run [`scripts/pair.ps1`](install-steps.md#step-9-pair-with-muse) again. It finds the new address and corrects the PC's copy.
3. On your side, change only `host` in your `config.json`, or import the new file with `--replace`.
4. Run `scripts/check-all`.

## Connected but still not reachable

Run `tailscale status` and `tailscale netcheck` on the PC, and fix what they show. Do not reinstall first.

- The machine is waiting for an administrator's approval.
- The Tailscale service is stopped or not set to start automatically.
- Incoming connections are turned off, or another VPN is in the way.
- Only relays work, because the network blocks UDP. It is slow enough to look dead.
- Windows treats the Tailscale adapter as **Public** (`Get-NetConnectionProfile`), so the block rule applies. Set it to Private.

## Limits and removal

- **Too many devices or users:** ask the user to remove one or change plan. Never delete a device yourself.
- **Signing up with a custom email domain** may start a trial of a paid plan. Stop and ask which plan they want.
- **Uninstalling on the PC** does not remove it from the account. Remove it in the console as well.

## Optional: let only Muse connect

The firewall accepts every device on the user's Tailscale network, and the Jupyter password keeps the others out. A user with devices they do not fully trust can add a second lock:

1. In the console, note the names of Muse's machine and the PC.
2. Under Access controls, add a rule that allows only Muse's machine to reach the PC on TCP port 8888. Keep the other rules. If the policy currently allows everything, the first limiting rule changes the whole network, so read Tailscale's documentation before saving.
3. Check that Muse still connects and another device does not. If the bridge breaks, undo the rule first.

Remove devices that are no longer used.
