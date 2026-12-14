"""Calibrated 60-degree hand-forward loss on retained pod; preserve latest progress."""
import sys,json,shutil,zipfile,shlex,ast
import deploy_progress_learning as h
h.D=h.d.OUT/'hand-fix-20261105';h.j.D=h.D;h.j.c.D=h.D;h.j.x.D=h.D

def prepare():
 import yaml
 h.D.mkdir(exist_ok=True);assert not (h.D/'previous-run.json').exists()
 active=json.loads((h.d.OUT/'active_run.json').read_text());assert active['run']=='20261105_194154_uefn_slowloco_crawl_hand_forward60_2048'
 h.d.write(h.D/'previous-run.json',active)
 for name in ('env_config.yaml','agent_config.yaml','engine_config.yaml'):
  p=h.D/'before/prepared'/name;p.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(h.d.P/'prepared'/name,p)
 tree=ast.parse((h.d.P/'pipeline/crawl_hand_forward.py').read_text())
 assignment=next(x for x in tree.body if isinstance(x,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='SPEC' for t in x.targets))
 scope={};exec(compile(ast.Module(body=[assignment],type_ignores=[]),'spec','exec'),scope);spec=scope['SPEC']
 assert spec['weight']==json.loads((h.D/'calibration.json').read_text())['weight']
 path=h.d.P/'prepared/env_config.yaml';cfg=yaml.safe_load(path.read_text());cfg['slow_loco_hand_forward_loss']=spec
 wrist_tree=ast.parse((h.d.P/'pipeline/crawl_wrist_budget.py').read_text());wrist_spec=ast.literal_eval(next(n for n in wrist_tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='SPEC' for t in n.targets)).value)
 cfg['slow_loco_wrist_rotation_budget']=wrist_spec;path.write_text(yaml.safe_dump(cfg,sort_keys=False))
 inv=json.loads((h.d.P/'source-inventory.json').read_text())
 changed=[n for n,v in inv.items() if h.d.sha(h.d.P/n)!=v]
 allowed={'pipeline/slow_loco_disabled.py','pipeline/crawl_hand_forward.py','pipeline/crawl_wrist_budget.py','pipeline/observe.py','prepared/env_config.yaml'}
 assert set(changed)==allowed,changed
 with zipfile.ZipFile(h.D/'stage.zip','w',zipfile.ZIP_DEFLATED) as z:
  for n in changed:z.write(h.d.P/n,'package/'+n)
  for n in ('test_hand_fix_remote.py','verify_disabled_replay.py'):z.write(h.d.ROOT/'Labs/RoboticMotionAE'/n,n)
 h.d.cloud.rp.scp(h.d.cloud.state()['connection'],h.D/'stage.zip',h.R+'/posture-stage.zip',timeout=45)
 print(h.j.remote("import zipfile;zipfile.ZipFile('/workspace/mimickit_trial/posture-stage.zip').extractall('/workspace/mimickit_trial/progress-preflight');__import__('pathlib').Path('/workspace/mimickit_trial/hand-fix-20261105').mkdir(exist_ok=True);print('Staged; active training untouched')"))

def cpu():
 print(h.d.cloud.ssh('CUDA_VISIBLE_DEVICES= OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 nice -n 10 '+h.R+'/venv/bin/python '+h.R+'/progress-preflight/test_hand_fix_remote.py cpu',timeout=60))
 report=json.loads(h.j.remote("from pathlib import Path;print(Path('/workspace/mimickit_trial/hand-fix-20261105/cpu-tests.json').read_text())"))
 assert report['passed'];h.d.write(h.D/'cpu-tests.json',report)

def gpu():
 cmd='OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 timeout 300s '+h.R+'/venv/bin/python '+h.R+'/progress-preflight/test_hand_fix_remote.py gpu > '+h.R+'/hand-fix-20261105/gpu.log 2>&1'
 try:h.d.cloud.ssh(cmd,timeout=330)
 except Exception:
  print(h.j.remote("from pathlib import Path;print(Path('/workspace/mimickit_trial/hand-fix-20261105/gpu.log').read_text()[-4000:])"));raise
 report=json.loads(h.j.remote("from pathlib import Path;print(Path('/workspace/mimickit_trial/hand-fix-20261105/gpu-tests.json').read_text())"))
 assert report['passed'] and report['worlds']==2048 and report['resumed_updates']==2
 h.d.write(h.D/'gpu-tests.json',report);h.d.write(h.D/'preflight-verified.json',report);h.d.write(h.d.OUT/'preflight.json',report)
 print(json.dumps({k:report[k] for k in ('passed','worlds','resumed_updates','hand_loss_samples_checked')}))

def migration():
 print(h.d.cloud.ssh('OPENBLAS_NUM_THREADS=1 '+h.R+'/venv/bin/python '+h.R+'/progress-preflight/test_hand_fix_remote.py migration',timeout=60))

def preserve():
 # Archive this rejected run's final save without using it for initialization.
 h.preserve()
 shutil.copy2(h.D/'resume-checkpoint.json',h.D/'rejected-run-final.json')
 original=json.loads((h.d.OUT/'hand-forward-20261105/resume-checkpoint.json').read_text())
 assert original['path'].endswith('checkpoint_0034872_final.zip') and h.d.sha(original['local'])==original['sha256']
 code="import hashlib,json;from pathlib import Path;p=Path("+repr(original['path'])+");assert hashlib.sha256(p.read_bytes()).hexdigest()=="+repr(original['sha256'])+";Path('/workspace/mimickit_trial/progress-preflight/checkpoint.json').write_text(json.dumps("+repr(dict(path=original['path'],sha256=original['sha256']))+"));print('Restart pinned to original checkpoint 34872, not rejected weights')"
 print(h.j.remote(code));h.d.write(h.D/'resume-checkpoint.json',original)

def verify():
 h.verify()

if __name__=='__main__':
 action=sys.argv[1]
 if action=='launch':h.launch('crawl_worldhands_rollstop')
 elif action in ('prepare','cpu','gpu','migration','verify','preserve'):globals()[action]()
 else:getattr(h,action)()
