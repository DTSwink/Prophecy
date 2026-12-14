"""Owned runLR pod only. User requires retaining this allocation across stages."""
import os,sys,json,hashlib,zipfile,shlex,tempfile,subprocess,time,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];OUT=ROOT/'Saved/MimicKitRunLR60';R='/workspace/mimickit_trial'
os.environ['MIMICKIT_STATE_DIR']=str(OUT)
import cloud
from backup import verified_readback
def plan():return json.loads((OUT/'plan.json').read_text())
def write(name,data):(OUT/name).write_text(json.dumps(data,indent=2))
def remote(code,timeout=45):return cloud.ssh('python -c '+shlex.quote(code),timeout=timeout)
def repack():
 p=OUT/'package';inventory={f.relative_to(p).as_posix():hashlib.sha256(f.read_bytes()).hexdigest() for f in p.rglob('*') if f.is_file() and '__pycache__' not in f.parts and f.name!='source-inventory.json'}
 (p/'source-inventory.json').write_text(json.dumps(inventory,indent=2))
 with zipfile.ZipFile(OUT/'source.zip','w',zipfile.ZIP_DEFLATED) as z:
  for f in p.rglob('*'):
   if f.is_file() and '__pycache__' not in f.parts:z.write(f,f.relative_to(p).as_posix())
 q=plan();s=hashlib.sha256((OUT/'source.zip').read_bytes()).hexdigest();q['source'].update(sha256=s,key='mimickit/runlr60_20261109/source_'+s[:12]+'.zip');write('plan.json',q)
 print('Repacked',s)
def upload():
 p=plan();c=cloud.s3();c.upload_file(p['source']['local'],cloud.rp.VOLUME_ID,p['source']['key']);verified_readback(c,cloud.rp.VOLUME_ID,p['source']['key'],p['source']['sha256'])
 latest=json.loads(c.get_object(Bucket=cloud.rp.VOLUME_ID,Key=p['checkpoint']['key'].rsplit('/',1)[0]+'/latest_verified.json')['Body'].read())
 assert latest['sha256']==p['checkpoint']['sha256'];write('upload.json',dict(source=p['source'],latest=latest,verified=True));print('Source persistent readback and latest checkpoint manifest verified')
def connect():print(json.dumps(cloud.connect()))
def provision():
 p=plan();s=cloud.state();assert s['name'].startswith('mimickit-runlr60-20261109')
 cloud.ssh('mkdir -p '+R+'/pipeline')
 control=dict(pod_id=s['pod_id'],hard_stop_unix=4102444800,until_stopped=True,retain_allocation=True)
 write('runtime_control.json',control)
 private=dict(pod_id=s['pod_id'],deadline_unix=4102444800,runpod_api_key=cloud.rp.load_api_key(),s3=cloud.credentials())
 with tempfile.TemporaryDirectory() as d:
  for name,data in [('private.json',private),('download-plan.json',p),('runtime_control.json',control)]:
   f=Path(d)/name;f.write_text(json.dumps(data));cloud.rp.scp(s['connection'],f,R+'/'+name,timeout=45)
 code="""import json,hashlib,zipfile,os,boto3
from pathlib import Path
r=Path('/workspace/mimickit_trial');os.chmod(r/'private.json',0o600)
p=json.loads((r/'download-plan.json').read_text());c=json.loads((r/'private.json').read_text());client=boto3.client('s3',**c['s3'])
for label,name in [('source','source.zip'),('checkpoint','resume.zip')]:
 item=p[label];path=r/name;client.download_file('aj7d2jzwuq',item['key'],str(path))
 assert hashlib.sha256(path.read_bytes()).hexdigest()==item['sha256']
 with zipfile.ZipFile(path) as z:
  assert z.testzip() is None
  if label=='source':z.extractall(r)
 print(label+' SHA/ZIP verified',flush=True)
(r/'download-ready.json').write_text(json.dumps(dict(verified=True)))
"""
 with tempfile.TemporaryDirectory() as d:
  f=Path(d)/'download.py';f.write_text(code);cloud.rp.scp(s['connection'],f,R+'/download.py',timeout=45)
 print(remote("import subprocess;from pathlib import Path\nr=Path('/workspace/mimickit_trial')\nwith (r/'download.log').open('ab') as log:\n p=subprocess.Popen(['python','-u','download.py'],cwd=r,stdin=subprocess.DEVNULL,stdout=log,stderr=log,start_new_session=True)\nprint(p.pid)"))
