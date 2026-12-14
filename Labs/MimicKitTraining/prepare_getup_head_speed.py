"""Calibrate head/torso relative angular speed and patch the recovery package."""
import ast,json,pickle,hashlib,shutil
from pathlib import Path
import numpy as np
import torch,yaml
from scipy.spatial.transform import Rotation as R
from calibrate_getup_ee_speed import ROOT,PACKAGE,MJCFCharModel
from getup_head_speed import head_relative_speed,head_speed_failure


def once(s,a,b):
    assert s.count(a)==1,a[:100]
    return s.replace(a,b)


def calibrate():
    model=MJCFCharModel('cpu');model.load(str(PACKAGE/'assets/uefn/humanoid_uefn.xml'))
    names=model.get_body_names();head=names.index('head');torso=names.index('torso')
    assert model.get_parent_id(head)==torso
    clips=[]
    for side in ['front','back']:
        p=PACKAGE/f'motions/recovery/getUp_{side}_quick_robotic.pkl';d=pickle.loads(p.read_bytes())
        jr=model.dof_to_rot(torch.tensor(np.asarray(d['frames'])[:,6:],dtype=torch.float64)).numpy()
        # Head directly attaches to torso. Constant fixed joint-frame rotation
        # changes vector axes but not its magnitude. SLERP speed is constant
        # within each authored interval, so these are exact interval maxima.
        rot=R.from_quat(jr[:,head-1]);delta=(rot[1:]*rot[:-1].inv()).as_rotvec()
        speed=np.linalg.norm(delta,axis=-1)*float(d['fps']);index=int(speed.argmax())
        # Independent quaternion-dot geodesic distance check (sign invariant).
        q=jr[:,head-1];q=q/np.linalg.norm(q,axis=-1,keepdims=True)
        angle=2*np.arccos(np.clip(np.abs(np.sum(q[1:]*q[:-1],axis=-1)),0,1))
        np.testing.assert_allclose(angle*float(d['fps']),speed,atol=2e-6,rtol=2e-6)
        clips.append(dict(clip=p.stem,sha256=hashlib.sha256(p.read_bytes()).hexdigest(),
                          peak_rad_s=float(speed.max()),peak_deg_s=float(np.rad2deg(speed.max())),
                          interval_frames=[index,index+1],fps=float(d['fps'])))
    peak=max(c['peak_rad_s'] for c in clips)
    spec=dict(head_body='head',torso_body='torso',peak_rad_s=peak,cap_rad_s=peak*1.1,
              peak_deg_s=float(np.rad2deg(peak)),cap_deg_s=float(np.rad2deg(peak*1.1)),
              leeway_fraction=.1,first_tick=1,scope='all normal/perturbed/perturbed+ recoveries; common front/back maximum',
              metric='norm(omega_head_world - omega_torso_world)',
              reference='exact shortest-arc head-joint SLERP angular speed per authored interval; head direct child of torso',clips=clips)
    out=ROOT/'Saved/MimicKitShared60/getup';(out/'head-speed-limits.json').write_text(json.dumps(spec,indent=2))
    rng=np.random.default_rng(27);a=rng.normal(size=(128,3))*30;b=rng.normal(size=(128,3))*30
    t=lambda x:torch.tensor(x,dtype=torch.float64)
    np.testing.assert_allclose(head_relative_speed(t(a),t(a)).numpy(),0,atol=0)
    expected=np.linalg.norm(a-b,axis=-1);np.testing.assert_allclose(head_relative_speed(t(a),t(b)),expected)
    turn=R.from_rotvec([1,.3,-.2]);common=rng.normal(size=(128,3))*50
    np.testing.assert_allclose(head_relative_speed(t(turn.apply(a)+common),t(turn.apply(b)+common)),expected,atol=1e-12)
    assert head_relative_speed(t([[2,0,0]]),t([[-2,0,0]])).item()==4
    speeds=torch.tensor([0.,1.,1.01,2.,2.]);ticks=torch.tensor([1,1,1,0,1]);mask=torch.tensor([True,True,True,True,False])
    assert head_speed_failure(speeds,1.,mask,ticks).tolist()==[False,False,True,False,False]
    (out/'head-speed-tests.json').write_text(json.dumps(dict(passed=True,cases=128,rigid_spin_zero=True,
        vector_subtraction_before_norm=True,world_frame_invariant=True,threshold_boundary=True,tick0_exempt=True,tick1_active=True,scope=True)))
    return spec


