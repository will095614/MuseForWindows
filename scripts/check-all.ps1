<#
.SYNOPSIS
  One-click health check for the local Jupyter bridge, segment by segment.

.DESCRIPTION
  Runs on the Windows PC. Checks, in order:
    1. Tailscale   - client running and backend up
    2. Jupyter     - login page answers and login succeeds (config.json)
    3. Tray        - MuseBridgeTray process, scheduled tasks and their
                     -Settings, firewall rules, venv executables and
                     native kernelspec, Tray files, watchdog heartbeat
                     freshness
    4. Kernels     - kernel count on the server (fails when above threshold)
    5. agy CLI     - agy command present and responding to --help

  Each segment prints PASS / FAIL / SKIP, and the script exits non-zero
  if any segment fails. A failure in an early segment does not hide the
  later ones: every segment is attempted so the break point is visible.
  The summary reports PASS only when every segment passed; any skipped
  segment is named in the result line, never silently counted as a pass.

  NOTE: web-Gemini and AI Studio logins are NOT checked here. They live
  in the cloud browser and are confirmed separately there, never from
  this PC.

  Requires jupyter/config.json next to this repo (copy
  jupyter/config.example.json and fill in your own values first).
#>
[CmdletBinding()]
param(
    [string]$ConfigPath = (Join-Path $PSScriptRoot '..\jupyter\config.json'),
    [int]$KernelWarnAbove = 10
)

