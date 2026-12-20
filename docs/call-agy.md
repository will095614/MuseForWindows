# Dispatching to agy (call-agy)

This document explains how to dispatch tasks headless to agy using `agy -p`: asking for the model/tier before dispatching (listing options directly), prompt-file mode, hidden window, and EXIT-file acceptance checks.

## When to dispatch / when not to dispatch

**Dispatching is the user's choice, not a difficulty judgment.** Muse does not judge task difficulty, and there is no compute-escalation rule: whether a task goes to agy is the user's call, based on the output quality they want. Default local work runs directly via local Jupyter; dispatch to agy when the user asks for it.

- **Do not dispatch**: Small local tasks (writing small scripts, running commands, reading/writing local files) -- handle them directly via local Jupyter following [docs/setup-muse-local.md](setup-muse-local.md); do not dispatch a task and do not ask for a tier.
- **Dispatch**: Dispatch to agy when the user asks for it. Muse does not judge task difficulty, and there is no compute-escalation rule: whether a task goes to agy is the user's call, based on the output quality they want. Default local work runs directly via local Jupyter; dispatch to agy when the user asks for it.

By default, handle local work directly via local Jupyter rather than proactively suggesting agy; dispatch to agy only when the user chooses it. Each dispatch carries a fixed input-token overhead (system prompt, tools, rules/skills; no official fixed figure is published and it varies by version, model, and customizations — measure with `/context` or a one-line `agy -p` JSON usage report), making it suited for batch tasks rather than one-line requests.

## Prerequisites / inputs

