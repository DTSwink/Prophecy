# Unreal MetaHuman audio solve of the listeners' inner-voice tracks (6 solves). Gentle: Idle priority, 2 shader workers.
$ErrorActionPreference = 'Continue'
$p = 'C:\Users\singerie\Documents\Unreal Projects\Prophecy\Saved\SpeechMHA'
if (Get-CimInstance Win32_Process -Filter "Name='UnrealEditor-Cmd.exe'" | Where-Object { $_.CommandLine -match 'SpeechMHA' }) { "a SpeechMHA commandlet is already running, abort"; exit 1 }
$os = Get-CimInstance Win32_OperatingSystem; "RAM free {0:N1} GB" -f ($os.FreePhysicalMemory/1MB)
if ($os.FreePhysicalMemory/1MB -lt 3) { "not enough free RAM"; exit 1 }
$ue = 'C:\Program Files\Epic Games\UE_5.7\Engine\Binaries\Win64\UnrealEditor-Cmd.exe'
$args_ = @("`"$p\SpeechMHA.uproject`"", '-run=pythonscript', "-script=`"$p\listen\mha_listen.py`"", '-AllowCommandletRendering', '-unattended', '-nosplash', '-nopause',
  '-ini:Engine:[DevOptions.Shaders]:NumUnusedShaderCompilingThreads=10', '-ini:Engine:[DevOptions.Shaders]:WorkerProcessPriority=-2',
  "-abslog=`"$p\Saved\Logs\listen.log`"")
$t0 = Get-Date
$proc = Start-Process -FilePath $ue -ArgumentList $args_ -WindowStyle Hidden -PassThru
Start-Sleep -Seconds 2; try { $proc.PriorityClass = 'Idle' } catch { "priority: $_" }
while (-not $proc.HasExited) { Start-Sleep -Seconds 10; if (((Get-Date) - $t0).TotalMinutes -gt 100) { "timeout 100 min, stopping"; Stop-Process -Id $proc.Id -Force; break } }
"exit $($proc.ExitCode), elapsed min: " + [math]::Round(((Get-Date) - $t0).TotalMinutes, 1)
Select-String -Path "$p\Saved\Logs\listen.log" -Pattern 'SPEECHMHA|Finished Pipeline|Error:|Traceback' | Select-Object -Last 40 | ForEach-Object { $_.Line.Substring(0, [Math]::Min(220, $_.Line.Length)) }
# leave nothing behind: only processes started for this scratch project
Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match 'SpeechMHA' -and $_.Name -match 'Unreal|ShaderCompile' } | ForEach-Object { "stopping leftover $($_.Name) $($_.ProcessId)"; Stop-Process -Id $_.ProcessId -Force }
"ShaderCompileWorkers: " + (Get-Process ShaderCompileWorker -ErrorAction SilentlyContinue | Measure-Object).Count
Get-ChildItem "$p\listen\out" | ForEach-Object { "$($_.Name) $($_.Length)" }
exit 0
