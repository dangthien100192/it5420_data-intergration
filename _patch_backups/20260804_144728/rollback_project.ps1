[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string]$Target,
    [Parameter(Mandatory = $true)]
    [string]$Backup,
    [switch]$Force
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$TargetRoot = [System.IO.Path]::GetFullPath($Target)
$BackupRoot = [System.IO.Path]::GetFullPath($Backup)
$BackupFilesRoot = Join-Path $BackupRoot 'files'
$AppliedHashesPath = Join-Path $BackupRoot 'applied_hashes.txt'

if (-not (Test-Path -LiteralPath $BackupFilesRoot -PathType Container)) {
    throw "Invalid backup folder: $BackupRoot"
}

$appliedHashes = @{}
if (Test-Path -LiteralPath $AppliedHashesPath) {
    foreach ($line in Get-Content -LiteralPath $AppliedHashesPath) {
        if ($line.Length -ge 67) {
            $appliedHashes[$line.Substring(66)] = $line.Substring(0, 64).ToUpperInvariant()
        }
    }
}

function Can-Revert([string]$RelativePath, [string]$Destination) {
    if ($Force -or -not (Test-Path -LiteralPath $Destination -PathType Leaf)) { return $true }
    if (-not $appliedHashes.ContainsKey($RelativePath)) { return $false }
    $currentHash = (Get-FileHash -LiteralPath $Destination -Algorithm SHA256).Hash.ToUpperInvariant()
    return $currentHash -eq $appliedHashes[$RelativePath]
}

$restored = 0
$removed = 0
$skipped = 0

$updatedList = Join-Path $BackupRoot 'updated_files.txt'
if (Test-Path -LiteralPath $updatedList) {
    foreach ($relative in Get-Content -LiteralPath $updatedList) {
        if ([string]::IsNullOrWhiteSpace($relative)) { continue }
        $native = $relative.Replace('/', [System.IO.Path]::DirectorySeparatorChar)
        $destination = Join-Path $TargetRoot $native
        if (-not (Can-Revert $relative $destination)) {
            Write-Warning "Skipped modified file: $relative"
            $skipped++
            continue
        }
        $source = Join-Path $BackupFilesRoot $native
        New-Item -ItemType Directory -Force -Path (Split-Path -Parent $destination) | Out-Null
        Copy-Item -LiteralPath $source -Destination $destination -Force
        $restored++
    }
}

$createdList = Join-Path $BackupRoot 'created_files.txt'
if (Test-Path -LiteralPath $createdList) {
    foreach ($relative in Get-Content -LiteralPath $createdList) {
        if ([string]::IsNullOrWhiteSpace($relative)) { continue }
        $native = $relative.Replace('/', [System.IO.Path]::DirectorySeparatorChar)
        $destination = Join-Path $TargetRoot $native
        if (-not (Test-Path -LiteralPath $destination -PathType Leaf)) { continue }
        if (-not (Can-Revert $relative $destination)) {
            Write-Warning "Skipped modified new file: $relative"
            $skipped++
            continue
        }
        Remove-Item -LiteralPath $destination -Force
        $removed++
    }
}

Write-Host "Rollback completed. Restored=$restored; removed=$removed; skipped=$skipped" -ForegroundColor Green
if ($skipped -gt 0) {
    Write-Host 'Use -Force only after reviewing files that changed after the update.' -ForegroundColor Yellow
}