- Task list: items for agy to do, compiled item by item.
- Cloud-workspace `models.md` (same directory as `driver.py`'s `config.json`, written by `call-init`): confirms `agy` is enabled, lists recorded `agy` Google account label(s), `agy --version`, and per-account selectable models/tiers. If `agy` is marked **not enabled (optional)** in `models.md`, do not dispatch—tell the user and offer to handle the task directly via local Jupyter, wait while they install `agy` and re-run `call-init`, or use another enabled channel.
- Whether the user has already directly specified an account and/or model/tier for this turn (always verify `models.md` and `agy login --status` first; skip asking only the fields the user already specified).
- agy is installed on the Windows PC and has been signed in once (the CLI uses cached credentials). For installation instructions, see the Prerequisites / inputs section of [docs/install-steps.md](install-steps.md): run the official install command `irm https://antigravity.google/cli/install.ps1 | iex` in PowerShell (installs to `%LOCALAPPDATA%\agy\bin`), reopen PowerShell and verify with `agy --version`, run `agy` the first time to sign in with a Google account in the browser, and then run `agy models` to confirm the credentials are valid and the model list loads. **Do not dispatch if agy is not installed**: first ask the user to install it per Prerequisites / inputs, and only dispatch once `agy --version` responds.
- The local Jupyter channel is working (dispatch launches a PowerShell wrapper via WMI and runs locally).

## Steps / rules / output

### Pre-check `models.md`, active account (`agy login --status`), and model/tier

**Always read cloud-workspace `models.md` first (even if the user pre-specified an account or model/tier):** confirm `agy` is marked **enabled**, `models.md` is readable and not stale (check date predates a plan/account change, `agy --version` or live `agy models` differs, or `agy` is marked `"not updated"` / `"not tested"`), and run `agy login --status` headless on the PC. Tell the user which account is currently signed in and ask which recorded account to use (skip asking the account only if the user already specified it, still verifying `--status`); if signed out (`exit 1`) or switching to another account, run `agy logout` -> `agy login --no-browser` first (see [Multiple agy accounts](#multiple-agy-accounts) below) and re-check `--status` and `agy models`.

**Before dispatching, ask the user which model/tier to use and list the options directly from `models.md` for them to choose. If the user already specified an eligible non-Flash model/tier for this task, do not ask again (still verify eligibility in `models.md`).** The tier is the model ID itself (example from a live `agy models` check on 2026-12-20; actual options come from `models.md`):

- **Orchestrator (no tier; do not add `--effort`)**:
  - `gemini-pro-orchestrator-neon` — Orchestrator (Neon)
  - `gemini-pro-orchestrator` — Orchestrator (Carbon)
- **Gemini 4 Neon**: `gemini-4-neon-low`, `gemini-4-neon-medium`, `gemini-4-neon-high`, `gemini-4-neon-xhigh`
- **Gemini Helium**: `gemini-helium-low`, `gemini-helium-medium`, `gemini-helium-high`, `gemini-helium-xhigh`
- **Gemini 4 Hydrogen**: `gemini-4-hydrogen-low`, `gemini-4-hydrogen-medium`, `gemini-4-hydrogen-high`, `gemini-4-hydrogen-xhigh`
- **Gemini 4 Carbon**: `gemini-4-carbon-low`, `gemini-4-carbon-medium`, `gemini-4-carbon-high`

**For xhigh, choose the xhigh model ID directly and do not add `--effort xhigh` (tested to error out as conflicting).** Do not apply web Gemini or AI Studio thinking levels to agy. Read the cloud-workspace `models.md` (written by `call-init`, same directory as `driver.py`'s `config.json`) before asking and list options from it; if it is missing or stale, remind the user to re-run `call-init` instead of guessing. Example only (checked 2026-12-20 on one account); actual availability depends on the chosen account's subscription tier and comes from the `call-init` model inventory check. If the live menu differs from this example, the live check wins. Default routing preference (user may override): model strength order Carbon > Neon > Helium > Hydrogen > Flash; within agy, Neon xhigh ranks above Orchestrator Neon. Do not use Flash models for dispatch.

| Platform | Models | Thinking level |
|---|---|---|
| agy `-p` (local CLI) | Ask the user and list options directly from cloud-workspace `models.md` (example: `gemini-pro-orchestrator-neon`, `gemini-pro-orchestrator`, Neon/Helium/Hydrogen/Carbon tiers; or use what was specified for this task) | The tier is the model ID itself (see above); `--effort` cannot be used with tiered models or orchestrator |
| web Gemini | Example: Auto / Helium / Neon (Carbon may be locked on some accounts; unlocked means selectable); actual options from `models.md` | Example: Low / Medium / High per mode from `models.md` (`Auto` has no thinking choice) |
| AI Studio Playground | Ask the user and list mainstream chat models from `models.md` (example: Neon/Helium/Hydrogen; Carbon/Paid availability per models.md and the user's billing setup; no Flash) | Per model in `models.md` (example: Neon/Hydrogen Low–Extra High, Helium Minimal–Extra High, Carbon Paid Low–High) |
| agy IDE (user pastes manually) | Neon | extra high (user selects in the IDE; CLI cannot dispatch to IDE conversations) |

### Dispatch procedure

1. **Check `models.md`, active account (`agy login --status`), and ask account + model/tier**: Confirm `agy` is enabled in `models.md`, run `agy login --status` headless, report the currently signed-in account, and ask which account + model/tier to use (skipping only fields the user already specified, while still verifying `--status` and `models.md` eligibility; **list the options directly** from `models.md`). If switching accounts or signed out, switch via `agy logout` -> `agy login` first and re-check `--status` and `agy models`. Wait for the user's choice before dispatching.
2. **Wait for user confirmation of the complete list**: Wait until the user finishes stating everything, compile the list item by item, and wait for them to confirm it is complete before sending. Do not dispatch an incomplete list.
3. **Write the prompt file**: Write the complete prompt for the current task to a prompt file (e.g., `_prompt.md`) under the workspace path. Prompt contents differ every time and cannot be pre-written.
4. **Use a single-line `-p` to instruct it to read the file**: Passing a multiline prompt to `-p` fails (exit 2), and passing via stdin does not work either. The only working pattern is a short single line:
   ```
   -p 'Read _prompt.md in <workspace-path> and follow it exactly.'
   ```
5. **Launch the PowerShell wrapper via WMI (strictly headless)**: Start the PowerShell wrapper via WMI `Win32_Process Create` passing **both** `Win32_ProcessStartup` (`ShowWindow = [uint16]0`) **and** `-WindowStyle Hidden` (and `CREATE_NO_WINDOW` for any kernel helper commands checking PID/log/`taskkill`). Passing both avoids flashing PowerShell windows that disrupt the user's desktop and prevents accidental closing from aborting the dispatch.
6. **Monitor progress and clear timer on completion**: For regular/long dispatches, set up Muse's built-in recurring timer (default every 5 minutes) to check PID status, log tail, and the EXIT file and send plain-language progress reports to the user; **clear/cancel the built-in timer as soon as the task ends (succeeds, fails, or is killed)**. For simple test or short tasks, do not set a timer—handle them in foreground directly.
7. **Read the EXIT file to verify**: After dispatch finishes, read the EXIT status file (decoding with `utf-8-sig` or stripping BOM) to confirm success or failure.
8. **Report the result plainly**: Say what changed or was delivered and whether it succeeded; do not just say "Done", and do not cite the rules behind your actions. Verify evidence (PID/commit/bytes) internally before reporting; recite it only if the user asks for detail.

### WMI wrapper and EXIT file specification

The wrapper is a small PowerShell script with the following standard form (for example `_agy_wrapper.ps1`, placed in the workspace path; the log and EXIT file go in the same folder):

```powershell
# _agy_wrapper.ps1: run agy -p, write log and EXIT status file
$ErrorActionPreference = 'Continue'
Set-Location '<workspace-path>'
$agyExe = if ($env:LOCALAPPDATA) { Join-Path $env:LOCALAPPDATA 'agy\bin\agy.exe' } else { '' }
if (-not $agyExe -or -not (Test-Path -LiteralPath $agyExe)) {
    # Pre-login S4U sessions may have an empty/wrong LOCALAPPDATA; fall
    # back to the UserProfile recorded at install time.
    $settingsPath = '<MuseForWindows>\MuseBridge\Tray\MuseBridgeTray.settings.json'
    if (Test-Path -LiteralPath $settingsPath) {
        $userProfile = ((Get-Content -LiteralPath $settingsPath -Raw -Encoding UTF8).TrimStart([char]0xFEFF) | ConvertFrom-Json).UserProfile
        if ($userProfile) { $agyExe = Join-Path $userProfile 'AppData\Local\agy\bin\agy.exe' }
    }
}
if (-not $agyExe -or -not (Test-Path -LiteralPath $agyExe)) {
    "ERROR: agy.exe not found at $agyExe" | Out-File -FilePath '<workspace-path>\agy-<task>.log' -Encoding utf8
    "RC=127" | Out-File -FilePath '<workspace-path>\EXIT-<task>.txt' -Encoding utf8
    Get-Date -Format 'yyyy-MM-ddTHH:mm:sszzz' | Out-File -FilePath '<workspace-path>\EXIT-<task>.txt' -Encoding utf8 -Append
    exit 127
}
$LASTEXITCODE = -1
& $agyExe -p 'Read _prompt.md in <workspace-path> and follow it exactly.' --model <model-id> *>&1 | Out-File -FilePath '<workspace-path>\agy-<task>.log' -Encoding utf8
"RC=$LASTEXITCODE" | Out-File -FilePath '<workspace-path>\EXIT-<task>.txt' -Encoding utf8
Get-Date -Format 'yyyy-MM-ddTHH:mm:sszzz' | Out-File -FilePath '<workspace-path>\EXIT-<task>.txt' -Encoding utf8 -Append
```

```powershell
# Launch headless via WMI (ShowWindow=0 prevents even a brief PowerShell flash) and capture the wrapper PID:
$si = New-CimInstance -ClassName Win32_ProcessStartup -Property @{ ShowWindow = [uint16]0 } -ClientOnly
$res = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{ CommandLine = 'powershell.exe -NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File "<workspace-path>\_agy_wrapper.ps1"'; ProcessStartupInformation = $si }
# Confirm $res.ReturnValue -eq 0 and verify $res.ProcessId exists via Get-Process -Id $res.ProcessId
```

- EXIT filename: `EXIT-<task>.txt` (choose your own task name, using a different name for each dispatch so it is not confused with the previous run).
- EXIT file contents: Line 1 is `RC=<number>` (0 means success), Line 2 is the ISO-8601 completion timestamp. Acceptance checks must rely only on this file; do not guess from the last line of the log. Note that PowerShell 5.1's `Out-File -Encoding utf8` writes a UTF-8 BOM, so any program reading the EXIT file must decode with `utf-8-sig` (or strip the BOM first) before checking `RC=`, rather than matching the start of the string directly.
- Delete (or rename as backup) any existing EXIT file of the same name before dispatching, otherwise the acceptance check may mistake a leftover `RC=0` from a previous run for this run's result.
- Alternative approach: If you prefer not to write a separate wrapper, you can launch agy with the repo's built-in `jupyter/wmi-run.ps1` (which is itself a general-purpose WMI + status-file utility) and verify by reading `exit_code` in `wmi-task-status.json`. Note that it only writes `finished_at_utc` / `exit_code` when `-Wait` is passed; without `-Wait`, the status file stays at running forever. Since `-Wait` blocks the caller, launch `wmi-run.ps1 -Wait` itself detached via WMI (`Win32_ProcessStartup` `ShowWindow = [uint16]0` + `powershell.exe -NoProfile -WindowStyle Hidden`; the outer kernel call also uses `creationflags=subprocess.CREATE_NO_WINDOW`) rather than waiting directly inside the kernel. Choose only one of the two approaches and do not mix them during verification.

### Verified facts

- `agy -p` is headless mode; the tier is the model ID itself (per the `agy models` list); `--effort` cannot be added to tiered models or the orchestrator model.
- Each dispatch has a fixed input-token overhead (varies by version/model/customizations; no official fixed figure — measure via `/context`), suited for batch tasks.
- CLI and IDE conversations are stored separately: `--conversation <IDE id>` returns `not_found` and cannot dispatch to an IDE conversation; instructions for an IDE agent must be pasted manually by the user.

### Prohibited actions

- Do not pass a multiline prompt directly to `-p`.
- Do not pass the prompt via stdin.
- Do not dispatch or run local helper commands with a visible PowerShell/console window (always pass `ShowWindow = 0` + `-WindowStyle Hidden` for WMI, and `CREATE_NO_WINDOW` for kernel subprocesses).
- Do not dispatch before the user has confirmed the complete list.
- Do not apply web Gemini's thinking levels (example: Low/Medium/High; `Auto` has no thinking choice) or AI Studio's per-model thinking levels to agy `-p`, and do not ask separately for agy `-p`'s thinking level (there is no separate option).

### Extended troubleshooting routes

- `agy` not on PATH: call `& (Join-Path $env:LOCALAPPDATA 'agy\bin\agy.exe')` directly (guarding for empty `$env:LOCALAPPDATA` as in the wrapper above, and falling back to `UserProfile` in `MuseBridgeTray.settings.json` + `\AppData\Local` in pre-login S4U sessions). If a restart is needed to refresh PATH, never restart Tray/Jupyter directly from a kernel (that severs the remote channel with no way back) — ask the user to use Tray's right-click **Restart Jupyter**, or use a headless WMI standalone script (`Win32_ProcessStartup` `ShowWindow = [uint16]0` + `-WindowStyle Hidden`, with `try`/`finally` cleanup).
- `RC=2`: check for multiline `-p`, `--effort` conflict, or invalid `--model` ID.
- Empty log / wrapper dies immediately: confirm `_prompt.md` exists with `Length > 0`, `<workspace-path>` exists, and `-ExecutionPolicy Bypass` was passed.
- `EXIT-<task>.txt` fails `RC=0` check despite success: decode with `utf-8-sig` to strip PS 5.1's UTF-8 BOM.
- Quota / rate-limit error in `agy-<task>.log`: stop, clear any active Muse timer, and ask the user whether to switch models or wait.
- Hung dispatch (>60 min or frozen log): kill whole tree via `taskkill /PID <PID> /T /F` run headless from the kernel (`creationflags=subprocess.CREATE_NO_WINDOW`), clear any active Muse timer, verify both wrapper PID and `agy.exe` are gone, and report elapsed time + log tail.

### What to do if agy credentials expire

agy's login credentials are cached on the Windows PC; once expired, dispatches will fail (e.g., reporting expired login, invalid credentials, or re-authentication required). Recovery steps:

1. Re-sign in via the verified `agy login --no-browser` cloud-browser route (run `agy login --no-browser` headless via a persistent `JupyterKernel` `subprocess.Popen` stdin pipe, open the printed URL in the cloud browser, sign in with password-card credentials + user 2FA assistance if prompted, and paste the authorization code from the callback page back to `agy` — see [Multiple agy accounts](#multiple-agy-accounts) below), or ask the user to interactively sign in to `agy` on their Windows PC if they prefer or if `--no-browser` is unavailable.
2. Once sign-in is complete, verify `agy login --status` and `agy models`, then rerun the dispatch procedure (write prompt file → single-line `-p` → WMI wrapper → read EXIT file to verify).
3. Note: CLI and IDE conversations are stored separately; signing in again will not route CLI dispatches into IDE conversations, and instructions for an IDE agent still must be pasted manually by the user.

## Self-check / acceptance

- Verified `agy` is enabled in cloud-workspace `models.md`, ran `agy login --status` headless, reported the active account, and confirmed/switched the account (via `agy logout` -> `agy login`, never token-file backup) before dispatching.
- Asked for the model/tier before dispatching (or confirmed the user already directly specified an eligible non-Flash model/tier for this task), listing the options directly from `models.md` when asking, without copying web Gemini's or AI Studio's thinking levels.
- Wrote the prompt to a prompt file and used single-line `-p` to tell agy to read it, without passing a multiline prompt directly.
- The WMI wrapper uses both `ShowWindow = 0` and `-WindowStyle Hidden`, and all helper commands run headless with zero visible PowerShell windows popped up.
- Read the EXIT status file after dispatching and verified PID/commit/bytes evidence internally, reporting the result plainly (evidence only if the user asked for detail).
- Smoke test: reporting active account + asking for account/model/tier with options listed directly from `models.md`, headless execution (no visible window), and EXIT file + evidence -- all three must pass for the dispatch procedure to be verified.

## More failure routes

- **RC=0 is not success:** Exit code 0 only proves the process ended normally. Before reporting success, check the log for denied/empty results and verify the actual diff and relevant tests against the confirmed task list. Otherwise report partial failure and ask whether to re-dispatch.
- **Permissions:** Never add `--dangerously-skip-permissions` or widen sandbox/workspace access without explicit user approval. If a tool action is denied, stop and report the denied action instead of retrying with wider permissions. Do not commit, push, delete, or edit outside the confirmed scope; check for uncommitted user changes before dispatching into a dirty workspace.
- **Version drift:** Record `agy --version` at call-init. Before a long dispatch, confirm print-timeout behaviour in `agy --help` on that machine; if the version or model list changed since `models.md`, stop and re-run call-init instead of dispatching on stale assumptions.
- **Monitoring disconnect is not death:** If Jupyter or Tailscale disconnects, the dispatch state is unknown. Reconnect and check the original PID and log before killing or re-sending. Never run two dispatches in the same workspace, and never reuse the same prompt/log/EXIT filenames concurrently.
- **Errors:** Record the exact error and any reset/retry time shown (optional: run `agy usage --json` headless to inspect remaining quota if helpful). Distinguish daily quota, short rate-limit, 503/overload, and network errors; retry temporary errors at most twice with backoff only if the user pre-approved retries. Switching models may not escape a shared quota pool.
- **Sensitive data:** Redact passwords, tokens, API keys, and unnecessary personal/company data from prompt files and logs. If the task cannot be done without sensitive data, ask the user first. Verify the workspace path exists and the prompt file is readable UTF-8 before dispatch; report only the log tail, not the whole log.

## Multiple agy accounts

**Multiple agy accounts (separate quota pools):** Some users keep several Google accounts for agy and switch between them to use each account's quota pool. During initial setup and in `call-init`, ask whether the user has additional Google accounts they want to add for agy, and record all account labels (never credentials) and each account's `agy models` inventory in `models.md`. You can prepare each Google account ahead of time (saving credentials in the chat password card and clearing first-time onboarding/terms); because `agy` stores only one active CLI session at a time, switching accounts is done with `agy logout` (clears saved credentials) followed by `agy login` for the next account. Do not back up or swap the token file (`C:\Users\<user>\.gemini\antigravity-cli\antigravity-oauth-token`) as a switching procedure — credential custody for that is undecided.

Verified on agy 1.6.1: `agy login --status` prints the currently signed-in account (exit 0 signed in / 1 not), `agy login --no-browser` prints a sign-in URL and accepts a pasted authorization code instead of opening a browser, `agy logout` clears saved credentials, and `agy usage --json` reports account quota (optional: run headless when the user asks to inspect remaining quota or when diagnosing quota errors).

**Headless `agy login --no-browser` execution mechanics (over Jupyter):** Because `agy login --no-browser` prints a URL and blocks waiting for the authorization code on stdin, do **not** run it with blocking `subprocess.run()` and do **not** wrap it in a `with JupyterKernel()` block that closes before the code is fed back:

1. Resolve `agy.exe` (PATH -> `%LOCALAPPDATA%\agy\bin\agy.exe` -> `UserProfile` from `MuseBridgeTray.settings.json` + `\AppData\Local\agy\bin\agy.exe`).
2. Keep one `JupyterKernel` instance open across the sign-in turns (remember to call `k.close()` in `finally` once done or aborted). In the first `execute()` call, start `proc = subprocess.Popen([agy_exe, "login", "--no-browser"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, creationflags=subprocess.CREATE_NO_WINDOW)` and read stdout lines until the sign-in URL is printed (keep `proc` in a kernel variable).
3. Open the printed URL in Muse's cloud browser and sign in with the password-card credentials for the chosen Google account. **Verified end-to-end on 2026-12-21** (logout, `--no-browser` URL, cloud-browser password-card sign-in, authorization code fed back, sign-in restored with `agy models` normal). That run did not trigger 2-step verification; if 2-step verification appears, it shows on the cloud-browser page and the user assists (prefer phone confirmation / Google Prompt, or passkey/code cooperation as needed; never ask for passwords or backup recovery codes in chat) — that part has not been encountered yet. If any step behaves differently, terminate `proc`, close the kernel, and stop and report instead of improvising.
4. In a second `execute()` call on the same kernel, write the authorization code + `\n` to `proc.stdin`, flush and close `proc.stdin`, wait for `proc.wait(timeout=60)`, confirm exit code `0`, and close the kernel.

**Before every agy dispatch:** run `agy login --status` headless, tell the user which account is currently signed in (or if `exit 1`, report that `agy` is signed out), ask which account this run should use (skip asking the account if the user already specified one, still verifying `--status`), and still ask model/tier as usual from `models.md`. If signed out or switching to another account, switch via `agy logout` -> `agy login --no-browser` first, re-check `agy login --status` and `agy models`, and update that account's inventory in `models.md` if it changed or was not checked yet.
