"""CPU contracts followed by bounded actual-checkpoint GPU preflight."""
import os, sys, json, time, io, zipfile, copy
from pathlib import Path
os.environ['PYGLET_HEADLESS']='true'
root=Path('/workspace/mimickit_trial')
base=root/'progress-preflight'
p=base/'package'
sys.path[:0]=[str(p/'pipeline'),str(p/'MimicKit/mimickit')]
import torch, numpy as np, yaml
torch.set_num_threads(1);torch.set_num_interop_threads(1)
from progress_policy import ProgressModel, ProgressAgent, CONTEXT, masked_log_prob, migrate_critic, critic_context, InlineReplay
from omni_policy import OmniPPOModel
from learning.distribution_gaussian_diag import DistributionGaussianDiag
from types import SimpleNamespace

def cpu():
    # Likelihood/gradient invariance to arbitrary dead commands, including noise.
    torch.manual_seed(13)
    mean=torch.randn(16,34,requires_grad=True);std=torch.full_like(mean,-3.)
    d=DistributionGaussianDiag(mean,std);a=d.sample().detach();mask=torch.ones_like(a);mask[:,20:]=0
    before=masked_log_prob(d,a,mask);changed=a.clone();changed[:,20:]+=100
    torch.testing.assert_close(before,masked_log_prob(d,changed,mask))
    before.sum().backward();assert mean.grad[:,20:].abs().max()==0 and mean.grad[:,:20].abs().max()>0
    torch.testing.assert_close(d.log_prob(a),masked_log_prob(d,a,torch.ones_like(a)),atol=2e-5,rtol=1e-5)
    # Real checkpoint weights and SGD momentum survive critic-only expansion.
    cp=json.loads((base/'checkpoint.json').read_text())['path']
    with zipfile.ZipFile(cp) as z:
        model=torch.load(io.BytesIO(z.read('model.pt')),weights_only=True,map_location='cpu')
        state=torch.load(io.BytesIO(z.read('resume_state.pt')),weights_only=False,map_location='cpu')
        cfg=yaml.safe_load(z.read('agent_config.yaml'))
    import gymnasium.spaces as spaces
    env=SimpleNamespace(get_obs_space=lambda:spaces.Box(-np.inf,np.inf,(160,)), get_action_space=lambda:spaces.Box(-1.,1.,(34,)))
    old=OmniPPOModel(cfg['model'],env)
    old.load_state_dict({k[7:]:v for k,v in model.items() if k.startswith('_model.')})
    weight=model['_model._critic_layers.0.weight'].clone()
    momentum=copy.deepcopy(state['critic_optimizer'])
    assert migrate_critic(model,state)==len(CONTEXT)
    new=ProgressModel(cfg['model'],env)
    new.load_state_dict({k[7:]:v for k,v in model.items() if k.startswith('_model.')})
    obs=torch.randn(37,160);ctx=torch.randn(37,len(CONTEXT))
    torch.testing.assert_close(old.eval_actor(obs).mean,new.eval_actor(obs).mean,atol=0,rtol=0)
    torch.testing.assert_close(old.eval_phase(obs),new.eval_phase(obs),atol=0,rtol=0)
    torch.testing.assert_close(old.eval_critic(obs),new.eval_critic(obs,ctx),atol=1e-4,rtol=1e-5)
    first=momentum['param_groups'][0]['params'][0]
    torch.testing.assert_close(state['critic_optimizer']['state'][first]['momentum_buffer'][:,:160],momentum['state'][first]['momentum_buffer'],atol=0,rtol=0)
    assert state['critic_optimizer']['state'][first]['momentum_buffer'][:,160:].count_nonzero()==0
    assert migrate_critic(model,state)==0
    from slow_loco_disabled import net_crawl_progress
    target=torch.tensor([[.187,0.]])
    for f in (-2.,0.,.5,1.,2.,4.):torch.testing.assert_close(net_crawl_progress(target*f,target),torch.tensor([5*f]))
    torch.testing.assert_close((net_crawl_progress(target*2,target)+net_crawl_progress(target*0,target))/2,net_crawl_progress(target,target))
    torch.testing.assert_close(net_crawl_progress(target*3,target)+net_crawl_progress(-target*3,target),torch.zeros(1))
    # Full production Python compile catches duplicate keywords and migration syntax.
    for path in list((p/'pipeline').glob('*.py'))+[p/'MimicKit/mimickit/learning/base_agent.py']:
        compile(path.read_text(),str(path),'exec')
    result=dict(passed=True,critic_inputs=169,actor_inputs=160,actor_unchanged=True,
        critic_initial_output_preserved=True,optimizer_momentum_preserved=True,
        dead_action_gradient_zero=True,migration_idempotent=True,pull_pause_reward_equal=True)
    (base/'cpu-tests.json').write_text(json.dumps(result));print(json.dumps(result),flush=True)

