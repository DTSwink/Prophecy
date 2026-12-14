"""Two discarded full-batch updates and exact reset/phase/floor assertions."""
import os,sys,json,time,ast,zipfile
from pathlib import Path
os.environ['PYGLET_HEADLESS']='true'
R=Path('/workspace/mimickit_trial');P=R;sys.path[:0]=[str(P/'pipeline'),str(P/'MimicKit/mimickit')]
import torch,numpy as np,yaml,warp as wp
torch.set_num_threads(1);torch.set_num_interop_threads(1)
from util import mp_util,torch_util as q
from rotation_slow_loco import RotationSlowLocoEnv
from progress_policy import ProgressAgent
from resume import restore
from envs.base_env import DoneFlags
from types import SimpleNamespace
cp=sys.argv[1]
cfg,ec,ac=[yaml.safe_load((P/'prepared'/(n+'_config.yaml')).read_text()) for n in ('env','engine','agent')]
class Args(SimpleNamespace):
 def __getattr__(self,n):return None
a=Args(resume=cp,omni_run_lr=True,absolute_walk=True,equipment_omni=str(P/'prepared'),task='walk')
tree=ast.parse((P/'pipeline/train.py').read_text());main=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='main')
node=next(n for n in main.body if isinstance(n,ast.If) and ast.unparse(n.test)=='a.resume' and 'Run LR resume config mismatch' in ast.unparse(n))
exec(compile(ast.Module(body=[node],type_ignores=[]),'actual_resume_migration','exec'),dict(a=a,zipfile=zipfile,yaml=yaml,directory=P/'prepared',config=cfg,agent_config=ac))
os.chdir(P/'MimicKit');wp.init();wp.set_device('cuda:0');mp_util.init(0,1,'cuda:0',6778)
cfg['motion_file']=str(P/'prepared/motions.yaml');cfg['omni_manifest']=str(P/'prepared/manifest.json')
env=RotationSlowLocoEnv(cfg,ec,2048,'cuda:0',False);agent=ProgressAgent(ac,env,'cuda:0');receipt=restore(agent,cp)
assert receipt['optimizer_restored'] and receipt['normalizer_restored']
agent._curr_obs,agent._curr_info=env.reset();agent._init_train()
ids=env._all_worlds;c=env._get_char_id();eng=env._engine
assert (env._motion_ids>=2).all() and (env._adaptive_rows.tasks[:,0]>=2).all()
assert cfg['slow_loco_restored_curriculum']['velocity_mse_multiplier']==10
counts=[]
for k in range(4):
 mask=env._cohort==k;count=int((mask&env._rotation_plus).sum());assert count==round(int(mask.sum())*.6)
 counts.append([int(mask.sum()),count])
