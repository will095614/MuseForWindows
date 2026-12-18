# Browser preferences (browser)

This document explains browser preferences: prefer the cloud browser, and use the device browser only when necessary.

## Prerequisites / inputs

- The task requires a browser (for example, dispatching a task to web Gemini or AI Studio, looking up information, or opening a webpage).
- You understand the difference between the cloud browser and the device browser: the cloud browser runs on Muse's VM; the device browser is Chrome on the user's own PC.

## Steps / rules / output

### Basic principles

- **Use Muse's cloud browser whenever possible for browser work**; do not open the user's Chrome.
- Only use the device browser (the user's local Chrome) when:
  - the task requires a login session on local Chrome, or
  - the task requires local files.
- If the user asks to use the device browser, follow their request.

### Login state for web Gemini / AI Studio

- Logins for both web Gemini and AI Studio are saved in the cloud browser's default profile.
- When dispatching a task to web Gemini or AI Studio, use the cloud browser; do not switch to the user's local Chrome because of login issues.

## Self-check / acceptance

- Routine browser work uses the cloud browser without opening the user's Chrome unprompted.
- When local Chrome login state or local files are required, you can explain why the device browser is necessary.
- Web Gemini / AI Studio task dispatches use the cloud browser and login sessions work properly.
