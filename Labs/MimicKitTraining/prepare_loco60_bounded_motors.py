"""Apply the recovery-proven 60 Hz motor integration to full locomotion."""
import json,shutil
from pathlib import Path
import yaml
ROOT=Path(__file__).resolve().parents[2];OUT=ROOT/'Saved/MimicKitShared60'
p=OUT/'loco/package';g=OUT/'getup/package'
text=(g/'pipeline/native_uefn_engine.py').read_text()
anchor='        self._body_velocity = module.BodyVelocity(solver)'
assert text.count(anchor)==1
text=text.replace(anchor,anchor+'''
        self._foot_contacts = None
        if self._native_config.get('track_foot_foot_contact'):
            from foot_contact_termination import FootContacts
            self._foot_contacts = FootContacts(self)
''')
text=text.replace('    def _simulate(self):\n        super()._simulate()', '    def _simulate(self):\n        if self._foot_contacts is not None:self._foot_contacts.clear()\n        super()._simulate()')
(p/'pipeline/native_uefn_engine.py').write_text(text)
shutil.copy2(g/'pipeline/native_bounded_motors.py',p/'pipeline/native_bounded_motors.py')
f=p/'prepared/engine_config.yaml';c=yaml.safe_load(f.read_text());c.update(uefn_bounded_velocity_motors=True,uefn_velocity_gain_scale=1.,uefn_preserve_solref_stiffness=False);f.write_text(yaml.safe_dump(c,sort_keys=False))
f=p/'pipeline/train.py';text=f.read_text();anchor="                        old['uefn_preserve_solref_stiffness']=False"
assert text.count(anchor)==1
text=text.replace(anchor,anchor+"\n                        assert new['uefn_bounded_velocity_motors'] and new['uefn_velocity_gain_scale']==1.\n                        old.update(uefn_bounded_velocity_motors=True,uefn_velocity_gain_scale=1.)")
(f).write_text(text)
# The optimized native actuator/implicitfast kernels are replaced by the bounded
# solve. Keep reward/reference/kick batching; use upstream physics factorization.
f=p/'pipeline/lossless_runtime.py';text=f.read_text();start=text.index('    sp=SparseActuators(');end=text.index("    if getattr(e, '_runlr_only'",start)
block=text[start:end]
text=text[:start]+'''    bounded=bool(eng._native_config.get('uefn_bounded_velocity_motors'))
    if bounded:
        eng._build_graphs()
    else:
'''+''.join('    '+line+'\n' for line in block.splitlines())+text[end:]
start=text.index('    return dict(versions=versions,worlds=e.get_num_envs()')
text=text[:start]+'''    return dict(versions=versions,worlds=e.get_num_envs(),physics_hz=round(1/eng.get_sim_timestep()),policy_hz=30,
        bounded_implicit_motors=bounded,
        precision='FP32 highest; TF32 disabled',
        physics_kernel_intercepts=None if bounded else sp.hits,
        optimizer_and_kl='unchanged eager execution',
        evaluation_reward='unchanged eager path',reference_done_graphs=True)
'''
f.write_text(text)
plan=json.loads((OUT/'loco/plan.json').read_text());plan['bounded_implicit_motors']=True;plan['timestep_safe_solref']=True
(OUT/'loco/plan.json').write_text(json.dumps(plan,indent=2))
print('Prepared full locomotion with the same original-gain bounded motor integration as recovery')
