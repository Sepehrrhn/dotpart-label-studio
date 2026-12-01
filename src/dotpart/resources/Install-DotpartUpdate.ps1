param(
    [Parameter(Mandatory = $true)][string]$InstallerPath,
    [Parameter(Mandatory = $true)][int]$ProcessId,
    [Parameter(Mandatory = $true)][string]$InstallDir,
    [Parameter(Mandatory = $true)][string]$ExecutablePath,
    [Parameter(Mandatory = $true)][string]$LogPath
)

$ErrorActionPreference = "Stop"

function Write-UpdateLog([string]$Message) {
    $timestamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
    Add-Content -LiteralPath $LogPath -Value "[$timestamp] $Message" -Encoding UTF8
}

function Show-UpdateError([string]$Message) {
    try {
        Add-Type -AssemblyName System.Windows.Forms
        [System.Windows.Forms.MessageBox]::Show(
            ($Message + [Environment]::NewLine + [Environment]::NewLine +
             "گزارش عملیات:" + [Environment]::NewLine + $LogPath),
            "Dotpart Label Studio - Update",
            [System.Windows.Forms.MessageBoxButtons]::OK,
            [System.Windows.Forms.MessageBoxIcon]::Error
        ) | Out-Null
    } catch {
        Write-UpdateLog "Could not display the update error dialog: $_"
    }
}

try {
    New-Item -ItemType Directory -Force -Path (Split-Path -Parent $LogPath) | Out-Null
    Write-UpdateLog "Starting in-app update."

    $deadline = (Get-Date).AddSeconds(90)
    while ((Get-Process -Id $ProcessId -ErrorAction SilentlyContinue) -and (Get-Date) -lt $deadline) {
        Start-Sleep -Milliseconds 250
    }
    if (Get-Process -Id $ProcessId -ErrorAction SilentlyContinue) {
        throw "Dotpart Label Studio did not close within 90 seconds."
    }

    if (-not (Test-Path -LiteralPath $InstallerPath -PathType Leaf)) {
        throw "The downloaded setup file was not found."
    }
    if (-not (Test-Path -LiteralPath $ExecutablePath -PathType Leaf)) {
        throw "The installed application executable was not found."
    }

    $arguments = @(
        "/VERYSILENT",
        "/SUPPRESSMSGBOXES",
        "/NORESTART",
        "/SP-",
        "/CLOSEAPPLICATIONS",
        ('/DIR="' + $InstallDir + '"')
    )
    Write-UpdateLog "Launching the verified Dotpart setup."
    $setup = Start-Process -FilePath $InstallerPath -ArgumentList $arguments -Wait -PassThru
    if ($setup.ExitCode -ne 0) {
        throw "The setup program returned exit code $($setup.ExitCode)."
    }

    if (-not (Test-Path -LiteralPath $ExecutablePath -PathType Leaf)) {
        throw "The application executable is missing after setup."
    }

    Write-UpdateLog "Installation completed successfully. Restarting Dotpart Label Studio."
    Start-Process -FilePath $ExecutablePath -WorkingDirectory $InstallDir
    Start-Sleep -Seconds 5
    Remove-Item -LiteralPath $InstallerPath -Force -ErrorAction SilentlyContinue
    Write-UpdateLog "Update hand-off completed."
}
catch {
    $message = "به‌روزرسانی دات‌پارت کامل نشد: $($_.Exception.Message)"
    try {
        Write-UpdateLog $message
    } catch {
        # The log directory may not be writable; still show the failure to the user.
    }
    Show-UpdateError $message
    exit 1
}
