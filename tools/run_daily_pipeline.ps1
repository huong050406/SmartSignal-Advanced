# SmartSignal scheduled runner - Windows PowerShell 5.1 compatible.
# Updates the EXISTING task target in place; no additional app or database.
$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$Preview = Join-Path $Root 'phase25_preview'
$LogFile = Join-Path $Preview 'data\reports\daily_pipeline_scheduled.log'
$Utf8 = New-Object System.Text.UTF8Encoding($false)
New-Item -ItemType Directory -Force -Path (Split-Path $LogFile -Parent) | Out-Null

function Write-Log([string] $Message) {
    [System.IO.File]::AppendAllText($LogFile, $Message + [Environment]::NewLine, $Utf8)
}

$OutFile = $null
$ErrFile = $null
try {
    Write-Log ("`n[" + (Get-Date -Format s) + '] START scheduled SmartSignal daily pipeline')
    if (-not (Test-Path -LiteralPath (Join-Path $Root '.env'))) {
        throw 'Missing root .env'
    }

    Remove-Item Env:\SSI_API_KEY -ErrorAction SilentlyContinue
    Remove-Item Env:\SSI_API_SECRET -ErrorAction SilentlyContinue

    Write-Log 'SSI credentials: existing root .env'

    $env:PYTHONIOENCODING = 'utf-8'
    $env:PYTHONUTF8 = '1'
    $env:PYTHONUNBUFFERED = '1'

    $Py = Join-Path (Split-Path -Parent $Root) '.venv\Scripts\python.exe'

    if (-not (Test-Path -LiteralPath $Py)) {
        throw 'Virtual environment not found'
    }

    Write-Log ('Project: ' + $Preview)

    Write-Log ('Python: ' + $Py)
    Push-Location -LiteralPath $Preview
    try {
        $OutFile = [System.IO.Path]::GetTempFileName()
        $ErrFile = [System.IO.Path]::GetTempFileName()
        # Start-Process writes raw Python stdout/stderr bytes to separate files.
        # This avoids Windows PowerShell 5.1 *>> UTF-16 redirection corruption.
        $env:SMARTSIGNAL_RUN_DATE = (Get-Date -Format 'yyyy-MM-dd')
        Write-Log ('Freshness reference date: ' + $env:SMARTSIGNAL_RUN_DATE)
        Write-Log ('[' + (Get-Date -Format s) + '] Launching Python pipeline')

        $Process = Start-Process -FilePath $Py -ArgumentList @('-m', 'scripts.daily_pipeline', '--apply') `
            -WorkingDirectory $Preview -PassThru -WindowStyle Hidden `
            -RedirectStandardOutput $OutFile -RedirectStandardError $ErrFile

        Write-Log ('Python PID: ' + $Process.Id)

        # Keep the native process handle available for ExitCode.
        $null = $Process.Handle

        while (-not $Process.WaitForExit(30000)) {
            Write-Log ('[' + (Get-Date -Format s) + '] Python still running | PID: ' + $Process.Id)
        }

        $Process.WaitForExit()
        $Process.Refresh()
        Write-Log ('[' + (Get-Date -Format s) + '] Python finished')
        $Stdout = [System.IO.File]::ReadAllText($OutFile, $Utf8)
        $Stderr = [System.IO.File]::ReadAllText($ErrFile, $Utf8)
        if ($Stdout) { Write-Log $Stdout.TrimEnd() }
        if ($Stderr) { Write-Log ('STDERR:' + [Environment]::NewLine + $Stderr.TrimEnd()) }
        if (-not $Process.HasExited) {
            throw 'Python process has not exited after wait.'
        }

        $PythonExitCode = $Process.ExitCode

        if ($null -eq $PythonExitCode) {
            Write-Log 'EXIT CODE: UNAVAILABLE'
            throw 'Python exited but exit code was unavailable.'
        }

        Write-Log ('EXIT CODE: ' + [string]$PythonExitCode)

        if ($PythonExitCode -ne 0) {
            throw ('Daily pipeline loi (exit=' + $PythonExitCode + '). Xem STDERR phia tren.')
        }
        $FreshnessCheck = @'
import sqlite3
from datetime import date
import os
from scripts.daily_pipeline import DB, ACTIVE_UNIVERSE

selected = tuple(ACTIVE_UNIVERSE)
marks = ','.join('?' for _ in selected)

with sqlite3.connect(DB.resolve().as_uri() + '?mode=ro', uri=True) as con:
    rows = con.execute(
        'SELECT symbol, MAX(trading_date) FROM daily_bars WHERE symbol IN (' + marks + ') GROUP BY symbol',
        selected
    ).fetchall()

today = date.fromisoformat(os.environ['SMARTSIGNAL_RUN_DATE'])
expected = today
while expected.weekday() >= 5:
    expected = expected.fromordinal(expected.toordinal() - 1)

target = expected.isoformat()
latest = max((d for _, d in rows if d), default=None)
fresh = sum(d == target for _, d in rows)
covered = len(rows)
total = len(selected)

print('RUN DATE:', today.isoformat())
print('EXPECTED WEEKDAY SESSION:', target)
print('LATEST AVAILABLE SESSION:', latest or 'NONE')
print('ACTIVE SYMBOL COVERAGE:', covered, '/', total)
print('UPDATED TO EXPECTED SESSION:', fresh, '/', total)
print('LATEST MIN:', min((d for _, d in rows if d), default='NONE'))
print('LATEST MAX:', latest or 'NONE')

if covered != total:
    print('STATUS: DATA PENDING - missing active symbols')
    raise SystemExit(2)

if latest is None or latest < target:
    print('STATUS: DATA PENDING - market session unavailable')
    raise SystemExit(2)

minimum = (total * 95 + 99) // 100
if fresh < minimum:
    print('STATUS: DATA PENDING - insufficient daily coverage')
    raise SystemExit(2)

if fresh < total:
    print('STATUS: PASS WITH WARNINGS - some symbols have no new bar')
else:
    print('STATUS: PASS - all symbols current')

raise SystemExit(0)
'@

        $Freshness = & $Py -c $FreshnessCheck
        $FreshnessExit = $LASTEXITCODE

        Write-Log ($Freshness -join [Environment]::NewLine)

        if ($FreshnessExit -eq 2) {
            throw 'DATA PENDING: Retry later.'
        }

        if ($FreshnessExit -ne 0) {
            throw 'Market freshness check failed.'
        }

        Write-Log ('[' + (Get-Date -Format s) + '] TASK PASS')

    }
    finally {
        Pop-Location
    }
}
catch {
    Write-Log ('[' + (Get-Date -Format s) + '] TASK FAILED: ' + $_.Exception.Message)
    Write-Error $_.Exception.Message
    exit 1
}
finally {
    Remove-Item Env:\SSI_API_KEY -ErrorAction SilentlyContinue
    Remove-Item Env:\SSI_API_SECRET -ErrorAction SilentlyContinue
    Remove-Item Env:\PYTHONIOENCODING -ErrorAction SilentlyContinue
    Remove-Item Env:\PYTHONUTF8 -ErrorAction SilentlyContinue
    Remove-Item Env:\PYTHONUNBUFFERED -ErrorAction SilentlyContinue
    if ($OutFile -and (Test-Path -LiteralPath $OutFile)) { Remove-Item -LiteralPath $OutFile -Force -ErrorAction SilentlyContinue }
    if ($ErrFile -and (Test-Path -LiteralPath $ErrFile)) { Remove-Item -LiteralPath $ErrFile -Force -ErrorAction SilentlyContinue }
}
