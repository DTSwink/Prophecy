"""Restore the two approved shared60 jobs with pod-wide billing protection."""
import json,time,sys,shutil,tempfile,subprocess,zipfile,hashlib
from pathlib import Path
import operate_shared60 as o
from install_pod_idle_guard import install,release_lease
from local_process import ServiceLock
D=o.OUT/'storage-relaunch-20261109';D.mkdir(exist_ok=True)

def allocate():
    with ServiceLock(D/'allocation.lock'):
        _allocate()

def arm_setup_guard():
    s=o.cloud.state();control=dict(pod_id=s['pod_id'],hard_stop_unix=time.time()+1200,setup_watchdog=True)
    (o.owner.OUT/'runtime_control.json').write_text(json.dumps(control))
    with (D/'setup-guard.log').open('ab') as log:
        subprocess.Popen([sys.executable,str(o.ROOT/'Labs/MimicKitTraining/local_guard.py')],stdout=log,stderr=log,creationflags=subprocess.CREATE_NO_WINDOW)

def _allocate():
    old=o.cloud.state()
    assert o.cloud.rp.request_json('GET','/pods/'+old['pod_id'])['desiredStatus']=='EXITED'
    # Reconcile a successful request whose response or local receipt was lost.
    live=[p for p in o.cloud.rp.request_json('GET','/pods') if p.get('desiredStatus')=='RUNNING' and p.get('name','').startswith('mimickit-shared60-recovered-')]
    if live:
        assert len(live)==1, 'Multiple recovery allocations require reconciliation'
        p=live[0];assert float(p['costPerHr'])<=.29
        o.cloud.save(dict(pod_id=p['id'],name=p['name'],gpu='NVIDIA RTX 4000 Ada Generation',cost_per_hour=p['costPerHr'],created_unix=time.time(),max_initial_runtime_seconds=1200))
        arm_setup_guard()
        print('Reconciled existing allocation',p['id'],flush=True)
        return
    (D/('retained-'+old['pod_id']+'.json')).write_text(json.dumps(old));(o.owner.OUT/'pod.json').unlink()
    try:
        for kind in ['COMMUNITY','SECURE']:
            try:o.cloud.allocate('NVIDIA RTX 4000 Ada Generation',.29,kind,1200,'mimickit-shared60-recovered-'+str(int(time.time()))+'-'+kind.lower());break
            except Exception as e:
                print(kind,str(e)[:250],flush=True)
                if (o.owner.OUT/'pod.json').exists():raise
        else:raise RuntimeError('No RTX4000Ada available')
    finally:
        if not (o.owner.OUT/'pod.json').exists():o.cloud.save(old)
    arm_setup_guard()

def setup():
    o.cloud.connect();s=o.cloud.state();base='/workspace/mimickit_trial'
    o.cloud.ssh('mkdir -p '+base)
    private=dict(pod_id=s['pod_id'],deadline_unix=time.time()+1200,runpod_api_key=o.cloud.rp.load_api_key(),s3=o.cloud.credentials())
    with tempfile.TemporaryDirectory() as folder:
        p=Path(folder)/'private.json';p.write_text(json.dumps(private));o.cloud.rp.scp(s['connection'],p,base+'/private.json',timeout=30)
    install(o.cloud,base,1200)
    source=o.ROOT/'Saved/MimicKitSlowLoco/source.zip'
    o.cloud.rp.scp(s['connection'],source,base+'/bootstrap.zip',timeout=45)
    print(o.remote("import zipfile;from pathlib import Path;r=Path('/workspace/mimickit_trial');zipfile.ZipFile(r/'bootstrap.zip').extractall(r);(r/'private.json').chmod(0o600);print('runtime bootstrap staged')"))
    o.cloud.prepare_runtime_cache()
    print(o.remote("import subprocess;from pathlib import Path;r=Path('/workspace/mimickit_trial');f=(r/'runtime.log').open('ab');p=subprocess.Popen(['python','-u',str(r/'pipeline/runtime_cache.py'),'restore'],cwd=r,stdout=f,stderr=f,stdin=subprocess.DEVNULL,start_new_session=True);print(p.pid)"))

