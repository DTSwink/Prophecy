"""Patch only the current recovery package; keep other trainer packages intact."""
import ast,json,shutil
from pathlib import Path
import yaml
ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'Saved/MimicKitShared60/getup';P=OUT/'package'

def once(s,old,new):
    assert s.count(old)==1,old[:100]
    return s.replace(old,new)

def main():
    spec=json.loads((OUT/'ee-speed-limits.json').read_text())
    cfg=yaml.safe_load((P/'prepared/env_config.yaml').read_text())
    if 'getup_ee_speed_termination' not in cfg['perturbed_motion']:
        cfg['perturbed_motion']['getup_ee_speed_termination']=spec
        (P/'prepared/env_config.yaml').write_text(yaml.safe_dump(cfg,sort_keys=False))
        shutil.copy2(ROOT/'Labs/MimicKitTraining/getup_ee_speed.py',P/'pipeline/getup_ee_speed.py')
        path=P/'pipeline/perturbed_omni.py';s=path.read_text()
        s=once(s,"        self._perturb_cfg = dict(cfg)","""        self._perturb_cfg = dict(cfg)
            self._ee_speed_settings = cfg.get('getup_ee_speed_termination')
            if self._ee_speed_settings:
                names = self._kin_char_model.get_body_names()
                self._ee_speed_ids = [names.index(n) for n in ['pelvis'] + self._ee_speed_settings['body_order']]
                limits = self._ee_speed_settings['limits_m_s']
                self._ee_speed_caps = torch.tensor([limits['hands']]*2+[limits['feet']]*2, device=self._device)
    """)
        s=once(s,'    def _update_done(self):',"""    def getup_ee_speeds(self):
            from getup_ee_speed import relative_ee_speeds
            char = self._get_char_id(); ids = self._ee_speed_ids
            return relative_ee_speeds(self._engine.get_body_pos(char)[:, ids],
                self._engine.get_body_rot(char)[:, ids], self._engine.get_body_vel(char)[:, ids],
                self._engine.get_body_ang_vel(char)[:, ids], self._body_com[:, ids])

        def _update_done(self):""")
        s=once(s,'        lateral_failed = torch.zeros_like(failed)',"""        ee_failed = torch.zeros_like(failed)
            if self._ee_speed_settings:
                from getup_ee_speed import ee_speed_failure
                ee_failed = ee_speed_failure(self.getup_ee_speeds(), self._ee_speed_caps,
                                             self._recovery_rows, ticks)
                failed |= ee_failed
                self._done_buf.copy_(torch.where(ee_failed, DoneFlags.FAIL.value, self._done_buf))
            lateral_failed = torch.zeros_like(failed)""")
        s=once(s,'        if success_value:\n            # Exactly',"""        # Distinct replay reason for normal AND perturbed rows; FAIL takes
            # precedence over simultaneous success and uses the existing penalty once.
            self._reset_reason.copy_(torch.where(ee_failed, 5, self._reset_reason))
            if success_value:
                # Exactly""")
        s=once(s,"        result = super().recovery_row_metadata(world)","""        result = super().recovery_row_metadata(world)
            if self._ee_speed_settings and bool(self._recovery_rows[world]):
                result['getup_ee_speed_termination'] = dict(self._ee_speed_settings)""")
        ast.parse(s);path.write_text(s)
    # Display speeds are reconstructed by replay.py from already recorded
    # world_velocities; no extra recorder buffer or per-tick GPU work.
    plan=json.loads((OUT/'plan.json').read_text());plan['ee_speed_termination']=spec
    (OUT/'plan.json').write_text(json.dumps(plan,indent=2))
    print('Recovery EE speed patch prepared',spec['limits_m_s'])

if __name__=='__main__':main()
