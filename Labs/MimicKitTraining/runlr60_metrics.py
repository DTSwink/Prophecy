"""Observe existing episode endings; no reward/physics changes."""
import torch,json
from pathlib import Path
from envs.base_env import DoneFlags,EnvMode

class RunLRMetrics:
 def __init__(self,env):
  self.env=env;n=env.get_num_envs();device=env._device
  self.train=torch.zeros((n,3),device=device)
  self.eval=torch.zeros((n,3),device=device)
  self.seen=torch.zeros(n,dtype=torch.bool,device=device)
  self.evaluating=False
  self.sample_offset=0;self.baseline_written=False
  original=env._update_done
  def update():
   original()
   ended=env._done_buf!=DoneFlags.NULL.value
   complete=(env._done_buf==DoneFlags.TIME.value)&(env._time_buf>=env._episode_length-1/60)
   values=torch.stack((ended.float(),(ended&complete).float(),torch.where(ended,env._time_buf,0.)),dim=-1)
   if self.evaluating:
    self.eval.add_(values*(~self.seen)[:,None]);self.seen|=ended
   elif env._mode==EnvMode.TRAIN:self.train.add_(values)
  env._update_done=update
 def begin_eval(self,agent):
  self.eval.zero_();self.seen.zero_();self.evaluating=True;self.env._runlr_eval=True
  agent._curr_obs,agent._curr_info=self.env.reset()
 def report(self,values):
  result={}
  for stance,mask in [('all',torch.ones_like(self.seen)),('unarmed',self.env._equipment[self.env._fixed_motion_ids]==0),('drawn',self.env._equipment[self.env._fixed_motion_ids]==1)]:
   count,completed,seconds=values[mask].sum(0).cpu().tolist()
   if count:result[stance]=dict(episodes=int(count),completion_percent=100*completed/count,mean_survival_seconds=seconds/count)
  return result
 def log(self,writer,prefix,values,step):
  result=self.report(values)
  if writer:
   for name,row in result.items():
    for metric in ('completion_percent','mean_survival_seconds'):writer.add_scalar(prefix+'/'+name+'_'+metric,row[metric],step-self.sample_offset)
   writer.flush()
  return result
 def finish_eval(self,writer,step):
  assert self.seen.all(),'Evaluation missed first episodes'
  result=self.log(writer,'runLR_eval',self.eval,step)
  self.evaluating=False;self.env._runlr_eval=False
  return result
 def log_training(self,writer,step):
  if writer and not self.baseline_written:
   report=json.loads(Path('/workspace/mimickit_trial/baseline-60-selected.json').read_text())['baseline']
   for name,row in report.items():
    for metric in ('completion_percent','mean_survival_seconds'):writer.add_scalar('runLR_eval/'+name+'_'+metric,row[metric],0)
   self.baseline_written=True
  result=self.log(writer,'runLR_train',self.train,step);self.train.zero_();return result
