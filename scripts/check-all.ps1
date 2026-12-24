<#
.SYNOPSIS
  One-click health check for the local Jupyter bridge, segment by segment.

.DESCRIPTION
  Runs on the Windows PC. Checks, in order:
    1. Tailscale   - client running and backend up
    2. Jupyter     - login page answers and login succeeds (config.json)
    3. Tray        - MuseBridgeTray process, actual running Tray/Jupyter
                     process privilege levels (elevated in sandbox = FAIL),
                     scheduled tasks and their -Settings/RunLevel, firewall
                     rules, venv executables and native kernelspec, Tray
                     files, watchdog heartbeat freshness, install-folder ACL
    4. Kernels     - kernel count on the server (fails when above threshold)
    5. agy CLI     - optional channel; SKIP when agy is not installed,
                     FAIL only when installed but not responding

  Each segment prints PASS / FAIL / SKIP, and the script exits non-zero
  if any segment fails. A failure in an early segment does not hide the
  later ones: every segment is attempted so the break point is visible.
  The summary reports PASS only when every segment passed; any skipped
  segment is named in the result line, never silently counted as a pass.

  NOTE: web-Gemini and AI Studio logins are NOT checked here. They live
  in the cloud browser and are confirmed separately there, never from
  this PC.

  Requires jupyter/config.json, which scripts/pair.ps1 writes.
#>
[CmdletBinding()]
param(
    [string]$ConfigPath = '',
    [int]$KernelWarnAbove = 10
)

$ErrorActionPreference = 'Continue'
# Not a parameter default: with -File, Windows PowerShell 5.1 has not set
# $PSScriptRoot yet when the defaults are worked out.
if (-not $ConfigPath) { $ConfigPath = Join-Path $PSScriptRoot '..\jupyter\config.json' }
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
    if ($State -eq 'FAIL') {
        Write-Host "  What it means: $($Advice[$Name][0])"
        Write-Host "  Next step: $($Advice[$Name][1])"
    }
}

# What a failure means for the user, and what to do. Keep the wording the
# same as ADVICE in check-all.py.
$Advice = @{
    'Tailscale' = @(
        'The private connection is down, so Muse cannot reach this PC.',
        'Open Tailscale, sign in if it asks, and wait until it says Connected. If it is not installed, do Step 2 of docs/install-steps.md.')
    'Jupyter' = @(
        'Muse cannot run commands or open files on this PC.',
        'If the Tray icon is missing, double-click RunLocalMuse.bat. Otherwise choose Restart Jupyter in the Tray menu. If the password was changed, run scripts/pair.ps1 again.')
    'Tray' = @(
        'The bridge may work now, but may not start by itself or recover from a problem.',
        'Fix the items above one at a time, then run this check again.')
    'Kernels' = @(
        'New work may fail to start.',
        'Run python jupyter/cleanup-kernels.py --dry-run. It removes only kernels Muse left behind. If the others are piling up, close unused Notebooks.')
    'agy CLI' = @(
        'The bridge still works. Only the optional agy channel is affected.',
        'Sign in to agy again. See docs/google/accounts.md.')
}

function Stop-BadConfig {
    param([string]$What, [string]$Detail)
    Write-Host $What
    Write-Host '  What it means: this check cannot sign in to Jupyter, so nothing was checked.'
    Write-Host '  Next step: run scripts\pair.ps1. It writes these settings for you.'
    Write-Host "  Detail: $Detail ($ConfigPath)"
    exit 1
}

