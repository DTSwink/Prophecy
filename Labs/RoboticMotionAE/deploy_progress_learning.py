"""Retained-pod progress fixes; bounded, checkpoint-preserving deployment."""
import sys,json,shutil,zipfile,shlex,time,base64,gzip,hashlib
from pathlib import Path
import deploy_crawl_jiggle as j
d=j.d; D=d.OUT/'progress-fixes-20261105';R=j.R
j.D=D;j.c.D=D;j.x.D=D

def upload():
    with zipfile.ZipFile(D/'preflight.zip','w',zipfile.ZIP_DEFLATED) as z:
        for f in d.P.rglob('*'):
            if f.is_file() and '__pycache__' not in f.parts and f.suffix!='.pyc':
                z.write(f,'package/'+f.relative_to(d.P).as_posix())
        for n in ('test_progress_learning_remote.py','verify_disabled_replay.py'):
            z.write(d.ROOT/'Labs/RoboticMotionAE'/n,n)
    key='mimickit/pipeline_20261014/slowloco/progress-preflight-'+d.sha(D/'preflight.zip')[:12]+'.zip'
    client=d.cloud.s3()
    try:client.head_object(Bucket=d.cloud.rp.VOLUME_ID,Key=key)
    except Exception:client.put_object(Bucket=d.cloud.rp.VOLUME_ID,Key=key,Body=(D/'preflight.zip').read_bytes())
    print(d.cloud.ssh(R+'/venv/bin/python -c '+shlex.quote("import boto3,json;from pathlib import Path;r=Path('/workspace/mimickit_trial');c=json.loads((r/'private.json').read_text());boto3.client('s3',**c['s3']).download_file('aj7d2jzwuq',"+repr(key)+",str(r/'progress-preflight.zip'));print('preflight downloaded')"),timeout=120))
    a=json.loads((D/'previous-run.json').read_text())
    code="""import json,zipfile,hashlib
from pathlib import Path
r=Path('/workspace/mimickit_trial');b=r/'progress-preflight';b.mkdir(exist_ok=True)
assert hashlib.sha256((r/'progress-preflight.zip').read_bytes()).hexdigest()==SHA
zipfile.ZipFile(r/'progress-preflight.zip').extractall(b)
p=r/'runs'/NAME;bk=json.loads((p/'backup_status.json').read_text());cp=p/bk['key'].split('/')[-1]
assert hashlib.sha256(cp.read_bytes()).hexdigest()==bk['sha256']
(b/'checkpoint.json').write_text(json.dumps(dict(path=str(cp),sha256=bk['sha256'])))
print(cp.name)
""".replace('SHA',repr(d.sha(D/'preflight.zip'))).replace('NAME',repr(a['run']))
    print(j.remote(code))

def cpu():
    cmd='cd '+R+'/progress-preflight; OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 nice -n 10 ../venv/bin/python -u test_progress_learning_remote.py cpu'
    print(d.cloud.ssh(cmd,timeout=120))
    d.write(D/'cpu-tests.json',json.loads(j.remote("from pathlib import Path;print(Path('/workspace/mimickit_trial/progress-preflight/cpu-tests.json').read_text())")))

def stop():
    assert json.loads((D/'cpu-tests.json').read_text())['passed']
    # Staged is an owned setup receipt; source is installed only after GPU pass.
    d.write(D/'staged.json',dict(preflight_only=True,installed=False))
    j.stop()

def preserve():
    old=j.c.P
    try:
        j.c.P=D/'before'
        info=j.c.preserve()
    finally:j.c.P=old
    print(j.remote("import json;from pathlib import Path;Path('/workspace/mimickit_trial/progress-preflight/checkpoint.json').write_text(json.dumps("+repr(dict(path=info['path'],sha256=info['backup']['sha256']))+"));print('Latest checkpoint pinned for actual resumed preflight')"))

