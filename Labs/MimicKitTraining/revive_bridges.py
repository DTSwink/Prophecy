"""Desktop launcher for local slow-loco observers; never controls cloud training."""
import os
for name in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
    os.environ[name] = '1'

import argparse
import json
import subprocess
import sys
import time
import urllib.request
import webbrowser
from pathlib import Path
from local_process import ServiceLock

ROOT = Path(__file__).resolve().parents[2]
STATE = ROOT / 'Saved/MimicKitSlowLoco'
PYTHON = ROOT / 'Saved/Robotics/env/Scripts/python.exe'
REPLAYER = Path.home() / 'Documents/Cursor/stepper/training/rollout_debug_viewer/server.py'
HIDDEN = getattr(subprocess, 'CREATE_NO_WINDOW', 0)


def locked(path):
    try:
        with ServiceLock(path):
            return False
    except RuntimeError:
        return True


def http_json(url):
    try:
        with urllib.request.urlopen(url, timeout=2) as response:
            return json.load(response)
    except (OSError, ValueError):
        return None


def running_scripts():
    command = "Get-CimInstance Win32_Process | Where-Object { $_.Name -match '^python(w)?\\.exe$' } | Select-Object -ExpandProperty CommandLine | ConvertTo-Json -Compress"
    result = subprocess.run(['powershell.exe', '-NoProfile', '-Command', command],
                            capture_output=True, text=True, timeout=20, check=True,
                            creationflags=HIDDEN)
    commands = json.loads(result.stdout or '[]')
    return '\n'.join([commands] if isinstance(commands, str) else commands).replace('\\', '/').lower()


def start(script, label):
    assert script.is_file(), f'Missing {script}'
    with (STATE / f'desktop-{label}.log').open('ab') as log:
        child = subprocess.Popen([str(PYTHON), '-u', str(script)], cwd=ROOT,
                                 stdin=subprocess.DEVNULL, stdout=log, stderr=log,
                                 creationflags=HIDDEN)
    print(f'Started {label}.', flush=True)
    return child.pid


def revive(open_pages):
    os.chdir(ROOT)
    active = json.loads((STATE / 'active_run.json').read_text())['run']
    print(f'Connecting local viewers for {active}', flush=True)
    report = dict(run=active, started={}, trainer_touched=False)
    # Existing observers reconnect automatically, retaining their transfer cursors.
    if not (locked(STATE / 'bridge.lock') and locked(STATE / 'dashboard.lock')):
        sys.path.insert(0, str(ROOT / 'Labs/RoboticMotionAE'))
        import deploy_slow_policy
        # This entry point only manages local bridge/dashboard processes, and
        # holds the shared observer-launch lock used by training deployments.
        deploy_slow_policy.observe()
        report['started']['observers'] = True
    else:
        print('Sync bridge and dashboard already running; keeping them.', flush=True)

    tb_api = 'http://127.0.0.1:8035/data/runs'
    replay_api = 'http://127.0.0.1:8021/api/experiments?limit=1'
    scripts = running_scripts()
    if http_json(tb_api) is None and not locked(ROOT / 'Saved/MimicKit/tensorboard-8035.lock'):
        if 'serve_tensorboard.py' not in scripts:
            report['started']['tensorboard'] = start(ROOT / 'Labs/MimicKitTraining/serve_tensorboard.py', 'tensorboard')
    if http_json(replay_api) is None and 'rollout_debug_viewer/server.py' not in scripts:
        report['started']['replayer'] = start(REPLAYER, 'replayer')

    deadline = time.monotonic() + 60
    while True:
        tb, replay = http_json(tb_api), http_json(replay_api)
        observers = locked(STATE / 'bridge.lock') and locked(STATE / 'dashboard.lock')
        if tb is not None and replay is not None and observers:
            break
        if time.monotonic() >= deadline:
            raise RuntimeError('Some local services did not become ready. Check Saved/MimicKitSlowLoco/desktop-*.log. No training was stopped or restarted.')
        time.sleep(2)
    report.update(checked_unix=time.time(), tensorboard_ready=True, replayer_ready=True, observers_running=True)
    (STATE / 'desktop-bridges-last.json').write_text(json.dumps(report, indent=2))
    print('TensorBoard and replayer are ready. Cloud training was not changed.', flush=True)
    print('If your Internet is offline, the bridge retries automatically; cached charts remain available.', flush=True)
    if open_pages:
        # All currently served runs remain visible, rather than pinning an old run.
        webbrowser.open('http://127.0.0.1:8035/?smoothing=0&runFilter=.*#timeseries')
        webbrowser.open('http://127.0.0.1:8021/')
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--no-open', action='store_true', help='Verify/start services without opening browser tabs')
    args = parser.parse_args()
    try:
        with ServiceLock(STATE / 'desktop-revive.lock'):
            revive(not args.no_open)
    except RuntimeError as error:
        if str(error).startswith('Service already running:') and 'desktop-revive.lock' in str(error):
            print('Bridge revival is already in progress.')
            return
        raise


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        STATE.mkdir(parents=True, exist_ok=True)
        (STATE / 'desktop-revive-error.log').write_text(f'{time.ctime()}: {type(error).__name__}: {error}\n')
        print(f'Could not finish: {error}', file=sys.stderr, flush=True)
        if sys.stdin.isatty():
            input('Press Enter to close. ')
        sys.exit(1)
