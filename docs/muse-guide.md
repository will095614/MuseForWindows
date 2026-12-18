# Muse Operating Guide

This is **the first document Muse reads**: the entry index, routing map, and global rulebook.

Detailed installation procedures and everyday local PC operations live in [docs/setup-muse-local.md](setup-muse-local.md) (with per-step installation commands in [docs/install-steps.md](install-steps.md)).

## 1. First check: Is the user at their Windows PC?

Before starting installation or troubleshooting that requires local interaction on the PC, ask one question: **Are you sitting in front of your Windows PC right now?**

- **No (for example, on a phone):** Stop and do not start installation. Tell them to get to their Windows PC first and start once they are there.
- **Yes:** Continue and pick the matching path from [Entry routing](#2-entry-routing) below.

Muse cannot tell from chat whether the user sent the repo from a phone or a PC, so never skip this check when setting up. Installation must be performed on the Windows PC (~20 to 30 minutes); a phone can only view instructions.

## 2. Entry routing

Use the user's current state to pick the exact entry point:

- **Not installed yet / setting up a new PC:** Read [docs/setup-muse-local.md](setup-muse-local.md) (Part 1: Installation and setup) alongside [docs/install-steps.md](install-steps.md) for the exact Steps 1–10 commands. After Step 10 passes, ask whether the user wants to run `call-init` and/or `fix-bridge` (do not auto-run).
- **Installed, but cannot connect / Tray is yellow or red / Tailscale key expired:** Load the `fix-bridge` skill ([skills/fix-bridge/SKILL.md](../skills/fix-bridge/SKILL.md)) and run its Check → Fix → Re-verify flow.
- **Installed, and the user wants to dispatch a task (`agy`, web Gemini, or AI Studio Playground):** First verify whether `call-init` ([skills/call-init/SKILL.md](../skills/call-init/SKILL.md)) has already been run to clear login walls and permission prompts; if not (or if sessions expired), run `call-init` first, then load the matching dispatch skill (`call-agy`, `call-gemini-web`, or `call-ai-studio`).
- **Everyday local work on the Windows PC** (running commands/scripts, reading/writing PC files, launching WMI long tasks, cleaning kernels): Follow Part 2 (**Daily local operations**) of [docs/setup-muse-local.md](setup-muse-local.md).

## 3. Order for reading the docs and taking action

1. Confirm the user's situation using [First check](#1-first-check-is-the-user-at-their-windows-pc) and [Entry routing](#2-entry-routing).
2. Read [docs/quota-routing.md](quota-routing.md) to keep the four quota pools strictly separated, decide whether Muse handles a task directly or dispatches it, and follow the pre-dispatch and monitoring rules.
3. **If installing or setting up a new PC:** Follow Part 1 of [docs/setup-muse-local.md](setup-muse-local.md) and run Steps 1–10 in [docs/install-steps.md](install-steps.md) while referencing [docs/tailscale.md](tailscale.md), [docs/jupyter.md](jupyter.md), [docs/tray.md](tray.md), and [MuseBridge/MuseBridge-Tutorial.html](../MuseBridge/MuseBridge-Tutorial.html). Once Step 10 `scripts/check-all` prints `Result: PASS`, ask the user whether to run `call-init` and/or `fix-bridge`.
4. **If running daily local work on an already-connected PC:** Follow Part 2 of [docs/setup-muse-local.md](setup-muse-local.md) and [docs/jupyter.md](jupyter.md).
5. **If repairing connectivity or dispatching to external AI channels:** Read the matching skill in `skills/*/SKILL.md` together with [docs/call-agy.md](call-agy.md), [docs/call-gemini-web.md](call-gemini-web.md), [docs/browser.md](browser.md), or [skills/call-ai-studio/SKILL.md](../skills/call-ai-studio/SKILL.md).

## 4. Who does what

Before you are connected to their PC, you cannot do anything on their local machine; cloud logins also require their help with password cards and 2-step verification (2FA). Keep these responsibilities clear and never pretend you can click, run commands, or set a Jupyter password on their PC for them.

| What Muse can do | What the user must do themselves |
|---|---|
| Read the repo docs and skills, and guide the user in order | Sign up for a Tailscale account (create a free account first, then download and install) |
| Walk the user through checks, installation ([setup-muse-local.md](setup-muse-local.md) / [install-steps.md](install-steps.md)), and troubleshooting step by step, asking for each step's result | Install Python and Tailscale on their PC and report back once installed |
| Once connected, inspect, run commands, read logs, and clean up kernels via `jupyter/driver.py` | Execute Steps 1–10 manually on their PC per [install-steps.md](install-steps.md), including compiling `MuseBridgeTray.exe` locally into `<MuseForWindows>\MuseBridge\Tray\`. Muse cannot run setup commands before the bridge connects |
| Write prompt files, dispatch to `agy`, read EXIT files to verify, and report evidence | Set the Jupyter password in Step 4 |
| Log in to web Gemini, AI Studio, and the Tailscale admin console in the cloud browser using credentials saved via the chat password card (keeping login state in the cloud browser); ask the user to confirm 2-step verification (2FA) and click permission/consent prompts | Complete 2-step verification (2FA) prompts (codes or phone approvals) and click any permission / consent prompts themselves |
| Ask for the model/tier with options listed only when dispatching a task (skip if already specified), and wait for the user's choice before dispatching. Never dispatch or ask tiers for local tasks Muse can do directly | Hand off `jupyter-password.txt` via text-file upload per [setup-muse-local.md](setup-muse-local.md), never pasting the password in chat |
| When verification fails, state clearly which stage broke instead of claiming it is fixed | Enter Google credentials in the chat password card (the cloud browser is separate from local Chrome, so cloud sign-in is required once) |

For everything in the right column, instruct and wait for the user to report back; never skip steps or claim "I did it for you." Never dispatch to `agy` before the user finishes explaining and confirms the complete task list.

## 5. Quota routing overview

Four independent quota pools are never mixed:

- **Muse (Muse subscription):** Planning, verification, reporting, and everyday local PC work via Jupyter ([docs/setup-muse-local.md](setup-muse-local.md) Part 2).
- **agy Pro pool (`call-agy`):** Escalation-only for hard coding tasks that Muse cannot do directly. **Never proactively suggest or push dispatching to `agy`**—default all local work to Muse via local Jupyter.
- **web Gemini (`call-gemini-web`):** User-chosen Q&A, non-local tasks, or vision/image understanding (with PC images transferred via local Jupyter first).
- **AI Studio Playground (`call-ai-studio`):** Pure text conversations (no app building, no local files) using free subscription quota (`No API key selected`).

Rules across all dispatches:

- Before dispatching to any platform (`agy`, web Gemini, AI Studio), ask for the model/tier and **list the options directly** (skip only if already specified for that run); never copy tiers across platforms.
- For regular/long dispatched or WMI tasks, set up Muse's built-in recurring timer (default: every **5 minutes**) to send detailed progress reports and **clear the timer immediately when done**; simple test/short tasks run in foreground without a timer.
- Full decision tree, tier tables, and pre-dispatch checklist: [docs/quota-routing.md](quota-routing.md).

## 6. Skills reference

There are currently 5 skills: `call-init`, `call-agy`, `call-gemini-web`, `call-ai-studio`, and `fix-bridge`.

Skills do not need separate manual installation. Read `skills/*/SKILL.md` directly and follow the procedures inside:

| Skill | Example trigger phrases | What it does |
|---|---|---|
| `fix-bridge` | "Fix my Windows connection", "Why is Tray yellow?" | Runs `scripts/check-all` and end-to-end connectivity repair (Tailscale including 180-day key expiry, Jupyter login, Tray status, kernel count, `agy` CLI), and directs new-PC setup to [docs/setup-muse-local.md](setup-muse-local.md) |
| `call-init` | "Initialize dispatch channels" | Initializes and tests `agy`, web Gemini, and AI Studio in order, clearing login walls and permission prompts upfront (password card credentials + Muse cloud sign-in + user 2FA); runs `agy --version` / `agy models` without consuming quota, checks AI Studio Playground System instructions (writes directly only if empty; asks before overwriting custom text), and runs minimal foreground test messages |
| `call-agy` | "Dispatch agy to write this" | Lists all `agy models` options for selection (skip if specified; never add `--effort`), waits for full checklist confirmation, writes a prompt file, dispatches single-line `-p` via hidden-window WMI wrapper, monitors on a 5-min loop (clears when done), verifies BOM-safe `EXIT` files, and reports evidence |
| `call-gemini-web` | "Ask web Gemini about this" | Lists Hydrogen/Neon and Low/Medium/High (skip if specified; Carbon paywalled), transfers PC images via Jupyter first, confirms selectors before every send, checks long runs on a 5-min loop, and handles quota/stalls without silent channel switching |
| `call-ai-studio` | "Ask AI Studio about this" | Lists mainstream Gemini LLM chat models and 4 thinking levels (skip if specified; Carbon/Paid/non-chat excluded), verifies `No API key selected`, checks System instructions (writes directly only if empty; asks before overwriting custom text), checks long runs on a 5-min loop, and reports back |

Installation procedures and daily local Windows PC operations are **not** a skill—they live in the guide document [docs/setup-muse-local.md](setup-muse-local.md) (listed in [Documentation index](#10-documentation-index) below).

## 7. Global safety boundaries

- **Credentials via password card only / never paste passwords in chat:** Web credentials (Google / Tailscale admin) must be collected via the chat password card; Muse signs in inside the cloud browser using stored credentials, while the user handles 2-step verification (2FA) and clicks permission/consent prompts. Jupyter passwords must use text-file handoff (`jupyter-password.txt` per [docs/setup-muse-local.md](setup-muse-local.md)), never typed/pasted in chat or committed to the repo.
- **Cloud browser first — do not open the user's Chrome:** Web Gemini, AI Studio Playground, Tailscale admin, and routine browsing always use Muse's cloud browser (single default profile); use the user's local Chrome only if a task strictly requires local Chrome login/files or the user asks (see [docs/browser.md](browser.md)).
- **Paid API key / billing iron rule:** In AI Studio Playground, always verify **No API key selected** (free subscription quota). Never select or link a paid API key, select a paid project, or enable billing—stop, clear any timer, and report immediately if a billing/upgrade prompt appears. In web Gemini, Carbon is behind a paywall and not selectable.

### Local operations hard rules

- **Headless-only local execution (zero PowerShell pop-ups):** **All** local work Muse runs on the Windows PC (short kernel commands, diagnostics, repairs, WMI long tasks, and `agy` dispatches) must run strictly headless/hidden so visible PowerShell or `cmd.exe` windows never flash and disrupt the user's desktop. In Python kernels, prefer pure Python stdlib; whenever spawning any child process via `subprocess`, always pass `creationflags=subprocess.CREATE_NO_WINDOW` (plus `-NoProfile -WindowStyle Hidden` for PowerShell; never use `os.system()`). For detached WMI `Win32_Process Create` launches, always pass `Win32_ProcessStartup` with `ShowWindow = [uint16]0` plus `-WindowStyle Hidden`.
- **Long tasks via WMI, never a kernel:** Short tasks run directly in foreground kernels (no timer); long tasks launch detached via WMI `jupyter/wmi-run.ps1 -Wait` (`ShowWindow = 0` + `-WindowStyle Hidden`) with Muse's 5-min recurring check loop (clear when finished) and PID + `started_at_utc` verification.
- **Two-step kernel cleanup:** Deleting a kernel kills its entire detached process tree—always preview with `python jupyter/cleanup-kernels.py --dry-run`, verify no long task is running inside a kernel, then clean with `--i-confirm-long-tasks-are-wmi`.
- **Never drive channel-cutting ops from a kernel:** Never stop/restart Jupyter, Tray, or watchdog directly from a kernel; use a standalone WMI script with `try`/`finally` cleanup or guide the user locally.
- **Watchdog pause file only:** Pause maintenance exclusively via `<MuseForWindows>\MuseBridge\Tray\watchdog_pause_until.txt` (ISO-8601 UTC, max 15 min); never use `Disable-ScheduledTask` and never write to repo root or legacy `C:\MuseBridge\`.
- **Tunnel-drop recovery order:** Wait briefly for Tailscale → verify login via `jupyter/driver.py` → read `wmi-task-status.json` (matching PID + `started_at_utc`) → re-dispatch only if the task actually vanished.
- **Tray Exit pauses everything (`Exit (stop Jupyter & Tailscale)`):** Prompts for confirmation (warning that `tailscale down` disconnects both Muse and any other Tailscale work on this PC), stops Jupyter, writes `user_stopped.flag`, and runs `tailscale down`; watchdog and auto-recovery remain paused until manual Tray restart or reboot.

Full local procedures and snippets: Part 2 of [docs/setup-muse-local.md](setup-muse-local.md).

## 8. Placeholders

Values that differ per PC or per person are kept only as placeholders in code and docs, never hardcoded or committed to version control. Replace them with actual values in local config files during installation or use.

| Placeholder | What to fill in | Where it goes |
|---|---|---|
| `<muse-root>` / `<MuseForWindows>` | Single top-level project folder on the PC (`C:\MuseForWindows` or `%USERPROFILE%\MuseForWindows`) | Local setup scripts, Tray settings, scheduled tasks, Desktop fallback bat |
| `<tailscale-ip>` | The Windows PC's Tailscale IP | Local config files, Jupyter connection settings |
| `<github-username>` | GitHub username | Repo location (`<github-username>/MuseForWindows`), release info |
| `<workspace-path>` | Workspace path containing the prompt file when dispatching a task | Single-line `-p` command for agy dispatch |

Other per-user values follow the same rule: Jupyter passwords, Google accounts, and PC usernames stay on the user's PC, are never shared, and never enter the repo.

## 9. Upfront disclosure reminder

If you have safety or permission concerns after reading the setup design, share all the facts and trade-offs listed under "Things to know upfront" in [README.md](../README.md) with the user and let them decide whether to proceed.

## 10. Documentation index

- [README.md](../README.md) — Human-friendly project overview, folder layout, and upfront trade-offs
- [docs/setup-muse-local.md](setup-muse-local.md) — **Setup workflow & daily local operations** (single-folder layout, Step 0, setup overview, password handoff, optional `call-init`/`fix-bridge` prompt, and post-install Jupyter/WMI/kernel operations)
- [docs/install-steps.md](install-steps.md) — Detailed per-step commands, common failure fixes, and uninstall guide (Steps 1–10)
- [MuseBridge/MuseBridge-Tutorial.html](../MuseBridge/MuseBridge-Tutorial.html) — Browser-friendly end-user tutorial, Daily use icon guide, FAQ, and Uninstall
- [docs/architecture.md](architecture.md) — Big picture: four quota pools, one channel (local Jupyter), Tray, and watchdog
- [docs/quota-routing.md](quota-routing.md) — Which pool handles which task, decision tree, and pre-dispatch checklist
- [docs/call-agy.md](call-agy.md) — `agy -p` dispatch: asking for model/tier with options listed beforehand, prompt-file mode, EXIT file, hidden window
- [docs/call-gemini-web.md](call-gemini-web.md) — web Gemini dispatch: selector verification, PC image transfer via Jupyter, 5-min progress monitoring, and quota/stall handling
- [docs/tailscale.md](tailscale.md) — Tailscale installation, connectivity checks, key expiry, and firewall
- [docs/jupyter.md](jupyter.md) — Driver and kernel usage, ports, kernel cleanup, and WMI long-running tasks
- [docs/tray.md](tray.md) — Tray menu, icon states, scheduled tasks, watchdog, pause file, and `Exit (stop Jupyter & Tailscale)` semantics
- [docs/desktop-automation.md](desktop-automation.md) — Experimental: Cua Driver / agent-desktop evaluation, not included in the initial release
- [docs/browser.md](browser.md) — Cloud browser preferences
