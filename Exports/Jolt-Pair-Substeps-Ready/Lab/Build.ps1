# Native lab for the pair substep patch. Assembles a patched Jolt tree in the build folder
# (the project's Jolt source + ../Patch/JoltFiles), then builds PairSubstepLab.exe. Never deletes anything.
#   ./Lab/Build.ps1 -BuildDirectory C:/somewhere/new-empty-dir [-JoltSource <full project Jolt tree>] [-Strict] [-Stock]
# -JoltSource  default: ../../Claude-Jolt-Pair-Substeps-20261109/BaselineSource (the project's pre-patch Jolt source;
#              Intermediate/JoltMigration/Upstream is the same tree if it still only has NumericalSafety.patch)
# -Strict      build Jolt with all warnings as errors (/Wall /WX), as the game DLL is built
# -Stock       instead build the unpatched control against the installed project DLL (Intermediate/JoltMigration/Install/Development)
param([string]$BuildDirectory = '', [string]$JoltSource = '', [switch]$Strict, [switch]$Stock, [string]$CMake = '')
$ErrorActionPreference = 'Stop'
if (-not $BuildDirectory) { throw 'Pass -BuildDirectory (a new, empty folder).' }
if (-not $CMake) {
    $found = Get-Command cmake -ErrorAction SilentlyContinue
    if ($found) { $CMake = $found.Source }
    else {
        $vswhere = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio/Installer/vswhere.exe'
        $CMake = @(& $vswhere -latest -products '*' -find 'Common7/IDE/CommonExtensions/Microsoft/CMake/CMake/bin/cmake.exe')[0]
    }
}
$code = Join-Path $PSScriptRoot 'Code'
$cmakeBuild = Join-Path $BuildDirectory 'cmake'
if (Test-Path $cmakeBuild) { throw "$cmakeBuild already exists: pass a new -BuildDirectory." }
New-Item -ItemType Directory -Force -Path $BuildDirectory | Out-Null
if ($Stock) {
    & $CMake -S $code -B $cmakeBuild -G 'Visual Studio 17 2022' -A x64 '-DPAIRLAB_STOCK=ON'
} else {
    if (-not $JoltSource) { $JoltSource = Join-Path $PSScriptRoot '../../Claude-Jolt-Pair-Substeps-20261109/BaselineSource' }
    if (-not (Test-Path (Join-Path $JoltSource 'Build/CMakeLists.txt'))) { throw "Not a full Jolt source tree: $JoltSource" }
    $source = Join-Path $BuildDirectory 'JoltSource'
    Copy-Item -Recurse -Path $JoltSource -Destination $source
    $patched = (Resolve-Path (Join-Path $PSScriptRoot '../Patch/JoltFiles')).Path
    # check that the files being replaced are the expected originals (CR-insensitive SHA256)
    $expected = (Get-Content -Raw (Join-Path $PSScriptRoot '../Patch/baseline-sha256.json') | ConvertFrom-Json).files
    foreach ($p in $expected.PSObject.Properties) {
        if ($null -eq $p.Value) { continue }
        $target = Join-Path $source $p.Name
        $bytes = [IO.File]::ReadAllBytes($target) | Where-Object { $_ -ne 13 }
        $hash = [BitConverter]::ToString([Security.Cryptography.SHA256]::Create().ComputeHash([byte[]]$bytes)).Replace('-', '').ToLower()
        if ($hash -ne $p.Value) { throw "$($p.Name) differs from the expected original: the source moved on, apply ../Patch/pair-substeps.patch by hand instead." }
    }
    Get-ChildItem -Path $patched -Recurse -File | ForEach-Object {
        $target = Join-Path $source $_.FullName.Substring($patched.Length).TrimStart('\', '/')
        New-Item -ItemType Directory -Force -Path (Split-Path $target) | Out-Null
        Copy-Item -Force -Path $_.FullName -Destination $target
    }
    $strictArg = if ($Strict) { '-DPAIRLAB_STRICT=ON' } else { '-DPAIRLAB_STRICT=OFF' }
    & $CMake -S $code -B $cmakeBuild -G 'Visual Studio 17 2022' -A x64 ('-DJOLT_SOURCE:PATH=' + $source) $strictArg
}
if ($LASTEXITCODE -ne 0) { throw 'CMake configuration failed.' }
& $CMake --build $cmakeBuild --config Release --target PairSubstepLab --parallel 4
if ($LASTEXITCODE -ne 0) { throw 'Build failed.' }
Write-Host ('Built: ' + (Join-Path $cmakeBuild 'Release/PairSubstepLab.exe'))
