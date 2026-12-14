"""Independent telemetry for both shared-GPU trainers; no GPU lifecycle actions."""
import sys,json,os,subprocess,time,hashlib,shlex
from pathlib import Path
import operate_shared60 as o

def bridges():
 for kind in ('loco','getup'):
  s=o.state(kind)
  if not (s/'active_run.json').exists():continue
  a=json.loads((s/'active_run.json').read_text());name=a['run']
  receipt=s/'observer.json'
  if receipt.exists():continue
  env=os.environ.copy();env['MIMICKIT_STATE_DIR']=str(s)
  with (s/'bridge.log').open('ab') as log:
   child=subprocess.Popen([sys.executable,str(o.ROOT/'Labs/MimicKitTraining/bridge.py'),'--name',name],env=env,stdin=subprocess.DEVNULL,stdout=log,stderr=log,creationflags=subprocess.CREATE_NO_WINDOW)
  receipt.write_text(json.dumps(dict(pid=child.pid,run=name)))
  print(kind,'bridge',child.pid)

def tb():
 receipt=o.OUT/'tensorboard.json'
 assert not receipt.exists(),'Reconcile existing TensorBoard'
 dirs=[]
 for k,label in [('loco','Locomotion60'),('getup','Getups60')]:
  if not (o.state(k)/'active_run.json').exists():continue
  name=json.loads((o.state(k)/'active_run.json').read_text())['run']
  path=Path('C:/Users/singerie/Documents/Cursor/stepper/training/runs')/('mimickit_'+name);path.mkdir(parents=True,exist_ok=True)
  dirs.append(label+':'+str(path))
 cmd=[sys.executable,'-m','tensorboard.main','--logdir_spec',','.join(dirs),'--host','127.0.0.1','--port','8041','--reload_interval','15','--samples_per_plugin','scalars=100000','--purge_orphaned_data=false']
 with (o.OUT/'tensorboard.log').open('ab') as log:
  p=subprocess.Popen(cmd,stdin=subprocess.DEVNULL,stdout=log,stderr=log,creationflags=subprocess.CREATE_NO_WINDOW)
 receipt.write_text(json.dumps(dict(pid=p.pid,url='http://127.0.0.1:8041/',logdirs=dirs)));print('TensorBoard',p.pid)

def verify(kind):
 p=o.plan(kind);a=json.loads((o.state(kind)/'active_run.json').read_text())
 code=r'''import json,hashlib,boto3,subprocess
from pathlib import Path
r=Path(ROOT);a=ACTIVE;d=r/'runs'/a['run']
assert Path('/proc/'+str(a['pid'])).exists()
assert not (d/'failure.json').exists() and not (d/'finished.json').exists()
s=json.loads((d/'status.json').read_text());assert s['state']=='training'
resume=json.loads((d/'resume.json').read_text());assert resume['optimizer_restored'] and resume['normalizer_restored']
assert s['iteration']>resume['iteration_offset']
b=json.loads((d/'backup_status.json').read_text());c=boto3.client('s3',**json.loads((r/'private.json').read_text())['s3'])
body=c.get_object(Bucket='aj7d2jzwuq',Key=b['key'])['Body'];h=hashlib.sha256()
for chunk in iter(lambda:body.read(1048576),b''):h.update(chunk)
body.close();assert h.hexdigest()==b['sha256']
v=dict(status=s,resume=resume,backup=b,verified=True)
for name in ('perturbed_setup','recovery_setup'):
 if (d/(name+'.json')).exists():v[name]=json.loads((d/(name+'.json')).read_text())
print(json.dumps(v))
'''.replace('ROOT',repr(p['root'])).replace('ACTIVE',repr(a))
 v=json.loads(o.cloud.ssh('/workspace/mimickit_trial/venv/bin/python -c '+shlex.quote(code),timeout=120));o.save(kind,'production-verified.json',v)
 print(kind,json.dumps(dict(iteration=v['status']['iteration'],samples=v['status']['samples'],speed=v['status'].get('training_transitions_per_second'),backup=v['backup'],verified=True)))

def verify_replay(kind):
 """Require a complete published replay from this launch, not an old capture."""
 from collections import Counter
 a=json.loads((o.state(kind)/'active_run.json').read_text())
 name=a['run'];run_id='mimickit_'+name
 folder=Path('C:/Users/singerie/Documents/Cursor/stepper/training/runs')/run_id
 status=json.loads((o.state(kind)/(name+'-bridge-status.json')).read_text())
 assert status.get('last_replay_unix'), f'{kind}: bridge has not published a replay'
 payload=json.loads((folder/'debug/last_batch_rollout.json').read_text())
 assert payload['run_id']==run_id, (kind,payload['run_id'])
 production=json.loads((o.state(kind)/'production-verified.json').read_text())
 assert payload['step']>=production['resume']['iteration_offset'], f'{kind}: stale replay'
 rows=payload['rows'];assert len(rows)>=20, (kind,len(rows))
 clips=Counter(r['clip_name'] for r in rows)
 required=('walk','run','idle') if kind=='loco' else ('getup_front','getup_back')
 for category in required:
  assert any(category in clip.lower() for clip in clips), (kind,'missing '+category,clips)
 from urllib.request import urlopen
 from urllib.parse import urlencode
 url='http://127.0.0.1:8021/api/rollout?'+urlencode(dict(run=run_id))
 with urlopen(url,timeout=30) as response:served=json.load(response)
 assert served['run_id']==run_id and served['step']>=payload['step'], f'{kind}: viewer is stale'
 assert len(served['rows'])>=20, f'{kind}: viewer is missing rows'
 result=dict(run=name,step=payload['step'],rows=len(rows),clips=clips,verified=True)
 o.save(kind,'replayer-verified.json',result)
 print(kind,'replay verified',json.dumps(result))

if __name__=='__main__':
 if sys.argv[1] in ('verify','verify_replay'):globals()[sys.argv[1]](sys.argv[2])
 else:globals()[sys.argv[1]]()
