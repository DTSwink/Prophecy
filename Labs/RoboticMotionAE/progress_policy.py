"""Privileged critic, enabled-action PPO, and concurrent frozen-policy replay.

Actor interface remains 160 inputs/34 commands. Context is training-only.
"""
import copy
import json
import math
import time
from types import SimpleNamespace
import torch
from omni_policy import OmniPPOAgent, OmniPPOModel
from learning import rl_util
from learning.base_agent import AgentMode
from envs.base_env import DoneFlags
from util import mp_util, torch_util

def atomic_json(path, value):
    temp = path.with_suffix('.tmp')
    temp.write_text(json.dumps(value))
    temp.replace(path)

CONTEXT = ('sphere_dx/r', 'sphere_dy/r', 'sphere_dz/r', 'sphere_clock',
           'sphere_radius_m', 'sphere_enabled', 'episode_remaining',
           'jiggle_streak/6', 'jiggle_warmup/30')

def replay_budget_ready(elapsed, spent, peak_capture, completed):
    # One startup capture establishes cost. Later captures need credit for their
    # complete expected cost, not merely repayment of the preceding capture.
    reserve = max(15., 1.15*peak_capture)
    return completed == 0 or spent+reserve <= .02*elapsed

def critic_context(env):
    w = env._pelvis_window
    pos = env._engine.get_body_pos(env._get_char_id())[:, env._pelvis_id]
    delta = (w.target-pos)/w.radius[:, None].clamp_min(.01)
    j = env._jiggle_termination
    return torch.cat((delta.clamp(-10, 10), torch.stack((
        (w.age % w.windows)/w.windows, w.radius, w.ready.float(),
        (1-env._time_buf/env._episode_length).clamp(0, 1),
        j.streak.float()/6., j.age.float().clamp_max(30)/30.), -1)), -1)

def masked_log_prob(dist, action, enabled):
    terms = -.5*((action-dist.mean)/dist.stddev).square()-dist.logstd-.5*math.log(2*math.pi)
    return (terms*enabled).sum(-1)

class ProgressModel(OmniPPOModel):
    def _build_critic_input_dict(self, env):
        return {'obs': SimpleNamespace(shape=(env.get_obs_space().shape[0]+len(CONTEXT),))}

    def eval_critic(self, obs, context):
        return super().eval_critic(torch.cat((obs, context), -1))

def migrate_critic(model, state):
    key = '_model._critic_layers.0.weight'
    weight = model[key]
    if weight.shape[1] == 160+len(CONTEXT):
        return 0
    assert weight.shape == (1024, 160), weight.shape
    model[key] = torch.cat((weight, weight.new_zeros((1024, len(CONTEXT)))), 1)
    optimizer = state['critic_optimizer']
    first = optimizer['param_groups'][0]['params'][0]
    for name, value in optimizer['state'].get(first, {}).items():
        if torch.is_tensor(value) and value.shape == weight.shape:
            optimizer['state'][first][name] = torch.cat((value, value.new_zeros((1024, len(CONTEXT)))), 1)
    return len(CONTEXT)