$ErrorActionPreference = 'Continue'
$RepoRoot = [System.IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$TrayDir = Join-Path $RepoRoot 'MuseBridge\Tray'
$VenvDir = Join-Path $RepoRoot 'jupyter-env'
$VenvPython = Join-Path $VenvDir 'Scripts\python.exe'
$VenvJupyter = Join-Path $VenvDir 'Scripts\jupyter.exe'
$TrayExe = Join-Path $TrayDir 'MuseBridgeTray.exe'
$TraySettings = Join-Path $TrayDir 'MuseBridgeTray.settings.json'
$results = [ordered]@{}

function Write-Segment {
    param([string]$Name, [string]$State, [string]$Detail)
    $results[$Name] = $State
    Write-Host "[$State] $Name - $Detail"
}

# --- Config ---------------------------------------------------------------
if (-not (Test-Path $ConfigPath)) {
    Write-Host "Config not found: $ConfigPath"
    Write-Host "Copy jupyter/config.example.json to jupyter/config.json and fill in your own values."
    exit 1
}
$config = Get-Content $ConfigPath -Raw -Encoding UTF8 | ConvertFrom-Json
$JupyterHost = "$($config.host)".Trim()
if (-not $JupyterHost -or $JupyterHost.StartsWith('<')) {
    Write-Host "Config ${ConfigPath}: 'host' is still a placeholder; set it to your own Tailscale IP."
    exit 1
}
$Ports = @($config.ports)
if (-not $Ports -or $Ports.Count -eq 0) { $Ports = @(8888) }
$PasswordFile = [Environment]::ExpandEnvironmentVariables("$($config.password_file)".Trim())
if (-not $PasswordFile -or $PasswordFile.StartsWith('<')) {
    Write-Host "Config ${ConfigPath}: 'password_file' is still a placeholder; set it to your Jupyter password file."
    exit 1
}
if (-not [System.IO.Path]::IsPathRooted($PasswordFile)) {
    $configDir = Split-Path -Path (Resolve-Path $ConfigPath).Path -Parent
    $PasswordFile = [System.IO.Path]::GetFullPath((Join-Path $configDir $PasswordFile))
}

# --- 1. Tailscale ---------------------------------------------------------
try {
    $tsCmd = Get-Command tailscale -ErrorAction SilentlyContinue
    $tsExe = if ($tsCmd) { $tsCmd.Source } elseif (Test-Path 'C:\Program Files\Tailscale\tailscale.exe') { 'C:\Program Files\Tailscale\tailscale.exe' } else { $null }
    if (-not $tsExe) { throw 'tailscale command not found' }
    $tsRaw = & $tsExe status --json 2>&1 | Out-String
    if ($LASTEXITCODE -ne 0) { throw "tailscale status --json exited $LASTEXITCODE" }
    $tsJson = $tsRaw | ConvertFrom-Json
    if ($tsJson.BackendState -eq 'Running' -and $tsJson.Self.Online -eq $true) {
        Write-Segment 'Tailscale' 'PASS' 'client up (BackendState=Running, Self.Online=true)'
    } else {
        Write-Segment 'Tailscale' 'FAIL' "tailscale not online (BackendState=$($tsJson.BackendState), Self.Online=$($tsJson.Self.Online))"
    }
} catch {
    Write-Segment 'Tailscale' 'FAIL' "tailscale status failed: $_"
}

# --- 2. Jupyter login -----------------------------------------------------
$jupyterBase = $null
$jupyterXsrf = $null
try {
    if (-not (Test-Path $PasswordFile)) { throw "password file not found: $PasswordFile" }
    $password = (Get-Content $PasswordFile -Raw -Encoding UTF8).Trim()
    foreach ($port in $Ports) {
        try {
            $loginPage = Invoke-WebRequest -Uri "http://${JupyterHost}:${port}/login" -UseBasicParsing -TimeoutSec 10 -SessionVariable ws
            if ($loginPage.StatusCode -eq 200) {
                $xsrf = $ws.Cookies.GetCookies("http://${JupyterHost}:${port}/login") | Where-Object { $_.Name -eq '_xsrf' } | Select-Object -ExpandProperty Value -First 1
                if (-not $xsrf) { continue }
                $body = @{ password = $password; _xsrf = $xsrf }
                $after = Invoke-WebRequest -Uri "http://${JupyterHost}:${port}/login" -Method Post -Body $body -WebSession $ws -UseBasicParsing -TimeoutSec 30
                $afterPath = ''
                if ($after.BaseResponse.PSObject.Properties['ResponseUri'] -and $after.BaseResponse.ResponseUri) {
                    $afterPath = $after.BaseResponse.ResponseUri.AbsolutePath
                } elseif ($after.BaseResponse.PSObject.Properties['RequestMessage'] -and $after.BaseResponse.RequestMessage.RequestUri) {
                    $afterPath = $after.BaseResponse.RequestMessage.RequestUri.AbsolutePath
                }
                if ($afterPath -notmatch 'login') {
                    $jupyterBase = "http://${JupyterHost}:${port}"
                    $jupyterXsrf = $xsrf
                    Write-Segment 'Jupyter' 'PASS' "login ok on port $port"
                    break
                }
            }
        } catch {
            continue
        }
    }
    if (-not $jupyterBase) {
        Write-Segment 'Jupyter' 'FAIL' "login page did not answer or login failed on ports $($Ports -join ', ')"
    }
} catch {
    Write-Segment 'Jupyter' 'FAIL' "$_"
}

# --- 3. Tray state --------------------------------------------------------
# Single unified layout: bridge runtime <repo>\MuseBridge\Tray,
# venv <repo>\jupyter-env, all three scheduled tasks and all three firewall
# rules are required.
try {
    $tray = Get-Process -Name 'MuseBridgeTray' -ErrorAction SilentlyContinue
    # HasBootTask=false in settings.json means the user deliberately
    # skipped the pre-login Boot task (README risk section); do not
    # flag it missing then.
    $hasBootTask = $true
    try {
        $settingsRaw = (Get-Content $TraySettings -Raw -Encoding UTF8 -ErrorAction Stop).TrimStart([char]0xFEFF)
        if (($settingsRaw | ConvertFrom-Json).HasBootTask -eq $false) { $hasBootTask = $false }
    } catch { }
    $requiredTasks = if ($hasBootTask) { @('MuseBridge-Login', 'MuseBridge-Boot', 'MuseBridge-Watchdog') } else { @('MuseBridge-Login', 'MuseBridge-Watchdog') }
    $foundTasks = @()
    foreach ($name in $requiredTasks) {
        $null = schtasks /query /tn $name 2>$null
        if ($LASTEXITCODE -eq 0) { $foundTasks += $name }
    }
    $missingTasks = @($requiredTasks | Where-Object { $foundTasks -notcontains $_ })

    $fwRules = @('MuseBridge-Allow-Tailnet', 'MuseBridge-Block-LAN', 'MuseBridge-Block-Public')
    $missingFw = @()
    foreach ($rule in $fwRules) {
        $fwOut = netsh advfirewall firewall show rule name="$rule" 2>$null | Out-String
        if ($LASTEXITCODE -ne 0 -or $fwOut -match 'No rules match') { $missingFw += $rule }
    }

    # A venv folder alone proves nothing (step 3 of install-steps.md):
    # the executables inside it must exist. Same for the Tray files.
    $venvOk = (Test-Path $VenvPython) -and (Test-Path $VenvJupyter)

    # Native kernel: the python3 kernelspec must resolve inside the
    # venv (install-steps.md step 3). A user-level kernelspec left by
    # another environment (e.g. Anaconda) shadows the venv's own spec
    # and the kernel silently runs that environment's Python.
    $kernelspecProblem = $null
    if ($venvOk) {
        try {
            $ksJson = & $VenvJupyter kernelspec list --json 2>$null | Out-String
            if ($LASTEXITCODE -ne 0) {
                $kernelspecProblem = "jupyter kernelspec list failed (exit $LASTEXITCODE); re-run install-steps.md step 3"
            } else {
                $ks = $ksJson | ConvertFrom-Json
                $resourceDir = $ks.kernelspecs.python3.resource_dir
                $argv0 = @($ks.kernelspecs.python3.spec.argv)[0]
                $venvPrefix = ($VenvDir.TrimEnd('\') + '\').ToLower()
                if (-not $resourceDir -or -not $resourceDir.Replace('/', '\').ToLower().StartsWith($venvPrefix)) {
                    $shown = if ($resourceDir) { $resourceDir } else { 'not registered' }
                    $kernelspecProblem = "kernel python3 points outside the venv: $shown (kernel would run another environment's Python, e.g. Anaconda; re-run install-steps.md step 3 kernelspec fix)"
                } elseif ($argv0 -and $argv0.ToLower() -notin @('python','python3') -and -not $argv0.Replace('/', '\').ToLower().StartsWith($venvPrefix)) {
                    $kernelspecProblem = "kernel python3 argv points outside the venv: $argv0 (re-run install-steps.md step 3 kernelspec fix)"
                } else {
                    # A venv created from Anaconda's Python still reports
                    # a native resource_dir; check its base prefix too.
                    $basePrefix = (& $VenvPython -c 'import sys; print(sys.base_prefix)' 2>$null | Out-String).Trim()
                    if ($basePrefix -match 'anaconda|miniconda') {
                        $kernelspecProblem = "venv base is Anaconda/Miniconda: $basePrefix (rebuild the venv with native Python, install-steps.md steps 1 and 3)"
                    }
                }
            }
        } catch {
            $kernelspecProblem = "could not check kernelspec: $_"
        }
    }
    $trayExeOk = Test-Path $TrayExe
    $traySettingsOk = Test-Path $TraySettings

    # Task -Settings: all three tasks must have the battery/timeout
    # settings from step 6 (DisallowStartIfOnBatteries=False,
    # StopIfGoingOnBatteries=False, ExecutionTimeLimit=PT0S).
    # Get-ScheduledTask returns ExecutionTimeLimit as the ISO-8601
    # duration string PT0S for TimeSpan.Zero, not 00:00:00.
    # Skipped when a task is missing - that problem is already reported.
    $settingsOk = $true
    $settingsDetail = ''
    if ($missingTasks.Count -eq 0) {
        try {
            $settingsLines = @(Get-ScheduledTask -TaskName $requiredTasks -ErrorAction Stop | ForEach-Object { $_.TaskName + ':' + $_.Settings.DisallowStartIfOnBatteries + ',' + $_.Settings.StopIfGoingOnBatteries + ',' + $_.Settings.ExecutionTimeLimit + ',' + $_.Principal.LogonType })
            $badSettings = @($settingsLines | Where-Object { $n = $_.Split(':')[0]; if ($n -eq 'MuseBridge-Watchdog' -or $n -eq 'MuseBridge-Boot') { -not $_.EndsWith(':False,False,PT0S,S4U') } else { -not $_.Contains(':False,False,PT0S,') } })
            if ($settingsLines.Count -ne $requiredTasks.Count -or $badSettings.Count -gt 0) {
                $settingsOk = $false
                if ($badSettings.Count -gt 0) { $settingsDetail = "task -Settings wrong: $($badSettings -join '; ')" } else { $settingsDetail = 'task -Settings wrong: could not read task settings' }
            }
        } catch {
            $settingsOk = $false
            $settingsDetail = "could not read task settings: $_"
        }
    }

    # Watchdog heartbeat: the Tray writes heartbeat-ui.txt /
    # heartbeat-headless.txt; the newest one must be fresh (5 min).
    $trayDir = $TrayDir
    $hbAge = $null
    foreach ($hb in @((Join-Path $trayDir 'heartbeat-ui.txt'), (Join-Path $trayDir 'heartbeat-headless.txt'))) {
        if (Test-Path $hb) {
            $age = ((Get-Date).ToUniversalTime() - (Get-Item $hb).LastWriteTimeUtc).TotalSeconds
            if ($null -eq $hbAge -or $age -lt $hbAge) { $hbAge = $age }
        }
    }
    $hbProblem = $null
    if ($null -eq $hbAge) { $hbProblem = 'no heartbeat file (heartbeat-ui.txt / heartbeat-headless.txt)' }
    elseif ($hbAge -gt 300) { $hbProblem = "heartbeat stale (newest is $([int]$hbAge) s old)" }

    $notes = @()
    if (Test-Path (Join-Path $trayDir 'watchdog_pause_until.txt')) { $notes += 'watchdog paused' }
    if (Test-Path (Join-Path $trayDir 'user_stopped.flag')) { $notes += 'user stopped flag present' }
    $noteStr = if ($notes) { '; ' + ($notes -join '; ') } else { '' }

    # failure_budget.json: the Tray writes it on the FIRST auto-restart
    # failure (needsAttention stays false until 10 failures in 24h). It
    # is not auto-deleted on recovery; only a manual Tray restart/start
    # clears it. Mere existence is not a failure.
    # Only fail when needsAttention is true and the window is fresh.
    $budgetProblem = $null
    $budgetPath = Join-Path $trayDir 'failure_budget.json'
    if (Test-Path $budgetPath) {
        try {
            $budget = Get-Content $budgetPath -Raw -Encoding UTF8 | ConvertFrom-Json
            $windowStart = $null
            if ($budget.windowStartUtc) { $windowStart = [datetime]$budget.windowStartUtc }
            $stale = $false
            if ($windowStart) { $stale = (((Get-Date).ToUniversalTime() - $windowStart.ToUniversalTime()).TotalHours -ge 24) }
            if ($budget.needsAttention -eq $true -and -not $stale) {
                $budgetProblem = "failure budget exhausted ($($budget.failureCount)/$($budget.budgetLimit) auto-restart failures in 24h): Tray needs attention - restart Jupyter from the tray to clear it"
            }
        } catch { }
    }

    $problems = @()
    if (-not $tray) { $problems += 'MuseBridgeTray process not running' }
    if ($missingTasks.Count -gt 0) { $problems += "scheduled task(s) missing: $($missingTasks -join ', ')" }
    if ($missingFw.Count -gt 0) { $problems += "firewall rule(s) missing: $($missingFw -join ', ')" }
    if (-not $venvOk) { $problems += "venv incomplete: $VenvPython or jupyter.exe missing (a folder alone is not a venv)" }
    if ($kernelspecProblem) { $problems += $kernelspecProblem }
    if (-not $trayExeOk) { $problems += "MuseBridgeTray.exe missing: $TrayDir" }
    if (-not $traySettingsOk) { $problems += "MuseBridgeTray.settings.json missing: $TrayDir (re-run install-steps.md step 5 to rewrite it)" }
    if (-not $settingsOk) { $problems += "$settingsDetail (re-run install-steps.md step 6 for that task)" }
    if ($hbProblem) { $problems += "$hbProblem (Tray may be stuck; check $(Join-Path $TrayDir 'tray.log'))" }
    if ($budgetProblem) { $problems += $budgetProblem }
    if ($problems.Count -eq 0) {
        Write-Segment 'Tray' 'PASS' ("MuseBridgeTray running (PID $(($tray | Select-Object -First 1).Id)); scheduled tasks: $($foundTasks -join ', ') (settings ok); firewall rules: $($fwRules -join ', '); venv executables ok; kernelspec native; Tray files ok; heartbeat fresh ($([int]$hbAge) s)$noteStr")
    } else {
        Write-Segment 'Tray' 'FAIL' (($problems -join '; ') + " (found tasks: $($foundTasks -join ', '))$noteStr")
    }
} catch {
    Write-Segment 'Tray' 'FAIL' "$_"
}

# --- 4. Kernel count ------------------------------------------------------
if (-not $jupyterBase) {
    Write-Segment 'Kernels' 'SKIP' 'skipped: Jupyter login failed above'
} else {
    try {
        $reqParams = @{ Uri = "$jupyterBase/api/kernels"; WebSession = $ws; UseBasicParsing = $true; TimeoutSec = 30 }
        if ($jupyterXsrf) { $reqParams['Headers'] = @{ 'X-XSRFToken' = $jupyterXsrf } }
        $kernels = Invoke-RestMethod @reqParams
        $count = @($kernels).Count
        if ($count -gt $KernelWarnAbove) {
            Write-Segment 'Kernels' 'FAIL' "$count kernels on server (above warn level $KernelWarnAbove); clean up with: python jupyter/cleanup-kernels.py --i-confirm-long-tasks-are-wmi  (or py if python is not on PATH; preview first with --dry-run)"
        } else {
            Write-Segment 'Kernels' 'PASS' "$count kernel(s) on server"
        }
    } catch {
        Write-Segment 'Kernels' 'FAIL' "could not list kernels: $_"
    }
}

# --- 5. agy CLI -----------------------------------------------------------
try {
    $agy = Get-Command agy -ErrorAction Stop
    $helpOut = & agy --help 2>&1 | Out-String
    if ($LASTEXITCODE -eq 0 -and $helpOut) {
        Write-Segment 'agy CLI' 'PASS' "agy found at $($agy.Source) and answers --help"
    } else {
        Write-Segment 'agy CLI' 'FAIL' 'agy found but --help did not succeed (if login expired, re-login interactively on the PC first - see docs/call-agy.md)'
    }
} catch {
    Write-Segment 'agy CLI' 'FAIL' 'agy command not found on PATH - install Antigravity CLI first (see docs/install-steps.md prerequisites: irm https://antigravity.google/cli/install.ps1 | iex, then agy --version)'
}

# --- Summary --------------------------------------------------------------
Write-Host ''
Write-Host 'Summary:'
$results.GetEnumerator() | ForEach-Object { Write-Host "  $($_.Key): $($_.Value)" }
$skipped = @($results.GetEnumerator() | Where-Object { $_.Value -eq 'SKIP' } | ForEach-Object { $_.Key })
if ($results.Values -contains 'FAIL') {
    if ($skipped.Count -gt 0) { Write-Host "Skipped segment(s): $($skipped -join ', ')" }
    Write-Host 'Result: FAIL - fix the failing segment(s) above.'
    exit 1
}
if ($skipped.Count -gt 0) {
    Write-Host "Result: PASS (with skipped segment(s): $($skipped -join ', ')) - not every segment ran."
    exit 0
}
Write-Host 'Result: PASS - all segments ok.'
exit 0
