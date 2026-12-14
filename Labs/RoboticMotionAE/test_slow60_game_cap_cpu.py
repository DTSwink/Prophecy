"""Diagnostic only: apply the frozen gameplay body's angular-speed cap."""
import json,numpy as np
import reproduce_slow60_cpu as b
import mujoco as mj
def cap_velocity(m,d,velocity,limit):
 v=velocity.copy();world=np.zeros((m.nbody,3));touched=0
 for body in range(1,m.nbody):
  omega=world[m.body_parentid[body]].copy()
  for j in range(m.body_jntadr[body],m.body_jntadr[body]+m.body_jntnum[body]):
   a=m.jnt_dofadr[j];kind=m.jnt_type[j]
   if kind==mj.mjtJoint.mjJNT_FREE:a+=3;kind=mj.mjtJoint.mjJNT_BALL
   if kind==mj.mjtJoint.mjJNT_BALL:
    axes=d.cdof[a:a+3,:3].T;candidate=omega+axes@v[a:a+3]
    if np.linalg.norm(candidate)>limit:
     target=candidate*limit/np.linalg.norm(candidate);v[a:a+3]=axes.T@(target-omega);touched+=1
    omega+=axes@v[a:a+3]
   elif kind==mj.mjtJoint.mjJNT_HINGE:
    axis=d.cdof[a,:3];dot=axis@omega
    radius=np.sqrt(max(0,dot*dot+limit*limit-omega@omega))
    previous=v[a];v[a]=np.clip(v[a],-dot-radius,-dot+radius);touched+=int(previous!=v[a]);omega+=axis*v[a]
  world[body]=omega
 return v,touched

if __name__=='__main__':
 m,z,q,v,ids,dofs=b.load();gains=m.actuator_gainprm[ids,0].copy();caps=m.actuator_forcerange[ids,1]*z['enabled'][0]
 m.dof_frictionloss[dofs]=caps;m.actuator_gainprm[:]=0;m.actuator_biasprm[:]=0
 d=mj.MjData(m);d.qpos[:]=q;d.qvel[:]=v;d.ctrl[:]=z['ctrl'][0]
 rows=[]
 for k in range(180):
  mj.mj_forward(m,d)
  for row in range(d.nefc):
   if d.efc_type[row]!=mj.mjtConstraint.mjCNSTR_FRICTION_DOF:continue
   j=d.efc_id[row];a=int(np.flatnonzero(dofs==j)[0]);d.efc_D[row]=m.opt.timestep*gains[a];d.efc_R[row]=1/d.efc_D[row];d.efc_aref[row]=(d.ctrl[ids[a]]-d.qvel[j])/m.opt.timestep
  mj.mj_fwdConstraint(m,d)
  d.qvel[:],count=cap_velocity(m,d,d.qvel+m.opt.timestep*d.qacc,62.831851959228516)
  mj.mj_integratePos(m,d.qpos,d.qvel,m.opt.timestep)
  rows.append(dict(tick=k,peak=float(abs(d.qvel).max()),capped=count))
  if not np.isfinite(d.qvel).all() or rows[-1]['peak']>500:raise RuntimeError(rows[-1])
 (b.D/'game-cap-cpu-diagnostic.json').write_text(json.dumps(rows,indent=2))
 print('Passed',max(x['peak'] for x in rows),'cap steps',sum(x['capped']>0 for x in rows))
