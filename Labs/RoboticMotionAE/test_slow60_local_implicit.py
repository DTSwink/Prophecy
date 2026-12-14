"""Discarded local full-environment test of the official full-implicit backport."""
import os, sys, json, time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
D=ROOT/'Saved/MimicKitSlowLoco/physics60-20261109';P=D/'local-package'
os.environ['PYGLET_HEADLESS']='true'
sys.path[:0]=[str(D/'cpu-runtime'),str(D),str(P/'pipeline'),str(P/'MimicKit/mimickit')]
import torch,numpy as np,yaml,warp as wp
torch.set_num_threads(1);torch.set_num_interop_threads(1)
from native_implicit_bias import NativeImplicitBias
import native_bounded_motors as motors
from mujoco_warp._src import support
mode=sys.argv[3] if len(sys.argv)>3 else 'after'
old_acceleration=motors.forward.fwd_acceleration
def acceleration(m,d,factorize=False):
 old_acceleration(m,d,factorize)
 motor=getattr(m,'uefn_velocity_motors',None)
 if motor is not None and d is motor.data and mode=='split':
  wp.copy(d.qacc_smooth,motor.full_implicit.solve(d.qfrc_smooth))
  support.mul_m(m,d,d.qfrc_smooth,d.qacc_smooth)
motors.forward.fwd_acceleration=acceleration
old_init=motors.CoupledVelocityMotors.__init__
def init(self,m,d,c):
 old_init(self,m,d,c);self.full_implicit=NativeImplicitBias(m,d,c)
def integrate(self,m,d):
 if not m.opt.disableflags & motors.types.DisableBit.ACTUATION:
  wp.launch(motors.read_solution,dim=d.nworld,inputs=[self.rows,d.efc.force,d.qacc,self.torque,self.stats,d.actuator_force],device=d.qvel.device)
 motors.forward._advance(m,d,d.qacc if mode=='split' else self.full_implicit.solve())
motors.CoupledVelocityMotors.__init__=init
motors.CoupledVelocityMotors.integrate=integrate
from util import mp_util
from slow_loco_disabled import DisabledSlowLocoEnv
from progress_policy import ProgressAgent
from resume import restore
os.chdir(P/'MimicKit');wp.init();wp.set_device('cuda:0');mp_util.init(0,1,'cuda:0',6786)
torch.manual_seed(20261014);np.random.seed(20261014)
cfg,ec,ac=[yaml.safe_load((P/'prepared'/(n+'_config.yaml')).read_text()) for n in ('env','engine','agent')]
cfg['motion_file']=str(P/'prepared/motions.yaml');cfg['omni_manifest']=str(P/'prepared/manifest.json')
n=int(sys.argv[1]) if len(sys.argv)>1 else 256
env=DisabledSlowLocoEnv(cfg,ec,n,'cuda:0',False);agent=ProgressAgent(ac,env,'cuda:0')
restore(agent,str(D/'checkpoint_0052725_final.zip'))
agent._curr_obs,agent._curr_info=env.reset();agent._init_train()
data=env._engine._solver.mjw_data;original=agent._record_data_post_step
ticks=0;peak=0.;results=[]
def capture(obs,reward,done,info):
 global ticks,peak
 ticks+=1;v=wp.to_torch(data.qvel);pv=float(v.abs().max());peak=max(peak,pv)
 if not torch.isfinite(v).all() or pv>500:
  w=int(v.abs().amax(-1).argmax())
  out=dict(passed=False,tick=ticks,peak=pv,world=w,motion=int(env._motion_ids[w]),code=int(env._codes[w]))
  (D/('local-implicit-'+mode+'-validation.json')).write_text(json.dumps(out,indent=2));print(out,flush=True)
  raise RuntimeError('Unstable full-implicit diagnostic')
 return original(obs,reward,done,info)
agent._record_data_post_step=capture
for i in range(int(sys.argv[2]) if len(sys.argv)>2 else 20):
 t=time.time();info=agent._train_iter();torch.cuda.synchronize();agent._iter+=1
 result=dict(update=i,seconds=time.time()-t,peak_qvel=peak,loss=float(env.loss_terms.sum(-1).mean()))
 results.append(result);print(json.dumps(result),flush=True)
(D/('local-implicit-'+mode+'-validation.json')).write_text(json.dumps(dict(passed=True,worlds=n,ticks=ticks,results=results),indent=2))
