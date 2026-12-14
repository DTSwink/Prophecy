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
 if '--standard-solref' in sys.argv:ec['uefn_preserve_solref_stiffness']=False
 e=PerturbedOmniEnv(cfg,ec,worlds,'cuda:0',False);eng=e._engine
 assert eng._sim_steps==2 and abs(eng._solver.mj_model.opt.timestep-1/60)<1e-10
 agent=OmniPPOAgent(ac,e,'cuda:0');restored=restore(agent,root/'resume.zip')
 tests={}
 if kind=='getup' and cfg['perturbed_motion'].get('getup_position_mse_weight')==50.:
  e.reset();e._update_reward()
  prior_append=e._prior.append;e._prior.append=lambda *args:None
  e._update_reward()
  rows=e._perturbed_getup;reward50=e._reward_buf.clone();terms50=e.loss_terms.clone()
  e._getup_position_weight=10.;e._update_reward()
  reward10=e._reward_buf.clone();terms10=e.loss_terms.clone()
  torch.testing.assert_close(terms50[rows,0],5*terms10[rows,0],rtol=2e-5,atol=2e-5)
  torch.testing.assert_close(reward50[rows]-reward10[rows],-4*terms10[rows,0],rtol=2e-5,atol=2e-5)
  torch.testing.assert_close(terms50[~rows],terms10[~rows])
  torch.testing.assert_close(reward50[~rows],reward10[~rows])
  torch.testing.assert_close(terms50[rows,1:],terms10[rows,1:])
  e._getup_position_weight=50.;e._update_reward()
  e._prior.append=prior_append
  tests['standing_pose_x5']=dict(weight=50,previous_weight=10,weighted_cost_ratio=5,normal_unchanged=True,other_costs_unchanged=True,reward_subtraction_verified=True)
 if kind=='getup' and not ec.get('uefn_bounded_velocity_motors', False):
  m=eng._solver.mj_model;baseline=np.load(root/'instability-start.npz')
  import mujoco
  old=mujoco.MjModel.from_binary_path(str(root/'instability-model.mjb'))
  for field in ('actuator_forcerange','actuator_forcelimited','jnt_actfrcrange','jnt_actfrclimited','body_mass','body_inertia','dof_armature','dof_damping','geom_solref','jnt_solref'):
   np.testing.assert_array_equal(getattr(m,field),getattr(old,field),err_msg=field)
  assert eng.velocity_gain_report['scale']==ec['uefn_velocity_gain_scale']
  tests['native_gain_adjustment']=eng.velocity_gain_report
 if kind=='loco':
  from foot_contact_termination import install_environment,mark_contacts
  install_environment(e,cfg['foot_foot_termination'])
  assert not e._recovery_rows.any()
  assert e._idle_rows>0 and e._perturbed_rows.any() and not cfg.get('runlr_only')
  assert cfg['idle_row_fraction']==.07 and cfg['perturbed_motion']['fraction']==.7
  tests['full_locomotion']=dict(idle_rows=int(e._idle_rows),perturbed_rows=int(e._perturbed_rows.sum()),motion_count=int(e._motion_lib.get_num_motions()),gaits=torch.unique(e._gaits[e._motion_ids]).tolist())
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
  e._time_buf.fill_(6/30);e._update_done();moving=e._gaits[e._motion_ids]>=0
  assert (e._reset_reason[moving]==4).all() and (e._done_buf[moving]==1).all()
  assert not (e._reset_reason[~moving]==4).any()
  eng._foot_contacts.clear();assert not eng._foot_contacts.tensor.any()
  tests['foot_contact']=dict(actual_detector_uses_mjwarp_contacts=True,both_pair_orders=True,touching=True,positive_distance_ignored=True,other_contacts_ignored=True,substeps_or=True,tick5_inactive=True,tick6_failure=True)
  from lossless_runtime import install
  if '--no-dispatch' in sys.argv:
   tests['optimization']=dict(enabled=False,diagnostic=True)
  else:
   tests['optimization']=install(agent,e)
   for graph in e._reference_done_graphs:graph.audit=True
  reward=e._update_reward
  def checked_reward():
   char=e._get_char_id()
   for key,value in [('pos',eng.get_body_pos(char)),('vel',eng.get_body_vel(char))]:
    bad=~torch.isfinite(value).flatten(1).all(-1)
    if bad.any():
     print('NONFINITE BEFORE REWARD',key,torch.where(bad)[0][:12].tolist(),e._time_buf[bad][:12].tolist(),flush=True)
     raise RuntimeError('Nonfinite physics before reward')
   reward()
   if not torch.isfinite(e._reward_buf).all():
    bad=~torch.isfinite(e._reward_buf)
    print('NONFINITE REWARD',torch.where(bad)[0][:12].tolist(),'time',e._time_buf[bad][:12].tolist(),'terms',e.loss_terms[bad][:12].tolist(),'prior',e._prior_raw[bad][:12].tolist(),flush=True)
    raise RuntimeError('Nonfinite reward with finite physics')
  e._update_reward=checked_reward
 else:
  assert e._recovery_rows.all()
  limits=e._lateral_limits;assert limits['first_tick']==15
  from getup_lateral import lateral_failure,lateral_measures
  e.reset()
  initial=torch.stack(lateral_measures(eng.get_body_pos(0),eng.get_body_rot(0),e._lateral_ids),-1)
  torch.testing.assert_close(e._lateral_initial,initial,rtol=0,atol=0)
  import getup_lateral as lateral
  saved=lateral.lateral_measures
  # Test both axes independently, exact equality, narrowing, first tick and
  # pre-existing out-of-range starts; the 5% is already in the authored caps.
  cap=torch.tensor([limits['thigh_spread_degrees'],limits['feet_separation_m']],device='cuda:0')
  cases=[([.9,.9],[.8,.8],1,False),([1.,1.],[.8,.8],1,False),
         ([1.1,.8],[.8,.8],1,True),([.8,1.1],[.8,.8],1,True),
         ([1.1,1.1],[1.1,1.1],1,False),([1.05,1.05],[1.1,1.1],1,False),
         ([1.11,1.05],[1.1,1.1],1,True),([1.05,1.11],[1.1,1.1],1,True),
         ([1.2,1.2],[1.1,1.1],0,False),([1.05,1.05],[1.1,1.1],15,True)]
  for now,start,tick,want in cases:
   values=(cap*torch.tensor(now,device='cuda:0')).expand(worlds,-1)
   lateral.lateral_measures=lambda *args:(values[:,0],values[:,1])
   actual=lateral_failure(None,None,None,e._recovery_rows,torch.full((worlds,),tick,device='cuda:0'),limits,(cap*torch.tensor(start,device='cuda:0')).expand(worlds,-1))
   assert bool(actual.all())==want,(now,start,tick)
  lateral.lateral_measures=saved
  tests['initial_growth_guard']=dict(cases=len(cases),reset_baseline_matches=True,first_tick=1,extra_leeway=False)
  pos=eng.get_body_pos(0).clone();rot=eng.get_body_rot(0).clone();rot.zero_();rot[:,:,3]=1
  ids=e._lateral_ids;pos[:,ids[-1],1]=pos[:,ids[3],1]+2
  for tick,want in [(14,False),(15,True)]:
   old_limits=dict(limits,no_growth_above_limit_from_init=False)
   actual=lateral_failure(pos,rot,ids,e._recovery_rows,torch.full((worlds,),tick,device='cuda:0'),old_limits)
   assert bool(actual.all())==want
  tests['lateral']=dict(tick14_inactive=True,tick15_failure=True,settings=limits)
 if getattr(e,'_ee_speed_settings',None):
  from getup_ee_speed import ee_speed_failure
  e.reset();e._time_buf.fill_(1/30)
  saved_speed=e.getup_ee_speeds
  e.getup_ee_speeds=lambda:e._ee_speed_caps.expand(worlds,-1)+1
  e._update_reward();before=e._reward_buf.clone();e._update_done()
  assert (e._done_buf==1).all() and ((e._reset_reason==5)|(e._reset_reason==7)).all()
  penalty=torch.where(e._perturbed_getup,float(e._perturb_cfg['getup_failure_penalty']),float(e._perturb_cfg['normal_getup_failure_penalty']))
  torch.testing.assert_close(e._reward_buf,before-penalty,atol=2e-5,rtol=1e-6)
  e.getup_ee_speeds=saved_speed
  e.reset();e._time_buf.zero_();e._update_done();assert not (e._reset_reason==5).any()
  tests['ee_speed']=dict(failure_all_cohorts=True,existing_penalty_exactly_once=True,tick0_exempt=True,settings=e._ee_speed_settings)
 if getattr(e,'_head_speed_settings',None):
  from getup_head_speed import head_speed_failure
  original_head=e.getup_head_relative_speed;original_ee=e.getup_ee_speeds
  for ee_exceeded,reason in [(False,6),(True,7)]:
   e.reset();e._time_buf.fill_(1/30)
   e.getup_head_relative_speed=lambda:torch.full((worlds,),e._head_speed_cap+1,device='cuda:0')
   e.getup_ee_speeds=lambda: (e._ee_speed_caps+1 if ee_exceeded else torch.zeros_like(e._ee_speed_caps)).expand(worlds,-1)
   e._update_reward();before=e._reward_buf.clone();e._update_done()
   assert (e._done_buf==1).all() and (e._reset_reason==reason).all()
   penalty=torch.where(e._perturbed_getup,float(e._perturb_cfg['getup_failure_penalty']),float(e._perturb_cfg['normal_getup_failure_penalty']))
   torch.testing.assert_close(e._reward_buf,before-penalty,atol=2e-5,rtol=1e-6)
  e._time_buf.zero_();e._update_done();assert not ((e._reset_reason==6)|(e._reset_reason==7)).any()
  e.getup_head_relative_speed=original_head;e.getup_ee_speeds=original_ee
  tests['head_speed']=dict(all_cohorts=True,head_only_and_simultaneous_ee=True,penalty_once=True,tick0_exempt=True,settings=e._head_speed_settings)
 agent._init_train();agent._curr_obs,agent._curr_info=e.reset()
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
 twist_stats = torch.zeros(4,device='cuda:0')
 step=e.step
 def checked_step(action):
  if '--audit-cpu' in sys.argv:
   print('STEP',float(e._time_buf.max()),'action',float(action.abs().max()),'root',eng.get_root_pos(0)[9].tolist(),'qvel',float(eng._solver.mjw_data.qvel.numpy().max()),flush=True)
  assert torch.isfinite(action).all(),'Nonfinite action before simulation'
  out=step(action)
  if not torch.isfinite(out[0]).all() or not torch.isfinite(out[1]).all():
   bad=~torch.isfinite(out[0]).all(dim=-1)|~torch.isfinite(out[1])
   detail=dict(rows=torch.where(bad)[0][:12].tolist(),perturbed=e._perturbed_rows[bad][:12].tolist(),time=e._time_buf[bad][:12].tolist(),observation_finite=bool(torch.isfinite(out[0]).all()),reward_finite=bool(torch.isfinite(out[1]).all()),root=eng.get_root_pos(0)[bad][:12].tolist())
   print('NONFINITE PHYSICS/REWARD',detail,flush=True)
   raise RuntimeError('Nonfinite environment output')
  if getattr(e,'_thigh_twist_enabled',False):
   from thigh_twist import thigh_twist_radians,thigh_twist_cost
   rot=eng.get_body_rot(e._get_char_id())
   angle=thigh_twist_radians(rot[:,e._thigh_twist_pelvis],rot[:,e._thigh_twist_ids],e._thigh_twist_neutral,e._thigh_twist_axis)
   raw=thigh_twist_cost(angle,e._thigh_twist_limit)
   idx=e.loss_term_names.index('thigh_twist_excess');cost=e.loss_terms[:,idx]
   torch.testing.assert_close(cost,raw*e._thigh_twist_weight,atol=2e-5,rtol=2e-4)
   total=e.loss_terms.sum(-1)
   twist_stats.add_(torch.stack((raw.sum(),(total-cost).sum(),cost.sum(),torch.ones_like(raw).sum())))
  if getattr(e,'_ee_speed_settings',None):
   speed=e.getup_ee_speeds();assert torch.isfinite(speed).all()
   expect=ee_speed_failure(speed,e._ee_speed_caps,e._recovery_rows,torch.round(e._time_buf*30))
   assert torch.equal((e._reset_reason==5)|(e._reset_reason==7),expect)
   assert (e._done_buf[expect]==1).all()
  if getattr(e,'_head_speed_settings',None):
   speed=e.getup_head_relative_speed();assert torch.isfinite(speed).all()
   expect=head_speed_failure(speed,e._head_speed_cap,e._recovery_rows,torch.round(e._time_buf*30))
   assert torch.equal((e._reset_reason==6)|(e._reset_reason==7),expect)
   assert (e._done_buf[expect]==1).all()
  return out
 e.step=checked_step
 updates=[]
 for i in range(20 if kind=='loco' else 2):
  start=time.perf_counter();result=agent._train_iter();torch.cuda.synchronize()
  print('Update diagnostics',result,'bad parameters',[n for n,p in agent.named_parameters() if not torch.isfinite(p).all()],flush=True)
  assert all(torch.isfinite(p).all() for p in agent.parameters()) and np.isfinite(result['mean_return'])
  updates.append(dict(seconds=time.perf_counter()-start,mean_return=float(result['mean_return'])))
  print('Discarded update',kind,i,updates[-1],flush=True)
 if getattr(e,'_thigh_twist_enabled',False):
  raw,base,cost,count=twist_stats.cpu().tolist()
  tests['thigh_twist']=dict(weight=e._thigh_twist_weight,raw_mean=raw/count,base_mean=base/count,actual_fraction=cost/(base+cost),frames=int(count),runtime_cost_verified=True)
 report=dict(passed=True,kind=kind,worlds=worlds,physics_hz=60,policy_hz=30,checkpoint_sha256=hashlib.sha256((root/'resume.zip').read_bytes()).hexdigest(),restored=restored,tests=tests,discarded_updates=updates,max_gpu_allocated_bytes=torch.cuda.max_memory_allocated(),normal_getups=int((e._recovery_rows&~e._perturbed_rows).sum()),perturbed_getups=int(e._perturbed_getup.sum()),normal_loco=int(((e._gaits[e._motion_ids]>=0)&~e._perturbed_rows).sum()))
 (root/'preflight.json').write_text(json.dumps(report,indent=2));print(json.dumps(report),flush=True)
if __name__=='__main__':main()
