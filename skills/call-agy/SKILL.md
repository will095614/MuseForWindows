# call-agy — Dispatch Coding Tasks to agy

## When to use

Use this only for difficult coding tasks that Muse cannot handle directly via local Jupyter, such as "dispatch agy to write this" or "have agy fix this bug." This skill only handles dispatching and acceptance checks; it does not write code itself. **For small local tasks (writing small scripts, running commands, reading/writing files), handle them directly via local Jupyter following the guide in `docs/setup-muse-local.md` instead of using this skill.**

## Inputs

- Target workspace path (`<workspace-path>`) and the task / modification requirements to execute.
- Model / tier (no need to ask if the user already specified it for this run; otherwise, ask the user before dispatching and list all tier/model options directly for them to choose).
- `agy` is installed on the Windows PC and has been signed in once (see Prerequisites / inputs in `docs/install-steps.md` for installation; if not installed, do not dispatch—ask the user to install it first and verify `agy --version` responds before dispatching).

## Required procedure

### Ask before dispatching: ask for model/tier and list the options directly

- Before dispatching, ask the user which model/tier to use **and list the options directly** (do not just ask "which model do you want?" and wait for an open-ended reply). **Skip asking if the user already specified it for this run.**
- Full `agy models` list (live-verified on 2026-12-18; always treat `agy models` on the user's PC as the live source of truth if the list updates):
  - **Orchestrator (no tiers; do not add `--effort`)**:
    - `gemini-pro-orchestrator-neon` — Orchestrator (Neon)
    - `gemini-pro-orchestrator` — Orchestrator (Carbon)
  - **Gemini 4 Neon**: `gemini-4-neon-low`, `gemini-4-neon-medium`, `gemini-4-neon-high`, `gemini-4-neon-xhigh`
  - **Gemini 4 Hydrogen**: `gemini-4-hydrogen-low`, `gemini-4-hydrogen-medium`, `gemini-4-hydrogen-high`, `gemini-4-hydrogen-xhigh`
  - **Gemini 4 Carbon**: `gemini-4-carbon-low`, `gemini-4-carbon-medium`, `gemini-4-carbon-high`
  - **Claude Opus 5.5**: `claude-opus-5-5-low`, `claude-opus-5-5-medium`, `claude-opus-5-5-high`
  - **Claude Sonnet 5.5**: `claude-sonnet-5-5-low`, `claude-sonnet-5-5-medium`, `claude-sonnet-5-5-high`
- **Note on `--effort`:** The tier is part of the model ID itself. Never add `--effort` (e.g., `--effort xhigh`) to a tiered model ID or an orchestrator model—testing showed that causes a conflict error. To use xhigh, select `gemini-4-neon-xhigh` or `gemini-4-hydrogen-xhigh` directly.
- **Do not copy tiers across platforms:** Never apply web Gemini's 3 thinking levels (Low / Medium / High) or AI Studio's 4 thinking levels (Low / Medium / High / Extra High) as flags for `agy`.
- Do not dispatch until the user chooses one.

### Wait before dispatching: complete task list

- Summarize all issues to fix / tasks to complete item by item and show the list to the user.
- **Wait for the user to confirm the complete list before sending.** Do not dispatch while the user is still adding items.
- Each dispatch has a fixed overhead of about 16,000 input tokens, so it is best suited for batched tasks—do not dispatch just for a single sentence.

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
   $agyExe = Join-Path $env:LOCALAPPDATA 'agy\bin\agy.exe'
   if (-not (Test-Path -LiteralPath $agyExe)) {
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
   - Always use both `Win32_ProcessStartup` (`ShowWindow = [uint16]0`) and `-WindowStyle Hidden` (plus `creationflags=subprocess.CREATE_NO_WINDOW` for any kernel helper commands such as checking PID or `taskkill`): popping up visible PowerShell windows disrupts the user's desktop, and closing a visible window aborts the dispatched run before logs are written.
   - After launching, verify that the wrapper's PID actually exists (for example, check with `Get-Process -Id <PID>`) before waiting. If WMI returns a PID but the process does not exist, the launch failed—do not wait for an EXIT file that will never appear.
   - **UTF-8 BOM warning:** Windows PowerShell 5.1's `Out-File -Encoding utf8` writes a UTF-8 BOM (`\xef\xbb\xbf`). Any script or command reading `EXIT-<task>.txt` must decode with `utf-8-sig` (or strip `\ufeff`) before matching `RC=0`, rather than comparing the start of the raw string directly.
   - Alternative built-in tool: you can launch `agy` with `jupyter/wmi-run.ps1 -Wait` (detached itself via WMI) and verify `exit_code` in `wmi-task-status.json`. Choose one approach or the other; do not mix them during verification. (See `docs/call-agy.md` for full wrapper details.)
4. Monitor progress (see **Periodic progress monitoring** below) up to a **hard cap of 60 minutes**. If there is still no EXIT file after 60 minutes, treat it as hung and follow the kill path below—do not wait indefinitely.
5. Read `EXIT-<task>.txt` (stripping BOM / using `utf-8-sig`) for the acceptance check: verify `RC=0` and check the completion timestamp.
6. Clear Muse's built-in recurring timer (if set) as soon as the task ends, then report back with evidence: PID, commit (if committed), and output file size (bytes). Never say the task is done without evidence.

### Periodic progress monitoring

- **Regular / long dispatched tasks:** As soon as a dispatch launches, set up **Muse's built-in recurring timer / scheduled loop (default: every 5 minutes)** to inspect wrapper PID status, `agy-<task>.log` progress tail, and `EXIT-<task>.txt`, and send detailed progress reports to the user. **Clear / cancel Muse's built-in timer immediately when the task finishes (`EXIT-<task>.txt` appears), fails, or is killed.**
- **Simple test or short tasks:** If Muse judges the run is a simple test or short task, do **not** create a recurring timer; treat it as a **foreground priority task** and finish it directly.

### Extended troubleshooting / debugging routes

1. **`agy` command not found (`PATH` issue):** Run `& (Join-Path $env:LOCALAPPDATA 'agy\bin\agy.exe')` directly (as in the wrapper above), or restart Tray/Jupyter if `agy` was just installed; verify `%LOCALAPPDATA%\agy\bin\agy.exe` exists on disk.
2. **`RC=2` or CLI argument error:** Verify `-p` is a single line (no newlines or stdin piping), no `--effort` flag was combined with a tiered/orchestrator model ID, and `--model <model-id>` matches an exact ID from `agy models`.
3. **Wrapper exits immediately or `agy-<task>.log` is empty:** Verify `_prompt.md` exists and has `Length > 0`, `<workspace-path>` exists, `-ExecutionPolicy Bypass` was passed, and check whether WMI returned a non-zero `ReturnValue` or stderr error.
4. **`EXIT-<task>.txt` appears to fail `RC=0` check even though `agy-<task>.log` succeeded:** Almost always PowerShell 5.1's UTF-8 BOM on `Out-File -Encoding utf8`. Re-read with `encoding="utf-8-sig"` (Python) or `.TrimStart([char]0xFEFF)` (PowerShell).
5. **Auth / expired credentials in `agy-<task>.log`:** Stop, clear any active timer, and follow **What to do if agy credentials expire** below.
6. **Quota / rate-limit error in `agy-<task>.log`:** Stop, clear any recurring timer, report the exact error to the user, and ask whether to switch to another model/tier (list options) or wait—never switch models silently.
7. **Hung dispatch (>60 min or live PID with frozen `agy-<task>.log`):** Run **Kill path when hung** below (including `/T` tree kill and clearing any active timer).
8. **IDE conversation mismatch:** `--conversation <IDE id>` returns `not_found` because CLI and IDE store separate histories.

### What to do if agy credentials expire

agy's sign-in credentials are stored in a cache on the Windows PC. Once expired, dispatches will fail (for example, reporting sign-in expired, invalid credentials, or re-authentication required). Recovery: ask the user to sign in interactively once to agy on their Windows PC (open agy and complete sign-in); sign-in stays inside agy, and Muse does not sign in for them. Once sign-in is complete, verify `agy models` and re-run the dispatch procedure. Note: CLI and IDE conversations are stored separately; signing in again will not route CLI dispatches to an IDE conversation.

### Kill path when hung

- If there is still no EXIT file after 60 minutes, or the wrapper PID is still alive while the log has not updated for a long time, treat it as hung:
  1. First kill the PID together with its entire child process tree: `taskkill /PID <PID> /T /F` (you must include `/T`; running `Stop-Process -Id <PID> -Force` alone only kills the wrapper and leaves child `agy.exe` processes running and continuing to consume quota), then verify both that PID and the corresponding `agy.exe` are gone.
  2. Clear Muse's built-in recurring timer (if active).
  3. Report failure: include elapsed time, the tail of the log, and confirmation that the PID was terminated. Never report a hung dispatch as successful.
  4. Do not re-dispatch without verifying the old wrapper is dead; otherwise two agy instances will run concurrently. Remember to clear the old EXIT file again before re-dispatching.

## Self-check / acceptance

- Asked for the model/tier with all options from `agy models` listed directly before dispatching (or confirmed the user already specified it for this run).
- Waited for user confirmation of the complete task list, verified `_prompt.md` exists with `Length > 0`, used single-line `-p`, and launched strictly headless (`ShowWindow = 0` + `-WindowStyle Hidden`, and `CREATE_NO_WINDOW` for helper commands).
- Set up Muse's 5-minute built-in recurring timer for regular/long tasks, sent detailed progress reports, and cleared the timer upon completion/failure/kill (or handled short tasks in foreground without a timer).
- Read `EXIT-<task>.txt` using `utf-8-sig` / BOM stripping, confirmed `RC=0` (and confirmed old EXIT files were cleared beforehand), and reported PID / commit (if committed) / bytes evidence.
- If RC is not 0, there is no EXIT file, or the log is empty, reported failure with the log tail—never claimed success.
