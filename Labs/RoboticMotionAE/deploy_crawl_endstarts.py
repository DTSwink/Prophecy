"""60% continuation starts; retain current GPU and latest optimizer state."""
import json,sys,shutil,zipfile,shlex
from pathlib import Path
import deploy_crawl_jiggle as j
D=j.d.OUT/'crawl-endstarts60-20261104';R=j.R
j.D=D;j.c.D=D;j.x.D=D

def inventory():
    j.inventory()
    for name in ('env_config.yaml','agent_config.yaml','engine_config.yaml'):
        target=D/'before/prepared'/name;target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(j.d.P/'prepared'/name,target)
    shutil.copy2(j.d.P/'pipeline/train.py',D/'before/pipeline/train.py')
def stop():j.stop()
_previous_preserve=j.c.preserve
def preserve():
    old=j.c.P
    try:j.c.P=D/'before';return _previous_preserve()
    finally:j.c.P=old
j.c.preserve=preserve

def stage():
    assert json.loads((D/'preflight-verified.json').read_text())['passed']
    inv=json.loads((D/'previous-inventory.json').read_text())
    assert {n for n,h in inv.items() if j.d.sha(j.d.P/n)!=h}=={'pipeline/slow_loco_disabled.py','pipeline/train.py','prepared/env_config.yaml'}
    j.d.bundle();shutil.copy2(j.d.OUT/'source-receipt.json',D/'source-receipt.json');j.x.stage_from_persistent()
def launch():
    old=j.d.launch
    j.d.launch=lambda cp,rows,kind,replay_interval_seconds=300:old(cp,rows,'disabled_curriculum_crawl_endstarts60',replay_interval_seconds=replay_interval_seconds)
    j.launch()
def audit():return j.audit()
def preflight():
    from deploy_saved_sitting import remote
    active=json.loads((D/'previous-run.json').read_text())
    code="import json,hashlib;from pathlib import Path;p=Path('/workspace/mimickit_trial/runs/"+active['run']+"');b=json.loads((p/'backup_status.json').read_text());cp=p/b['key'].split('/')[-1];assert hashlib.sha256(cp.read_bytes()).hexdigest()==b['sha256'];print(json.dumps(dict(path=str(cp),sha256=b['sha256'])))"
    pin=json.loads(remote(code));j.d.write(D/'preflight-resume.json',pin)
    with zipfile.ZipFile(D/'preflight-input.zip','w',zipfile.ZIP_DEFLATED) as z:
        for name in ('slow_loco_disabled.py','crawl_end_states.py','train.py'):z.write(j.d.P/'pipeline'/name,'package/pipeline/'+name)
        for name in ('env_config.yaml','engine_config.yaml','agent_config.yaml','manifest.json','motions.yaml','disabled_inits.npz'):z.write(j.d.P/'prepared'/name,'report/prepared/'+name)
        z.write(D/'raw_end_states.npz','raw_end_states.npz');z.write(D/'preflight-resume.json','resume.json')
        z.write(j.d.ROOT/'Labs/RoboticMotionAE/preflight_crawl_endstarts.py','preflight.py')
    j.d.cloud.rp.scp(j.d.cloud.state()['connection'],D/'preflight-input.zip',R+'/endstarts-preflight.zip',timeout=60)
    remote("from pathlib import Path;import shutil,zipfile;r=Path('/workspace/mimickit_trial');t=r/'endstarts-preflight';(t/'package').mkdir(parents=True,exist_ok=True);shutil.copytree(r/'pipeline',t/'package/pipeline',dirs_exist_ok=True);zipfile.ZipFile(r/'endstarts-preflight.zip').extractall(t)")
    result=j.d.cloud.ssh('cd '+R+'; timeout 600s venv/bin/python -u endstarts-preflight/preflight.py > endstarts-preflight/preflight.log 2>&1',timeout=630)
    report=json.loads(remote("from pathlib import Path;print(Path('/workspace/mimickit_trial/endstarts-preflight/report/preflight.json').read_text())"))
    assert report['passed'];j.d.write(D/'preflight-verified.json',report)
    import base64,yaml
    encoded=remote("from pathlib import Path;import base64;print(base64.b64encode(Path('/workspace/mimickit_trial/endstarts-preflight/report/prepared/crawl_end_states.npz').read_bytes()).decode())")
    bank=j.d.P/'prepared/crawl_end_states.npz';bank.write_bytes(base64.b64decode(encoded));assert j.d.sha(bank)==report['spec']['sha256']
    shutil.copy2(bank,D/'crawl_end_states.npz')
    path=j.d.P/'prepared/env_config.yaml';cfg=yaml.safe_load(path.read_text());cfg['slow_loco_end_state_starts']=report['spec'];path.write_text(yaml.safe_dump(cfg,sort_keys=False))
    j.d.write(j.d.OUT/'preflight.json',report)
    print(json.dumps({k:report[k] for k in ('passed','states','continuation_rows','original_rows','failures','seconds')}),flush=True)

