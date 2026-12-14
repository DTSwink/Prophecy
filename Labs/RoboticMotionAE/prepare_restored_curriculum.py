"""Prepare a scoped curriculum restoration; no local ML imports."""
from pathlib import Path
import ast,json,zipfile,yaml

ROOT=Path(__file__).resolve().parents[2]
P=ROOT/'Saved/MimicKitSlowLoco/package'
D=ROOT/'Saved/MimicKitSlowLoco/restored-curriculum-20261108'
D.mkdir(exist_ok=True)

def edit(name,old,new,count=1):
    p=P/name;s=p.read_text(encoding='utf-8');assert s.count(old)==count,(name,old,s.count(old))
    s=s.replace(old,new)
    if p.suffix=='.py':ast.parse(s)
    p.write_text(s,encoding='utf-8')

with zipfile.ZipFile(ROOT/'Saved/MimicKitSlowLoco/crawl-only-experiment-20261102/main-source.zip') as z:
    legacy=yaml.safe_load(z.read('prepared/env_config.yaml'))
spec=dict(version=1,legacy_mse_weights=legacy['absolute_loss_calibration']['weights'],
          legacy_episode_seconds=10.,learned_crawl_episode_seconds=20.,
          legacy_crawl_recenter_ticks=130,legacy_other_recenter_ticks=70,
          disabled_leg_friction=.5,disabled_arm_friction=1.,no_crawl_arm_disabling=True,
          preserve_learned_moving_crawl_both_legs=True)
p=P/'prepared/env_config.yaml';c=yaml.safe_load(p.read_text(encoding='utf-8'))
c['slow_loco_crawl_only_experiment']=False;c['slow_loco_restored_curriculum']=spec
p.write_text(yaml.safe_dump(c,sort_keys=False),encoding='utf-8')
(D/'spec.json').write_text(json.dumps(spec,indent=2))

edit('pipeline/disabled_limb_rules.py',"name == 'crawl' and (0 in combo or 1 in combo)","name.startswith('crawl') and (0 in combo or 1 in combo)")
edit('pipeline/disabled_limb_rules.py',"(name == 'crawl' and count == 3)","(name.startswith('crawl') and count == 3)")
edit('pipeline/slow_loco_env.py','        self.box_half_extents = None','        self.box_half_extents = None\n        self.box_rows = None')
edit('pipeline/slow_loco_env.py','            return outside(actual, self.target, self.box_half_extents)','            hit = outside(actual, self.target, self.box_half_extents)\n            return torch.where(self.box_rows, hit, self.sphere_failed(actual)) if self.box_rows is not None else hit')
edit('pipeline/slow_loco_env.py','allowed = eligible[eligible != 0] if cohort == 3 else eligible','allowed = eligible[eligible > 1] if cohort == 3 else eligible')
# Fixed curriculum motion identities must survive the superclass reset path.
edit('pipeline/slow_loco_env.py',"and not getattr(self, '_crawl_only_experiment', False):","and not getattr(self, '_crawl_only_experiment', False) and not hasattr(self, '_prepared_cohort'):")

