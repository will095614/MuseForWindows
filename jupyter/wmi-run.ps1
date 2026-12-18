<#
.SYNOPSIS
  Launch a long-running task on this PC via WMI (Win32_Process Create) and
  track it with a status file.

.DESCRIPTION
  Long tasks must NOT be started from inside a Jupyter kernel: deleting a
  kernel kills its whole detached process tree, so the task would die with
  the kernel (see jupyter/cleanup-kernels.py). WMI-launched processes are
  independent of any kernel and survive kernel cleanup.

  The script starts the process, writes a status file with the PID and
  start time, and - when -Wait is given - waits on the process handle
  until exit and records the finish time and exit code in the same status file.

  The child process inherits no console from the caller, so its own
  stdout/stderr must be redirected by the command itself (see the example);
  -LogFile is only a convenience that appends the redirection for you when
  the command is a single executable call.

.PARAMETER Command
  The full command line to run, e.g. 'python <work-path>\job.py'.
  Use <work-path> style placeholders in docs; put your real path here.

.PARAMETER WorkingDirectory
  Working directory for the child process. Defaults to the current directory.

.PARAMETER StatusFile
  Path of the JSON status file. Defaults to wmi-task-status.json in the
  current directory. Fields: pid, command, working_directory, started_at_utc,
  status (running/finished/error), finished_at_utc, exit_code.

.PARAMETER LogFile
  Optional log path. When given, output is redirected to this file
  (the command is wrapped so stdout and stderr both go there).
  The command is wrapped as cmd /S /c "<command> > "<log>" 2>&1":
  /S makes cmd strip exactly the outer pair of quotes and preserve
  everything else, so inner quotes in $Command (e.g. a quoted path
  with spaces) survive intact. Without /S, cmd's quote heuristic can
  keep or drop quotes unpredictably; and without the outer quotes, a
  command starting with a quoted path breaks, because cmd then strips
  the first quote and the closing quote of the log path instead
  (verified live: a quoted exe path with spaces failed with no log).

.PARAMETER Wait
  Wait for the process to finish and update the status file with the
  finish time and exit code. Without -Wait the script returns as soon as
  the process is started.

.PARAMETER TimeoutMinutes
  With -Wait, give up waiting after this many minutes (the process keeps
  running; the status file stays at status=running). Default is 120.
  Pass 0 explicitly to wait forever.

  Reading the status file later: a PID alone is not proof the task is
  still running, because Windows reuses PIDs. Before trusting a status
  file, check that the PID still exists AND that the process start time
  matches started_at_utc (within a few minutes); a mismatch means the
  PID was recycled by an unrelated process. This script applies the
  same check itself before waiting on the process handle.

.EXAMPLE
  .\wmi-run.ps1 -Command 'python <work-path>\job.py' -LogFile '<work-path>\job.log' -Wait
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string]$Command,

    [string]$WorkingDirectory = (Get-Location).Path,

    [string]$StatusFile = (Join-Path (Get-Location).Path 'wmi-task-status.json'),

    [string]$LogFile = '',

    [switch]$Wait,

    # 35791 min is the largest timeout whose millisecond value still
    # fits Int32: 35791 * 60 * 1000 = 2147460000 < 2147483647.
    # WaitForExit takes Int32 milliseconds; anything larger overflows.
    [ValidateRange(0, 35791)]
    [int]$TimeoutMinutes = 120
)

$ErrorActionPreference = 'Stop'

if (-not (Test-Path -Path $WorkingDirectory -PathType Container)) {
    throw "WorkingDirectory does not exist: $WorkingDirectory"
}

if (-not [System.IO.Path]::IsPathRooted($StatusFile)) {
    $StatusFile = [System.IO.Path]::GetFullPath((Join-Path (Get-Location).Path $StatusFile))
}

function Write-StatusFile([System.Collections.IDictionary]$Status) {
    # UTF-8 WITHOUT BOM: Windows PowerShell's Set-Content -Encoding UTF8
    # writes a BOM, which breaks JSON readers that expect plain UTF-8.
    $json = ($Status | ConvertTo-Json)
    [System.IO.File]::WriteAllText($StatusFile, $json, (New-Object System.Text.UTF8Encoding($false)))
}

