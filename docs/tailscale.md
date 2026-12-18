# Tailscale

This document explains Tailscale installation, setup, connectivity testing, and firewall rules. In this project, Tailscale is used solely to connect to Jupyter on the local PC.

## Prerequisites / inputs

- Tailscale is installed on the Windows PC (if not yet installed, install it manually following Step 2 of `docs/install-steps.md`).
- Your Windows PC's Tailscale IP (placeholder `<tailscale-ip>`), placed in local config files and never into the repo.
- **If you do not have a Tailscale account yet, register a free account first**: sign up at `https://login.tailscale.com/` before downloading and installing, so you do not install it only to discover you have no account to sign in with.

## Steps / rules / output

### Installation and setup

- Configure Tailscale with `--unattended=true` so it stays connected unattended.
- Tailscale has only one purpose: connecting to Jupyter on the local PC, nothing else.
- Find your Tailscale IP: press `Win + R`, type `cmd`, press Enter to open Command Prompt; type `tailscale ip -4` and press Enter; the `100.x.x.x` address displayed is your Tailscale IP.

### Disable key expiry on both devices (Muse handles this)

- Tailscale device keys expire after 180 days by default; on the day they expire, the tunnel silently drops and Muse can no longer reach your PC. Make sure to complete this step after installing Tailscale, otherwise it will mysteriously disconnect six months later.
- You do not need to do this manually: tell your Muse "Disable key expiry on both Tailscale devices for me", and Muse will open the Tailscale admin console (`https://login.tailscale.com/admin/machines`) in the cloud browser, sign in using the Google credentials stored in the chat password card (the cloud browser is separate from the browser on your PC, so it requires a separate sign-in; if 2-step verification (2FA) prompts, you will be asked to confirm), and turn off key expiry (Disable key expiry) on each machine.
- Both devices must be updated: (1) your Windows PC; (2) the VM where your Muse runs (Muse's Tailscale node). Updating only one will still break the tunnel when the other expires.
- Acceptance check: both devices in the admin console show "Key expiry disabled".

### Connectivity testing (important: direct tests give false signals)

- **Direct `curl`/ping to the tailnet IP will always fail; this is a false signal and does not mean the connection is down.** Do not judge connectivity based on that result.
- **The only valid connectivity test is logging in with `jupyter/driver.py`.** If driver login succeeds, the tunnel works; if it fails, isolate the breakpoint in `fix-bridge`'s check order (Tailscale → Jupyter → Tray → kernel count).
- Clarification on what "the runtime's proxy" means: `driver.py` reads the runtime's `HTTPS_PROXY` environment variable; only when the proxy hostname is the known runtime egress proxy (`hatch-egress-proxy`) does it rewrite the port to `3130`, while any other custom proxy is used as-is (see `_proxy_url` in `driver.py`). If you run the driver directly in your own environment without `HTTPS_PROXY` set, it connects directly with no proxy. **The proxy is only an internal transport mechanism in the driver, not an alternate test** -- do not treat proxy checks as a pass/fail signal; driver login is the acceptance check.
- If driver login fails, first confirm the Tailscale icon shows Connected and the IP has not changed, then check the Jupyter side.

### Firewall rules

Following Step 7 of `docs/install-steps.md`, create three system firewall rules opening port 8888 only to the Tailnet range:

| Rule | Purpose |
|---|---|
| `MuseBridge-Allow-Tailnet` | Allow the Tailnet range (`100.64.0.0/10` and localhost `127.0.0.1`) to access port 8888 |
| `MuseBridge-Block-LAN` | Block private LAN subnets (`10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`) from accessing port 8888 |
| `MuseBridge-Block-Public` | Block the Public network profile from accessing port 8888 |

Rule names, port, and allowed ranges are fixed and created in Step 7; do not modify them manually.

**If a Windows Firewall prompt pops up, check only Private networks and never check Public networks.** Jupyter only needs to be allowed on Tailscale (Private); checking Public exposes port 8888 externally, which is unnecessary and unsafe. Because Step 7 already creates the system firewall rules, this prompt normally will not appear.

### What to do if the tunnel drops mid-task

If the Tailscale tunnel drops while Muse is running a task on your PC (for example, the PC went to sleep, the network disconnected, or Tailscale dropped on its own), follow this order instead of rushing to rerun the task:

1. **Wait a moment**: Wait for Tailscale to return to Connected (after a laptop wakes up or network connectivity returns, Tailscale usually reconnects on its own).
2. **Re-check**: Log in with `jupyter/driver.py` to confirm the channel is back.
3. **Read the status file before deciding whether to rerun**: If a long task was running, read its status file first (the WMI long-task status file; see the daily local operations guide in [docs/setup-muse-local.md](setup-muse-local.md)) to see if the task is still running, already finished, or actually gone.
4. **Only re-dispatch if the task is truly gone**: If the status file shows the task is still running or completed, do not re-dispatch (that would run it twice); only re-dispatch if the status file is unreadable or clearly shows the task is gone.

### Notes

- If the PC is shut down or Tailscale is disconnected, the tunnel drops and Jupyter becomes unreachable; check PC power and Tailscale connection status first.
- After sleep/disconnection, the tunnel drops; wait for Tailscale to recover after waking or reconnecting before connecting to Jupyter.
- **When a laptop lid is closed or the PC enters sleep, the tunnel will definitely drop** and Muse cannot connect during that time; after waking, wait until Tailscale shows Connected before asking Muse to resume work.
- **What to do if the Tailscale IP changes**: The IP normally stays the same across reboots, but may change on a different network. Recovery steps: run `tailscale ip -4` to check the new IP and tell your Muse; then update `host` in `jupyter/config.json` to the new IP and rerun `scripts/check-all` to confirm everything passes.

## Self-check / acceptance

- Tailscale is configured with `--unattended=true` and its status is connected.
- Key expiry is disabled on both devices (Windows PC + Muse VM), showing "Key expiry disabled" in the admin console.
- Connectivity check via `jupyter/driver.py` login succeeds (direct `curl`/ping failures do not count as failures and are a known false signal).
- All three firewall rules are created (`MuseBridge-Allow-Tailnet`, `MuseBridge-Block-LAN`, `MuseBridge-Block-Public`), port 8888 is open only to the Tailnet range (`100.64.0.0/10` and localhost), and Jupyter binds only to the Tailscale IP.
- During disconnect troubleshooting, issues are isolated in order: check PC power and Tailscale status first, then Jupyter.
- When the tunnel drops mid-task, wait first, re-test, and read the status file, re-dispatching only if the task is truly gone.