# Baked collider-clear FK must match exactly at reset, including root height.
other=ids[env._rotation_plus & ~env._is_limp(ids)];bank=env._rotation_bank_index[other]
actual=eng.get_body_pos(c)[other];expected=env._rotation_bank['body_pose'][bank,:,:3].clone()
expected[:,:,:2]+=eng.get_root_pos(c)[other,None,:2]
assert torch.allclose(actual,expected,atol=2e-6),float((actual-expected).abs().max())
# Reference phase and observation consume the same prior prediction.
prediction=torch.zeros((2048,2),device='cuda:0');prediction[:,1]=1
env.queue_phase_prediction(prediction);env._feedback_phase.copy_(env._pending_phase)
m,phase=env._command_phase();assert torch.equal(phase[env._rotation_plus],prediction[env._rotation_plus])
times=env._get_motion_times();fraction=torch.remainder(.25-env._phase_offsets[m],1.)
assert torch.allclose(times[env._rotation_plus],(fraction*env._motion_lib.get_motion_length(m))[env._rotation_plus],atol=1e-5)
# Exact bottom checks, failures override timeout and charge exactly once.
original=eng.get_body_pos(c).clone();limps=ids[env._is_limp(ids)];env._time_buf.fill_(1.)
env._reward_buf.fill_(.75);env._update_done();minimum=env._limp_floor_min[limps].clone()
shifted=original[limps].clone();shifted[:,:,2]+=(.151-minimum)[:,None];eng.set_body_pos(limps,c,shifted)
env._reward_buf.fill_(.75);env._update_done();assert not (env._done_buf==DoneFlags.FAIL.value).any()
shifted[:,:,2]-=.002;eng.set_body_pos(limps,c,shifted);env._reward_buf.fill_(.75);env._update_done()
assert (env._done_buf[limps]==DoneFlags.FAIL.value).all()
assert torch.allclose(env._reward_buf[limps],.75-env._failure_penalty_by_row[limps])
nonlimps=ids[~env._is_limp(ids)];below=original[nonlimps].clone();below[:,:,2]-=10;eng.set_body_pos(nonlimps,c,below)
env._reward_buf.fill_(.75);env._update_done();assert (env._done_buf[nonlimps]==DoneFlags.NULL.value).all()
eng.set_body_pos(ids,c,original);env._time_buf.zero_();env._reward_buf.fill_(.75);env._update_done();assert not (env._done_buf==DoneFlags.FAIL.value).any()
agent._curr_obs,agent._curr_info=env.reset();agent._init_train()
seen=[];direct_samples=[];critic_checks=[];original_record=agent._record_data_post_step
def capture(obs,reward,done,info):
 assert torch.isfinite(obs).all() and torch.isfinite(reward).all() and torch.isfinite(env.loss_terms).all()
 assert (env._motion_ids>=2).all()
 assert torch.allclose(reward,1/(1+env.loss_terms.sum(-1))-env._pose_direct_values.sum(-1)-env._failure_penalty_by_row*(done==DoneFlags.FAIL.value),atol=1e-4)
 assert not ((done==DoneFlags.FAIL.value)&~env._is_limp(ids)).any()
 assert not env._pose_direct_values[~env._rotation_plus].any()
 assert (env._pose_direct_values>=0).all() and (env._pose_direct_values.sum(-1)<.75).all()
 direct_samples.append(env._pose_direct_values.sum(-1).clone())
 seen.append(len(reward));return original_record(obs,reward,done,info)
agent._record_data_post_step=capture
from learning import rl_util
from progress_policy import critic_context
assert env.get_reward_fail()==0
assert .75/(1-agent._discount)<float(env._failure_penalty_by_row.min())
original_build=agent._build_train_data
@torch.no_grad()
def build():
 result=original_build();b=agent._exp_buffer;done=b.get_data('done')
 value=q.eval_minibatch(agent._model.eval_critic,dict(obs=agent._obs_norm.normalize(b.get_data('next_obs')),context=b.get_data('next_critic_context')),agent._critic_eval_batch_size).squeeze(-1)
 value[done==DoneFlags.FAIL.value]=agent._compute_fail_val();value[done==DoneFlags.SUCC.value]=agent._compute_succ_val()
 with_cost=rl_util.compute_td_lambda_return(b.get_data('reward'),value,done,agent._discount,agent._td_lambda)
 assert torch.allclose(with_cost,b.get_data('tar_val'),atol=1e-5)
 direct=torch.stack(direct_samples[-agent._steps_per_iter:])
 without_cost=rl_util.compute_td_lambda_return(b.get_data('reward')+direct,value,done,agent._discount,agent._td_lambda)
 difference=without_cost-with_cost;assert difference.min()>-1e-4 and difference.max()>.1
 critic_checks.append(dict(mean_target_reduction=float(difference.mean()),maximum_target_reduction=float(difference.max())))
 return result
agent._build_train_data=build
updates=[]
for i in range(2):
 start=time.perf_counter();info=agent._train_iter();torch.cuda.synchronize()
 assert all(torch.isfinite(v).all() for v in agent.state_dict().values() if torch.is_tensor(v))
 assert all(np.isfinite(float(v)) for v in info.values())
 updates.append(dict(seconds=time.perf_counter()-start,critic_loss=float(info['critic_loss'])));agent._iter+=1
result=dict(critic_target_checks=critic_checks,pose_direct_bounds_verified=True,normal_rows_unchanged=True,passed=True,worlds=2048,updates=updates,samples_checked=sum(seen),cohort_total_plus_counts=counts,
 no_crawls=True,baked_frame0_fk_verified=True,autophase_input_target_verified=True,collider_bottom_threshold_verified=True,
 no_other_failures=True,velocity_mse_multiplier=10,optimizer_restored=True,normalizer_restored=True,actual_resume_migration=True)
(R/'pose-direct-test.json').write_text(json.dumps(result));print(json.dumps(result),flush=True)
