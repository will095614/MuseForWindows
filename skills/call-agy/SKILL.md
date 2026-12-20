# call-agy — Dispatch Coding Tasks to agy

## When to use

Use this when the user chooses to dispatch a coding task to agy, such as "dispatch agy to write this" or "have agy fix this bug." Muse does not judge task difficulty, and there is no compute-escalation rule: whether a task goes to agy is the user's call, based on the output quality they want. Default local work runs directly via local Jupyter; dispatch to agy when the user asks for it. This skill only handles dispatching and acceptance checks; it does not write code itself.

## Reporting to the user

Follow these instructions strictly, but do not recite them: in progress and final reports, say only what happened, what it means for the user, and anything needing their attention or decision, in plain language. Never say you acted "because/per/according to" a named rule, skill, or doc section, and do not explain which rule required a step. Unless the user asks for more detail, leave out programming jargon and internal evidence (hashes, filenames, PIDs, exit codes, segment/PASS counts, log tails) — still collect and verify that evidence internally before reporting. If something is blocked or needs consent, explain plainly what is blocked, the effect or risk, and what you need from them, without citing the rule behind it. Only if the user asks why/how or asks for more detail do you explain further (rule references only if they ask about the rules themselves). Plain does not mean terse: give the complete picture in plain words -- the result, what it means for the user, and the next step -- without programming jargon or citing rules. Explain the underlying reason only when the user follows up asking why; until then, state the outcome and what happens next, and expand on request.

Here that means: what the dispatched work changed or delivered, whether it succeeded, and anything the user must decide next.

## Inputs

