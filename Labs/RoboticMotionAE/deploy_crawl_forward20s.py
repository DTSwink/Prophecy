"""Calibrated forward reward plus MSE; twenty-second episodes, retained GPU."""
import json,sys,shutil,zipfile,shlex,time
from pathlib import Path
import deploy_crawl_jiggle as j
D=j.d.OUT/'crawl-forward20s-20261104';R=j.R
j.D=D;j.c.D=D;j.x.D=D

def stage():
    assert json.loads((D/'preflight-verified.json').read_text())['passed']
    inv=json.loads((D/'previous-inventory.json').read_text())
    assert set(n for n,h in inv.items() if j.d.sha(j.d.P/n)!=h)=={'pipeline/slow_loco_disabled.py','pipeline/train.py','prepared/env_config.yaml'}
    j.d.bundle();shutil.copy2(j.d.OUT/'source-receipt.json',D/'source-receipt.json');j.x.stage_from_persistent()

def stop():j.stop()
def preserve_previous():
    original_p=j.c.P
    try:
        j.c.P=D/'before'
        return _preserve_previous()
    finally:j.c.P=original_p
_preserve_previous=j.c.preserve
j.c.preserve=preserve_previous
def launch():
    original=j.d.launch
    j.d.launch=lambda cp,rows,kind,replay_interval_seconds=300:original(cp,rows,'disabled_curriculum_crawl_forward20s',replay_interval_seconds=replay_interval_seconds)
    j.launch()
def audit():return j.audit()
def status():j.status()
def verify():
    result=audit();history=json.loads((D/'advancing-statuses.json').read_text())
    assert len(history)>=2 and history[-1]['samples']>history[0]['samples']
    assert result['resume']['optimizer_restored'] and result['resume']['normalizer_restored']
    assert result['status']['iteration'] >= result['resume']['iteration_offset']+3
    name=result['run']
    j.d.cloud.rp.scp(j.d.cloud.state()['connection'],j.d.ROOT/'Labs/RoboticMotionAE/verify_disabled_replay.py',R+'/disabled-preflight/verify_disabled_replay.py',timeout=45)
    code="""import json,hashlib,sys,numpy as np
from pathlib import Path
r=Path('/workspace/mimickit_trial');p=r/'runs'/NAME
assert all(hashlib.sha256((r/n).read_bytes()).hexdigest()==h for n,h in json.loads((r/'source-inventory.json').read_text()).items())
sys.path[:0]=[str(r/'pipeline'),str(r/'MimicKit/mimickit'),str(r/'disabled-preflight')]
from verify_disabled_replay import verify
checks=verify(p/'replay.npz')
with np.load(p/'replay.npz',allow_pickle=False) as z:
 rows=json.loads(str(z['metadata']))['replay_rows'];assert len(rows)==8
 for row in rows:
  assert row['disabled_limb_friction']['multiplier']==.5
  assert row['disabled_limb_code']==12 and row['loco_failure_penalty']==500
  assert row['mse_base_only'] and not row['mse_only'] and not row.get('policy_action_jiggle',{}).get('enabled',False)
  assert row['crawl_forward_reward']['enabled'] and abs(row['crawl_forward_reward']['maximum']-WEIGHT)<1e-10
  assert row['episode_length_seconds']==20.
  assert row['crawl_jiggle_termination']['enabled']
  assert abs(row['motion_playback_rate']-.4)<1e-6
  assert abs(row['crawl_forward_reward']['target_velocity_xy_m_s'][0]-.18701092004776)<1e-6
  assert all(abs(row['row_target_radii_m'][hand]-1.62)<1e-6 for hand in ('right_hand','left_hand'))
  assert abs(row['row_target_radii_m']['pelvis']-.55)<1e-6 and row['pelvis_reset_every_ticks']==200
import yaml
cfg=yaml.safe_load((p/'env_config.yaml').read_text());ac=yaml.safe_load((p/'agent_config.yaml').read_text())
assert cfg['slow_loco_crawl_mse_only'] and 'flat_com_velocity_loss' not in cfg
assert cfg['episode_length']==20. and abs(cfg['slow_loco_crawl_forward_reward']['maximum']-WEIGHT)<1e-10
assert 'action_jiggle' not in ac and ac['action_bound_weight']==0. and ac['auto_phase_weight']>0
print(json.dumps(checks))
""".replace('NAME',repr(name)).replace('WEIGHT',repr(json.loads((D/'reward-calibration.json').read_text())['weight']))
    checks=json.loads(j.d.cloud.ssh(R+'/venv/bin/python -c '+shlex.quote(code),timeout=50))
    j.d.write(D/'replay-verified.json',checks);j.d.verify()
    j.d.write(D/'verified.json',dict(passed=True,run=name,status=result['status'],disabled_friction_multiplier=.5,crawl_rate=.4,legless_hand_radius_m=1.62,mse_only=False,termination_penalty=500,episode_seconds=20.,forward_weight=json.loads((D/'reward-calibration.json').read_text())['weight']))
if __name__=='__main__':globals()[sys.argv[1]]()