def runtime():
 assert json.loads(remote("from pathlib import Path;print(Path('/workspace/mimickit_trial/download-ready.json').read_text())"))['verified']
 cloud.prepare_runtime_cache()
 print(remote("import subprocess;from pathlib import Path\nr=Path('/workspace/mimickit_trial')\nwith (r/'runtime.log').open('ab') as log:\n p=subprocess.Popen(['python','-u','pipeline/runtime_cache.py','restore'],cwd=r,stdin=subprocess.DEVNULL,stdout=log,stderr=log,start_new_session=True)\nprint(p.pid)"))
def poll():
 print(remote("from pathlib import Path\nr=Path('/workspace/mimickit_trial')\nfor n in ['download.log','runtime.log','baseline-240.log','baseline-60.log']:\n if (r/n).exists():print(n,(r/n).read_text()[-1600:])\nprint('runtime ready',(r/'runtime-cache-restored.json').exists())"))
def sync():
 assert not (OUT/'active_run.json').exists(),'Never patch an active trainer'
 for n in ('pipeline/train.py','pipeline/runlr60_metrics.py','pipeline/preflight_runlr60.py','pipeline/native_uefn_engine.py','pipeline/lossless_runtime.py','prepared/env_config.yaml','prepared/engine_config.yaml','source-inventory.json'):
  cloud.rp.scp(cloud.state()['connection'],OUT/'package'/n,R+'/'+n,timeout=45)
 print(remote("import json,hashlib;from pathlib import Path\nr=Path('/workspace/mimickit_trial')\nfor name,digest in json.loads((r/'source-inventory.json').read_text()).items():assert hashlib.sha256((r/name).read_bytes()).hexdigest()==digest,name\nprint('All source files verified')"))
def baseline(hz):
 code="""import subprocess,json
from pathlib import Path
r=Path('/workspace/mimickit_trial');assert (r/'runtime-cache-restored.json').exists()
with (r/'baseline-HZ.log').open('ab') as log:
 p=subprocess.Popen([str(r/'venv/bin/python'),'-u',str(r/'pipeline/preflight_runlr60.py'),'--hz','HZ'],cwd=r,stdin=subprocess.DEVNULL,stdout=log,stderr=log,start_new_session=True)
print(p.pid)
""".replace('HZ',str(hz))
 print(remote(code))
def collect():
 for hz in (240,60):
  data=json.loads(remote(f"from pathlib import Path;print(Path('{R}/baseline-{hz}.json').read_text())"));write(f'baseline-{hz}.json',data);print(hz,json.dumps(data['baseline']))
def collect_preflight():
 data=json.loads(remote("from pathlib import Path;print(Path('/workspace/mimickit_trial/gpu-preflight.json').read_text())"))
 assert data['worlds']==2048 and len(data['discarded_ppo_updates'])==2
 assert data['checkpoint']['optimizer_restored'] and data['checkpoint']['normalizer_restored']
 write('gpu-preflight.json',data);print(json.dumps(dict(worlds=data['worlds'],updates=2,baseline=data['baseline'],verified=True)))
def launch():
 p=plan();assert not (OUT/'active_run.json').exists()
 b=json.loads((OUT/'baseline-60-selected.json').read_text());assert b['baseline']['all']['completion_percent']<100,'Zero-shot passed: do not manufacture a failure'
 assert (OUT/'gpu-preflight.json').exists(),'Actual full-batch PPO preflight required'
 name=time.strftime('%Y%m%d_%H%M%S')+'_runLR_60hz_vanilla_2048'
 args=['--name',name,'--seconds','86400','--worlds','2048','--control-mode','vel','--absolute-walk','--equipment-omni',R+'/prepared','--evaluate','--output-interval','100','--replay-rows','4','--resume',R+'/resume.zip','--resume-perturbed-motion']
 code="""import subprocess,json,time,hashlib
from pathlib import Path
r=Path('/workspace/mimickit_trial')
assert hashlib.sha256((r/'resume.zip').read_bytes()).hexdigest()==SHA
for name,digest in json.loads((r/'source-inventory.json').read_text()).items():assert hashlib.sha256((r/name).read_bytes()).hexdigest()==digest,name
assert not (r/'runs'/NAME).exists()
with (r/(NAME+'.log')).open('ab',buffering=0) as log:
 p=subprocess.Popen([str(r/'venv/bin/python'),'-u',str(r/'pipeline/train.py')]+ARGV,cwd=r,stdin=subprocess.DEVNULL,stdout=log,stderr=log,start_new_session=True)
receipt=dict(run=NAME,pid=p.pid,pod=POD,launched_unix=time.time(),retain_allocation=True)
(r/(NAME+'-launch.json')).write_text(json.dumps(receipt));print(json.dumps(receipt))
""".replace('SHA',repr(p['checkpoint']['sha256'])).replace('NAME',repr(name)).replace('ARGV',repr(args)).replace('POD',repr(cloud.state()['pod_id']))
 receipt=json.loads(remote(code));write('active_run.json',receipt);print(json.dumps(receipt))
