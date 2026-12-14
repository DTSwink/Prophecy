"""Calibrated pelvis/head cutoff on retained pod; preserve latest progress."""
import sys,json,shutil,zipfile,shlex,ast
import deploy_progress_learning as h
h.D=h.d.OUT/'head-below-pelvis-20261105';h.j.D=h.D;h.j.c.D=h.D;h.j.x.D=h.D

def prepare():
 import yaml
 h.D.mkdir(exist_ok=True);assert not (h.D/'previous-run.json').exists()
 active=json.loads((h.d.OUT/'active_run.json').read_text());assert active['run']=='20261105_064519_uefn_slowloco_progress_critic_masked_2048'
 h.d.write(h.D/'previous-run.json',active)
 for name in ('env_config.yaml','agent_config.yaml','engine_config.yaml'):
  p=h.D/'before/prepared'/name;p.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(h.d.P/'prepared'/name,p)
 tree=ast.parse((h.d.P/'pipeline/crawl_posture_termination.py').read_text())
 assignment=next(x for x in tree.body if isinstance(x,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='SPEC' for t in x.targets))
 scope={};exec(compile(ast.Module(body=[assignment],type_ignores=[]),'spec','exec'),scope);spec=scope['SPEC']
 cal=json.loads((h.D/'calibration.json').read_text());assert spec['threshold_m']==cal['threshold_m']
 path=h.d.P/'prepared/env_config.yaml';cfg=yaml.safe_load(path.read_text());cfg['slow_loco_crawl_posture_termination']=spec;path.write_text(yaml.safe_dump(cfg,sort_keys=False))
 inv=json.loads((h.d.P/'source-inventory.json').read_text())
 changed=[n for n,v in inv.items() if h.d.sha(h.d.P/n)!=v]
 allowed={'pipeline/slow_loco_disabled.py','pipeline/train.py','pipeline/observe.py','prepared/env_config.yaml'}
 assert set(changed)==allowed,changed
 with zipfile.ZipFile(h.D/'stage.zip','w',zipfile.ZIP_DEFLATED) as z:
  for n in changed+['pipeline/crawl_posture_termination.py']:z.write(h.d.P/n,'package/'+n)
  for n in ('test_crawl_posture_remote.py','verify_disabled_replay.py'):z.write(h.d.ROOT/'Labs/RoboticMotionAE'/n,n)
 h.d.cloud.rp.scp(h.d.cloud.state()['connection'],h.D/'stage.zip',h.R+'/posture-stage.zip',timeout=45)
 print(h.j.remote("import zipfile;zipfile.ZipFile('/workspace/mimickit_trial/posture-stage.zip').extractall('/workspace/mimickit_trial/progress-preflight');print('Staged; active training untouched')"))

def cpu():
 print(h.d.cloud.ssh('CUDA_VISIBLE_DEVICES= OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 nice -n 10 '+h.R+'/venv/bin/python '+h.R+'/progress-preflight/test_crawl_posture_remote.py cpu',timeout=60))
 report=json.loads(h.j.remote("from pathlib import Path;print(Path('/workspace/mimickit_trial/head-below-pelvis-20261105/cpu-tests.json').read_text())"))
 assert report['passed'];h.d.write(h.D/'cpu-tests.json',report)

def gpu():
 cmd='OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 timeout 300s '+h.R+'/venv/bin/python '+h.R+'/progress-preflight/test_crawl_posture_remote.py gpu > '+h.R+'/head-below-pelvis-20261105/gpu.log 2>&1'
 try:h.d.cloud.ssh(cmd,timeout=330)
 except Exception:
  print(h.j.remote("from pathlib import Path;print(Path('/workspace/mimickit_trial/head-below-pelvis-20261105/gpu.log').read_text()[-4000:])"));raise
 report=json.loads(h.j.remote("from pathlib import Path;print(Path('/workspace/mimickit_trial/head-below-pelvis-20261105/gpu-tests.json').read_text())"))
 assert report['passed'] and report['worlds']==2048 and report['resumed_updates']==2
 h.d.write(h.D/'gpu-tests.json',report);h.d.write(h.D/'preflight-verified.json',report);h.d.write(h.d.OUT/'preflight.json',report)
 print(json.dumps({k:report[k] for k in ('passed','worlds','resumed_updates','posture_failures_checked')}))

def verify():
 name=json.loads((h.d.OUT/'active_run.json').read_text())['run']
 code="""import json,numpy as np
from pathlib import Path
p=Path('/workspace/mimickit_trial/runs')/NAME
with np.load(p/'replay.npz',allow_pickle=False) as z:
 m=json.loads(str(z['metadata']));count=0
 for row in m['replay_rows']:
  s=row['crawl_pelvis_head_termination'];assert s['enabled'] and s['warmup_ticks']==15 and s['threshold_m']==0.22541552782058716
  count+=int(any(row['frame_crawl_posture_terminated']))
print(json.dumps(dict(rows=len(m['replay_rows']),posture_terminated_rows=count)))
""".replace('NAME',repr(name))
 report=json.loads(h.d.cloud.ssh('OPENBLAS_NUM_THREADS=1 '+h.R+'/venv/bin/python -c '+shlex.quote(code),timeout=30));h.d.write(h.D/'posture-replay-verified.json',report)
 h.verify()

if __name__=='__main__':
 action=sys.argv[1]
 if action=='launch':h.launch('crawl_posture_cutoff')
 elif action in ('prepare','cpu','gpu','verify'):globals()[action]()
 else:getattr(h,action)()
