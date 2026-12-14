# MetaLab: starts the small local server (hidden) and opens the lab as an app window. Each lab folder (one per branch,
# Labs\<name>) gets its own port: this folder's running server is reused, else the first free port from 8896.
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
try {
    $health = $null; $port = $null
    for ($p = 8896; $p -lt 8916; $p++) {
        $h = $null
        try { $h = Invoke-RestMethod -Uri "http://127.0.0.1:$p/health" -TimeoutSec 1 } catch {}
        if ($h -and $h.app -eq 'minilab' -and $h.root -eq $root) { $health = $h; $port = $p; break }
        if (-not $h -and -not $port) {
            $busy = $null; try { $busy = Get-NetTCPConnection -LocalPort $p -State Listen -ErrorAction SilentlyContinue } catch {}
            if (-not $busy) { $port = $p }
        }
    }
    if (-not $port) { throw 'No free port between 8896 and 8915.' }
    $url = "http://127.0.0.1:$port/"
    if (-not $health) {
        $python = 'C:/Users/singerie/Documents/Cursor/stepper/.tools/python310/pythonw.exe'
        if (-not (Test-Path -LiteralPath $python)) { $python = (Get-Command pythonw.exe -ErrorAction SilentlyContinue).Source }
        if (-not $python) { throw 'Python was not found.' }
        Start-Process -FilePath $python -ArgumentList @(('"' + (Join-Path $root 'server.py') + '"'), '--port', $port) -WorkingDirectory $root -WindowStyle Hidden
        for ($i = 0; $i -lt 40; $i++) {
            Start-Sleep -Milliseconds 250
            try { $health = Invoke-RestMethod -Uri ($url + 'health') -TimeoutSec 1; break } catch {}
        }
        if (-not $health -or $health.app -ne 'minilab') { throw 'MiniLab could not start.' }
    }
    $candidates = @((Join-Path ${env:ProgramFiles(x86)} 'Microsoft/Edge/Application/msedge.exe'), (Join-Path $env:ProgramFiles 'Microsoft/Edge/Application/msedge.exe'), (Join-Path $env:ProgramFiles 'Google/Chrome/Application/chrome.exe'))
    $browser = $candidates | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
    if (-not $browser) { Start-Process $url; exit 0 }
    $profileDir = Join-Path $env:LOCALAPPDATA 'MiniLab/browser-profile'
    Start-Process -FilePath $browser -ArgumentList @(('--app=' + $url), ('--user-data-dir="' + $profileDir + '"'), '--no-first-run', '--no-default-browser-check', '--start-maximized')
} catch {
    Add-Type -AssemblyName System.Windows.Forms
    [System.Windows.Forms.MessageBox]::Show($_.Exception.Message, 'MiniLab') | Out-Null
    exit 1
}
