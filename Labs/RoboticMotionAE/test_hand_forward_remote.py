import os,sys,json,time
from pathlib import Path
os.environ['PYGLET_HEADLESS']='true'
R=Path('/workspace/mimickit_trial');B=R/'progress-preflight';P=B/'package';D=R/'hand-forward-20261105'
sys.path[:0]=[str(P/'pipeline'),str(P/'MimicKit/mimickit')]
import torch,numpy as np,yaml
torch.set_num_threads(1);torch.set_num_interop_threads(1)
from crawl_hand_forward import SPEC,hand_angles,raw_loss

def cpu():
 from scipy.spatial.transform import Rotation as Rot
 from slow_loco_disabled import DisabledSlowLocoEnv
 from slow_loco_env import SlowLocoEnv
 from util import torch_util as q
 # Independent oracle over actual production motion, excluding init frame.
 calibration=json.loads((D/'calibration.json').read_text());assert SPEC==calibration['spec']
 maxima=[];weighted=[]
 with np.load(D/'calibration-replay.npz',allow_pickle=False) as z:
  meta=json.loads(str(z['metadata']))
  for i,row in enumerate(meta['replay_rows']):
   suffix='' if i==0 else '_'+str(i);pose=z['pose'+suffix][1:];names=row['names']
   pelvis=torch.tensor(pose[:,names.index('pelvis'),3:7]);hands=torch.tensor(pose[:,[names.index(s+'_hand') for s in ('right','left')],3:7])
   mat=Rot.from_quat(pelvis.numpy()).as_matrix();v=-mat[:,:2,0];side=mat[:,:2,1]
   v=np.where((np.sum(v*v,-1)<.25**2)[:,None],np.stack((-side[:,1],side[:,0]),-1),v);v/=np.linalg.norm(v,axis=-1,keepdims=True)
   heading=np.column_stack((v,np.zeros(len(v))))
   fingers=np.stack([Rot.from_quat(hands[:,j]).apply(axis) for j,axis in enumerate(SPEC['hand_axes'])],1)
   expected=np.arccos(np.clip((fingers*heading[:,None]).sum(-1),-1,1))
   actual=hand_angles(pelvis,hands).numpy();np.testing.assert_allclose(actual,expected,atol=2e-5)
   losses=raw_loss(pelvis,hands,torch.ones(len(pose),2));np.testing.assert_allclose(losses.numpy(),(np.maximum(expected-np.pi/3,0)**2).mean(-1),atol=2e-5)
   weighted.extend((losses*SPEC['weight']).tolist());maxima.append(float(np.max(abs(actual-expected))))
 assert abs(np.mean(weighted)/calibration['body_mse_mean']-1)<1e-5
 # Exact cone boundary, monotonicity, sign and roll invariance.
 pelvis=torch.tensor([[0.,0.,0.,1.]],dtype=torch.float64).expand(5,4)
 angles=np.deg2rad([0,59,60,90,180]);hands=np.stack([Rot.from_rotvec(np.column_stack((angles*0,angles*0,angles))).as_quat(),Rot.from_rotvec(np.column_stack((angles*0,angles*0,angles+np.pi))).as_quat()],1)
 hands=torch.tensor(hands);enabled=torch.ones(5,2,dtype=torch.float64)
 loss=raw_loss(pelvis,hands,enabled)
 np.testing.assert_allclose(loss.numpy(),np.maximum(angles-np.pi/3,0)**2,atol=1e-12)
 assert loss[:3].max()<1e-12 and loss[3]>0 and loss[4]>loss[3]
 roll=torch.tensor(Rot.from_rotvec([1.75,0,0]).as_quat()).expand_as(hands)
 assert torch.allclose(loss,raw_loss(pelvis,q.quat_mul(hands,roll),enabled),atol=1e-12)
 assert torch.allclose(loss,raw_loss(-pelvis,-hands,enabled),atol=1e-12)
 yaw=torch.tensor(Rot.from_rotvec([0,0,1.32]).as_quat()).expand_as(pelvis)
 assert torch.allclose(loss,raw_loss(q.quat_mul(yaw,pelvis),q.quat_mul(yaw[:,None].expand_as(hands),hands),enabled),atol=1e-12)
 assert raw_loss(pelvis,hands,enabled*0).max()==0
 vertical=torch.tensor(Rot.from_rotvec([0,np.pi/2,0]).as_quat()).expand_as(pelvis)
 assert torch.isfinite(hand_angles(vertical,hands)).all()
 # Actual integration hook: excluded rows zero, existing terms unchanged.
 e=object.__new__(DisabledSlowLocoEnv);e._flat_com_config=None;e._hand_forward_spec=SPEC
 e._motion_ids=torch.tensor([0,0,1]);e._codes=torch.tensor([12,0,12]);e._injured=torch.ones(3,dtype=torch.bool)
 e._mse_body_enabled=torch.ones(3,3,1,dtype=torch.bool);e._wrist_hand_ids=[1,2];e._pelvis_id=0
 rot=torch.cat((pelvis[-3:,None],hands[-3:]),1);zero=torch.zeros(3,3,3,dtype=torch.float64)
 parent=SlowLocoEnv._tracking_losses;SlowLocoEnv._tracking_losses=lambda self,*a:torch.ones(3,4,dtype=torch.float64)
 try:out=e._tracking_losses(zero,rot,zero,zero,zero,zero)
 finally:SlowLocoEnv._tracking_losses=parent
 assert out.shape==(3,5) and (out[:,:4]==1).all() and out[1:,4].sum()==0
 for f in (P/'pipeline').glob('*.py'):compile(f.read_text(),str(f),'exec')
 result=dict(passed=True,independent_replay_angle_errors=maxima,calibration_ratio=float(np.mean(weighted)/calibration['body_mse_mean']),cone_boundary=True,roll_and_yaw_and_quaternion_sign_invariant=True,dead_hands_excluded=True,vertical_heading_finite=True,scope_and_existing_terms_preserved=True)
 (D/'cpu-tests.json').write_text(json.dumps(result));print(json.dumps(result))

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
  expected=raw_loss(rot[:,env._pelvis_id],rot[:,env._wrist_hand_ids],torch.ones(2048,2,device='cuda:0'))*SPEC['weight']
  assert env.loss_term_names[-1]=='hand_forward'
  assert torch.isfinite(env.loss_terms).all()
  assert torch.allclose(env.loss_terms[:,-1],expected,atol=1e-4)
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
