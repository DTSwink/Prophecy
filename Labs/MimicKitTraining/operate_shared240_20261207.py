"""Operations for 2026-12-07 Shared240 getup & loco on existing RTX 3090 pod."""
import hashlib
import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LABS = Path(__file__).resolve().parent
SHARED = ROOT / 'Saved/MimicKitShared240'
OWNER_OUT = SHARED / 'pod-20261207'
sys.path.insert(0, str(LABS))
import cloud
from backup import verified_readback
from install_pod_idle_guard import install as install_idle_guard, release_lease

POD_ID = 'rgzufna70912kj'
POD_HOST = '194.14.47.19'
POD_PORT = 19457
cloud.OUT = OWNER_OUT


def state(kind: str) -> Path:
    return SHARED / kind


def plan(kind: str) -> dict:
    return json.loads((state(kind) / 'plan.json').read_text(encoding='utf-8'))


def save(kind: str, name: str, val):
    (state(kind) / name).write_text(json.dumps(val, indent=2), encoding='utf-8')


def remote_py(code: str, timeout: int = 120, use_venv: bool = True) -> str:
    py = '/workspace/mimickit_trial/venv/bin/python' if use_venv else 'python3'
    con = cloud.state()['connection']
    cmd = cloud.rp.ssh_base(con) + [py, '-']
    res = subprocess.run(cmd, input=code.replace('\r\n', '\n'), timeout=timeout,
                         capture_output=True, encoding='utf-8', errors='replace')
    if res.returncode:
        raise RuntimeError(f'Remote exit {res.returncode}:\nSTDOUT:\n{res.stdout[-2000:]}\nSTDERR:\n{res.stderr[-2000:]}')
    return res.stdout


def install_guard(lease_seconds: int = 1200):
    """Install remote pod_idle_guard + billing_stop and local fallback guard without bash -lc."""
    con = cloud.state()['connection']
    directory = '/workspace/training-watchdog'
    remote_py(f"from pathlib import Path; Path({directory!r}).mkdir(parents=True, exist_ok=True)", use_venv=False)
    for name in ('pod_idle_guard.py', 'billing_stop.py'):
        cloud.rp.scp(con, LABS / name, directory + '/' + name, timeout=30)
    lease_doc = dict(created=time.time(), until=time.time() + min(1200, lease_seconds), pod=POD_ID)
    res = json.loads(remote_py(f"""
from pathlib import Path
import json, subprocess
r = Path({directory!r})
(r/'startup-lease.json').write_text({json.dumps(lease_doc)!r})
existing = []
for p in Path('/proc').iterdir():
    if not p.name.isdigit(): continue
    try: args = (p/'cmdline').read_bytes().split(b'\\0')
    except OSError: continue
    if str(r/'pod_idle_guard.py').encode() in args: existing.append(int(p.name))
if not existing:
    with (r/'guard.log').open('ab', buffering=0) as log:
        proc = subprocess.Popen(['python3', str(r/'pod_idle_guard.py'), '--private', '/workspace/mimickit_trial/private.json'],
                                stdout=log, stderr=log, stdin=subprocess.DEVNULL, start_new_session=True)
        existing.append(proc.pid)
print(json.dumps(dict(guard_pids=existing)))
""", use_venv=False))
    (OWNER_OUT / 'pod-idle-guard.json').write_text(json.dumps(dict(pod=POD_ID, lease=lease_doc, remote=res), indent=2))
    with (OWNER_OUT / 'pod-idle-guard-local.log').open('ab') as log:
        subprocess.Popen([sys.executable, str(LABS / 'local_pod_idle_guard.py'), '--state-dir', str(OWNER_OUT), '--pod', POD_ID],
                         stdout=log, stderr=log, stdin=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)
    return res


def release_guard_lease():
    remote_py("from pathlib import Path; Path('/workspace/training-watchdog/startup-lease.json').write_text('{}')", use_venv=False)
    p = OWNER_OUT / 'pod-idle-guard.json'
    v = json.loads(p.read_text()); v['lease'] = {}; p.write_text(json.dumps(v, indent=2))


