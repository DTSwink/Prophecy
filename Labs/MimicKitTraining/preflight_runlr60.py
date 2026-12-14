"""Frozen checkpoint baselines first; optional discarded PPO verification."""
import os,sys,json,time,argparse
from pathlib import Path
os.environ.setdefault('PYGLET_HEADLESS','true')
ROOT=Path('/workspace/mimickit_trial')
sys.path[:0]=[str(ROOT/'pipeline'),str(ROOT/'MimicKit/mimickit')]
import torch,numpy as np,warp as wp,yaml
from perturbed_omni import PerturbedOmniEnv
from omni_policy import OmniPPOAgent
from resume import restore
from util import mp_util
from learning.base_agent import AgentMode
from runlr60_metrics import RunLRMetrics

def main():
 p=argparse.ArgumentParser();p.add_argument('--hz',type=int,choices=[60,240],required=True);p.add_argument('--ppo',action='store_true');p.add_argument('--worlds',type=int,default=64);p.add_argument('--preserve-stiffness',action='store_true');a=p.parse_args()
 torch.set_num_threads(1);torch.set_num_interop_threads(1)
 wp.init();wp.set_device('cuda:0');mp_util.init(0,1,'cuda:0',6795);torch.manual_seed(20261109);np.random.seed(20261109)
 os.chdir(ROOT/'MimicKit')
 cfg,ec,ac=[yaml.safe_load((ROOT/'prepared'/(n+'_config.yaml')).read_text()) for n in ('env','engine','agent')]
 ec['sim_freq']=a.hz
 if a.preserve_stiffness:
  import native_uefn_engine
  original=native_uefn_engine.configure_native_model
  def configure(m,metadata,physics_hz=240):
   result=original(m,metadata,physics_hz)
   for ref in (m.geom_solref,m.jnt_solref):
    positive=(ref[:,0]>0)&(ref[:,1]>0)
    tc=ref[positive,0].copy();ratio=ref[positive,1].copy()
    ref[positive,0]=-1/(tc*tc*ratio*ratio);ref[positive,1]=-2/tc
   return result
  native_uefn_engine.configure_native_model=configure
 env=PerturbedOmniEnv(cfg,ec,a.worlds,'cuda:0',False)
 assert env._idle_rows==0 and not env._perturbed_rows.any() and not env._recovery_rows.any()
 assert env._engine._sim_steps==a.hz//30 and abs(env._engine._solver.mj_model.opt.timestep-1/a.hz)<1e-9
 assert len(env._prior_ids)==0 and env._adaptive_rows is None
 assert not env._final.plus.any() and not env._final.minus.any() and not env._final.pushed.any()
 agent=OmniPPOAgent(ac,env,'cuda:0');receipt=restore(agent,ROOT/'resume.zip')
 from lossless_runtime import install
 optimization=install(agent,env)
 agent._init_train();agent.set_mode(AgentMode.TEST)
 metrics=RunLRMetrics(env);metrics.begin_eval(agent);start=time.perf_counter()
 for tick in range(305):
  with torch.no_grad():
   action,_=agent._decide_action(agent._curr_obs,agent._curr_info)
   obs,reward,done,info=env.step(action)
  assert torch.isfinite(obs).all() and torch.isfinite(reward).all()
  agent._curr_obs,agent._curr_info=env.reset(torch.where(done!=0)[0])
  if metrics.seen.all():break
 result=metrics.finish_eval(None,0)
 m=env._engine._solver.mj_model
 report=dict(physics_hz=a.hz,policy_hz=30,worlds=a.worlds,preserve_stiffness=a.preserve_stiffness,baseline=result,optimization=optimization,seconds=time.perf_counter()-start,checkpoint=receipt,
  first_episode_only=True,fixed_reference_start_phases=32,stances=['unarmed','drawn'],perturbations=False,
  engine=env._engine.native_profile_report,
  physical_parameters=dict(timestep=m.opt.timestep,integrator=int(m.opt.integrator),geom_solref=np.unique(m.geom_solref,axis=0).tolist(),
   jnt_solref=np.unique(m.jnt_solref,axis=0).tolist(),dof_damping=m.dof_damping.tolist(),actuator_gain=m.actuator_gainprm.tolist(),force_range=m.actuator_forcerange.tolist()))
 if a.ppo:
  agent.set_mode(AgentMode.TRAIN);agent._curr_obs,agent._curr_info=env.reset()
  updates=[]
  for _ in range(2):
   r=agent._train_iter();assert np.isfinite(r['mean_return']);assert all(torch.isfinite(x).all() for x in agent.parameters())
   updates.append({k:float(v) for k,v in r.items() if isinstance(v,(int,float))})
  report['discarded_ppo_updates']=updates
 name='gpu-preflight.json' if a.ppo else f'baseline-{a.hz}'+('-stiffness' if a.preserve_stiffness else '')+'.json'
 (ROOT/name).write_text(json.dumps(report,indent=2));print(json.dumps(report),flush=True)
if __name__=='__main__':main()
