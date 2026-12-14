import os,sys,json,time
from pathlib import Path
os.environ['PYGLET_HEADLESS']='true'
R=Path('/workspace/mimickit_trial');B=R/'progress-preflight';P=B/'package';D=R/'head-floor-20261105'
sys.path[:0]=[str(P/'pipeline'),str(P/'MimicKit/mimickit')]
import torch,numpy as np,yaml
torch.set_num_threads(1);torch.set_num_interop_threads(1)
from crawl_head_floor import SPEC,detected,recorded,clearance

def cpu():
 from slow_loco_disabled import DisabledSlowLocoEnv
 from slow_loco_env import SlowLocoEnv
 from types import SimpleNamespace
 from scipy.spatial.transform import Rotation
 import xml.etree.ElementTree as ET
 g=ET.parse(P/'assets/uefn/humanoid_uefn.xml').find(".//geom[@name='head_shape0']")
 radius,half=map(float,g.get('size').split());w,x,y,z=map(float,g.get('quat').split())
 center=np.array(list(map(float,g.get('pos').split())))
 ends=center+Rotation.from_quat([x,y,z,w]).apply([[0,0,-half],[0,0,half]])
 assert np.allclose(ends,SPEC['endpoints'],atol=1e-12) and radius==SPEC['radius_m']
 rng=np.random.default_rng(12);rots=Rotation.random(100,random_state=rng);pos=rng.normal(size=(100,3))
 oracle=np.stack([(pos+rots.apply(v))[:,2] for v in ends],-1).min(-1)-radius
 got=clearance(torch.tensor(pos),torch.tensor(rots.as_quat()),torch.tensor(ends),radius).numpy()
 np.testing.assert_allclose(got,oracle,atol=1e-12)
 bottom=torch.tensor([.002,.002,.002,.0021,-.01,-.01,-.01]);ticks=torch.tensor([19,20,21,20,20,20,20]);active=torch.tensor([1,1,1,1,1,0,1],dtype=torch.bool)
 want=torch.tensor([0,1,1,0,1,0,1],dtype=torch.bool)
 assert torch.equal(detected(bottom,ticks,active),want)
 # Actual done hook with simultaneous failures; no duplicate500.
 e=object.__new__(DisabledSlowLocoEnv);n=len(bottom);pos=torch.zeros(n,2,3);rot=torch.zeros(n,2,4);rot[:,:,3]=1
 zero=clearance(pos[:,1],rot[:,1],torch.tensor(ends,dtype=torch.float32),radius)
 pos[:,1,2]=bottom-zero
 e._motion_ids=torch.tensor([0,0,0,0,0,1,0]);e._codes=torch.full((n,),12);e._injured=torch.ones(n,dtype=torch.bool)
 e._pelvis_id=0;e._posture_head_id=1;e._get_char_id=lambda:0
 e._engine=SimpleNamespace(get_body_pos=lambda _:pos,get_body_rot=lambda _:rot,get_timestep=lambda:1/30)
 e._posture_spec=None;e._posture_delta=torch.zeros(n);e._posture_failed=torch.zeros(n,dtype=torch.bool);e._posture_totals=torch.zeros(3)
 e._head_floor_spec=SPEC;e._head_floor_ends=torch.tensor(ends,dtype=torch.float32);e._head_floor_clearance=torch.zeros(n);e._head_floor_failed=torch.zeros(n,dtype=torch.bool);e._head_floor_totals=torch.zeros(3)
 e._time_buf=ticks.float()/30;e._done_buf=torch.tensor([0,0,0,0,0,0,1]);e._reward_buf=torch.ones(n);e._reward_buf[-1]=-499
 e._failure_penalty_by_row=torch.full((n,),500.);e._jiggle_termination=SimpleNamespace(failed=torch.tensor([0,0,1,0,0,0,0],dtype=torch.bool));e._jiggle_failure_totals=torch.zeros(3)
 # Use robust penetration for integration; exact threshold tested directly above.
 pos[[1,2],1,2]-=.00001
 parent=SlowLocoEnv._update_done;SlowLocoEnv._update_done=lambda _:None
 try:e._update_done()
 finally:SlowLocoEnv._update_done=parent
 assert torch.equal(e._head_floor_failed,want),e._head_floor_clearance
 assert e._reward_buf.tolist()==[1.,-499.,-499.,1.,-499.,1.,-499.]
 with np.load(R/'head-below-pelvis-20261105/screenshot-replay.npz',allow_pickle=False) as z:
  meta=json.loads(str(z['metadata']));minimum=100
  for i,row in enumerate(meta['replay_rows']):
   suffix='' if i==0 else '_'+str(i);ref=z['reference_pose'+suffix]
   low,flags=recorded(ref,row['names'].index('head'),dict(SPEC,enabled=True));minimum=min(minimum,float(low.min()));assert not flags.any()
 for f in (P/'pipeline').glob('*.py'):compile(f.read_text(),str(f),'exec')
 out=dict(passed=True,xml_geometry_verified=True,random_orientation_tests=100,grace_boundary_verified=True,no_duplicate_failure_penalty=True,reference_min_clearance_m=minimum)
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
 assert env._head_floor_spec==SPEC and (env._failure_penalty_by_row==500).all()
 assert (env._codes==12).all() and (env._rates==.4).all() and env._episode_length==20
 agent._curr_obs,agent._curr_info=env.reset();agent._init_train()
 install_guard(agent,lambda x:print('FAILURE',x,flush=True))
 seen=[];original=agent._record_data_post_step
 def capture(obs,reward,done,info):
  positions=env._engine.get_body_pos(env._get_char_id());rot=env._engine.get_body_rot(env._get_char_id())[:,env._posture_head_id]
  delta=clearance(positions[:,env._posture_head_id],rot,env._head_floor_ends,SPEC['radius_m'])
  ticks=torch.round(env._time_buf/env._engine.get_timestep()).long()
  expected=(ticks>=20)&(delta<=SPEC['clearance_m'])
  assert torch.equal(expected,env._head_floor_failed)
  assert (done[expected]==1).all()
  seen.append(int(expected.sum()))
  return original(obs,reward,done,info)
 agent._record_data_post_step=capture;updates=[]
 for i in range(2):
  t=time.perf_counter();info=agent._train_iter();torch.cuda.synchronize()
  assert all(torch.isfinite(v).all() for v in agent.state_dict().values() if torch.is_tensor(v))
  assert all(np.isfinite(float(v)) for v in info.values())
  updates.append(dict(seconds=time.perf_counter()-t,critic_loss=float(info['critic_loss'])));agent._iter+=1
 # Counter may be zero if the older posture cutoff triggers first.
 out=dict(passed=True,worlds=2048,resumed_updates=2,head_floor_failures_checked=sum(seen),updates=updates,resume=receipt)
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
