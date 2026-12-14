"""Full2048-world60Hz frequency, torque-mask, curriculum and finite-update checks."""
import os,sys,json,time
from pathlib import Path
os.environ['PYGLET_HEADLESS']='true'
R=Path('/workspace/mimickit_trial');B=R/'progress-preflight';P=B/'package';D=R/'physics60-20261109'
sys.path[:0]=[str(P/'pipeline'),str(P/'MimicKit/mimickit')]
import torch,numpy as np,yaml
torch.set_num_threads(1);torch.set_num_interop_threads(1)

import warp as wp
from util import mp_util
from slow_loco_disabled import DisabledSlowLocoEnv
from progress_policy import ProgressAgent
from resume import restore
os.chdir(P/'MimicKit');wp.init();wp.set_device('cuda:0');mp_util.init(0,1,'cuda:0',6778)
torch.manual_seed(20261014);np.random.seed(20261014)
cfg,ec,ac=[yaml.safe_load((P/'prepared'/(n+'_config.yaml')).read_text()) for n in ('env','engine','agent')]
cfg['motion_file']=str(P/'prepared/motions.yaml');cfg['omni_manifest']=str(P/'prepared/manifest.json')
env=DisabledSlowLocoEnv(cfg,ec,2048,'cuda:0',False);agent=ProgressAgent(ac,env,'cuda:0')
restore(agent,json.loads((B/'checkpoint.json').read_text())['path'])
agent._curr_obs,agent._curr_info=env.reset();agent._init_train()
from observe_many import MultiRecorder
from progress_policy import InlineReplay
rec=MultiRecorder(env,D,8);rec.phase_agent=agent
replay=InlineReplay(agent,rec,D,52726,dict(worlds=2048,control_mode='vel',training_action_noise_std=.075))
agent.inline_replay=replay
e=env._engine;d=e._solver.mjw_data;pe=e.transfer_contact.p
prev={}
rawstep=env.step
def before(action):
 global prev
 prev={k:wp.to_torch(getattr(d,k)).clone() for k in ['qpos','qvel']}
 return rawstep(action)
env.step=before
original=agent._record_data_post_step
steps=0;peak=0.
def capture(obs,reward,done,info):
 global steps,peak
 steps+=1
 v=wp.to_torch(d.qvel);maxv=float(v.abs().max());peak=max(peak,maxv)
 if maxv>200 or not torch.isfinite(v).all():
  w=int(v.abs().amax(-1).argmax());out={k:getattr(d,k).numpy()[w:w+1] for k in ['qpos','qvel','qacc','qacc_smooth','qfrc_smooth','qfrc_bias','qfrc_applied','qM','ctrl']}
  out.update({'before_'+k:v[w:w+1].cpu().numpy() for k,v in prev.items()})
  out.update({k:getattr(pe,k).numpy()[w:w+1] for k in ['free','velocity','motor_enabled','motor_impulse','contact_impulse']})
  np.savez_compressed(D/'unstable-world.npz',**out)
  print(json.dumps(dict(unstable=True,tick=steps,world=w,motion=int(env._motion_ids[w]),code=int(env._codes[w]),peak=peak)),flush=True)
  raise RuntimeError('Captured excessive speed')
 return original(obs,reward,done,info)
agent._record_data_post_step=capture
for i in range(35):
 if i==1:replay.pending=True
 replay.tick()
 t=time.time();info=agent._train_iter();torch.cuda.synchronize();agent._iter+=1
 print(json.dumps(dict(update=i,seconds=time.time()-t,peak_qvel=peak,loss=float(env.loss_terms.sum(-1).mean()))),flush=True)
print('DIAGNOSTIC PASSED')
