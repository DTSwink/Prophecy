"""Isolated recovery fine-tune control. Never changes the separate locomotion pod."""
import hashlib,json,os,shlex,subprocess,sys,tempfile,time,zipfile
from pathlib import Path
from datetime import datetime
ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'Saved/MimicKitRecoveryLateral'
os.environ['MIMICKIT_STATE_DIR']=str(OUT)
import cloud
from backup import verified_readback
R='/workspace/mimickit_trial'

def plan():return json.loads((OUT/'plan.json').read_text())
def write(name,value):(OUT/name).write_text(json.dumps(value,indent=2))
def remote(code,timeout=45):return cloud.ssh('python -c '+shlex.quote(code),timeout=timeout)

def inventory():
    pods=cloud.rp.request_json('GET','/pods')
    safe=[{k:p.get(k) for k in ('id','name','desiredStatus','costPerHr','gpuTypeId')} for p in pods]
    write('provider-before.json',safe);print(json.dumps(safe))

def allocate():
    assert json.loads((OUT/'geometry-tests.json').read_text())['passed']
    assert not (OUT/'pod.json').exists(),'Reconcile owned pod first'
    pods=cloud.rp.request_json('GET','/pods')
    assert not any(p.get('name','').startswith('mimickit-recovery-lateral-20261108') for p in pods)
    for kind in ('COMMUNITY','SECURE'):
        try:
            cloud.allocate(plan()['gpu'],plan()['ceiling'],kind,1200,'mimickit-recovery-lateral-20261108-'+kind.lower())
            break
        except Exception as e:
            print(kind,str(e)[:400],flush=True)
            if (OUT/'pod.json').exists():raise
    else:raise RuntimeError('RTX4000Ada capacity unavailable at <=$0.28/hour')
    s=cloud.state();control=dict(pod_id=s['pod_id'],hard_stop_unix=time.time()+1200,setup_watchdog=True,until_stopped=False)
    write('runtime_control.json',control)
    with (OUT/'local-guard.log').open('ab') as log:
        p=subprocess.Popen([sys.executable,str(ROOT/'Labs/MimicKitTraining/local_guard.py')],stdout=log,stderr=log,creationflags=subprocess.CREATE_NO_WINDOW)
    write('guards.json',dict(local_guard=p.pid));print('Bounded setup guard active',flush=True)

def connect():print(json.dumps(cloud.connect()))

def upload():
    p=plan();c=cloud.s3();src=Path(p['source']['local'])
    assert hashlib.sha256(src.read_bytes()).hexdigest()==p['source']['sha256']
    c.upload_file(str(src),cloud.rp.VOLUME_ID,p['source']['key'])
    verified_readback(c,cloud.rp.VOLUME_ID,p['source']['key'],p['source']['sha256'])
    cp=p['checkpoint'];head=c.head_object(Bucket=cloud.rp.VOLUME_ID,Key=cp['key'])
    assert head['ContentLength']==Path(cp['local']).stat().st_size
    write('upload.json',dict(source=p['source'],checkpoint_bytes=head['ContentLength'],verified=True));print('Source readback verified; accepted checkpoint present',flush=True)

def provision():
    p=plan();s=cloud.state();con=s['connection'];control=json.loads((OUT/'runtime_control.json').read_text())
    cloud.ssh('mkdir -p '+R+'/pipeline')
    private=dict(pod_id=s['pod_id'],deadline_unix=control['hard_stop_unix']-120,runpod_api_key=cloud.rp.load_api_key(),s3=cloud.credentials(),resume_checkpoint=p['checkpoint'])
    with tempfile.TemporaryDirectory() as d:
        for name,value in [('private.json',private),('download-plan.json',p)]:
            path=Path(d)/name;path.write_text(json.dumps(value));cloud.rp.scp(con,path,R+'/'+name,timeout=30)
    cloud.rp.scp(con,OUT/'runtime_control.json',R+'/runtime_control.json',timeout=30)
    for name in ['guard.py','billing_stop.py','runtime_deadline.py','runtime_cache.py']:
        cloud.rp.scp(con,ROOT/'Labs/MimicKitTraining'/name,R+'/pipeline/'+name,timeout=30)
    script='''import json,hashlib,zipfile,os,boto3
from pathlib import Path
r=Path('/workspace/mimickit_trial');p=json.loads((r/'download-plan.json').read_text());c=json.loads((r/'private.json').read_text())
s=boto3.client('s3',**c['s3'])
for label,name in [('source','source.zip'),('checkpoint','resume.zip')]:
 item=p[label];path=r/name;s.download_file('aj7d2jzwuq',item['key'],str(path))
 assert hashlib.sha256(path.read_bytes()).hexdigest()==item['sha256']
 with zipfile.ZipFile(path) as z:
  assert z.testzip() is None
  if label=='source':z.extractall(r)
 print(label+' SHA/ZIP readback verified',flush=True)
(r/'download-ready.json').write_text(json.dumps(dict(verified=True,checkpoint=p['checkpoint'],source=p['source'])))
'''
    with tempfile.TemporaryDirectory() as d:
        path=Path(d)/'download.py';path.write_text(script);cloud.rp.scp(con,path,R+'/download.py',timeout=30)
    print(remote('''import subprocess,os;from pathlib import Path
r=Path('/workspace/mimickit_trial');os.chmod(r/'private.json',0o600)
for label,cmd in [('guard',['python','pipeline/guard.py']),('download',['timeout','240','python','-u','download.py'])]:
 with (r/(label+'.log')).open('ab') as log:
  p=subprocess.Popen(cmd,cwd=r,stdin=subprocess.DEVNULL,stdout=log,stderr=log,start_new_session=True)
 print(label,p.pid)
'''))

