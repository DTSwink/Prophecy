# Two-head dialogue render, variant A5 (inner-voice listener). Eevee GPU 1280x720, below-normal priority.
$ErrorActionPreference = 'Continue'
$b = 'C:\Program Files\Blender Foundation\Blender 5.1\blender.exe'
$r = 'C:\Users\singerie\Documents\Unreal Projects\Prophecy\Saved\SpeechMHA\blender'
$fbx = 'C:\Users\singerie\Documents\Unreal Projects\Prophecy\Saved\BossUEFNCompatible\20260908_Stitched\SKM_Boss_UEFN_Fitted.fbx'
$os = Get-CimInstance Win32_OperatingSystem; $free = $os.FreePhysicalMemory/1MB
"RAM free {0:N1} GB" -f $free
if ($free -lt 2.5) { "not enough free RAM, not starting"; exit 1 }
Get-CimInstance Win32_Process -Filter "Name='blender.exe'" | Where-Object { $_.CommandLine -match 'render_(face|dialog).py' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }
New-Item -ItemType Directory -Force "$r\out" | Out-Null
Remove-Item "$r\out\dialog_A5*" -ErrorAction SilentlyContinue
$env:FACE_ENGINE = 'EEVEE'; $env:FACE_SPP = '24'; $env:FACE_NPZ = 'dialog_A5.npz'
$t0 = Get-Date
$proc = Start-Process -FilePath $b -ArgumentList @('-b', '--factory-startup', '-P', "`"$r\render_dialog.py`"", '--', "`"$r`"", "`"$fbx`"", "`"$r\out\dialog_A5_`"", '1280', '720') `
  -WindowStyle Hidden -PassThru -RedirectStandardOutput "$r\dialog_A5_stdout.log" -RedirectStandardError "$r\dialog_A5_stderr.log"
Start-Sleep -Seconds 1; try { $proc.PriorityClass = 'BelowNormal' } catch { "priority: $_" }
$proc.WaitForExit()
"exit $($proc.ExitCode), elapsed min: " + [math]::Round(((Get-Date) - $t0).TotalMinutes, 1)
Select-String -Path "$r\dialog_A5_stdout.log" -Pattern '^engine|^DONE|Error|Traceback' | ForEach-Object { $_.Line }
Get-Content "$r\dialog_A5_stderr.log" -Tail 4
"leftover blender: " + (Get-Process blender -ErrorAction SilentlyContinue | Measure-Object).Count
Get-ChildItem "$r\out" -Filter 'dialog*' | ForEach-Object { "$($_.Name) $($_.Length)" }
exit 0
