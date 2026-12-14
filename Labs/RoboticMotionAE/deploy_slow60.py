"""Deploy and verify the authorized slow-loco60Hz frequency-only continuation."""
import base64
import gzip
import json
import shlex
import shutil
import sys
import time
import zipfile
import deploy_slow_policy as d

D=d.OUT/'physics60-20261109'
R='/workspace/mimickit_trial'


def remote(code, timeout=60, venv=False):
    return d.cloud.ssh((R+'/venv/bin/python' if venv else 'python')+' -c '+shlex.quote(code),timeout=timeout)


def arm_verification():
    """Give production verification its own bounded window after preflight."""
    reports=json.loads(remote("import json;from pathlib import Path;p=Path('/workspace/mimickit_trial/physics60-20261109');print(json.dumps({n:json.loads((p/(n+'.json')).read_text()) for n in ['cpu-tests','migration-tests','gpu-tests']}))"))
    assert all(v['passed'] for v in reports.values())
    assert reports['gpu-tests']['worlds']==2048 and reports['gpu-tests']['resumed_updates']==20
    assert reports['gpu-tests']['friction_checks'] and reports['gpu-tests']['peak_dof_speed']<500
    cp=json.loads((D/'resume-checkpoint.json').read_text())
    assert reports['gpu-tests']['resume']['iteration_offset']==cp['iteration']+1
    assert not (D/'verification-window.json').exists(), 'Verification window already armed; reconcile instead of extending it'
    control=dict(pod_id=d.cloud.state()['pod_id'],hard_stop_unix=time.time()+1200,setup_watchdog=True,until_stopped=False)
    remote("import json;from pathlib import Path;Path('/workspace/mimickit_trial/runtime_control.json').write_text(json.dumps("+repr(control)+"));print('Twenty-minute production verification window armed')")
    d.write(d.OUT/'runtime_control.json',control);d.write(D/'verification-window.json',control)
    print('Production verification has twenty bounded minutes, including the trainer shutdown reserve')

def launch():
    reports=json.loads(remote("import json;from pathlib import Path;p=Path('/workspace/mimickit_trial/physics60-20261109');print(json.dumps({n:json.loads((p/(n+'.json')).read_text()) for n in ['cpu-tests','migration-tests','gpu-tests']}))"))
    assert all(v['passed'] for v in reports.values())
    assert reports['gpu-tests']['worlds']==2048 and reports['gpu-tests']['resumed_updates']==20
    assert reports['gpu-tests']['friction_checks'] and reports['gpu-tests']['peak_dof_speed']<500
    for name,report in reports.items():d.write(D/(name+'.json'),report)
    d.write(d.OUT/'preflight.json',reports['gpu-tests'])
    control=json.loads((d.OUT/'runtime_control.json').read_text())
    # Trainer reserves 165s before the pod deadline for final backup/shutdown.
    # Leave room for startup, two telemetry points and independent verification.
    assert control['setup_watchdog'] and control['hard_stop_unix']-time.time()>480, 'Insufficient setup time for verified production launch'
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
    d.launch(cp['path'],8,'physics60native',replay_interval_seconds=600)
    shutil.copy2(d.OUT/'active_run.json',D/'launched-run.json');d.observe()