class ProgressAgent(OmniPPOAgent):
    def _build_model(self, config):
        self._model = ProgressModel(config['model'], self._env)
        self._privileged_context = True
        self._preserve_episodes_on_output = True
        self.inline_replay = None
        assert all(config[k] == 0 for k in ('action_bound_weight', 'action_entropy_weight', 'action_reg_weight'))
        assert not config.get('action_jiggle'), 'Masked regularizers require explicit implementation'

    def _decide_action(self, obs, info):
        enabled = self._env._motor_enabled_binary
        dist = self._model.eval_actor(self._obs_norm.normalize(obs))
        if self._mode == AgentMode.TRAIN:
            norm_action = dist.sample()
            random = torch.bernoulli(torch.full_like(norm_action[:, 0], self._get_exp_prob()))
            norm_action = torch.where(random[:, None] == 1, norm_action, dist.mode)
        else:
            norm_action = dist.mode
            random = torch.zeros_like(norm_action[:, 0])
        action = self._a_norm.unnormalize(norm_action.detach())
        data = dict(a_logp=masked_log_prob(dist, norm_action, enabled).detach(), rand_action_mask=random)
        data['enabled_actions'] = enabled
        data['learn_mask'] = torch.ones_like(data['rand_action_mask'])
        replay = self.inline_replay
        if replay is not None and replay.active:
            replay.actions(obs, action, data)
        return action, data

    def _record_data_pre_step(self, obs, info, action, action_info):
        super()._record_data_pre_step(obs, info, action, action_info)
        for key in ('enabled_actions', 'learn_mask'):
            self._exp_buffer.record(key, action_info[key])
        self._exp_buffer.record('critic_context', critic_context(self._env))

    def _record_data_post_step(self, next_obs, r, done, next_info):
        super()._record_data_post_step(next_obs, r, done, next_info)
        # Terminal physical state, before _reset_done_envs changes the anchor.
        self._exp_buffer.record('next_critic_context', critic_context(self._env))
        if self.inline_replay is not None and self.inline_replay.active:
            self.inline_replay.done.logical_or_(done[self.inline_replay.recorder.ids] != 0)

    def _build_train_data(self):
        self.eval()
        b = self._exp_buffer
        def values(prefix):
            inputs = dict(obs=self._obs_norm.normalize(b.get_data(prefix+'obs')),
                          context=b.get_data(prefix+'critic_context'))
            return torch_util.eval_minibatch(self._model.eval_critic, inputs,
                                             self._critic_eval_batch_size).squeeze(-1).detach()
        next_vals = values('next_')
        done = b.get_data('done')
        next_vals[done == DoneFlags.SUCC.value] = self._compute_succ_val()
        next_vals[done == DoneFlags.FAIL.value] = self._compute_fail_val()
        targets = rl_util.compute_td_lambda_return(b.get_data('reward'), next_vals, done,
                                                   self._discount, self._td_lambda)
        adv = targets-values('')
        use = (b.get_data('rand_action_mask') == 1) & (b.get_data('learn_mask') == 1)
        mean, std = mp_util.calc_mean_std(adv[use])
        b.set_data('tar_val', targets)
        b.set_data('adv', ((adv-mean)/std.clamp_min(1e-5)).clamp(-self._norm_adv_clip, self._norm_adv_clip))
        return dict(adv_mean=mean, adv_std=std)

    def _compute_critic_loss(self, batch):
        pred = self._model.eval_critic(self._obs_norm.normalize(batch['obs']), batch['critic_context']).squeeze(-1)
        mask = batch['learn_mask']
        return dict(critic_loss=((batch['tar_val']-pred).square()*mask).sum()/mask.sum().clamp_min(1))

    def _compute_actor_loss(self, batch):
        use = (batch['rand_action_mask'] == 1) & (batch['learn_mask'] == 1)
        obs = self._obs_norm.normalize(batch['obs'][use])
        if obs.shape[0] == 0:
            zero = self._model._actor_layers[0].weight.sum()*0
            return dict(actor_loss=zero,clip_frac=zero.detach(),imp_ratio=zero.detach(),auto_phase_mse=zero.detach(),auto_phase_weighted=zero.detach())
        dist = self._model.eval_actor(obs)
        logp = masked_log_prob(dist, self._a_norm.normalize(batch['action'][use]), batch['enabled_actions'][use])
        ratio = (logp-batch['a_logp'][use]).exp()
        adv = batch['adv'][use]
        ppo = -torch.minimum(adv*ratio, adv*ratio.clamp(1-self._ppo_clip_ratio, 1+self._ppo_clip_ratio)).mean()
        phase = (self._model.eval_phase(obs)-batch['next_phase'][use]).square().mean()
        return dict(actor_loss=ppo+self._phase_weight*phase,
                    clip_frac=((ratio-1).abs()>self._ppo_clip_ratio).float().mean().detach(),
                    imp_ratio=ratio.mean().detach(), auto_phase_mse=phase.detach(),
                    auto_phase_weighted=(self._phase_weight*phase).detach())

