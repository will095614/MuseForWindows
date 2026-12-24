<#
.SYNOPSIS
  Pair this PC with Muse. Makes one file for you to upload to Muse.

.DESCRIPTION
  You run this yourself, in a window you can see. It:
    1. finds this PC's Tailscale address and the Jupyter port,
    2. asks for the Jupyter password you chose in Step 4,
    3. signs in once to prove that all three are right,
    4. saves the settings this PC uses for its own health check,
    5. writes one pairing file for Muse.
  Nothing is saved unless the sign-in works.

  The pairing file contains your password in plain text, like
  jupyter-password.txt. Upload it to Muse as an attachment, never paste it
  into chat, and delete it once Muse says it is connected.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -NoProfile -File scripts\pair.ps1
#>
[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$MuseRoot = [System.IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$TrayDir = Join-Path $MuseRoot 'MuseBridge\Tray'
$ConfigPath = Join-Path $MuseRoot 'jupyter\config.json'
$Driver = Join-Path $MuseRoot 'jupyter\driver.py'
$Python = Join-Path $MuseRoot 'jupyter-env\Scripts\python.exe'
$PairingFile = Join-Path $TrayDir 'muse-pairing-password.json'

function Stop-Pairing([string]$What, [string]$Next, [string]$Detail) {
    Write-Host ''
    Write-Host $What -ForegroundColor Red
    Write-Host '  What it means: nothing was saved or changed.'
    Write-Host "  Next step: $Next"
    if ($Detail) { Write-Host "  Detail: $Detail" }
    exit 1
}

function Write-PrivateFile([string]$Path, [string]$Text) {
    # Lock the file to this account, Administrators, and SYSTEM while it is
    # still empty, so the password is never readable by anyone else.
    $folder = Split-Path -Parent $Path
    $temp = Join-Path $folder ('.pairing-password-' + [guid]::NewGuid().ToString('N'))
    try {
        [System.IO.File]::WriteAllText($temp, '')
        $me = [System.Security.Principal.WindowsIdentity]::GetCurrent().User.Value
        $null = & icacls.exe $temp /inheritance:r /grant:r "*${me}:F" '*S-1-5-18:F' '*S-1-5-32-544:F'
        if ($LASTEXITCODE -ne 0) { throw "icacls exited $LASTEXITCODE for $temp" }
        # UTF-8 without BOM: a BOM would become part of the password.
        [System.IO.File]::WriteAllText($temp, $Text, (New-Object System.Text.UTF8Encoding($false)))
        Move-Item -LiteralPath $temp -Destination $Path -Force
    } finally {
        if (Test-Path -LiteralPath $temp) { Remove-Item -LiteralPath $temp -Force }
    }
}

function Read-JsonFile([string]$Path) {
    if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) { return $null }
    try {
        return ((Get-Content -LiteralPath $Path -Raw -Encoding UTF8).TrimStart([char]0xFEFF) | ConvertFrom-Json)
    } catch {
        return $null
    }
}

Write-Host 'Pairing this PC with Muse'
Write-Host ''

# --- What has to be there already ------------------------------------------
if (-not (Test-Path -LiteralPath (Join-Path $TrayDir 'MuseBridgeTray.settings.json') -PathType Leaf)) {
    Stop-Pairing 'Tray is not installed yet.' 'Finish Step 5 of docs\install-steps.md, then run this again.' "no settings file in $TrayDir"
}
if (-not (Test-Path -LiteralPath $Python -PathType Leaf)) {
    Stop-Pairing 'The Python environment is not ready yet.' 'Finish Step 3 of docs\install-steps.md, then run this again.' "$Python not found"
}

# --- 1. Address and port ---------------------------------------------------
$settings = Read-JsonFile (Join-Path $TrayDir 'MuseBridgeTray.settings.json')
$tsExe = $null
if ($settings -and $settings.TailscaleExe -and (Test-Path -LiteralPath "$($settings.TailscaleExe)")) { $tsExe = "$($settings.TailscaleExe)" }
if (-not $tsExe) {
    $tsCmd = Get-Command tailscale -ErrorAction SilentlyContinue
    if ($tsCmd) { $tsExe = $tsCmd.Source }
    elseif (Test-Path 'C:\Program Files\Tailscale\tailscale.exe') { $tsExe = 'C:\Program Files\Tailscale\tailscale.exe' }
}
if (-not $tsExe) {
    Stop-Pairing 'Tailscale was not found on this PC.' 'Finish Step 2 of docs\install-steps.md, then run this again.' ''
}
$address = $null
try { $address = @(& $tsExe ip -4 2>$null | ForEach-Object { "$_".Trim() } | Where-Object { $_ -match '^100\.(6[4-9]|[7-9]\d|1[01]\d|12[0-7])\.\d{1,3}\.\d{1,3}$' })[0] } catch { }
if (-not $address) {
    Stop-Pairing 'Tailscale is not connected.' 'Open Tailscale, sign in if it asks, wait until it says Connected, then run this again.' 'tailscale ip -4 gave no address'
}
$port = 8888
if ($settings -and $settings.PSObject.Properties['Port'] -and ($settings.Port -is [int]) -and $settings.Port -ge 1 -and $settings.Port -le 65535) { $port = $settings.Port }
Write-Host "  This PC:  $address, port $port"

# --- 2. Password -----------------------------------------------------------
Write-Host ''
Write-Host 'Type the Jupyter password you chose in Step 4. Nothing appears while you type.'
$secure = Read-Host 'Password' -AsSecureString
$bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
try { $password = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($bstr) }
finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr) }
if (-not $password) {
    Stop-Pairing 'No password was typed.' 'Run this again and type the password from Step 4.' ''
}
if ($password -ne $password.Trim()) {
    Stop-Pairing 'The password starts or ends with a space.' 'Muse cannot use a password like that. Repeat Step 4 with a password that has no space at either end.' ''
}

