$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

$Python = Get-Command py -ErrorAction SilentlyContinue
if (-not $Python) {
    throw "Python 3.11+ is required on the BUILD machine only. End users do not install Python."
}

if (-not (Test-Path ".build-venv")) {
    py -3.11 -m venv .build-venv
}
$VenvPython = Join-Path $Root ".build-venv\Scripts\python.exe"
& $VenvPython -m pip install --upgrade pip
& $VenvPython -m pip install ".[dev]"

# Bundle the official Microsoft Visual C++ runtime bootstrapper for the Inno Setup package.
$PrereqDir = Join-Path $Root "installer\prereqs"
New-Item -ItemType Directory -Force -Path $PrereqDir | Out-Null
$VcRedist = Join-Path $PrereqDir "vc_redist.x64.exe"
Invoke-WebRequest -Uri "https://aka.ms/vs/17/release/vc_redist.x64.exe" -OutFile $VcRedist
$Signature = Get-AuthenticodeSignature -FilePath $VcRedist
if ($Signature.Status -ne "Valid" -or $Signature.SignerCertificate.Subject -notmatch "Microsoft") {
    Remove-Item $VcRedist -Force
    throw "Microsoft VC++ Redistributable signature validation failed."
}
& $VenvPython -m PyInstaller `
    --noconfirm `
    --clean `
    --windowed `
    --name DotpartLabelStudio `
    --paths src `
    --collect-all PySide6 `
    --collect-all pymobiledevice3 `
    --collect-all usb `
    --collect-all libusb_package `
    --collect-all segno `
    --collect-all barcode `
    --collect-all PIL `
    --collect-all openpyxl `
    src\dotpart\app.py

Write-Host "Build output: $Root\dist\DotpartLabelStudio"
Write-Host "Next: compile installer\DotpartLabelStudio.iss with Inno Setup 6."
