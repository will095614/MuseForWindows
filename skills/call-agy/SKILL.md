# call-agy: Send a Coding Task to agy

> **Covers:** sending one confirmed task list to `agy -p` on the PC, watching it, and checking the result.
> **Does not cover:** choosing a channel or model, spending, and progress checks ([routing.md](../../docs/google/routing.md)); installing agy, signing in, and switching accounts ([accounts.md](../../docs/google/accounts.md)).
> **Read when:** the user asks for a task to go to agy.

**Tell the user:** what agy changed or delivered, whether it worked, and what they need to decide.

## Before sending

1. **Read [routing.md](../../docs/google/routing.md)** and follow its model steps. If agy is marked not enabled, say so and offer to do the task directly, to wait while they install it, or to use another channel.
2. **Check the account.** Run `agy login --status` hidden. Tell the user which account is signed in and ask which to use, unless they already said. If it is signed out or a different one is wanted, [switch first](../../docs/google/accounts.md#switch-agy-accounts).
3. **Use the exact model ID from `models.md`.** Where the record says the level is part of the ID, do not add `--effort`; agy rejects the two together.
4. **Get the whole list.** Write out every item and wait until the user confirms it is complete. Every run has a fixed cost, so batch the work.
5. **Look at the workspace.** The folder must exist. If it holds uncommitted work by the user, tell them before you start.

## Send

1. Write the prompt to `_prompt.md` in the workspace as UTF-8, and check it is not empty.
2. Choose a new `<task>` name for this run. Remove or rename any old `EXIT-<task>.txt`, or you may read last time's result.
3. Save this as `_agy_wrapper.ps1` in the workspace:

   ```powershell
   # Run agy -p, then write a log and an exit file.
   $ErrorActionPreference = 'Continue'
   Set-Location '<workspace-path>'
   $agyExe = if ($env:LOCALAPPDATA) { Join-Path $env:LOCALAPPDATA 'agy\bin\agy.exe' } else { '' }
   if (-not $agyExe -or -not (Test-Path -LiteralPath $agyExe)) {
       # Before sign-in LOCALAPPDATA can be empty or wrong; use the
       # UserProfile recorded at install time.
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

   Keep `-p` to one short line. agy rejects several lines (exit 2) and does not read standard input.
4. Start it through WMI, hidden ([how](../../docs/local-work.md#run-everything-hidden)):

   ```powershell
   $si = New-CimInstance -ClassName Win32_ProcessStartup -Property @{ ShowWindow = [uint16]0 } -ClientOnly
   $res = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{ CommandLine = 'powershell.exe -NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File "<workspace-path>\_agy_wrapper.ps1"'; ProcessStartupInformation = $si }
   ```

5. Confirm `$res.ReturnValue` is 0 and the process exists. If it does not, the launch failed; do not wait for a result.

You may use `jupyter/wmi-run.ps1 -Wait` and its status file instead. Use one method or the other, not both.

## Watch

Start the [5-minute check](../../docs/google/routing.md#check-progress). Look at the process, the end of `agy-<task>.log`, and whether `EXIT-<task>.txt` exists.

**Stop at 60 minutes, or when the log has stopped growing:** run `taskkill /PID <PID> /T /F` hidden, confirm both the wrapper and `agy.exe` are gone, clear the timer, and tell the user it did not finish. `/T` matters: without it agy keeps running and using quota. Never start a second run while the first may be alive.

## Check the result

1. Read `EXIT-<task>.txt` as `utf-8-sig`, because PowerShell adds a hidden mark at the start. Success is `RC=0`.
2. `RC=0` only means agy ended normally. Read the log for refused or empty results, compare the real changes with the confirmed list, and run the relevant tests.
3. Clear the timer and report. If part of the list is missing, say which part and ask whether to send it again.

## Limits

- Never add `--dangerously-skip-permissions` or widen agy's access without the user's yes. If agy was refused an action, report that.
- Do not commit, push, delete, or edit outside the confirmed list.
- agy in a terminal and agy in the IDE keep separate conversations. You cannot send to an IDE conversation; the user pastes that text themselves.

## When it fails

- **`RC=2`:** `-p` has more than one line, `--effort` was added, or the model ID is not exact.
- **`RC=127`:** agy was not found. See [install agy](../../docs/google/accounts.md#install-agy-optional).
- **Ends at once, or an empty log:** check `_prompt.md`, the workspace path, and `-ExecutionPolicy Bypass`.
- **Sign-in expired:** sign in again as described in [accounts.md](../../docs/google/accounts.md#switch-agy-accounts), then repeat the run.
- **agy version differs from `models.md`:** update the record first. Before a long run, check the time limit for `-p` in `agy --help`.
- **Quota or rate limit:** see [shared faults](../../docs/google/routing.md#shared-faults).

## Done when

The account, model, and list were the user's choice, nothing appeared on their screen, the exit file and the real changes were both checked, and the timer is cleared.
