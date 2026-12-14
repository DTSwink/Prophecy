"""Run on the retained GPU only; never import torch on the user's laptop."""
import os,sys,json,time
from pathlib import Path
os.environ['PYGLET_HEADLESS']='true'
R=Path('/workspace/mimickit_trial');B=R/'progress-preflight';P=B/'package';D=R/'hands25-20261107'
sys.path[:0]=[str(P/'pipeline'),str(P/'MimicKit/mimickit')]
import torch,numpy as np,yaml
torch.set_num_threads(1);torch.set_num_interop_threads(1)
from crawl_hand_forward import SPEC,hand_angles,raw_loss,outside_cone

def cpu():
 assert yaml.safe_load((P/'prepared/env_config.yaml').read_text())['slow_loco_hands_air_termination'] is None
 blend_cpu()
 from pelvis_box import SPEC as BOX,outside
 from slow_loco_env import PeriodicPelvisTarget
 h=torch.tensor(BOX['half_extents_m'],dtype=torch.float64)
 # Diagonal corners are INSIDE a box even outside a20cm sphere; vertical leeway1m.
 pos=torch.tensor([[.2,.2,1],[.20002,0,0],[0,-.20002,0],[0,0,1.00002],[.19,.19,.9],[0,0,-1]],dtype=torch.float64)
 expected=[False,True,True,True,False,False]
 assert outside(pos,torch.zeros_like(pos),h).tolist()==expected
 offset=torch.tensor([10.,-4.,2.],dtype=torch.float64)
 assert outside(pos+offset,torch.zeros_like(pos)+offset,h).tolist()==expected
 w=PeriodicPelvisTarget(torch.tensor([0]),'cpu');w.box_half_extents=h;w.radius.fill_(.2)
 start=torch.tensor([[1.,2.,.4]]);w.reset(torch.tensor([0]),start,start)
 for t in range(1,601):
  ref=start+torch.tensor([[t*.01,0.,0.]]);w.update(start,ref)
  assert torch.allclose(w.target,ref,atol=1e-6)
 assert w.boundary_failed(start).item()
 w.reset(torch.tensor([0]),ref,ref);assert not w.boundary_failed(ref).item()
 D.mkdir(exist_ok=True);report=dict(passed=True,axis_boundaries=True,diagonal_corner_inside=True,world_translation_invariant=True,vertical_half_extent_m=1,no_recenter600ticks=True,episode_reset=True)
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
 assert env._progress_cap is None and env._forward_spec is None and env._forward_weight==0.
 assert env._posture_spec is None and ac['auto_phase_weight']==0.
 assert (env._pelvis_window.windows==0).all()
 assert torch.allclose(env._pelvis_window.box_half_extents,torch.tensor([.2,.2,1.],device='cuda:0'))
 assert (env._pelvis_window.radius==.2).all()
 assert env._head_floor_spec is None
 assert env._hands_air_spec is None and env._hand_reference_blend is not None
 assert env._hand_forward_spec is None and (env._failure_penalty_by_row==500).all()
 assert (env._codes==12).all() and (env._rates==.4).all() and env._episode_length==20
 agent._curr_obs,agent._curr_info=env.reset();agent._init_train()
 assert env._end_spec is None and not env._end_rows.any()
 assert env._reference_motion_starts and env._legless_hand_radius==.25
 assert torch.allclose(env._target_radii_sq[:,env._hand_radius_columns],torch.full((2048,2),.0625,device='cuda:0'))
 assert env._motion_time_offsets.std()>.01
 actual_dof=env._engine.get_dof_pos(env._get_char_id())
 actual_vel=env._engine.get_dof_vel(env._get_char_id())
 assert torch.allclose(actual_dof,env._ref_dof_pos,atol=1e-5)
 assert torch.allclose(actual_vel,env._ref_dof_vel,atol=1e-5)
 assert not env._motor_enabled_binary[:,env._motor_by_code[12]==0].any()
 for w in env.select_disabled_replay_worlds(8,0):
  meta=env.disabled_row_metadata(w)
  assert meta['initialization_type']=='reference_motion' and meta['end_state_bank_index'] is None
  assert abs(meta['row_target_radii_m']['right_hand']-.25)<1e-6 and abs(meta['row_target_radii_m']['left_hand']-.25)<1e-6

 install_guard(agent,lambda x:print('FAILURE',x,flush=True))
 seen=[];original=agent._record_data_post_step
 def capture(obs,reward,done,info):
  assert torch.allclose(env._target_radii_sq[:,env._hand_radius_columns],torch.full((2048,2),.0625,device='cuda:0'))
  assert not env._end_rows.any()
  rot=env._engine.get_body_rot(env._get_char_id())
  assert 'hand_forward' not in env.loss_term_names
  assert 'hand_forward' not in env.loss_weights
  assert set(env.loss_term_names)=={'position_mse','rotation_mse','linear_velocity_mse','angular_velocity_mse'}
  assert torch.isfinite(env.loss_terms).all() and env.loss_terms.shape==(2048,4)
  assert not env._crawl_jiggle_values.any()
  expected_failure=(env._wrist_budget.travel_streak>=3).any(-1)|(env._wrist_budget.twist_streak>=3).any(-1)
  assert torch.equal(env._wrist_budget.failed,expected_failure)
  assert (done[expected_failure]==1).all()
  assert torch.isfinite(env._wrist_budget.twist_range).all()
  from crawl_hand_rotation import angles as rot_angles,detected as rot_detected
  error=rot_angles(rot[:,env._wrist_hand_ids],env.reward_target_rot[:,env._wrist_hand_ids])
  flags=rot_detected(error,torch.round(env._time_buf/env._engine.get_timestep()).long(),env._mse_body_enabled[:,env._wrist_hand_ids,0],env._injured)
  assert torch.equal(flags,env._hand_rotation_failed) and (done[flags]==1).all()
  assert not env._posture_failed.any()
  assert not env._head_floor_failed.any()
  assert not env._hand_cone_failed.any()
  from crawl_hands_air import clearance,detected
  pos=env._engine.get_body_pos(env._get_char_id())
  bottom=clearance(pos[:,env._wrist_hand_ids],rot[:,env._wrist_hand_ids],env._hands_air_corners)
  air=detected(bottom,torch.round(env._time_buf/env._engine.get_timestep()).long(),env._injured)
  assert not env._hands_air_failed.any()
  from progress_policy import critic_context
  ctx=critic_context(env);assert torch.isfinite(ctx).all() and (ctx[:,3]==0).all()
  delta=(env._pelvis_window.target-pos[:,env._pelvis_id]).abs()
  boxfail=(delta>torch.tensor([.20001,.20001,1.00001],device='cuda:0')).any(-1)
  assert torch.equal(boxfail,env._pelvis_window.boundary_failed(pos[:,env._pelvis_id]))
  assert (done[boxfail]==1).all()
  expected_ctx=((env._pelvis_window.target-pos[:,env._pelvis_id])/env._pelvis_window.box_half_extents).clamp(-10,10)
  assert torch.allclose(ctx[:,:3],expected_ctx)
  assert not env._crawl_forward_values.any()
  fail=(done==1)
  want=1/(1+env.loss_terms.sum(-1)) - 500*fail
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



