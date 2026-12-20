# Desktop automation (desktop-automation)

> **Experimental: The contents of this document are not deployed, not tested, and excluded from the initial release installation scope.** What follows describes directions under evaluation, not finished features; do not use this as an installation guide.

> **Headless-only local execution:** Any command Muse runs on the user's Windows PC (checks, diagnostics, repairs, dispatches) must run strictly headless (no visible PowerShell/console window; this is about local execution, not headless browsers) - Python `subprocess` with `creationflags=subprocess.CREATE_NO_WINDOW`; PowerShell with `-NoProfile -WindowStyle Hidden` combined with `CREATE_NO_WINDOW` (kernel subprocess) or WMI `ShowWindow = [uint16]0` (`-WindowStyle Hidden` alone still flashes a window); WMI launches with both `Win32_ProcessStartup` `ShowWindow = [uint16]0` and `-WindowStyle Hidden`. Never pop a PowerShell/console window on the user's desktop. Full rule: `docs/setup-muse-local.md` (Headless-only execution rule).

## Prerequisites / inputs

- Understand that this document is an evaluation record, not an operations manual.
- Candidates under evaluation: Cua Driver and Vercel Labs agent-desktop, being evaluated as alternatives with no decision yet on which to install.
- Target concept: Muse drives local Antigravity to operate Cua Driver, while Muse also drives web Gemini to read screenshots and return content and coordinates, then hands back to Antigravity for execution; vision consumes the web quota, while the agy pool is spent only on judgment and execution.

## Steps / rules / output

### Cua Driver: documented official path (not deployed)

1. Install Cua Driver using its PowerShell installation script.
2. Run `cua-driver mcp-config --client antigravity`.
3. Merge into `%USERPROFILE%\.gemini\config\mcp_config.json`, **backing up the original file before merging**.

The steps above reflect only the documented official path and have not yet been deployed or verified on a live machine.

### agent-desktop: under evaluation

- Vercel Labs agent-desktop is under evaluation; no adoption decision has been made yet.
- Until a decision is made, do not install it and do not add it to the official installation flow.

### Semi-manual loop concept (untested)

- Web Gemini reads screenshots and returns content and coordinates; agy only performs judgment and execution.
- This loop is semi-manual and untested, and is excluded from the initial release.

### Initial release scope

- Desktop automation is **excluded from the initial release**: it is undeployed and untested, and including it in the initial release would be misleading.
- The initial release scope covers only the local Jupyter path (see README).

## Self-check / acceptance

- Can state that this document is an experimental evaluation and not part of the initial release.
- Do not use or present Cua Driver or agent-desktop as installed or verified features.
- If deployed in the future, it must pass live testing first, and this document must be rewritten as formal operational documentation and pass acceptance checks before being included in a release.

## Failure routes (experimental)

- Before installing anything here, confirm with the user that this is experimental. Back up `mcp_config.json` before editing, validate the JSON after editing, and know how to restore the backup.
- If a screenshot contains secrets, stop and do not forward it. Confirm before any destructive click. Never approve UAC/admin prompts on the user's behalf.