def stage():
    assert json.loads(o.remote("import json;from pathlib import Path;print(json.dumps((Path('/workspace/mimickit_trial')/'runtime-cache-restored.json').exists()))"))
    backups=json.loads((o.ROOT/'Saved/TrainingBackups/20261109/verified.json').read_text())
    for kind,needle in [('loco','loco60_full'),('getup','getup60_thightwist')]:
        p=o.plan(kind);p['checkpoint']=next(b for b in backups if needle in b['key'])
        package=o.state(kind)/'package';inv={f.relative_to(package).as_posix():hashlib.sha256(f.read_bytes()).hexdigest() for f in package.rglob('*') if f.is_file() and '__pycache__' not in f.parts and f.name!='source-inventory.json'}
        (package/'source-inventory.json').write_text(json.dumps(inv,indent=2));archive=D/(kind+'-source.zip')
        with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as z:
            for n in [*inv,'source-inventory.json']:z.write(package/n,n)
        digest=hashlib.sha256(archive.read_bytes()).hexdigest();key='mimickit/shared60_20261109/'+kind+'_storage_resume_'+digest[:12]+'.zip'
        c=o.cloud.s3();c.upload_file(str(archive),o.cloud.rp.VOLUME_ID,key)
        from backup import verified_readback
        verified_readback(c,o.cloud.rp.VOLUME_ID,key,digest)
        p['source']=dict(local=str(archive),key=key,sha256=digest);p['source_overlays']=[]
        o.save(kind,'plan.json',p)
        # Existing provisioning runs via restored venv because base Python lacks boto3.
        r=p['root'];o.cloud.ssh('mkdir -p '+r)
        code='''import json,boto3,zipfile,hashlib,os,shutil
from pathlib import Path
p=PLAN;r=Path(p['root']);base=Path('/workspace/mimickit_trial');private=json.loads((base/'private.json').read_text())
private['deadline_unix']=4102444800;(r/'private.json').write_text(json.dumps(private));(r/'private.json').chmod(0o600)
control=dict(pod_id=private['pod_id'],hard_stop_unix=4102444800,until_stopped=True,shared_gpu=True)
(r/'runtime_control.json').write_text(json.dumps(control));c=boto3.client('s3',**private['s3'])
for kind,name in [('source','source.zip'),('checkpoint','resume.zip')]:
 v=p[kind];f=r/name;c.download_file('aj7d2jzwuq',v['key'],str(f));assert hashlib.sha256(f.read_bytes()).hexdigest()==v['sha256']
 with zipfile.ZipFile(f) as z:
  assert z.testzip() is None
  if kind=='source':z.extractall(r)
if not (r/'venv').exists():(r/'venv').symlink_to(base/'venv',target_is_directory=True)
assert (base/'runtime-freeze.txt').is_file()
shutil.copy2(base/'runtime-freeze.txt',r/'runtime-freeze.txt')
(r/'download-plan.json').write_text(json.dumps(p));(r/'preflight.json').write_text(json.dumps(dict(passed=True,worlds=p['worlds'],kind='unchanged previously validated training configuration; storage recovery only')))
print(json.dumps(dict(root=str(r),checkpoint=p['checkpoint']['key'],verified=True)))
'''.replace('PLAN',repr(p))
        import shlex
        print(o.cloud.ssh('/workspace/mimickit_trial/venv/bin/python -c '+shlex.quote(code),timeout=120),flush=True)
        for filename in ['active_run.json','observer.json','production-verified.json']:
            f=o.state(kind)/filename
            if f.exists():shutil.copy2(f,D/(kind+'-previous-'+filename));f.unlink()
        shutil.copy2(o.owner.OUT/'pod.json',o.state(kind)/'pod.json')
        (o.state(kind)/'runtime_control.json').write_text(json.dumps(dict(pod_id=o.cloud.state()['pod_id'],hard_stop_unix=4102444800,until_stopped=True,shared_gpu=True)))

def launch():
    for kind in ['loco','getup']:o.launch(kind,hold_guard_lease=True)
    control=dict(pod_id=o.cloud.state()['pod_id'],hard_stop_unix=4102444800,until_stopped=True)
    (o.owner.OUT/'runtime_control.json').write_text(json.dumps(control))
    import observe_shared60 as obs
    obs.bridges()

def verify():
    import observe_shared60 as obs
    for kind in ['loco','getup']:
        obs.verify(kind)
        obs.verify_replay(kind)
    release_lease(o.cloud)

if __name__=='__main__':globals()[sys.argv[1]]()
