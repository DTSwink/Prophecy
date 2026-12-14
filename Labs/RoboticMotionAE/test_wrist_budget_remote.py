import os,sys,json,time
from pathlib import Path
os.environ['PYGLET_HEADLESS']='true'
R=Path('/workspace/mimickit_trial');B=R/'progress-preflight';P=B/'package';D=R/'wrist-budget-20261105'
sys.path[:0]=[str(P/'pipeline'),str(P/'MimicKit/mimickit')]
import torch,numpy as np,yaml
torch.set_num_threads(1);torch.set_num_interop_threads(1)
from crawl_wrist_budget import SPEC,WristBudget,relative_rotation,angle_step,recorded

def cpu():
 from scipy.spatial.transform import Rotation as Rot,Slerp
 from types import SimpleNamespace
 from slow_loco_disabled import DisabledSlowLocoEnv
 from slow_loco_env import SlowLocoEnv
 import pickle,hashlib
 from anim.mjcf_char_model import MJCFCharModel
 from util import torch_util as q
 assert SPEC['multiplier']==1.1 and np.allclose(np.array(SPEC['reference_max_radians'])*1.1,SPEC['budget_radians'],rtol=0,atol=1e-12)
 # Streaming implementation vs independent quaternion trajectory oracle.
 with np.load(R/'wrist-roll-audit-20261105/replay.npz',allow_pickle=False) as z:
  meta=json.loads(str(z['metadata']));firsts=[]
  for i,row in enumerate(meta['replay_rows']):
   suffix='' if i==0 else '_'+str(i);pose=z['pose'+suffix];names=row['names']
   arm=torch.tensor(pose[:,[names.index(side+'_lower_arm') for side in SPEC['hands']],3:7]);hand=torch.tensor(pose[:,[names.index(side+'_hand') for side in SPEC['hands']],3:7]);relative=relative_rotation(arm,hand)
   track=WristBudget(1,'cpu');track.reset(torch.tensor([0]),relative[:1]);travel,streak,fail=recorded(pose,names,dict(SPEC,enabled=True))
   for t in range(1,len(pose)):
    track.update(relative[t:t+1],torch.tensor([t]),torch.tensor([True]))
    np.testing.assert_allclose(track.travel[0].numpy(),travel[t],atol=2e-5)
    assert np.array_equal(track.streak[0].numpy(),streak[t]);assert bool(track.failed[0])==bool(fail[t])
   hits=np.flatnonzero(fail);assert len(hits)>0;firsts.append(int(hits[0]))
   track.reset(torch.tensor([0]),relative[-1:]);assert track.history.sum()==0 and not track.failed.any() and track.streak.sum()==0
   track.update(relative[-1:],torch.tensor([1]),torch.tensor([True]));assert track.travel.max()<1e-6
 # Common rigid world rotation must never count as wrist rotation; quaternion signs irrelevant.
 rng=np.random.default_rng(8);common=torch.tensor(Rot.random(100,random_state=rng).as_quat());forearm=torch.tensor(Rot.random(100,random_state=rng).as_quat());hand=torch.tensor(Rot.random(100,random_state=rng).as_quat())
 a=relative_rotation(forearm,hand);b=relative_rotation(q.quat_mul(common,forearm),q.quat_mul(common,hand));assert angle_step(a,b).max()<1e-12;assert angle_step(a,-a).max()<1e-12
 # Every window start of independent, offset reference phases stays under budget.
 path=P/'motions/crawl.pkl';assert hashlib.sha256(path.read_bytes()).hexdigest()==SPEC['reference_motion_sha256']
 model=MJCFCharModel('cpu');model.load(str(P/'assets/uefn/humanoid_uefn.xml'));names=model.get_body_names()
 with path.open('rb') as f:motion=pickle.load(f)
 frames=torch.tensor(motion['frames'],dtype=torch.float32);pos,rot=model.forward_kinematics(frames[:,:3],q.exp_map_to_quat(frames[:,3:6]),model.dof_to_rot(frames[:,6:]));duration=(len(frames)-1)/motion['fps'];refmax=[]
 for j,side in enumerate(SPEC['hands']):
  rr=Rot.from_quat(rot[:,names.index(side+'_lower_arm')].numpy()).inv()*Rot.from_quat(rot[:,names.index(side+'_hand')].numpy());fn=Slerp(np.arange(len(frames))/motion['fps'],rr)
  times=(((np.arange(4096)+.271)*duration/4096)[:,None]+np.arange(16)[None,:]*(.4/30))%duration;quat=fn(times.flatten()).as_quat().reshape(-1,16,4)
  steps=(Rot.from_quat(quat[:,1:].reshape(-1,4))*Rot.from_quat(quat[:,:-1].reshape(-1,4)).inv()).magnitude().reshape(-1,15).sum(-1)
  assert steps.max()<SPEC['budget_radians'][j];refmax.append(float(steps.max()))
 # Grace, same-hand persistence, inactive scope, exact strict budget boundary.
 track=WristBudget(3,'cpu');base=torch.zeros(3,2,4);base[:,:,3]=1;track.reset(torch.arange(3),base)
 for t in range(1,23):
  current=base.clone();current[:,0,0]=np.sin(t*.3);current[:,0,3]=np.cos(t*.3)
  track.update(current,torch.full((3,),t),torch.tensor([True,True,False]))
  if t<=21:assert not track.failed.any()
 assert track.failed.tolist()==[True,True,False]
 # Exercise union in actual done hook and single FAIL500, including existing failure.
 e=object.__new__(DisabledSlowLocoEnv);n=3;positions=torch.zeros(n,2,3)
 e._motion_ids=torch.zeros(n,dtype=torch.long);e._codes=torch.full((n,),12);e._injured=torch.ones(n,dtype=torch.bool)
 e._pelvis_id=0;e._posture_head_id=1;e._get_char_id=lambda:0;e._engine=SimpleNamespace(get_body_pos=lambda _:positions)
 e._posture_spec=None;e._posture_delta=torch.zeros(n);e._posture_failed=torch.zeros(n,dtype=torch.bool);e._posture_totals=torch.zeros(3)
 e._head_floor_spec=None;e._head_floor_failed=torch.zeros(n,dtype=torch.bool);e._head_floor_totals=torch.zeros(3)
 e._wrist_budget=track;e._wrist_totals=torch.zeros(3);e._done_buf=torch.tensor([0,1,0]);e._reward_buf=torch.tensor([1.,-499.,1.]);e._failure_penalty_by_row=torch.full((n,),500.);e._jiggle_termination=SimpleNamespace(failed=torch.zeros(n,dtype=torch.bool));e._jiggle_failure_totals=torch.zeros(3)
 parent=SlowLocoEnv._update_done;SlowLocoEnv._update_done=lambda _:None
 try:e._update_done()
 finally:SlowLocoEnv._update_done=parent
 assert e._reward_buf.tolist()==[-499.,-499.,1.]
 for f in (P/'pipeline').glob('*.py'):compile(f.read_text(),str(f),'exec')
 out=dict(passed=True,base_reference_passes=True,reference_max_radians=refmax,rolling_exploit_first_failure_ticks=firsts,independent_streaming_reconstruction=True,reset_clears_history=True,common_rotation_and_quaternion_sign_invariant=True,grace_and_persistence=True,no_duplicate_failure_penalty=True)
 (D/'cpu-tests.json').write_text(json.dumps(out));print(json.dumps(out))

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
 assert env._wrist_spec==SPEC and (env._failure_penalty_by_row==500).all()
 assert (env._codes==12).all() and (env._rates==.4).all() and env._episode_length==20
 agent._curr_obs,agent._curr_info=env.reset();agent._init_train()
 install_guard(agent,lambda x:print('FAILURE',x,flush=True))
 seen=[];original=agent._record_data_post_step
 def capture(obs,reward,done,info):
  ticks=torch.round(env._time_buf/env._engine.get_timestep()).long()
  expected=(env._wrist_budget.streak>=3).any(-1)
  assert torch.equal(expected,env._wrist_budget.failed)
  assert (done[expected]==1).all() and (ticks[expected]>=22).all()
  assert torch.allclose(env._wrist_budget.travel,env._wrist_budget.history.sum(1))
  seen.append(int(expected.sum()))
  return original(obs,reward,done,info)
 agent._record_data_post_step=capture;updates=[]
 for i in range(2):
  t=time.perf_counter();info=agent._train_iter();torch.cuda.synchronize()
  assert all(torch.isfinite(v).all() for v in agent.state_dict().values() if torch.is_tensor(v))
  assert all(np.isfinite(float(v)) for v in info.values())
  updates.append(dict(seconds=time.perf_counter()-t,critic_loss=float(info['critic_loss'])));agent._iter+=1
 # Counter may be zero if the older posture cutoff triggers first.
 out=dict(passed=True,worlds=2048,resumed_updates=2,wrist_budget_failures_checked=sum(seen),updates=updates,resume=receipt)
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