# --- Config ---------------------------------------------------------------
if (-not (Test-Path $ConfigPath)) {
    Stop-BadConfig 'Pairing has not been done on this PC yet.' 'config.json not found'
}
try {
    $configRaw = (Get-Content $ConfigPath -Raw -Encoding UTF8 -ErrorAction Stop).TrimStart([char]0xFEFF)
    $config = $configRaw | ConvertFrom-Json
} catch {
    Stop-BadConfig 'The connection settings file is damaged.' "invalid JSON ($_)"
}
if (-not ($config -is [pscustomobject])) {
    Stop-BadConfig 'The connection settings file is damaged.' "top level must be a JSON object."
}
$JupyterHost = "$($config.host)".Trim()
if ($JupyterHost -match '://|/|:' ) {
    Stop-BadConfig 'The PC''s address in the connection settings is not valid.' "'host' must be a bare IP/hostname, no scheme, port, or path: $JupyterHost"
}
if (-not $JupyterHost -or $JupyterHost.StartsWith('<')) {
    Stop-BadConfig 'The PC''s address in the connection settings is not valid.' "'host' is still a placeholder; set it to your own Tailscale IP."
}
if ($JupyterHost -match '[\s@?#\\]') {
    Stop-BadConfig 'The PC''s address in the connection settings is not valid.' "'host' contains invalid characters; expected a Tailscale IPv4 address (100.64.0.0/10) or *.ts.net DNS name: $JupyterHost"
}
$hostAllowed = $false
if ($JupyterHost -match '^(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})$') {
    $octets = @($Matches[1], $Matches[2], $Matches[3], $Matches[4])
    $validOctets = $true
    $nums = @()
    foreach ($o in $octets) {
        if ($o.Length -gt 1 -and $o.StartsWith('0')) { $validOctets = $false; break }
        $v = [int]$o
        if ($v -lt 0 -or $v -gt 255) { $validOctets = $false; break }
        $nums += $v
    }
    if ($validOctets) {
        if ($nums[0] -eq 100 -and $nums[1] -ge 64 -and $nums[1] -le 127) {
            $hostAllowed = $true
        } else {
            Stop-BadConfig 'The PC''s address in the connection settings is not valid.' "'host' '$JupyterHost' is outside the Tailscale IPv4 range 100.64.0.0/10; refusing to connect or send login data outside the Tailscale tunnel."
        }
    }
}
if (-not $hostAllowed) {
    if (-not $JupyterHost.StartsWith('.') -and -not $JupyterHost.EndsWith('..') -and -not $JupyterHost.Contains('..')) {
        $candHost = if ($JupyterHost.EndsWith('.')) { $JupyterHost.Substring(0, $JupyterHost.Length - 1) } else { $JupyterHost }
        $lowerHost = $candHost.ToLowerInvariant()
        if ($lowerHost.Length -le 253 -and $lowerHost.EndsWith('.ts.net') -and $lowerHost.Length -gt 7) {
            $labels = $lowerHost.Split('.')
            $labelsOk = ($labels.Count -ge 3)
            foreach ($lb in $labels) {
                if ($lb -notmatch '^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$') { $labelsOk = $false; break }
            }
            if ($labelsOk) {
                $JupyterHost = $candHost
                $hostAllowed = $true
            }
        }
    }
}
if (-not $hostAllowed) {
    Stop-BadConfig 'The PC''s address in the connection settings is not valid.' "'host' '$JupyterHost' is not an approved Tailscale host; expected a Tailscale IPv4 address in 100.64.0.0/10 or a Tailscale MagicDNS name (*.ts.net). Refusing to connect or send login data."
}
if ($null -eq $config.ports) {
    $Ports = @(8888)
} elseif ($config.ports -is [System.Array] -and $config.ports.Count -gt 0) {
    $Ports = @()
    foreach ($p in $config.ports) {
        if ($p -is [bool]) {
            Stop-BadConfig 'The port in the connection settings is not valid.' "'ports' must be integers, not booleans."
        }
        $pInt = 0
        if (-not [int]::TryParse("$p", [ref]$pInt) -or $pInt -lt 1 -or $pInt -gt 65535) {
            Stop-BadConfig 'The port in the connection settings is not valid.' "'ports' must be integers within 1-65535 (got $p)."
        }
        $Ports += $pInt
    }
} else {
    Stop-BadConfig 'The port in the connection settings is not valid.' "'ports' must be a non-empty list."
}
if ($KernelWarnAbove -lt 0) { Write-Host '-KernelWarnAbove must be zero or more.'; exit 1 }
$PasswordFile = [Environment]::ExpandEnvironmentVariables("$($config.password_file)".Trim())
if (-not $PasswordFile -or $PasswordFile.StartsWith('<')) {
    Stop-BadConfig 'The password file is missing or cannot be used.' "'password_file' is still a placeholder; set it to your Jupyter password file."
}
if (-not [System.IO.Path]::IsPathRooted($PasswordFile)) {
    $configDir = Split-Path -Path (Resolve-Path $ConfigPath).Path -Parent
    $PasswordFile = [System.IO.Path]::GetFullPath((Join-Path $configDir $PasswordFile))
}
if (-not (Test-Path -LiteralPath $PasswordFile)) {
    Stop-BadConfig 'The password file is missing or cannot be used.' "password_file not found: $PasswordFile"
}
if (Test-Path -LiteralPath $PasswordFile -PathType Container) {
    Stop-BadConfig 'The password file is missing or cannot be used.' "password_file is a directory, not a file: $PasswordFile"
}
$pwCheck = (Get-Content -LiteralPath $PasswordFile -Raw -Encoding UTF8).TrimStart([char]0xFEFF).Trim()
if (-not $pwCheck) {
    Stop-BadConfig 'The password file is missing or cannot be used.' "password_file is empty or whitespace-only: $PasswordFile"
}