def verify():
    result=audit();history=json.loads((D/'advancing-statuses.json').read_text())
    assert len(history)>=2 and history[-1]['samples']>history[0]['samples']
    assert result['resume']['optimizer_restored'] and result['resume']['normalizer_restored']
    assert result['status']['iteration']>=result['resume']['iteration_offset']+3
    name=result['run']
    j.d.cloud.rp.scp(j.d.cloud.state()['connection'],j.d.ROOT/'Labs/RoboticMotionAE/verify_disabled_replay.py',R+'/endstarts-preflight/verify_disabled_replay.py',timeout=45)
    code="""import json,hashlib,sys,numpy as np
from pathlib import Path
r=Path('/workspace/mimickit_trial');p=r/'runs'/NAME
assert all(hashlib.sha256((r/n).read_bytes()).hexdigest()==h for n,h in json.loads((r/'source-inventory.json').read_text()).items())
sys.path[:0]=[str(r/'pipeline'),str(r/'MimicKit/mimickit'),str(r/'endstarts-preflight')]
from verify_disabled_replay import verify
checks=verify(p/'replay.npz')
with np.load(p/'replay.npz',allow_pickle=False) as z,np.load(r/'prepared/crawl_end_states.npz',allow_pickle=False) as bank:
 rows=json.loads(str(z['metadata']))['replay_rows'];assert len(rows)==8
 assert {row['initialization_type'] for row in rows}=={'rollout_end','original'}
 for i,row in enumerate(rows):
  assert row['motion_sampling']['end_state_start_rows']==1229 and row['motion_sampling']['original_start_rows']==819
  assert row['end_state_start_fraction']==.6 and row['disabled_limb_code']==12 and row['loco_failure_penalty']==500
  assert row['episode_length_seconds']==20 and abs(row['motion_playback_rate']-.4)<1e-6
  assert row['pelvis_reset_every_ticks']==200 and abs(row['row_target_radii_m']['pelvis']-.55)<1e-6
  assert row['crawl_forward_reward']['enabled'] and abs(row['crawl_forward_reward']['maximum']-.021102850361916548)<1e-12
  assert row['crawl_jiggle_termination']['enabled'] and not row['crawl_jiggle_penalty']['enabled']
  assert row['disabled_limb_friction']['multiplier']==.5
  assert all(abs(row['row_target_radii_m'][h]-1.62)<1e-6 for h in ('right_hand','left_hand'))
  if row['initialization_type']=='rollout_end':
   suffix='' if i==0 else '_'+str(i);k=row['end_state_bank_index']
   assert np.max(np.abs(z['pose'+suffix][0]-bank['pose'][k]))<2e-6
   assert np.max(np.abs(z['world_velocities'+suffix][0,:,:6]-bank['world_velocities'][k]))<3e-5
   assert row['frame_pelvis_window'][0][2]==0 if 'frame_pelvis_window' in row else True
print(json.dumps(dict(checks=checks,types=[row['initialization_type'] for row in rows],sources=[row.get('end_state_source') for row in rows])))
""".replace('NAME',repr(name))
    checks=json.loads(j.d.cloud.ssh(R+'/venv/bin/python -c '+shlex.quote(code),timeout=50));j.d.write(D/'replay-verified.json',checks)
    j.d.verify();j.d.write(D/'verified.json',dict(passed=True,run=name,status=result['status'],resume=result['resume'],continuation_rows=1229,original_rows=819))

if __name__=='__main__':globals()[sys.argv[1]]()