def main():
    spec=calibrate();out=ROOT/'Saved/MimicKitShared60/getup'
    cfg=yaml.safe_load((PACKAGE/'prepared/env_config.yaml').read_text());assert 'getup_head_speed_termination' not in cfg['perturbed_motion']
    cfg['perturbed_motion']['getup_head_speed_termination']=spec
    (PACKAGE/'prepared/env_config.yaml').write_text(yaml.safe_dump(cfg,sort_keys=False))
    shutil.copy2(ROOT/'Labs/MimicKitTraining/getup_head_speed.py',PACKAGE/'pipeline/getup_head_speed.py')
    p=PACKAGE/'pipeline/perturbed_omni.py';s=p.read_text()
    s=once(s,"        self._perturb_cfg = dict(cfg)","""        self._perturb_cfg = dict(cfg)
        self._head_speed_settings = cfg.get('getup_head_speed_termination')
        if self._head_speed_settings:
            names = self._kin_char_model.get_body_names()
            self._head_speed_ids = [names.index(self._head_speed_settings[k]) for k in ('head_body','torso_body')]
            self._head_speed_cap = float(self._head_speed_settings['cap_rad_s'])""")
    s=once(s,'    def getup_ee_speeds(self):',"""    def getup_head_relative_speed(self):
        from getup_head_speed import head_relative_speed
        angular = self._engine.get_body_ang_vel(self._get_char_id())
        head, torso = self._head_speed_ids
        return head_relative_speed(angular[:, head], angular[:, torso])

    def getup_ee_speeds(self):""")
    s=once(s,'        lateral_failed = torch.zeros_like(failed)',"""        head_speed_failed = torch.zeros_like(failed)
        if self._head_speed_settings:
            from getup_head_speed import head_speed_failure
            head_speed_failed = head_speed_failure(self.getup_head_relative_speed(), self._head_speed_cap,
                                                   self._recovery_rows, ticks)
            failed |= head_speed_failed
            self._done_buf.copy_(torch.where(head_speed_failed, DoneFlags.FAIL.value, self._done_buf))
        lateral_failed = torch.zeros_like(failed)""")
    s=once(s,'        self._reset_reason.copy_(torch.where(ee_failed, 5, self._reset_reason))',"""        self._reset_reason.copy_(torch.where(ee_failed, 5, self._reset_reason))
        self._reset_reason.copy_(torch.where(head_speed_failed,
            torch.where(ee_failed, 7, 6), self._reset_reason))""")
    s=once(s,'        result = super().recovery_row_metadata(world)',"""        result = super().recovery_row_metadata(world)
        if self._head_speed_settings and bool(self._recovery_rows[world]):
            result['getup_head_speed_termination'] = dict(self._head_speed_settings)""")
    ast.parse(s);p.write_text(s)
    # Remove the obsolete EE-only recorder buffer; replay.py uses existing
    # world_velocities, including the optimized batched capture path.
    p=PACKAGE/'pipeline/observe.py';s=p.read_text()
    for block in ["        self.ee_speed_values=torch.empty((self.capacity,4),device=env._device) if getattr(env,'_ee_speed_settings',None) else None\n",
                  "        if self.ee_speed_values is not None:\n            self.ee_speed_values[i].copy_(self.env.getup_ee_speeds()[self.world])\n",
                  "        if self.ee_speed_values is not None:\n            metadata['frame_ee_root_relative_speed_m_s']=self.ee_speed_values[:n].cpu().tolist()\n",
                  "        if self.ee_speed_values is not None and self.prior_values is not None:\n            metadata['reset_reason_codes']['5'] = 'root-relative hand/foot speed exceeded (failure)'\n"]:
        s=once(s,block,'')
    ast.parse(s);p.write_text(s)
    plan=json.loads((out/'plan.json').read_text());plan['head_speed_termination']=spec;(out/'plan.json').write_text(json.dumps(plan,indent=2))
    print(json.dumps(spec,indent=2))


if __name__=='__main__':main()