def query_pod():
    q = f'query {{ pod(input: {{ podId: "{POD_ID}" }}) {{ id name desiredStatus costPerHr machine {{ gpuDisplayName }} }} }}'
    data = cloud.graphql(q)
    pod = data['pod']
    assert pod and pod['id'] == POD_ID, pod
    assert pod['desiredStatus'] == 'RUNNING' and float(pod['costPerHr']) <= 0.29, pod
    return pod


def bootstrap():
    """Register existing RTX 3090 pod, set up /workspace/mimickit_trial, private.json, venv, and idle guard."""
    OWNER_OUT.mkdir(parents=True, exist_ok=True)
    pod = query_pod()
    pod_info = dict(
        pod_id=POD_ID,
        name=pod['name'],
        gpu=pod['machine']['gpuDisplayName'],
        cost_per_hour=float(pod['costPerHr']),
        created_unix=time.time(),
        max_initial_runtime_seconds=1200,
        cloud_type='COMMUNITY',
        connection=dict(pod_id=POD_ID, name=pod['name'], host=POD_HOST, port=POD_PORT, network_volume_id=None),
    )
    cloud.save(pod_info)
    control = dict(pod_id=POD_ID, hard_stop_unix=time.time() + 1200, setup_watchdog=True)
    (OWNER_OUT / 'runtime_control.json').write_text(json.dumps(control, indent=2), encoding='utf-8')

    # Write private.json securely to /workspace/mimickit_trial via temp file + scp (never in argv/logs)
    private = dict(
        pod_id=POD_ID,
        runpod_api_key=cloud.rp.load_api_key(),
        s3=cloud.credentials(),
        deadline_unix=4102444800,
    )
    remote_py("""
import os, subprocess
from pathlib import Path
# Stop idle blendft http server if still running (by exact cmdline match, never pkill -f)
for p in Path('/proc').iterdir():
    if not p.name.isdigit(): continue
    try:
        args = (p/'cmdline').read_bytes().decode('utf-8', 'ignore')
        if 'server.py' in args and '8965' in args:
            os.kill(int(p.name), 15)
            print('Stopped old blendft server PID', p.name)
    except OSError:
        pass
base = Path('/workspace/mimickit_trial')
base.mkdir(parents=True, exist_ok=True)
venv = base / 'venv'
target = Path('/opt/mimickit-runtime/venv')
assert (target / 'bin/python').exists(), 'Missing /opt/mimickit-runtime/venv'
if not venv.exists():
    venv.symlink_to(target, target_is_directory=True)
freeze = subprocess.check_output([str(venv / 'bin/pip'), 'freeze'], text=True)
(base / 'runtime-freeze.txt').write_text(freeze)
print('Bootstrap base ready; freeze lines =', len(freeze.splitlines()))
""", timeout=60, use_venv=False)

    with tempfile.TemporaryDirectory() as td:
        pfile = Path(td) / 'private.json'
        pfile.write_text(json.dumps(private), encoding='utf-8')
        cloud.rp.scp(pod_info['connection'], pfile, '/workspace/mimickit_trial/private.json', timeout=30)
        cfile = Path(td) / 'runtime_control.json'
        cfile.write_text(json.dumps(control), encoding='utf-8')
        cloud.rp.scp(pod_info['connection'], cfile, '/workspace/mimickit_trial/runtime_control.json', timeout=30)
    remote_py("import os; os.chmod('/workspace/mimickit_trial/private.json', 0o600); print('chmod 600 ok')", use_venv=False)
    res = install_guard(lease_seconds=1200)
    print('Bootstrap COMPLETE; pod_idle_guard:', res, flush=True)