def gpu():
    cmd='cd '+R+'/progress-preflight; OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 timeout 600s ../venv/bin/python -u test_progress_learning_remote.py gpu > gpu.log 2>&1'
    try:d.cloud.ssh(cmd,timeout=630)
    except Exception:
        print(j.remote("from pathlib import Path;print(Path('/workspace/mimickit_trial/progress-preflight/gpu.log').read_text()[-6500:])"));raise
    report=json.loads(j.remote("from pathlib import Path;print(Path('/workspace/mimickit_trial/progress-preflight/gpu-tests.json').read_text())"))
    assert report['passed'] and report['worlds']==2048
    d.write(D/'gpu-tests.json',report);d.write(D/'preflight-verified.json',report);d.write(d.OUT/'preflight.json',report)
    print(json.dumps({k:report[k] for k in ('passed','worlds','resumed_updates','evaluation_cost_seconds','evaluation_fraction_per_600s')}))

def launch(label='progress_critic_masked'):
    assert json.loads((D/'gpu-tests.json').read_text())['passed']
    # Build on the pod after matching EVERY file against local source hashes.
    # Avoid uploading the same multi-MB package again over the laptop uplink.
    inv={f.relative_to(d.P).as_posix():d.sha(f) for f in d.P.rglob('*') if f.is_file() and '__pycache__' not in f.parts and f.suffix!='.pyc' and f.name!='source-inventory.json'}
    encoded=base64.b64encode(gzip.compress(json.dumps(inv).encode())).decode()
    code="""import json,gzip,base64,hashlib,zipfile,boto3
from pathlib import Path
r=Path('/workspace/mimickit_trial');p=r/'progress-preflight/package'
inv=json.loads(gzip.decompress(base64.b64decode(ENCODED)))
for n,h in inv.items():assert hashlib.sha256((p/n).read_bytes()).hexdigest()==h,n
(p/'source-inventory.json').write_text(json.dumps(inv,indent=2))
zp=r/'contact-source.zip'
with zipfile.ZipFile(zp,'w',zipfile.ZIP_DEFLATED) as z:
 for n in inv:z.write(p/n,n)
 z.write(p/'source-inventory.json','source-inventory.json')
body=zp.read_bytes();sha=hashlib.sha256(body).hexdigest();key='mimickit/pipeline_20261014/slowloco/source_'+sha[:12]+'.zip'
c=json.loads((r/'private.json').read_text());client=boto3.client('s3',**c['s3'])
client.put_object(Bucket='aj7d2jzwuq',Key=key,Body=body)
assert hashlib.sha256(client.get_object(Bucket='aj7d2jzwuq',Key=key)['Body'].read()).hexdigest()==sha
zipfile.ZipFile(zp).extractall(r)
print(json.dumps(dict(key=key,sha256=sha,bytes=len(body),verified=True)))
""".replace('ENCODED',repr(encoded))
    receipt=json.loads(d.cloud.ssh(R+'/venv/bin/python -c '+shlex.quote(code),timeout=120))
    d.write(d.P/'source-inventory.json',inv);d.write(d.OUT/'source-receipt.json',receipt);d.write(D/'source-receipt.json',receipt)
    d.write(D/'staged.json',dict(source_sha256=receipt['sha256'],remote_file_hashes_matched=True))
    stream=d.cloud.s3().get_object(Bucket=d.cloud.rp.VOLUME_ID,Key=receipt['key'])['Body']
    with (d.OUT/'source.zip').open('wb') as f:
        for block in iter(lambda:stream.read(1024*1024),b''):f.write(block)
    stream.close();assert d.sha(d.OUT/'source.zip')==receipt['sha256']
    control=dict(pod_id=d.cloud.state()['pod_id'],hard_stop_unix=time.time()+1200,setup_watchdog=True,until_stopped=False)
    d.write(d.OUT/'runtime_control.json',control)
    print(j.remote("import json;from pathlib import Path;Path('/workspace/mimickit_trial/runtime_control.json').write_text(json.dumps("+repr(control)+"));print('Bounded production launch watchdog armed')"))
    cp=json.loads((D/'resume-checkpoint.json').read_text())['path']
    d.launch(cp,8,label,replay_interval_seconds=600)
    shutil.copy2(d.OUT/'active_run.json',D/'launched-run.json');d.observe()