edit('pipeline/slow_loco_disabled.py','        self._reference_motion_starts=','        self._restored_spec=config.get("slow_loco_restored_curriculum")\n        self._reference_motion_starts=')
edit('pipeline/slow_loco_disabled.py','        # Explicit moving-crawl pelvis tolerance;','        self._legacy_target_radii_sq=self._target_radii_sq.clone()\n        # Explicit moving-crawl pelvis tolerance;')
edit('pipeline/slow_loco_disabled.py','        # Defaults valid even before the first reset/observation shape probe.','        if self._restored_spec:\n            from restored_curriculum import configure\n            configure(self)\n        # Defaults valid even before the first reset/observation shape probe.')
edit('pipeline/slow_loco_disabled.py',"        self._body_friction_scale[ids[:,None],self._friction_body_ids[None,:]]=torch.where(\n            self._body_by_code[codes].squeeze(-1),1.,.5)","        dead=~self._body_by_code[codes].squeeze(-1)\n        if self._restored_spec:dead &= self._friction_leg_mask\n        self._body_friction_scale[ids[:,None],self._friction_body_ids[None,:]]=torch.where(dead,.5,1.)")
edit('pipeline/slow_loco_disabled.py','        ids=env_ids[self._injured[env_ids]]\n        if len(ids) and not self._reference_motion_starts:', '        bank_rows=self._bank_start_rows if self._restored_spec else (self._injured & (not self._reference_motion_starts))\n        ids=env_ids[bank_rows[env_ids]]\n        if len(ids):',count=2)
edit('pipeline/slow_loco_disabled.py','        return terms\n\n    def _update_reward', '        if self._restored_spec:terms *= self._row_mse_scale\n        return terms\n\n    def _update_reward')
edit('pipeline/slow_loco_disabled.py','        super()._update_done()\n        from envs.base_env import DoneFlags','        super()._update_done()\n        from envs.base_env import DoneFlags\n        if self._restored_spec:\n            timed=self._time_buf>=self._row_episode_seconds\n            self._done_buf[timed & (self._done_buf==DoneFlags.NULL.value)]=DoneFlags.TIME.value')
edit('pipeline/slow_loco_disabled.py','        return selected[:limit]','        if self._restored_spec:\n            # Rotate across ALL motion/cohort groups, instead of permanently truncating the first eight.\n            return [selected[(selection_round*limit+k)%len(selected)] for k in range(min(limit,len(selected)))]\n        return selected[:limit]')
edit('pipeline/slow_loco_disabled.py',"        if self._reference_motion_starts:\n            start['initialization_type']='reference_motion'", "        reference_start=not bool(self._bank_start_rows[w]) if self._restored_spec else self._reference_motion_starts\n        if reference_start:\n            start['initialization_type']='reference_motion'\n        elif self._restored_spec:\n            start['initialization_type']='random_disabled_limb_pose'")
edit('pipeline/slow_loco_disabled.py','        return dict(**start,row_type=label','        result=dict(**start,row_type=label')
edit('pipeline/slow_loco_disabled.py','initial_pose_bank_index=int(self._init_selection[w]) if count and not self._reference_motion_starts else None)','initial_pose_bank_index=int(self._init_selection[w]) if count and not reference_start else None)\n        if self._restored_spec:\n            from restored_curriculum import row_metadata\n            result.update(row_metadata(self,w))\n        return result')
edit('pipeline/progress_policy.py',"scale = w.box_half_extents if w.box_half_extents is not None else w.radius[:, None].clamp_min(.01)","scale = w.box_half_extents if w.box_half_extents is not None else w.radius[:, None].clamp_min(.01)\n    if w.box_rows is not None:scale=torch.where(w.box_rows[:,None],scale,w.radius[:,None].clamp_min(.01))")
edit('pipeline/progress_policy.py','(1-env._time_buf/env._episode_length).clamp(0, 1)','(1-env._time_buf/getattr(env,"_row_episode_seconds",env._episode_length)).clamp(0, 1)')
edit('pipeline/observe.py',"                row_info = getattr(self, 'equipment_metadata', {})","                row_info = getattr(self, 'equipment_metadata', {})\n                if 'row_loss_weights' in row_info:metadata['loss_weights']=row_info['row_loss_weights']")
# Explicit and bounded checkpoint migration, in both launcher validation branches.
edit('pipeline/train.py',"assert new[key] is True and new.get('slow_loco_disabled_curriculum')\n                            old[key]=True", "assert isinstance(new[key],bool) and new.get('slow_loco_disabled_curriculum')\n                            old[key]=new[key]")
edit('pipeline/train.py',"assert config.get('slow_loco_crawl_only_experiment') is True", "assert config.get('slow_loco_crawl_only_experiment') is True or config.get('slow_loco_restored_curriculum')")
needle="if name=='env_config.yaml' and new.get('slow_loco_reference_motion_starts'):"
p=P/'pipeline/train.py';s=p.read_text(encoding='utf-8');lines=s.splitlines();out=[];n=0
for line in lines:
    if line.strip()==needle:
        indent=line[:len(line)-len(line.lstrip())]
        out.extend([indent+"if name=='env_config.yaml' and new.get('slow_loco_restored_curriculum'):",indent+"    from restored_curriculum import validate_spec",indent+"    validate_spec(new['slow_loco_restored_curriculum'])",indent+"    old['slow_loco_restored_curriculum']=new['slow_loco_restored_curriculum']",indent+"    old['slow_loco_crawl_only_experiment']=False"]);n+=1
    out.append(line)
assert n==2;s='\n'.join(out)+'\n';ast.parse(s);p.write_text(s,encoding='utf-8')
print('Prepared scoped full-curriculum restoration')