def audit():
    a=json.loads((d.OUT/'active_run.json').read_text());assert 'physics60' in a['run']
    code="""import json,time;from pathlib import Path
p=Path('/workspace/mimickit_trial/runs')/NAME
def read(n):return json.loads((p/n).read_text()) if (p/n).exists() else None
s=read('status.json')
# The minute sampling report is emitted AFTER original_train() completes its optimizers.
# Status itself is emitted every ten updates; use this explicit progress evidence between them.
a=read('adaptive_rows.json');resume=read('resume.json')
if s and a and resume and a['iteration']>s['iteration']:
 s=dict(s,iteration=a['iteration'],updated_unix=a['updated_unix'],samples=resume['prior_samples']+(a['iteration']-resume['iteration_offset']+1)*2048*32,progress_source='adaptive_rows_after_optimizer')
print(json.dumps(dict(run=NAME,checked_unix=time.time(),status={k:s.get(k) for k in ['state','iteration','samples','updated_unix','worlds','progress_source']} if s else None,backup=read('backup_status.json'),failure=read('failure.json'),resume=read('resume.json'),replay=(p/'replay.npz').exists())))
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
ac=yaml.safe_load((p/'agent_config.yaml').read_text());assert ac['steps_per_iter']==32 and ac['td_lambda']==.95 and ac['discount']==.99
ec=yaml.safe_load((p/'engine_config.yaml').read_text());assert ec['sim_freq']==60 and ec['control_freq']==30

resume=json.loads((p/'resume.json').read_text());assert resume['optimizer_restored'] and resume['normalizer_restored']
assert resume['iteration_offset']==EXPECTED_OFFSET
model=torch.load(p/'model.pt',weights_only=True,map_location='cpu')
assert model['_model._actor_layers.0.weight'].shape==(1024,160)
assert model['_model._critic_layers.0.weight'].shape==(1024,169)
from restored_curriculum import LEGACY_WEIGHTS
rows_seen=[]
with np.load(p/'replay.npz',allow_pickle=False) as z:
 rows=json.loads(str(z['metadata']))['replay_rows'];assert len(rows)==8
 assert len({x['motion_name'] for x in rows})>=5
 for row in rows:
  learned=row['motion_name']=='crawl' and row['disabled_limb_code']==12 and row['cohort_index']==2
  assert row['restored_curriculum'] and row['learned_legless_crawl']==learned
  assert row['adaptive_sampling']['moving_crawl_two_legs_weight']==2.
  assert row['mse_only'] and not row['crawl_forward_reward']['enabled']
  assert row['loss_weights']['auto_phase']==0.
  assert row['disabled_limb_friction']['scope']=='disabled legs only'
  assert row['disabled_limb_friction']['disabled_arm_multiplier']==1.
  assert row['loco_failure_penalty']==(500 if row['cohort_index'] else 100)
  if row['motion_name'].startswith('crawl'):assert row['disabled_limb_code']&3==0
  if row['motion_name'] in ('lying','sitting'):assert row['cohort_index']==0
  if learned:
   assert row['pelvis_box']['size_m']==[.4,.4,2.]
   assert row['pelvis_reset_every_ticks']==0 and row['episode_length_seconds']==20.
   assert row['initialization_type']=='random_disabled_limb_pose'
   assert row['hand_reference_blend']['amount']==.75 and row['hand_reference_blend']['enabled']
   assert all(abs(row['row_target_radii_m'][side+'_hand']-.25)<1e-6 for side in ['left','right'])
  else:
   assert row['pelvis_box'] is None and row['episode_length_seconds']==10.
   assert row['pelvis_reset_every_ticks']==(130 if row['motion_name'].startswith('crawl') else 70)
   for key,value in LEGACY_WEIGHTS.items():assert np.isclose(row['loss_weights'][key],value,rtol=1e-6)
   assert not row['hand_rotation_termination']['enabled'] and not row['crawl_wrist_rotation_budget']['enabled']
   if row['cohort_index']:assert row['initialization_type']=='random_disabled_limb_pose'
  assert not row['crawl_hands_air_termination']['enabled'] and not row['hand_forward_loss']['enabled']
  assert not row['temporary_vanilla_limps'] and row['random_perturbed_dead_limbs']
  if row['cohort_index']:assert row['initialization_type']=='random_disabled_limb_pose'
  else:assert row['initialization_type']=='reference_motion' and row['initial_pose_bank_index'] is None
  if row['motion_name'].startswith('limp'):
   mandatory=8 if row['motion_name'].startswith('limpL') else 4
   active=4 if mandatory==8 else 8
   assert row['disabled_limb_code']&mandatory and not row['disabled_limb_code']&active
   assert bin(row['disabled_limb_code']).count('1')==max(1,row['cohort_index'])
   assert row['loco_failure_penalty']==(500 if row['cohort_index'] else 100)
  rows_seen.append(dict(motion=row['motion_name'],cohort=row['cohort_index'],code=row['disabled_limb_code']))
budget=json.loads((p/'evaluation_budget.json').read_text());assert budget['target_fraction']==.02
allocation=json.loads((p/'adaptive_rows.json').read_text())
assert allocation['version']==2 and sum(allocation['cohort_counts'])==2048
assert all(t['rows']>0 for t in allocation['tasks'])
assert sum(t['target_rows'] for t in allocation['tasks'])==2048
assert all(all(v>0 for v in allocation['effective_by_motion_cohort'][m]) for m in [4,5,8,9])
assert all(t['target_rows']>=int(np.ceil(t['retention_floor']*2048)) for t in allocation['tasks'])
import zipfile,io
checkpoint=p/Path(json.loads((p/'backup_status.json').read_text())['key']).name
with zipfile.ZipFile(checkpoint) as z:
 state=torch.load(io.BytesIO(z.read('resume_state.pt')),map_location='cpu',weights_only=False)
 assert state['adaptive_rows']['kind']=='adaptive_slow_rows_v2'
 assert state['adaptive_rows']['task_override']==[False,True,'perturbed_only']

launch=json.loads((r/(NAME+'-launch.json')).read_text());cmd=launch['command']
assert cmd[cmd.index('--replay-interval-seconds')+1]=='600'
for k in ('pid','exit_guard_pid'):assert NAME.encode() in (Path('/proc')/str(launch[k])/'cmdline').read_bytes()
assert not (p/'failure.json').exists() and not (p/'backup_errors.json').exists() and not (p/'finished.json').exists()
b=json.loads((p/'backup_status.json').read_text());c=json.loads((r/'private.json').read_text())
stream=boto3.client('s3',**c['s3']).get_object(Bucket='aj7d2jzwuq',Key=b['key'])['Body'];h=hashlib.sha256()
for block in iter(lambda:stream.read(1024*1024),b''):h.update(block)
stream.close();assert h.hexdigest()==b['sha256']
print(json.dumps(dict(passed=True,run=NAME,replay=checked,backup=b,resume=resume,budget=budget,model_actor_inputs=160,model_critic_inputs=169,persistent_hash_verified=True,curriculum_rows=rows_seen)))
'''.replace('NAME',repr(live['run'])).replace('EXPECTED_OFFSET',str(json.loads((D/'resume-checkpoint.json').read_text())['iteration']+1))
    result=json.loads(remote(code,120,True).strip().splitlines()[-1]);d.write(D/'production-verified.json',result)
    control=dict(pod_id=d.cloud.state()['pod_id'],hard_stop_unix=d.FAR,until_stopped=True,setup_watchdog=False)
    remote("import json;from pathlib import Path;Path('/workspace/mimickit_trial/runtime_control.json').write_text(json.dumps("+repr(control)+"));print('Verified; running until stopped')")
    d.write(d.OUT/'runtime_control.json',control)
    a=json.loads((d.OUT/'active_run.json').read_text());a['state']='running_verified';d.write(d.OUT/'active_run.json',a)
    s=d.cloud.state();s.update(until_stopped=True,hard_stop_unix=d.FAR);d.cloud.save(s)
    d.write(D/'verified.json',dict(passed=True,run=live['run'],status=history[-1],persistent_backup_verified=True,until_stopped=True))
    print(json.dumps(dict(verified=True,run=live['run'],iteration=history[-1]['iteration'])))


if __name__=='__main__':globals()[sys.argv[1]]()
