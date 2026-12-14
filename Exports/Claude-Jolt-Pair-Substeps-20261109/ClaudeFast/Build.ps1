# Builds the faster pair-substep lab from ../Candidate/JoltSource plus JoltOverlay (the files this version changes).
# Usage: ./ClaudeFast/Build.ps1 -BuildDirectory C:/path/to/new-empty-build-dir
param([string]$BuildDirectory = '', [string]$CMake = '')
$ErrorActionPreference = 'Stop'
if (-not $BuildDirectory) { $BuildDirectory = Join-Path $PSScriptRoot 'Build' }
if (-not $CMake) {
    $found = Get-Command cmake -ErrorAction SilentlyContinue
    if ($found) { $CMake = $found.Source }
    else {
        $vswhere = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio/Installer/vswhere.exe'
        $CMake = @(& $vswhere -latest -products '*' -find 'Common7/IDE/CommonExtensions/Microsoft/CMake/CMake/bin/cmake.exe')[0]
    }
}
$candidateSource = Join-Path $PSScriptRoot '../Candidate/JoltSource'
$overlay = Join-Path $PSScriptRoot 'JoltOverlay'
$source = Join-Path $BuildDirectory 'JoltSource'
if (Test-Path $source) { throw "$source already exists: pass a new -BuildDirectory (this script never deletes anything)." }
New-Item -ItemType Directory -Force -Path $BuildDirectory | Out-Null
Copy-Item -Recurse -Path $candidateSource -Destination $source
$overlayRoot = (Resolve-Path $overlay).Path
Get-ChildItem -Path $overlayRoot -Recurse -File | ForEach-Object {
    $relative = $_.FullName.Substring($overlayRoot.Length).TrimStart('\', '/')
    $target = Join-Path $source $relative
    New-Item -ItemType Directory -Force -Path (Split-Path $target) | Out-Null
    Copy-Item -Force -Path $_.FullName -Destination $target
}
$cmakeBuild = Join-Path $BuildDirectory 'cmake'
& $CMake -S (Join-Path $PSScriptRoot 'Code') -B $cmakeBuild -G 'Visual Studio 17 2022' -A x64 ('-DJOLT_SOURCE:PATH=' + $source)
if ($LASTEXITCODE -ne 0) { throw 'CMake configuration failed.' }
& $CMake --build $cmakeBuild --config Release --target PairSubstepLab --parallel 4
if ($LASTEXITCODE -ne 0) { throw 'Build failed.' }
Write-Host ('Built: ' + (Join-Path $cmakeBuild 'Release/PairSubstepLab.exe'))