- Target workspace path (`<workspace-path>`) and the task / modification requirements to execute.
- Cloud-workspace `models.md` (same directory as `driver.py`'s `config.json`, written by `call-init`): confirms `agy` is enabled, lists recorded `agy` Google account label(s), `agy --version`, and per-account selectable models/tiers.
- Account and model/tier (always check `models.md` and `agy login --status` first; skip asking the account or model/tier only if the user already specified it for this run).
- `agy` is installed on the Windows PC and marked enabled in `models.md` (see Prerequisites / inputs in `docs/install-steps.md` for optional installation; if not enabled/installed, do not dispatch—tell the user and offer to handle the task directly via local Jupyter, wait while they install `agy` + re-run `call-init`, or use another enabled channel).

## Required procedure

### Pre-check `models.md` and `agy login --status` (always run, even when user pre-specified options)

1. Read cloud-workspace `models.md` (same directory as `driver.py`'s `config.json`). If it is missing, unreadable, stale (check date predates an account/plan change, `agy --version` or live `agy models` differs, or `agy` is marked `"not updated"` / `"not tested"`), stop and remind the user to re-run `call-init` instead of guessing.
2. Confirm the `agy` channel is marked **enabled** in `models.md`. If marked **not enabled (optional)**, stop and offer to do the task directly via local Jupyter or wait while they install `agy` and re-run `call-init`.
3. Run `agy login --status` headless on the PC (using `%LOCALAPPDATA%\agy\bin\agy.exe` + `UserProfile` fallback if `agy` is not on PATH; see `docs/call-agy.md`):
   - **Signed in (exit 0):** tell the user which account is currently signed in. If the user did not already specify an account for this run, ask which recorded account to use (listing account labels from `models.md`, never credentials). If the user already specified an account, skip asking the account question but still verify `--status` matches it.
   - **Signed out (exit 1):** report that `agy` is currently signed out, ask which recorded account to sign in to, and sign in via the verified `agy login --no-browser` cloud-browser route (or let the user sign in interactively on the PC).
   - **Switching accounts:** if the chosen account differs from the active one, switch via `agy logout` then `agy login --no-browser` (using a persistent `JupyterKernel` `subprocess.Popen` stdin pipe — see `docs/call-agy.md`), then re-check `agy login --status` and `agy models` (updating that account's section in `models.md` if its model list changed or was `"not checked yet"`). Never back up or swap the token file. The `--no-browser` cloud-browser sign-in route was verified end-to-end on 2026-12-21; 2-step verification did not appear then and, if it does, shows on the cloud-browser page for the user to assist.

### Ask before dispatching: model/tier (list options directly from `models.md`)

- **Always verify eligibility against `models.md`** (even if the user pre-specified a model/tier: confirm it is selectable on the chosen account and not a Flash model; if locked/unavailable/Flash, stop and report).
- **Skip asking only if the user already specified an eligible model/tier for this run**; otherwise ask first **and list the options directly from `models.md`** for the chosen account (do not just ask "which model do you want?" and wait for an open-ended reply). Example only (checked 2026-12-20 on one account); actual availability depends on the chosen account's subscription tier and comes from the `call-init` model inventory check. If the live menu differs from this example, the live check wins.
- Example `agy models` list:
  - **Orchestrator (no tiers; do not add `--effort`)**:
    - `gemini-pro-orchestrator-neon` — Orchestrator (Neon)
    - `gemini-pro-orchestrator` — Orchestrator (Carbon)
  - **Gemini 4 Neon**: `gemini-4-neon-low`, `gemini-4-neon-medium`, `gemini-4-neon-high`, `gemini-4-neon-xhigh`
  - **Gemini Helium**: `gemini-helium-low`, `gemini-helium-medium`, `gemini-helium-high`, `gemini-helium-xhigh`
  - **Gemini 4 Hydrogen**: `gemini-4-hydrogen-low`, `gemini-4-hydrogen-medium`, `gemini-4-hydrogen-high`, `gemini-4-hydrogen-xhigh`
  - **Gemini 4 Carbon**: `gemini-4-carbon-low`, `gemini-4-carbon-medium`, `gemini-4-carbon-high`
- **Note on `--effort`:** The tier is part of the model ID itself. Never add `--effort` (e.g., `--effort xhigh`) to a tiered model ID or an orchestrator model—testing showed that causes a conflict error. To use xhigh, select the xhigh model ID directly (for example `gemini-4-neon-xhigh`). Default routing preference (user may override): model strength order Carbon > Neon > Helium > Hydrogen > Flash; within agy, Neon xhigh ranks above Orchestrator Neon. Do not use Flash models for dispatch.
- **Do not copy tiers across platforms:** Never apply web Gemini's thinking levels (example: Low / Medium / High; `Auto` has no thinking choice) or AI Studio's per-model thinking levels (example: Neon/Hydrogen Low–Extra High, Helium Minimal–Extra High, Carbon Paid Low–High) as flags for `agy`.
- Do not dispatch until the user chooses an account and model/tier (unless already specified).

### Wait before dispatching: complete task list

- Summarize all issues to fix / tasks to complete item by item and show the list to the user.
- **Wait for the user to confirm the complete list before sending.** Do not dispatch while the user is still adding items.
- Each dispatch has a fixed input-token overhead (no official fixed figure; varies by version, model, and rules/skills/plugins — measure with `/context`), so it is best suited for batched tasks—do not dispatch just for a single sentence.

### Dispatch steps (do not skip steps)

1. Write the full prompt for this task to a prompt file (for example, `_prompt.md`) inside the workspace path. The prompt content differs every time and cannot be pre-written.
   - After writing it, verify the file actually exists and its size is non-zero (for example, check that `Get-Item` shows `Length` > 0) before dispatching. If the file does not exist or has size 0, do not dispatch; fix the file first.
2. Pass a short single-line `-p` argument telling agy to read the file, for example:
   `-p 'Read _prompt.md in <workspace-path> and follow it exactly.'`
   - Passing a multiline prompt to `-p` fails (exit 2), and stdin does not work either—do not try them.
   - CLI and IDE conversations are stored separately, so `--conversation <IDE id>` returns `not_found`; instructions meant for the IDE agent must be pasted by the user themselves—do not fake it with `-p`.
3. Before dispatching, clear any old EXIT status file (delete it or rename it as a backup), then launch a strictly headless PowerShell wrapper via WMI (`ShowWindow = [uint16]0` + `-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass`) to run `agy`:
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
   - Call `%LOCALAPPDATA%\agy\bin\agy.exe` (`Join-Path $env:LOCALAPPDATA 'agy\bin\agy.exe'`) directly so an already-running Jupyter/WMI process never fails due to a stale `PATH`.
   - Always use both `Win32_ProcessStartup` (`ShowWindow = [uint16]0`) and `-WindowStyle Hidden`. The outer PowerShell that runs the WMI launch is itself started from the Python kernel, so that outer call must also be headless (`subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-WindowStyle", "Hidden", "-Command", ...], creationflags=subprocess.CREATE_NO_WINDOW)`), as must any kernel helper commands such as checking PID or `taskkill`: popping up visible PowerShell windows disrupts the user's desktop, and closing a visible window aborts the dispatched run before logs are written.
   - After launching, verify that the wrapper's PID actually exists (for example, check with `Get-Process -Id <PID>`) before waiting. If WMI returns a PID but the process does not exist, the launch failed—do not wait for an EXIT file that will never appear.
   - **UTF-8 BOM warning:** Windows PowerShell 5.1's `Out-File -Encoding utf8` writes a UTF-8 BOM (`\xef\xbb\xbf`). Any script or command reading `EXIT-<task>.txt` must decode with `utf-8-sig` (or strip `\ufeff`) before matching `RC=0`, rather than comparing the start of the raw string directly.
   - Alternative built-in tool: you can launch `agy` with `jupyter/wmi-run.ps1 -Wait` (detached itself via WMI with `ShowWindow = [uint16]0` + `-WindowStyle Hidden`, outer kernel call with `CREATE_NO_WINDOW`) and verify `exit_code` in `wmi-task-status.json`. Choose one approach or the other; do not mix them during verification. (See `docs/call-agy.md` for full wrapper details.)
4. Monitor progress (see **Periodic progress monitoring** below) up to a **hard cap of 60 minutes**. If there is still no EXIT file after 60 minutes, treat it as hung and follow the kill path below—do not wait indefinitely.
5. Read `EXIT-<task>.txt` (stripping BOM / using `utf-8-sig`) for the acceptance check: verify `RC=0` and check the completion timestamp.
6. Clear Muse's built-in recurring timer (if set) as soon as the task ends, then report back plainly what changed or was delivered and whether it succeeded. Never say the task is done without verifying the evidence internally (PID, commit if committed, output size); recite that evidence only if the user asks for detail.

### Periodic progress monitoring

- **Regular / long dispatched tasks:** As soon as a dispatch launches, set up **Muse's built-in recurring timer / scheduled loop (default: every 5 minutes)** to inspect wrapper PID status, `agy-<task>.log` progress tail, and `EXIT-<task>.txt`, and send plain-language progress reports to the user. **Clear / cancel Muse's built-in timer immediately when the task finishes (`EXIT-<task>.txt` appears), fails, or is killed.**
- **Simple test or short tasks:** If Muse judges the run is a simple test or short task, do **not** create a recurring timer; treat it as a **foreground priority task** and finish it directly.

### Extended troubleshooting / debugging routes

1. **`agy` command not found (`PATH` issue):** Run `& (Join-Path $env:LOCALAPPDATA 'agy\bin\agy.exe')` directly (as in the wrapper above, including its `UserProfile` fallback for pre-login S4U sessions); verify `%LOCALAPPDATA%\agy\bin\agy.exe` exists on disk. If a restart is needed to refresh PATH after a fresh install, never restart Tray/Jupyter directly from a kernel (that severs the remote channel with no way back) — ask the user to use Tray's right-click **Restart Jupyter**, or use a headless WMI standalone script (`Win32_ProcessStartup` `ShowWindow = [uint16]0` + `-WindowStyle Hidden`, with `try`/`finally` cleanup).
2. **`RC=2` or CLI argument error:** Verify `-p` is a single line (no newlines or stdin piping), no `--effort` flag was combined with a tiered/orchestrator model ID, and `--model <model-id>` matches an exact ID from `agy models`.
3. **Wrapper exits immediately or `agy-<task>.log` is empty:** Verify `_prompt.md` exists and has `Length > 0`, `<workspace-path>` exists, `-ExecutionPolicy Bypass` was passed, and check whether WMI returned a non-zero `ReturnValue` or stderr error.
4. **`EXIT-<task>.txt` appears to fail `RC=0` check even though `agy-<task>.log` succeeded:** Almost always PowerShell 5.1's UTF-8 BOM on `Out-File -Encoding utf8`. Re-read with `encoding="utf-8-sig"` (Python) or `.TrimStart([char]0xFEFF)` (PowerShell).
5. **Auth / expired credentials in `agy-<task>.log`:** Stop, clear any active timer, and follow **What to do if agy credentials expire** below.
6. **Quota / rate-limit error in `agy-<task>.log`:** Stop, clear any recurring timer, report the exact error to the user, and ask whether to switch to another model/tier (list options) or wait—never switch models silently.
7. **Hung dispatch (>60 min or live PID with frozen `agy-<task>.log`):** Run **Kill path when hung** below (including `/T` tree kill and clearing any active timer).
8. **IDE conversation mismatch:** `--conversation <IDE id>` returns `not_found` because CLI and IDE store separate histories.

### What to do if agy credentials expire

agy's sign-in credentials are stored in a cache on the Windows PC. Once expired, dispatches will fail (for example, reporting sign-in expired, invalid credentials, or re-authentication required). Recovery: re-sign in via the verified `agy login --no-browser` cloud-browser route (run `agy login --no-browser` headless via a persistent `JupyterKernel` `subprocess.Popen` stdin pipe, open the printed URL in the cloud browser, sign in with password-card credentials + user 2FA assistance if prompted, and feed the callback authorization code back to `agy` — see `docs/call-agy.md`), or let the user sign in interactively once to `agy` on their Windows PC if they prefer or if `--no-browser` is unavailable. Once sign-in is complete, verify `agy login --status` and `agy models`, and re-run the dispatch procedure. Note: CLI and IDE conversations are stored separately; signing in again will not route CLI dispatches to an IDE conversation.

### Kill path when hung

- If there is still no EXIT file after 60 minutes, or the wrapper PID is still alive while the log has not updated for a long time, treat it as hung:
  1. First kill the PID together with its entire child process tree: `taskkill /PID <PID> /T /F`, run headless from the kernel (`creationflags=subprocess.CREATE_NO_WINDOW`) (you must include `/T`; running `Stop-Process -Id <PID> -Force` alone only kills the wrapper and leaves child `agy.exe` processes running and continuing to consume quota), then verify both that PID and the corresponding `agy.exe` are gone.
  2. Clear Muse's built-in recurring timer (if active).
  3. Report the failure plainly: the task did not finish, it has been stopped, and what that means for the user's work (elapsed time and log details only if the user asks). Never report a hung dispatch as successful.
  4. Do not re-dispatch without verifying the old wrapper is dead; otherwise two agy instances will run concurrently. Remember to clear the old EXIT file again before re-dispatching.

## Self-check / acceptance

- Verified `agy` is enabled in cloud-workspace `models.md`, ran `agy login --status` headless, reported the active account, and confirmed/switched the account (via `agy logout` -> `agy login`, never token-file backup) before dispatching.
- Asked for the model/tier with options from cloud-workspace `models.md` listed directly before dispatching (or confirmed the user already specified an eligible non-Flash model/tier for this run), never adding `--effort`.
- Waited for user confirmation of the complete task list, verified `_prompt.md` exists with `Length > 0`, used single-line `-p`, and launched strictly headless (`ShowWindow = 0` + `-WindowStyle Hidden`, and `CREATE_NO_WINDOW` for helper commands).
- Set up Muse's 5-minute built-in recurring timer for regular/long tasks, sent plain-language progress reports, and cleared the timer upon completion/failure/kill (or handled short tasks in foreground without a timer).
- Read `EXIT-<task>.txt` using `utf-8-sig` / BOM stripping, confirmed `RC=0` (and confirmed old EXIT files were cleared beforehand), and verified the PID / commit (if committed) / bytes evidence internally, reporting the result plainly (evidence only if the user asked for detail).
- If RC is not 0, there is no EXIT file, or the log is empty, reported the failure plainly (log details only if the user asked)—never claimed success.

## More failure routes

- **RC=0 is not success:** RC=0 only proves normal exit: verify log (no denied/empty result), diff, and tests against the confirmed list before reporting success.
- **Permissions:** Never add `--dangerously-skip-permissions` or widen access without explicit user approval; a denied tool action means stop and report. Check for uncommitted user changes before dispatching into a dirty workspace.
- **Version drift:** Compare `agy --version` against `models.md`; before a long dispatch confirm print-timeout behaviour in `agy --help` on that machine. If the version or model list changed since `models.md`, stop and re-run `call-init` instead of dispatching on stale assumptions.
- **Monitoring disconnect:** If monitoring disconnects, state is unknown: reconnect and check the original PID/log before killing or re-sending. One dispatch per workspace; unique prompt/log/EXIT names.
- **Errors & quota:** Record exact errors and reset times (optional: run `agy usage --json` headless to inspect remaining quota if helpful); temporary 503/rate-limit retries only if pre-approved, at most twice with backoff.
- **Sensitive data:** Redact passwords, tokens, API keys, and unnecessary personal/company data from prompt files and logs; ask first if the task cannot run without sensitive data. Verify the workspace path exists and the prompt file is readable UTF-8 before dispatch; report only the log tail, not the whole log.
