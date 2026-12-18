# Dispatching to agy (call-agy)

This document explains how to dispatch tasks headless to agy using `agy -p`: asking for the model/tier before dispatching (listing options directly), prompt-file mode, hidden window, and EXIT-file acceptance checks.

## When to dispatch / when not to dispatch

**Dispatching is an escalation, not the default.** Before dispatching, ask yourself: can Muse do this directly via local Jupyter?

- **Do not dispatch**: Small local tasks (writing small scripts, running commands, reading/writing local files) -- handle them directly via local Jupyter following [docs/setup-muse-local.md](setup-muse-local.md); do not dispatch a task and do not ask for a tier.
- **Dispatch**: Only dispatch to agy for hard coding (large refactors, complex logic, batch tasks) that Muse cannot do directly itself.

Do not route through agy what can be done directly. Each dispatch carries ~16,000 input tokens of fixed overhead, making it suited for batch tasks rather than one-line requests.

## Prerequisites / inputs

- Task list: items for agy to do, compiled item by item.
- Whether the user has already directly specified a model/tier for this turn (if specified, do not ask again).
- agy is installed on the Windows PC and has been signed in once (the CLI uses cached credentials). For installation instructions, see the Prerequisites / inputs section of [docs/install-steps.md](install-steps.md): run the official install command `irm https://antigravity.google/cli/install.ps1 | iex` in PowerShell (installs to `%LOCALAPPDATA%\agy\bin`), reopen PowerShell and verify with `agy --version`, run `agy` the first time to sign in with a Google account in the browser, and then run `agy models` to confirm the credentials are valid and the model list loads. **Do not dispatch if agy is not installed**: first ask the user to install it per Prerequisites / inputs, and only dispatch once `agy --version` responds.
- The local Jupyter channel is working (dispatch launches a PowerShell wrapper via WMI and runs locally).

## Steps / rules / output

### Ask for model/tier before dispatching: list options directly

**Before dispatching, ask the user which model/tier to use and list the options directly for them to choose. If the user already specified one for this task, do not ask.** The tier is the model ID itself (per the live `agy models` list on the PC, verified 2026-12-18):

- **Orchestrator (no tier; do not add `--effort`)**:
  - `gemini-pro-orchestrator-neon` — Orchestrator (Neon)
  - `gemini-pro-orchestrator` — Orchestrator (Carbon)
- **Gemini 4 Neon**: `gemini-4-neon-low`, `gemini-4-neon-medium`, `gemini-4-neon-high`, `gemini-4-neon-xhigh`
- **Gemini 4 Hydrogen**: `gemini-4-hydrogen-low`, `gemini-4-hydrogen-medium`, `gemini-4-hydrogen-high`, `gemini-4-hydrogen-xhigh`
- **Gemini 4 Carbon**: `gemini-4-carbon-low`, `gemini-4-carbon-medium`, `gemini-4-carbon-high`
- **Claude Opus 5.5**: `claude-opus-5-5-low`, `claude-opus-5-5-medium`, `claude-opus-5-5-high`
- **Claude Sonnet 5.5**: `claude-sonnet-5-5-low`, `claude-sonnet-5-5-medium`, `claude-sonnet-5-5-high`

**For xhigh, choose `gemini-4-neon-xhigh` or `gemini-4-hydrogen-xhigh` directly and do not add `--effort xhigh` (tested to error out as conflicting).** Do not apply web Gemini's 3 tiers or AI Studio's 4 tiers to agy.

| Platform | Models | Thinking level |
|---|---|---|
| agy `-p` (local CLI) | Ask the user and list options directly (`gemini-pro-orchestrator-neon`, `gemini-pro-orchestrator`, Gemini 4 Neon/Hydrogen/Carbon tiers, Claude Opus 5.5 / Sonnet 5.5 tiers; or use what was specified for this task) | The tier is the model ID itself (see above); `--effort` cannot be used with tiered models or orchestrator |
| web Gemini | Hydrogen / Neon (Carbon is paywalled, **not selectable**) | Low / Medium / High, 3 tiers (ask the user before dispatching) |
| AI Studio Playground | Ask the user and list mainstream Gemini LLM chat models (Carbon is marked Paid, **not selectable**) | Low / Medium / High / Extra High, 4 tiers (ask the user before dispatching) |
| agy IDE (user pastes manually) | Neon | extra high (user selects in the IDE; CLI cannot dispatch to IDE conversations) |

### Dispatch procedure

1. **Ask for model/tier**: Skip if already specified by the user for this task; otherwise ask first, **listing the options directly** (see table above), and wait for the user to choose before dispatching.
2. **Wait for user confirmation of the complete list**: Wait until the user finishes stating everything, compile the list item by item, and wait for them to confirm it is complete before sending. Do not dispatch an incomplete list.
3. **Write the prompt file**: Write the complete prompt for the current task to a prompt file (e.g., `_prompt.md`) under the workspace path. Prompt contents differ every time and cannot be pre-written.
4. **Use a single-line `-p` to instruct it to read the file**: Passing a multiline prompt to `-p` fails (exit 2), and passing via stdin does not work either. The only working pattern is a short single line:
   ```
   -p 'Read _prompt.md in <workspace-path> and follow it exactly.'
   ```
