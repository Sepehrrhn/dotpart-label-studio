param(
    [Parameter(Mandatory = $true)]
    [string]$BaselineSetup,

    [string]$NewBuildDir = "dist\DotpartLabelStudio",
    [string]$OutputZip = "release\DotpartLabelStudio-Update-0.1.0-to-0.2.2-x64.zip",
    [string]$FromVersion = "0.1.0",
    [string]$ToVersion = "0.2.2"
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

$BaselineSetup = (Resolve-Path $BaselineSetup).Path
$NewBuildDir = (Resolve-Path $NewBuildDir).Path
$OutputZip = [IO.Path]::GetFullPath((Join-Path $Root $OutputZip))
$BaselineInstallDir = Join-Path $env:RUNNER_TEMP ("dotpart-baseline-" + [guid]::NewGuid().ToString("N"))
$PackageDir = Join-Path $env:RUNNER_TEMP ("dotpart-update-" + [guid]::NewGuid().ToString("N"))

function Get-FileMap([string]$Directory) {
    $base = [IO.Path]::GetFullPath($Directory).TrimEnd([char[]]@('\', '/'))
    $result = @{}
    Get-ChildItem -LiteralPath $base -File -Recurse | ForEach-Object {
        $relative = $_.FullName.Substring($base.Length).TrimStart([char[]]@('\', '/')).Replace('\', '/')
        if ($relative -match '^unins\d*\.(exe|dat|msg)$') {
            return
        }
        $hash = (Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
        $result[$relative] = [pscustomobject]@{
            FullName = $_.FullName
            Sha256 = $hash
        }
    }
    return $result
}

try {
    New-Item -ItemType Directory -Force -Path $BaselineInstallDir | Out-Null
    $installArguments = @(
        "/VERYSILENT",
        "/SUPPRESSMSGBOXES",
        "/NORESTART",
        "/SP-",
        ('/DIR="' + $BaselineInstallDir + '"')
    )
    $baselineProcess = Start-Process -FilePath $BaselineSetup -ArgumentList $installArguments -Wait -PassThru
    if ($baselineProcess.ExitCode -ne 0) {
        throw "The previous installer returned exit code $($baselineProcess.ExitCode)."
    }

    $baseExecutable = Join-Path $BaselineInstallDir "DotpartLabelStudio.exe"
    $newExecutable = Join-Path $NewBuildDir "DotpartLabelStudio.exe"
    if (-not (Test-Path -LiteralPath $baseExecutable -PathType Leaf)) {
        throw "The previous installation did not contain DotpartLabelStudio.exe."
    }
    if (-not (Test-Path -LiteralPath $newExecutable -PathType Leaf)) {
        throw "The new build does not contain DotpartLabelStudio.exe."
    }

    $oldFiles = Get-FileMap $BaselineInstallDir
    $newFiles = Get-FileMap $NewBuildDir
    $changedFiles = @()
    $deletedFiles = @()

    New-Item -ItemType Directory -Force -Path (Join-Path $PackageDir "files") | Out-Null

    foreach ($relative in ($newFiles.Keys | Sort-Object)) {
        $newFile = $newFiles[$relative]
        $isChanged = (-not $oldFiles.ContainsKey($relative)) -or
            ($oldFiles[$relative].Sha256 -ne $newFile.Sha256)
        if ($isChanged) {
            $destination = Join-Path (Join-Path $PackageDir "files") ($relative.Replace('/', '\'))
            New-Item -ItemType Directory -Force -Path (Split-Path -Parent $destination) | Out-Null
            Copy-Item -LiteralPath $newFile.FullName -Destination $destination -Force
            $changedFiles += [pscustomobject]@{
                path = $relative
                sha256 = $newFile.Sha256
            }
        }
    }

    foreach ($relative in ($oldFiles.Keys | Sort-Object)) {
        if (-not $newFiles.ContainsKey($relative)) {
            $deletedFiles += $relative
        }
    }

    if (-not ($changedFiles | Where-Object { $_.path -eq "DotpartLabelStudio.exe" })) {
        throw "The differential package must replace DotpartLabelStudio.exe."
    }

    $baseExecutableHash = (Get-FileHash -LiteralPath $baseExecutable -Algorithm SHA256).Hash.ToLowerInvariant()
    $targetExecutableHash = (Get-FileHash -LiteralPath $newExecutable -Algorithm SHA256).Hash.ToLowerInvariant()
    $manifest = [ordered]@{
        formatVersion = 2
        appName = "Dotpart Label Studio"
        appId = "{B1E4A5CD-7D9D-4DF1-83FD-3C2E8B4F779A}"
        fromVersion = $FromVersion
        toVersion = $ToVersion
        baseExecutableSha256 = $baseExecutableHash
        targetExecutableSha256 = $targetExecutableHash
        files = @($changedFiles)
        delete = @($deletedFiles)
    }
    $manifest | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path $PackageDir "manifest.json") -Encoding utf8

    Copy-Item -LiteralPath (Join-Path $PSScriptRoot "Apply-DotpartUpdate.ps1") -Destination (Join-Path $PackageDir "Apply-DotpartUpdate.ps1")
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot "Apply-DotpartUpdate.cmd") -Destination (Join-Path $PackageDir "Apply-DotpartUpdate.cmd")

    # Exercise the actual update against the clean 0.1.0 installation created above.
    # This validates the real Inno Setup registry values, path discovery, file hashes and replacement flow.
    $updater = Join-Path $PackageDir "Apply-DotpartUpdate.ps1"
    & $updater -InstallDir $BaselineInstallDir

    $updatedExecutableHash = (
        Get-FileHash -LiteralPath (Join-Path $BaselineInstallDir "DotpartLabelStudio.exe") -Algorithm SHA256
    ).Hash.ToLowerInvariant()
    if ($updatedExecutableHash -ne $targetExecutableHash) {
        throw "The differential updater failed its end-to-end executable hash validation."
    }
    Write-Host "End-to-end differential update validation passed."

    $uninstaller = Get-ChildItem -LiteralPath $BaselineInstallDir -Filter "unins*.exe" -File |
        Select-Object -First 1
    if ($null -ne $uninstaller) {
        $uninstallProcess = Start-Process -FilePath $uninstaller.FullName -ArgumentList @(
            "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART"
        ) -Wait -PassThru
        if ($uninstallProcess.ExitCode -ne 0) {
            throw "The temporary baseline installation could not be cleanly uninstalled."
        }
    }

    New-Item -ItemType Directory -Force -Path (Split-Path -Parent $OutputZip) | Out-Null
    if (Test-Path -LiteralPath $OutputZip) {
        Remove-Item -LiteralPath $OutputZip -Force
    }
    Compress-Archive -Path (Join-Path $PackageDir "*") -DestinationPath $OutputZip -CompressionLevel Optimal

    $size = (Get-Item -LiteralPath $OutputZip).Length
    $sizeMB = [math]::Round($size / 1MB, 2)
    Write-Host "Differential update: $OutputZip"
    Write-Host "Changed files: $($changedFiles.Count); removed files: $($deletedFiles.Count)"
    Write-Host "Update archive size: $sizeMB MB"
    if ($size -ge 70MB) {
        throw "The update archive is too large ($sizeMB MB); refusing to publish a near-full package."
    }
}
finally {
    if (Test-Path -LiteralPath $BaselineInstallDir) {
        Remove-Item -LiteralPath $BaselineInstallDir -Recurse -Force
    }
    if (Test-Path -LiteralPath $PackageDir) {
        Remove-Item -LiteralPath $PackageDir -Recurse -Force
    }
}
