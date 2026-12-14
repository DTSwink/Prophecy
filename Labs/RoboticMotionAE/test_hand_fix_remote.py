import os,sys,json,time
from pathlib import Path
os.environ['PYGLET_HEADLESS']='true'
R=Path('/workspace/mimickit_trial');B=R/'progress-preflight';P=B/'package';D=R/'hand-fix-20261105'
sys.path[:0]=[str(P/'pipeline'),str(P/'MimicKit/mimickit')]
import torch,numpy as np,yaml
torch.set_num_threads(1);torch.set_num_interop_threads(1)
from crawl_hand_forward import SPEC,hand_angles,raw_loss

def cpu():
 from scipy.spatial.transform import Rotation as Rot
 from slow_loco_disabled import DisabledSlowLocoEnv
 from slow_loco_env import SlowLocoEnv
 from util import torch_util as q
 calibration=json.loads((D/'calibration.json').read_text());assert SPEC['weight']==calibration['weight']
 weighted=[];maxima=[]
 with np.load(R/'hand-forward-20261105/calibration-replay.npz',allow_pickle=False) as z:
  meta=json.loads(str(z['metadata']))
  for i,row in enumerate(meta['replay_rows']):
   suffix='' if i==0 else '_'+str(i);pose=z['pose'+suffix][1:];names=row['names']
   hands=torch.tensor(pose[:,[names.index(s+'_hand') for s in ('right','left')],3:7])
   v=np.array(row['crawl_forward_reward']['target_velocity_xy_m_s']);v/=np.linalg.norm(v)
   heading=np.r_[v,0.];direction=torch.tensor(v,dtype=hands.dtype).expand(len(pose),2)
   fingers=np.stack([Rot.from_quat(hands[:,j]).apply(axis) for j,axis in enumerate(SPEC['hand_axes'])],1)
   expected=np.arccos(np.clip((fingers*heading).sum(-1),-1,1))
   actual=hand_angles(direction,hands).numpy();np.testing.assert_allclose(actual,expected,atol=2e-5)
   loss=raw_loss(direction,hands,torch.ones(len(pose),2));np.testing.assert_allclose(loss.numpy(),(np.maximum(expected-np.pi/3,0)**2).mean(-1),atol=2e-5)
   weighted.extend((loss*SPEC['weight']).tolist());maxima.append(float(np.max(abs(actual-expected))))
 assert abs(np.mean(weighted)/calibration['body_mse_mean']-1)<1e-5
 angles=np.deg2rad([0,59,60,90,180]);hands=np.stack([Rot.from_rotvec(np.column_stack((angles*0,angles*0,angles+np.pi))).as_quat(),Rot.from_rotvec(np.column_stack((angles*0,angles*0,angles))).as_quat()],1)
 hands=torch.tensor(hands);direction=torch.tensor([[1.,0.]],dtype=torch.float64).expand(5,2);enabled=torch.ones(5,2,dtype=torch.float64)
 loss=raw_loss(direction,hands,enabled);np.testing.assert_allclose(loss.numpy(),np.maximum(angles-np.pi/3,0)**2,atol=1e-12)
 roll=torch.tensor(Rot.from_rotvec([1.75,0,0]).as_quat()).expand_as(hands)
 assert torch.allclose(loss,raw_loss(direction,q.quat_mul(hands,roll),enabled),atol=1e-12)
 assert torch.allclose(loss,raw_loss(direction,-hands,enabled),atol=1e-12)
 assert raw_loss(direction,hands,enabled*0).max()==0
 # Exercise actual environment hook with arbitrary pelvis tilt AND yaw.
 e=object.__new__(DisabledSlowLocoEnv);e._flat_com_config=None;e._hand_forward_spec=SPEC
 e._motion_ids=torch.tensor([0,0,1]);e._codes=torch.tensor([12,0,12]);e._injured=torch.ones(3,dtype=torch.bool)
 e._mse_body_enabled=torch.ones(3,3,1,dtype=torch.bool);e._wrist_hand_ids=[1,2];e._pelvis_id=0;e._crawl_cycle_velocity=torch.tensor([1.,0.],dtype=torch.float64)
 rot=torch.cat((torch.tensor([[0.,0.,0.,1.]],dtype=torch.float64).expand(3,1,4),hands[-3:]),1);rot[0,1:]=hands[-1]
 zero=torch.zeros(3,3,3,dtype=torch.float64);parent=SlowLocoEnv._tracking_losses;SlowLocoEnv._tracking_losses=lambda self,*a:torch.ones(3,4,dtype=torch.float64)
 try:
  out=e._tracking_losses(zero,rot,zero,zero,zero,zero)
  rot[:,0]=torch.tensor(Rot.random(3,random_state=42).as_quat())
  changed=e._tracking_losses(zero,rot,zero,zero,zero,zero)
 finally:SlowLocoEnv._tracking_losses=parent
 assert torch.equal(out,changed) and out[0,-1]>0 and out[1:,-1].sum()==0 and (out[:,:4]==1).all()
 wrist=test_wrist()
 for f in (P/'pipeline').glob('*.py'):compile(f.read_text(),str(f),'exec')
 result=dict(passed=True,independent_angle_errors=maxima,calibration_ratio=float(np.mean(weighted)/calibration['body_mse_mean']),world_direction_independent_of_pelvis_tilt_and_yaw=True,cone_boundary=True,sign_and_finger_roll_invariant=True,dead_hands_excluded=True,wrist=wrist)
 (D/'cpu-tests.json').write_text(json.dumps(result));print(json.dumps(result))

