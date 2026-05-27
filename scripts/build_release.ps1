param(
    [string]$OutputZip = "MaterialOCR-windows.zip"
)

$ErrorActionPreference = "Stop"

$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$DistRoot = Join-Path $RepoRoot "dist_release"
$AppDir = Join-Path $DistRoot "MaterialOCR"
$ZipPath = Join-Path $RepoRoot $OutputZip

function Assert-InRepo {
    param([string]$Path)
    $resolved = [System.IO.Path]::GetFullPath($Path)
    if (-not $resolved.StartsWith($RepoRoot, [System.StringComparison]::OrdinalIgnoreCase)) {
        throw "Refusing to touch path outside repo: $resolved"
    }
}

Assert-InRepo $DistRoot
Assert-InRepo $ZipPath

if (Test-Path $DistRoot) {
    Remove-Item -LiteralPath $DistRoot -Recurse -Force
}

Push-Location $RepoRoot
try {
    pyinstaller MaterialOCR.spec --noconfirm --distpath $DistRoot
}
finally {
    Pop-Location
}

$releaseOnlyPaths = @(
    (Join-Path $AppDir "db.sqlite3"),
    (Join-Path $AppDir ".env"),
    (Join-Path $AppDir "logs"),
    (Join-Path $AppDir "_internal\pif_raw_materials_final.xlsx"),
    (Join-Path $AppDir "_internal\db_template.sqlite3")
)

foreach ($path in $releaseOnlyPaths) {
    Assert-InRepo $path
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
