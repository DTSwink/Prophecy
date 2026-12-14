"""Small fixed-start inference comparison; no updates or production changes."""
import sys,os,json,hashlib,time
from pathlib import Path
root=Path(sys.argv[1]);mode=sys.argv[2];checkpoint=Path(sys.argv[3]);out=Path(sys.argv[4])
sys.path[:0]=[str(Path(__file__).parent),str(root/'pipeline'),str(root/'MimicKit/mimickit')]
os.environ['PYGLET_HEADLESS']='true'
import torch,numpy as np,warp as wp,yaml
from perturbed_omni import PerturbedOmniEnv
from omni_policy import OmniPPOAgent
from resume import restore
from learning.base_agent import AgentMode
from util import mp_util
from getup_lateral import lateral_measures,lateral_failure

def main():
 torch.set_num_threads(1);torch.set_num_interop_threads(1);wp.init();wp.set_device('cuda:0');mp_util.init(0,1,'cuda:0',6798)
 os.chdir(root/'MimicKit');torch.manual_seed(20261111);np.random.seed(20261111)
 cfg,ec,ac=[yaml.safe_load((root/f'prepared/{n}_config.yaml').read_text()) for n in ['env','engine','agent']]
 hz=60 if mode=='60bounded' else 240
 ec.update(sim_freq=hz,uefn_bounded_velocity_motors=mode in ['60bounded','240bounded'],uefn_velocity_gain_scale=1.,uefn_preserve_solref_stiffness=False)
 e=PerturbedOmniEnv(cfg,ec,128,'cuda:0',False);eng=e._engine;a=OmniPPOAgent(ac,e,'cuda:0');restore(a,checkpoint);a.set_mode(AgentMode.TEST)
 torch.manual_seed(7301);np.random.seed(7301);obs,info=e.reset()
 groups=np.where(e._perturbed_getup.cpu().numpy(),'perturbed','normal').tolist()
 initial=torch.cat([eng.get_root_pos(0).reshape(-1),eng.get_root_rot(0).reshape(-1),eng.get_dof_pos(0).reshape(-1),eng.get_dof_vel(0).reshape(-1)]).cpu().numpy()
 rows=[dict(group=g,first_end=None) for g in groups];tick_records=[]
 with torch.no_grad():
  for tick in range(1,49):
   action,_=a._decide_action(obs,info);obs,reward,done,info=e.step(action)
   assert torch.isfinite(obs).all() and torch.isfinite(reward).all()
   speed=e.getup_ee_speeds();head=e.getup_head_relative_speed()
   lateral=lateral_failure(eng.get_body_pos(0),eng.get_body_rot(0),e._lateral_ids,e._recovery_rows,torch.round(e._time_buf*30),e._lateral_limits,e._lateral_initial)
   spread,feet=lateral_measures(eng.get_body_pos(0),eng.get_body_rot(0),e._lateral_ids)
   why=torch.stack(((speed>e._ee_speed_caps).any(-1),head>e._head_speed_cap,lateral),-1).cpu().numpy()
   flags=done.cpu().numpy();reasons=e._reset_reason.cpu().numpy();counts={}
   for i,row in enumerate(rows):
    if row['first_end'] is None and flags[i]:
     row.update(first_end=tick,flag=int(flags[i]),reason=int(reasons[i]),ee=bool(why[i,0]),head=bool(why[i,1]),lateral=bool(why[i,2]))
   if tick in [1,2,3,5,10,15,30,48]:
    counts={g:sum(r['first_end'] is None for r in rows if r['group']==g) for g in ['normal','perturbed']}
    tick_records.append(dict(tick=tick,survivors=counts,head_peak_deg_s=float(head.max()*180/np.pi),hand_peak=float(speed[:,:2].max()),feet_peak=float(speed[:,2:].max())))
   if all(r['first_end'] is not None for r in rows):break
 report=dict(mode=mode,checkpoint=str(checkpoint),checkpoint_sha256=hashlib.sha256(checkpoint.read_bytes()).hexdigest(),initial_sha256=hashlib.sha256(initial.tobytes()).hexdigest(),physics_hz=hz,rows=rows,timeline=tick_records,policy_noise=0,updates=0)
 out.write_text(json.dumps(report,indent=2));print('DONE',mode,str(out),flush=True)
if __name__=='__main__':main()
