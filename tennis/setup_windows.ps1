# Genesis Tennis on a Windows computer: everything, in one go. Safe to run again. Paper only: nothing here can place a bet or spend money.
#   powershell -ExecutionPolicy Bypass -File setup_windows.ps1
# Makes, all beside this repository: tennis-python, tennis-data and aneeshers (match history); and one scheduled task, GenesisTennis-Desk.
# Touches no other task, no other Python and no other project.
param([switch]$NoPush)
$ErrorActionPreference = 'Stop'
$here = $PSScriptRoot
$root = Split-Path (Split-Path $here -Parent) -Parent
$venv = Join-Path $root 'tennis-python'
function Say($t) { Write-Host ('[{0:HH:mm:ss}] {1}' -f (Get-Date), $t) }
function Must($what) { if ($LASTEXITCODE -ne 0) { throw "$what failed (code $LASTEXITCODE)" } }

# 0. if it is already set up here, stop our own task first; it is made again at the end
$task = 'GenesisTennis-Desk'
if (Get-ScheduledTask -TaskName $task -ErrorAction SilentlyContinue) {
    Stop-ScheduledTask -TaskName $task
    Unregister-ScheduledTask -TaskName $task -Confirm:$false
    Start-Sleep -Seconds 5
    $lock = Join-Path $root 'tennis-data\live\desk.lock'
    if (Test-Path $lock) { Remove-Item $lock }
    Say 'stopped the task that was already here'
}

# 1. the computer
$ram = [math]::Round((Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory / 1GB)
$free = [math]::Round((Get-PSDrive -Name $root.Substring(0, 1)).Free / 1GB)
Say "memory $ram GB, free disk $free GB"
if ($free -lt 5) { throw 'Needs 5 GB of free disk.' }
if ($ram -lt 7) { throw 'Needs 8 GB of memory: the daily learning would not fit.' }
Say ('free memory now {0:N1} GB; learning waits until 1.1 GB is free' -f ((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory / 1MB))
git --version | Out-Null; Must 'git'
$env:GIT_TERMINAL_PROMPT = '0'
if (-not $NoPush) {
    # asks GitHub whether this computer may push, without sending anything
    $ErrorActionPreference = 'Continue'; git -C $here push -q --dry-run origin HEAD 2>&1 | Out-Null; $ErrorActionPreference = 'Stop'
    if ($LASTEXITCODE -ne 0) { throw 'This computer cannot push to GitHub. Sign git in to GitHub and run this again. Nothing has been changed.' }
}

# 2. Python 3.12 or newer, in a folder of its own
$py = "$venv\Scripts\python.exe"
if (-not (Test-Path $py)) {
    $found = @()
    $ErrorActionPreference = 'Continue'
    if (Get-Command py.exe -ErrorAction SilentlyContinue) {
        foreach ($v in '3.13', '3.12', '3.14') { $x = & py.exe "-$v" -c 'import sys; print(sys.executable)' 2>$null; if ($LASTEXITCODE -eq 0 -and $x) { $found += $x } }
    }
    foreach ($v in '313', '312', '314') { foreach ($d in "$env:LOCALAPPDATA\Programs\Python\Python$v", "$env:ProgramFiles\Python$v", "C:\Python$v") { if (Test-Path "$d\python.exe") { $found += "$d\python.exe" } } }
    $ErrorActionPreference = 'Stop'
    if (-not $found) { throw 'No Python 3.12, 3.13 or 3.14 found. Install Python 3.13 from python.org and run this again.' }
    Say "using $($found[0])"
    & $found[0] -m venv $venv; Must 'making the Python folder'
}
Say 'installing the Python parts'
& $py -m pip install -q --disable-pip-version-check --only-binary=:all: -r "$here\requirements.txt"; Must 'pip'
$env:PYTHONUTF8 = '1'
Set-Location $here
if (-not $NoPush) { & $py -B -c "import sys, desk; sys.argv = ['desk.py', 'owner', '--desk=pc']; desk.PUSH = True; desk.DESK = 'pc'; desk.push() if desk.mine() else None"; & $py -B desk.py update; Must 'taking the newest code' }

# 3. history and learning, then the tests. The other desk keeps working meanwhile, so no price is missed
Say 'fetching the match history and teaching the models: ten to thirty minutes, at low priority'
& $py -B first_time.py; Must 'first_time.py'
Say 'running the tests'
& $py -B -m pytest -q tests -p no:cacheprovider; Must 'the tests'

# 4. take the ledger over. The other desk finishes its round, sees it and stops
$flags = @('--desk=pc')
if (-not $NoPush) {
    $flags += '--push'
    $was = & $py -B desk.py owner @flags; Must 'asking who has the ledger'
    if ($was -ne 'mine') {
        & $py -B desk.py claim @flags; Must 'taking the ledger over'
        Say 'waiting 13 minutes for the other desk to finish its round and stop'
        Start-Sleep -Seconds 780
        & $py -B desk.py update; Must 'catching up'
    }
}

# 5. one real round here, then the scheduled task
Say 'one real round'
& $py -B desk.py once @flags; Must 'the first round'
& "$here\install_task.ps1" -Python "$venv\Scripts\pythonw.exe" -Push:(-not $NoPush)
Start-ScheduledTask -TaskName $task
Say 'done. Read paper\PAGE.md, here or on GitHub. To stop it: install_task.ps1 -Remove'