def audit():return j.c.audit()

def verify():
    live=audit()
    history=json.loads((D/'advancing-statuses.json').read_text())
    assert len(history)>=2 and history[-1]['samples']>history[0]['samples']
    name=json.loads((d.OUT/'active_run.json').read_text())['run']
    code="""import json,hashlib,sys,torch,numpy as np
from pathlib import Path
torch.set_num_threads(1)
r=Path('/workspace/mimickit_trial');p=r/'runs'/NAME
sys.path[:0]=[str(r/'pipeline'),str(r/'MimicKit/mimickit'),str(r/'progress-preflight')]
from verify_disabled_replay import verify
assert all(hashlib.sha256((r/n).read_bytes()).hexdigest()==h for n,h in json.loads((r/'source-inventory.json').read_text()).items())
from progress_policy import replay_budget_ready
assert not replay_budget_ready(600,13,13,1)
assert not replay_budget_ready(1000,13,13,1)
assert replay_budget_ready(1400,13,13,1)
check=verify(p/'replay.npz')
resume=json.loads((p/'resume.json').read_text())
assert resume['optimizer_restored'] and resume['normalizer_restored']
assert resume['critic_context_columns_added'] in (0,9)
m=torch.load(p/'model.pt',weights_only=True,map_location='cpu')
assert m['_model._actor_layers.0.weight'].shape==(1024,160)
assert m['_model._critic_layers.0.weight'].shape==(1024,169)
columns=m['_model._critic_layers.0.weight'][:,160:];assert columns.abs().max()>0
with np.load(p/'replay.npz',allow_pickle=False) as z:
 rows=json.loads(str(z['metadata']))['replay_rows']
 assert len(rows)==8 and sum(row['initialization_type']=='rollout_end' for row in rows)==7
 for row in rows:
  assert row['actor_inputs']==160 and len(row['critic_context'])==9
  assert row['crawl_forward_reward']['form']=='signed_net_progress' and row['crawl_forward_reward']['pose_weight']==.1
  assert row['loco_failure_penalty']==500 and row['disabled_limb_code']==12
  assert row['evaluation_mode']=='frozen_policy_concurrent_8_worlds'
b=json.loads((p/'evaluation_budget.json').read_text())
cost=b['host_seconds']+b['gpu_seconds']+b['reserved_capacity_seconds']
assert b['completed_captures']==1 and not b['active'],(cost,b)
assert b['budget_admission']=='reserve_next_capture' and b['target_fraction']==.02
assert b['next_capture_reserve_seconds']>=max(15.,1.15*cost)-1e-5
assert abs(b['next_capture_credit_at_wall_seconds']-(cost+b['next_capture_reserve_seconds'])/.02)<1e-4
assert not replay_budget_ready(b['wall_seconds'],cost,b['peak_capture_seconds'],1),b
print(json.dumps(dict(passed=True,run=NAME,critic_context_weight_max=float(columns.abs().max()),
 replay=check,production_capture_cost_seconds=cost,production_fraction_per_600_seconds=cost/600,
 budget=b,budget_guard_verified=True,resume=resume)))
""".replace('NAME',repr(name))
    result=json.loads(d.cloud.ssh(R+'/venv/bin/python -c '+shlex.quote(code),timeout=60))
    d.write(D/'production-verified.json',result)
    d.verify()
    d.write(D/'verified.json',dict(passed=True,run=name,status=history[-1],persistent_backup_verified=True,
        until_stopped=True,production_capture_cost_seconds=result['production_capture_cost_seconds'],
        evaluation_budget_per_600_seconds=result['production_fraction_per_600_seconds']))
    print(json.dumps({k:result[k] for k in ('passed','run','production_capture_cost_seconds','production_fraction_per_600_seconds')}))

if __name__=='__main__':globals()[sys.argv[1]]()