class InlineReplay:
    """Eight frozen-policy worlds share physics steps; no serial test rollout.

    The eight worlds' samples are excluded from BOTH optimizers. GPU timings and
    host work are charged conservatively, plus the reserved world fraction.
    """
    def __init__(self, agent, recorder, directory, offset, metadata):
        self.agent, self.env, self.recorder = agent, agent._env, recorder
        self.directory, self.offset, self.metadata = directory, offset, metadata
        self.active = False
        self.pending = False
        self.events = []
        self.host_seconds = self.gpu_seconds = self.capacity_seconds = 0.
        self.started = time.perf_counter()
        self.last_tick = self.started
        self.cycles = 0
        self.peak_capture_seconds = 0.
        self.last_report = {}
        original_capture = recorder.capture
        def capture():
            if self.active:
                self.measure(original_capture)
            else:
                original_capture()
        recorder.capture = capture

    def measure(self, function):
        started = time.perf_counter()
        a, b = torch.cuda.Event(enable_timing=True), torch.cuda.Event(enable_timing=True)
        a.record(); result = function(); b.record()
        self.events.append((a, b))
        self.host_seconds += time.perf_counter()-started
        return result

    def start(self):
        assert not self.active
        self.capture_cost_before = self.host_seconds+self.gpu_seconds+self.capacity_seconds
        started = time.perf_counter()
        a, r, e = self.agent, self.recorder, self.env
        ids = torch.tensor(e.select_disabled_replay_worlds(r.row_count, r.selection_round), device=e._device)
        self.frozen = SimpleNamespace(_model=copy.deepcopy(a._model).eval(),
                                     _obs_norm=copy.deepcopy(a._obs_norm), _a_norm=copy.deepcopy(a._a_norm), _phase_weight=a._phase_weight)
        for p in self.frozen._model.parameters():
            p.requires_grad_(False)
        with torch.no_grad():
            a._curr_obs, a._curr_info = a._reset_envs(ids)
        self.done = torch.zeros(len(ids), dtype=torch.bool, device=e._device)
        r.phase_agent = self.frozen
        self.iteration, self.samples = a._iter-1+self.offset, a._sample_count
        self.active = True
        with torch.no_grad():r.start()
        assert torch.equal(ids, r.ids)
        self.host_seconds += time.perf_counter()-started
        self.last_tick = time.perf_counter()

    def actions(self, obs, action, info):
        def work():
            ids = self.recorder.ids
            f = self.frozen
            action[ids] = f._a_norm.unnormalize(f._model.eval_actor(f._obs_norm.normalize(obs[ids])).mode)
            info['rand_action_mask'][ids] = 0
            info['learn_mask'][ids] = 0
        self.measure(work)

    def tick(self):
        now = time.perf_counter()
        if self.active:
            self.capacity_seconds += (now-self.last_tick)*self.recorder.row_count/self.env.get_num_envs()
        self.last_tick = now
        if self.events:
            self.events[-1][1].synchronize()
            self.gpu_seconds += sum(a.elapsed_time(b)/1000 for a,b in self.events)
            self.events.clear()
        if self.active and bool(self.done.all()):
            t = time.perf_counter()
            self.recorder.enabled = False
            result = self.recorder.finish(self.iteration, self.samples, dict(self.metadata,
                evaluation_mode='frozen_policy_concurrent_8_worlds', rollout_action_noise_std=0.,
                frozen_checkpoint_iteration=self.iteration, actor_inputs=160, critic_context=list(CONTEXT)))
            self.host_seconds += time.perf_counter()-t
            self.active = False
            self.cycles += 1
            self.peak_capture_seconds = max(self.peak_capture_seconds,
                self.host_seconds+self.gpu_seconds+self.capacity_seconds-self.capture_cost_before)
            self.frozen = None
            self.recorder.phase_agent = self.agent
            rows = result['replay_rows']
            mean_seconds = sum(r['duration_seconds'] for r in rows)/len(rows)
            mean_return = sum(sum(r['frame_rewards'][1:]) for r in rows)/len(rows)
            atomic_json(self.directory/'evaluation.json',dict(iteration=self.iteration,
                replay=result, mode='concurrent_frozen_policy', episodes=len(rows),
                mean_return=mean_return,mean_ep_len=mean_seconds*30,num_eps=len(rows)))
            writer = getattr(getattr(self.agent,'_logger',None),'_writer',None)
            if writer is not None:
                writer.add_scalar('evaluation/sampled_return',mean_return,self.samples)
                writer.add_scalar('evaluation/sampled_seconds',mean_seconds,self.samples)
                writer.flush()
        elapsed = time.perf_counter()-self.started
        # Conservative: CPU dispatch and GPU execution are counted separately.
        fraction = (self.host_seconds+self.gpu_seconds+self.capacity_seconds)/max(elapsed, 1)
        self.last_report = dict(wall_seconds=elapsed, host_seconds=self.host_seconds,
            gpu_seconds=self.gpu_seconds, reserved_capacity_seconds=self.capacity_seconds,
            overhead_fraction=fraction, completed_captures=self.cycles, active=self.active,
            target_fraction=.02, no_full_batch_evaluation=True)
        spent = self.host_seconds+self.gpu_seconds+self.capacity_seconds
        reserve = max(15., 1.15*self.peak_capture_seconds)
        self.last_report.update(peak_capture_seconds=self.peak_capture_seconds,
            next_capture_reserve_seconds=reserve,
            next_capture_credit_at_wall_seconds=(spent+reserve)/.02,
            startup_capture_exempt=True, budget_admission='reserve_next_capture')
        atomic_json(self.directory/'evaluation_budget.json',self.last_report)
        if self.pending and not self.active:
            # At most one capture per output; budget includes complete exports.
            # Initial capture is allowed before the first 10-minute denominator.
            if replay_budget_ready(elapsed, spent, self.peak_capture_seconds, self.cycles):
                self.pending = False
                self.start()