def lease():
    query_pod()
    control = dict(pod_id=POD_ID, hard_stop_unix=time.time() + 1200, setup_watchdog=True)
    (OWNER_OUT / 'runtime_control.json').write_text(json.dumps(control, indent=2), encoding='utf-8')
    remote_py(
        f"from pathlib import Path; import shutil; "
        f"(Path('/workspace/mimickit_trial')/'runtime_control.json').write_text({json.dumps(control)!r}); "
        f"print('Disk:', shutil.disk_usage('/workspace'))"
    )
    install_guard(lease_seconds=1200)
    print('Lease renewed (1200s)', flush=True)


def stage():
    lease()
    c = cloud.s3()
    for kind in ('getup', 'loco'):
        p = plan(kind)
        # Upload source.zip to S3 with independent readback
        print(f'[{kind}] Uploading source {p["source"]["sha256"][:12]} to S3...', flush=True)
        c.upload_file(p['source']['local'], cloud.rp.VOLUME_ID, p['source']['key'])
        verified_readback(c, cloud.rp.VOLUME_ID, p['source']['key'], p['source']['sha256'])
        # Verify checkpoint on S3
        print(f'[{kind}] Verifying checkpoint {p["checkpoint"]["sha256"][:12]} on S3...', flush=True)
        verified_readback(c, cloud.rp.VOLUME_ID, p['checkpoint']['key'], p['checkpoint']['sha256'])
        # Provision isolated root on pod
        r = p['root']
        code = f"""
import json, zipfile, hashlib, boto3, os, shutil
from pathlib import Path
p = {p!r}
r = Path(p['root'])
if r.exists():
    # Preserve any runs/ folder if present, refresh source cleanly
    for item in list(r.iterdir()):
        if item.name == 'runs': continue
        if item.is_symlink() or item.is_file(): item.unlink()
        else: shutil.rmtree(item)
else:
    r.mkdir(parents=True)
base = Path('/workspace/mimickit_trial')
private = json.loads((base/'private.json').read_text())
private['deadline_unix'] = 4102444800
(r/'private.json').write_text(json.dumps(private))
os.chmod(r/'private.json', 0o600)
(r/'runtime_control.json').write_text(json.dumps(dict(
    pod_id=private['pod_id'], hard_stop_unix=4102444800,
    until_stopped=True, retain_allocation=True, shared_gpu=True)))
client = boto3.client('s3', **private['s3'])
for label, name in [('source', 'source.zip'), ('checkpoint', 'resume.zip')]:
    item = p[label]
    file = r / name
    client.download_file('aj7d2jzwuq', item['key'], str(file))
    assert hashlib.sha256(file.read_bytes()).hexdigest() == item['sha256'], (label, 'sha mismatch')
    with zipfile.ZipFile(file) as z:
        assert z.testzip() is None
        if label == 'source':
            z.extractall(r)
(r/'venv').symlink_to(base/'venv', target_is_directory=True)
(r/'runtime-freeze.txt').write_bytes((base/'runtime-freeze.txt').read_bytes())
for name, digest in json.loads((r/'source-inventory.json').read_text()).items():
    assert hashlib.sha256((r/name).read_bytes()).hexdigest() == digest, name
(r/'download-plan.json').write_text(json.dumps(p))
print('PROVISION_OK', r)
"""
        print(remote_py(code, timeout=300), flush=True)
        shutil.copy2(OWNER_OUT / 'pod.json', state(kind) / 'pod.json')
        ctrl = dict(pod_id=POD_ID, hard_stop_unix=4102444800, until_stopped=True, shared_gpu=True)
        save(kind, 'runtime_control.json', ctrl)
        shutil.copy2(ROOT / 'Saved/MimicKitEquipment/geometry.json', state(kind) / 'geometry.json')
        save(kind, 'bridge-network.json', dict(remote_script=r + '/pipeline/telemetry.py', poll_seconds=30))


