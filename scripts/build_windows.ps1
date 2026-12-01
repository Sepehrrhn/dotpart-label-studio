$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

$Python = Get-Command py -ErrorAction SilentlyContinue
if (-not $Python) {
    throw "Python 3.11+ is required on the BUILD machine only. End users do not install Python."
}

$AppVersion = (py -3.11 -c "import tomllib; print(tomllib.load(open('pyproject.toml','rb'))['project']['version'])").Trim()
if ($LASTEXITCODE -ne 0 -or $AppVersion -notmatch '^\d+(\.\d+){1,3}$') {
    throw "Could not read a valid application version from pyproject.toml."
}
$env:APP_VERSION = $AppVersion

if (-not (Test-Path ".build-venv")) {
    py -3.11 -m venv .build-venv
}
$VenvPython = Join-Path $Root ".build-venv\Scripts\python.exe"
& $VenvPython -m pip install --upgrade pip
# Only install runtime dependencies into the frozen application environment.
# Test, lint, type-checking and documentation tools must not enter the bundle.
& $VenvPython -m pip install .
& $VenvPython -m pip install "pyinstaller>=6.11,<7"

# Bundle the official Microsoft Visual C++ runtime bootstrapper for Inno Setup.
$PrereqDir = Join-Path $Root "installer\prereqs"
New-Item -ItemType Directory -Force -Path $PrereqDir | Out-Null
$VcRedist = Join-Path $PrereqDir "vc_redist.x64.exe"
Invoke-WebRequest -Uri "https://aka.ms/vs/17/release/vc_redist.x64.exe" -OutFile $VcRedist
$Signature = Get-AuthenticodeSignature -FilePath $VcRedist
if ($Signature.Status -ne "Valid" -or $Signature.SignerCertificate.Subject -notmatch "Microsoft") {
    Remove-Item $VcRedist -Force
    throw "Microsoft VC++ Redistributable signature validation failed."
}

# PyInstaller Qt hooks collect only runtime Qt modules/plugins actually imported.
# Do not collect the complete PySide6 or pymobiledevice3 distributions.
$PyInstallerArgs = @(
    "--noconfirm",
    "--clean",
    "--windowed",
    "--name", "DotpartLabelStudio",
    "--paths", "src",
    "--add-data", "src\dotpart\resources;dotpart\resources",
    "--hidden-import", "pymobiledevice3.lockdown",
    "--hidden-import", "pymobiledevice3.usbmux",
    "--hidden-import", "pymobiledevice3.irecv_devices",
    "--collect-all", "usb",
    "--collect-all", "libusb_package",
    "--collect-all", "barcode",
    "src\dotpart\app.py"
)
& $VenvPython -m PyInstaller @PyInstallerArgs

Write-Host "Application version: $env:APP_VERSION"
Write-Host "Build output: $Root\dist\DotpartLabelStudio"
Write-Host "Next: compile installer\DotpartLabelStudio.iss with Inno Setup 6."
