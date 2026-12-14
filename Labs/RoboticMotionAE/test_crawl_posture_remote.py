import os,sys,json,time
from pathlib import Path
os.environ['PYGLET_HEADLESS']='true'
R=Path('/workspace/mimickit_trial');B=R/'progress-preflight';P=B/'package';D=R/'head-below-pelvis-20261105'
sys.path[:0]=[str(P/'pipeline'),str(P/'MimicKit/mimickit')]
import torch,numpy as np,yaml
torch.set_num_threads(1);torch.set_num_interop_threads(1)
from crawl_posture_termination import SPEC,detected,recorded

def cpu():
 from slow_loco_disabled import DisabledSlowLocoEnv
 from slow_loco_env import SlowLocoEnv
 from types import SimpleNamespace
 threshold=SPEC['threshold_m']
 delta=torch.tensor([threshold]*3+[threshold-.0001,threshold+.0001,threshold+.1,threshold+.1])
 ticks=torch.tensor([14,15,16,15,15,15,15]);active=torch.tensor([1,1,1,1,1,0,1],dtype=torch.bool)
 want=torch.tensor([0,1,1,0,1,0,1],dtype=torch.bool)
 assert torch.equal(detected(delta,ticks,active,threshold,15),want)
 # Exercise the actual done hook. Simultaneous pre-existing sphere failure must
 # not pay a second500; inactive motion must retain its old behavior.
 e=object.__new__(DisabledSlowLocoEnv);n=len(delta);pos=torch.zeros(n,2,3);pos[:,0,2]=delta
 e._motion_ids=torch.tensor([0,0,0,0,0,1,0]);e._codes=torch.full((n,),12);e._injured=torch.ones(n,dtype=torch.bool)
 e._pelvis_id=0;e._posture_head_id=1;e._get_char_id=lambda:0
 e._engine=SimpleNamespace(get_body_pos=lambda _:pos,get_timestep=lambda:1/30)
 e._posture_spec=SPEC;e._posture_delta=torch.zeros(n);e._posture_failed=torch.zeros(n,dtype=torch.bool)
 e._time_buf=ticks.float()/30;e._done_buf=torch.tensor([0,0,0,0,0,0,1]);e._reward_buf=torch.ones(n);e._reward_buf[-1]=-499
 e._failure_penalty_by_row=torch.full((n,),500.);e._jiggle_termination=SimpleNamespace(failed=torch.tensor([0,0,1,0,0,0,0],dtype=torch.bool))
 e._jiggle_failure_totals=torch.zeros(3);e._posture_totals=torch.zeros(3)
 parent=SlowLocoEnv._update_done;SlowLocoEnv._update_done=lambda _:None
 try:e._update_done()
 finally:SlowLocoEnv._update_done=parent
 assert torch.equal(e._posture_failed,want)
 assert e._reward_buf.tolist()==[1.,-499.,-499.,1.,-499.,1.,-499.]
 with np.load(D/'screenshot-replay.npz',allow_pickle=False) as z:
  meta=json.loads(str(z['metadata']));row=meta['replay_rows'][0];pi=row['names'].index('pelvis');hi=row['names'].index('head')
  gap,flags=recorded(z['pose'],pi,hi,True,SPEC)
  assert flags[50] and gap[50]==threshold and not flags[:15].any()
  first=int(np.flatnonzero(flags)[0]);refs=[]
  for i,r in enumerate(meta['replay_rows']):
   suf='' if i==0 else '_'+str(i);ref=z['reference_pose'+suf]
   rd,rf=recorded(ref,pi,hi,True,SPEC);assert not rf.any();refs.append(float(rd.max()))
 for file in (P/'pipeline').glob('*.py'):compile(file.read_text(),str(file),'exec')
 out=dict(passed=True,threshold_m=threshold,frame50_detected=True,first_bad_tick=first,
          grace_ticks_0_to_14_pass=True,equality_at15_fails=True,no_duplicate_failure_penalty=True,
          other_motion_unaffected=True,reference_max_gap_m=max(refs))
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
 assert env._posture_spec==SPEC and (env._failure_penalty_by_row==500).all()
 assert (env._codes==12).all() and (env._rates==.4).all() and env._episode_length==20
 agent._curr_obs,agent._curr_info=env.reset();agent._init_train()
 install_guard(agent,lambda x:print('FAILURE',x,flush=True))
 seen=[];original=agent._record_data_post_step
 def capture(obs,reward,done,info):
  positions=env._engine.get_body_pos(env._get_char_id());delta=positions[:,env._pelvis_id,2]-positions[:,env._posture_head_id,2]
  ticks=torch.round(env._time_buf/env._engine.get_timestep()).long()
  expected=(ticks>=15)&(delta>=SPEC['threshold_m'])
  assert torch.equal(expected,env._posture_failed)
  assert (done[expected]==1).all()
  seen.append(int(expected.sum()))
  return original(obs,reward,done,info)
 agent._record_data_post_step=capture;updates=[]
 for i in range(2):
  t=time.perf_counter();info=agent._train_iter();torch.cuda.synchronize()
  assert all(torch.isfinite(v).all() for v in agent.state_dict().values() if torch.is_tensor(v))
  assert all(np.isfinite(float(v)) for v in info.values())
  updates.append(dict(seconds=time.perf_counter()-t,critic_loss=float(info['critic_loss'])));agent._iter+=1
 assert sum(seen)>0,'Preflight did not exercise posture failure'
 out=dict(passed=True,worlds=2048,resumed_updates=2,posture_failures_checked=sum(seen),updates=updates,resume=receipt)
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
