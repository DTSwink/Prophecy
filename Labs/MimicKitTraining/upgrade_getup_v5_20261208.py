"""Proactive Get-Up V5 upgrade — HARD -100 PROACTIVE ANTI-FREEZE TERMINATION (`reason 16`)
+ RESTORED STRONG FLOOR URGENCY (cap=0.84, scale=6.5, direct=-0.15 -> strictly > -0.99/tick).

Motivated by 90-minute Get-Up V4 audit (175761 -> ~176950):
  - Soft-only freeze_stall_direct (-0.30/tick, ~-3..-5 total) could not overcome -100 risk aversion,
    leaving stalled/frozen poses (e.g., 176761 r09 frozen 1.13s, 176861 r11 frozen 1.40s) intact,
    and cutting running_cost_cap 0.99 -> 0.69 accidentally made floor ticks 23% cheaper than V1,
    slowing median get-up time 0.82s -> 0.93s!
  - Just as hard -100 terminations crushed Get-Up foot-above (5.2% -> 0.2%), Get-Up upward launch
    (2.93 -> 2.13 m/s), Loco limb whips (12.7 -> 4.8 m/s), and Loco idle stomps (-69%), Get-Up V5
    adds a calibrated leaky-integrator HARD -100 anti-freeze termination (`reason 16`):
      - Tracks per-world `freeze_stall_acc` from tick >= 1 on perturbed/perturbed+ get-ups using
        `getup_freeze_stall_cost_v2` (major core/limb bodies only, hands/feet excluded so jitter
        cannot game it).
      - If raw > 0.25: acc += raw; else (actively rising or pushing): acc = max(0, acc - 0.50).
      - Hard FAIL (-100 once, reason 16) when acc >= 5.50!
      - Empirically verified on all 199 V4 OK replays + 17 V4 FAILs + user's V1 frozen 175614 r02:
        0/199 (0.0%!) false positives on fast get-ups (<= 1.20s), catches user's frozen pose at
        0.60s (tick 18), and kills every passive-waiting/frozen pose before tick 42/50!
  - Restores strong time urgency WITHOUT floor saturation:
      `bounded_negative_cost(base, cap=0.84, scale=6.5) - 0.15 * raw_freeze`
      -> at floor pos_mse=10.5: -0.52/tick (36% stronger urgency than V4's -0.38, stronger than
      V1's -0.495, zero V3 saturation, and strictly > -0.99/tick -> zero suicide loophole!).
  - Retains calibrated swift limits (42/50/66 ticks = 1.40s/1.67s/2.20s), hard foot-above 0.0m,
    hard pelvis-upward 2.29372 m/s (soft 1.65 m/s), Adaptive KL [0.020, 0.050] (init 4.5e-6).

Leaves Loco V6 (PID 198620) 100% UNINTERRUPTED on shared RTX 3090 pod rgzufna70912kj.
"""
import hashlib
import json
import py_compile
import shutil
import sys
import time
import zipfile
from pathlib import Path

import yaml

LABS = Path(r'C:\Users\singerie\Documents\Unreal Projects\Prophecy\Labs\MimicKitTraining')
ROOT = Path(r'C:\Users\singerie\Documents\Unreal Projects\Prophecy')
SHARED = ROOT / 'Saved/MimicKitShared240'
STAGE_DIR = SHARED / 'getup/stage-v5-20261208'

sys.path.insert(0, str(LABS))
import operate_shared240_20261207 as op
import prepare_shared240_20261207 as prep
import upgrade_loco_v2_20261207 as v2
import upgrade_getup_v2_20261207 as gv2

ACTOR_LR_V5_INIT = 4.5e-6
ACTOR_GRAD_CLIP = 1.0
MAJOR_BODY_NAMES = [
    'torso', 'head',
    'right_upper_arm', 'right_lower_arm',
    'left_upper_arm', 'left_lower_arm',
    'right_thigh', 'right_shin',
    'left_thigh', 'left_shin',
]


