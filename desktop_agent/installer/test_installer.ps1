# Installs, runs, updates and uninstalls the real installer. Refuses to run where Echo is installed or has data.
param([Parameter(Mandatory)][string]$Setup, [string]$Models = "")
$ErrorActionPreference = "Stop"
$name = "Echo Desktop Agent"
$program = "$env:LOCALAPPDATA\Programs\$name"
$data = "$env:LOCALAPPDATA\$name"
$menu = "$env:APPDATA\Microsoft\Windows\Start Menu\Programs\Echo"
$run = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Run"
$quiet = "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART"

function Assert($condition, $what) {
    if (-not $condition) { throw "FAILED: $what" }
    Write-Host "ok: $what"
}
function Invoke-Program($file, $arguments) { (Start-Process $file $arguments -Wait -PassThru).ExitCode }
function Get-Autostart { (Get-ItemProperty $run).$name }
function Test-SignIn { [bool](cmdkey /list | Select-String -SimpleMatch "$name (installed)/web_search") }
function Start-Echo($arguments, $title) {
    $process = Start-Process "$program\Echo.exe" $arguments -PassThru
    for ($i = 0; $i -lt 60 -and -not $process.HasExited; $i++) {
        $process.Refresh()
        if ($process.MainWindowTitle -eq $title) { break }
        Start-Sleep -Milliseconds 500
    }
    Assert ($process.MainWindowTitle -eq $title) "the window '$title' opens"
    $process
}

if ((Test-Path $program) -or (Test-Path $data)) { throw "Echo is installed or has data here. Not touching it." }
$echo = $null
try {
    Assert ((Invoke-Program $Setup $quiet) -eq 0) "installs without administrator rights"
    Assert ((Test-Path "$program\Echo.exe") -and (Test-Path "$menu\Echo.lnk")) "program and Start menu entries exist"
    Assert (-not (Get-Autostart)) "doesn't start on login unless you choose it"
    if ($Models) { $null = New-Item $data -ItemType Directory -Force; Copy-Item $Models "$data\models" -Recurse }
    & "$program\EchoConsole.exe" --check
    Assert ($LASTEXITCODE -eq 0) "the check finds nothing broken"
    $answer = "volume 30", "exit" | & "$program\EchoConsole.exe" --no-ai --dry-run
    Assert ("$answer" -match "\[dry run\]") "text mode works"

    $echo = Start-Echo "--dry-run" "Welcome to Echo"
    $null = Invoke-Program "$program\unins000.exe" $quiet
    Assert (Test-Path "$program\Echo.exe") "doesn't uninstall while Echo runs"
    $echo | Stop-Process -Force
    $echo.WaitForExit()
    Set-Content "$data\.env" "AI_PROVIDER=none"
    $echo = Start-Echo "--dry-run" "Echo"
    $echo | Stop-Process -Force
    $echo.WaitForExit()

    Assert ((Invoke-Program $Setup $quiet) -eq 0) "updates over an existing version"
    Set-ItemProperty $run $name "test"
    $null = Invoke-Program "cmdkey.exe" "/generic:`"$name (installed)/web_search`" /user:test /pass:test"
    Assert (Test-SignIn) "a test sign-in is saved"
    $null = & "$program\EchoConsole.exe" --connections
    Assert ($LASTEXITCODE -eq 0) "saved sign-ins can be read"
    $null = Invoke-Program "$program\unins000.exe" $quiet
    Assert (-not (Test-Path $program) -and -not (Test-Path $menu)) "uninstalling removes program and Start menu entries"
    Assert (-not (Get-Autostart)) "uninstalling removes start on login"
    Assert ((Get-Content "$data\.env") -eq "AI_PROVIDER=none" -and (Test-SignIn)) "uninstalling keeps your data unless you choose otherwise"

    $null = Invoke-Program $Setup $quiet
    $null = Invoke-Program "$program\unins000.exe" ($quiet + "/DELETEDATA")
    Assert (-not (Test-Path $program) -and -not (Test-Path $data)) "with /DELETEDATA nothing is left on disk"
    Assert (-not (Test-SignIn)) "saved sign-ins are gone"
    $left = Get-ChildItem HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall | Get-ItemProperty | Where-Object DisplayName -like "$name*"
    Assert (-not $left) "Windows no longer lists Echo as installed"
}
finally {
    if ($echo -and -not $echo.HasExited) { $echo | Stop-Process -Force }
}
