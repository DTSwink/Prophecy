"""User-requested full locomotion restoration and early recovery spread guard."""
import json,zipfile
from pathlib import Path
import yaml
ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'Saved/MimicKitShared60'

def edit(path,old,new):
    text=path.read_text(encoding='utf-8');assert text.count(old)==1,(path,old[:80])
    path.write_text(text.replace(old,new),encoding='utf-8')

lp=OUT/'loco/package';gp=OUT/'getup/package'
with zipfile.ZipFile(ROOT/'Saved/MimicKitIdleLive/snapshots/20261031_003531_loco329638/checkpoint.zip') as z:
    original=yaml.safe_load(z.read('env_config.yaml').decode().replace('/workspace/mimickit_trial','/workspace/mimickit_loco60'))
current=yaml.safe_load((lp/'prepared/env_config.yaml').read_text())
original['foot_foot_termination']=current['foot_foot_termination']
(lp/'prepared/env_config.yaml').write_text(yaml.safe_dump(original,sort_keys=False))
edit(lp/'pipeline/train.py',"                if name=='env_config.yaml':old['foot_foot_termination']=new['foot_foot_termination']", """                if name=='env_config.yaml':
                    old['foot_foot_termination']=new['foot_foot_termination']
                    # Explicit RunLR test -> original full locomotion continuation.
                    if old.get('runlr_only') and not new.get('runlr_only'):
                        assert a.resume_perturbed_motion and new['idle_row_fraction']==.07
                        assert new['perturbed_motion']['fraction']==.7
                        old.pop('runlr_only')
                        old['idle_row_fraction']=new['idle_row_fraction']""")
edit(lp/'pipeline/lossless_runtime.py','worlds=e.get_num_envs(),physics_hz=240,policy_hz=30,','worlds=e.get_num_envs(),physics_hz=round(1/eng.get_sim_timestep()),policy_hz=30,')

cfg=yaml.safe_load((gp/'prepared/env_config.yaml').read_text())
cfg['perturbed_motion']['getup_lateral_termination']['no_growth_above_limit_from_init']=True
(gp/'prepared/env_config.yaml').write_text(yaml.safe_dump(cfg,sort_keys=False))
edit(gp/'pipeline/getup_lateral.py',"def lateral_failure(pos, rot, ids, recovery_rows, ticks, settings):", "def lateral_failure(pos, rot, ids, recovery_rows, ticks, settings, initial=None):")
edit(gp/'pipeline/getup_lateral.py',"    return recovery_rows & (ticks >= settings['first_tick']) & (\n        (angle > settings['thigh_spread_degrees']) | (distance > settings['feet_separation_m']))", """    absolute = (ticks >= settings['first_tick']) & (
        (angle > settings['thigh_spread_degrees']) | (distance > settings['feet_separation_m']))
    growth = torch.zeros_like(absolute)
    if settings.get('no_growth_above_limit_from_init'):
        assert initial is not None
        # Each dimension has its own initial baseline and authored +5% limit.
        # Permit narrowing and initial poses already outside the authored range;
        # prohibit further widening above BOTH the baseline and the +5% cap.
        growth = (ticks > 0) & (
            ((angle > settings['thigh_spread_degrees']) & (angle > initial[:, 0])) |
            ((distance > settings['feet_separation_m']) & (distance > initial[:, 1])))
    return recovery_rows & (absolute | growth)""")
edit(gp/'pipeline/perturbed_omni.py',"        self._lateral_limits = cfg.get('getup_lateral_termination')", """        self._lateral_limits = cfg.get('getup_lateral_termination')
        self._lateral_initial = torch.zeros((self.get_num_envs(), 2), device=self._device)""")
edit(gp/'pipeline/perturbed_omni.py',"        self._prior_raw[env_ids] = 0.","""        if self._lateral_limits:
            from getup_lateral import lateral_measures
            measures = lateral_measures(self._engine.get_body_pos(char), self._engine.get_body_rot(char), self._lateral_ids)
            self._lateral_initial[env_ids] = torch.stack(measures, dim=-1)[env_ids]
        self._prior_raw[env_ids] = 0.""")
edit(gp/'pipeline/perturbed_omni.py',"                self._lateral_ids, self._recovery_rows, ticks, self._lateral_limits)","                self._lateral_ids, self._recovery_rows, ticks, self._lateral_limits, self._lateral_initial)")
edit(gp/'pipeline/perturbed_omni.py',"            result['getup_lateral_termination'] = dict(self._lateral_limits)","""            result['getup_lateral_termination'] = dict(self._lateral_limits,
                initial_thigh_spread_degrees=float(self._lateral_initial[world, 0]),
                initial_feet_separation_m=float(self._lateral_initial[world, 1]))""")
for k in ('loco','getup'):
    plan=json.loads((OUT/k/'plan.json').read_text())
    plan['full_locomotion' if k=='loco' else 'initial_lateral_growth_guard']=True
    (OUT/k/'plan.json').write_text(json.dumps(plan,indent=2))
note='''**November9 shared60 scope correction IN PROGRESS.** User explicitly requests full original locomotion, not the RunLR-only test. Old RunLR trainer stopped cleanly at334564_final; preserving latest checkpoint and sharedGPU. Restore original walk/run/idle and perturbation config from original329638 snapshot, retain60Hz/30Hz and tick6 foot-foot failure. Recovery remains running while preparing additional early lateral-spread failure: from first tick, either measure above BOTH its initialization value and authored+5% cap fails; existing tick15 absolute cap remains. No unrelated slow-loco changes. Do not restart the superseded RunLR-only run.\n\n'''
for file,marker in [(ROOT/'TrainingJournal.md','# Standalone training journal\n\n'),(ROOT/'Docs/Shared60Training.md','# Shared 60 Hz locomotion and recovery training\n\n')]:
    edit(file,marker,marker+note)
print('Prepared full locomotion and initial lateral growth guard')
