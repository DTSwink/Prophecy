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
$sourceArg = '-DJOLT_SOURCE:PATH=' + (Join-Path $PSScriptRoot 'JoltSource')
& $CMake -S (Join-Path $PSScriptRoot 'Code') -B $BuildDirectory -G 'Visual Studio 17 2022' -A x64 $sourceArg
if ($LASTEXITCODE -ne 0) { throw 'CMake configuration failed.' }
& $CMake --build $BuildDirectory --config Release --target PairSubstepLab --parallel 4
if ($LASTEXITCODE -ne 0) { throw 'Prototype build failed.' }
