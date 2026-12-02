# Run ONCE on Windows PowerShell 5.1 as the same user who uses SmartSignal.
# This script never writes a plaintext API Secret into the source files.
$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$CredDir = Join-Path $Root 'data\private'
New-Item -ItemType Directory -Force -Path $CredDir | Out-Null
$CredFile = Join-Path $CredDir 'ssi_credential.xml'
Write-Host 'SSI API Key va Secret se duoc luu bang Windows DPAPI cho Windows user hien tai.'
$Key = Read-Host 'Nhap SSI API Key'
$Secret = Read-Host 'Nhap SSI API Secret' -AsSecureString
$Cred = New-Object System.Management.Automation.PSCredential($Key.Trim(), $Secret)
$Cred | Export-Clixml -Path $CredFile
$TaskName = 'SmartSignal Daily SSI Analysis'
$Runner = Join-Path $Root 'run_daily_pipeline.ps1'
$Action = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument ('-NoProfile -NonInteractive -ExecutionPolicy Bypass -File "' + $Runner + '"') -WorkingDirectory $Root
$Trigger = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday,Tuesday,Wednesday,Thursday,Friday -At '18:00'
$Principal = New-ScheduledTaskPrincipal -UserId ([System.Security.Principal.WindowsIdentity]::GetCurrent().Name) -LogonType Interactive -RunLevel Limited
$Settings = New-ScheduledTaskSettingsSet -ExecutionTimeLimit (New-TimeSpan -Hours 2) -MultipleInstances IgnoreNew -StartWhenAvailable
Register-ScheduledTask -TaskName $TaskName -Action $Action -Trigger $Trigger -Principal $Principal -Settings $Settings -Force | Out-Null
Write-Host 'TASK CREATED:' $TaskName
Write-Host 'Scheduled: Mon-Fri 18:00, Asia/Ho_Chi_Minh system local clock; requires Windows user logged in.'
Write-Host 'Log: data\reports\daily_pipeline_scheduled.log'



