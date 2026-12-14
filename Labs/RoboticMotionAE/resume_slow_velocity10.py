"""Checkpoint-first slow-loco velocity-cost continuation on its owned GPU."""
import json,sys,shlex,zipfile
from pathlib import Path
import deploy_slow_policy as d
from backup import verified_readback
R='/workspace/mimickit_trial'
D=d.OUT/'velocity10-20261110';D.mkdir(exist_ok=True)
def remote(code):return d.cloud.ssh(R+'/venv/bin/python -c '+shlex.quote(code),timeout=120)
def pin():
 a=json.loads((d.OUT/'active_run.json').read_text());d.write(D/'previous-run.json',a)
 b=json.loads(remote(f"from pathlib import Path;r=Path({R!r})/'runs'/{a['run']!r};assert (r/'finished.json').exists();assert not Path('/proc/{a['pid']}').exists();print((r/'backup_status.json').read_text())"))
 assert b['key'].endswith('_final.zip')
 p=D/Path(b['key']).name;c=d.cloud.s3();c.download_file(d.cloud.rp.VOLUME_ID,b['key'],str(p))
 assert d.sha(p)==b['sha256']
 with zipfile.ZipFile(p) as z:assert z.testzip() is None
 verified_readback(c,d.cloud.rp.VOLUME_ID,b['key'],b['sha256'])
 b.update(local=str(p),remote=R+'/runs/'+a['run']+'/'+p.name);d.write(D/'checkpoint.json',b);print('Pinned',p.name,b['sha256'])
def deploy():
 old=json.loads((d.P/'source-inventory.json').read_text());d.bundle()
 new=json.loads((d.P/'source-inventory.json').read_text());changed=[n for n,h in new.items() if old.get(n)!=h]
 assert set(changed)=={'pipeline/restored_curriculum.py','prepared/env_config.yaml'},changed
 for name in changed+['source-inventory.json']:
  d.cloud.rp.scp(d.cloud.state()['connection'],d.P/name,R+'/'+name,timeout=45)
 print(remote("from pathlib import Path;import json,hashlib;r=Path("+repr(R)+");inv=json.loads((r/'source-inventory.json').read_text());assert all(hashlib.sha256((r/n).read_bytes()).hexdigest()==h for n,h in inv.items());print('Source verified')"))
 d.write(D/'source-changes.json',changed)
def launch():
 cp=json.loads((D/'checkpoint.json').read_text())
 print(remote(f"from pathlib import Path;import hashlib;assert hashlib.sha256(Path({cp['remote']!r}).read_bytes()).hexdigest()=={cp['sha256']!r};print('Remote checkpoint verified')"))
 d.launch(cp['remote'],8,'physics60gamecap_velmse10',replay_interval_seconds=600,hold_guard_lease=True);d.observe()
def status():
 a=json.loads((d.OUT/'active_run.json').read_text())
 print(remote(f"from pathlib import Path;import json;r=Path({R!r});p=r/'runs'/{a['run']!r}\nfor n in ['status.json','backup_status.json','failure.json']:\n if (p/n).exists():\n  v=json.loads((p/n).read_text());print(n,{{k:v[k] for k in ['state','iteration','training_transitions_per_second','key','reason'] if k in v}})\nprint((r/({a['run']!r}+'.log')).read_text()[-600:])"))
def verify():
 d.verify()
 a=json.loads((d.OUT/'active_run.json').read_text())
 code='''import sys,json,numpy as np,yaml
from pathlib import Path
r=Path('/workspace/mimickit_trial');p=r/'runs'/NAME
sys.path[:0]=[str(r),str(r/'pipeline'),str(r/'MimicKit/mimickit')]
from verify_disabled_replay import verify
from restored_curriculum import LEGACY_WEIGHTS
result=verify(p/'replay.npz');cfg=yaml.safe_load((r/'prepared/env_config.yaml').read_text())
with np.load(p/'replay.npz',allow_pickle=False) as z:
 meta=json.loads(str(z['metadata']))
 for row in meta['replay_rows']:
  base=cfg['absolute_loss_calibration']['weights'] if row['learned_legless_crawl'] else LEGACY_WEIGHTS
  for k,v in base.items():
   expected=v*(10 if k in ('linear_velocity_mse','angular_velocity_mse') else 1)
   assert np.isclose(row['loss_weights'][k],expected,rtol=1e-6),(k,row['loss_weights'],expected)
resume=json.loads((p/'resume.json').read_text());s=json.loads((p/'status.json').read_text())
assert resume['optimizer_restored'] and resume['normalizer_restored'] and s['iteration']>resume['iteration_offset']
result.update(iteration=s['iteration'],speed=s.get('training_transitions_per_second'),all_velocity_weights_x10=True,normalizer_restored=True,optimizer_restored=True)
print(json.dumps(result))
'''.replace('NAME',repr(a['run']))
 v=json.loads(remote(code));d.write(D/'verified.json',v)
 from install_pod_idle_guard import release_lease
 release_lease(d.cloud)
 print(json.dumps({k:v[k] for k in ('passed','iteration','speed','all_velocity_weights_x10')}))
if __name__=='__main__':globals()[sys.argv[1]]()
