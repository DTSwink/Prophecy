# lab/robotics: rebuild vendor/jolt.mjs, the lab's Jolt = the game's (Prophecy's patched Jolt 5.6.0), in WebAssembly.
#   powershell -File tools/jolt/build_jolt.ps1 [-Source <patched Jolt root>] [-Bindings <JoltPhysics.js checkout>]
# Needs: the Emscripten SDK (C:\Users\singerie\source\emsdk, emsdk install/activate latest), Visual Studio's CMake and
# Ninja, Git's usr\bin (cat, sed) and a JoltPhysics.js checkout at tag 1.1.0 (its bindings were made for Jolt v5.6.0)
# with this folder's JoltPhysics.js-CMakeLists.txt as its CMakeLists.txt. The source is copied to a path without spaces.
param(
  [string]$Source = "C:\Users\singerie\Documents\Unreal Projects\Prophecy\Intermediate\JoltMigration\Upstream",
  [string]$Bindings = "C:\Users\singerie\source\JoltPhysics.js",
  [string]$Emsdk = "C:\Users\singerie\source\emsdk",
  [string]$Work = "C:\Users\singerie\source"
)
$ErrorActionPreference = 'Stop'
$jolt = Join-Path $Work 'jolt-prophecy'; $build = Join-Path $Work 'jolt-build'
robocopy (Join-Path $Source 'Jolt') (Join-Path $jolt 'Jolt') /MIR /NFL /NDL /NJH /NJS /NP | Out-Null
robocopy (Join-Path $Source 'Build') (Join-Path $jolt 'Build') /MIR /NFL /NDL /NJH /NJS /NP | Out-Null
Copy-Item (Join-Path $PSScriptRoot 'JoltPhysics.js-CMakeLists.txt') (Join-Path $Bindings 'CMakeLists.txt') -Force
$env:Path = "C:\Program Files\Git\usr\bin;" + $env:Path
Push-Location $Emsdk; . .\emsdk_env.ps1 *> $null; Pop-Location
$vs = "C:\Program Files\Microsoft Visual Studio\2022\Community\Common7\IDE\CommonExtensions\Microsoft\CMake"
$py = (Get-ChildItem (Join-Path $Emsdk 'python') -Recurse -Filter python.exe | Select-Object -First 1).FullName
& "$vs\CMake\bin\cmake.exe" -S $Bindings -B $build -G Ninja "-DCMAKE_MAKE_PROGRAM=$vs\Ninja\ninja.exe" -DCMAKE_BUILD_TYPE=Distribution `
  -DDOUBLE_PRECISION=ON -DCROSS_PLATFORM_DETERMINISTIC=ON -DBUILD_WASM_COMPAT_ONLY=ON `
  "-DFETCHCONTENT_SOURCE_DIR_JOLTPHYSICS=$($jolt -replace '\\','/')" "-DPython3_EXECUTABLE=$py"
& "$vs\CMake\bin\cmake.exe" --build $build -j 6
if ($LASTEXITCODE) { throw 'build failed' }
Copy-Item (Join-Path $Bindings 'dist\jolt-physics.wasm-compat.js') (Join-Path $PSScriptRoot '..\..\vendor\jolt.mjs') -Force
Write-Host 'vendor/jolt.mjs rebuilt; update vendor/provenance.json (module_sha256)'