def runtime():
    assert json.loads(remote("from pathlib import Path;print(Path('/workspace/mimickit_trial/download-ready.json').read_text())"))['verified']
    cloud.prepare_runtime_cache()
    print(remote('''import subprocess;from pathlib import Path
r=Path('/workspace/mimickit_trial')
with (r/'runtime.log').open('ab') as log:
 p=subprocess.Popen(['timeout','300','python','-u','pipeline/runtime_cache.py','restore'],cwd=r,stdin=subprocess.DEVNULL,stdout=log,stderr=log,start_new_session=True)
print(p.pid)
'''))

def poll():
    print(remote('''import json;from pathlib import Path
r=Path('/workspace/mimickit_trial')
for name in ('download-ready.json','runtime-cache-restored.json'):
 print(name,(r/name).exists())
for name in ('download.log','runtime.log'):
 if (r/name).exists():print(name,(r/name).read_text()[-1200:])
'''))

def launch():
    assert not (OUT/'active_run.json').exists(),'Reconcile previous launch first'
    p=plan();s=cloud.state();name=datetime.now().strftime('%Y%m%d_%H%M%S')+'_uefn_getup_lateral5_1024'
    control=dict(pod_id=s['pod_id'],hard_stop_unix=time.time()+900,setup_watchdog=True,until_stopped=False)
    # A fresh bounded verification window after provisioning, before indefinite release.
    write('runtime_control.json',control);cloud.rp.scp(s['connection'],OUT/'runtime_control.json',R+'/runtime_control.json',timeout=30)
    code='''import json,hashlib,subprocess;from pathlib import Path
r=Path('/workspace/mimickit_trial');assert (r/'runtime-cache-restored.json').exists()
assert hashlib.sha256((r/'resume.zip').read_bytes()).hexdigest()==SHA
inventory=json.loads((r/'source-inventory.json').read_text())
for name,digest in inventory.items():assert hashlib.sha256((r/name).read_bytes()).hexdigest()==digest,name
print('Exact prepared source and accepted checkpoint verified')
'''.replace('SHA',repr(p['checkpoint']['sha256']))
    print(remote(code),flush=True)
    args=['--name',name,'--seconds','86400','--worlds','1024','--control-mode','vel','--absolute-walk',
          '--equipment-omni',R+'/prepared','--evaluate','--output-interval','100','--replay-rows','20',
          '--resume',R+'/resume.zip','--actor-lr','1.125e-6','--resume-perturbed-motion']
    subprocess.run([sys.executable,str(ROOT/'Labs/MimicKitTraining/start_training.py'),'--keep-deadline','--seconds','86400',
       '--source-package',p['source']['local'],'--source-sha256',p['source']['sha256'],'--',*args],check=True)

def status():
    a=json.loads((OUT/'active_run.json').read_text())
    code='''import json;from pathlib import Path
r=Path('/workspace/mimickit_trial');p=r/'runs'/NAME
for name in ('status.json','resume.json','backup_status.json','failure.json','finished.json'):
 if (p/name).exists():print(name,(p/name).read_text()[:2500])
print('LOG', (r/(NAME+'.log')).read_text()[-1800:])
'''.replace('NAME',repr(a['run']))
    print(remote(code))

def stop_owned():
    from billing_stop import stop_and_confirm
    s=cloud.state();assert s['name'].startswith('mimickit-recovery-lateral-20261108')
    stop_and_confirm(s['pod_id'],cloud.rp.load_api_key(),OUT/'stopped.json','recovery setup/verification failure')