5. **Launch the PowerShell wrapper via WMI (strictly headless)**: Start the PowerShell wrapper via WMI `Win32_Process Create` passing **both** `Win32_ProcessStartup` (`ShowWindow = [uint16]0`) **and** `-WindowStyle Hidden` (and `CREATE_NO_WINDOW` for any kernel helper commands checking PID/log/`taskkill`). Passing both avoids flashing PowerShell windows that disrupt the user's desktop and prevents accidental closing from aborting the dispatch.
6. **Monitor progress and clear timer on completion**: For regular/long dispatches, set up Muse's built-in recurring timer (default every 5 minutes) to check PID status, log tail, and the EXIT file and send detailed progress reports to the user; **clear/cancel the built-in timer as soon as the task ends (succeeds, fails, or is killed)**. For simple test or short tasks, do not set a timer—handle them in foreground directly.
7. **Read the EXIT file to verify**: After dispatch finishes, read the EXIT status file (decoding with `utf-8-sig` or stripping BOM) to confirm success or failure.
8. **Report evidence**: Include evidence such as PID/commit/bytes when reporting; do not just say "Done".

### WMI wrapper and EXIT file specification

The wrapper is a small PowerShell script with the following standard form (for example `_agy_wrapper.ps1`, placed in the workspace path; the log and EXIT file go in the same folder):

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

- EXIT filename: `EXIT-<task>.txt` (choose your own task name, using a different name for each dispatch so it is not confused with the previous run).
- EXIT file contents: Line 1 is `RC=<number>` (0 means success), Line 2 is the ISO-8601 completion timestamp. Acceptance checks must rely only on this file; do not guess from the last line of the log. Note that PowerShell 5.1's `Out-File -Encoding utf8` writes a UTF-8 BOM, so any program reading the EXIT file must decode with `utf-8-sig` (or strip the BOM first) before checking `RC=`, rather than matching the start of the string directly.
- Delete (or rename as backup) any existing EXIT file of the same name before dispatching, otherwise the acceptance check may mistake a leftover `RC=0` from a previous run for this run's result.
- Alternative approach: If you prefer not to write a separate wrapper, you can launch agy with the repo's built-in `jupyter/wmi-run.ps1` (which is itself a general-purpose WMI + status-file utility) and verify by reading `exit_code` in `wmi-task-status.json`. Note that it only writes `finished_at_utc` / `exit_code` when `-Wait` is passed; without `-Wait`, the status file stays at running forever. Since `-Wait` blocks the caller, launch `wmi-run.ps1 -Wait` itself detached via WMI rather than waiting directly inside the kernel. Choose only one of the two approaches and do not mix them during verification.

### Verified facts

- `agy -p` is headless mode; the tier is the model ID itself (per the `agy models` list); `--effort` cannot be added to tiered models or the orchestrator model.
- Each dispatch has ~16,000 input tokens of fixed overhead, suited for batch tasks.
- CLI and IDE conversations are stored separately: `--conversation <IDE id>` returns `not_found` and cannot dispatch to an IDE conversation; instructions for an IDE agent must be pasted manually by the user.

### Prohibited actions

- Do not pass a multiline prompt directly to `-p`.
- Do not pass the prompt via stdin.
- Do not dispatch or run local helper commands with a visible PowerShell/console window (always pass `ShowWindow = 0` + `-WindowStyle Hidden` for WMI, and `CREATE_NO_WINDOW` for kernel subprocesses).
- Do not dispatch before the user has confirmed the complete list.
- Do not apply web Gemini's 3 tiers (Low/Medium/High) or AI Studio's 4 tiers to agy `-p`, and do not ask separately for agy `-p`'s thinking level (there is no separate option).

### Extended troubleshooting routes

- `agy` not on PATH: call `& (Join-Path $env:LOCALAPPDATA 'agy\bin\agy.exe')` directly (as in the wrapper above) or restart Tray/Jupyter.
- `RC=2`: check for multiline `-p`, `--effort` conflict, or invalid `--model` ID.
- Empty log / wrapper dies immediately: confirm `_prompt.md` exists with `Length > 0`, `<workspace-path>` exists, and `-ExecutionPolicy Bypass` was passed.
- `EXIT-<task>.txt` fails `RC=0` check despite success: decode with `utf-8-sig` to strip PS 5.1's UTF-8 BOM.
- Quota / rate-limit error in `agy-<task>.log`: stop, clear any active Muse timer, and ask the user whether to switch models or wait.
- Hung dispatch (>60 min or frozen log): kill whole tree via `taskkill /PID <PID> /T /F`, clear any active Muse timer, verify both wrapper PID and `agy.exe` are gone, and report elapsed time + log tail.

### What to do if agy credentials expire

agy's login credentials are cached on the Windows PC; once expired, dispatches will fail (e.g., reporting expired login, invalid credentials, or re-authentication required). Recovery steps:

1. Ask the user to interactively sign in to agy again on their Windows PC (open agy and complete one sign-in); the login stays inside agy and Muse does not sign in for them.
2. Once sign-in is complete, rerun the dispatch procedure (write prompt file → single-line `-p` → WMI wrapper → read EXIT file to verify).
3. Note: CLI and IDE conversations are stored separately; signing in again will not route CLI dispatches into IDE conversations, and instructions for an IDE agent still must be pasted manually by the user.

## Self-check / acceptance

- Asked for the model/tier before dispatching (or confirmed the user already directly specified one for this task), listing the options directly when asking, without copying web Gemini's 3 tiers or AI Studio's 4 tiers.
- Wrote the prompt to a prompt file and used single-line `-p` to tell agy to read it, without passing a multiline prompt directly.
- The WMI wrapper uses both `ShowWindow = 0` and `-WindowStyle Hidden`, and all helper commands run headless with zero visible PowerShell windows popped up.
- Read the EXIT status file after dispatching and reported PID/commit/bytes evidence.
- Smoke test: asking for model/tier with options listed directly, headless execution (no visible window), and EXIT file + evidence -- all three must pass for the dispatch procedure to be verified.
