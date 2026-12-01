param(
    [string]$InstallDir
)

$ErrorActionPreference = "Stop"
$PackageRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$ManifestPath = Join-Path $PackageRoot "manifest.json"
if (-not (Test-Path -LiteralPath $ManifestPath -PathType Leaf)) {
    throw "manifest.json was not found. Extract the complete update ZIP before running this script."
}

$manifest = Get-Content -LiteralPath $ManifestPath -Raw | ConvertFrom-Json
$expectedAppId = "{B1E4A5CD-7D9D-4DF1-83FD-3C2E8B4F779A}"
if (
    $manifest.formatVersion -ne 2 -or
    $manifest.appName -ne "Dotpart Label Studio" -or
    $manifest.appId -ne $expectedAppId
) {
    throw "This update package is not a supported Dotpart Label Studio update."
}
if (
    [string]$manifest.fromVersion -notmatch '^\d+(\.\d+){1,3}$' -or
    [string]$manifest.toVersion -notmatch '^\d+(\.\d+){1,3}$' -or
    [string]$manifest.fromVersion -eq [string]$manifest.toVersion
) {
    throw "The update manifest contains invalid source or target version values."
}

$uninstallKeyName = "$($manifest.appId)_is1"
$registrySubkey = "Software\Microsoft\Windows\CurrentVersion\Uninstall\$uninstallKeyName"
$registryPaths = @(
    "HKCU:\$registrySubkey",
    "HKCU:\Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\$uninstallKeyName",
    "HKLM:\$registrySubkey",
    "HKLM:\Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\$uninstallKeyName"
)

$validDisplayNames = @(
    [string]$manifest.appName,
    "$($manifest.appName) $($manifest.fromVersion)",
    "$($manifest.appName) version $($manifest.fromVersion)"
)

$registration = $null
$registrationPath = $null
foreach ($registryPath in $registryPaths) {
    if (-not (Test-Path -LiteralPath $registryPath)) {
        continue
    }

    $candidate = Get-ItemProperty -LiteralPath $registryPath -ErrorAction SilentlyContinue
    $candidateDisplayName = ([string]$candidate.DisplayName).Trim()
    if ($validDisplayNames -contains $candidateDisplayName) {
        $registration = $candidate
        $registrationPath = $registryPath
        break
    }
}

if ($null -eq $registration) {
    throw "The Dotpart Label Studio Windows installation entry could not be located by its AppId. No files were changed."
}
$registeredDisplayVersion = [string]$registration.DisplayVersion
$hasRegisteredDisplayVersion = $null -ne $registration.PSObject.Properties["DisplayVersion"]

$registeredInstallDir = [string]$registration.InstallLocation
if ([string]::IsNullOrWhiteSpace($registeredInstallDir)) {
    $registeredInstallDir = [string]$registration.'Inno Setup: App Path'
}
if ([string]::IsNullOrWhiteSpace($registeredInstallDir)) {
    throw "Windows confirms the app version, but its registered installation path is missing. No files were changed."
}
$registeredInstallDir = [IO.Path]::GetFullPath($registeredInstallDir).TrimEnd([char[]]@('\', '/'))

if (-not [string]::IsNullOrWhiteSpace($InstallDir)) {
    $requestedInstallDir = [IO.Path]::GetFullPath($InstallDir).TrimEnd([char[]]@('\', '/'))
    if (-not [string]::Equals(
        $requestedInstallDir,
        $registeredInstallDir,
        [StringComparison]::OrdinalIgnoreCase
    )) {
        throw "The requested install path does not match the verified Windows installation entry. No files were changed."
    }
}

$InstallDir = $registeredInstallDir
$executable = Join-Path $InstallDir "DotpartLabelStudio.exe"
if (-not (Test-Path -LiteralPath $executable -PathType Leaf)) {
    throw "Dotpart Label Studio was not found in its registered installation directory: $InstallDir"
}

$expectedBaseHash = ([string]$manifest.baseExecutableSha256).ToLowerInvariant()
if ($expectedBaseHash -notmatch '^[0-9a-f]{64}$') {
    throw "The update manifest does not contain a valid baseline executable SHA-256."
}
$actualBaseHash = (Get-FileHash -LiteralPath $executable -Algorithm SHA256).Hash.ToLowerInvariant()
if ($registeredDisplayVersion -ne [string]$manifest.fromVersion) {
    if ($actualBaseHash -ne $expectedBaseHash) {
        throw (
            "Windows lists Dotpart Label Studio as version '$registeredDisplayVersion', " +
            "but this update requires '$($manifest.fromVersion)' and the installed executable " +
            "does not match that version's reference hash. No files were changed. " +
            "Install the matching full version before updating."
        )
    }
    Write-Warning (
        "Windows still records version '$registeredDisplayVersion', but the installed executable " +
        "matches the exact $($manifest.fromVersion) baseline. This is a stale Windows version " +
        "entry left by an earlier differential update. It will be corrected after this update."
    )
} elseif ($actualBaseHash -ne $expectedBaseHash) {
    Write-Warning (
        "The installed executable is from a different build than the updater's reference build. " +
        "The Dotpart AppId, Windows DisplayVersion and registered install directory were verified. " +
        "The update will continue after verifying every packaged file and the final executable."
    )
} else {
    Write-Host "Verified reference executable build."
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
        throw "The update manifest contains a path outside the allowed directory."
    }
    return $candidate
}

$entries = @($manifest.files)
$deletions = @($manifest.delete)
$mainExecutableEntry = $entries |
    Where-Object { [string]$_.path -eq "DotpartLabelStudio.exe" } |
    Select-Object -First 1
if (
    $null -eq $mainExecutableEntry -or
    [string]$mainExecutableEntry.sha256 -ne [string]$manifest.targetExecutableSha256
) {
    throw "The update manifest does not contain a valid target executable entry."
}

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
$registryVersionUpdated = $false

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
    if ($updatedHash -ne [string]$manifest.targetExecutableSha256) {
        throw "The updated executable did not pass its final SHA-256 check."
    }

    Set-ItemProperty -LiteralPath $registrationPath -Name "DisplayVersion" -Value ([string]$manifest.toVersion)
    $registryVersionUpdated = $true
    $updatedRegistration = Get-ItemProperty -LiteralPath $registrationPath
    if ([string]$updatedRegistration.DisplayVersion -ne [string]$manifest.toVersion) {
        throw "Windows did not retain the updated application version in its uninstall registration."
    }
}
catch {
    if ($registryVersionUpdated) {
        try {
            if ($hasRegisteredDisplayVersion) {
                Set-ItemProperty -LiteralPath $registrationPath -Name "DisplayVersion" -Value $registeredDisplayVersion
            } else {
                Remove-ItemProperty -LiteralPath $registrationPath -Name "DisplayVersion" -ErrorAction SilentlyContinue
            }
        } catch {
            Write-Warning "The previous Windows DisplayVersion could not be restored automatically: $_"
        }
    }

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
Write-Host "Verified through Windows AppId and installation path."
Write-Host "Windows Apps & Features version was updated to $($manifest.toVersion)."
Write-Host "Your database, saved templates and user settings were not included in this update."
Write-Host "A backup of replaced application files was saved at:"
Write-Host $backupRoot
Write-Host "Start Dotpart Label Studio normally."
