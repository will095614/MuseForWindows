# Browser preferences (browser)

> **Headless-only local execution:** Any command Muse runs on the user's Windows PC (checks, diagnostics, repairs, dispatches) must run strictly headless (no visible PowerShell/console window; this is about local execution, not headless browsers) - Python `subprocess` with `creationflags=subprocess.CREATE_NO_WINDOW`; PowerShell with `-NoProfile -WindowStyle Hidden` combined with `CREATE_NO_WINDOW` (kernel subprocess) or WMI `ShowWindow = [uint16]0` (`-WindowStyle Hidden` alone still flashes a window); WMI launches with both `Win32_ProcessStartup` `ShowWindow = [uint16]0` and `-WindowStyle Hidden`. Never pop a PowerShell/console window on the user's desktop. Full rule: `docs/setup-muse-local.md` (Headless-only execution rule).

This document explains browser preferences: prefer the cloud browser, and use the device browser only when necessary.

## Prerequisites / inputs

- The task requires a browser (for example, dispatching a task to web Gemini or AI Studio, looking up information, or opening a webpage).
- You understand the difference between the cloud browser and the device browser: the cloud browser runs on Muse's VM; the device browser is Chrome on the user's own PC.

## Steps / rules / output

### Basic principles

- **Use Muse's cloud browser whenever possible for browser work**; do not open the user's Chrome.
- Only use the device browser (the user's local Chrome) when:
  - the task requires a login session on local Chrome, or
  - the task requires local files in a way that cannot be transferred (note: web Gemini image tasks do **not** qualify — fetch the PC image via local Jupyter and upload it in the cloud browser; see [call-gemini-web.md](call-gemini-web.md)). If the device browser is truly needed, ask the user to open Chrome themselves rather than launching it from a kernel.
- If the user asks to use the device browser, follow their request.

### Login state for web Gemini / AI Studio

- Logins for both web Gemini and AI Studio are saved in the cloud browser's default profile.
- If web Gemini and AI Studio use different Google accounts, add the second Google account inside the same cloud browser default profile (via the Google account avatar -> **Add another account**) and switch via the Google account avatar or `/u/<n>` URL index, recording each channel's account label (and `/u/<n>` index if used) in `models.md` and verifying the displayed account matches before every dispatch.
- When dispatching a task to web Gemini or AI Studio, use the cloud browser; do not switch to the user's local Chrome because of login issues.

## Self-check / acceptance

- Routine browser work uses the cloud browser without opening the user's Chrome unprompted.
- When local Chrome login state or local files are required, you can explain why the device browser is necessary.
- Web Gemini / AI Studio task dispatches use the cloud browser and login sessions work properly.

## Failure routes

- If the cloud browser profile/cookies were cleared, a tab crashes, an upload approval stalls, or a download fails: recover the cloud session (re-run `call-init` for that channel) instead of switching to the user's local Chrome. Local Chrome is used only when the user explicitly asks or the task truly needs local login/files.