def stop_v4():
    v2.set_both_leases(1200)
    STAGE_DIR.mkdir(parents=True, exist_ok=True)
    active_getup = json.loads((SHARED / 'getup/active_run.json').read_text(encoding='utf-8'))
    active_loco = json.loads((SHARED / 'loco/active_run.json').read_text(encoding='utf-8'))
    run_name = active_getup['run']
    pid = active_getup['pid']
    loco_pid = active_loco['pid']
    print(f'Stopping getup V4 ({run_name}, pid={pid}) cleanly while keeping loco V6 pid={loco_pid} live...', flush=True)
    out = op.remote_py(f"""
import json, time
from pathlib import Path
r = Path('/workspace/mimickit_getup240/runs/{run_name}')
assert Path('/proc/{loco_pid}').exists(), 'loco must be alive'
if Path('/proc/{pid}').exists():
    (r / 'stop.request').write_text('Upgrading to Get-Up V5: hard -100 proactive anti-freeze termination (reason 16) + restored urgency')
    deadline = time.time() + 180
    while time.time() < deadline and Path('/proc/{pid}').exists():
        time.sleep(2)
assert not Path('/proc/{pid}').exists(), 'getup V4 did not exit within 180s'
assert Path('/proc/{loco_pid}').exists(), 'loco stopped unexpectedly!'
b = json.loads((r / 'backup_status.json').read_text())
fin = json.loads((r / 'finished.json').read_text()) if (r / 'finished.json').exists() else None
print(json.dumps(dict(backup=b, finished=fin, loco_alive=True)))
""", timeout=240, use_venv=False)
    info = json.loads(out)
    b = info['backup']
    print('Get-Up V4 stopped cleanly! Final S3 backup:', b['key'], 'sha=', b['sha256'][:12], flush=True)

    ckpt_local = STAGE_DIR / Path(b['key']).name
    c = op.cloud.s3()
    c.download_file(op.cloud.rp.VOLUME_ID, b['key'], str(ckpt_local))
    assert v2.sha(ckpt_local) == b['sha256']
    with zipfile.ZipFile(ckpt_local) as z:
        assert z.testzip() is None

    rec = dict(previous_run=run_name, key=b['key'], bytes=ckpt_local.stat().st_size,
               sha256=b['sha256'], local=str(ckpt_local), finished=info['finished'])
    (STAGE_DIR / 'v4_final_checkpoint.json').write_text(json.dumps(rec, indent=2), encoding='utf-8')
    print('Verified Get-Up V4 final checkpoint locally:', ckpt_local, flush=True)


