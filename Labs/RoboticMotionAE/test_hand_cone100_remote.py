"""Run on the retained GPU only; never import torch on the user's laptop."""
import os,sys,json,time
from pathlib import Path
os.environ['PYGLET_HEADLESS']='true'
R=Path('/workspace/mimickit_trial');B=R/'progress-preflight';P=B/'package';D=R/'hand-cone100-20261106'
sys.path[:0]=[str(P/'pipeline'),str(P/'MimicKit/mimickit')]
import torch,numpy as np,yaml
torch.set_num_threads(1);torch.set_num_interop_threads(1)
from crawl_hand_forward import SPEC,hand_angles,raw_loss,outside_cone

def cpu():
 from slow_loco_disabled import net_crawl_progress
 from slow_loco_env import PeriodicPelvisTarget
 angle=torch.tensor([[99.9,0],[100,0],[100.1,0],[0,180],[180,180],[180,180]],dtype=torch.float64)*np.pi/180
 ticks=torch.tensor([21,21,20,21,21,21])
 enabled=torch.tensor([[1,1],[1,1],[1,1],[1,0],[1,1],[1,1]],dtype=torch.bool)
 active=torch.tensor([1,1,1,1,0,1],dtype=torch.bool)
 assert outside_cone(angle,ticks,enabled,active).tolist()==[False,True,False,False,False,True]
 for t in range(21):assert not outside_cone(angle,torch.full_like(ticks,t),enabled,active).any()
 target=torch.tensor([[.187,0.]])
 ratios=torch.tensor([-2.,-1.,0.,.5,1.,2.,7.])
 rewards=net_crawl_progress(target*ratios[:,None],target.expand(7,2)).clamp_max(5.)
 torch.testing.assert_close(rewards,torch.tensor([-10.,-5.,0.,2.5,5.,5.,5.]))
 # A forward/backward zero-net cycle cannot create positive progress reward.
 assert float(rewards[-1]+rewards[0])<=0
 sphere=PeriodicPelvisTarget(torch.tensor([200]),'cpu')
 actual=torch.tensor([[0.,0.,.4]]);reference=actual.clone();sphere.reset(torch.tensor([0]),actual,reference)
 for t in range(1,401):
  actual=torch.tensor([[.235*t/30,0.,.4]]);reference=torch.tensor([[.187*t/30,0.,.4]])
  sphere.update(actual,reference)
  anchor=(t//200)*200
  expected=.235*anchor/30+.187*(t-anchor)/30
  assert abs(float(sphere.target[0,0])-expected)<1e-5
 report=dict(passed=True,grace_0_through_20=True,threshold100=True,enabled_and_active_masks=True,signed_speed_cap5=True,zero_net_no_positive_reward=True,sphere_200_tick_recenter=True)
 D.mkdir(exist_ok=True);(D/'cpu-tests.json').write_text(json.dumps(report));print(json.dumps(report))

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
  cone=outside_cone(hand_angles(env._crawl_cycle_velocity[None].expand(2048,-1),rot[:,env._wrist_hand_ids]),torch.round(env._time_buf/env._engine.get_timestep()).long(),env._mse_body_enabled[:,env._wrist_hand_ids,0],(env._motion_ids==0)&(env._codes==12)&env._injured)
  assert torch.equal(cone,env._hand_cone_failed)
  assert (done[cone]==1).all()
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
