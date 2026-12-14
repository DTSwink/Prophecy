"""Full2048-world60Hz frequency, torque-mask, curriculum and finite-update checks."""
import os,sys,json,time
from pathlib import Path
os.environ['PYGLET_HEADLESS']='true'
R=Path('/workspace/mimickit_trial');B=R/'progress-preflight';P=B/'package';D=R/'physics60-20261109'
sys.path[:0]=[str(P/'pipeline'),str(P/'MimicKit/mimickit')]
import torch,numpy as np,yaml
torch.set_num_threads(1);torch.set_num_interop_threads(1)

def cpu():
 from adaptive_slow_rows import SPEC,validate_spec as validate_sampling,allocate
 validate_sampling(SPEC)
 from disabled_limb_rules import valid_codes,cohorts,crawl_rate
 from restored_curriculum import validate_spec
 from slow_loco_env import PeriodicPelvisTarget
 cfg=yaml.safe_load((P/'prepared/env_config.yaml').read_text());validate_spec(cfg['slow_loco_restored_curriculum'])
 for name in ('crawl','crawl_idle'):
  assert valid_codes(name,1)==[4,8] and valid_codes(name,2)==[12] and valid_codes(name,3)==[]
 for name,mandatory,active in [('limpL',8,4),('limpL_idle',8,4),('limpR',4,8),('limpR_idle',4,8)]:
  for count in (1,2,3):
   for code in valid_codes(name,count):assert code&mandatory and not code&active
 assert np.bincount(cohorts(np.arange(2048)%10)).tolist()==[205,615,614,614]
 w=PeriodicPelvisTarget(torch.tensor([0,70]),'cpu');w.box_half_extents=torch.tensor([.2,.2,1.]);w.box_rows=torch.tensor([True,False]);w.radius[:]=.4
 w.target.zero_();assert w.boundary_failed(torch.tensor([[.3,0.,0.],[.3,0.,0.]])).tolist()==[True,False]
 assert w.boundary_failed(torch.tensor([[0.,0.,.8],[0.,0.,.8]])).tolist()==[False,True]
 # Allocation is row quota weighted, not biased by episode length/reset rate.
 base=np.array([[21,77,77,0],[21,77,77,0],[20,77,77,103],[21,77,77,103],
                [20,77,77,102],[21,77,77,102],[20,0,0,0],[21,0,0,0],[20,77,76,102],[20,76,76,102]])
 pairs=[(m,k) for m in range(10) for k in range(4) for _ in range(base[m,k])]
 mids=np.array([p[0] for p in pairs]);groups=np.array([p[1] for p in pairs])
 weights=np.ones((10,4));weights[0,2]=2
 planned=allocate(mids,groups,base,weights)
 assert ((planned==0)&(groups==2)).sum() in (136,137)
 assert np.all(base[planned,groups]>0)
 assert all(((planned==m)&(groups==k)).sum()>0 for m in range(10) for k in range(4) if base[m,k])
 weights[4,1]=2;boosted=allocate(mids,groups,base,weights)
 ratio=((boosted==4)&(groups==1)).sum()/((boosted==5)&(groups==1)).sum()
 assert abs(ratio-2)<.03
 (D/'cpu-tests.json').write_text(json.dumps(dict(passed=True,mixed_box_sphere=True,crawl_arms_always_enabled=True,limp_support_preserved=True)))
 print('CPU curriculum and mixed-boundary checks passed')

