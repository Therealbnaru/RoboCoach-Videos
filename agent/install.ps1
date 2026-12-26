param([Parameter(Mandatory=$true)][string]$Pythonw)
$ErrorActionPreference='Stop'
$root=Split-Path -Parent $PSScriptRoot
$name='RoboCoach Replay OCR'
if(!(Test-Path -LiteralPath $Pythonw -PathType Leaf)){throw 'Python windowless executable missing'}
if(Get-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue){throw 'Task already installed'}
$user=[Security.Principal.WindowsIdentity]::GetCurrent().Name
$principal=New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited
if(!(Test-Path -LiteralPath (Join-Path $root 'vision\tessdata\eng.traineddata'))){throw 'Missing OCR data. See agent/README.md'}
$console=Join-Path (Split-Path $Pythonw) python.exe
Push-Location $root
try {
    & $console -c "import sys; sys.path.insert(0,'agent'); import worker, auto"
    if($LASTEXITCODE -ne 0){throw 'Python dependencies missing. See agent/README.md'}
    New-Item -ItemType Directory -Path (Join-Path $root 'local\recordings') -Force | Out-Null
    foreach($app in 'git.exe','ffmpeg.exe','yt-dlp.exe'){Get-Command $app -ErrorAction Stop | Out-Null}
} finally {Pop-Location}
$action=New-ScheduledTaskAction -Execute $Pythonw -Argument ('"'+(Join-Path $PSScriptRoot 'worker.py')+'"') -WorkingDirectory $root
$login=New-ScheduledTaskTrigger -AtLogOn -User $user
$trigger=New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes 15)
$settings=New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Minutes 13) -Priority 7
Register-ScheduledTask -TaskName $name -Action $action -Principal $principal -Trigger @($login,$trigger) -Settings $settings -Description 'Check RoboCoach replay candidates on AC power. Saves local OCR evidence and never approves clips.'
Get-ScheduledTaskInfo -TaskName $name | Select-Object NextRunTime,LastTaskResult
Write-Host 'Installed. Check local\status.json for the outcome of each pass.'
