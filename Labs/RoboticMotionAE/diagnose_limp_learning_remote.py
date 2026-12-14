"""One bounded, frozen-policy diagnostic on retained GPU. No optimizer or run edits."""
import os,sys,time,json,zipfile,hashlib
from pathlib import Path
os.environ.update(PYGLET_HEADLESS='true',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1')
R=Path('/workspace/mimickit_trial');D=R/'limp-deep-audit-20261109'
assert os.name!='nt' and (R/'MimicKit').is_dir(), 'Run only on the retained cloud pod, never on the laptop'
D.mkdir(exist_ok=True)
sys.path[:0]=[str(R/'pipeline'),str(R/'MimicKit/mimickit')]
import numpy as np,torch,yaml,warp as wp
torch.set_num_threads(1);torch.set_num_interop_threads(1)
from slow_loco_disabled import DisabledSlowLocoEnv
from progress_policy import ProgressAgent,critic_context
from learning.base_agent import AgentMode
from util import mp_util

def main():
    started=time.perf_counter();torch.manual_seed(20261109);np.random.seed(20261109)
    os.chdir(R/'MimicKit');wp.init();wp.set_device('cuda:0');mp_util.init(0,1,'cuda:0',6793)
    cfg,ec,ac=[yaml.safe_load((R/'prepared'/(n+'_config.yaml')).read_text()) for n in ('env','engine','agent')]
    cfg.update(motion_file=str(R/'prepared/motions.yaml'),omni_manifest=str(R/'prepared/manifest.json'))
    N=256;env=DisabledSlowLocoEnv(cfg,ec,N,'cuda:0',False);agent=ProgressAgent(ac,env,'cuda:0')
    cp=Path(json.loads((D/'pin.json').read_text())['checkpoint'])
    with zipfile.ZipFile(cp) as z:(D/'model.pt').write_bytes(z.read('model.pt'))
    agent.load(str(D/'model.pt'));agent._init_train();agent._sample_count=4_000_000_000
    agent.eval();agent.set_mode(AgentMode.TRAIN);obs,info=env.reset()
    # Freeze diagnostic quotas; production sampler is in a separate process.
    env._adaptive_rows.next_report=float('inf')
    eng=env._engine;c=env._get_char_id();H={};advstats=[]
    meta=dict(checkpoint=str(cp),sha256=hashlib.sha256(cp.read_bytes()).hexdigest(),worlds=N,ticks=512,
              no_optimizer_steps=True,noise=.05,norm_mean=agent._obs_norm._mean.cpu().tolist(),
              norm_std=agent._obs_norm._std.cpu().tolist(),action_scale=agent._a_norm._std.cpu().tolist(),
              fail_bootstrap=float(agent._compute_fail_val()),scope='Frozen mixed-task diagnostic; not production PPO batch')
    print('READY',time.perf_counter()-started,flush=True)
    with torch.no_grad():
      for tick in range(512):
        raw=(obs-agent._obs_norm._mean)/agent._obs_norm._std
        norm=agent._obs_norm.normalize(obs);ctx=critic_context(env);dist=agent._model.eval_actor(norm)
        v=agent._model.eval_critic(norm,ctx).squeeze(-1)
        # Counterfactual flag only: same physical observation, no physics mutation.
        alt=obs.clone();alt[:,154:156]=1.
        cf=agent._model.eval_actor(agent._obs_norm.normalize(alt)).mode
        delta=(cf-dist.mode)*env._motor_enabled_binary
        action,ai=agent._decide_action(obs,info)
        keys=dict(motion=env._motion_ids.clone(),cohort=env._cohort.clone(),code=env._codes.clone(),age=env._timestep_buf.clone(),
                  value=v,obs_clipped=(raw.abs()>10).float(),flag_effect=(delta.square().sum(-1)/env._motor_enabled_binary.sum(-1)).sqrt(),
                  head=env.actual_head_height.clone(),strength=env.head_strength_fraction.clone(),
                  support_dof_vel=eng.get_dof_vel(c)[:,20:].clone(),action=action.clone())
        agent._record_data_pre_step(obs,info,action,ai)
        nxt,r,done,ninfo=env.step(action);agent._record_data_post_step(nxt,r,done,ninfo)
        nv=agent._model.eval_critic(agent._obs_norm.normalize(nxt),critic_context(env)).squeeze(-1)
        force=eng._dof_forces[0]
        keys.update(reward=r,done=done,loss=env.loss_terms,next_value=nv,torque=force.clone(),
                    pos=eng.get_body_pos(c)[:,[0,2,11,14]].clone(),motor_mask=env._motor_mask.clone())
        for k,x in keys.items():H.setdefault(k,[]).append(x.cpu().numpy().copy())
        obs,info=env.reset(torch.where(done!=0)[0]);agent._curr_obs,agent._curr_info=obs,info;agent._exp_buffer.inc()
        if (tick+1)%32==0:
            st=agent._build_train_data();b=agent._exp_buffer
            H.setdefault('advantage',[]).extend(b.get_data('adv').cpu().numpy().copy())
            H.setdefault('target_value',[]).extend(b.get_data('tar_val').cpu().numpy().copy())
            advstats.append({k:float(v) for k,v in st.items()});b.clear()
        if (tick+1)%128==0:print('TICKS',tick+1,'SECONDS',time.perf_counter()-started,flush=True)
    np.savez_compressed(D/'frozen-diagnostic.npz',**{k:np.asarray(v) for k,v in H.items()})
    meta.update(seconds=time.perf_counter()-started,advantage_stats=advstats,body_names=env._kin_char_model.get_body_names())
    (D/'diagnostic-meta.json').write_text(json.dumps(meta,indent=2));print('COMPLETE',meta['seconds'],flush=True)

if __name__=='__main__':main()