def test_wrist():
 from scipy.spatial.transform import Rotation as Rot,Slerp
 from crawl_wrist_budget import WristBudget,SPEC as WS,relative_rotation,recorded,recorded_twist
 from anim.mjcf_char_model import MJCFCharModel
 from util import torch_util as q
 import pickle
 model=MJCFCharModel('cpu');model.load(str(P/'assets/uefn/humanoid_uefn.xml'));names=model.get_body_names()
 payload=json.loads((D/'rollout34981.json').read_text());conv=np.array([[1,0,0],[0,0,1],[0,-1,0]])
 firsts=[];roll_firsts=[]
 for i,row in enumerate(payload['rows']):
  pos=np.asarray(payload['positions'][i])@conv;rot=Rot.from_matrix((np.asarray(payload['basis'][i])@conv).swapaxes(-1,-2).reshape(-1,3,3)).as_quat().reshape(len(pos),-1,4)
  pose=np.concatenate((pos,rot),-1);rel=relative_rotation(torch.tensor(rot[:,[names.index(s+'_lower_arm') for s in WS['hands']]],dtype=torch.float32),torch.tensor(rot[:,[names.index(s+'_hand') for s in WS['hands']]],dtype=torch.float32))
  travel,streak,flags=recorded(pose,names,dict(WS,enabled=True));span,twist_streak=recorded_twist(pose,names,dict(WS,enabled=True))
  tracker=WristBudget(1,'cpu');tracker.reset(torch.tensor([0]),rel[:1])
  for t in range(1,len(pos)):
   tracker.update(rel[t:t+1],torch.tensor([t]),torch.tensor([True]))
   np.testing.assert_allclose(tracker.twist_range[0].numpy(),span[t],atol=1e-4)
   assert bool(tracker.failed[0])==bool(flags[t])
  hit=np.flatnonzero(flags);assert len(hit)>0;firsts.append(int(hit[0]))
  roll_firsts.append(int(np.flatnonzero((twist_streak>=3).any(-1))[0]))
  tracker.reset(torch.tensor([0]),rel[-1:]);assert tracker.twist_range.sum()==0 and not tracker.failed.any()
 # Many repeated reference cycles at offset start phases: no accumulated false
 # turns at cycle seams. Every original reference phase is permitted.
 with (P/'motions/crawl.pkl').open('rb') as f:m=pickle.load(f)
 frames=torch.tensor(m['frames'],dtype=torch.float32);_,rot=model.forward_kinematics(frames[:,:3],q.exp_map_to_quat(frames[:,3:6]),model.dof_to_rot(frames[:,6:]))
 duration=(len(frames)-1)/m['fps'];times=((np.arange(64)+.317)[:,None]*duration/64+np.arange(1201)[None,:]*(.4/30))%duration
 relatives=[]
 for side in WS['hands']:
  rel=Rot.from_quat(rot[:,names.index(side+'_lower_arm')]).inv()*Rot.from_quat(rot[:,names.index(side+'_hand')])
  relatives.append(Slerp(np.arange(len(frames))/m['fps'],rel)(times.flatten()).as_quat().reshape(64,1201,4))
 rel=torch.tensor(np.stack(relatives,2),dtype=torch.float32);tracker=WristBudget(64,'cpu');tracker.reset(torch.arange(64),rel[:,0])
 for t in range(1,1201):
  tracker.update(rel[:,t],torch.full((64,),t),torch.ones(64,dtype=torch.bool));assert not tracker.failed.any(),t
 assert (tracker.twist_range<=tracker.twist_budget).all()
 # Deliberately slow, indefinitely rolling hands defeated the old 15-tick
 # detector. Each side must now fail before completing a full revolution.
 slow=[]
 for side in (0,1):
  tracker=WristBudget(1,'cpu');initial=torch.zeros(1,2,4);initial[:,:,3]=1;tracker.reset(torch.tensor([0]),initial)
  for t in range(1,361):
   current=initial.clone();current[0,side]=torch.tensor(Rot.from_rotvec([np.deg2rad(t),0,0]).as_quat())
   tracker.update(current,torch.tensor([t]),torch.tensor([True]))
   assert (tracker.travel<tracker.budget).all()
   if tracker.failed.any():slow.append(t);break
  assert tracker.failed.any()
 # Common world turns and quaternion sign flips do not accumulate wrist roll.
 tracker=WristBudget(1,'cpu');initial=torch.zeros(1,2,4);initial[:,:,3]=1;tracker.reset(torch.tensor([0]),initial)
 for t in range(1,101):
  tracker.update(initial*((-1)**t),torch.tensor([t]),torch.tensor([True]))
 assert tracker.twist_range.max()<1e-5 and not tracker.failed.any()
 return dict(exact_bad_rollouts_first_failure=firsts,exact_bad_rollouts_roll_failure=roll_firsts,reference_64_phases_1200_ticks_pass=True,slow_right_left_roll_failure_ticks=slow,reset_and_sign_invariance=True,budget_degrees=np.rad2deg(WS['episode_twist_budget_radians']).tolist())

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
 assert env._hand_forward_spec==SPEC and (env._failure_penalty_by_row==500).all()
 assert (env._codes==12).all() and (env._rates==.4).all() and env._episode_length==20
 agent._curr_obs,agent._curr_info=env.reset();agent._init_train()
 install_guard(agent,lambda x:print('FAILURE',x,flush=True))
 seen=[];original=agent._record_data_post_step
 def capture(obs,reward,done,info):
  rot=env._engine.get_body_rot(env._get_char_id())
  expected=raw_loss(env._crawl_cycle_velocity[None].expand(2048,-1),rot[:,env._wrist_hand_ids],torch.ones(2048,2,device='cuda:0'))*SPEC['weight']
  assert env.loss_term_names[-1]=='hand_forward'
  assert torch.isfinite(env.loss_terms).all()
  assert torch.allclose(env.loss_terms[:,-1],expected,atol=1e-4)
  expected_failure=(env._wrist_budget.travel_streak>=3).any(-1)|(env._wrist_budget.twist_streak>=3).any(-1)
  assert torch.equal(env._wrist_budget.failed,expected_failure)
  assert (done[expected_failure]==1).all()
  assert torch.isfinite(env._wrist_budget.twist_range).all()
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
