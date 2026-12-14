"""Prepare isolated slow-loco curriculum changes and immutable source diff."""
import json,shutil,hashlib,xml.etree.ElementTree as ET
from pathlib import Path
import numpy as np,yaml
from scipy.spatial.transform import Rotation
ROOT=Path(__file__).resolve().parents[2];P=ROOT/'Saved/MimicKitSlowLoco/package';D=P.parent/'rotation-curriculum-20261110'
def edit(name,old,new):
 p=P/'pipeline'/name;s=p.read_text();assert old in s,name
 backup=D/'before'/name;backup.parent.mkdir(exist_ok=True);shutil.copy2(p,backup)
 p.write_text(s.replace(old,new))
def main():
 shutil.copy2(P/'prepared/env_config.yaml',D/'before-env_config.yaml')
 bank=D/'nonlimp-random-starts.npz';shutil.copy2(bank,P/'prepared'/bank.name)
 support=[]
 tree=ET.parse(P/'assets/uefn/humanoid_uefn.xml')
 for b in tree.findall('.//body'):
  name=b.get('name')
  if name is None or any(t in name for t in ('thigh','shin','foot')):continue
  for g in b.findall('geom'):
   size=np.fromstring(g.get('size'),sep=' ');pos=np.fromstring(g.get('pos','0 0 0'),sep=' ')
   rot=Rotation.from_quat(np.roll(np.fromstring(g.get('quat','1 0 0 0'),sep=' '),-1));kind=g.get('type','sphere')
   if kind=='box':pts=np.array(np.meshgrid(*[[-s,s] for s in size])).T.reshape(-1,3);radius=0.
   elif kind=='capsule':pts=np.array([[0,0,-size[1]],[0,0,size[1]]]);radius=float(size[0])
   else:assert kind=='sphere';pts=np.zeros((1,3));radius=float(size[0])
   for point in rot.apply(pts)+pos:support.append(dict(body=name,point=point.tolist(),radius=radius))
 spec=dict(version=1,fraction=.6,limp_floor_m=.15,excluded_motions=['crawl','crawl_idle'],random_velocities=False,bank=bank.name,bank_sha256=hashlib.sha256(bank.read_bytes()).hexdigest(),nonleg_support=support)
 cfg=yaml.safe_load((P/'prepared/env_config.yaml').read_text());cfg['slow_loco_rotation_curriculum']=spec
 (P/'prepared/env_config.yaml').write_text(yaml.safe_dump(cfg,sort_keys=False))
 edit('slow_loco_env.py',"        self._crawl_only_experiment = bool(config.get('slow_loco_crawl_only_experiment', False))",'''        if config.get('slow_loco_rotation_curriculum'):
            self.active_motion_labels = names[2:]
            for cohort in range(4):
                ids = torch.where((self._prepared_cohort == cohort) & (self._fixed_motion_ids < 2))[0]
                allowed = torch.tensor([2,3,4,5,6,7,8,9] if cohort == 0 else [2,3,4,5,8,9], device=self._device)
                self._fixed_motion_ids[ids] = allowed[torch.arange(len(ids),device=self._device) % len(allowed)]
        self._crawl_only_experiment = bool(config.get('slow_loco_crawl_only_experiment', False))''')
 edit('adaptive_slow_rows.py',"    floor = np.zeros(len(tasks)); prior = np.zeros(len(tasks))", "    vanilla_groups = sum(g % 4 == 0 for g in unique)\n    floor = np.zeros(len(tasks)); prior = np.zeros(len(tasks))")
 p=P/'pipeline/adaptive_slow_rows.py';s=p.read_text().replace('.20/10 if vanilla else .20/(len(unique)-10)', '.20/vanilla_groups if vanilla else .20/(len(unique)-vanilla_groups)');p.write_text(s)
 edit('resume.py',"    if adaptive is not None and 'adaptive_rows' in state:","    if adaptive is not None and 'adaptive_rows' in state and (not getattr(agent._env, '_rotation_ready', False) or state['adaptive_rows'].get('tasks') == adaptive.tasks.tolist()):")
 edit('progress_policy.py',"        action = self._a_norm.unnormalize(norm_action.detach())",'''        if getattr(self._env, '_rotation_ready', False):
            with torch.no_grad():
                prediction = self._model.eval_phase(self._obs_norm.normalize(obs))
            self._env.queue_phase_prediction(prediction)
        action = self._a_norm.unnormalize(norm_action.detach())''')
 # Frozen replay policy must also supply its own phase prediction.
 p=P/'pipeline/progress_policy.py';s=p.read_text();needle="    def actions(self, obs, action, data):"
 # Hook is placed by the caller after inspection of the frozen-policy method.
 edit('train.py',"            from slow_loco_disabled import DisabledSlowLocoEnv as OmniWalkEnv",'''            if config.get('slow_loco_rotation_curriculum'):
                from rotation_slow_loco import RotationSlowLocoEnv as OmniWalkEnv
            else:
                from slow_loco_disabled import DisabledSlowLocoEnv as OmniWalkEnv''')
 p=P/'pipeline/train.py';s=p.read_text();needle="old['slow_loco_restored_curriculum']=new['slow_loco_restored_curriculum']"
 lines=s.splitlines();out=[]
 for line in lines:
  out.append(line)
  if needle in line:
   indent=line[:len(line)-len(line.lstrip())]
   out.extend([indent+"if new.get('slow_loco_rotation_curriculum'):",indent+"    from rotation_slow_loco import validate_spec as validate_rotation",indent+"    validate_rotation(new['slow_loco_rotation_curriculum'])",indent+"    old['slow_loco_rotation_curriculum']=new['slow_loco_rotation_curriculum']"])
 s='\n'.join(out)+'\n';s=s.replace("('slow_loco_disabled.py','disabled_limb_rules.py')", "('slow_loco_disabled.py','disabled_limb_rules.py','rotation_slow_loco.py')")
 p.write_text(s)
 shutil.copy2(ROOT/'Labs/RoboticMotionAE/rotation_slow_loco.py',P/'pipeline/rotation_slow_loco.py')
 (D/'curriculum-spec.json').write_text(json.dumps(spec,indent=2));print('Prepared rotation curriculum')
if __name__=='__main__':main()
