"""Explicitly authorized one-pod replacement; keeps stopped original disk."""
import json,sys,time,shutil,subprocess
from pathlib import Path
import deploy_limp_perturbations as x
d=x.d; OUT=d.OUT; D=x.D

def allocate():
    pods=d.cloud.rp.request_json('GET','/pods')
    original=next(p for p in pods if p['id']=='6rizfvjruhfird')
    assert original['desiredStatus']=='EXITED'
    assert not [p for p in pods if p.get('name','').startswith('mimickit-limp-perturbations-20261108')], 'Reconcile replacement first'
    current=d.cloud.state();assert current['pod_id']==original['id']
    archive=D/'stopped-original';archive.mkdir(exist_ok=True)
    for name in ('pod.json','runtime_control.json','guards.json','active_run.json','observers.json'):
        if (OUT/name).exists():shutil.copy2(OUT/name,archive/name)
    d.write(archive/'provider.json',{k:original.get(k) for k in ('id','name','desiredStatus','costPerHr')})
    # Package here is setup input only; production launch requires resumed preflight.
    inventory=d.P/'source-inventory.json'
    receipt=OUT/'source-receipt.json'
    bundled=False
    if inventory.exists() and receipt.exists() and (OUT/'source.zip').exists():
        saved=json.loads(receipt.read_text()); inv=json.loads(inventory.read_text())
        actual={p.relative_to(d.P).as_posix():d.sha(p) for p in d.P.rglob('*')
                if p.is_file() and '__pycache__' not in p.parts and p.suffix!='.pyc' and p.name!='source-inventory.json'}
        bundled=saved.get('verified') and saved['sha256']==d.sha(OUT/'source.zip') and inv==actual
    if not bundled:d.bundle()
    (OUT/'pod.json').unlink()
    errors=[]
    for kind in ('COMMUNITY','SECURE'):
        try:
            d.cloud.allocate('NVIDIA RTX 4000 Ada Generation',.28,kind,1200,'mimickit-limp-perturbations-20261108-'+kind.lower())
            break
        except Exception as e:
            errors.append(str(e));print(kind,str(e)[:300],flush=True)
            if (OUT/'pod.json').exists():raise
    else:
        shutil.copy2(archive/'pod.json',OUT/'pod.json')
        d.write(D/'replacement-unavailable.json',dict(time=time.time(),errors=errors))
        raise RuntimeError('No replacement capacity; original state restored')
    state=d.cloud.state()
    d.write(OUT/'runtime_control.json',dict(pod_id=state['pod_id'],hard_stop_unix=time.time()+1200,setup_watchdog=True))
    with (OUT/'local-guard.log').open('ab') as log:
        proc=subprocess.Popen([sys.executable,str(d.ROOT/'Labs/MimicKitTraining/local_guard.py')],stdout=log,stderr=log,creationflags=subprocess.CREATE_NO_WINDOW)
    d.write(OUT/'guards.json',dict(local_guard=proc.pid))
    d.write(D/'replacement-pod.json',state)

if __name__=="__main__":allocate()