def gpu():
 import warp as wp
 from util import mp_util
 from slow_loco_disabled import DisabledSlowLocoEnv
 from progress_policy import ProgressAgent,critic_context
 from resume import restore
 from health import install_guard
 from envs.base_env import DoneFlags
 from adaptive_slow_rows import retention_distribution,quota_counts
 os.chdir(P/'MimicKit');wp.init();wp.set_device('cuda:0');mp_util.init(0,1,'cuda:0',6778)
 cfg,ec,ac=[yaml.safe_load((P/'prepared'/(n+'_config.yaml')).read_text()) for n in ('env','engine','agent')]
 cfg['motion_file']=str(P/'prepared/motions.yaml');cfg['omni_manifest']=str(P/'prepared/manifest.json')
 assert ac['steps_per_iter']==32 and ac['td_lambda']==.95 and ac['discount']==.99
 env=DisabledSlowLocoEnv(cfg,ec,2048,'cuda:0',False);agent=ProgressAgent(ac,env,'cuda:0')
 assert env._engine._sim_steps==2 and abs(env._engine._sim_timestep-1/60)<1e-8

 receipt=restore(agent,json.loads((B/'checkpoint.json').read_text())['path'])
 assert receipt['optimizer_restored'] and receipt['normalizer_restored'] and receipt['critic_context_columns_added']==0
 agent._curr_obs,agent._curr_info=env.reset();agent._init_train()
 ad=env._adaptive_rows;allids=env._all_worlds
 assert ad.spec['version']==2 and len(ad.tasks)>32
 def check():
  learned=env._learned_crawl_rows;other=~learned
  assert set(env._motion_ids.tolist())==set(range(10)) and torch.equal(env._motion_ids,env._fixed_motion_ids)
  assert torch.equal(env._cohort,env._task_cohort)
  assert torch.equal(env._codes,ad.codes_for(allids))
  assert torch.equal(env._cohort,ad.task_tensor[ad.task_ids,1])
  assert not env._cohort[(env._motion_ids==6)|(env._motion_ids==7)].any()
  assert not (env._codes[env._motion_ids<2]&3).any()
  for m,mandatory,active in [(4,8,4),(8,8,4),(5,4,8),(9,4,8)]:
   codes=env._codes[env._motion_ids==m];assert (codes&mandatory).all() and not (codes&active).any()
  assert torch.equal(env._motor_enabled_binary,env._motor_by_code[env._codes])
  assert torch.equal(env._mse_body_enabled,env._body_by_code[env._codes])
  expected=torch.where((~env._mse_body_enabled.squeeze(-1))&env._friction_leg_mask,.5,1.)
  assert torch.equal(env._body_friction_scale[:,env._friction_body_ids],expected)
  assert (env._row_episode_seconds[learned]==20).all() and (env._row_episode_seconds[other]==10).all()
  assert torch.allclose(env._target_radii_sq[learned][:,env._hand_radius_columns],torch.full((int(learned.sum()),2),.25**2,device='cuda:0'))
  assert torch.equal(env._target_radii_sq[other],env._legacy_target_radii_sq[other])
  assert torch.equal(env._failure_penalty_by_row,torch.where(env._cohort>0,500.,100.))
  assert torch.equal(env._bank_start_rows,(env._codes!=0)&(env._cohort>0))
  vanilla=env._cohort==0;dof=env._engine.get_dof_pos(env._get_char_id());vel=env._engine.get_dof_vel(env._get_char_id())
  assert torch.allclose(dof[vanilla],env._ref_dof_pos[vanilla],atol=1e-5)
  assert torch.allclose(vel[vanilla],env._ref_dof_vel[vanilla],atol=1e-5)
  ids=env._bank_start_rows.nonzero().flatten();target=env._init_dofs[env._motion_ids[ids],env._codes[ids],env._init_selection[ids]];enabled=env._motor_enabled_binary[ids]>0
  assert torch.allclose(dof[ids],torch.where(enabled,env._ref_dof_pos[ids],target),atol=1e-5)
  assert torch.allclose(vel[ids],torch.where(enabled,env._ref_dof_vel[ids],torch.zeros_like(target)),atol=1e-5)
  key=env._motion_ids*4+env._task_cohort
  for field in ad.FIELDS:
   if field!='_bank_start_rows':assert torch.equal(getattr(env,field),ad.templates[field][key]),field
  for field in ad.WINDOWS:assert torch.equal(getattr(env._pelvis_window,field),ad.templates['window.'+field][key]),field
 for _ in range(3):env.reset();check()
 replay_groups=set()
 for r in range(32):
  for w in env.select_disabled_replay_worlds(8,r):replay_groups.add((int(env._motion_ids[w]),int(env._cohort[w])))
 assert len(replay_groups)==32
 # Collect only ended training episodes; forced starts/replay excluded.
 ad.stats.zero_();ad.episode_training.fill_(True)
 frozen=torch.tensor(env.select_disabled_replay_worlds(8,0),device=env._device);ad.set_frozen(frozen,True)
 done=torch.ones(2048,device='cuda:0',dtype=torch.long)
 ad.record_reset(allids,env._motion_ids,done,True);assert ad.stats[0].sum()==2040 and ad.stats[1].sum()==2040
 ad.stats.zero_();ad.episode_training.fill_(True);ad.record_reset(allids,env._motion_ids,torch.full_like(done,3),True)
 assert ad.stats[0].sum()==2040 and ad.stats[1].sum()==0
 ad.stats.zero_();ad.record_reset(allids,env._motion_ids,done,False);assert not ad.stats.any()
 # Strong synthetic failure must shift quotas, including cohorts and exact masks.
 ad.task_failure[:]=0.;ad.survival[:]=1.;ad.quality[:]=.1;ad.best_failure[:]=0.;ad.best_quality[:]=.1
 hard=(ad.tasks[:,0]==4)&(ad.tasks[:,1]==2);ad.task_failure[hard]=1.;ad.survival[hard]=.2
 before=env._fixed_motion_ids.clone();oldgroups=env._cohort.clone();oldtasks=ad.task_ids.clone()
 report=ad.report(env._fixed_motion_ids,now=ad.next_report)
 assert torch.equal(before,env._fixed_motion_ids) and torch.equal(oldgroups,env._cohort)
 assert all(t['target_rows']>=np.ceil(t['retention_floor']*2048) for t in report['tasks'])
 assert ad.target_task_counts[hard].sum()>ad.target_task_counts[(ad.tasks[:,0]==5)&(ad.tasks[:,1]==2)].sum()
 env.reset();assert torch.equal(ad.task_ids[frozen],oldtasks[frozen])
 ad.set_frozen(frozen,False);env.reset();check();assert torch.equal(ad.task_ids,ad.pending_tasks)
 state=ad.state(env._fixed_motion_ids);ad.restore(state,env._fixed_motion_ids)
 assert torch.equal(ad.task_ids.cpu(),state['task_ids']) and np.array_equal(ad.planned_fraction,state['planned_fraction'])
 # Discard synthetic statistics and restore actual checkpoint again before PPO.
 receipt=restore(agent,json.loads((B/'checkpoint.json').read_text())['path'])
 agent._curr_obs,agent._curr_info=env.reset();agent._init_train();check()
 motor_diagnostics=[];friction_checks=[];peak_dof_speed=0.;previous={}
 original_step=env.step
 def trace_step(action):
  previous['joint_q']=wp.to_torch(env._engine._sim_state.raw_state.joint_q).reshape(2048,-1).clone()
  previous['joint_qd']=wp.to_torch(env._engine._sim_state.raw_state.joint_qd).reshape(2048,-1).clone()
  previous['action']=action.clone()
  return original_step(action)
 env.step=trace_step
 seen=[];original=agent._record_data_post_step
 def capture(obs,reward,done,info):
  nonlocal peak_dof_speed
  assert env._engine._sim_steps==2 and abs(float(env._engine._solver.mjw_model.opt.timestep.numpy()[0])-1/60)<1e-7
  assert torch.isfinite(env._engine.get_body_pos(0)).all() and torch.isfinite(env._engine.get_body_vel(0)).all()
  motor=env._engine._uefn_motors;data=env._engine._solver.mjw_data
  torque=wp.to_torch(motor.torque);enabled=wp.to_torch(motor.motor_enabled)
  caps=wp.to_torch(motor.upper)[None]*enabled
  disabled=float(torque[env._motor_enabled_binary==0].abs().max())
  excess=float((torque.abs()-caps).clamp_min(0).max())
  peak_dof_speed=max(peak_dof_speed,float(wp.to_torch(data.qvel).abs().max()))
  if peak_dof_speed>=500:
   w=int(wp.to_torch(data.qvel).abs().amax(-1).argmax())
   out={k:getattr(data,k).numpy()[w:w+1] for k in ['qpos','qvel','qacc','qacc_smooth','qfrc_smooth','qfrc_bias','qfrc_applied','qM','ctrl']}
   out.update({'before_'+k:v[w:w+1].cpu().numpy() for k,v in previous.items()})
   out['enabled']=enabled[w:w+1].cpu().numpy();out['torque']=torque[w:w+1].cpu().numpy()
   np.savez_compressed(D/'native-unstable-world.npz',**out)
   m=env._engine._solver.mj_model
   import mujoco
   mujoco.mj_saveModel(m,str(D/'native-model.mjb'),None)
   detail=dict(world=w,motion=int(env._motion_ids[w]),code=int(env._codes[w]),tick=len(seen),peak=peak_dof_speed,disabled_torque=disabled,excess_torque=excess)
   (D/'native-unstable.json').write_text(json.dumps(detail));print(detail,flush=True)
   raise RuntimeError('Captured native60 velocity spike')
  assert excess<.01 and disabled<1e-4,(disabled,excess)
  motor_diagnostics.append(dict(disabled_motor_max_nm=disabled,cap_excess_nm=excess))
  if len(seen)%32==0:
   # Collision overwrites base friction every step; scaling must occur once,
   # before native contact constraint construction, and never compound.
   n=int(data.nacon.numpy()[0]);g=data.contact.geom.numpy()[:n];world=data.contact.worldid.numpy()[:n]
   model=env._engine._solver.mj_model;body=model.geom_bodyid[g];floor=(body==0).any(-1)
   factors=env._body_friction_scale.cpu().numpy()
   expected=np.minimum(factors[world,body[:,0]],factors[world,body[:,1]])
   actual=data.contact.friction.numpy()[:n,0]
   assert np.allclose(actual[floor],expected[floor],atol=1e-6),('Contact material mismatch',actual[floor],expected[floor])
   friction_checks.append(dict(floor_contacts=int(floor.sum()),half_friction=int((expected[floor]==.5).sum())))

  assert torch.isfinite(env.loss_terms).all()
  assert torch.allclose(reward,1/(1+env.loss_terms.sum(-1))-env._failure_penalty_by_row*(done==DoneFlags.FAIL.value),atol=1e-4)
  assert torch.isfinite(critic_context(env)).all()
  assert not env._crawl_forward_values.any() and not env._crawl_jiggle_values.any()
  assert torch.equal(env._codes,ad.codes_for(allids))
  seen.append(len(reward));return original(obs,reward,done,info)
 agent._record_data_post_step=capture;install_guard(agent,lambda x:print('FAILURE',x,flush=True))
 updates=[]
 for i in range(20):
  t=time.perf_counter();info=agent._train_iter();torch.cuda.synchronize()
  assert all(torch.isfinite(v).all() for v in agent.state_dict().values() if torch.is_tensor(v))
  assert all(np.isfinite(float(v)) for v in info.values())
  updates.append(dict(training_stats={k:float(v) for k,v in info.items()},seconds=time.perf_counter()-t,critic_loss=float(info['critic_loss'])));agent._iter+=1
 assert ad.episode_steps.sum()>0
 assert any(v["half_friction"]>0 for v in friction_checks)
 out=dict(solver='native_bounded_60hz',peak_dof_speed=peak_dof_speed,friction_checks=friction_checks,motor_diagnostics=dict(disabled_motor_max_nm=max(x['disabled_motor_max_nm'] for x in motor_diagnostics),cap_excess_nm=max(x['cap_excess_nm'] for x in motor_diagnostics)),physics_hz=60,policy_hz=30,passed=True,worlds=2048,resumed_updates=20,samples_checked=sum(seen),updates=updates,resume=receipt,
          adaptive_test_report=report,sampler_state_roundtrip=True,frozen_replay_excluded=True,reset_only_rebinding=True,
          motion_sampling=env.motion_sampling,covered_replay_groups=sorted(replay_groups),exact_mask_tasks=len(ad.tasks),leg_only_friction=True)
 (D/'gpu-tests.json').write_text(json.dumps(out));print(json.dumps(out))

def migration():
 import ast,zipfile
 from types import SimpleNamespace
 cp=json.loads((B/'checkpoint.json').read_text())['path']
 class Args(SimpleNamespace):
  def __getattr__(self,name):return None
 a=Args(resume=cp,omni_run_lr=True,absolute_walk=True,equipment_omni=str(P/'prepared'),task='walk')
 tree=ast.parse((P/'pipeline/train.py').read_text());main=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='main')
 node=next(n for n in main.body if isinstance(n,ast.If) and ast.unparse(n.test)=='a.resume' and 'Run LR resume config mismatch' in ast.unparse(n))
 scope=dict(a=a,zipfile=zipfile,yaml=yaml,directory=P/'prepared',config=yaml.safe_load((P/'prepared/env_config.yaml').read_text()),agent_config=yaml.safe_load((P/'prepared/agent_config.yaml').read_text()))
 exec(compile(ast.Module(body=[node],type_ignores=[]),'actual_launcher_resume_config','exec'),scope)
 (D/'migration-tests.json').write_text(json.dumps(dict(passed=True,actual_launcher_block=True,checkpoint=cp)))
 print('Actual checkpoint migration passed')

if __name__=='__main__':globals()[sys.argv[1]]()
