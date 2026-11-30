param(
    [string]$InstallDir = (Join-Path $env:LOCALAPPDATA "Programs\Dotpart Label Studio")
)

$ErrorActionPreference = "Stop"
$PackageRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$ManifestPath = Join-Path $PackageRoot "manifest.json"
if (-not (Test-Path -LiteralPath $ManifestPath -PathType Leaf)) {
    throw "manifest.json was not found. Extract the complete update ZIP before running this script."
}

$manifest = Get-Content -LiteralPath $ManifestPath -Raw | ConvertFrom-Json
if ($manifest.formatVersion -ne 1 -or $manifest.appName -ne "Dotpart Label Studio") {
    throw "This update package format or application name is not supported."
}

$InstallDir = [IO.Path]::GetFullPath($InstallDir)
$executable = Join-Path $InstallDir "DotpartLabelStudio.exe"
if (-not (Test-Path -LiteralPath $executable -PathType Leaf)) {
    throw "Dotpart Label Studio was not found in: $InstallDir"
}

$running = Get-Process -Name "DotpartLabelStudio" -ErrorAction SilentlyContinue
if ($running) {
    throw "Close Dotpart Label Studio completely, then run the updater again."
}

function Resolve-SafePath([string]$Root, [string]$RelativePath) {
    if ([string]::IsNullOrWhiteSpace($RelativePath) -or [IO.Path]::IsPathRooted($RelativePath)) {
        throw "The update manifest contains an invalid relative path."
    }
    $normalized = $RelativePath.Replace('/', '\')
    if ($normalized -match '(^|\\)\.\.(\\|$)') {
        throw "The update manifest contains a path traversal entry."
    }
    $rootPath = [IO.Path]::GetFullPath($Root).TrimEnd([char[]]@('\', '/')) + '\'
    $candidate = [IO.Path]::GetFullPath((Join-Path $Root $normalized))
    if (-not $candidate.StartsWith($rootPath, [StringComparison]::OrdinalIgnoreCase)) {
        throw "The update manifest contains a path outside the installation directory."
    }
    return $candidate
}

$actualBaseHash = (Get-FileHash -LiteralPath $executable -Algorithm SHA256).Hash.ToLowerInvariant()
if ($actualBaseHash -ne $manifest.baseExecutableSha256) {
    throw "This update is for version $($manifest.fromVersion), but the installed files do not match its verified base. Use the full installer for this installation."
}

$entries = @($manifest.files)
$deletions = @($manifest.delete)
$validatedFiles = @()
foreach ($entry in $entries) {
    $source = Resolve-SafePath $PackageRoot ("files\" + [string]$entry.path)
    $target = Resolve-SafePath $InstallDir ([string]$entry.path)
    if (-not (Test-Path -LiteralPath $source -PathType Leaf)) {
        throw "An update file is missing: $($entry.path)"
    }
    $sourceHash = (Get-FileHash -LiteralPath $source -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($sourceHash -ne [string]$entry.sha256) {
        throw "An update file failed its SHA-256 check: $($entry.path)"
    }
    $validatedFiles += [pscustomobject]@{
        RelativePath = [string]$entry.path
        Source = $source
        Target = $target
    }
}
$validatedDeletes = @()
foreach ($relative in $deletions) {
    $validatedDeletes += [pscustomobject]@{
        RelativePath = [string]$relative
        Target = (Resolve-SafePath $InstallDir ([string]$relative))
    }
}

$dataRoot = Join-Path $env:LOCALAPPDATA "Dotpart\Label Studio"
$backupRoot = Join-Path $dataRoot ("backups\update-" + (Get-Date -Format "yyyyMMdd-HHmmss"))
New-Item -ItemType Directory -Force -Path $backupRoot | Out-Null
$backedUp = @()
$created = @()

try {
    foreach ($item in $validatedFiles) {
        if (Test-Path -LiteralPath $item.Target -PathType Leaf) {
            $backup = Resolve-SafePath $backupRoot $item.RelativePath
            New-Item -ItemType Directory -Force -Path (Split-Path -Parent $backup) | Out-Null
            Copy-Item -LiteralPath $item.Target -Destination $backup -Force
            $backedUp += $item.RelativePath
        } else {
            $created += $item.RelativePath
        }
    }
    foreach ($item in $validatedDeletes) {
        if (Test-Path -LiteralPath $item.Target -PathType Leaf) {
            $backup = Resolve-SafePath $backupRoot $item.RelativePath
            New-Item -ItemType Directory -Force -Path (Split-Path -Parent $backup) | Out-Null
            Copy-Item -LiteralPath $item.Target -Destination $backup -Force
            $backedUp += $item.RelativePath
        }
    }

    foreach ($item in $validatedFiles) {
        New-Item -ItemType Directory -Force -Path (Split-Path -Parent $item.Target) | Out-Null
        $temporary = $item.Target + ".dotpart-update"
        Copy-Item -LiteralPath $item.Source -Destination $temporary -Force
        Move-Item -LiteralPath $temporary -Destination $item.Target -Force
    }
    foreach ($item in $validatedDeletes) {
        if (Test-Path -LiteralPath $item.Target -PathType Leaf) {
            Remove-Item -LiteralPath $item.Target -Force
        }
    }

    $updatedHash = (Get-FileHash -LiteralPath $executable -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($updatedHash -ne $manifest.targetExecutableSha256) {
        throw "The updated executable did not pass its final SHA-256 check."
    }
}
catch {
    foreach ($relative in $created) {
        $target = Resolve-SafePath $InstallDir $relative
        if (Test-Path -LiteralPath $target -PathType Leaf) {
            Remove-Item -LiteralPath $target -Force
        }
    }
    foreach ($relative in $backedUp) {
        $source = Resolve-SafePath $backupRoot $relative
        $target = Resolve-SafePath $InstallDir $relative
        if (Test-Path -LiteralPath $source -PathType Leaf) {
            New-Item -ItemType Directory -Force -Path (Split-Path -Parent $target) | Out-Null
            Copy-Item -LiteralPath $source -Destination $target -Force
        }
    }
    throw
}

Write-Host ""
Write-Host "Dotpart Label Studio updated successfully: $($manifest.fromVersion) -> $($manifest.toVersion)" -ForegroundColor Green
Write-Host "Your database, saved templates and user settings were not included in this update."
Write-Host "A backup of replaced application files was saved at:"
Write-Host $backupRoot
Write-Host "Start Dotpart Label Studio normally."
