"""Replay the captured failure using CPU MuJoCo, without cloud allocation."""
from pathlib import Path
import sys,json
ROOT=Path(__file__).resolve().parents[2]
D=ROOT/'Saved/MimicKitSlowLoco/physics60-20261109'
sys.path.insert(0,str(D/'cpu-runtime'))
import mujoco as mj
import numpy as np
from scipy.spatial.transform import Rotation as R

def load():
    m=mj.MjModel.from_binary_path(str(D/'native-model.mjb'))
    z=np.load(D/'native-unstable-world.npz')
    q=z['before_joint_q'][0].astype(float).copy()
    v=z['before_joint_qd'][0].astype(float).copy()
    root=R.from_quat(q[3:7]);v[:3]-=np.cross(v[3:6],root.apply(m.body_ipos[1]))
    v[3:6]=root.inv().apply(v[3:6]);q[3:7]=np.roll(q[3:7],1)
    for j in range(m.njnt):
        if m.jnt_type[j]==mj.mjtJoint.mjJNT_BALL:
            s=m.jnt_qposadr[j]
            q[s:s+4]=np.roll((R.from_quat(np.roll(m.qpos0[s:s+4],-1))*R.from_quat(q[s:s+4])).as_quat(),1)
    ids=np.flatnonzero(m.actuator_biasprm[:,2]<0)
    dofs=np.array([m.jnt_dofadr[m.actuator_trnid[a,0]]+np.argmax(m.actuator_gear[a,:3]) for a in ids])
    return m,z,q,v,ids,dofs

def trial(integrator, bounded=True, steps=60):
    m,z,q,v,ids,dofs=load();gains=m.actuator_gainprm[ids,0].copy()
    caps=m.actuator_forcerange[ids,1]*z['enabled'][0]
    m.opt.integrator=integrator
    if bounded:
        m.dof_frictionloss[dofs]=caps
        m.actuator_gainprm[:]=0;m.actuator_biasprm[:]=0
    else:
        m.actuator_forcerange[ids,0]=-caps;m.actuator_forcerange[ids,1]=caps
    d=mj.MjData(m);d.qpos[:]=q;d.qvel[:]=v;d.ctrl[:]=z['ctrl'][0]
    rows=[]
    for k in range(steps):
        mj.mj_forward(m,d)
        if bounded:
            for row in range(d.nefc):
                if d.efc_type[row]!=mj.mjtConstraint.mjCNSTR_FRICTION_DOF:continue
                j=d.efc_id[row];a=int(np.flatnonzero(dofs==j)[0])
                d.efc_D[row]=m.opt.timestep*gains[a];d.efc_R[row]=1/d.efc_D[row]
                d.efc_aref[row]=(d.ctrl[ids[a]]-d.qvel[j])/m.opt.timestep
            mj.mj_fwdConstraint(m,d)
        M=np.zeros((m.nv,m.nv));mj.mj_fullM(m,M,d.qM)
        e=float(.5*d.qvel@M@d.qvel)
        if integrator==mj.mjtIntegrator.mjINT_EULER:mj.mj_Euler(m,d)
        else:mj.mj_implicit(m,d)
        rows.append(dict(step=k+1,peak=float(abs(d.qvel).max()),energy=e,finite=bool(np.isfinite(d.qvel).all())))
        if not rows[-1]['finite'] or rows[-1]['peak']>1e8:break
    return dict(integrator=int(integrator),bounded=bounded,rows=rows)

if __name__=='__main__':
    results=[trial(i,b) for b in [True,False] for i in [mj.mjtIntegrator.mjINT_EULER,mj.mjtIntegrator.mjINT_IMPLICITFAST,mj.mjtIntegrator.mjINT_IMPLICIT]]
    (D/'cpu-integrator-comparison.json').write_text(json.dumps(results,indent=2))
    for r in results:print(json.dumps(dict(integrator=r['integrator'],bounded=r['bounded'],first=r['rows'][:3],last=r['rows'][-1],peak=max(x['peak'] for x in r['rows']))))