function Get-MatchingProcess([int]$ProcessId, [string]$StartedAtUtc) {
    # Returns the process only if it is still the one we started: the PID
    # must exist AND its start time must match started_at_utc. A PID whose
    # start time does not match was recycled by an unrelated process.
    # Returns $null if the process has already exited; throws on a mismatch.
    try {
        $candidate = [System.Diagnostics.Process]::GetProcessById($ProcessId)
    } catch {
        return $null
    }
    try {
        $processStart = $candidate.StartTime.ToUniversalTime()
    } catch {
        # Exited between the lookup and the StartTime read.
        return $null
    }
    # Compare in UTC on both sides. (DateTime::Parse of a 'Z' string converts
    # to local time, so comparing its raw Ticks against StartTime converted
    # to UTC is off by the UTC offset; DateTimeOffset parses 'Z' correctly.)
    $started = [DateTimeOffset]::Parse($StartedAtUtc).UtcDateTime
    $skew = ($started - $processStart).TotalSeconds
    # The process started before we recorded started_at_utc, so skew is
    # normally a few seconds; allow up to 5 minutes for clock/scheduling lag.
    if ($skew -lt -10 -or $skew -gt 300) {
        throw "PID $ProcessId no longer matches started_at_utc $StartedAtUtc (process started $($candidate.StartTime.ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ'))); the PID was probably recycled by an unrelated process."
    }
    return $candidate
}

if ($LogFile) {
    if ($LogFile -match '"') {
        throw "LogFile path must not contain double-quote characters: $LogFile"
    }
    # cmd /S /c "..." : /S makes cmd strip exactly the outer pair of
    # quotes and preserve everything else, so inner quotes in $Command
    # (e.g. a quoted path with spaces) survive intact. Without /S, cmd's
    # quote heuristic can keep or drop quotes unpredictably; and without
    # the outer quotes, a command starting with a quoted path breaks,
    # because cmd then strips the first quote and the log path's closing
    # quote instead (verified live on the PC).
    $Command = "cmd /S /c `"$Command > `"$LogFile`" 2>&1`""
}

$startup = New-CimInstance -ClassName Win32_ProcessStartup -Property @{ ShowWindow = [uint16]0 } -ClientOnly
$createArgs = @{
    CommandLine               = $Command
    CurrentDirectory          = $WorkingDirectory
    ProcessStartupInformation = $startup
}
$result = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments $createArgs

if ($result.ReturnValue -ne 0) {
    throw "Win32_Process Create failed with return value $($result.ReturnValue)."
}

$processId = $result.ProcessId
$startedAt = (Get-Date).ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ')

$proc = $null
if ($Wait) {
    # Hidden-window startup (ShowWindow=0 above) and waiting via the
    # process handle below (no polling). Validate that the PID we got is
    # really our process (alive, start time matches) before trusting its handle.
    $proc = Get-MatchingProcess -ProcessId $processId -StartedAtUtc $startedAt
    if ($null -eq $proc) {
        Write-Host "PID $processId already finished before its handle could be opened; exit code is unknown, check the log file."
    } else {
        $null = $proc.Handle
    }
}

$status = [ordered]@{
    pid               = $processId
    command           = $Command
    working_directory = $WorkingDirectory
    started_at_utc    = $startedAt
    status            = 'running'
    finished_at_utc   = $null
    exit_code         = $null
}
Write-StatusFile $status
Write-Host "Started PID $processId; status file: $StatusFile"

if (-not $Wait) {
    return
}

$exitCode = $null
$waitError = $null
if ($null -ne $proc) {
    try {
        # Check the PID still exists and still matches immediately before
        # waiting on the handle: if the process exited and Windows recycled
        # the PID in the meantime, Get-MatchingProcess throws instead of
        # letting us wait on a stranger. If it already exited, the handle
        # we hold still reports its exit code.
        $null = Get-MatchingProcess -ProcessId $processId -StartedAtUtc $startedAt
        if ($TimeoutMinutes -gt 0) {
            $exited = $proc.WaitForExit($TimeoutMinutes * 60 * 1000)
            if (-not $exited) {
                Write-Host "Timeout reached; PID $processId is still running. Status file left at running."
                return
            }
        } else {
            $proc.WaitForExit()
        }
        $exitCode = $proc.ExitCode
    }
    catch {
        $waitError = $_.Exception.Message
    }
    finally {
        $proc.Dispose()
    }
}

if ($null -ne $waitError) {
    $status['status'] = 'error'
    $status['error'] = $waitError
    $status['finished_at_utc'] = (Get-Date).ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ')
    $status['exit_code'] = $null
    Write-StatusFile $status
    throw "Wait failed for PID ${processId}: $waitError"
}

$status['status'] = 'finished'
$status['finished_at_utc'] = (Get-Date).ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ')
$status['exit_code'] = $exitCode
Write-StatusFile $status
Write-Host "PID $processId finished with exit code $exitCode; status file updated: $StatusFile"