# --- 1. Tailscale ---------------------------------------------------------
try {
    $tsCmd = Get-Command tailscale -ErrorAction SilentlyContinue
    $tsExe = if ($tsCmd) { $tsCmd.Source } elseif (Test-Path 'C:\Program Files\Tailscale\tailscale.exe') { 'C:\Program Files\Tailscale\tailscale.exe' } else { $null }
    if (-not $tsExe) { throw 'Tailscale is not installed, or this window cannot find it' }
    $tsRaw = & $tsExe status --json 2>&1 | Out-String
    if ($LASTEXITCODE -ne 0) { throw "tailscale status --json exited $LASTEXITCODE" }
    $tsJson = $tsRaw | ConvertFrom-Json
    if ($tsJson.BackendState -eq 'Running' -and $tsJson.Self.Online -eq $true) {
        Write-Segment 'Tailscale' 'PASS' 'client up (BackendState=Running, Self.Online=true)'
    } else {
        Write-Segment 'Tailscale' 'FAIL' "Tailscale is not connected (BackendState=$($tsJson.BackendState), Self.Online=$($tsJson.Self.Online))"
    }
} catch {
    Write-Segment 'Tailscale' 'FAIL' "$_"
}

# --- 2. Jupyter login -----------------------------------------------------
$jupyterBase = $null
$jupyterXsrf = $null
$loginError = ''
try {
    if (-not (Test-Path -LiteralPath $PasswordFile -PathType Leaf)) { throw "password file not found: $PasswordFile" }
    $password = (Get-Content -LiteralPath $PasswordFile -Raw -Encoding UTF8).TrimStart([char]0xFEFF).Trim()
    foreach ($port in $Ports) {
        try {
            $loginPage = Invoke-WebRequest -Uri "http://${JupyterHost}:${port}/login" -UseBasicParsing -TimeoutSec 10 -SessionVariable ws
            $loginRespUri = $null
            if ($loginPage.BaseResponse.PSObject.Properties['ResponseUri'] -and $loginPage.BaseResponse.ResponseUri) {
                $loginRespUri = $loginPage.BaseResponse.ResponseUri
            } elseif ($loginPage.BaseResponse.PSObject.Properties['RequestMessage'] -and $loginPage.BaseResponse.RequestMessage.RequestUri) {
                $loginRespUri = $loginPage.BaseResponse.RequestMessage.RequestUri
            }
            if ($loginRespUri -and (-not [string]::Equals($loginRespUri.Host, $JupyterHost, [System.StringComparison]::OrdinalIgnoreCase) -or $loginRespUri.Port -ne $port)) {
                $loginError = "refused cross-host/port redirect on port $port to $($loginRespUri.AbsoluteUri)"
                continue
            }
            if ($loginPage.StatusCode -eq 200) {
                $xsrf = $ws.Cookies.GetCookies("http://${JupyterHost}:${port}/login") | Where-Object { $_.Name -eq '_xsrf' } | Select-Object -ExpandProperty Value -First 1
                if (-not $xsrf) {
                    $loginError = "no _xsrf cookie from login page on port $port"
                    continue
                }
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
                } else {
                    $loginError = "server returned login page (password rejected on port $port)"
                }
            }
        } catch {
            $loginError = "$_"
            continue
        }
    }
    if (-not $jupyterBase) {
        $errHint = if ($loginError) { "last error: $loginError; " } else { '' }
        Write-Segment 'Jupyter' 'FAIL' "could not sign in on port(s) $($Ports -join ', ') (${errHint}password file: $PasswordFile)"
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
    $mode = 'full'
    $trayPort = 8888
    $traySettingsProblems = @()
    $settingsUserProfile = $null
    if (Test-Path -LiteralPath $TraySettings) {
        try {
            $settingsRaw = (Get-Content -LiteralPath $TraySettings -Raw -Encoding UTF8 -ErrorAction Stop).TrimStart([char]0xFEFF)
            $traySettingsObj = $settingsRaw | ConvertFrom-Json
            if (-not ($traySettingsObj -is [pscustomobject])) {
                $traySettingsProblems += 'MuseBridgeTray.settings.json top level must be a JSON object'
            } else {
                if ($traySettingsObj.HasBootTask -eq $false) { $hasBootTask = $false }
                $modeProp = $traySettingsObj.PSObject.Properties['Mode']
                if ($modeProp -and $null -ne $modeProp.Value) {
                    if ($modeProp.Value -is [string]) {
                        $mv = $modeProp.Value.Trim().ToLower()
                        if ($mv -eq 'full' -or $mv -eq 'sandbox') { $mode = $mv }
                        else { $traySettingsProblems += "settings Mode must be 'full' or 'sandbox': $($modeProp.Value)" }
                    } else {
                        $traySettingsProblems += "settings Mode must be 'full' or 'sandbox': $($modeProp.Value)"
                    }
                }
                if ($mode -eq 'sandbox') {
                    $sbProp = $traySettingsObj.PSObject.Properties['SandboxDir']
                    $effectiveSb = if ($sbProp -and $sbProp.Value -and "$($sbProp.Value)".Trim()) { "$($sbProp.Value)".Trim() } else { Join-Path $RepoRoot 'workspace' }
                    if (-not (Test-Path -LiteralPath $effectiveSb -PathType Container)) {
                        $traySettingsProblems += "settings SandboxDir directory does not exist: $effectiveSb"
                    }
                }
                if ($traySettingsObj.UserProfile) { $settingsUserProfile = "$($traySettingsObj.UserProfile)" }
                foreach ($key in @('JupyterExe', 'RootDir', 'UserProfile')) {
                    $prop = $traySettingsObj.PSObject.Properties[$key]
                    if ($prop -and $prop.Value -and -not (Test-Path -LiteralPath "$($prop.Value)")) {
                        $traySettingsProblems += "settings $key path does not exist: $($prop.Value)"
                    }
                }
                $portProp = $traySettingsObj.PSObject.Properties['Port']
                if ($portProp -and $null -ne $portProp.Value) {
                    $pv = $portProp.Value
                    $pInt = 0
                    if ($pv -is [bool] -or -not ($pv -is [int] -or $pv -is [long]) -or -not [int]::TryParse("$pv", [ref]$pInt) -or $pInt -lt 1 -or $pInt -gt 65535) {
                        $traySettingsProblems += "settings Port is not a valid port: $pv"
                    } else {
                        $trayPort = $pInt
                    }
                }
            }
        } catch {
            $traySettingsProblems += "MuseBridgeTray.settings.json is not valid JSON ($_); Tray silently falls back to defaults"
        }
    }
    $requiredTasks = if ($hasBootTask) { @('MuseBridge-Login', 'MuseBridge-Boot', 'MuseBridge-Watchdog') } else { @('MuseBridge-Login', 'MuseBridge-Watchdog') }
    $foundTasks = @()
    foreach ($name in $requiredTasks) {
        $null = schtasks /query /tn $name 2>$null
        if ($LASTEXITCODE -eq 0) { $foundTasks += $name }
    }
    $missingTasks = @($requiredTasks | Where-Object { $foundTasks -notcontains $_ })

    $fwRules = @('MuseBridge-Allow-Tailnet', 'MuseBridge-Block-LAN', 'MuseBridge-Block-Public')
    $missingFw = @()
    $fwCheckedViaCmdlet = $false
    try {
        $fwFound = @(Get-NetFirewallRule -DisplayName $fwRules -ErrorAction SilentlyContinue)
        $fwCheckedViaCmdlet = $true
        foreach ($rule in $fwRules) {
            $matches = @($fwFound | Where-Object { $_.DisplayName -eq $rule })
            if ($matches.Count -eq 0) {
                $missingFw += $rule
            } elseif (-not ($matches | Where-Object { "$($_.Enabled)" -eq 'True' })) {
                $missingFw += "$rule (present but not enabled)"
            }
        }
    } catch { }
    if (-not $fwCheckedViaCmdlet) {
        foreach ($rule in $fwRules) {
            $fwOut = netsh advfirewall firewall show rule name="$rule" 2>$null | Out-String
            if ($LASTEXITCODE -ne 0 -or $fwOut -match 'No rules match') {
                $missingFw += $rule
            } elseif ($fwOut -match '(?m)^\s*Enabled\s*:\s*(No|False)\b') {
                $missingFw += "$rule (present but not enabled)"
            }
        }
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
            $env:JUPYTER_PREFER_ENV_PATH = '1'   # as Tray does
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
            $settingsLines = @(Get-ScheduledTask -TaskName $requiredTasks -ErrorAction Stop | ForEach-Object { $_.TaskName + ':' + $_.Settings.DisallowStartIfOnBatteries + ',' + $_.Settings.StopIfGoingOnBatteries + ',' + $_.Settings.ExecutionTimeLimit + ',' + $_.Principal.LogonType + ',' + $_.Principal.RunLevel })
            $runLevel = if ($mode -eq 'sandbox') { 'Limited' } else { 'Highest' }
            $badSettings = @($settingsLines | Where-Object { $n = $_.Split(':')[0]; if ($n -eq 'MuseBridge-Watchdog' -or $n -eq 'MuseBridge-Boot') { -not $_.EndsWith(":False,False,PT0S,S4U,$runLevel") } else { -not $_.Contains(':False,False,PT0S,') -or -not $_.EndsWith(",$runLevel") } })
            if ($settingsLines.Count -ne $requiredTasks.Count -or $badSettings.Count -gt 0) {
                $settingsOk = $false
                if ($badSettings.Count -gt 0) { $settingsDetail = "task -Settings/RunLevel wrong (expected RunLevel=$runLevel for mode '$mode'): $($badSettings -join '; ')" } else { $settingsDetail = 'task -Settings wrong: could not read task settings' }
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
    if ($null -ne $hbAge -and $hbAge -lt -60) { $hbProblem = "heartbeat timestamp is in the future ($([int](-$hbAge)) s); check the Windows clock" }
    elseif ($null -eq $hbAge) { $hbProblem = 'no heartbeat file (heartbeat-ui.txt / heartbeat-headless.txt)' }
    elseif ($hbAge -gt 300) { $hbProblem = "heartbeat stale (newest is $([int]$hbAge) s old)" }

    $notes = @()
    if (Test-Path (Join-Path $trayDir 'watchdog_pause_until.txt')) { $notes += 'watchdog paused' }
    if (Test-Path (Join-Path $trayDir 'user_stopped.flag')) { $notes += 'user stopped flag present' }
    if (-not (Test-Path -LiteralPath (Join-Path $TrayDir 'jupyter-home\config\jupyter_server_config.json'))) { $notes += "still shares settings with the user's own Jupyter (bridge-changes.md, Rebuild Tray)" }
    $recordConfig = Join-Path $VenvDir 'etc\ipython\ipython_kernel_config.py'
    if (-not (Test-Path -LiteralPath $recordConfig) -or -not (Select-String -LiteralPath $recordConfig -SimpleMatch 'muse_command_log' -Quiet)) { $notes += 'command record is off (optional; install-steps.md step 3 turns it on)' }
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
            $budget = (Get-Content -LiteralPath $budgetPath -Raw -Encoding UTF8 -ErrorAction Stop).TrimStart([char]0xFEFF) | ConvertFrom-Json
            $windowStart = $null
            if ($budget.windowStartUtc) { $windowStart = [datetime]$budget.windowStartUtc }
            $stale = $false
            if ($windowStart) { $stale = (((Get-Date).ToUniversalTime() - $windowStart.ToUniversalTime()).TotalHours -ge 24) }
            if ($budget.needsAttention -eq $true -and -not $stale) {
                $budgetProblem = "failure budget exhausted ($($budget.failureCount)/$($budget.budgetLimit) auto-restart failures in 24h): Tray needs attention - restart Jupyter from the tray to clear it"
            }
        } catch {
            $budgetProblem = "failure_budget.json is unreadable ($_); restart Jupyter from the tray to reset it"
        }
    }

    # Process privilege check: verify actual token elevation of running Tray
    # and Jupyter processes (not only scheduled-task RunLevel settings).
    # In sandbox mode, an elevated running process (or access-denied token
    # lookup when running non-elevated against a higher-integrity process)
    # fails closed.
    $procPrivProblems = @()
    $procPrivSummary = ''
    try {
        if (-not ([System.Management.Automation.PSTypeName]'MuseBridgeProcCheck').Type) {
            Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
using System.Text;

public static class MuseBridgeProcCheck
{
    const uint PROCESS_QUERY_LIMITED_INFORMATION = 0x1000;
    const uint TOKEN_QUERY = 0x0008;
    const int TokenElevationClass = 20;

    [DllImport("kernel32.dll", SetLastError = true)]
    static extern IntPtr OpenProcess(uint dwDesiredAccess, bool bInheritHandle, int dwProcessId);

    [DllImport("kernel32.dll", SetLastError = true)]
    static extern bool CloseHandle(IntPtr hObject);

    [DllImport("kernel32.dll", SetLastError = true, CharSet = CharSet.Unicode)]
    static extern bool QueryFullProcessImageName(IntPtr hProcess, uint dwFlags, StringBuilder lpExeName, ref uint lpdwSize);

    [DllImport("advapi32.dll", SetLastError = true)]
    static extern bool OpenProcessToken(IntPtr ProcessHandle, uint DesiredAccess, out IntPtr TokenHandle);

    [DllImport("advapi32.dll", SetLastError = true)]
    static extern bool GetTokenInformation(IntPtr TokenHandle, int TokenInformationClass, out uint TokenInformation, uint TokenInformationLength, out uint ReturnLength);

    public static string GetImagePath(int pid)
    {
        IntPtr h = OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, false, pid);
        if (h == IntPtr.Zero) return null;
        try
        {
            StringBuilder sb = new StringBuilder(1024);
            uint cap = (uint)sb.Capacity;
            if (QueryFullProcessImageName(h, 0, sb, ref cap)) return sb.ToString();
            return null;
        }
        finally { CloseHandle(h); }
    }

    public static string GetElevationState(int pid)
    {
        IntPtr hProc = OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, false, pid);
        if (hProc == IntPtr.Zero)
        {
            int err = Marshal.GetLastWin32Error();
            if (err == 87) return "exited";
            if (err == 5) return "access_denied";
            return "error:" + err;
        }
        IntPtr hTok = IntPtr.Zero;
        try
        {
            if (!OpenProcessToken(hProc, TOKEN_QUERY, out hTok))
            {
                int err = Marshal.GetLastWin32Error();
                if (err == 5) return "access_denied";
                return "error:" + err;
            }
            uint elev;
            uint retLen;
            if (!GetTokenInformation(hTok, TokenElevationClass, out elev, 4, out retLen))
            {
                int err = Marshal.GetLastWin32Error();
                if (err == 5) return "access_denied";
                return "error:" + err;
            }
            return elev != 0 ? "elevated" : "limited";
        }
        finally
        {
            if (hTok != IntPtr.Zero) CloseHandle(hTok);
            CloseHandle(hProc);
        }
    }
}
'@
        }

        $checkedTargets = New-Object 'System.Collections.Generic.Dictionary[int,string]'
        foreach ($tp in @($tray)) {
            $img = [MuseBridgeProcCheck]::GetImagePath($tp.Id)
            if ($img -and -not [string]::Equals($img, $TrayExe, [System.StringComparison]::OrdinalIgnoreCase)) {
                continue
            }
            $checkedTargets[$tp.Id] = 'MuseBridgeTray'
        }

        $venvPrefixNorm = $VenvDir.TrimEnd('\') + '\'
        $checkPorts = @($trayPort)
        foreach ($cp in $Ports) { if ($checkPorts -notcontains $cp) { $checkPorts += $cp } }

        # Source 1: processes listening on configured Jupyter port(s).
        $listenerPids = @()
        $usedTcpCmdlet = $false
        try {
            $conns = @(Get-NetTCPConnection -LocalPort $checkPorts -State Listen -ErrorAction Stop)
            $usedTcpCmdlet = $true
            foreach ($c in $conns) {
                if ($c.OwningProcess -gt 0 -and $listenerPids -notcontains $c.OwningProcess) {
                    $listenerPids += [int]$c.OwningProcess
                }
            }
        } catch { }
        if (-not $usedTcpCmdlet) {
            $nsOut = netstat.exe -ano 2>$null
            foreach ($ln in @($nsOut)) {
                $parts = ($ln.Trim() -split '\s+')
                if ($parts.Count -ge 5 -and $parts[0] -eq 'TCP' -and $parts[3] -eq 'LISTENING') {
                    foreach ($cp in $checkPorts) {
                        if ($parts[1].EndsWith(":$cp")) {
                            $lpid = 0
                            if ([int]::TryParse($parts[4], [ref]$lpid) -and $lpid -gt 0 -and $listenerPids -notcontains $lpid) {
                                $listenerPids += $lpid
                            }
                        }
                    }
                }
            }
        }
        foreach ($lpid in $listenerPids) {
            if ($checkedTargets.ContainsKey($lpid)) { continue }
            $img = [MuseBridgeProcCheck]::GetImagePath($lpid)
            $baseName = if ($img) { [System.IO.Path]::GetFileName($img).ToLowerInvariant() } else { '' }
            if (-not $img -or $img.StartsWith($venvPrefixNorm, [System.StringComparison]::OrdinalIgnoreCase) -or $baseName -like 'jupyter*.exe' -or $baseName -eq 'python.exe' -or $baseName -eq 'pythonw.exe') {
                $checkedTargets[$lpid] = 'Jupyter'
            }
        }

        # Source 2: Win32_Process entries referencing this install's venv.
        try {
            $wmiProcs = @(Get-CimInstance Win32_Process -Filter "Name='jupyter-lab.exe' OR Name='jupyter.exe' OR Name='python.exe' OR Name='pythonw.exe'" -ErrorAction Stop)
            foreach ($wp in $wmiProcs) {
                $wpid = [int]$wp.ProcessId
                if ($wpid -le 0 -or $checkedTargets.ContainsKey($wpid)) { continue }
                $ep = "$($wp.ExecutablePath)"
                $cl = "$($wp.CommandLine)"
                $inVenv = $ep.StartsWith($venvPrefixNorm, [System.StringComparison]::OrdinalIgnoreCase) -or ($cl.IndexOf($venvPrefixNorm, [System.StringComparison]::OrdinalIgnoreCase) -ge 0)
                if ($inVenv -and ($wp.Name -like 'jupyter*' -or $cl -match 'jupyter|ipykernel')) {
                    $checkedTargets[$wpid] = 'Jupyter'
                }
            }
        } catch { }

        $privStates = @()
        foreach ($kv in $checkedTargets.GetEnumerator()) {
            $st = [MuseBridgeProcCheck]::GetElevationState($kv.Key)
            if ($st -eq 'exited') { continue }
            $privStates += $st
            if ($mode -eq 'sandbox') {
                if ($st -eq 'elevated') {
                    $procPrivProblems += "sandbox mode violation: running $($kv.Value) (PID $($kv.Key)) is elevated (admin token; expected Limited) - fix Step 6 task RunLevel to Limited and restart Tray non-elevated"
                } elseif ($st -eq 'access_denied') {
                    $procPrivProblems += "sandbox mode violation/unverified: cannot inspect privilege token of running $($kv.Value) (PID $($kv.Key)) (access denied - likely running elevated or under another account; re-run check-all as administrator to confirm or restart Tray non-elevated)"
                } elseif ($st -ne 'limited') {
                    $procPrivProblems += "sandbox mode: could not verify privilege level of running $($kv.Value) (PID $($kv.Key)) ($st)"
                }
            }
        }
        if ($privStates.Count -gt 0) {
            $uniqPriv = @($privStates | Select-Object -Unique)
            $procPrivSummary = "process privilege: $($uniqPriv -join '/')"
        }
    } catch {
        if ($mode -eq 'sandbox') {
            $procPrivProblems += "could not check running Tray/Jupyter process privilege levels: $_"
        }
    }

    # Install-folder ACL check: scheduled tasks run files inside the install
    # folder (Highest in full mode, Limited in sandbox mode), so unexpected
    # write/modify/change-permissions grants (e.g. Everyone, Users,
    # Authenticated Users) are a privilege-escalation / tampering surface.
    # Assumptions documented here (robust for normal single-user installs on
    # both C:\MuseForWindows and %USERPROFILE%\MuseForWindows):
    #   - Locale-independent: evaluates Windows SIDs and raw Win32 access
    #     masks directly via GetAccessRules(..., SecurityIdentifier).
    #   - Expected write principals: NT AUTHORITY\SYSTEM (S-1-5-18),
    #     BUILTIN\Administrators (S-1-5-32-544), NT SERVICE\TrustedInstaller
    #     (S-1-5-80-... inherited from C:\), current user account SID, and
    #     the UserProfile owner SID recorded in MuseBridgeTray.settings.json.
    #   - Inherited standard entries that do NOT grant write to existing
    #     objects are allowed: read/execute-only ACEs (e.g. Users:(RX),
    #     ALL APPLICATION PACKAGES:(RX)) and CREATOR OWNER (S-1-3-0) when
    #     PropagationFlags includes InheritOnly.
    #   - Broad write grants (Everyone, Users, Authenticated Users, Guests,
    #     other unexpected accounts) FAIL with a clear remediation hint.
    $aclProblems = @()
    try {
        $writeMask = [uint32]0x500D0156
        $allowedWriteSids = @(
            'S-1-5-18',
            'S-1-5-32-544',
            'S-1-5-80-956008885-3418522649-1831038044-1853292631-2271478464'
        )
        try {
            $curSid = [System.Security.Principal.WindowsIdentity]::GetCurrent().User.Value
            if ($curSid -and $allowedWriteSids -notcontains $curSid) { $allowedWriteSids += $curSid }
        } catch { }
        if ($settingsUserProfile -and (Test-Path -LiteralPath $settingsUserProfile)) {
            try {
                $profOwnerSid = (Get-Acl -LiteralPath $settingsUserProfile).GetOwner([System.Security.Principal.SecurityIdentifier]).Value
                if ($profOwnerSid -and $profOwnerSid -match '^S-1-5-21-.*-\d+$' -and $allowedWriteSids -notcontains $profOwnerSid) {
                    $allowedWriteSids += $profOwnerSid
                }
            } catch { }
        }

        $aclDirs = @($RepoRoot)
        if (Test-Path -LiteralPath $TrayDir -PathType Container) { $aclDirs += $TrayDir }
        if (Test-Path -LiteralPath $VenvDir -PathType Container) { $aclDirs += $VenvDir }

        $aclFindings = @()
        foreach ($dirPath in $aclDirs) {
            $acl = Get-Acl -LiteralPath $dirPath -ErrorAction Stop
            $rules = $acl.GetAccessRules($true, $true, [System.Security.Principal.SecurityIdentifier])
            $seenDirSids = @{}
            foreach ($rule in $rules) {
                if ($rule.AccessControlType -ne [System.Security.AccessControl.AccessControlType]::Allow) { continue }
                $rawMask = [uint32]($rule.FileSystemRights.value__ -band 0xFFFFFFFFL)
                if (($rawMask -band $writeMask) -eq 0) { continue }
                $sidStr = $rule.IdentityReference.Value
                if ($allowedWriteSids -contains $sidStr) { continue }
                if ($sidStr -eq 'S-1-3-0' -and (($rule.PropagationFlags -band [System.Security.AccessControl.PropagationFlags]::InheritOnly) -ne 0)) { continue }
                if ($seenDirSids.ContainsKey($sidStr)) { continue }
                $seenDirSids[$sidStr] = $true
                $acctName = $sidStr
                try {
                    $nt = $rule.IdentityReference.Translate([System.Security.Principal.NTAccount]).Value
                    if ($nt) { $acctName = "$nt ($sidStr)" }
                } catch { }
                $rightsText = "$($rule.FileSystemRights)"
                if ($rightsText -match '^-?\d+$') {
                    $rightsText = "0x$($rawMask.ToString('X8'))"
                }
                $aclFindings += "$dirPath grants write ($rightsText) to $acctName"
            }
        }
        if ($aclFindings.Count -gt 0) {
            $aclProblems += "install-folder ACL unsafe: $($aclFindings -join '; ') - restrict write access to your own account, Administrators, and SYSTEM (inspect with icacls `"$RepoRoot`", remove broad write grants such as Everyone/Users/Authenticated Users, or install under %USERPROFILE%\MuseForWindows)"
        }
    } catch {
        $aclProblems += "could not verify install-folder ACL: $_"
    }

    $problems = @()
    if (-not $tray) { $problems += 'Tray is not running (double-click RunLocalMuse.bat)' }
    if ($missingTasks.Count -gt 0) { $problems += "scheduled task(s) missing: $($missingTasks -join ', ') (install-steps.md step 6)" }
    if ($missingFw.Count -gt 0) { $problems += "firewall rule(s) missing: $($missingFw -join ', ') (install-steps.md step 7)" }
    if (-not $venvOk) { $problems += "Python environment incomplete: $VenvPython or jupyter.exe missing (install-steps.md step 3)" }
    if ($kernelspecProblem) { $problems += $kernelspecProblem }
    if (-not $trayExeOk) { $problems += "MuseBridgeTray.exe missing: $TrayDir (install-steps.md step 5)" }
    foreach ($sp in $traySettingsProblems) { $problems += $sp }
    if (-not $traySettingsOk) { $problems += "MuseBridgeTray.settings.json missing: $TrayDir (re-run install-steps.md step 5 to rewrite it)" }
    if (-not $settingsOk) { $problems += "$settingsDetail (re-run install-steps.md step 6 for that task)" }
    foreach ($pp in $procPrivProblems) { $problems += $pp }
    foreach ($ap in $aclProblems) { $problems += $ap }
    if ($hbProblem) { $problems += "$hbProblem (Tray may be stuck; check $(Join-Path $TrayDir 'tray.log'))" }
    if ($budgetProblem) { $problems += $budgetProblem }
    if ($problems.Count -eq 0) {
        $privPart = if ($procPrivSummary) { "; $procPrivSummary" } else { '' }
        Write-Segment 'Tray' 'PASS' ("MuseBridgeTray running (mode: $mode, PID $(($tray | Select-Object -First 1).Id)$privPart); scheduled tasks: $($foundTasks -join ', ') (settings ok); firewall rules: $($fwRules -join ', '); venv executables ok; kernelspec native; Tray files ok; install-folder ACL ok; heartbeat fresh ($([int]$hbAge) s)$noteStr")
    } else {
        Write-Segment 'Tray' 'FAIL' ("$($problems.Count) problem(s) found$noteStr`n  - " + ($problems -join "`n  - "))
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
            Write-Segment 'Kernels' 'FAIL' "$count kernels are open, more than the limit of $KernelWarnAbove"
        } else {
            Write-Segment 'Kernels' 'PASS' "$count kernel(s) on server"
        }
    } catch {
        Write-Segment 'Kernels' 'FAIL' "could not list kernels: $_"
    }
}

# --- 5. agy CLI -----------------------------------------------------------
try {
    $agyDone = $false
    $agyCmd = Get-Command agy -ErrorAction SilentlyContinue
    $agyExe = ''
    if ($agyCmd) {
        $agyExe = $agyCmd.Source
    } elseif ($env:LOCALAPPDATA) {
        $cand = Join-Path $env:LOCALAPPDATA 'agy\bin\agy.exe'
        if (Test-Path -LiteralPath $cand) { $agyExe = $cand }
    }
    if (-not $agyExe -and $settingsUserProfile) {
        $cand = Join-Path $settingsUserProfile 'AppData\Local\agy\bin\agy.exe'
        if (Test-Path -LiteralPath $cand) { $agyExe = $cand }
    }
    if (-not $agyExe -or -not (Test-Path -LiteralPath $agyExe)) {
        Write-Segment 'agy CLI' 'SKIP' 'agy is not installed. It is optional; the bridge does not need it'
        $agyDone = $true
    }
    $helpOut = if ($agyDone) { '' } else { & $agyExe --help 2>&1 | Out-String }
    if ($agyDone) {
        # already reported SKIP above
    } elseif ($LASTEXITCODE -eq 0 -and $helpOut) {
        Write-Segment 'agy CLI' 'PASS' "agy found at $agyExe and answers --help"
    } else {
        Write-Segment 'agy CLI' 'FAIL' 'agy is installed but does not answer'
    }
} catch {
    Write-Segment 'agy CLI' 'FAIL' "agy check failed: $_"
}

# --- Summary --------------------------------------------------------------
Write-Host ''
Write-Host 'Summary:'
$results.GetEnumerator() | ForEach-Object { Write-Host "  $($_.Key): $($_.Value)" }
$skipped = @($results.GetEnumerator() | Where-Object { $_.Value -eq 'SKIP' } | ForEach-Object { $_.Key })
if ($results.Values -contains 'FAIL') {
    if ($skipped.Count -gt 0) { Write-Host "Skipped segment(s): $($skipped -join ', ')" }
    Write-Host 'Result: FAIL - follow the next step under the first [FAIL] above, then run this again.'
    exit 1
}
if ($skipped.Count -gt 0) {
    Write-Host "Result: PASS (with skipped segment(s): $($skipped -join ', ')) - not every segment ran."
    exit 0
}
Write-Host 'Result: PASS - all segments ok.'
exit 0