def gpu():
    import warp as wp
    from util import mp_util
    from slow_loco_disabled import DisabledSlowLocoEnv
    from resume import restore
    from observe_many import MultiRecorder
    from health import install_guard
    from verify_disabled_replay import verify
    os.chdir(p/'MimicKit');wp.init();wp.set_device('cuda:0');mp_util.init(0,1,'cuda:0',6778)
    cfg,ec,ac=[yaml.safe_load((p/'prepared'/(n+'_config.yaml')).read_text()) for n in ('env','engine','agent')]
    cfg['motion_file']=str(p/'prepared/motions.yaml');cfg['omni_manifest']=str(p/'prepared/manifest.json')
    env=DisabledSlowLocoEnv(cfg,ec,2048,'cuda:0',False)
    agent=ProgressAgent(ac,env,'cuda:0')
    cp=json.loads((base/'checkpoint.json').read_text())['path']
    receipt=restore(agent,cp)
    assert receipt['optimizer_restored'] and receipt['critic_context_columns_added']==9
    agent._curr_obs,agent._curr_info=env.reset();agent._init_train()
    assert agent._model._actor_layers[0].in_features==160 and agent._model._critic_layers[0].in_features==169
    assert (env._codes==12).all() and (env._rates==.4).all()
    assert (env._failure_penalty_by_row==500).all() and env._episode_length==20
    assert (env._motor_enabled_binary.sum(-1)==20).all()
    assert (env._pelvis_window.windows==200).all()
    assert torch.allclose(env._pelvis_window.radius,torch.full_like(env._pelvis_window.radius,.55))
    # Same visible pose, different sphere -> different privileged inputs.
    obs=env._compute_obs().clone();context=critic_context(env).clone();env._pelvis_window.target[:,0]+=.1
    assert torch.equal(obs,env._compute_obs()) and not torch.equal(context,critic_context(env))
    env.reset()
    install_guard(agent,lambda x:print('FAILURE',x,flush=True))
    records=[]
    for i in range(3):
        t=time.perf_counter();info=agent._train_iter();torch.cuda.synchronize()
        assert all(torch.isfinite(v).all() for v in agent.state_dict().values() if torch.is_tensor(v))
        assert all(np.isfinite(float(v)) for v in info.values())
        assert torch.equal(agent._exp_buffer.get_data('enabled_actions'),env._motor_enabled_binary.expand(32,-1,-1))
        rows=agent._exp_buffer.get_data('reward');done=agent._exp_buffer.get_data('done')
        assert torch.all(rows[done==1]<-300), 'FAIL500 disappeared'
        records.append(dict(update=i,seconds=time.perf_counter()-t,critic_loss=float(info['critic_loss']),actor_loss=float(info['actor_loss'])))
        agent._iter+=1
    out=base/'capture';out.mkdir(exist_ok=True)
    recorder=MultiRecorder(env,out,8)
    replay=InlineReplay(agent,recorder,out,receipt['iteration_offset'],dict(worlds=2048,training_action_noise_std=.05))
    agent.inline_replay=replay
    # Directly test that only selected worlds reset and frozen actor stays fixed.
    poses=env._engine.get_body_pos(env._get_char_id()).clone();ages=env._pelvis_window.age.clone()
    replay.start();ids=recorder.ids;other=torch.ones(2048,dtype=torch.bool,device='cuda:0');other[ids]=False
    torch.testing.assert_close(poses[other],env._engine.get_body_pos(env._get_char_id())[other],atol=0,rtol=0)
    assert torch.equal(ages[other],env._pelvis_window.age[other])
    frozen={k:v.clone() for k,v in replay.frozen._model.state_dict().items()}
    capture_started=time.perf_counter()
    # One real update with off-policy exclusion, then finish deterministic replays
    # using shared physics only. This is a bounded validation, not another run.
    agent._train_iter();agent._iter+=1
    mask=agent._exp_buffer.get_data('learn_mask');assert mask[:,ids].count_nonzero()==0
    assert (mask[:,other]==1).all()
    for k,v in replay.frozen._model.state_dict().items():torch.testing.assert_close(v,frozen[k],atol=0,rtol=0)
    replay.tick()
    for i in range(20):
        if not replay.active:break
        with torch.no_grad():agent._rollout_train(32)
        replay.tick()
    assert not replay.active and replay.cycles==1,'Replay did not finish within one episode'
    check=verify(out/'replay.npz')
    report=replay.last_report
    # Amortize the measured complete capture over requested 600s cadence.
    cost=report['host_seconds']+report['gpu_seconds']+report['reserved_capacity_seconds']
    assert cost/600 < .02, ('Evaluation exceeds 2% budget',cost,report)
    result=dict(passed=True,worlds=2048,resumed_updates=4,resume=receipt,updates=records,
        evaluation_cost_seconds=cost,evaluation_fraction_per_600s=cost/600,
        evaluation=report,replay_rows=len(check['rows']),frozen_actor_verified=True,
        non_replay_worlds_not_reset=True,physics_reward_reconstruction=check)
    (base/'gpu-tests.json').write_text(json.dumps(result,indent=2));print(json.dumps({k:v for k,v in result.items() if k not in ('physics_reward_reconstruction','resume')}),flush=True)

if __name__=='__main__':globals()[sys.argv[1]]()
