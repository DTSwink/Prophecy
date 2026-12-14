"""Install remote and independent local idle guards for an owned training pod."""
import json,time,shlex,subprocess,sys,os
from pathlib import Path

def install(cloud,private_root='/workspace/mimickit_trial',lease_seconds=180):
    state=cloud.state();pid=state['pod_id'];directory='/workspace/training-watchdog'
    cloud.ssh('mkdir -p '+directory)
    for name in ['pod_idle_guard.py','billing_stop.py']:
        cloud.rp.scp(state['connection'],Path(__file__).with_name(name),directory+'/'+name,timeout=30)
    lease=dict(created=time.time(),until=time.time()+min(1200,lease_seconds),pod=pid)
    code='''from pathlib import Path
import json,subprocess
r=Path(DIRECTORY);(r/'startup-lease.json').write_text(json.dumps(LEASE))
existing=[]
for p in Path('/proc').iterdir():
 if not p.name.isdigit():continue
 try:args=(p/'cmdline').read_bytes().split(b'\\0')
 except OSError:continue
 if str(r/'pod_idle_guard.py').encode() in args:existing.append(int(p.name))
if not existing:
 with (r/'guard.log').open('ab',buffering=0) as log:
  p=subprocess.Popen(['python',str(r/'pod_idle_guard.py'),'--private',PRIVATE],stdout=log,stderr=log,stdin=subprocess.DEVNULL,start_new_session=True)
  existing.append(p.pid)
print(json.dumps(dict(guard_pids=existing)))
'''.replace('DIRECTORY',repr(directory)).replace('LEASE',repr(lease)).replace('PRIVATE',repr(private_root+'/private.json'))
    result=json.loads(cloud.ssh('python -c '+shlex.quote(code)))
    receipt=cloud.OUT/'pod-idle-guard.json';receipt.write_text(json.dumps(dict(pod=pid,lease=lease,remote=result)))
    # Local guard survives the launcher and uses an independently bounded lease.
    with (cloud.OUT/'pod-idle-guard-local.log').open('ab') as log:
        p=subprocess.Popen([sys.executable,str(Path(__file__).with_name('local_pod_idle_guard.py')),'--state-dir',str(cloud.OUT),'--pod',pid],stdout=log,stderr=log,stdin=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW)
    return result

def release_lease(cloud):
    cloud.ssh("python -c \"from pathlib import Path;Path('/workspace/training-watchdog/startup-lease.json').write_text('{}')\"")
    p=cloud.OUT/'pod-idle-guard.json';v=json.loads(p.read_text());v['lease']={};p.write_text(json.dumps(v))