def blend_cpu():
 from types import SimpleNamespace
 from anim.mjcf_char_model import MJCFCharModel
 from anim.motion_lib import MotionLib
 from crawl_hand_blend import HandBlendReference,blend_world
 from util import torch_util as q
 from scipy.spatial.transform import Rotation as SR
 k=MJCFCharModel('cpu');k.load(str(P/'assets/uefn/humanoid_uefn.xml'))
 lib=MotionLib(str(P/'prepared/motions.yaml'),k,'cpu')
 e=SimpleNamespace(_motion_lib=lib,_kin_char_model=k,_device='cpu')
 cache=HandBlendReference(e)
 pos,rot=k.forward_kinematics(lib._frame_root_pos,lib._frame_root_rot,lib._frame_joint_rot)
 parents=q.quat_mul(rot[:,cache.parents],cache.local.expand(len(rot),-1,-1))
 world=q.quat_mul(parents,cache.rot)
 maxerr=0.
 for m in (0,1):
  start=int(lib._motion_start_idx[m]);end=start+int(lib._motion_num_frames[m])
  for f in range(start,end):
   for h,axis in enumerate([[-1,0,0],[1,0,0]]):
    r=SR.from_quat(rot[f,cache.hands[h]].numpy());v=r.apply(axis);target=cache.direction.numpy()
    theta=np.arccos(np.clip(np.dot(v,target),-1,1));cross=np.cross(v,target);norm=np.linalg.norm(cross)
    assert norm>1e-5
    desired=SR.from_rotvec(cross/norm*theta*.75)*r
    err=(desired.inv()*SR.from_quat(world[f,h].numpy())).magnitude()
    maxerr=max(maxerr,float(err));assert err<2e-5,(m,f,h,err)
  # local cached velocity agrees with an independent shortest quaternion difference.
  actual=cache.rot[start:end].numpy()
  for h in range(2):
   delta=(SR.from_quat(actual[:-1,h]).inv()*SR.from_quat(actual[1:,h])).as_rotvec()*float(lib._motion_fps[m])
   assert np.allclose(delta,cache.vel[start:end-1,h].numpy(),atol=3e-4)
 outside=int(lib._motion_start_idx[2]);assert torch.equal(cache.rot[outside:],lib._frame_joint_rot[outside:,cache.joints])
 # Mixed-row eligibility includes both crawls with two dead legs, never ordinary/one-leg/noncrawl.
 e._motion_ids=torch.tensor([0,0,0,1,1,2]);e._codes=torch.tensor([0,4,12,12,13,12]);e._injured=torch.tensor([False,True,True,True,True,True])
 assert cache.active(e,torch.arange(6)).tolist()==[False,False,True,True,True,False]
 # Endpoints: identity at0, both fingers world-forward at1, arbitrary rotations and antipodal case.
 hands=rot[:100,cache.hands];assert torch.allclose((blend_world(hands,cache.direction,0.)*hands).sum(-1).abs(),torch.ones_like(hands[...,0]),atol=1e-6)
 end=blend_world(hands,cache.direction,1.);axes=torch.tensor([[-1.,0,0],[1.,0,0]]).expand(100,-1,-1)
 assert torch.allclose(q.quat_rotate(end,axes),cache.direction.expand(100,2,-1),atol=1e-5)
 print(json.dumps(dict(blend_cpu_passed=True,max_reference_quaternion_error_rad=maxerr,scope_mask_passed=True,angular_velocity_rebuilt=True)))

if __name__=='__main__':globals()[sys.argv[1]]()
