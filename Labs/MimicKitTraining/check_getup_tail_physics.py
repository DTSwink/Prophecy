"""Small diagnostic: exact recorded tail pose, root freedom and passive fall.

No policy training or checkpoint modification. Starts at rest deliberately;
this is a physics isolation test, not continuation of the recorded policy.
"""
import json
from pathlib import Path
import numpy as np,mujoco,mujoco_warp as mjw,warp as wp
from scipy.spatial.transform import Rotation as R
from native_bounded_motors import CoupledVelocityMotors
root=Path('/workspace/mimickit_getup60');source=json.loads((root/'tail-physics-input.json').read_text())
wp.init();wp.set_device('cuda:0')
m=mujoco.MjModel.from_binary_path(str(root/'failure-trace-model.mjb'))
m.opt.timestep=1/60;m.geom_solref[:]=[.0175,2];m.jnt_solref[:]=[.02,1]
act=m.actuator_biasprm[:,2]<0
assert np.isclose(m.actuator_gainprm[act,0].max(),12.5)
m.actuator_gainprm[act,0]*=8;m.actuator_biasprm[act,2]*=8
names=source['names'];pos=np.array(source['position']);rot=np.array(source['rotation'])
ids=[next(i for i in range(1,m.nbody) if m.body(i).name.endswith(n)) for n in names]
bybody=dict(zip(ids,range(len(ids))));qpos=m.qpos0.copy()
for b,i in bybody.items():
 j=m.body_jntadr[b];address=m.jnt_qposadr[j];kind=m.jnt_type[j]
 if kind==mujoco.mjtJoint.mjJNT_FREE:
  qpos[address:address+3]=pos[i];qpos[address+3:address+7]=np.roll(R.from_matrix(rot[i]).as_quat(),1)
 else:
  parent=m.body_parentid[b];parentrot=rot[bybody[parent]] if parent in bybody else np.eye(3)
  rest=R.from_quat(np.roll(m.body_quat[b],-1)).as_matrix()
  local=R.from_matrix(rest.T@parentrot.T@rot[i])
  if kind==mujoco.mjtJoint.mjJNT_BALL:qpos[address:address+4]=np.roll(local.as_quat(),1)
  else:qpos[address]=np.dot(local.as_rotvec(),m.jnt_axis[j])
cpu=mujoco.MjData(m);cpu.qpos[:]=qpos;mujoco.mj_forward(m,cpu)
fit=float(np.max(np.linalg.norm(cpu.xpos[ids]-pos,axis=-1)))
assert fit<1e-4,('Pose reconstruction mismatch',fit)
report=dict(recorded_run=source['run'],step=source['step'],row=source['row'],frame=source['frame'],pose_fit_m=fit,
            gravity=m.opt.gravity.tolist(),physics_hz=60,initial_velocities='zero for isolation test, not replay continuation',modes={})
for mode in ('ground_zero_velocity_targets','ground_motors_disabled','air_zero_velocity_targets'):
 model=mujoco.MjModel.from_binary_path(str(root/'failure-trace-model.mjb'))
 model.opt.timestep=1/60;model.geom_solref[:]=[.0175,2];model.jnt_solref[:]=[.02,1]
 model.actuator_gainprm[act,0]*=8;model.actuator_biasprm[act,2]*=8
 if mode.startswith('air'):model.geom_contype[:]=0;model.geom_conaffinity[:]=0
 if 'disabled' in mode:model.opt.disableflags |= mujoco.mjtDisableBit.mjDSBL_ACTUATION
 wm=mjw.put_model(model);data=mjw.make_data(model,nworld=1,nconmax=150,njmax=450)
 data.qpos.assign(qpos.astype(np.float32)[None]);data.qvel.zero_();data.ctrl.zero_()
 motor=CoupledVelocityMotors(wm,data,model);motor.install()
 assert np.all(motor.dof_ids>=6), 'A motor constrains the free root'
 cd=mujoco.MjData(model);samples=[]
 for t in range(61):
  if t in (0,6,15,30,60):
   cd.qpos[:]=data.qpos.numpy()[0];cd.qvel[:]=data.qvel.numpy()[0];mujoco.mj_forward(model,cd)
   com=np.einsum('b,bi->i',model.body_mass,cd.xipos)/model.body_mass.sum()
   samples.append(dict(tick=t,seconds=t/60,com=com.tolist(),head_height=float(cd.xpos[ids[names.index('head')],2]),
       root_height=float(cd.xpos[ids[0],2]),finite=bool(np.isfinite(cd.qpos).all())))
  if t<60:mjw.step(wm,data)
 assert all(s['finite'] for s in samples)
 result=dict(samples=samples,motor_dofs=sorted(motor.dof_ids.tolist()),motor_max_residual_nm=float(motor.stats.numpy()[:,0].max()))
 if mode.startswith('air'):
  expected=np.array(samples[0]['com'])+np.array(model.opt.gravity)*(60*61/2)*(1/60)**2
  result['ballistic_error_m']=float(np.linalg.norm(np.array(samples[-1]['com'])-expected))
  assert result['ballistic_error_m']<.002,result
 report['modes'][mode]=result;motor.restore();print(mode,json.dumps(result),flush=True)
(root/'tail-physics-report.json').write_text(json.dumps(report,indent=2));print('TAIL PHYSICS CHECK PASSED',flush=True)
