"""Remove head-floor termination and resume latest checkpoint; no local ML."""
import base64
import gzip
import json
import shlex
import shutil
import sys
import time
import zipfile
import deploy_slow_policy as d

D=d.OUT/'balanced-mse-20261107'
R='/workspace/mimickit_trial'


def remote(code, timeout=60, venv=False):
    return d.cloud.ssh((R+'/venv/bin/python' if venv else 'python')+' -c '+shlex.quote(code),timeout=timeout)


def launch():
    reports=json.loads(remote("import json;from pathlib import Path;p=Path('/workspace/mimickit_trial/balanced-mse-20261107');print(json.dumps({n:json.loads((p/(n+'.json')).read_text()) for n in ['cpu-tests','migration-tests','gpu-tests']}))"))
    assert all(v['passed'] for v in reports.values())
    assert reports['gpu-tests']['worlds']==2048 and reports['gpu-tests']['resumed_updates']==2
    for name,report in reports.items():d.write(D/(name+'.json'),report)
    d.write(d.OUT/'preflight.json',reports['gpu-tests'])
    control=json.loads((d.OUT/'runtime_control.json').read_text())
    assert control['setup_watchdog'] and control['hard_stop_unix']-time.time()>180
    inv={p.relative_to(d.P).as_posix():d.sha(p) for p in d.P.rglob('*') if p.is_file() and '__pycache__' not in p.parts and p.suffix!='.pyc' and p.name!='source-inventory.json'}
    (d.P/'source-inventory.json').write_bytes(json.dumps(inv,indent=2).encode())
    # Identical deterministic archive on both sides: no archive download/upload.
    with zipfile.ZipFile(D/'source.zip','w') as z:
        for name in sorted([*inv,'source-inventory.json']):
            info=zipfile.ZipInfo(name,(2026,1,1,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED
            info.create_system=3;info.external_attr=0o100644<<16
            z.writestr(info,(d.P/name).read_bytes())
    expected=d.sha(D/'source.zip')
    encoded=base64.b64encode(gzip.compress(json.dumps(inv).encode())).decode()
    code='''import json,gzip,base64,hashlib,zipfile,boto3
from pathlib import Path
r=Path('/workspace/mimickit_trial');p=r/'progress-preflight/package'
inv=json.loads(gzip.decompress(base64.b64decode(ENCODED)))
for n,h in inv.items():assert hashlib.sha256((p/n).read_bytes()).hexdigest()==h,n
(p/'source-inventory.json').write_text(json.dumps(inv,indent=2))
zp=r/'hand100-source.zip'
with zipfile.ZipFile(zp,'w') as z:
 for name in sorted([*inv,'source-inventory.json']):
  info=zipfile.ZipInfo(name,(2026,1,1,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED
  info.create_system=3;info.external_attr=0o100644<<16
  z.writestr(info,(p/name).read_bytes())
body=zp.read_bytes();sha=hashlib.sha256(body).hexdigest();assert sha==EXPECTED
key='mimickit/pipeline_20261014/slowloco/source_'+sha[:12]+'.zip'
c=json.loads((r/'private.json').read_text());client=boto3.client('s3',**c['s3'])
client.put_object(Bucket='aj7d2jzwuq',Key=key,Body=body)
assert hashlib.sha256(client.get_object(Bucket='aj7d2jzwuq',Key=key)['Body'].read()).hexdigest()==sha
zipfile.ZipFile(zp).extractall(r)
print(json.dumps(dict(key=key,sha256=sha,bytes=len(body),verified=True)))
'''.replace('ENCODED',repr(encoded)).replace('EXPECTED',repr(expected))
    receipt=json.loads(remote(code,120,True))
    shutil.copy2(D/'source.zip',d.OUT/'source.zip')
    d.write(d.OUT/'source-receipt.json',receipt);d.write(D/'source-receipt.json',receipt)
    cp=json.loads((D/'resume-checkpoint.json').read_text())
    assert cp['verified'] and cp['iteration'] >= 35483
    d.launch(cp['path'],8,'crawl_balancedmse',replay_interval_seconds=600)
    shutil.copy2(d.OUT/'active_run.json',D/'launched-run.json');d.observe()


def audit():
    a=json.loads((d.OUT/'active_run.json').read_text());assert 'balancedmse' in a['run']
    code="""import json,time;from pathlib import Path
p=Path('/workspace/mimickit_trial/runs')/NAME
def read(n):return json.loads((p/n).read_text()) if (p/n).exists() else None
s=read('status.json')
print(json.dumps(dict(run=NAME,checked_unix=time.time(),status={k:s.get(k) for k in ['state','iteration','samples','updated_unix','worlds']} if s else None,backup=read('backup_status.json'),failure=read('failure.json'),resume=read('resume.json'),replay=(p/'replay.npz').exists())))
""".replace('NAME',repr(a['run']))
    result=json.loads(remote(code));d.write(D/'runtime-audit.json',result)
    assert not result['failure'],result['failure']
    path=D/'advancing-statuses.json';history=json.loads(path.read_text()) if path.exists() else []
    if result['status'] and (not history or result['status']['samples']>history[-1]['samples']):
        history.append(result['status']);d.write(path,history)
    print(json.dumps(dict(status=result['status'],replay=result['replay'],backup=bool(result['backup']),advancing_statuses=len(history))))
    return result


def verify():
    live=audit();history=json.loads((D/'advancing-statuses.json').read_text())
    assert len(history)>=2 and history[-1]['samples']>history[0]['samples']
    assert live['status']['state']=='training' and time.time()-live['status']['updated_unix']<180
    code='''import json,hashlib,sys,torch,numpy as np,boto3,time,yaml
from pathlib import Path
torch.set_num_threads(1)
r=Path('/workspace/mimickit_trial');p=r/'runs'/NAME
sys.path[:0]=[str(r/'pipeline'),str(r/'MimicKit/mimickit'),str(r/'progress-preflight')]
for n,h in json.loads((r/'source-inventory.json').read_text()).items():assert hashlib.sha256((r/n).read_bytes()).hexdigest()==h,n
from verify_disabled_replay import verify
checked=verify(p/'replay.npz')
resume=json.loads((p/'resume.json').read_text());assert resume['optimizer_restored'] and resume['normalizer_restored']
assert resume['iteration_offset']==EXPECTED_OFFSET
model=torch.load(p/'model.pt',weights_only=True,map_location='cpu')
assert model['_model._actor_layers.0.weight'].shape==(1024,160)
assert model['_model._critic_layers.0.weight'].shape==(1024,169)
with np.load(p/'replay.npz',allow_pickle=False) as z:
 rows=json.loads(str(z['metadata']))['replay_rows'];assert len(rows)==8
 cal=yaml.safe_load((r/'prepared/env_config.yaml').read_text())['slow_loco_balanced_mse']['calibration']
 assert yaml.safe_load((r/'prepared/agent_config.yaml').read_text())['auto_phase_weight']==0.
 for row in rows:
  assert all(np.isclose(row['loss_weights'][k],v,rtol=1e-6) for k,v in cal['weights'].items())
  assert row['initialization_type']=='reference_motion'
  assert row['end_state_bank_index'] is None and row['end_state_start_fraction']==0
  assert abs(row['row_target_radii_m']['right_hand']-.2)<1e-6 and abs(row['row_target_radii_m']['left_hand']-.2)<1e-6
  assert row['pelvis_reset_every_ticks']==0
  assert row['pelvis_box']['size_m']==[.4,.4,2.]
  point=next(pt for pt in row['target_deviation']['points'] if pt['body']=='pelvis')
  assert point['shape']=='box' and point['half_extents_m']==[.2,.2,1.]
  assert row['crawl_hands_air_termination']['clearance_m']==.02
  assert row['crawl_hands_air_termination']['warmup_ticks']==20
  assert not row['crawl_pelvis_head_termination']['enabled']
  assert not any(row['frame_crawl_posture_terminated'])
  assert not row['crawl_head_floor_termination']['enabled']
  assert not any(row['frame_head_floor_terminated'])
  assert not row['hand_forward_loss']['enabled']
  assert 'hand_forward' not in row['loss_term_names']
  assert row['crawl_jiggle_penalty']['enabled'] is False
  assert row['hand_rotation_termination']['limit_degrees']==50
  assert row['hand_rotation_termination']['warmup_ticks']==20
  assert row['hand_forward_loss']['termination_grace_ticks']==20
  assert row['mse_only'] and not row['crawl_forward_reward']['enabled']
  assert not any(row['frame_crawl_forward_reward'])
  assert row['loco_failure_penalty']==500 and row['disabled_limb_code']==12
  assert row['loss_weights']['auto_phase']==0.
  assert row['actor_inputs']==160 and len(row['critic_context'])==9
budget=json.loads((p/'evaluation_budget.json').read_text());assert budget['target_fraction']==.02
launch=json.loads((r/(NAME+'-launch.json')).read_text());cmd=launch['command']
assert cmd[cmd.index('--replay-interval-seconds')+1]=='600'
for k in ('pid','exit_guard_pid'):assert NAME.encode() in (Path('/proc')/str(launch[k])/'cmdline').read_bytes()
assert not (p/'failure.json').exists() and not (p/'backup_errors.json').exists() and not (p/'finished.json').exists()
b=json.loads((p/'backup_status.json').read_text());c=json.loads((r/'private.json').read_text())
stream=boto3.client('s3',**c['s3']).get_object(Bucket='aj7d2jzwuq',Key=b['key'])['Body'];h=hashlib.sha256()
for block in iter(lambda:stream.read(1024*1024),b''):h.update(block)
stream.close();assert h.hexdigest()==b['sha256']
print(json.dumps(dict(passed=True,run=NAME,replay=checked,backup=b,resume=resume,budget=budget,model_actor_inputs=160,model_critic_inputs=169,persistent_hash_verified=True)))
'''.replace('NAME',repr(live['run'])).replace('EXPECTED_OFFSET',str(json.loads((D/'resume-checkpoint.json').read_text())['iteration']+1))
    result=json.loads(remote(code,120,True));d.write(D/'production-verified.json',result)
    control=dict(pod_id=d.cloud.state()['pod_id'],hard_stop_unix=d.FAR,until_stopped=True,setup_watchdog=False)
    remote("import json;from pathlib import Path;Path('/workspace/mimickit_trial/runtime_control.json').write_text(json.dumps("+repr(control)+"));print('Verified; running until stopped')")
    d.write(d.OUT/'runtime_control.json',control)
    a=json.loads((d.OUT/'active_run.json').read_text());a['state']='running_verified';d.write(d.OUT/'active_run.json',a)
    s=d.cloud.state();s.update(until_stopped=True,hard_stop_unix=d.FAR);d.cloud.save(s)
    d.write(D/'verified.json',dict(passed=True,run=live['run'],status=history[-1],persistent_backup_verified=True,until_stopped=True))
    print(json.dumps(dict(verified=True,run=live['run'],iteration=history[-1]['iteration'])))


if __name__=='__main__':globals()[sys.argv[1]]()
