param(
    [string]$OutputZip = "MaterialOCR-windows.zip",
    [string]$DistRoot = "dist_release"
)

$ErrorActionPreference = "Stop"

$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$ZipPath = Join-Path $RepoRoot $OutputZip

if (-not [System.IO.Path]::IsPathRooted($DistRoot)) {
    $DistRoot = Join-Path $RepoRoot $DistRoot
}

function Assert-SafePath {
    param([string]$Path)
    $resolved = [System.IO.Path]::GetFullPath($Path)
    $tmpRoot = [System.IO.Path]::GetFullPath("C:\tmp")
    $insideRepo = $resolved.StartsWith($RepoRoot, [System.StringComparison]::OrdinalIgnoreCase)
    $insideTmp = $resolved.StartsWith($tmpRoot, [System.StringComparison]::OrdinalIgnoreCase)
    if (-not ($insideRepo -or $insideTmp)) {
        throw "Refusing to touch path outside safe roots: $resolved"
    }
}

function Reset-DistRoot {
    param([string]$Path)
    Assert-SafePath $Path
    if (Test-Path $Path) {
        Remove-Item -LiteralPath $Path -Recurse -Force
    }
}

Assert-SafePath $DistRoot
Assert-SafePath $ZipPath

try {
    Reset-DistRoot $DistRoot
}
catch {
    $timestamp = Get-Date -Format "yyyyMMdd_HHmmss"
    $DistRoot = "C:\tmp\MaterialOCR-dist-release_$timestamp"
    Reset-DistRoot $DistRoot
}

Push-Location $RepoRoot
try {
    pyinstaller MaterialOCR.spec --noconfirm --distpath $DistRoot
}
finally {
    Pop-Location
}

$AppDir = Join-Path $DistRoot "MaterialOCR"

$releaseOnlyPaths = @(
    (Join-Path $AppDir "db.sqlite3"),
    (Join-Path $AppDir ".env"),
    (Join-Path $AppDir "logs"),
    (Join-Path $AppDir "_internal\pif_raw_materials_final.xlsx"),
    (Join-Path $AppDir "_internal\db_template.sqlite3")
)

foreach ($path in $releaseOnlyPaths) {
    Assert-SafePath $path
    if (Test-Path $path) {
        Remove-Item -LiteralPath $path -Recurse -Force
    }
}

$forbidden = Get-ChildItem -LiteralPath $AppDir -Recurse -Force -File |
    Where-Object {
        $_.Name -in @(".env", "db.sqlite3", "db_template.sqlite3", "pif_raw_materials_final.xlsx") -or
        $_.Extension -in @(".xlsx", ".log")
    }

if ($forbidden) {
    $list = ($forbidden | Select-Object -ExpandProperty FullName) -join [Environment]::NewLine
    throw "Release contains forbidden local/test artifacts:$([Environment]::NewLine)$list"
}

if (Test-Path $ZipPath) {
    Remove-Item -LiteralPath $ZipPath -Force
}

Compress-Archive -Path (Join-Path $AppDir "*") -DestinationPath $ZipPath -Force
Write-Host "Release package created: $ZipPath"
Write-Host "Release staging folder: $AppDir"
