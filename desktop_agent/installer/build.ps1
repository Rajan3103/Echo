# Builds dist\EchoSetup-<version>.exe. Needs Inno Setup 6 and: python -m pip install -r requirements-build.txt -c constraints.txt
param([string]$Python = "python", [string]$Iscc = "")
$ErrorActionPreference = "Stop"
$root = Split-Path $PSScriptRoot
$version = [regex]::Match((Get-Content "$root\agent\__init__.py" -Raw), '__version__ = "([\d.]+)"').Groups[1].Value

if (-not $Iscc) {
    $places = @("${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe", "$env:ProgramFiles\Inno Setup 6\ISCC.exe",
                "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe")
    $Iscc = $places | Where-Object { Test-Path $_ } | Select-Object -First 1
    if (-not $Iscc) { throw "Inno Setup 6 wasn't found. Get it with: winget install JRSoftware.InnoSetup" }
}

& $Python -m PyInstaller "$PSScriptRoot\echo.spec" --noconfirm --clean --log-level WARN --distpath "$root\dist" --workpath "$root\build\pyinstaller"
if ($LASTEXITCODE) { throw "PyInstaller failed" }
& $Iscc /Qp "/DVersion=$version" "$PSScriptRoot\echo.iss"
if ($LASTEXITCODE) { throw "Inno Setup failed" }

$setup = "$root\dist\EchoSetup-$version.exe"
$size = (Get-Item $setup).Length / 1MB
Write-Output ("{0}  {1:N0} MB`nSHA256 {2}" -f $setup, $size, (Get-FileHash $setup -Algorithm SHA256).Hash)
