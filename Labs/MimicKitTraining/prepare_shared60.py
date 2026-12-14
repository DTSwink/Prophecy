"""Two isolated trainers on the already-owned GPU; no live files changed."""
from pathlib import Path
import json,shutil,hashlib,zipfile,py_compile
import yaml
ROOT=Path(__file__).resolve().parents[2];OUT=ROOT/'Saved/MimicKitShared60'
BASES={'loco':ROOT/'Saved/MimicKitRunLR60/package','getup':ROOT/'Saved/MimicKitRecoveryLateral/package'}
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def edit(p,old,new):
 s=p.read_text();assert s.count(old)==1,(str(p),old[:70],s.count(old));p.write_text(s.replace(old,new))
def main():
 OUT.mkdir(exist_ok=True)
 for kind,base in BASES.items():
  state=OUT/kind;p=state/'package';remote='/workspace/mimickit_'+kind+'60'
  assert not p.exists(),'Prepare once; preserve previous packages'
  shutil.copytree(base,p,ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
  # Relocate everything, including telemetry and immutable resume validation.
  for f in p.rglob('*'):
   if f.is_file() and f.suffix in ('.py','.yaml','.json','.xml','.txt'):
    s=f.read_text();f.write_text(s.replace('/workspace/mimickit_trial',remote))
  train=p/'pipeline/train.py'
  edit(train,"                old=yaml.safe_load(bundle.read(name))", "                old=yaml.safe_load(bundle.read(name).decode().replace('/workspace/mimickit_trial',str(ROOT)))")
  ec=yaml.safe_load((p/'prepared/engine_config.yaml').read_text());ec.update(sim_freq=60,uefn_preserve_solref_stiffness=True)
  cfg=yaml.safe_load((p/'prepared/env_config.yaml').read_text())
  if kind=='getup':
   # Exactly the already-tested 60Hz native coordinate/solref adjustment.
   shutil.copy2(BASES['loco']/'pipeline/native_uefn_engine.py',p/'pipeline/native_uefn_engine.py')
   marker="                new=yaml.safe_load((directory/name).read_text())"
   edit(train,marker,marker+"\n                if name=='engine_config.yaml':\n                    assert old['sim_freq']==240 and new['sim_freq']==60\n                    assert old['control_freq']==new['control_freq']==30\n                    old.update(sim_freq=60,uefn_preserve_solref_stiffness=True)")
  else:
   settings=dict(first_tick=6,scope='locomotion rows',criterion='actual left/right foot collider contact distance <=0 in either physics substep',extra_reward_penalty=0)
   cfg['foot_foot_termination']=settings;ec['track_foot_foot_contact']=True
   shutil.copy2(ROOT/'Labs/MimicKitTraining/foot_contact_termination.py',p/'pipeline/foot_contact_termination.py')
   native=p/'pipeline/native_uefn_engine.py'
   marker="        self.native_profile_report['body_velocity_coordinates'] = 'child_axes_world_com_v1'"
   edit(native,marker,marker+"\n        self._foot_contacts = None\n        if self._native_config.get('track_foot_foot_contact'):\n            from foot_contact_termination import FootContacts\n            self._foot_contacts = FootContacts(self)")
   edit(native,'    def _simulate(self):\n        super()._simulate()', '    def _simulate(self):\n        if self._foot_contacts is not None:self._foot_contacts.clear()\n        super()._simulate()')
   marker='    from runlr60_metrics import RunLRMetrics'
   edit(train,marker,"    if config.get('foot_foot_termination'):\n        from foot_contact_termination import install_environment\n        install_environment(env,config['foot_foot_termination'])\n"+marker)
   marker="                new=yaml.safe_load((directory/name).read_text())"
   edit(train,marker,marker+"\n                if name=='engine_config.yaml':old['track_foot_foot_contact']=True\n                if name=='env_config.yaml':old['foot_foot_termination']=new['foot_foot_termination']")
   obs=p/'pipeline/observe.py'
   edit(obs,"reset_reason_codes={'0':'none or normal-cohort rules','1':'failure','2':'head-height reset','3':'time reset (bootstrap)'})", "reset_reason_codes={'0':'none or normal-cohort rules','1':'failure','2':'head-height reset','3':'time reset (bootstrap)','4':'foot-foot collision'})")
   # Do not replot the previous experiment's baseline under this changed rule.
   edit(p/'pipeline/runlr60_metrics.py',"self.sample_offset=0;self.baseline_written=False","self.sample_offset=0;self.baseline_written=True")
  for name,c in [('env',cfg),('engine',ec)]:(p/f'prepared/{name}_config.yaml').write_text(yaml.safe_dump(c,sort_keys=False))
  for f in (p/'pipeline').glob('*.py'):py_compile.compile(str(f),doraise=True)
  inv={f.relative_to(p).as_posix():sha(f) for f in p.rglob('*') if f.is_file() and '__pycache__' not in f.parts and f.name!='source-inventory.json'}
  (p/'source-inventory.json').write_text(json.dumps(inv,indent=2))
  zpath=state/'source.zip'
  with zipfile.ZipFile(zpath,'w',zipfile.ZIP_DEFLATED) as z:
   for name in inv:z.write(p/name,name)
   z.write(p/'source-inventory.json','source-inventory.json')
  plan=dict(kind=kind,root=remote,worlds=2048 if kind=='loco' else 1024,physics_hz=60,policy_hz=30,until_stopped=True,source=dict(local=str(zpath),sha256=sha(zpath),key='mimickit/shared60_20261109/'+kind+'_'+sha(zpath)[:12]+'.zip'))
  if kind=='getup':plan['checkpoint']=json.loads((ROOT/'Saved/MimicKitRecoveryLateral/plan.json').read_text())['checkpoint']
  (state/'plan.json').write_text(json.dumps(plan,indent=2));print(json.dumps(plan),flush=True)
if __name__=='__main__':main()
