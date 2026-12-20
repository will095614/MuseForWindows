# Quota routing (quota-routing)

This document explains which tasks go to which enabled channel, the decision tree, and what to check before every dispatch. Core principle: **Each enabled channel's quota is consumed independently and never mixed; enabled channels are recorded by call-init in models.md; ask for the model/tier before dispatching (for all three dispatch platforms, listing the options directly when asking; skip if the user already directly specified one for this task).**

## Prerequisites / inputs

- Task content: what needs to be done, whether Muse can do it directly itself, whether vision is needed, and whether the user chose a specific dispatch channel (Muse does not judge task difficulty).
- Whether the user has already directly specified an account (for `agy`) and/or a model/tier for this task (always check `models.md` and active account/billing state first; skip asking only the fields already specified; web Gemini requires confirming model/mode and thinking level unless `Auto`, agy's tier is the model ID itself, and AI Studio requires confirming model and per-model thinking level).
- The tiers across the three dispatch platforms differ and **must not be copied between platforms**.

## Steps / rules / output

### Division across enabled channels

| Pool | Tasks handled | Quota consumed |
|---|---|---|
| Muse (Muse subscription) | Task breakdown, verification, reporting, and local work (directly via local Jupyter: small scripts, commands, reading/writing files) | Muse subscription quota |
| agy pool | Coding tasks the user chooses to dispatch to agy | agy pool quota |
| web Gemini | Tasks the user wants dispatched to web Gemini (quick Q&A, non-local tasks, or vision/image understanding) | web quota |
| AI Studio Playground | Pure conversation tasks (Q&A, writing, analysis; no app writing, no dependency on local files) | AI Studio billing mode recorded by `call-init` |

### Decision tree

```
Task arrives
  │
  ├─ User chose to dispatch this coding task to agy? → agy -p (see call-agy.md)
  │     First verify agy is marked enabled in models.md (if not enabled, tell the user and offer direct local Jupyter or installing agy + call-init).
  │     Before dispatching: run `agy login --status` headless, report active account, ask account + model/tier from models.md (listing options directly)
  │     During task: 5-minute built-in check loop for long runs (foreground without timer for short tests)
  │
  ├─ User chose web Gemini (quick Q&A, non-local tasks, or vision/image understanding)? → web Gemini (see call-gemini-web.md)
  │     Before dispatching: verify enabled in models.md, ask for mode/model + thinking level (none for Auto) listing options directly from models.md; transfer any PC image via local Jupyter first
  │     During task: 5-minute built-in check loop for long runs (foreground without timer for short tests); return the complete reply and let the user decide what to do next
  │
  ├─ Pure conversation, no app writing, no local-file dependency (user chose AI Studio or pure text chat)? → AI Studio Playground (see skills/call-ai-studio/SKILL.md)
  │     Before dispatching: verify enabled in models.md, ask for mainstream Gemini LLM model + per-model thinking level listing options directly from models.md
  │     Mid-task: check billing mode & Run-settings match `models.md`; inspect System instructions on Playground (write directly only if empty, ask user before overwriting custom content); use 5-minute built-in check loop for long runs (foreground without timer for short tests)
  │
  └─ Default (planning, verification, reporting, everyday local PC work: small scripts, commands, local file I/O, and anything the user did not ask to dispatch)
        → Muse handles directly (local work follows docs/setup-muse-local.md: always headless/no PowerShell pop-ups via `CREATE_NO_WINDOW` or `ShowWindow = 0`; short tasks in kernel, long tasks via WMI + status file).
          Do not dispatch a task, do not ask for a tier, and do not proactively suggest or push dispatching to agy. Dispatching is not the default.
```

### Tiers across the three dispatch platforms (do not cross-apply)

**For agy, the tier is the model ID itself** (Orchestrator Neon/Carbon have no tier; example: Neon/Helium/Hydrogen low/medium/high/xhigh and Carbon low/medium/high are each a separate model ID); **for web Gemini, the tier is mode/model + per-mode thinking level (example: Auto with no thinking choice; Helium / Neon with Low / Medium / High)**; **for AI Studio, the tier is mainstream chat model + per-model thinking level (example: Neon/Hydrogen Low–Extra High, Helium Minimal–Extra High, Carbon Paid Low–High)**. Read the cloud-workspace `models.md` (written by `call-init`, same directory as `driver.py`'s `config.json`) before asking and list options from it; if it is missing or stale, remind the user to re-run `call-init` instead of guessing. Example only (checked 2026-12-20 on one account); actual availability depends on the user's subscription tier and comes from the `call-init` model inventory check. If the live menu differs from this example, the live check wins. Default routing preference (user may override): model strength order Carbon > Neon > Helium > Hydrogen > Flash; within agy, Neon xhigh ranks above Orchestrator Neon. Do not use Flash models for dispatch. List the options directly when asking rather than asking an open question and waiting.

| Platform | Models | Thinking level |
|---|---|---|
| agy `-p` (local CLI) | Ask the user and list options directly from cloud-workspace `models.md` (example: `gemini-pro-orchestrator-neon`, `gemini-pro-orchestrator`, Neon/Helium/Hydrogen/Carbon tiers; or use what was specified for this task) | The tier is the model ID itself (see above); `--effort` cannot be used with tiered models or orchestrator |
| web Gemini | Example: Auto / Helium / Neon (Carbon may be locked on some accounts; unlocked means selectable); actual options from `models.md` | Example: Low / Medium / High per mode from `models.md` (`Auto` has no thinking choice; ask the user before dispatching) |
| AI Studio Playground | Ask the user and list mainstream Gemini LLM chat models from `models.md` (Carbon and any `Paid` model are selectable only if `models.md` records them as available under the user's billing setup; no Flash; follow the live menu on the page) | Per model in `models.md` (example: Neon/Hydrogen Low–Extra High, Helium Minimal–Extra High, Carbon Paid Low–High; ask the user before dispatching) |
| agy IDE (user pastes manually) | Neon | extra high (user selects in the IDE; CLI cannot dispatch to IDE conversations) |

### Pre-dispatch checklist

Verify each item before dispatching; if anything is missing, stop and ask instead of forcing the dispatch:

1. Which quota pool does the task belong to? (Determine via the decision tree, and confirm that channel is marked **enabled** in cloud-workspace `models.md`.)
2. Always read cloud-workspace `models.md` first (even when the user pre-specified options) to verify channel enabled status, recorded account label(s), billing mode, and model eligibility. Skip asking only the fields the user already specified for this task; otherwise ask first, **listing the options directly from `models.md`**, and wait for an answer before dispatching: for `agy`, active account via `agy login --status` + account choice + model/tier IDs; for web Gemini, mode/model + per-mode thinking level (none for `Auto`); for AI Studio, mainstream chat models + per-model thinking level. Do not use Flash models.
3. Do the model and thinking level tiers match the right platform's system? (Web Gemini's per-mode thinking levels and AI Studio's per-model thinking levels must not be applied to agy, and vice versa.)
4. agy dispatch: Did you run `agy login --status`, report the active account, and confirm/switch the account via `logout -> login` if needed? Has the user confirmed the complete list? Is the prompt file written? Are you using single-line `-p` with a headless WMI wrapper (`ShowWindow = 0` + `-WindowStyle Hidden`)?
5. Web Gemini dispatch: Do the UI selectors match the chosen model + thinking level (or `Auto`, no thinking choice)? (New chats reset them, so check again before every dispatch.) If an image is on the PC, has it been transferred via local Jupyter first?
6. AI Studio dispatch: Does the API key status match the billing mode (and key/project label, if any) recorded in `models.md`? Do the model, thinking level, and Run-settings defaults match what was chosen/recorded? Is System instructions checked on Playground (written directly only when empty; asked user before overwriting any existing custom text)?

### Periodic progress monitoring rule (all dispatched & WMI long tasks)

- **Regular / long tasks:** Whenever Muse dispatches a task (`call-agy`, `call-gemini-web`, `call-ai-studio`) or launches a long WMI task (see [docs/setup-muse-local.md](setup-muse-local.md)), set up **Muse's built-in recurring timer / scheduled loop (default: every 5 minutes)** to check progress and send plain-language progress reports to the user. **Clear / cancel Muse's built-in timer immediately when the task ends (succeeds, fails, hits quota, or is killed).**
- **Simple test or short tasks:** If Muse judges the task is a quick test or short task, do **not** create a recurring timer; treat it as a **foreground priority task** and finish it directly.

### Login expiration checklist for web Gemini / AI Studio

Login state for web Gemini and AI Studio is stored in the cloud browser's profile, and dispatches will fail once expired. Check these items before every dispatch:

1. Open the target service (web Gemini or AI Studio Playground) in the cloud browser and confirm it is still signed in to the user's Google account; if signed out, sign back in within the cloud browser using the credentials stored in the chat password card (asking the user to assist with 2-step verification (2FA)), and do not force a dispatch with an expired session.
2. Confirm the selectors match this dispatch: for web Gemini, the mode/model and thinking level recorded in `models.md`; for AI Studio, the mainstream chat model and thinking level recorded in `models.md`, plus API key status matching the billing mode recorded in `models.md` (subscription quota = "No API key selected", or the user's own key/project). Any of these settings can reset, so verify them again before every dispatch.
3. For recovering from expired agy credentials, see [call-agy.md](call-agy.md): re-sign in via the verified `agy login --no-browser` cloud-browser route (or let the user sign in interactively on the Windows PC if they prefer), re-check `agy login --status` and `agy models`, then rerun the dispatch.

### Model availability (checked by call-init into cloud-workspace `models.md`)

- agy models: The tier is the model ID itself (example `agy models` list: `gemini-pro-orchestrator-neon`, `gemini-pro-orchestrator`, Neon/Helium/Hydrogen `low`/`medium`/`high`/`xhigh`, Carbon `low`/`medium`/`high`); `--effort` cannot be added to tiered models or orchestrator; a fixed input-token overhead (no official fixed figure; measure via /context)
- Web Gemini models (example): Auto (no thinking choice) / Helium / Neon (thinking levels Low / Medium / High); Carbon may be locked on some accounts; unlocked means selectable.
- AI Studio models: List mainstream chat models from `models.md` / the live Playground menu (not non-chat models such as Image, Video, Music, Embedding, or Robotics; example Neon/Hydrogen Low–Extra High, Helium Minimal–Extra High, Carbon Paid Low–High); Carbon and any `Paid` model are selectable only if recorded available under the user's billing mode; do not use Flash models; use only the billing mode recorded in `models.md`; never select/link a new paid key or enable billing without the user's explicit approval, and stop and report if you see "Link a paid API key" or "Set up billing".

## Self-check / acceptance

- Can explain the division across enabled channels and the decision tree, and determine which pool a new task belongs to.
- Local work runs directly via local Jupyter first (see [docs/setup-muse-local.md](setup-muse-local.md)), strictly headless without flashing visible PowerShell/console windows; agy is used when the user chooses to dispatch a task there; Muse does not judge difficulty and there is no compute-escalation rule. Never dispatch to agy first and ask for the account or tier afterward.
- Can explain the differences in tiers across the three dispatch platforms and does not apply web Gemini's thinking levels or AI Studio's per-model thinking levels to agy; asks for account (for agy) and model/tier before dispatching on all three platforms, listing the options directly from `models.md` when asking (skipping only fields already specified by the user for that task).
- Checks off every item on the pre-dispatch checklist before dispatching; when the user has not specified a model/tier, asks first with options listed directly from `models.md` before dispatching (web Gemini: mode/model + per-mode thinking level, none for Auto; agy: active account via `agy login --status` + account choice + model/tier options from `models.md`; AI Studio: mainstream Gemini LLM chat models + per-model thinking level).
- Confirmed billing mode matches `models.md` and checked System instructions on Playground (write directly only if empty; ask before overwriting custom content) before dispatching to AI Studio, and did not select/link a paid key.
- Applied Muse's 5-minute built-in check loop with plain-language progress reports for long tasks and cleared the timer on completion (or handled quick/short tasks in foreground without a timer).
- Respected the user's choice of web Gemini without second-guessing difficulty, and transferred any PC image via local Jupyter before uploading.

## More failure routes

- Monitoring disconnect (Jupyter/Tailscale/browser/PC sleep) means dispatch state is unknown, not dead: reconnect and check the original PID/log/chat before killing or re-sending. One dispatch per workspace/channel chat at a time.
- Record exact quota/rate-limit errors and any reset/retry time shown, and save partial replies before closing dialogs or clearing timers. Daily quota, short rate-limit, 503/overload, and spend-cap/prepay errors are different routes; temporary retries only if pre-approved, at most twice with backoff.
- Before dispatch, confirm the channel is enabled in `models.md` and the signed-in account label matches the recorded label (for `agy`, one of the recorded account labels in `models.md` as chosen by the user).

**Multiple agy accounts (separate quota pools):** Some users keep several Google accounts for agy and switch between them to use each account's quota pool. During initial setup and in `call-init`, ask whether the user has additional Google accounts they want to add for agy, and record all account labels (never credentials) and per-account `agy models` inventories in `models.md`. You can prepare each Google account ahead of time (saving credentials in the chat password card and clearing first-time onboarding/terms); because `agy` stores only one active CLI session at a time, switching accounts is done with `agy logout` (clears saved credentials) followed by `agy login` for the next account. Do not back up or swap the token file (`C:\Users\<user>\.gemini\antigravity-cli\antigravity-oauth-token`) as a switching procedure — credential custody for that is undecided. Verified on agy 1.6.1: `agy login --status` prints the currently signed-in account (exit 0 signed in / 1 not), `agy login --no-browser` prints a sign-in URL and accepts a pasted authorization code instead of opening a browser, `agy logout` clears saved credentials, and `agy usage --json` reports account quota (optional: run headless when the user asks to inspect remaining quota or when diagnosing quota errors). Sign-in route: run `agy login --no-browser` headless via a persistent `JupyterKernel` `subprocess.Popen` stdin pipe (see [docs/call-agy.md](call-agy.md)), open the printed URL in the cloud browser, sign in with the password-card credentials, then paste the authorization code from the callback page back to agy. **Verified end-to-end on 2026-12-21** (logout, `--no-browser` URL, cloud-browser password-card sign-in, authorization code fed back, sign-in restored with `agy models` normal). That run did not trigger 2-step verification; if 2-step verification appears, it shows on the cloud-browser page and the user assists (prefer phone confirmation / Google Prompt, or passkey/code cooperation as needed; never ask for passwords or backup recovery codes in chat) — that part has not been encountered yet. If any step behaves differently, stop and report instead of improvising. Before every agy dispatch, run `agy login --status`, tell the user which account is currently signed in (or if signed out), ask which account this run should use (skip asking only if already specified), and still ask model/tier as usual; if they pick a different account or are signed out, switch via logout -> login first and re-check `--status` and `agy models` before dispatching.
