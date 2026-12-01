param(
    [Parameter(Mandatory = $true)][string]$Version,
    [Parameter(Mandatory = $true)][string]$InstallerPath,
    [string]$OutputRoot = "release\DotpartLabelStudio-UpdateFeed",
    [string]$BaseUrl = "https://dotpart.ir/wp-content/uploads/dotpart-label-studio",
    [string]$ReleaseNotes = "بهبودهای شناسایی دستگاه، پایداری برنامه و رفع اشکالات."
)

$ErrorActionPreference = "Stop"
if ($Version -notmatch '^\d+(\.\d+){1,3}$') {
    throw "Invalid release version: $Version"
}
if ($BaseUrl -notmatch '^https://dotpart\.ir(/|$)') {
    throw "The update feed must be hosted on the official HTTPS dotpart.ir domain."
}
$InstallerPath = (Resolve-Path -LiteralPath $InstallerPath).Path
$OutputRoot = [IO.Path]::GetFullPath((Join-Path (Get-Location).Path $OutputRoot))
$VersionDir = Join-Path $OutputRoot $Version
New-Item -ItemType Directory -Force -Path $VersionDir | Out-Null

$filename = "DotpartLabelStudio-Setup-$Version-x64.exe"
$installerCopy = Join-Path $VersionDir $filename
Copy-Item -LiteralPath $InstallerPath -Destination $installerCopy -Force

$hash = (Get-FileHash -LiteralPath $installerCopy -Algorithm SHA256).Hash.ToLowerInvariant()
$size = (Get-Item -LiteralPath $installerCopy).Length
$base = $BaseUrl.TrimEnd('/')
$url = "$base/$Version/$filename"

$manifest = [ordered]@{
    schema_version = 1
    app_id = "{B1E4A5CD-7D9D-4DF1-83FD-3C2E8B4F779A}"
    app_name = "Dotpart Label Studio"
    channel = "stable"
    version = $Version
    published_at = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ")
    release_notes = $ReleaseNotes
    installer = [ordered]@{
        filename = $filename
        url = $url
        sha256 = $hash
        size_bytes = $size
    }
}
$manifestPath = Join-Path $OutputRoot "stable.json"
$utf8 = New-Object System.Text.UTF8Encoding($false)
[IO.File]::WriteAllText(
    $manifestPath,
    ($manifest | ConvertTo-Json -Depth 6),
    $utf8
)

Write-Host "In-app update feed created: $manifestPath"
Write-Host "Installer copied to: $installerCopy"
Write-Host "Manifest URL: $base/stable.json"
Write-Host "Installer SHA-256: $hash"
Write-Host "Publish the contents of '$OutputRoot' to the matching dotpart.ir uploads directory."
