"""Bounded full-world reset and resumed-update check; disposable, same retained GPU."""
import os,sys,json,time,hashlib
from pathlib import Path
os.environ['PYGLET_HEADLESS']='true'
R=Path('/workspace/mimickit_trial');B=R/'endstarts-preflight';P=B/'package';O=B/'report'
sys.path[:0]=[str(P/'pipeline'),str(R/'MimicKit/mimickit')]
import numpy as np,torch,warp as wp,newton,yaml
from slow_loco_disabled import DisabledSlowLocoEnv
from omni_policy import OmniPPOAgent
from learning.base_agent import AgentMode
from util import mp_util,torch_util as q

def main():
 started=time.time();os.chdir(R/'MimicKit');torch.set_num_threads(2);torch.set_num_interop_threads(1)
 wp.init();wp.set_device('cuda:0');mp_util.init(0,1,'cuda:0',6789)
 cfg,ec,ac=[yaml.safe_load((O/'prepared'/(n+'_config.yaml')).read_text()) for n in ('env','engine','agent')]
 cfg.pop('slow_loco_end_state_starts',None)
 cfg['motion_file']=str(O/'prepared/motions.yaml');cfg['omni_manifest']=str(O/'prepared/manifest.json')
 env=DisabledSlowLocoEnv(cfg,ec,2048,'cuda:0',False);env.reset();e=env._engine;c=env._get_char_id()
 # Convert recorded maximal state with the actual engine inverse kinematics.
 with np.load(B/'raw_end_states.npz',allow_pickle=False) as z:bank={k:z[k].copy() for k in z.files}
 count=len(bank['times']);ids=torch.arange(count,device='cuda:0');pose=torch.tensor(bank['pose'],device='cuda:0');v=torch.tensor(bank['world_velocities'],device='cuda:0')
 e.set_body_pos(ids,c,pose[:,:,:3]);e.set_body_rot(ids,c,pose[:,:,3:])
 e.set_body_vel(ids,c,v[:,:,:3]+torch.cross(v[:,:,3:],q.quat_rotate(pose[:,:,3:],env._body_com[ids]),dim=-1));e.set_body_ang_vel(ids,c,v[:,:,3:])
 state=e._sim_state.raw_state
 newton.eval_ik(e._sim_model,state,state.joint_q,state.joint_qd);e._sim_state.post_step_update()
 for key in ('root_vel','root_ang_vel','dof_pos','dof_vel'):bank[key]=getattr(e,'get_'+key)(c)[ids].cpu().numpy().copy()
 path=O/'prepared/crawl_end_states.npz';np.savez_compressed(path,**bank)
 spec=dict(version=1,fraction=.6,bank=path.name,sha256=hashlib.sha256(path.read_bytes()).hexdigest(),states=count,preserve_velocity=True,preserve_phase=True)
 cfg['slow_loco_end_state_starts']=spec;env.build_end_states(cfg);env.reset()
 assert int(env._end_rows.sum())==1229 and int((~env._end_rows).sum())==819
 assert env.get_obs_space().shape==(160,)
 def check_reset():
  ix=env._end_rows.nonzero().flatten();k=env._end_selection[ix];b=env._end_bank
  torch.testing.assert_close(e.get_body_pos(c)[ix],b['pose'][k,:,:3],atol=1e-6,rtol=0)
  torch.testing.assert_close(e.get_body_rot(c)[ix],b['pose'][k,:,3:],atol=1e-6,rtol=0)
  origin=e.get_body_vel(c)[ix]-torch.cross(e.get_body_ang_vel(c)[ix],q.quat_rotate(e.get_body_rot(c)[ix],env._body_com[ix]),dim=-1)
  torch.testing.assert_close(origin,b['world_velocities'][k,:,:3],atol=2e-6,rtol=1e-5)
  torch.testing.assert_close(e.get_dof_vel(c)[ix],b['dof_vel'][k])
  torch.testing.assert_close(env._get_motion_times(ix),b['times'][k])
  expected=torch.tensor([env._end_sources[int(j)]['phase'] for j in k.cpu()],device='cuda:0')
  torch.testing.assert_close(env._compute_obs(ix)[:,-2:],expected,atol=3e-5,rtol=0)
  assert not env._pelvis_window.age.any() and not env._jiggle_termination.count.any() if hasattr(env._jiggle_termination,'count') else True
  assert (env._codes==12).all() and torch.allclose(env._rates,torch.full_like(env._rates,.4))
  env._update_reward();env._time_buf.fill_(1/30);env._update_done()
  assert not env._done_buf.any(),dict(first_fail=int(env._done_buf.count_nonzero()))
  env._time_buf.zero_()
 check_reset()
 keep=torch.arange(1,2048,2,device='cuda:0');before=e.get_body_pos(c)[keep].clone();selection=env._end_selection[keep].clone()
 env.reset(torch.arange(0,2048,2,device='cuda:0'))
 torch.testing.assert_close(e.get_body_pos(c)[keep],before);torch.testing.assert_close(env._end_selection[keep],selection)
 env.reset();check_reset()
 print('RESET PHASE VELOCITY PARTIAL RESET VERIFIED',count,flush=True)
 agent=OmniPPOAgent(ac,env,'cuda:0')
 from resume import restore
 resume=json.loads((B/'resume.json').read_text());assert hashlib.sha256(Path(resume['path']).read_bytes()).hexdigest()==resume['sha256']
 restored=restore(agent,resume['path']);assert restored['optimizer_restored'] and restored['normalizer_restored']
 agent._curr_obs,agent._curr_info=agent._reset_envs();agent._init_train();failures=[]
 for it in range(3):
  agent.eval();agent.set_mode(AgentMode.TRAIN)
  with torch.no_grad():agent._rollout_train(agent._steps_per_iter)
  assert torch.isfinite(agent._curr_obs).all()
  fail=agent._exp_buffer.get_data('done')==1
  agent._build_train_data()
  if fail.any():torch.testing.assert_close(agent._exp_buffer.get_data('tar_val')[fail],agent._exp_buffer.get_data('reward')[fail])
  failures.append(int(fail.sum()));agent._update_model();assert all(torch.isfinite(x).all() for x in agent.parameters())
  print('FINITE UPDATE',it+1,'failures',failures[-1],flush=True)
 # metadata distinguishes original and continuation rows; both in eight replays.
 worlds=env.select_disabled_replay_worlds(8,0);types=[env.disabled_row_metadata(w)['initialization_type'] for w in worlds]
 assert set(types)=={'original','rollout_end'},types
 env._engine.validate_transfer_solver()
 (O/'preflight.json').write_text(json.dumps(dict(passed=True,worlds=2048,states=count,continuation_rows=1229,original_rows=819,three_updates=True,failures=failures,resume=restored,spec=spec,reset_velocities_preserved=True,reset_phase_preserved=True,no_initial_termination=True,partial_reset_isolated=True,replay_types=types,seconds=time.time()-started),indent=2))
 print('PASS',time.time()-started,flush=True)
if __name__=='__main__':main()
