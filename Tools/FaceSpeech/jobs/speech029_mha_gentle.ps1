# Laptop froze under load: stop our MetaHuman commandlet (its shader compiling was heavy), then finish the remaining lines GENTLY:
# Idle CPU priority, shader workers at lowest priority and most cores left free. Only touches processes whose command line has SpeechMHA.
$ErrorActionPreference = 'Continue'
$p = 'C:\Users\singerie\Documents\Unreal Projects\Prophecy\Saved\SpeechMHA'
$mine = Get-CimInstance Win32_Process -Filter "Name='UnrealEditor-Cmd.exe'" | Where-Object { $_.CommandLine -match 'SpeechMHA' }
foreach ($m in $mine) {
  Get-CimInstance Win32_Process -Filter "ParentProcessId=$($m.ProcessId)" | ForEach-Object { "stopping child $($_.Name) $($_.ProcessId)"; Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
  "stopping $($m.ProcessId)"; Stop-Process -Id $m.ProcessId -Force
}
Start-Sleep -Seconds 10
$cores = [Environment]::ProcessorCount; $free = [Math]::Max(2, $cores - 2)
"cores=$cores, leaving $free unused by shader compiling"
$ue = 'C:\Program Files\Epic Games\UE_5.7\Engine\Binaries\Win64\UnrealEditor-Cmd.exe'
$args_ = @("`"$p\SpeechMHA.uproject`"", '-run=pythonscript', "-script=`"$p\mha_audio.py`"", '-AllowCommandletRendering', '-unattended', '-nosplash', '-nopause',
  "-ini:Engine:[DevOptions.Shaders]:NumUnusedShaderCompilingThreads=$free", '-ini:Engine:[DevOptions.Shaders]:WorkerProcessPriority=-2',
  "-abslog=`"$p\Saved\Logs\gentle.log`"")
$t0 = Get-Date
$proc = Start-Process -FilePath $ue -ArgumentList $args_ -WindowStyle Hidden -PassThru
Start-Sleep -Seconds 2; try { $proc.PriorityClass = 'Idle' } catch { "priority: $_" }
$proc.WaitForExit()
"exit $($proc.ExitCode), elapsed min: " + [math]::Round(((Get-Date) - $t0).TotalMinutes, 1)
Select-String -Path "$p\Saved\Logs\gentle.log" -Pattern 'SPEECHMHA|Finished Pipeline|Error:|Traceback' | Select-Object -Last 30 | ForEach-Object { $_.Line.Substring(0, [Math]::Min(200, $_.Line.Length)) }
Get-ChildItem "$p\out" | ForEach-Object { "$($_.Name) $($_.Length)" }
exit 0