# --- 3. Prove it works before saving anything ------------------------------
Write-Host ''
Write-Host 'Checking the password with Jupyter. This takes up to 20 seconds...'
$testPassword = Join-Path $TrayDir ('.pairing-password-' + [guid]::NewGuid().ToString('N'))
$testConfig = Join-Path $TrayDir ('.pairing-password-' + [guid]::NewGuid().ToString('N') + '.json')
try {
    Write-PrivateFile $testPassword $password
    Write-PrivateFile $testConfig (ConvertTo-Json ([ordered]@{ host = $address; ports = @($port); password_file = $testPassword }))
    $oldPreference = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    $answer = & $Python $Driver --config $testConfig 2>&1 | Out-String
    $code = $LASTEXITCODE
    $ErrorActionPreference = $oldPreference
} finally {
    foreach ($f in @($testPassword, $testConfig)) {
        if (Test-Path -LiteralPath $f) { Remove-Item -LiteralPath $f -Force }
    }
}
if ($code -ne 0) {
    if ($answer -match 'did not accept the password') {
        Stop-Pairing 'Jupyter did not accept that password.' 'Check the password and run this again. If you changed it recently, choose Restart Jupyter in the Tray menu first. If you forgot it, repeat Step 4.' ''
    }
    if ($answer -match 'did not answer') {
        Stop-Pairing 'Jupyter is not running.' 'Double-click RunLocalMuse.bat, wait until the Tray icon is green, then run this again.' "no answer at ${address}:$port"
    }
    Stop-Pairing 'The connection test failed.' 'Read the message below. Tell Muse what it says if it is not clear.' "`n$answer"
}
Write-Host '  It works.' -ForegroundColor Green

# --- 4. This PC's own copy, used by scripts\check-all.ps1 -------------------
$config = Read-JsonFile $ConfigPath
if (-not ($config -is [pscustomobject])) { $config = New-Object psobject }
$passwordFile = Join-Path $TrayDir 'jupyter-password.txt'
$old = [Environment]::ExpandEnvironmentVariables("$($config.password_file)".Trim())
if ($old -and -not $old.StartsWith('<') -and [System.IO.Path]::IsPathRooted($old) -and (Test-Path -LiteralPath (Split-Path -Parent $old) -PathType Container)) {
    $passwordFile = $old   # the user keeps it somewhere else
}
$config | Add-Member -NotePropertyName host -NotePropertyValue $address -Force
$config | Add-Member -NotePropertyName ports -NotePropertyValue @($port) -Force
$config | Add-Member -NotePropertyName password_file -NotePropertyValue $passwordFile -Force
Write-PrivateFile $passwordFile $password
[System.IO.File]::WriteAllText($ConfigPath, (ConvertTo-Json $config -Depth 5), (New-Object System.Text.UTF8Encoding($false)))

# --- 5. The file for Muse --------------------------------------------------
Write-PrivateFile $PairingFile (ConvertTo-Json ([ordered]@{
    format      = 'muse-pairing-1'
    host        = $address
    ports       = @($port)
    password    = $password
    created_utc = (Get-Date).ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ')
}))

Write-Host ''
Write-Host 'Done. One thing left for you to do:' -ForegroundColor Green
Write-Host ''
Write-Host '  Upload this file to Muse as an attachment:'
Write-Host "    $PairingFile" -ForegroundColor Cyan
Write-Host '  and say: "Pair with this file."'
Write-Host ''
Write-Host 'The file contains your password. Do not paste it into chat or send it to anyone else.'
Write-Host 'Delete it from this PC when Muse says it is connected.'