def verify():
    a=json.loads((OUT/'active_run.json').read_text());p=plan()
    code='''import json,hashlib,boto3,numpy as np,sys
from pathlib import Path
from scipy.spatial.transform import Rotation
r=Path('/workspace/mimickit_trial');d=r/'runs'/NAME
assert not (d/'failure.json').exists() and not (d/'finished.json').exists()
s=json.loads((d/'status.json').read_text());assert s['state']=='training' and s['iteration']>161961
resume=json.loads((d/'resume.json').read_text())
b=json.loads((d/'backup_status.json').read_text());c=json.loads((r/'private.json').read_text())
body=boto3.client('s3',**c['s3']).get_object(Bucket='aj7d2jzwuq',Key=b['key'])['Body'];h=hashlib.sha256()
for block in iter(lambda:body.read(1048576),b''):h.update(block)
body.close();assert h.hexdigest()==b['sha256']
rows=[]
with np.load(d/'replay.npz',allow_pickle=False) as z:
 meta=json.loads(str(z['metadata']))
 for i,row in enumerate(meta['replay_rows']):
  lim=row['getup_lateral_termination'];assert lim==LIMITS
  suf='' if i==0 else '_'+str(i);pose=z['pose'+suf];data=z['data'+suf]
  inv=Rotation.from_quat(pose[:,0,3:7]).inv()
  vr=inv.apply(pose[:,10,:3]-pose[:,9,:3]);vl=inv.apply(pose[:,13,:3]-pose[:,12,:3])
  angle=np.degrees(np.arctan2(-vr[:,1],np.hypot(vr[:,0],vr[:,2]))+np.arctan2(vl[:,1],np.hypot(vl[:,0],vl[:,2])))
  width=np.abs(inv.apply(pose[:,14,:3]-pose[:,11,:3])[:,1])
  bad=(np.arange(len(pose))>=15)&((angle>lim['thigh_spread_degrees']+.002)|(width>lim['feet_separation_m']+.00002))
  assert np.all(data[bad,0]==1),'Lateral violation was not a true failure'
  rows.append(dict(world=row['world'],perturbed=row['perturbed_row'],ticks=len(pose)-1,lateral_failures=int(bad.sum())))
print(json.dumps(dict(status=s,resume=resume,backup=b,replay_rows=rows,verified=True)))
'''.replace('NAME',repr(a['run'])).replace('LIMITS',repr(p['settings']))
    # NumPy/SciPy verification uses the installed training environment.
    result=json.loads(cloud.ssh(R+'/venv/bin/python -c '+shlex.quote(code),timeout=90))
    old=json.loads((OUT/'verification.json').read_text()) if (OUT/'verification.json').exists() else None
    write('verification.json',result)
    if old and result['status']['iteration']>old['status']['iteration']:
        write('advancing-verified.json',dict(previous=old['status']['iteration'],current=result['status']['iteration'],verified=True))
    print(json.dumps(dict(iteration=result['status']['iteration'],backup_verified=True,replay_rows=len(result['replay_rows']),advancing=bool(old and result['status']['iteration']>old['status']['iteration']))))

def release():
    assert json.loads((OUT/'advancing-verified.json').read_text())['verified']
    from extend_runtime import extend
    extend(until_stopped=True)
    write('released.json',dict(until_stopped=True,time=time.time(),pod=cloud.state()['pod_id']))

def observe():
    import shutil
    a=json.loads((OUT/'active_run.json').read_text());name=a['run']
    assert not (OUT/'observers.json').exists(),'Reconcile existing observers'
    shutil.copy2(ROOT/'Saved/MimicKitEquipment/geometry.json',OUT/'geometry.json')
    source=Path('C:/Users/singerie/Documents/Cursor/stepper/training/runs')/('mimickit_'+name)
    stamp=datetime.strptime(name[:15],'%Y%m%d_%H%M%S').strftime('%Y-%m-%d_%H-%M-%S')
    manifest=dict(output=str(ROOT/'Saved/MimicKit/TensorBoardRuns'),owner_run=name,
       runtime_control=dict(path=str(OUT/'runtime_control.json'),pod_id=cloud.state()['pod_id']),
       runs=[dict(name=stamp+'_getup_lateral5_1024',objective='uefn_omni_absolute_walk',sources=[str(source)])])
    path=OUT/(name+'-dashboard.json');write(path.name,manifest);receipt={}
    for kind,args in [('bridge',['--name',name]),('dashboard',[str(path)])]:
        with (OUT/(kind+'.log')).open('ab') as log:
            proc=subprocess.Popen([sys.executable,str(ROOT/'Labs/MimicKitTraining'/(kind+'.py'))]+args,
                 stdout=log,stderr=log,stdin=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW)
        receipt[kind]=proc.pid
    write('observers.json',dict(run=name,**receipt));print(json.dumps(receipt))

if __name__=='__main__':globals()[sys.argv[1]]()