def status():
 name=json.loads((OUT/'active_run.json').read_text())['run']
 print(remote("from pathlib import Path\nr=Path('/workspace/mimickit_trial');d=r/'runs'/"+repr(name)+"\nfor n in ('status.json','evaluation.json','backup_status.json','failure.json'):\n if (d/n).exists():print(n,(d/n).read_text()[:1800])\nprint('LOG',(r/("+repr(name)+"+'.log')).read_text()[-1600:])"))
def observers():
 a=json.loads((OUT/'active_run.json').read_text());name=a['run']
 assert not (OUT/'observers.json').exists(),'Reconcile existing observers'
 shutil.copy2(ROOT/'Saved/MimicKitEquipment/geometry.json',OUT/'geometry.json')
 local=Path('C:/Users/singerie/Documents/Cursor/stepper/training/runs')/('mimickit_'+name)
 local.mkdir(parents=True,exist_ok=True)
 receipt=dict(run=name,logdir=str(local),port=8040)
 for kind,cmd in [('bridge',[sys.executable,str(ROOT/'Labs/MimicKitTraining/bridge.py'),'--name',name]),
                  ('tensorboard',[sys.executable,'-m','tensorboard.main','--logdir',str(local),'--host','127.0.0.1','--port','8040','--reload_interval','15','--samples_per_plugin','scalars=100000','--purge_orphaned_data=false'])]:
  with (OUT/(kind+'.log')).open('ab') as log:
   p=subprocess.Popen(cmd,stdin=subprocess.DEVNULL,stdout=log,stderr=log,creationflags=subprocess.CREATE_NO_WINDOW)
  receipt[kind]=p.pid
 write('observers.json',receipt);print(json.dumps(receipt))
def verify():
 name=json.loads((OUT/'active_run.json').read_text())['run']
 code="""import json,hashlib,boto3,os
from pathlib import Path
r=Path('/workspace/mimickit_trial');d=r/'runs'/NAME
assert not (d/'failure.json').exists() and not (d/'finished.json').exists()
s=json.loads((d/'status.json').read_text());assert s['state']=='training' and s['iteration']>329639
assert Path('/proc/'+str(json.loads((r/(NAME+'-launch.json')).read_text())['pid'])).exists()
config=json.loads((d/'perturbed_setup.json').read_text());assert config['normal_locomotion']==2048 and config['perturbed_locomotion']==0 and not config['ae_model_loaded']
recovery=json.loads((d/'recovery_setup.json').read_text());assert recovery['running_rows']==2048 and recovery['recovery_rows']==0 and recovery['ordinary_idle_rows']==0
b=json.loads((d/'backup_status.json').read_text());c=json.loads((r/'private.json').read_text());body=boto3.client('s3',**c['s3']).get_object(Bucket='aj7d2jzwuq',Key=b['key'])['Body'];h=hashlib.sha256()
for chunk in iter(lambda:body.read(1048576),b''):h.update(chunk)
body.close();assert h.hexdigest()==b['sha256']
resume=json.loads((d/'resume.json').read_text());assert resume['optimizer_restored'] and resume['normalizer_restored'] and resume['prior_samples']==14561116160
eval=json.loads((d/'evaluation.json').read_text());assert eval['runlr']['all']['episodes']==2048
print(json.dumps(dict(state=s,resume=resume,backup=b,cohorts=config,evaluation=eval['runlr'],verified=True)))
""".replace('NAME',repr(name))
 result=json.loads(remote(code,timeout=90));write('production-verified.json',result);print(json.dumps(dict(iteration=result['state']['iteration'],samples=result['state']['samples'],speed=result['state']['training_transitions_per_second'],evaluation=result['evaluation'],backup_sha256=result['backup']['sha256'],verified=True)))
if __name__=='__main__':
 command=sys.argv[1]
 if command=='baseline':baseline(int(sys.argv[2]))
 else:globals()[command]()
