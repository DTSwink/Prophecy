"""Legless moving-crawl hands 54 -> 81 cm; retained GPU/latest continuation."""
import json,sys,shutil,zipfile,shlex,time
from pathlib import Path
import deploy_crawl_jiggle as j
D=j.d.OUT/'crawl-hands81-20261104';R=j.R
j.D=D;j.c.D=D;j.x.D=D

def stage():
    assert json.loads((D/'preflight-verified.json').read_text())['passed']
    inv=json.loads((D/'previous-inventory.json').read_text())
    assert [n for n,h in inv.items() if j.d.sha(j.d.P/n)!=h]==['pipeline/slow_loco_disabled.py']
    j.d.bundle();shutil.copy2(j.d.OUT/'source-receipt.json',D/'source-receipt.json');j.x.stage_from_persistent()

def stop():j.stop()
def launch():
    original=j.d.launch
    j.d.launch=lambda cp,rows,kind,replay_interval_seconds=300:original(cp,rows,'disabled_curriculum_crawl_hands81',replay_interval_seconds=replay_interval_seconds)
    j.launch()
def audit():return j.audit()
def status():j.status()
def verify():
    result=audit();history=json.loads((D/'advancing-statuses.json').read_text())
    assert len(history)>=2 and history[-1]['samples']>history[0]['samples']
    assert result['resume']['optimizer_restored'] and result['resume']['normalizer_restored']
    name=result['run']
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
  assert row['policy_action_jiggle']['enabled'] and row['policy_action_jiggle']['weight']==200
  assert row['crawl_forward_reward']['enabled']
  assert abs(row['motion_playback_rate']-.4)<1e-6
  assert abs(row['crawl_forward_reward']['target_velocity_xy_m_s'][0]-.18701092004776)<1e-6
  assert all(abs(row['row_target_radii_m'][hand]-.81)<1e-6 for hand in ('right_hand','left_hand'))
  assert abs(row['row_target_radii_m']['pelvis']-.55)<1e-6 and row['pelvis_reset_every_ticks']==200
print(json.dumps(checks))
""".replace('NAME',repr(name))
    checks=json.loads(j.d.cloud.ssh(R+'/venv/bin/python -c '+shlex.quote(code),timeout=50))
    j.d.write(D/'replay-verified.json',checks);j.d.verify()
    j.d.write(D/'verified.json',dict(passed=True,run=name,status=result['status'],disabled_friction_multiplier=.5,crawl_rate=.4,legless_hand_radius_m=.81))
if __name__=='__main__':globals()[sys.argv[1]]()
