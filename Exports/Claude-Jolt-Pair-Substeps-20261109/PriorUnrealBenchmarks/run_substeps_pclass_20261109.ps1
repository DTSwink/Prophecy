$ErrorActionPreference = 'Stop'
$taskRoot = 'C:/Users/singerie/Documents/Unreal Projects/Prophecy'
Set-Location -LiteralPath $taskRoot
$trials = @(@(1,'PA'), @(2,'PB'), @(4,'PC'), @(4,'PD'), @(2,'PE'), @(1,'PF'))
foreach ($trial in $trials) {
    $steps = [int]$trial[0]
    $label = "substeps${steps}_contact100_$($trial[1])_20261109"
    $run = & Tools/NN/RunSterilePhysicsBenchmark.ps1 -Count 100 -Warmup 120 -Samples 360 -Repeats 1 -Methods NNJoltCrowd -FloorOnly -MovementOnly -ContactFloorLiftCm 20 -HitEvents -TimingOnly -PClassGameThread -DuringPhysics -NoLockIdleReads -JoltWorkerThreads 7 -OrtIntraOpThreads 1 -QueryTreePaddingCm 40 -ApplyNativeQueryPadding -CollisionSubsteps $steps -Label $label | ConvertFrom-Json
    Write-Output "START $label PID=$($run.ProcessId)"
    try { Wait-Process -Id $run.ProcessId -Timeout 240 -ErrorAction Stop }
    catch {
        if (Get-Process -Id $run.ProcessId -ErrorAction SilentlyContinue) {
            Stop-Process -Id $run.ProcessId
            throw "Owned benchmark timed out: $label"
        }
    }
    if (!(Test-Path -LiteralPath $run.Report)) { throw "Benchmark exited without report: $label" }
    $summary = & Saved/Robotics/env/Scripts/python.exe Tools/Jolt/CompareSubstepPerformance.py $run.Report --output "Saved/Benchmarks/$label.summary.json"
    if ($LASTEXITCODE -ne 0) { throw "Benchmark validation failed: $label" }
    $parsed = $summary | ConvertFrom-Json
    Write-Output ($parsed.trials[0] | ConvertTo-Json -Depth 5 -Compress)
}

