"""Captured-state diagnosis: solve the existing smooth implicit equation to convergence."""
import sys,json
from pathlib import Path
import numpy as np
from scipy.optimize import root
import reproduce_slow60_cpu as base
import mujoco as mj
base.load.__globals__['D']=base.D
# Select the newer, independently captured failure without overwriting the old evidence.
original_load=base.load
source=Path(base.__file__).read_text().split("if __name__")[0]
source=source.replace("'native-model.mjb'","'implicit-free-model.mjb'").replace("'native-unstable-world.npz'","'implicit-free-unstable-world.npz'")
scope={'__file__':base.__file__};exec(compile(source,base.__file__,'exec'),scope)
m,z,q,v,ids,dofs=scope['load']()
gains=m.actuator_gainprm[ids,0].copy();caps=m.actuator_forcerange[ids,1]*z['enabled'][0]
m.dof_frictionloss[dofs]=caps;m.actuator_gainprm[:]=0;m.actuator_biasprm[:]=0
d=mj.MjData(m);d.qpos[:]=q;d.qvel[:]=v;d.ctrl[:]=z['ctrl'][0]
scratch=mj.MjData(m);dt=m.opt.timestep;rows=[]
for k in range(180):
 mj.mj_forward(m,d);old=d.qvel.copy();M=np.zeros((m.nv,m.nv));mj.mj_fullM(m,M,d.qM)
 scratch.qpos[:]=d.qpos;mj.mj_fwdPosition(m,scratch)
 external=d.qfrc_smooth+d.qfrc_bias
 def residual(x):
  scratch.qvel[:]=x;mj.mj_fwdVelocity(m,scratch)
  return M@(x-old)+dt*(scratch.qfrc_bias-external)
 from types import SimpleNamespace
 x=old.copy()
 for _ in range(8):
  f=residual(x);eps=1e-5
  J=np.stack([(residual(x+np.eye(m.nv)[i]*eps)-residual(x-np.eye(m.nv)[i]*eps))/(2*eps) for i in range(m.nv)],axis=1)
  delta=np.linalg.solve(J,f)
  for j in range(8):
   candidate=x-delta/(2**j)
   if np.linalg.norm(residual(candidate)) < np.linalg.norm(f):break
  x=candidate
 solved=SimpleNamespace(x=x,nfev=0,message='Eight Newton iterations with backtracking')
 error=float(np.linalg.norm(residual(solved.x)))
 if error>1e-5:raise RuntimeError(('Not converged',k,error,solved.message))
 d.qacc_smooth[:]=(solved.x-old)/dt;d.qfrc_smooth[:]=M@d.qacc_smooth
 for row in range(d.nefc):
  if d.efc_type[row]!=mj.mjtConstraint.mjCNSTR_FRICTION_DOF:continue
  j=d.efc_id[row];a=int(np.flatnonzero(dofs==j)[0])
  d.efc_D[row]=dt*gains[a];d.efc_R[row]=1/d.efc_D[row];d.efc_aref[row]=(d.ctrl[ids[a]]-old[j])/dt
 mj.mj_fwdConstraint(m,d)
 d.qvel[:]=old+dt*d.qacc;mj.mj_integratePos(m,d.qpos,d.qvel,dt)
 row=dict(step=k,peak=float(abs(d.qvel).max()),residual=error,nfev=solved.nfev);rows.append(row)
 if k%20==0:print(row,flush=True)
 if row['peak']>10000:raise RuntimeError('Unstable despite converged implicit smooth step')
(base.D/'nonlinear-four-cpu-validation.json').write_text(json.dumps(rows,indent=2))
print('Converged CPU diagnostic passed',max(x['peak'] for x in rows))
