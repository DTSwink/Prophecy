"""Deploy the validated motor integration fix to the stopped recovery trainer only."""
import json,hashlib,zipfile,time
from pathlib import Path
import operate_shared60 as o
from backup import verified_readback
s=o.state('getup');p=s/'package';plan=o.plan('getup');r=plan['root']
report=json.loads(o.remote(f"from pathlib import Path;print(Path('{r}/candidate-passed.json').read_text())"))
assert report['passed'] and report['worlds']==1024 and len(report['discarded_updates'])>=250
assert report['tests']['native_gain_adjustment']['scale']==1.
sha='983680ee5ce81d7c557e5f65543cdf9072a809f53b52868aa1f5f523a6445a86'
assert report['checkpoint_sha256']==sha
oldactive=json.loads((s/'active_run.json').read_text())
assert o.remote(f"from pathlib import Path;print(Path('/proc/{oldactive['pid']}').exists())").strip()=='False'
old=json.loads((p/'source-inventory.json').read_text())
inv={f.relative_to(p).as_posix():hashlib.sha256(f.read_bytes()).hexdigest() for f in p.rglob('*') if f.is_file() and '__pycache__' not in f.parts and f.name!='source-inventory.json'}
(p/'source-inventory.json').write_text(json.dumps(inv,indent=2))
changed=[n for n,d in inv.items() if old.get(n)!=d]+['source-inventory.json']
assert set(changed)==set(['pipeline/native_uefn_engine.py','pipeline/native_bounded_motors.py','pipeline/train.py','prepared/engine_config.yaml','source-inventory.json']),changed
archive=s/'bounded-motor-fix-overlay.zip'
with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as z:
 for n in changed:z.write(p/n,n)
digest=hashlib.sha256(archive.read_bytes()).hexdigest();key='mimickit/shared60_20261109/getup_bounded_'+digest[:12]+'.zip'
c=o.cloud.s3();c.upload_file(str(archive),o.cloud.rp.VOLUME_ID,key);verified_readback(c,o.cloud.rp.VOLUME_ID,key,digest)
plan['source_overlays'].append(dict(local=str(archive),key=key,sha256=digest,changed=changed))
plan.update(velocity_gain_scale=1.,bounded_implicit_motors=True,timestep_safe_solref=True,
 checkpoint=dict(local=str(s/'checkpoint_0162061.zip'),sha256=sha,key='mimickit/pipeline_20261014/runs/20261109_050957_getup60_gain0125_lateral5_1024/checkpoint_0162061.zip'))
assert hashlib.sha256(Path(plan['checkpoint']['local']).read_bytes()).hexdigest()==sha
o.cloud.rp.scp(o.cloud.state()['connection'],archive,r+'/bounded-motor-fix.zip',timeout=30)
code='''import json,hashlib,zipfile,shutil
from pathlib import Path
r=Path(ROOT)
assert not Path('/proc/'+str(OLDPID)).exists()
assert hashlib.sha256((r/'bounded-motor-fix.zip').read_bytes()).hexdigest()==SHA
with zipfile.ZipFile(r/'bounded-motor-fix.zip') as z:
 assert z.testzip() is None and set(z.namelist())==set(CHANGED)
 z.extractall(r)
for n,d in json.loads((r/'source-inventory.json').read_text()).items():assert hashlib.sha256((r/n).read_bytes()).hexdigest()==d,n
assert hashlib.sha256((r/'diagnostic-resume.zip').read_bytes()).hexdigest()==PLAN['checkpoint']['sha256']
shutil.copy2(r/'diagnostic-resume.zip',r/'resume.zip')
report=json.loads((r/'candidate-passed.json').read_text());report['source_inventory_sha256']=hashlib.sha256((r/'source-inventory.json').read_bytes()).hexdigest();report['profile']='native_bounded_implicit_safe_solref'
(r/'preflight.json').write_text(json.dumps(report,indent=2));(r/'download-plan.json').write_text(json.dumps(PLAN))
print('Verified recovery-only deployment')
'''.replace('ROOT',repr(r)).replace('OLDPID',repr(oldactive['pid'])).replace('SHA',repr(digest)).replace('CHANGED',repr(changed)).replace('PLAN',repr(plan))
print(o.remote(code,60));o.save('getup','plan.json',plan)
history=s/'history'/oldactive['run'];history.mkdir(parents=True,exist_ok=True)
for name in ('active_run.json','observer.json','production-verified.json','preflight.json'):
 f=s/name
 if f.exists():f.replace(history/name)
o.save('getup','integration-validation.json',report)
print('Ready to launch from locally and persistently verified 162061')
