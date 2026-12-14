"""Run on the retained GPU only; never import torch on the user's laptop."""
import os,sys,json,time
from pathlib import Path
os.environ['PYGLET_HEADLESS']='true'
R=Path('/workspace/mimickit_trial');B=R/'progress-preflight';P=B/'package';D=R/'hands20-reference-init-20261106'
sys.path[:0]=[str(P/'pipeline'),str(P/'MimicKit/mimickit')]
import torch,numpy as np,yaml
torch.set_num_threads(1);torch.set_num_interop_threads(1)
from crawl_hand_forward import SPEC,hand_angles,raw_loss,outside_cone

def cpu():
 from slow_loco_env import PeriodicPelvisTarget
 from crawl_hands_air import SPEC as AIR,clearance,detected
 from scipy.spatial.transform import Rotation
 corners=torch.tensor(AIR['corners'],dtype=torch.float64)
 rng=np.random.default_rng(42);rot=Rotation.random(128,random_state=rng).as_quat().reshape(64,2,4)
 pos=rng.normal(size=(64,2,3));actual=clearance(torch.tensor(pos),torch.tensor(rot),corners).numpy()
 expected=np.empty((64,2))
 for i in range(64):
  for h in range(2):expected[i,h]=(pos[i,h]+Rotation.from_quat(rot[i,h]).apply(AIR['corners'][h]))[:,2].min()
 assert np.allclose(actual,expected,atol=1e-12)
 bottom=torch.tensor([[.021,.021],[.02,.03],[.03,0],[.03,.03],[.03,.03]],dtype=torch.float64)
 assert detected(bottom,torch.tensor([21,21,21,20,21]),torch.tensor([True,True,True,True,False])).tolist()==[True,False,False,False,False]
 sphere=PeriodicPelvisTarget(torch.tensor([0,200]),'cpu')
 initial=torch.tensor([[0.,0.,.4],[0.,0.,.4]]);sphere.reset(torch.tensor([0,1]),initial,initial)
 for t in range(1,1201):
  actual=torch.tensor([[.235*t/30,0.,.4]]).expand(2,-1);reference=torch.tensor([[.187*t/30,0.,.4]]).expand(2,-1)
  sphere.update(actual,reference)
  assert abs(float(sphere.target[0,0])-.187*t/30)<1e-5
  anchor=(t//200)*200
  assert abs(float(sphere.target[1,0])-(.235*anchor/30+.187*(t-anchor)/30))<1e-5
 assert torch.isfinite((sphere.age%sphere.windows.clamp_min(1))/sphere.windows.clamp_min(1)).all()
 sphere.reset(torch.tensor([0]),actual[:1],reference[:1]);assert sphere.age[0]==0
 assert torch.allclose(sphere.target[0,:2],actual[0,:2])
 D.mkdir(exist_ok=True);report=dict(passed=True,rotated_colliders=128,threshold_and_grace=True,no_recenter_1200_ticks=True,other_rows_recenter_unchanged=True,episode_reset=True)
 (D/'cpu-tests.json').write_text(json.dumps(report));print(json.dumps(report))

def gpu():
 import warp as wp
 from util import mp_util
 from slow_loco_disabled import DisabledSlowLocoEnv
 from progress_policy import ProgressAgent
 from resume import restore
 from health import install_guard
 os.chdir(P/'MimicKit');wp.init();wp.set_device('cuda:0');mp_util.init(0,1,'cuda:0',6778)
 cfg,ec,ac=[yaml.safe_load((P/'prepared'/(n+'_config.yaml')).read_text()) for n in ('env','engine','agent')]
 cfg['motion_file']=str(P/'prepared/motions.yaml');cfg['omni_manifest']=str(P/'prepared/manifest.json')
 env=DisabledSlowLocoEnv(cfg,ec,2048,'cuda:0',False);agent=ProgressAgent(ac,env,'cuda:0')
 cp=json.loads((B/'checkpoint.json').read_text())['path'];receipt=restore(agent,cp)
 assert receipt['optimizer_restored'] and receipt['critic_context_columns_added']==0
 assert env._progress_cap==5.
 assert (env._pelvis_window.windows==0).all()
 assert env._hands_air_spec is not None
 assert env._hand_forward_spec==SPEC and (env._failure_penalty_by_row==500).all()
 assert (env._codes==12).all() and (env._rates==.4).all() and env._episode_length==20
 agent._curr_obs,agent._curr_info=env.reset();agent._init_train()
 assert env._end_spec is None and not env._end_rows.any()
 assert env._reference_motion_starts and env._legless_hand_radius==.20
 assert torch.allclose(env._target_radii_sq[:,env._hand_radius_columns],torch.full((2048,2),.04,device='cuda:0'))
 assert env._motion_time_offsets.std()>.01
 actual_dof=env._engine.get_dof_pos(env._get_char_id())
 actual_vel=env._engine.get_dof_vel(env._get_char_id())
 assert torch.allclose(actual_dof,env._ref_dof_pos,atol=1e-5)
 assert torch.allclose(actual_vel,env._ref_dof_vel,atol=1e-5)
 assert not env._motor_enabled_binary[:,env._motor_by_code[12]==0].any()
 for w in env.select_disabled_replay_worlds(8,0):
  meta=env.disabled_row_metadata(w)
  assert meta['initialization_type']=='reference_motion' and meta['end_state_bank_index'] is None
  assert abs(meta['row_target_radii_m']['right_hand']-.2)<1e-6 and abs(meta['row_target_radii_m']['left_hand']-.2)<1e-6

 install_guard(agent,lambda x:print('FAILURE',x,flush=True))
 seen=[];original=agent._record_data_post_step
 def capture(obs,reward,done,info):
  assert torch.allclose(env._target_radii_sq[:,env._hand_radius_columns],torch.full((2048,2),.04,device='cuda:0'))
  assert not env._end_rows.any()
  rot=env._engine.get_body_rot(env._get_char_id())
  expected=raw_loss(env._crawl_cycle_velocity[None].expand(2048,-1),rot[:,env._wrist_hand_ids],torch.ones(2048,2,device='cuda:0'))*SPEC['weight']
  assert env.loss_term_names[-1]=='hand_forward'
  assert torch.isfinite(env.loss_terms).all()
  assert torch.allclose(env.loss_terms[:,-1],expected,atol=1e-4)
  expected_failure=(env._wrist_budget.travel_streak>=3).any(-1)|(env._wrist_budget.twist_streak>=3).any(-1)
  assert torch.equal(env._wrist_budget.failed,expected_failure)
  assert (done[expected_failure]==1).all()
  assert torch.isfinite(env._wrist_budget.twist_range).all()
  cone=outside_cone(hand_angles(env._crawl_cycle_velocity[None].expand(2048,-1),rot[:,env._wrist_hand_ids]),torch.round(env._time_buf/env._engine.get_timestep()).long(),env._mse_body_enabled[:,env._wrist_hand_ids,0],(env._motion_ids==0)&(env._codes==12)&env._injured)
  assert torch.equal(cone,env._hand_cone_failed)
  assert (done[cone]==1).all()
  from crawl_hands_air import clearance,detected
  pos=env._engine.get_body_pos(env._get_char_id())
  bottom=clearance(pos[:,env._wrist_hand_ids],rot[:,env._wrist_hand_ids],env._hands_air_corners)
  air=detected(bottom,torch.round(env._time_buf/env._engine.get_timestep()).long(),env._injured)
  assert torch.equal(air,env._hands_air_failed) and (done[air]==1).all()
  from progress_policy import critic_context
  ctx=critic_context(env);assert torch.isfinite(ctx).all() and (ctx[:,3]==0).all()
  assert env._crawl_forward_values.max()<=5.00001
  fail=(done==1)
  want=env._crawl_forward_values + .1/(1+env.loss_terms.sum(-1)) - 500*fail
  assert torch.allclose(reward,want,atol=1e-4),float((reward-want).abs().max())
  seen.append(len(reward))
  return original(obs,reward,done,info)
 agent._record_data_post_step=capture;updates=[]
 for i in range(2):
  t=time.perf_counter();info=agent._train_iter();torch.cuda.synchronize()
  assert all(torch.isfinite(v).all() for v in agent.state_dict().values() if torch.is_tensor(v))
  assert all(np.isfinite(float(v)) for v in info.values())
  updates.append(dict(seconds=time.perf_counter()-t,critic_loss=float(info['critic_loss'])));agent._iter+=1
 # Counter may be zero if the older posture cutoff triggers first.
 out=dict(passed=True,worlds=2048,resumed_updates=2,hand_loss_samples_checked=sum(seen),updates=updates,resume=receipt)
 (D/'gpu-tests.json').write_text(json.dumps(out));print(json.dumps(out))

def migration():
 # Execute the launcher's actual resume-config validation block against the
 # preserved checkpoint, including its early Run-LR branch and continue.
 import ast,zipfile
 from types import SimpleNamespace
 cp=json.loads((B/'checkpoint.json').read_text())['path']
 class Args(SimpleNamespace):
  def __getattr__(self,name):return None
 a=Args(resume=cp,omni_run_lr=True,absolute_walk=True,equipment_omni=str(P/'prepared'),task='walk')
 tree=ast.parse((P/'pipeline/train.py').read_text());main=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='main')
 candidates=[n for n in main.body if isinstance(n,ast.If) and ast.unparse(n.test)=='a.resume']
 node=next(n for n in candidates if 'Run LR resume config mismatch' in ast.unparse(n))
 scope=dict(a=a,zipfile=zipfile,yaml=yaml,directory=P/'prepared',
            config=yaml.safe_load((P/'prepared/env_config.yaml').read_text()),
            agent_config=yaml.safe_load((P/'prepared/agent_config.yaml').read_text()))
 exec(compile(ast.Module(body=[node],type_ignores=[]),'actual_launcher_resume_config','exec'),scope)
 (D/'migration-tests.json').write_text(json.dumps(dict(passed=True,actual_launcher_block=True,checkpoint=cp)))
 print('Actual launcher resume configuration validation passed')

if __name__=='__main__':globals()[sys.argv[1]]()
