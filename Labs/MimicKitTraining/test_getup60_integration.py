"""Bounded full-shape discarded updates on the shared GPU before launch."""
import sys,os,json,time,hashlib
from pathlib import Path
root=Path(sys.argv[1]);kind=sys.argv[2];worlds=int(sys.argv[3])
sys.path[:0]=[str(root/'pipeline'),str(root/'MimicKit/mimickit')]
os.environ.setdefault('PYGLET_HEADLESS','true')
import torch,numpy as np,warp as wp,yaml
from perturbed_omni import PerturbedOmniEnv
from omni_policy import OmniPPOAgent
from resume import restore
from util import mp_util

def main():
 torch.set_num_threads(1);torch.set_num_interop_threads(1);wp.init();wp.set_device('cuda:0');mp_util.init(0,1,'cuda:0',6797)
 os.chdir(root/'MimicKit');torch.manual_seed(20261109);np.random.seed(20261109)
 cfg,ec,ac=[yaml.safe_load((root/f'prepared/{n}_config.yaml').read_text()) for n in ('env','engine','agent')]
 if '--bounded-motors' in sys.argv:
  import native_uefn_engine
  from native_bounded_motors import CoupledVelocityMotors
  original_build=native_uefn_engine.NativeUefnEngine._build_solver
  def build(self):
   original_build(self)
   s=self._solver
   self._uefn_motors=CoupledVelocityMotors(s.mjw_model,s.mjw_data,s.mj_model)
   self._uefn_motors.install()
  native_uefn_engine.NativeUefnEngine._build_solver=build
  ec['uefn_velocity_gain_scale']=1.
 if '--standard-solref' in sys.argv:ec['uefn_preserve_solref_stiffness']=False
 e=PerturbedOmniEnv(cfg,ec,worlds,'cuda:0',False);eng=e._engine
 assert eng._sim_steps==2 and abs(eng._solver.mj_model.opt.timestep-1/60)<1e-10
 agent=OmniPPOAgent(ac,e,'cuda:0');restored=restore(agent,root/'diagnostic-resume.zip')
 tests={}
 if kind=='getup':
  m=eng._solver.mj_model;baseline=np.load(root/'instability-start.npz')
  import mujoco
  old=mujoco.MjModel.from_binary_path(str(root/'instability-model.mjb'))
  for field in ('actuator_forcerange','actuator_forcelimited','jnt_actfrcrange','jnt_actfrclimited','body_mass','body_inertia','dof_armature','dof_damping','dof_frictionloss'):
   np.testing.assert_array_equal(getattr(m,field),getattr(old,field),err_msg=field)
  assert eng.velocity_gain_report['scale']==ec['uefn_velocity_gain_scale']
  tests['native_gain_adjustment']=eng.velocity_gain_report
 if kind=='loco':
  from foot_contact_termination import install_environment,mark_contacts
  install_environment(e,cfg['foot_foot_termination'])
  assert e._idle_rows==0 and not e._perturbed_rows.any() and not e._recovery_rows.any()
  monitor=eng._foot_contacts;side=monitor.side.numpy();left=int(np.flatnonzero(side==1)[0]);right=int(np.flatnonzero(side==2)[0]);other=int(np.flatnonzero(side==0)[0])
  hit=wp.zeros(worlds,dtype=int,device='cuda:0')
  count=wp.array([4],dtype=int,device='cuda:0');geoms=wp.array([[left,right],[right,left],[left,right],[left,other]],dtype=wp.vec2i,device='cuda:0')
  m=eng._solver.mj_model
  assert (m.geom_contype[left]&m.geom_conaffinity[right]) or (m.geom_contype[right]&m.geom_conaffinity[left]),'Foot pair filtered from collision detection'
  bodies=sorted([int(m.geom_bodyid[left]),int(m.geom_bodyid[right])]);assert (bodies[0]<<16)+bodies[1] not in m.exclude_signature,'Foot pair excluded'
  ids=wp.array([0,1,2,3],dtype=int,device='cuda:0');dist=wp.array([0.,-.002,.001,-.002],dtype=float,device='cuda:0')
  wp.launch(mark_contacts,dim=4,inputs=[count,geoms,ids,dist,monitor.side,hit],device='cuda:0')
  assert hit.numpy()[:4].tolist()==[1,1,0,0]
  # OR across substeps: the second scan cannot clear an earlier collision.
  dist.fill_(1.);wp.launch(mark_contacts,dim=4,inputs=[count,geoms,ids,dist,monitor.side,hit],device='cuda:0')
  assert hit.numpy()[:4].tolist()==[1,1,0,0]
  e.reset();eng._foot_contacts.tensor.fill_(1)
  e._time_buf.fill_(5/30);e._update_done();assert not (e._reset_reason==4).any()
  e._time_buf.fill_(6/30);e._update_done();assert (e._reset_reason==4).all() and (e._done_buf==1).all()
  eng._foot_contacts.clear();assert not eng._foot_contacts.tensor.any()
  tests['foot_contact']=dict(actual_detector_uses_mjwarp_contacts=True,both_pair_orders=True,touching=True,positive_distance_ignored=True,other_contacts_ignored=True,substeps_or=True,tick5_inactive=True,tick6_failure=True)
  from lossless_runtime import install
  tests['optimization']=install(agent,e)
 else:
  assert e._recovery_rows.all()
  limits=e._lateral_limits;assert limits['first_tick']==15
  from getup_lateral import lateral_failure
  pos=eng.get_body_pos(0).clone();rot=eng.get_body_rot(0).clone();rot.zero_();rot[:,:,3]=1
  ids=e._lateral_ids;pos[:,ids[-1],1]=pos[:,ids[3],1]+2
  for tick,want in [(14,False),(15,True)]:
   actual=lateral_failure(pos,rot,ids,e._recovery_rows,torch.full((worlds,),tick,device='cuda:0'),limits)
   assert bool(actual.all())==want
  tests['lateral']=dict(tick14_inactive=True,tick15_failure=True,settings=limits)
 agent._init_train();agent._curr_obs,agent._curr_info=e.reset()
 from collections import deque
 ring=deque(maxlen=16);s=eng._solver
 import mujoco
 mujoco.mj_saveModel(s.mj_model,str(root/'candidate-trace-model.mjb'),None)
 def snapshot():
  names=('qpos','qvel','ctrl','qacc_warmstart','qfrc_applied','xfrc_applied','qfrc_actuator','qfrc_constraint','qacc','qfrc_bias')
  return {**{n:wp.to_torch(getattr(s.mjw_data,n)).clone() for n in names},'episode_time':e._time_buf.clone()}

 if '--audit-cpu' in sys.argv:
  import mujoco
  eng._graph=None;s=eng._solver;original_step=s.step;counter=[0];cpu=mujoco.MjData(s.mj_model)
  def compared_step(state_in,state_out,control,contacts,dt):
   s._apply_mjc_control(s.model,state_in,control,s.mjw_data);s._update_mjc_data(s.mjw_data,s.model,state_in)
   data=s.mjw_data
   for name in ('qpos','qvel','ctrl','qfrc_applied','xfrc_applied','qacc_warmstart'):getattr(cpu,name)[:]=getattr(data,name).numpy()[9]
   before=float(np.max(np.abs(cpu.qvel)));mujoco.mj_step(s.mj_model,cpu)
   if counter[0]==0:
    mujoco.mj_saveModel(s.mj_model,str(root/'instability-model.mjb'),None)
    np.savez(root/'instability-start.npz',**{name:getattr(data,name).numpy() for name in ('qpos','qvel','ctrl','qfrc_applied','xfrc_applied')})
   original_step(state_in,state_out,control,contacts,dt)
   print('CPU/GPU',counter[0],'before',before,'CPU',float(np.max(np.abs(cpu.qvel))),'GPU',float(np.max(np.abs(data.qvel.numpy()[9]))),'ctrl',float(np.max(np.abs(cpu.ctrl))),'qforce',float(np.max(np.abs(cpu.qfrc_applied))),'xforce',float(np.max(np.abs(cpu.xfrc_applied))),flush=True)
   counter[0]+=1
  s.step=compared_step
 step=e.step
 def checked_step(action):
  if '--audit-cpu' in sys.argv:
   print('STEP',float(e._time_buf.max()),'action',float(action.abs().max()),'root',eng.get_root_pos(0)[9].tolist(),'qvel',float(eng._solver.mjw_data.qvel.numpy().max()),flush=True)
  assert torch.isfinite(action).all(),'Nonfinite action before simulation'
  s._update_mjc_data(s.mjw_data,eng._sim_model,eng._sim_state.raw_state)
  before=snapshot()
  out=step(action)
  ring.append((before,snapshot()))
  if '--bounded-motors' in sys.argv:
   motor=eng._uefn_motors
   defect=wp.to_torch(motor.stats)[:,0].max()
   if defect>1.:raise RuntimeError('Implicit motor solve residual exceeds 1 Nm: '+str(float(defect)))
   torque=wp.to_torch(motor.torque);caps=wp.to_torch(motor.upper)
   if (torque.abs()>caps[None]+.001).any():raise RuntimeError('Torque cap exceeded')
  speed=wp.to_torch(s.mjw_data.qvel).abs().amax(dim=-1)
  suspect=(~torch.isfinite(speed))|(speed>500)
  if suspect.any():
   rows=torch.where(suspect)[0].tolist()
   data={f'{t}_{side}_{n}':v[rows].cpu().numpy() for t,pair in enumerate(ring) for side,state in enumerate(pair) for n,v in state.items()}
   data['rows']=np.array(rows)
   np.savez(root/'candidate-trace.npz',**data)
   print('CAPTURED EXTREME STATE',rows,speed[rows].tolist(),flush=True)
   raise RuntimeError('Captured instability trajectory before PPO')

  if not torch.isfinite(out[0]).all() or not torch.isfinite(out[1]).all():
   bad=~torch.isfinite(out[0]).all(dim=-1)|~torch.isfinite(out[1])
   detail=dict(rows=torch.where(bad)[0][:12].tolist(),perturbed=e._perturbed_rows[bad][:12].tolist(),time=e._time_buf[bad][:12].tolist(),observation_finite=bool(torch.isfinite(out[0]).all()),reward_finite=bool(torch.isfinite(out[1]).all()),root=eng.get_root_pos(0)[bad][:12].tolist())
   print('NONFINITE PHYSICS/REWARD',detail,flush=True)
   raise RuntimeError('Nonfinite environment output')
  return out
 e.step=checked_step
 updates=[]
 for i in range(int(sys.argv[sys.argv.index('--updates')+1]) if '--updates' in sys.argv else 250):
  start=time.perf_counter();result=agent._train_iter();torch.cuda.synchronize()
  print('Update diagnostics',result,'bad parameters',[n for n,p in agent.named_parameters() if not torch.isfinite(p).all()],flush=True)
  assert all(torch.isfinite(p).all() for p in agent.parameters()) and np.isfinite(result['mean_return'])
  updates.append(dict(seconds=time.perf_counter()-start,mean_return=float(result['mean_return'])))
  print('Discarded update',kind,i,updates[-1],flush=True)
 report=dict(passed=True,kind=kind,worlds=worlds,physics_hz=60,policy_hz=30,checkpoint_sha256=hashlib.sha256((root/'diagnostic-resume.zip').read_bytes()).hexdigest(),restored=restored,tests=tests,discarded_updates=updates,max_gpu_allocated_bytes=torch.cuda.max_memory_allocated(),normal_getups=int((e._recovery_rows&~e._perturbed_rows).sum()),perturbed_getups=int(e._perturbed_getup.sum()),normal_loco=int(((e._gaits[e._motion_ids]>=0)&~e._perturbed_rows).sum()))
 (root/'candidate-passed.json').write_text(json.dumps(report,indent=2));print(json.dumps(report),flush=True)
if __name__=='__main__':main()