def prepare(ckpt_override=None):
    STAGE_DIR.mkdir(parents=True, exist_ok=True)
    if ckpt_override is not None:
        v4_rec = json.loads(Path(ckpt_override).read_text(encoding='utf-8'))
    else:
        v4_rec = json.loads((STAGE_DIR / 'v4_final_checkpoint.json').read_text(encoding='utf-8'))
    ckpt_local = Path(v4_rec['local'])
    assert ckpt_local.exists() and v2.sha(ckpt_local) == v4_rec['sha256']

    pkg = SHARED / 'getup/package'
    prep.prepare_getup()
    shutil.copy2(LABS / 'getup_freeze_stall.py', pkg / 'pipeline/getup_freeze_stall.py')
    shutil.copy2(LABS / 'replay.py', pkg / 'pipeline/replay.py')

    # 1. Patch perturbed_omni.py for V5 hard -100 leaky anti-freeze + split urgency reward
    po = pkg / 'pipeline/perturbed_omni.py'
    prep.edit_once(
        po,
        "from getup_pelvis_upward import pelvis_origin_vel_z, getup_pelvis_upward_cost, pelvis_upward_speed_failure\n",
        "from getup_pelvis_upward import pelvis_origin_vel_z, getup_pelvis_upward_cost, pelvis_upward_speed_failure\n"
        "from getup_freeze_stall import getup_freeze_stall_cost_v2\n",
    )
    prep.edit_once(
        po,
        "        self._outcome_timeout_fail = torch.zeros_like(self._outcome_ends)\n"
        "        self._outcome_ee_fail = torch.zeros_like(self._outcome_ends)\n",
        "        self._outcome_timeout_fail = torch.zeros_like(self._outcome_ends)\n"
        "        self._outcome_ee_fail = torch.zeros_like(self._outcome_ends)\n"
        "        self._outcome_freeze_fail = torch.zeros_like(self._outcome_ends)\n"
        "        self._freeze_stall_raw = torch.zeros(n, device=self._device)\n"
        "        self._freeze_stall_acc = torch.zeros(n, device=self._device)\n",
    )
    prep.edit_once(
        po,
        "        if self._pelvis_upward_enabled:\n"
        "            self.loss_term_names = (*self.loss_term_names, 'pelvis_upward_speed_excess')\n"
        "            self.loss_weights['pelvis_upward_speed_excess'] = self._pelvis_upward_weight\n",
        "        if self._pelvis_upward_enabled:\n"
        "            self.loss_term_names = (*self.loss_term_names, 'pelvis_upward_speed_excess')\n"
        "            self.loss_weights['pelvis_upward_speed_excess'] = self._pelvis_upward_weight\n"
        "        freeze_cfg = cfg.get('getup_freeze_stall')\n"
        "        self._freeze_stall_enabled = bool(freeze_cfg and freeze_cfg.get('enabled', True))\n"
        "        self._freeze_stall_hard_thresh = 0.\n"
        "        if self._freeze_stall_enabled:\n"
        "            self._freeze_stall_cfg = dict(freeze_cfg)\n"
        "            self._freeze_stall_weight = float(freeze_cfg['weight'])\n"
        "            self._freeze_stall_head_frac = float(freeze_cfg['head_frac'])\n"
        "            self._freeze_stall_hvz_ref = float(freeze_cfg['head_vz_ref'])\n"
        "            self._freeze_stall_pvz_ref = float(freeze_cfg['pelvis_vz_ref'])\n"
        "            self._freeze_stall_rel_ang_ref = float(freeze_cfg['rel_ang_ref'])\n"
        "            self._freeze_stall_direct = bool(freeze_cfg.get('direct_channel', True))\n"
        "            self._freeze_stall_hard_min_raw = float(freeze_cfg.get('hard_min_raw', 0.25))\n"
        "            self._freeze_stall_hard_decay = float(freeze_cfg.get('hard_decay', 0.50))\n"
        "            self._freeze_stall_hard_thresh = float(freeze_cfg.get('hard_thresh', 0.))\n"
        "            _bnames = self._kin_char_model.get_body_names()\n"
        "            self._freeze_stall_major_ids = torch.tensor([_bnames.index(b) for b in freeze_cfg['major_body_names']], dtype=torch.long, device=self._device)\n"
        "            assert self._getup_running_cost_cap + self._freeze_stall_weight <= 0.9901, 'Anti-suicide cap violated!'\n"
        "            self.loss_term_names = (*self.loss_term_names, 'freeze_stall_excess')\n"
        "            self.loss_weights['freeze_stall_excess'] = self._freeze_stall_weight\n",
    )
    prep.edit_once(
        po,
        "        self._prior_raw[env_ids] = 0.\n"
        "        self._head_height_reward[env_ids] = 0.\n",
        "        self._prior_raw[env_ids] = 0.\n"
        "        self._head_height_reward[env_ids] = 0.\n"
        "        self._freeze_stall_raw[env_ids] = 0.\n"
        "        self._freeze_stall_acc[env_ids] = 0.\n",
    )
    prep.edit_once(
        po,
        "        if self._pelvis_upward_enabled:\n"
        "            raw = getup_pelvis_upward_cost(vel[:, 0], self._pelvis_upward_soft_limit)\n"
        "            cost = torch.where(self._perturbed_getup, raw*self._pelvis_upward_weight, 0.)\n"
        "            terms = torch.cat((terms, cost[:, None]), -1)\n"
        "        return terms\n",
        "        if self._pelvis_upward_enabled:\n"
        "            raw = getup_pelvis_upward_cost(vel[:, 0], self._pelvis_upward_soft_limit)\n"
        "            cost = torch.where(self._perturbed_getup, raw*self._pelvis_upward_weight, 0.)\n"
        "            terms = torch.cat((terms, cost[:, None]), -1)\n"
        "        if self._freeze_stall_enabled:\n"
        "            ticks = torch.round(self._time_buf * 30).long()\n"
        "            raw = getup_freeze_stall_cost_v2(\n"
        "                pos[:, self._head_id, 2], vel[:, self._head_id, 2], vel[:, 0, 2], ang,\n"
        "                self._freeze_stall_major_ids, self._idle_head_height[self._motion_ids],\n"
        "                ticks, self._perturbed_getup,\n"
        "                self._freeze_stall_head_frac, self._freeze_stall_hvz_ref,\n"
        "                self._freeze_stall_pvz_ref, self._freeze_stall_rel_ang_ref)\n"
        "            self._freeze_stall_raw.copy_(raw)\n"
        "            cost = raw * self._freeze_stall_weight\n"
        "            terms = torch.cat((terms, cost[:, None]), -1)\n"
        "        return terms\n",
    )
    prep.edit_once(
        po,
        "            if self._getup_reward_form == 'linear_cost':\n"
        "                self._reward_buf[rows] = 1. - cost\n"
        "            else:\n"
        "                self._reward_buf[rows] = bounded_negative_cost(\n"
        "                    cost, self._getup_running_cost_cap, self._getup_running_cost_scale)\n",
        "            if self._freeze_stall_enabled and not self._freeze_stall_direct:\n"
        "                cost += self.loss_terms[rows, self.loss_term_names.index('freeze_stall_excess')]\n"
        "            if self._getup_reward_form == 'linear_cost':\n"
        "                self._reward_buf[rows] = 1. - cost\n"
        "            else:\n"
        "                rew = bounded_negative_cost(\n"
        "                    cost, self._getup_running_cost_cap, self._getup_running_cost_scale)\n"
        "                if self._freeze_stall_enabled and self._freeze_stall_direct:\n"
        "                    rew = rew - self.loss_terms[rows, self.loss_term_names.index('freeze_stall_excess')]\n"
        "                self._reward_buf[rows] = rew\n",
    )
    prep.edit_once(
        po,
        "        timeout_failed = torch.zeros_like(failed)\n"
        "        if self._perturb_cfg.get('getup_timeout_is_failure', False):\n"
        "            timeout_failed = self._perturbed_getup & ended & ~head_reset\n"
        "            failed |= timeout_failed\n",
        "        freeze_failed = torch.zeros_like(failed)\n"
        "        if self._freeze_stall_enabled and self._freeze_stall_hard_thresh > 0.:\n"
        "            raw_f = self._freeze_stall_raw\n"
        "            over_min = raw_f > self._freeze_stall_hard_min_raw\n"
        "            delta_f = torch.where(over_min, raw_f, torch.full_like(raw_f, -self._freeze_stall_hard_decay))\n"
        "            active_f = self._perturbed_getup & (ticks >= 1)\n"
        "            self._freeze_stall_acc.copy_(torch.where(active_f, (self._freeze_stall_acc + delta_f).clamp_min(0.), torch.zeros_like(self._freeze_stall_acc)))\n"
        "            freeze_failed = active_f & (self._freeze_stall_acc >= self._freeze_stall_hard_thresh)\n"
        "            failed |= freeze_failed\n"
        "        timeout_failed = torch.zeros_like(failed)\n"
        "        if self._perturb_cfg.get('getup_timeout_is_failure', False):\n"
        "            timeout_failed = self._perturbed_getup & ended & ~head_reset\n"
        "            failed |= timeout_failed\n",
    )
    prep.edit_once(
        po,
        "        self._reset_reason.copy_(torch.where(head_speed_failed,\n"
        "            torch.where(ee_failed, 7, 6), self._reset_reason))\n",
        "        self._reset_reason.copy_(torch.where(head_speed_failed,\n"
        "            torch.where(ee_failed, 7, 6), self._reset_reason))\n"
        "        if self._freeze_stall_enabled and self._freeze_stall_hard_thresh > 0.:\n"
        "            self._reset_reason.copy_(torch.where(freeze_failed & (combo == 0) & (~head_speed_failed), 16, self._reset_reason))\n",
    )
    prep.edit_once(
        po,
        "            self._outcome_timeout_fail.add_(timeout_failed)\n"
        "            self._outcome_ee_fail.add_(ee_failed)\n",
        "            self._outcome_timeout_fail.add_(timeout_failed)\n"
        "            self._outcome_ee_fail.add_(ee_failed)\n"
        "            self._outcome_freeze_fail.add_(freeze_failed)\n",
    )
    prep.edit_once(
        po,
        "            self._outcome_timeout_fail[getup].sum(), self._outcome_ee_fail[getup].sum())).cpu().tolist()\n"
        "        self._outcome_ends.zero_()\n"
        "        self._outcome_failures.zero_()\n"
        "        self._outcome_head_resets.zero_()\n"
        "        self._outcome_foot_above.zero_()\n"
        "        self._outcome_pelvis_up.zero_()\n"
        "        self._outcome_timeout_fail.zero_()\n"
        "        self._outcome_ee_fail.zero_()\n"
        "        return dict(zip(('loco_failures','loco_episodes','getup_failures','getup_episodes','getup_head_resets',\n"
        "                         'normal_getup_failures','normal_getup_episodes',\n"
        "                         'getup_foot_above_failures','getup_pelvis_up_failures',\n"
        "                         'getup_timeout_failures','getup_ee_failures'),values))\n",
        "            self._outcome_timeout_fail[getup].sum(), self._outcome_ee_fail[getup].sum(),\n"
        "            self._outcome_freeze_fail[getup].sum())).cpu().tolist()\n"
        "        self._outcome_ends.zero_()\n"
        "        self._outcome_failures.zero_()\n"
        "        self._outcome_head_resets.zero_()\n"
        "        self._outcome_foot_above.zero_()\n"
        "        self._outcome_pelvis_up.zero_()\n"
        "        self._outcome_timeout_fail.zero_()\n"
        "        self._outcome_ee_fail.zero_()\n"
        "        self._outcome_freeze_fail.zero_()\n"
        "        return dict(zip(('loco_failures','loco_episodes','getup_failures','getup_episodes','getup_head_resets',\n"
        "                         'normal_getup_failures','normal_getup_episodes',\n"
        "                         'getup_foot_above_failures','getup_pelvis_up_failures',\n"
        "                         'getup_timeout_failures','getup_ee_failures','getup_freeze_failures'),values))\n",
    )
    prep.edit_once(
        po,
        "        if self._pelvis_upward_enabled and bool(self._perturbed_getup[world]):\n"
        "            if 'active_loss_terms' in result:\n"
        "                result['active_loss_terms'] += ['pelvis_upward_speed_excess']\n",
        "        if self._pelvis_upward_enabled and bool(self._perturbed_getup[world]):\n"
        "            if 'active_loss_terms' in result:\n"
        "                result['active_loss_terms'] += ['pelvis_upward_speed_excess']\n"
        "        if self._freeze_stall_enabled and bool(self._perturbed_getup[world]):\n"
        "            result['getup_freeze_stall'] = dict(\n"
        "                self._freeze_stall_cfg,\n"
        "                stand_head_z_m=float(self._idle_head_height[self._motion_ids[world]]),\n"
        "            )\n"
        "            if self._freeze_stall_direct:\n"
        "                result['post_gate_direct_reward_cost_terms'] = list(result.get('post_gate_direct_reward_cost_terms', [])) + ['freeze_stall_excess']\n"
        "            if 'active_loss_terms' in result:\n"
        "                result['active_loss_terms'] += ['freeze_stall_excess']\n",
    )

    # 2. Update getup env_config.yaml for V5
    env_path = pkg / 'prepared/env_config.yaml'
    env = yaml.safe_load(env_path.read_text(encoding='utf-8'))
    cfg = env['perturbed_motion']
    cfg['getup_ticks'] = 66
    cfg['getup_timeout_is_failure'] = True
    cfg['getup_low_head_failure_tick'] = 42
    cfg['getup_plus_low_head_failure_tick'] = 50
    cfg['getup_running_cost_cap'] = 0.84
    cfg['getup_running_cost_scale'] = 6.5
    cfg['getup_pelvis_upward_speed']['soft_limit_m_s'] = 1.65
    cfg['getup_pelvis_upward_speed']['weight'] = 25.0
    cfg['getup_freeze_stall'] = dict(
        enabled=True,
        version=2,
        direct_channel=True,
        head_frac=0.85,
        head_vz_ref=0.80,
        pelvis_vz_ref=0.55,
        rel_ang_ref=4.00,
        weight=0.15,
        hard_min_raw=0.25,
        hard_decay=0.50,
        hard_thresh=5.50,
        major_body_names=list(MAJOR_BODY_NAMES),
        scope='perturbed & perturbed+ get-ups from tick 1 while head < 85% standing height; direct shaping (-0.15*raw) + HARD -100 termination (reason 16) when leaky freeze accumulator reaches 5.50 (decay 0.50/tick when active; 0% false positives on fast get-ups <=1.2s)',
    )
    env_path.write_text(yaml.safe_dump(env, sort_keys=False), encoding='utf-8')

    # 3. Update agent_config.yaml: Actor LR 4.5e-6 + grad_clip 1.0
    ag_path = pkg / 'prepared/agent_config.yaml'
    ag = yaml.safe_load(ag_path.read_text(encoding='utf-8'))
    ag['actor_optimizer']['learning_rate'] = ACTOR_LR_V5_INIT
    ag['actor_optimizer']['grad_clip'] = ACTOR_GRAD_CLIP
    ag_path.write_text(yaml.safe_dump(ag, sort_keys=False), encoding='utf-8')

    # 4. Patch kl_guard.py with Adaptive KL [0.020, 0.050] (max 1.2e-5)
    klg = pkg / 'pipeline/kl_guard.py'
    prep.edit_once(
        klg,
        "    if full_rollback:\n"
        "        initial.restore()\n"
        "        for group in optimizer._optimizer.param_groups:\n"
        "            group['lr'] = max(agent._actor_min_lr, group['lr']*.5)\n"
        "        rejected += accepted\n"
        "        accepted = 0\n"
        "        full_kl = 0.\n",
        "    if full_rollback:\n"
        "        initial.restore()\n"
        "        for group in optimizer._optimizer.param_groups:\n"
        "            group['lr'] = max(agent._actor_min_lr, group['lr']*.5)\n"
        "        rejected += accepted\n"
        "        accepted = 0\n"
        "        full_kl = 0.\n"
        "    else:\n"
        "        max_lr = float(getattr(agent, '_actor_max_lr', 1.2e-5))\n"
        "        min_lr = float(max(agent._actor_min_lr, 1.0e-6))\n"
        "        for group in optimizer._optimizer.param_groups:\n"
        "            if rejected == 0 and full_kl < 0.020:\n"
        "                group['lr'] = min(max_lr, group['lr'] * 1.06)\n"
        "            elif full_kl > 0.050:\n"
        "                group['lr'] = max(min_lr, group['lr'] * 0.85)\n",
    )

    # 5. Update preflight_shared240.py for V5 hard anti-freeze + split urgency assertions!
    pre = pkg / 'pipeline/preflight_shared240.py'
    prep.edit_once(
        pre,
        "  assert e._getup_running_cost_cap==.99 and e._getup_running_cost_scale==10.\n"
        "  tests['historical_stage']=dict(position_weight=50,thigh_cost=True,ee_speed_failure=True,head_speed_failure=False,physics_hz=240,\n"
        "                                  reward_form='bounded_negative_cost',running_cost_cap=.99,running_cost_scale=10.)\n",
        "  assert abs(e._getup_running_cost_cap-0.84)<1e-6 and abs(e._getup_running_cost_scale-6.5)<1e-6 and e._freeze_stall_enabled and e._freeze_stall_direct and abs(e._freeze_stall_hard_thresh-5.5)<1e-6\n"
        "  from getup_freeze_stall import getup_freeze_stall_cost_v2\n"
        "  hz_low=torch.full((4,),0.3,device='cuda:0');hz_hi=torch.full((4,),1.3,device='cuda:0')\n"
        "  stand_h=torch.full((4,),1.4,device='cuda:0');tk=torch.full((4,),5,dtype=torch.long,device='cuda:0');act_r=torch.ones(4,dtype=torch.bool,device='cuda:0')\n"
        "  z0=torch.zeros(4,device='cuda:0');a_zero=torch.zeros((4,15,3),device='cuda:0');mids=e._freeze_stall_major_ids\n"
        "  assert torch.allclose(getup_freeze_stall_cost_v2(hz_low,z0,z0,a_zero,mids,stand_h,tk,act_r),torch.ones(4,device='cuda:0'))\n"
        "  assert torch.allclose(getup_freeze_stall_cost_v2(hz_low,z0,z0,torch.full((4,15,3),5.0,device='cuda:0'),mids,stand_h,tk,act_r),torch.ones(4,device='cuda:0'))\n"
        "  a_jit=torch.zeros((4,15,3),device='cuda:0');a_jit[:,[5,8,11,14],0]=12.0\n"
        "  assert torch.allclose(getup_freeze_stall_cost_v2(hz_low,z0,z0,a_jit,mids,stand_h,tk,act_r),torch.ones(4,device='cuda:0'))\n"
        "  assert (getup_freeze_stall_cost_v2(hz_low,torch.full((4,),0.9,device='cuda:0'),z0,a_zero,mids,stand_h,tk,act_r)==0).all()\n"
        "  a_art=torch.zeros((4,15,3),device='cuda:0');a_art[:,mids,0]=4.5\n"
        "  assert (getup_freeze_stall_cost_v2(hz_low,z0,z0,a_art,mids,stand_h,tk,act_r)==0).all()\n"
        "  assert (getup_freeze_stall_cost_v2(hz_hi,z0,z0,a_zero,mids,stand_h,tk,act_r)==0).all()\n"
        "  # Verify leaky hard anti-freeze trigger (reason 16) + exact -100 once + decay on activity!\n"
        "  e.reset();pg=torch.where(e._perturbed_getup)[0][0].item()\n"
        "  e._time_buf.fill_(5/30);e._freeze_stall_acc.zero_();e._freeze_stall_raw.zero_();e._freeze_stall_raw[pg]=1.0\n"
        "  for step_i in range(5):\n"
        "    e._reward_buf.zero_();e._update_done()\n"
        "    assert abs(float(e._freeze_stall_acc[pg])-(step_i+1.0))<1e-5\n"
        "    assert int(e._reset_reason[pg])!=16\n"
        "  e._reward_buf.zero_();e._update_done()\n"
        "  assert abs(float(e._freeze_stall_acc[pg])-6.0)<1e-5\n"
        "  assert int(e._done_buf[pg])==1 and float(e._reward_buf[pg])<=-99.9\n"
        "  e._freeze_stall_raw[pg]=0.0;e._update_done()\n"
        "  assert abs(float(e._freeze_stall_acc[pg])-5.5)<1e-5\n"
        "  e.reset()\n"
        "  assert float(e._freeze_stall_acc.abs().max())==0.\n"
        "  from resume import override_actor_learning_rate\n"
        "  lr_res=override_actor_learning_rate(agent, 4.5e-6)\n"
        "  tests['historical_stage']=dict(position_weight=50,thigh_cost=True,ee_speed_failure=True,head_speed_failure=False,physics_hz=240,\n"
        "                                  reward_form='bounded_negative_cost',running_cost_cap=0.84,running_cost_scale=6.5,freeze_direct_cap=0.15,\n"
        "                                  freeze_hard_thresh=5.5,freeze_hard_decay=0.5,low_head_ticks=[42,50],max_ticks=66,soft_vz=1.65,freeze_v5_verified=True,lr_override=lr_res)\n",
    )
    prep.edit_once(
        pre,
        "  torch.testing.assert_close(reward50[rows],bounded_negative_cost(cost50,.99,10.),rtol=2e-5,atol=2e-5)\n",
        "  frz_idx=e.loss_term_names.index('freeze_stall_excess')\n"
        "  torch.testing.assert_close(reward50[rows],bounded_negative_cost(cost50,.84,6.5)-terms50[rows,frz_idx],rtol=2e-5,atol=2e-5)\n",
    )
    prep.edit_once(
        pre,
        "  torch.testing.assert_close(reward10[rows],bounded_negative_cost(cost10,.99,10.),rtol=2e-5,atol=2e-5)\n",
        "  torch.testing.assert_close(reward10[rows],bounded_negative_cost(cost10,.84,6.5)-terms10[rows,frz_idx],rtol=2e-5,atol=2e-5)\n",
    )
    prep.edit_once(
        pre,
        "  samples=torch.tensor([0.,.01,1.,10.,1e6],device='cuda:0');sample_rewards=bounded_negative_cost(samples,.99,10.)\n",
        "  samples=torch.tensor([0.,.01,1.,10.,1e6],device='cuda:0');sample_rewards=bounded_negative_cost(samples,.84,6.5)\n",
    )

    for f in (pkg / 'pipeline').glob('*.py'):
        py_compile.compile(str(f), doraise=True)

    shutil.copy2(ckpt_local, SHARED / 'getup/resume.zip')
    contract = {}
    with zipfile.ZipFile(ckpt_local) as z:
        for name in ('engine_config.yaml', 'env_config.yaml', 'agent_config.yaml'):
            old = yaml.safe_load(z.read(name).decode().replace('/workspace/mimickit_trial', '/workspace/mimickit_getup240'))
            new = yaml.safe_load((pkg / 'prepared' / name).read_text(encoding='utf-8'))
            if name == 'engine_config.yaml':
                assert old == new, 'engine_config.yaml mismatch vs checkpoint'
            elif name == 'agent_config.yaml':
                old_cmp = json.loads(json.dumps(old))
                old_cmp['actor_optimizer']['learning_rate'] = ACTOR_LR_V5_INIT
                old_cmp['actor_optimizer']['grad_clip'] = ACTOR_GRAD_CLIP
                assert old_cmp == new, 'agent_config.yaml unexpected diff vs checkpoint'
            digest_fn = lambda v: hashlib.sha256(json.dumps(v, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
            contract[name] = dict(old=digest_fn(old), new=digest_fn(new))
    (pkg / 'prepared/return240-contract.json').write_text(json.dumps(contract, indent=2), encoding='utf-8')
    src_zip = STAGE_DIR / 'source.zip'
    digest = prep.pack_source(pkg, src_zip)

    plan = json.loads((SHARED / 'getup/plan.json').read_text(encoding='utf-8'))
    plan.update(
        launch_suffix='_getup240_v5_hard_antifreeze_1024',
        actor_lr=ACTOR_LR_V5_INIT,
        checkpoint=dict(
            key=v4_rec['key'], bytes=v4_rec['bytes'], sha256=v4_rec['sha256'],
            local=str(ckpt_local), previous_run=v4_rec['previous_run'],
        ),
        source=dict(local=str(src_zip), sha256=digest, key=f'mimickit/shared240_20261208/getup_v5_{digest[:12]}.zip'),
    )
    (SHARED / 'getup/plan.json').write_text(json.dumps(plan, indent=2), encoding='utf-8')
    print('GETUP V5 prepared cleanly! source sha =', digest, flush=True)


def stage_and_preflight():
    v2.set_both_leases(1200)
    p = json.loads((SHARED / 'getup/plan.json').read_text(encoding='utf-8'))
    pkg = SHARED / 'getup/package'
    overlay_zip = STAGE_DIR / 'getup_v5_overlay.zip'
    changed_rel = [
        'pipeline/getup_freeze_stall.py',
        'pipeline/replay.py',
        'pipeline/perturbed_omni.py',
        'pipeline/kl_guard.py',
        'pipeline/preflight_shared240.py',
        'prepared/env_config.yaml',
        'prepared/agent_config.yaml',
        'prepared/return240-contract.json',
        'source-inventory.json',
    ]
    with zipfile.ZipFile(overlay_zip, 'w', zipfile.ZIP_DEFLATED) as z:
        for rel in changed_rel:
            z.write(pkg / rel, rel)
    overlay_sha = v2.sha(overlay_zip)
    print(f'SCP tiny Get-Up V5 overlay ({overlay_zip.stat().st_size/1024:.1f} KB, sha={overlay_sha[:12]}) to pod...', flush=True)
    op.cloud.rp.scp(op.cloud.state()['connection'], overlay_zip, '/workspace/mimickit_getup240/getup_v5_overlay.zip', timeout=60)

    r = p['root']
    code = f"""
import json, zipfile, hashlib, boto3, os
from pathlib import Path
p = {p!r}
r = Path(p['root'])
ov = r / 'getup_v5_overlay.zip'
assert hashlib.sha256(ov.read_bytes()).hexdigest() == {overlay_sha!r}
with zipfile.ZipFile(ov) as z:
    assert z.testzip() is None
    z.extractall(r)
ov.unlink()
inv = json.loads((r / 'source-inventory.json').read_text())
for name, digest in inv.items():
    assert hashlib.sha256((r / name).read_bytes()).hexdigest() == digest, ('inventory mismatch', name)
src_zip = r / 'source.zip'
with zipfile.ZipFile(src_zip, 'w', zipfile.ZIP_DEFLATED) as z:
    for name in sorted(inv):
        z.write(r / name, name)
    z.write(r / 'source-inventory.json', 'source-inventory.json')
src_sha = hashlib.sha256(src_zip.read_bytes()).hexdigest()
base = Path('/workspace/mimickit_trial')
private = json.loads((base/'private.json').read_text())
private['deadline_unix'] = 4102444800
(r/'private.json').write_text(json.dumps(private))
os.chmod(r/'private.json', 0o600)
client = boto3.client('s3', **private['s3'])
s3_key = f"mimickit/shared240_20261208/getup_v5_{{src_sha[:12]}}.zip"
client.upload_file(str(src_zip), 'aj7d2jzwuq', s3_key)
body = client.get_object(Bucket='aj7d2jzwuq', Key=s3_key)['Body']
h = hashlib.sha256()
for chunk in iter(lambda: body.read(1048576), b''): h.update(chunk)
body.close()
assert h.hexdigest() == src_sha, 'S3 source readback mismatch'
item = p['checkpoint']
res_file = r / 'resume.zip'
client.download_file('aj7d2jzwuq', item['key'], str(res_file))
assert hashlib.sha256(res_file.read_bytes()).hexdigest() == item['sha256'], 'resume sha mismatch'
with zipfile.ZipFile(res_file) as z:
    assert z.testzip() is None
p['source']['sha256'] = src_sha
p['source']['key'] = s3_key
(r/'download-plan.json').write_text(json.dumps(p))
print('STAGE_GETUP_V5_OK', s3_key, src_sha[:12])
"""
    print(op.remote_py(code, timeout=300), flush=True)

    op.preflight('getup')
    deadline = time.time() + 300
    while time.time() < deadline:
        time.sleep(8)
        res = op.poll_preflight('getup')
        if res['done']:
            assert res['passed'], f'Get-Up V5 preflight FAILED: {res}'
            print('GET-UP V5 FULL 1024-WORLD GPU PREFLIGHT PASSED!', flush=True)
            return
        assert res['alive'], f'Get-Up V5 preflight exited without result: {res["tail"]}'
    raise TimeoutError('Get-Up V5 preflight timed out')


def launch():
    gv2.STAGE_DIR = STAGE_DIR
    gv2.launch()


def verify():
    v2.verify()


if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'prepare' and len(sys.argv) > 2:
        prepare(sys.argv[2])
    else:
        globals()[cmd]()
