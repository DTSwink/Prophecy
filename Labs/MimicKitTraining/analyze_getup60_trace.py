"""Replay a captured GPU divergence in CPU MuJoCo; no policy or deployment edits."""
import json
from pathlib import Path
import mujoco
import numpy as np
r=Path('/workspace/mimickit_getup60')
z=np.load(r/'failure-trace.npz')
m=mujoco.MjModel.from_binary_path(str(r/'failure-trace-model.mjb'))
n=max(int(k.split('_')[0]) for k in z.files if k!='rows')+1
timeline=[]
for t in range(n):
 v=z[f'{t}_1_qvel'][0];j=int(np.argmax(np.abs(v)))
 timeline.append(dict(t=t,episode_time=float(z[f'{t}_1_episode_time'][0]),speed=float(v[j]),dof=j,
  joint=m.joint(int(m.dof_jntid[j])).name,ctrl_max=float(np.abs(z[f'{t}_1_ctrl'][0]).max()),
  act=float(z[f'{t}_1_qfrc_actuator'][0,j]),constraint=float(z[f'{t}_1_qfrc_constraint'][0,j]),bias=float(z[f'{t}_1_qfrc_bias'][0,j])))
print('TIMELINE',json.dumps(timeline),flush=True)
results=[]
for start in range(max(0,n-5),n):
 for mode in ('baseline','zero_warmstart','no_motors','safe_solref','implicit','240'):
  model=mujoco.MjModel.from_binary_path(str(r/'failure-trace-model.mjb'))
  if mode=='no_motors':model.actuator_gainprm[:]=0;model.actuator_biasprm[:]=0
  if mode=='safe_solref':model.geom_solref[:]=[.0175,2];model.jnt_solref[:]=[.02,1]
  if mode=='implicit':model.opt.integrator=mujoco.mjtIntegrator.mjINT_IMPLICIT
  if mode=='240':model.opt.timestep=1/240
  d=mujoco.MjData(model)
  for name in ('qpos','qvel','qacc_warmstart','qfrc_applied','xfrc_applied'):
   getattr(d,name)[:]=z[f'{start}_0_{name}'][0]
  if mode=='zero_warmstart':d.qacc_warmstart[:]=0
  d.ctrl[:]=z[f'{start}_1_ctrl'][0]
  before=float(np.abs(d.qvel).max());steps=[]
  for step in range(8 if mode=='240' else 2):
   mujoco.mj_step(model,d);j=int(np.abs(d.qvel).argmax())
   steps.append(dict(speed=float(d.qvel[j]),dof=j,act=float(d.qfrc_actuator[j]),constraint=float(d.qfrc_constraint[j]),bias=float(d.qfrc_bias[j])))
  results.append(dict(start=start,mode=mode,before=before,steps=steps,gpu=float(np.abs(z[f'{start}_1_qvel'][0]).max()),qvel_error=float(np.abs(d.qvel-z[f'{start}_1_qvel'][0]).max())))
report=dict(rows=z['rows'].tolist(),timeline=timeline,replays=results)
(r/'failure-trace-analysis.json').write_text(json.dumps(report,indent=2))
print('REPLAYS',json.dumps(results),flush=True)