def preflight(kind: str):
    lease()
    p = plan(kind)
    r = p['root']
    worlds = p['worlds']
    args = [r + '/venv/bin/python', '-u', r + '/pipeline/preflight_shared240.py', r, kind, str(worlds)]
    code = f"""
import subprocess
from pathlib import Path
r = Path({r!r})
(r/'preflight.json').unlink(missing_ok=True)
(r/'preflight.log').write_text('')
f = (r/'preflight.log').open('ab')
proc = subprocess.Popen({args!r}, cwd=r, stdout=f, stderr=subprocess.STDOUT, start_new_session=True)
print('PREFLIGHT_PID', proc.pid)
"""
    print(f'[{kind}]', remote_py(code, timeout=60).strip(), flush=True)


def poll_preflight(kind: str):
    r = plan(kind)['root']
    out = remote_py(f"""
import json
from pathlib import Path
r = Path({r!r})
p = r / 'preflight.json'
log = (r / 'preflight.log').read_text() if (r / 'preflight.log').exists() else ''
alive = False
for proc in Path('/proc').iterdir():
    if not proc.name.isdigit(): continue
    try:
        if 'preflight_shared240.py' in (proc/'cmdline').read_bytes().decode('utf-8','ignore') and {kind!r} in (proc/'cmdline').read_bytes().decode('utf-8','ignore'):
            alive = True
    except OSError: pass
print(json.dumps(dict(done=p.exists(), alive=alive, passed=json.loads(p.read_text())['passed'] if p.exists() else False, result=json.loads(p.read_text()) if p.exists() else None, tail=log[-1800:])))
""", timeout=60)
    res = json.loads(out)
    print(f'=== {kind} preflight (done={res["done"]}, alive={res["alive"]}, passed={res["passed"]}) ===')
    print(res['tail'])
    if res['done']:
        save(kind, 'preflight.json', res['result'])
        print('MAX_GPU_GB:', round(res['result']['max_gpu_allocated_bytes'] / (1024**3), 2))
    return res


def launch():
    lease()
    for kind in ('loco', 'getup'):
        p = plan(kind)
        r = p['root']
        # Verify preflight passed
        pre_out = remote_py(f"from pathlib import Path; print((Path({r!r})/'preflight.json').read_text())")
        pre = json.loads(pre_out)
        assert pre['passed'] and pre['worlds'] == p['worlds'], (kind, pre)
        save(kind, 'preflight.json', pre)
        # Archive previous active_run.json / observer.json if any
        hist_dir = state(kind) / 'stage-20261207/replaced'
        hist_dir.mkdir(parents=True, exist_ok=True)
        for nm in ('active_run.json', 'observer.json', 'production-verified.json', 'replayer-verified.json'):
            f = state(kind) / nm
            if f.exists():
                shutil.copy2(f, hist_dir / nm)
                f.unlink()
        name = time.strftime('%Y%m%d_%H%M%S') + p['launch_suffix']
        args = [
            r + '/venv/bin/python', '-u', r + '/pipeline/train.py',
            '--name', name, '--seconds', '86400', '--worlds', str(p['worlds']),
            '--control-mode', 'vel', '--absolute-walk', '--equipment-omni', r + '/prepared',
            '--evaluate', '--output-interval', '100', '--replay-rows', '20',
            '--resume', r + '/resume.zip', '--resume-perturbed-motion',
        ]
        code = f"""
import subprocess, json, hashlib, time
from pathlib import Path
r = Path({r!r})
p = json.loads((r/'download-plan.json').read_text())
assert hashlib.sha256((r/'resume.zip').read_bytes()).hexdigest() == p['checkpoint']['sha256']
assert (r/'runtime-freeze.txt').is_file()
for nm, dg in json.loads((r/'source-inventory.json').read_text()).items():
    assert hashlib.sha256((r/nm).read_bytes()).hexdigest() == dg, nm
with (r/({name!r}+'.log')).open('ab') as log:
    child = subprocess.Popen({args!r}, cwd=r, stdin=subprocess.DEVNULL, stdout=log, stderr=log, start_new_session=True)
receipt = dict(run={name!r}, pid=child.pid, root=str(r), pod={POD_ID!r}, launched_unix=time.time(), shared_gpu=True, retain_allocation=True)
(r/({name!r}+'-launch.json')).write_text(json.dumps(receipt))
print(json.dumps(receipt))
"""
        rec = json.loads(remote_py(code, timeout=60))
        save(kind, 'active_run.json', rec)
        print(f'LAUNCHED {kind}:', json.dumps(rec), flush=True)
        time.sleep(8)

    # Set until_stopped controls & install pair guard
    ctrl = dict(pod_id=POD_ID, hard_stop_unix=4102444800, until_stopped=True, shared_gpu=True)
    (OWNER_OUT / 'runtime_control.json').write_text(json.dumps(ctrl, indent=2), encoding='utf-8')
    remote_py(f"from pathlib import Path; Path('/workspace/mimickit_trial/runtime_control.json').write_text({json.dumps(ctrl)!r})")
    rows = [json.loads((state(k) / 'active_run.json').read_text()) for k in ('loco', 'getup')]
    cloud.rp.scp(cloud.state()['connection'], LABS / 'shared_pair_guard.py', '/workspace/training-watchdog/shared_pair_guard.py', timeout=30)
    print(remote_py(f"""
import json, subprocess
from pathlib import Path
r = Path('/workspace/training-watchdog')
(r/'active-pair.json').write_text({json.dumps(dict(trainers=rows))!r})
f = (r/'pair-guard.log').open('ab')
proc = subprocess.Popen(['python3', str(r/'shared_pair_guard.py')], stdout=f, stderr=f, stdin=subprocess.DEVNULL, start_new_session=True)
print('Pair guard PID:', proc.pid)
""", use_venv=False), flush=True)

    # Start local bridges & TensorBoard 8042
    start_bridges()
    start_tb()


