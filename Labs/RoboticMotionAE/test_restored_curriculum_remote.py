"""Actual retained-GPU mixed-curriculum preflight. Never run locally."""
import os,sys,json,time
from pathlib import Path
os.environ['PYGLET_HEADLESS']='true'
R=Path('/workspace/mimickit_trial');B=R/'progress-preflight';P=B/'package';D=R/'restored-curriculum-20261108'
sys.path[:0]=[str(P/'pipeline'),str(P/'MimicKit/mimickit')]
import torch,numpy as np,yaml
torch.set_num_threads(1);torch.set_num_interop_threads(1)

def cpu():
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
 (D/'cpu-tests.json').write_text(json.dumps(dict(passed=True,mixed_box_sphere=True,crawl_arms_always_enabled=True,limp_support_preserved=True)))
 print('CPU curriculum and mixed-boundary checks passed')

def gpu():
 import warp as wp
 from util import mp_util
 from slow_loco_disabled import DisabledSlowLocoEnv
 from progress_policy import ProgressAgent,critic_context
 from resume import restore
 from health import install_guard
 from restored_curriculum import LEGACY_WEIGHTS
 from envs.base_env import DoneFlags
 os.chdir(P/'MimicKit');wp.init();wp.set_device('cuda:0');mp_util.init(0,1,'cuda:0',6778)
 cfg,ec,ac=[yaml.safe_load((P/'prepared'/(n+'_config.yaml')).read_text()) for n in ('env','engine','agent')]
 cfg['motion_file']=str(P/'prepared/motions.yaml');cfg['omni_manifest']=str(P/'prepared/manifest.json')
 env=DisabledSlowLocoEnv(cfg,ec,2048,'cuda:0',False);agent=ProgressAgent(ac,env,'cuda:0')
 receipt=restore(agent,json.loads((B/'checkpoint.json').read_text())['path'])
 assert receipt['optimizer_restored'] and receipt['normalizer_restored'] and receipt['critic_context_columns_added']==0
 agent._curr_obs,agent._curr_info=env.reset();agent._init_train()
 names=env._kin_char_model.get_body_names();learned=env._learned_crawl_rows;other=~learned
 assert set(env._motion_ids.tolist())==set(range(10)) and torch.equal(env._motion_ids,env._fixed_motion_ids)
 assert torch.bincount(env._cohort).tolist()==[205,615,614,614]
 assert not env._cohort[(env._motion_ids==6)|(env._motion_ids==7)].any()
 assert env._forward_spec is None and env._forward_weight==0 and env._mse_only and env._hands_air_spec is None
 assert not env._crawl_only_experiment and env._end_spec is None and ac['auto_phase_weight']==0
 assert env.loss_term_names==('position_mse','linear_velocity_mse','rotation_mse','angular_velocity_mse')
 assert torch.allclose(env._row_loss_weights[other],torch.tensor(list(LEGACY_WEIGHTS.values()),device='cuda:0').expand(int(other.sum()),-1))
 assert torch.allclose(env._row_loss_weights[learned],env._loss_weights.expand(int(learned.sum()),-1))
 assert (env._row_episode_seconds[learned]==20).all() and (env._row_episode_seconds[other]==10).all()
 # Validate every cohort and repeat resets: no radius/friction multiplier stacking.
 replay_groups=set()
 for r in range(32):
  for w in env.select_disabled_replay_worlds(8,r):replay_groups.add((int(env._motion_ids[w]),int(env._cohort[w])))
 all_groups=set(zip(env._motion_ids.tolist(),env._cohort.tolist()));assert replay_groups==all_groups
 for reset in range(3):
  env.reset()
  assert torch.equal(env._motion_ids,env._fixed_motion_ids)
  crawl=env._motion_ids<2;assert not (env._codes[crawl]&3).any()
  for m,mandatory,active in [(4,8,4),(8,8,4),(5,4,8),(9,4,8)]:
   codes=env._codes[env._motion_ids==m];assert (codes&mandatory).all() and not (codes&active).any()
  flags=((env._codes[:,None] & (1<<torch.arange(4,device='cuda:0')))==0).float()
  assert torch.equal(env._limb_enabled,flags)
  assert torch.equal(env._motor_enabled_binary,env._motor_by_code[env._codes])
  assert torch.equal(env._mse_body_enabled,env._body_by_code[env._codes])
  friction=env._body_friction_scale[:,env._friction_body_ids]
  expected=torch.where((~env._mse_body_enabled.squeeze(-1))&env._friction_leg_mask,.5,1.)
  assert torch.equal(friction,expected)
  assert torch.allclose(env._target_radii_sq[learned][:,env._hand_radius_columns],torch.full((int(learned.sum()),2),.25**2,device='cuda:0'))
  assert torch.equal(env._target_radii_sq[other],env._legacy_target_radii_sq[other])
  assert (env._pelvis_window.windows[learned]==0).all()
  assert torch.equal(env._pelvis_window.windows[other],torch.where(env._motion_ids[other]<2,130,70))
  assert torch.allclose(env._rates[learned],torch.full_like(env._rates[learned],.4))
  assert (env._rates[env._cohort==0]==1.).all()
  # Exact reference reset only on learned task. Restored dead limbs use bank, enabled joints still reference.
  dof=env._engine.get_dof_pos(env._get_char_id());vel=env._engine.get_dof_vel(env._get_char_id())
  assert torch.allclose(dof[learned],env._ref_dof_pos[learned],atol=1e-5)
  bank_ids=env._bank_start_rows.nonzero().flatten()
  target=env._init_dofs[env._motion_ids[bank_ids],env._codes[bank_ids],env._init_selection[bank_ids]]
  enabled=env._motor_enabled_binary[bank_ids]>0
  assert torch.allclose(dof[bank_ids],torch.where(enabled,env._ref_dof_pos[bank_ids],target),atol=1e-5)
  assert torch.allclose(vel[bank_ids],torch.where(enabled,env._ref_dof_vel[bank_ids],torch.zeros_like(target)),atol=1e-5)
  for w in range(2048):
   for col,point in enumerate(env._termination_points):
    if point['body'] in names and not bool(env._mse_body_enabled[w,names.index(point['body']),0]):assert not env._target_termination_enabled[w,col]
 agent._curr_obs,agent._curr_info=env.reset()
 seen=[];original=agent._record_data_post_step
 def capture(obs,reward,done,info):
  assert torch.equal(env._motion_ids,env._fixed_motion_ids)
  assert torch.isfinite(env.loss_terms).all()
  assert torch.allclose(reward,1/(1+env.loss_terms.sum(-1))-env._failure_penalty_by_row*(done==DoneFlags.FAIL.value),atol=1e-4)
  assert not env._crawl_forward_values.any() and not env._crawl_jiggle_values.any()
  assert not env._hand_rotation_failed[other].any() and not env._wrist_budget.failed[other].any()
  assert not env._jiggle_termination.failed[other].any()
  assert not env._hands_air_failed.any() and not env._head_floor_failed.any() and not env._posture_failed.any()
  ctx=critic_context(env);assert torch.isfinite(ctx).all()
  scale=torch.where(learned[:,None],env._pelvis_window.box_half_extents,env._pelvis_window.radius[:,None])
  pos=env._engine.get_body_pos(env._get_char_id())[:,env._pelvis_id]
  assert torch.allclose(ctx[:,:3],((env._pelvis_window.target-pos)/scale).clamp(-10,10))
  assert torch.allclose(ctx[:,6],(1-env._time_buf/env._row_episode_seconds).clamp(0,1))
  seen.append(len(reward));return original(obs,reward,done,info)
 agent._record_data_post_step=capture;install_guard(agent,lambda x:print('FAILURE',x,flush=True))
 updates=[]
 for i in range(2):
  t=time.perf_counter();info=agent._train_iter();torch.cuda.synchronize()
  assert all(torch.isfinite(v).all() for v in agent.state_dict().values() if torch.is_tensor(v))
  assert all(np.isfinite(float(v)) for v in info.values())
  updates.append(dict(seconds=time.perf_counter()-t,critic_loss=float(info['critic_loss'])));agent._iter+=1
 out=dict(passed=True,worlds=2048,resumed_updates=2,samples_checked=sum(seen),updates=updates,resume=receipt,
          motion_sampling=env.motion_sampling,covered_replay_groups=sorted(replay_groups),leg_only_friction=True,
          restored_pose_banks=True,learned_crawl_preserved=True)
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
