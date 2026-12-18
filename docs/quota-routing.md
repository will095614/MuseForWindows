# Quota routing (quota-routing)

This document explains which tasks go to which quota pool, the decision tree, and what to check before every dispatch. Core principle: **Each of the four quota pools is consumed independently and never mixed; ask for the model/tier before dispatching (for all three dispatch platforms, listing the options directly when asking; skip if the user already directly specified one for this task).**

## Prerequisites / inputs

- Task content: what needs to be done, whether Muse can do it directly itself, whether vision is needed, and roughly how hard it is.
- Whether the user has already directly specified a model/tier for this task (skip asking if already specified; web Gemini requires confirming model and thinking level, agy's tier is the model ID itself, and AI Studio requires confirming model and thinking level).
- The tiers across the three dispatch platforms differ and **must not be copied between platforms**.

## Steps / rules / output

### Division across the four pools

| Pool | Tasks handled | Quota consumed |
|---|---|---|
| Muse (Muse subscription) | Task breakdown, verification, reporting, and local work (directly via local Jupyter: small scripts, commands, reading/writing files) | Muse subscription quota |
| agy Pro pool | Hard coding (large refactors, complex logic, batch tasks) that Muse cannot do directly itself | agy Pro pool quota |
| web Gemini | Tasks the user wants dispatched to web Gemini (quick Q&A, non-local tasks, or vision/image understanding) | web quota |
| AI Studio Playground | Pure conversation tasks (Q&A, writing, analysis; no app writing, no dependency on local files) | AI Studio subscription quota (No API key selected, no paid key bound) |

### Decision tree

```
Task arrives
  │
  ├─ Can Muse do it directly? (task breakdown, verification, reporting, or local work: small scripts, commands, local file I/O)
  │     → Yes, do it directly (local work follows docs/setup-muse-local.md: always headless/no PowerShell pop-ups via `CREATE_NO_WINDOW` or `ShowWindow = 0`; short tasks in kernel, long tasks via WMI + status file).
  │       Do not dispatch a task, do not ask for a tier, and do not proactively suggest or push dispatching to agy. Dispatching is not the default.
  │
  ├─ Hard coding (large refactors, complex logic, batch tasks) that Muse cannot do directly? → agy -p (see call-agy.md)
  │     Before dispatching: ask for model/tier and list options directly (see table below)
  │     During task: 5-minute built-in check loop for long runs (foreground without timer for short tests)
  │
  ├─ User chooses web Gemini (quick Q&A, non-local tasks, or vision/image understanding)? → web Gemini (see call-gemini-web.md)
  │     Before dispatching: ask for model + thinking level and list options directly (see table below); transfer any PC image via local Jupyter first
  │     During task: 5-minute built-in check loop for long runs (foreground without timer for short tests); return the complete reply and let the user decide what to do next
  │
  └─ Pure conversation, no app writing, no local-file dependency? → AI Studio Playground (see skills/call-ai-studio/SKILL.md)
        Before dispatching: ask for mainstream Gemini LLM model + thinking level and list options directly (see table below)
        Mid-task: check free quota first (No API key selected); inspect System instructions on Playground (write directly only if empty, ask user before overwriting custom content); use 5-minute built-in check loop for long runs (foreground without timer for short tests)
```

### Tiers across the three dispatch platforms (do not cross-apply)

**For agy, the tier is the model ID itself** (Orchestrator Neon/Carbon have no tier; Gemini 4 Neon/Hydrogen low/medium/high/xhigh, Gemini 4 Carbon low/medium/high, Claude Opus 5.5 low/medium/high, and Claude Sonnet 5.5 low/medium/high are each a separate model ID); **for web Gemini, the tier is model (Hydrogen / Neon) + thinking level (Low / Medium / High)**; **for AI Studio, the tier is mainstream Gemini LLM chat model + thinking level (Low / Medium / High / Extra High)**. List the options directly when asking rather than asking an open question and waiting.

| Platform | Models | Thinking level |
|---|---|---|
| agy `-p` (local CLI) | Ask the user and list options directly (`gemini-pro-orchestrator-neon`, `gemini-pro-orchestrator`, Gemini 4 Neon/Hydrogen/Carbon tiers, Claude Opus 5.5 / Sonnet 5.5 tiers; or use what was specified for this task) | The tier is the model ID itself (see above); `--effort` cannot be used with tiered models or orchestrator |
| web Gemini | Hydrogen / Neon (Carbon is paywalled, **not selectable**) | Low / Medium / High, 3 tiers (ask the user before dispatching) |
| AI Studio Playground | Ask the user and list mainstream Gemini LLM chat models (Carbon and any `Paid` model are **not selectable**; menu changes over time, so follow the live menu on the page) | Low / Medium / High / Extra High, 4 tiers (ask the user before dispatching) |
| agy IDE (user pastes manually) | Neon | extra high (user selects in the IDE; CLI cannot dispatch to IDE conversations) |

### Pre-dispatch checklist

Verify each item before dispatching; if anything is missing, stop and ask instead of forcing the dispatch:

1. Which quota pool does the task belong to? (Determine via the decision tree.)
2. Has the user already directly specified a model/tier for this task? Skip if already specified; otherwise ask first, **listing the options directly when asking**, and wait for an answer before dispatching. Web Gemini: model (Hydrogen / Neon) + thinking level (Low / Medium / High); agy: full model/tier options from `agy models`; AI Studio: mainstream Gemini LLM chat models + thinking level (Low / Medium / High / Extra High).
3. Do the model and thinking level tiers match the right platform's system? (Web Gemini's 3 tiers and AI Studio's 4 tiers must not be applied to agy, and vice versa.)
4. agy dispatch: Has the user confirmed the complete list? Is the prompt file written? Are you using single-line `-p` with a headless WMI wrapper (`ShowWindow = 0` + `-WindowStyle Hidden`)?
5. Web Gemini dispatch: Do the UI selectors match the chosen model + thinking level? (New chats reset them, so check again before every dispatch.) If an image is on the PC, has it been transferred via local Jupyter first?
6. AI Studio dispatch: Is the API key status "No API key selected" (free quota)? Do the model and thinking level match what was chosen? Is System instructions checked on Playground (written directly only when empty; asked user before overwriting any existing custom text)?

### Periodic progress monitoring rule (all dispatched & WMI long tasks)

- **Regular / long tasks:** Whenever Muse dispatches a task (`call-agy`, `call-gemini-web`, `call-ai-studio`) or launches a long WMI task (see [docs/setup-muse-local.md](setup-muse-local.md)), set up **Muse's built-in recurring timer / scheduled loop (default: every 5 minutes)** to check progress and send detailed progress reports to the user. **Clear / cancel Muse's built-in timer immediately when the task ends (succeeds, fails, hits quota, or is killed).**
- **Simple test or short tasks:** If Muse judges the task is a quick test or short task, do **not** create a recurring timer; treat it as a **foreground priority task** and finish it directly.

### Login expiration checklist for web Gemini / AI Studio

Login state for web Gemini and AI Studio is stored in the cloud browser's profile, and dispatches will fail once expired. Check these items before every dispatch:

1. Open the target service (web Gemini or AI Studio Playground) in the cloud browser and confirm it is still signed in to the user's Google account; if signed out, sign back in within the cloud browser using the credentials stored in the chat password card (asking the user to assist with 2-step verification (2FA)), and do not force a dispatch with an expired session.
2. Confirm the selectors match this dispatch: for web Gemini, model (Hydrogen / Neon) and thinking level (Low / Medium / High); for AI Studio, mainstream Gemini LLM model and thinking level (Low / Medium / High / Extra High), plus API key status at "No API key selected". Any of these settings can reset, so verify them again before every dispatch.
3. For recovering from expired agy credentials, see [call-agy.md](call-agy.md): ask the user to interactively sign in to agy again on the Windows PC, then rerun the dispatch.

### Quota constants (hardcoded in skills; no need to re-check every time)

- agy models: The tier is the model ID itself (live-verified `agy models` list: `gemini-pro-orchestrator-neon`, `gemini-pro-orchestrator`, Gemini 4 Neon/Hydrogen `low`/`medium`/`high`/`xhigh`, Gemini 4 Carbon `low`/`medium`/`high`, Claude Opus 5.5 `low`/`medium`/`high`, Claude Sonnet 5.5 `low`/`medium`/`high`); `--effort` cannot be added to tiered models or orchestrator; only for hard coding that Muse cannot do directly itself, ~16,000 input tokens of fixed overhead per dispatch, suited for batch tasks.
- Web Gemini models: Hydrogen / Neon; thinking levels Low / Medium / High; Carbon is paywalled and not selectable.
- AI Studio models: List mainstream Gemini LLM chat models from the live Playground menu (not non-chat models such as Image, Video, Music, Embedding, or Robotics); thinking levels Low / Medium / High / Extra High; Carbon and any `Paid` model are not selectable; use only subscription quota ("No API key selected"), never select/link a paid key, and stop and report if you see "Link a paid API key" or "Set up billing".

## Self-check / acceptance

- Can explain the division across the four pools and the decision tree, and determine which pool a new task belongs to.
- Local work runs directly via local Jupyter first (see [docs/setup-muse-local.md](setup-muse-local.md)), strictly headless without flashing visible PowerShell/console windows; only hard coding that Muse cannot do directly itself goes to agy. Never dispatch to agy first and ask for the tier afterward.
- Can explain the differences in tiers across the three dispatch platforms and does not apply web Gemini's 3 tiers (Low/Medium/High) or AI Studio's 4 tiers to agy; asks for the model/tier before dispatching on all three platforms, listing the options directly when asking (unless already directly specified by the user for that task).
- Checks off every item on the pre-dispatch checklist before dispatching; when the user has not specified a model/tier, asks first with options listed directly before dispatching (web Gemini: model + thinking level; agy: full `agy models` options; AI Studio: mainstream Gemini LLM chat models + thinking level).
- Confirmed free quota ("No API key selected") and checked System instructions on Playground (write directly only if empty; ask before overwriting custom content) before dispatching to AI Studio, and did not select/link a paid key.
- Applied Muse's 5-minute built-in check loop with detailed progress reports for long tasks and cleared the timer on completion (or handled quick/short tasks in foreground without a timer).
- Respected the user's choice of web Gemini without second-guessing difficulty, and transferred any PC image via local Jupyter before uploading.