def start_bridges():
    for kind in ('loco', 'getup'):
        s = state(kind)
        a = json.loads((s / 'active_run.json').read_text())
        env = os.environ.copy()
        env['MIMICKIT_STATE_DIR'] = str(s)
        with (s / 'bridge.log').open('ab') as log:
            child = subprocess.Popen(
                [sys.executable, str(LABS / 'bridge.py'), '--name', a['run']],
                env=env, stdin=subprocess.DEVNULL, stdout=log, stderr=log,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
        save(kind, 'observer.json', dict(pid=child.pid, run=a['run']))
        print(f'{kind} bridge PID:', child.pid, flush=True)


def start_tb():
    dirs = []
    for kind, label in [('loco', 'Locomotion240'), ('getup', 'Getups240')]:
        a = json.loads((state(kind) / 'active_run.json').read_text())
        path = Path('C:/Users/singerie/Documents/Cursor/stepper/training/runs') / ('mimickit_' + a['run'])
        path.mkdir(parents=True, exist_ok=True)
        dirs.append(label + ':' + str(path))
    port = 8042
    cmd = [
        sys.executable, '-m', 'tensorboard.main',
        '--logdir_spec', ','.join(dirs),
        '--host', '127.0.0.1', '--port', str(port),
        '--reload_interval', '15', '--samples_per_plugin', 'scalars=100000',
        '--purge_orphaned_data=false',
    ]
    with (SHARED / 'tensorboard.log').open('ab') as log:
        proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=log, stderr=log,
                                creationflags=subprocess.CREATE_NO_WINDOW)
    (SHARED / 'tensorboard.json').write_text(json.dumps(dict(pid=proc.pid, url=f'http://127.0.0.1:{port}/', logdirs=dirs), indent=2))
    print(f'TensorBoard PID {proc.pid} on http://127.0.0.1:{port}/', flush=True)


