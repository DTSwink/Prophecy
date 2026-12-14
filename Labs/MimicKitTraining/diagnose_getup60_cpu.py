"""Bounded frozen-state numerical diagnosis, no learning or checkpoint writes."""
import mujoco,numpy as np,json
from pathlib import Path
r=Path('/workspace/mimickit_getup60');z=np.load(r/'instability-start.npz')
cases=['240','60','60_safe','60_no_motors','60_no_limits','60_armature_001','60_armature_01','60_implicit']
reports=[]
for kind in cases:
 m=mujoco.MjModel.from_binary_path(str(r/'instability-model.mjb'))
 m.opt.timestep=1/(240 if kind=='240' else 60)
 if kind in ('60_safe','60_no_motors','60_no_limits'):
  m.geom_solref[:]=[.0175,2.];m.jnt_solref[:]=[.02,1.]
 if kind=='60_no_motors':m.actuator_gainprm[:]=0;m.actuator_biasprm[:]=0
 if kind=='60_no_limits':m.jnt_limited[:]=0
 if kind.startswith('60_armature'):m.dof_armature[6:]=.001 if kind.endswith('_001') else .01
 if kind=='60_implicit':m.opt.integrator=mujoco.mjtIntegrator.mjINT_IMPLICIT
 outcome=[]
 for row in [9,26,41,44]:
  d=mujoco.MjData(m)
  for name in z.files:getattr(d,name)[:]=z[name][row]
  peak=0.;bad=False;first=None
  for tick in range(120 if kind=='240' else 30):
   mujoco.mj_step(m,d);peak=max(peak,float(np.abs(d.qvel).max()))
   if tick==0:
    j=int(np.abs(d.qvel).argmax());first=dict(dof=j,joint=m.joint(int(m.dof_jntid[j])).name,qvel=float(d.qvel[j]),actuation=float(d.qfrc_actuator[j]),constraint=float(d.qfrc_constraint[j]),bias=float(d.qfrc_bias[j]),inertia=float(m.dof_M0[j]))
   if not np.isfinite(d.qvel).all() or np.abs(d.qvel).max()>10000 or d.warning.number.sum():bad=True;break
  outcome.append(dict(row=row,unstable=bad,peak_speed=peak,simulated_seconds=(tick+1)*m.opt.timestep,first=first))
 reports.append(dict(variant=kind,rows=outcome));print(json.dumps(reports[-1]),flush=True)
(r/'cpu-instability-diagnosis.json').write_text(json.dumps(reports,indent=2))
