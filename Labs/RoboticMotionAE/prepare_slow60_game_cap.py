"""Prepare the gameplay body-speed ceiling; never changes live trainers."""
import hashlib,json,shutil
from pathlib import Path
import yaml

ROOT=Path(__file__).resolve().parents[2]
D=ROOT/'Saved/MimicKitSlowLoco/physics60-20261109'
P=ROOT/'Saved/MimicKitSlowLoco/package'

def prepare():
    # Restore original native integration: the free-implicit experiment failed.
    for name in ('native_bounded_motors.py','native_uefn_engine.py'):
        shutil.copy2(D/'before-free-implicit/pipeline'/name,P/'pipeline'/name)
    shutil.copy2(ROOT/'Labs/MimicKitTraining/native_body_speed_cap.py',P/'pipeline/native_body_speed_cap.py')
    f=P/'pipeline/native_bounded_motors.py';s=f.read_text(encoding='utf-8')
    anchor='        forward._advance(m,d,d.qacc)'
    assert s.count(anchor)==1
    s=s.replace(anchor,"        acceleration = self.game_cap.acceleration() if hasattr(self, 'game_cap') else d.qacc\n        forward._advance(m,d,acceleration)")
    f.write_text(s,encoding='utf-8')
    f=P/'pipeline/native_uefn_engine.py';s=f.read_text(encoding='utf-8')
    anchor='            self._uefn_motors.install()'
    assert s.count(anchor)==1
    s=s.replace(anchor,"""            speed_cap = self._native_config.get('uefn_game_body_angular_speed_limit_rad_s')
            if speed_cap is not None:
                assert np.isfinite(speed_cap) and speed_cap > 0
                from native_body_speed_cap import BodySpeedCap
                self._uefn_motors.game_cap = BodySpeedCap(solver.mjw_model,data,m,limit=float(speed_cap))
"""+anchor)
    anchor="            motor_gain_scale=gain_scale,"
    assert s.count(anchor)==1
    s=s.replace(anchor,"""            gameplay_body_angular_speed_limit_rad_s=self._native_config.get('uefn_game_body_angular_speed_limit_rad_s'),
            gameplay_speed_cap_source=self._native_config.get('uefn_game_body_speed_cap_source'),
            gameplay_speed_cap_method='parent_first_generalized_velocity_projection_before_position_step',
"""+anchor)
    anchor="        if stats[:, 1].max() > self._solver.mjw_data.njmax:"
    assert s.count(anchor)==1
    s=s.replace(anchor,"""        if hasattr(motor, 'game_cap'):
            cap_stats = motor.game_cap.stats.numpy()
            self.native_solver_diagnostics.update(
                gameplay_speed_cap_uncapped_peak_rad_s=float(cap_stats[:,0].max()),
                gameplay_speed_cap_body_hits=int(cap_stats[:,1].sum()))
"""+anchor)
    s=s.replace('all eight native physics substeps remain unchanged.','the configured native physics substeps remain unchanged.')
    f.write_text(s,encoding='utf-8')
    # Configuration records the measured gameplay setting and its provenance.
    rig=ROOT/'Saved/MimicKitUEFN/source-rig.json'
    def find_caps(value):
        if isinstance(value,dict):
            for key,item in value.items():
                if key=='max_angular_velocity_rad_s':yield float(item)
                else:yield from find_caps(item)
        elif isinstance(value,list):
            for item in value:yield from find_caps(item)
    caps=list(find_caps(json.loads(rig.read_text(encoding='utf-8'))))
    assert len(caps)==23 and len(set(caps))==1,caps
    f=P/'prepared/engine_config.yaml';cfg=yaml.safe_load(f.read_text())
    cfg.pop('uefn_implicit_free_bias',None)
    cfg['uefn_game_body_angular_speed_limit_rad_s']=caps[0]
    cfg['uefn_game_body_speed_cap_source']=dict(file='Saved/MimicKitUEFN/source-rig.json',sha256=hashlib.sha256(rig.read_bytes()).hexdigest(),bodies=23)
    f.write_text(yaml.safe_dump(cfg,sort_keys=False),encoding='utf-8')
    f=P/'pipeline/train.py';s=f.read_text(encoding='utf-8')
    old="                            if new.get('uefn_implicit_free_bias'):\n                                old['uefn_implicit_free_bias']=True"
    if old in s:
        s=s.replace(old,"""                            # Match the frozen gameplay speed ceiling for passive limbs.
                            for key in ('uefn_game_body_angular_speed_limit_rad_s','uefn_game_body_speed_cap_source'):
                                if key in new:old[key]=new[key]""")
    assert "old['uefn_implicit_free_bias']" not in s
    s=s.replace("'native_implicit_bias.py'","'native_body_speed_cap.py'")
    f.write_text(s,encoding='utf-8')
    report=dict(prepared=True,deployed=False,limit_rad_s=caps[0],source=cfg['uefn_game_body_speed_cap_source'],
                integration='original native bounded motor integration; no free-implicit experiment',
                limitation='Matches the gameplay ceiling with an articulation-compatible projection; not bit-identical to Jolt stepping.')
    (D/'game-cap-prepared.json').write_text(json.dumps(report,indent=2))
    print(json.dumps(report))

if __name__=='__main__':prepare()
