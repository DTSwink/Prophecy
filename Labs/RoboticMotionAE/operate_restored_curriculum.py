"""Small-delta staging and retained-pod checkpoint handoff; no local ML."""
import json,sys,time,zipfile,shlex
import deploy_restored_curriculum as h

def stage():
 h.D.mkdir(exist_ok=True)
 a=json.loads((h.d.OUT/'active_run.json').read_text());h.d.write(h.D/'previous-run.json',a)
 inv=json.loads((h.d.P/'source-inventory.json').read_text())
 changed=[n for n,v in inv.items() if h.d.sha(h.d.P/n)!=v]+['pipeline/restored_curriculum.py']
 # Existing staged package is retained; only changed files are uploaded.
 with zipfile.ZipFile(h.D/'stage.zip','w',zipfile.ZIP_DEFLATED) as z:
  for n in sorted(set(changed)):z.write(h.d.P/n,'package/'+n)
  for n in ['test_restored_curriculum_remote.py','verify_disabled_replay.py']:z.write(h.d.ROOT/'Labs/RoboticMotionAE'/n,n)
 h.d.cloud.rp.scp(h.d.cloud.state()['connection'],h.D/'stage.zip',h.R+'/pelvisbox-stage.zip',timeout=45)
 print(h.remote("import zipfile;from pathlib import Path;r=Path('/workspace/mimickit_trial');zipfile.ZipFile(r/'pelvisbox-stage.zip').extractall(r/'progress-preflight');(r/'restored-curriculum-20261108').mkdir(exist_ok=True);print('staged')"))
 print(h.d.cloud.ssh('OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 CUDA_VISIBLE_DEVICES= '+h.R+'/venv/bin/python '+h.R+'/progress-preflight/test_restored_curriculum_remote.py cpu',timeout=90))
 print(json.dumps(dict(changed=changed,bytes=(h.D/'stage.zip').stat().st_size)))

def save_latest():
 a=json.loads((h.D/'previous-run.json').read_text())
 control=dict(pod_id=h.d.cloud.state()['pod_id'],hard_stop_unix=time.time()+1200,setup_watchdog=True,until_stopped=False)
 code='''import json,os,signal;from pathlib import Path
r=Path('/workspace/mimickit_trial');a=json.loads((r/(NAME+'-launch.json')).read_text())
assert NAME.encode() in (Path('/proc')/str(a['pid'])/'cmdline').read_bytes()
guard=Path('/proc')/str(a['exit_guard_pid'])/'cmdline'
if guard.exists():
 assert NAME.encode() in guard.read_bytes();os.kill(a['exit_guard_pid'],signal.SIGTERM)
(r/'runtime_control.json').write_text(json.dumps(CONTROL))
(r/'runs'/NAME/'stop.request').write_text('Save latest for restore all-motion disabled-limb curriculum, simple MSE and dead-leg-only half friction')
print('Graceful final checkpoint requested; pod retained')
'''.replace('NAME',repr(a['run'])).replace('CONTROL',repr(control))
 print(h.remote(code));h.d.write(h.d.OUT/'runtime_control.json',control)

def preserve_test():
 a=json.loads((h.D/'previous-run.json').read_text())
 code='''import json,hashlib,zipfile,boto3;from pathlib import Path
r=Path('/workspace/mimickit_trial');p=r/'runs'/NAME
assert (p/'finished.json').exists(),'trainer still saving'
b=json.loads((p/'backup_status.json').read_text());assert b['key'].endswith('_final.zip')
cp=p/Path(b['key']).name;digest=hashlib.sha256(cp.read_bytes()).hexdigest();assert digest==b['sha256']
with zipfile.ZipFile(cp) as z:
 assert z.testzip() is None
 assert {'model.pt','resume_state.pt'}.issubset(z.namelist())
c=json.loads((r/'private.json').read_text());s=boto3.client('s3',**c['s3']).get_object(Bucket='aj7d2jzwuq',Key=b['key'])['Body'];v=hashlib.sha256()
for block in iter(lambda:s.read(1024*1024),b''):v.update(block)
s.close();assert v.hexdigest()==digest
info=dict(path=str(cp),iteration=int(cp.name.split('_')[1]),sha256=digest,backup=b,verified=True)
for dest in [r/'progress-preflight/checkpoint.json',r/'restored-curriculum-20261108/resume-checkpoint.json']:dest.write_text(json.dumps(info))
print(json.dumps(info))
'''.replace('NAME',repr(a['run']))
 info=json.loads(h.remote(code,90,True));h.d.write(h.D/'resume-checkpoint.json',info)
 print(json.dumps(info))
 print(h.d.cloud.ssh('OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 '+h.R+'/venv/bin/python '+h.R+'/progress-preflight/test_restored_curriculum_remote.py migration',timeout=90))
 print(h.remote('''import subprocess,os;from pathlib import Path
r=Path('/workspace/mimickit_trial');log=(r/'restored-curriculum-20261108/gpu.log').open('wb')
p=subprocess.Popen(['timeout','300s',str(r/'venv/bin/python'),'-u',str(r/'progress-preflight/test_restored_curriculum_remote.py'),'gpu'],stdout=log,stderr=log,stdin=subprocess.DEVNULL,start_new_session=True,env=dict(os.environ,OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1'))
print(p.pid)
'''))

def poll():
 print(h.remote("from pathlib import Path;p=Path('/workspace/mimickit_trial/restored-curriculum-20261108');f=p/'gpu-tests.json';print(f.read_text() if f.exists() else (p/'gpu.log').read_text()[-2500:])"))

def replay_check():
 a=json.loads((h.d.OUT/'active_run.json').read_text())
 code='''import sys,json;from pathlib import Path
r=Path('/workspace/mimickit_trial');sys.path[:0]=[str(r/'pipeline'),str(r/'MimicKit/mimickit'),str(r/'progress-preflight')]
from verify_disabled_replay import verify
print(json.dumps(verify(r/'runs'/NAME/'replay.npz')))
'''.replace('NAME',repr(a['run']))
 result=json.loads(h.remote(code,90,True));h.d.write(h.D/'replay-verified.json',result);print(json.dumps(result))

if __name__=='__main__':globals()[sys.argv[1]]()