def status():
    for kind in ('loco', 'getup'):
        a = json.loads((state(kind) / 'active_run.json').read_text())
        r = a['root']; name = a['run']; pid = a['pid']
        out = remote_py(f"""
import json, subprocess
from pathlib import Path
r = Path({r!r}); d = r / 'runs' / {name!r}
print('=== {kind} ({name}, pid={pid}, alive=' + str(Path('/proc/{pid}').exists()) + ') ===')
for n in ('status.json', 'backup_status.json', 'failure.json', 'resume.json', 'training_outcomes.json'):
    if (d/n).exists():
        v = json.loads((d/n).read_text())
        if n == 'resume.json':
            v = {{k: v[k] for k in ('iteration_offset','prior_samples','optimizer_restored','normalizer_restored') if k in v}}
        elif n == 'status.json':
            v = {{k: v[k] for k in ('state','iteration','samples','training_transitions_per_second','worlds','metrics') if k in v}}
        print(' ', n, json.dumps(v))
log = (r/({name!r}+'.log')).read_text() if (r/({name!r}+'.log')).exists() else ''
print('  LOG TAIL:', log[-700:])
""")
        print(out, flush=True)
    print(remote_py("import subprocess; print(subprocess.check_output(['nvidia-smi','--query-gpu=utilization.gpu,memory.used,memory.total,temperature.gpu','--format=csv,noheader'], text=True).strip())", use_venv=False))


def verify():
    from collections import Counter
    from urllib.request import urlopen
    from urllib.parse import urlencode
    for kind in ('loco', 'getup'):
        a = json.loads((state(kind) / 'active_run.json').read_text())
        r = a['root']; name = a['run']; pid = a['pid']
        v = json.loads(remote_py(f"""
import json, hashlib, boto3
from pathlib import Path
r = Path({r!r}); d = r / 'runs' / {name!r}
assert Path('/proc/{pid}').exists(), 'trainer process not alive'
assert not (d/'failure.json').exists() and not (d/'finished.json').exists()
s = json.loads((d/'status.json').read_text()); assert s['state'] == 'training'
res = json.loads((d/'resume.json').read_text()); assert res['optimizer_restored'] and res['normalizer_restored']
assert s['iteration'] > res['iteration_offset']
b = json.loads((d/'backup_status.json').read_text())
c = boto3.client('s3', **json.loads((r/'private.json').read_text())['s3'])
body = c.get_object(Bucket='aj7d2jzwuq', Key=b['key'])['Body']
h = hashlib.sha256()
for chunk in iter(lambda: body.read(1048576), b''): h.update(chunk)
body.close()
assert h.hexdigest() == b['sha256'], 'S3 readback mismatch'
print(json.dumps(dict(status=s, resume=res, backup=b, verified=True)))
""", timeout=120))
        save(kind, 'production-verified.json', v)
        print(f'[{kind}] PRODUCTION VERIFIED iter={v["status"]["iteration"]} speed={v["status"].get("training_transitions_per_second",0):.0f}/s backup={v["backup"]["key"]}', flush=True)

        run_id = 'mimickit_' + name
        folder = Path('C:/Users/singerie/Documents/Cursor/stepper/training/runs') / run_id
        bstat = json.loads((state(kind) / (name + '-bridge-status.json')).read_text())
        assert bstat.get('last_replay_unix'), f'{kind}: bridge has not published a replay yet'
        payload = json.loads((folder / 'debug/last_batch_rollout.json').read_text())
        assert payload['run_id'] == run_id and payload['step'] >= v['resume']['iteration_offset']
        rows = payload['rows']; assert len(rows) >= 20
        clips = Counter(row['clip_name'] for row in rows)
        url = 'http://127.0.0.1:8021/api/rollout?' + urlencode(dict(run=run_id))
        with urlopen(url, timeout=30) as resp:
            served = json.load(resp)
        assert served['run_id'] == run_id and served['step'] >= payload['step'] and len(served['rows']) >= 20
        save(kind, 'replayer-verified.json', dict(run=name, step=payload['step'], rows=len(rows), clips=dict(clips), verified=True))
        print(f'[{kind}] REPLAYER VERIFIED step={payload["step"]} rows={len(rows)}', flush=True)

    release_guard_lease()
    print('BOTH RUNS VERIFIED LIVE; SETUP LEASE RELEASED (pod_idle_guard + pair_guard active)!', flush=True)


if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd in ('preflight', 'poll_preflight'):
        globals()[cmd](sys.argv[2])
    else:
        globals()[cmd]()
