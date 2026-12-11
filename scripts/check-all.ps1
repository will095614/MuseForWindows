<#
.SYNOPSIS
  One-click health check for the local Jupyter bridge, segment by segment.

.DESCRIPTION
  Runs on the Windows PC. Checks, in order:
    1. Tailscale   - client running and backend up
    2. Jupyter     - login page answers and login succeeds (config.json)
    3. Tray        - MuseBridgeTray process, scheduled tasks, firewall
                     rules, venv, watchdog state
    4. Kernels     - kernel count on the server (fails when above threshold)
    5. agy CLI     - agy command present and responding to --help

  Each segment prints PASS / FAIL / SKIP, and the script exits non-zero
  if any segment fails. A failure in an early segment does not hide the
  later ones: every segment is attempted so the break point is visible.
  The summary reports PASS only when every segment passed; any skipped
  segment is named in the result line, never silently counted as a pass.

  NOTE: web-Gemini login is NOT checked here. It lives in the cloud
  browser and is confirmed separately there, never from this PC.

  Requires jupyter/config.json next to this repo (copy
  jupyter/config.example.json and fill in your own values first).
#>
[CmdletBinding()]
param(
    [string]$ConfigPath = (Join-Path $PSScriptRoot '..\jupyter\config.json'),
    [int]$KernelWarnAbove = 10
)

$ErrorActionPreference = 'Continue'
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
if (-not $Ports -or $Ports.Count -eq 0) { $Ports = @(8888, 8889) }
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
# Single install: bridge root C:\MuseBridge, venv C:\jupyter-env, all three
# scheduled tasks and all three firewall rules are required.
try {
    $tray = Get-Process -Name 'MuseBridgeTray' -ErrorAction SilentlyContinue
    $requiredTasks = @('MuseBridge-Login', 'MuseBridge-Boot', 'MuseBridge-Watchdog')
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

    $venvOk = Test-Path 'C:\jupyter-env'

    $trayDir = 'C:\MuseBridge'
    $notes = @()
    if (Test-Path (Join-Path $trayDir 'watchdog_pause_until.txt')) { $notes += 'watchdog paused' }
    if (Test-Path (Join-Path $trayDir 'user_stopped.flag')) { $notes += 'user stopped flag present' }
    $noteStr = if ($notes) { '; ' + ($notes -join '; ') } else { '' }

    $problems = @()
    if (-not $tray) { $problems += 'MuseBridgeTray process not running' }
    if ($missingTasks.Count -gt 0) { $problems += "scheduled task(s) missing: $($missingTasks -join ', ')" }
    if ($missingFw.Count -gt 0) { $problems += "firewall rule(s) missing: $($missingFw -join ', ')" }
    if (-not $venvOk) { $problems += 'venv missing: C:\jupyter-env' }
    if ($problems.Count -eq 0) {
        Write-Segment 'Tray' 'PASS' ("MuseBridgeTray running (PID $(($tray | Select-Object -First 1).Id)); scheduled tasks: $($foundTasks -join ', '); firewall rules: $($fwRules -join ', '); venv: C:\jupyter-env$noteStr")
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
            Write-Segment 'Kernels' 'FAIL' "$count kernels on server (above warn level $KernelWarnAbove); clean up with: python jupyter/cleanup-kernels.py --i-confirm-long-tasks-are-wmi  (preview first with --dry-run)"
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
        Write-Segment 'agy CLI' 'FAIL' 'agy found but --help did not succeed'
    }
} catch {
    Write-Segment 'agy CLI' 'FAIL' 'agy command not found on PATH'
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
