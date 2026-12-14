"""Proactive Loco V7 upgrade — ELIMINATE UNFAIR dt_kick=4 r14 REBOUND KILLS + TIGHTER STOMP POLISH.

Motivated by 4h20m Loco V6 audit (345955 -> ~349800, idle stomp failures -69% to ~800,
Test_Return -40.42 -> -4.61):
  - Empirical audit of the last 10 replays exposed why loco_vel_cap_failures plateaued at ~1,045
    and killed 40% of clean `idle perturbed-` rows (including 349355 r00 with 1.3 cm maxLift and
    0.0008 stompMean!): 9 of 19 r14 kills (47%) happened at EXACTLY k=64/84/124/184 (dt_kick=4),
    where ArticulatedKicks' 5-body external impulse spins tiny-inertia ankles/feet at 51-123 rad/s
    and ankle contact rebound still ticks 16.4-30 rad/s at dt=4 while all major bodies are calm!
  - Meanwhile 8/8 recent r15 (idle stomp) kills were 100% legitimate stomps (lift 12-16cm or
    downward slam 1.22-2.04 m/s), zero ballistic false positives!

Loco V7 surgical refinements (resuming warm from Loco V6 final ~349,800+ checkpoint):
  1. Raise `loco_hard_velocity_termination.kick_exempt_ticks`: 4 -> 6 (0.20s post-kick rebound
     settling for external 5-body impulses; soft excess_speed_direct still active from kick+1!).
  2. Raise idle foot angular cap ONLY (`right_foot`, `left_foot`): 16.0 -> 24.0 rad/s (matching
     non-idle foot cap 25-32 rad/s), keeping ALL 11 major body angular caps strictly at 16.0 rad/s,
     ALL 5 EE linear speed caps strictly at [4.0, 4.0, 4.0, 4.0, 2.5] m/s, and ALL r15 hard
     idle-stomp lift/slam/horiz caps strictly enforced!
  3. Sharpen `loco_hard_idle_stomp_termination` (reason 15, kick_exempt=4 unchanged):
       - Recovery (0.13s..1.0s): lift 9.0 -> 7.5 cm, downward slam 1.20 -> 1.00 m/s
       - Settled (>=1.0s / normal): lift 3.5 -> 3.0 cm, downward 0.55 -> 0.45 m/s, horiz 0.55 -> 0.45 m/s
  4. Retains ALL V6 wins (sqrt zero-sat direct costs, downward-slam v3, 0.5x calm perturbed-idle
     noise sigma=0.0375, Adaptive KL [0.022, 0.055], init LR 7.5e-6, grad_clip=1.0).

Leaves Get-Up V5 100% UNINTERRUPTED on shared RTX 3090 pod rgzufna70912kj.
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
STAGE_DIR = SHARED / 'loco/stage-v7-20261208'

sys.path.insert(0, str(LABS))
import operate_shared240_20261207 as op
import prepare_shared240_20261207 as prep
import upgrade_loco_v2_20261207 as v2

ACTOR_LR_V7_INIT = 7.5e-6
ACTOR_GRAD_CLIP = 1.0
SPEED_HALF = 1.2
STOMP_HALF = 3.0
PERTURBED_IDLE_NOISE_MULT = 0.5


def stop_v6():
    v2.set_both_leases(1200)
    STAGE_DIR.mkdir(parents=True, exist_ok=True)
    active_loco = json.loads((SHARED / 'loco/active_run.json').read_text(encoding='utf-8'))
    active_getup = json.loads((SHARED / 'getup/active_run.json').read_text(encoding='utf-8'))
    run_name = active_loco['run']
    pid = active_loco['pid']
    getup_pid = active_getup['pid']
    print(f'Stopping loco V6 ({run_name}, pid={pid}) cleanly while keeping getup V5 pid={getup_pid} live...', flush=True)
    out = op.remote_py(f"""
import json, time
from pathlib import Path
r = Path('/workspace/mimickit_loco240/runs/{run_name}')
assert Path('/proc/{getup_pid}').exists(), 'getup must be alive'
if Path('/proc/{pid}').exists():
    (r / 'stop.request').write_text('Upgrading to Loco V7: kick_exempt=6 + idle foot ang 24 + tightened 7.5cm/1.0m/s stomp polish')
    deadline = time.time() + 180
    while time.time() < deadline and Path('/proc/{pid}').exists():
        time.sleep(2)
assert not Path('/proc/{pid}').exists(), 'loco V6 did not exit within 180s'
assert Path('/proc/{getup_pid}').exists(), 'getup stopped unexpectedly!'
b = json.loads((r / 'backup_status.json').read_text())
fin = json.loads((r / 'finished.json').read_text()) if (r / 'finished.json').exists() else None
print(json.dumps(dict(backup=b, finished=fin, getup_alive=True)))
""", timeout=240, use_venv=False)
    info = json.loads(out)
    b = info['backup']
    print('Loco V6 stopped cleanly! Final S3 backup:', b['key'], 'sha=', b['sha256'][:12], flush=True)

    ckpt_local = STAGE_DIR / Path(b['key']).name
    c = op.cloud.s3()
    c.download_file(op.cloud.rp.VOLUME_ID, b['key'], str(ckpt_local))
    assert v2.sha(ckpt_local) == b['sha256']
    with zipfile.ZipFile(ckpt_local) as z:
        assert z.testzip() is None

    rec = dict(previous_run=run_name, key=b['key'], bytes=ckpt_local.stat().st_size,
               sha256=b['sha256'], local=str(ckpt_local), finished=info['finished'])
    (STAGE_DIR / 'v6_final_checkpoint.json').write_text(json.dumps(rec, indent=2), encoding='utf-8')
    print('Verified V6 final checkpoint locally:', ckpt_local, flush=True)


def prepare(ckpt_override=None):
    STAGE_DIR.mkdir(parents=True, exist_ok=True)
    if ckpt_override is not None:
        v6_rec = json.loads(Path(ckpt_override).read_text(encoding='utf-8'))
    else:
        v6_rec = json.loads((STAGE_DIR / 'v6_final_checkpoint.json').read_text(encoding='utf-8'))
    ckpt_local = Path(v6_rec['local'])
    assert ckpt_local.exists() and v2.sha(ckpt_local) == v6_rec['sha256']

    prep.restore_from_backup('loco')
    pkg = SHARED / 'loco/package'
    shutil.copy2(LABS / 'loco_speed_stomp.py', pkg / 'pipeline/loco_speed_stomp.py')
    shutil.copy2(LABS / 'replay.py', pkg / 'pipeline/replay.py')

    # Floor head soft EE cap at 1.20 m/s in prepared/loco_speed_caps.json
    caps_data = json.loads((v2.SCRATCH / 'loco_speed_caps.json').read_text(encoding='utf-8'))
    head_ee_idx = caps_data['ee_bodies'].index('head')
    for m_name, entry in caps_data['motions'].items():
        entry['ee_cap_m_s'][head_ee_idx] = max(float(entry['ee_cap_m_s'][head_ee_idx]), 1.20)
    caps_dst = pkg / 'prepared/loco_speed_caps.json'
    caps_dst.write_text(json.dumps(caps_data, indent=2), encoding='utf-8')
    caps_sha = v2.sha(caps_dst)

    # 1. Patch perturbed_omni.py (V7 = V6 + idle_foot_ang_cap_rad_s support)
    po = pkg / 'pipeline/perturbed_omni.py'
    prep.edit_once(
        po,
        "from walking_airborne import foot_box_bottoms, airborne_cost\n",
        "from walking_airborne import foot_box_bottoms, airborne_cost\n"
        "from loco_speed_stomp import (excess_speed_raw, idle_stomp_settle_alpha, idle_stomp_raw_v3,\n"
        "                              loco_hard_velocity_failure, loco_hard_idle_stomp_failure,\n"
        "                              bounded_direct_pair_sqrt)\n",
    )
    prep.edit_once(
        po,
        "        self._outcome_ends = torch.zeros(n, device=self._device, dtype=torch.long)\n"
        "        self._outcome_failures = torch.zeros_like(self._outcome_ends)\n"
        "        self._outcome_head_resets = torch.zeros_like(self._outcome_ends)\n",
        "        self._outcome_ends = torch.zeros(n, device=self._device, dtype=torch.long)\n"
        "        self._outcome_failures = torch.zeros_like(self._outcome_ends)\n"
        "        self._outcome_head_resets = torch.zeros_like(self._outcome_ends)\n"
        "        self._outcome_vel_cap_fail = torch.zeros_like(self._outcome_ends)\n"
        "        self._outcome_idle_stomp_fail = torch.zeros_like(self._outcome_ends)\n",
    )
    prep.edit_once(
        po,
        "        self._idle_wobble = IdleWobble(n, len(names), self._device)\n"
        "        self._idle_wobble_weight = float(cfg['idle_wobble']['weight'])\n"
        "        self.loss_term_names = (*self.loss_term_names, 'idle_wobble')\n"
        "        self.loss_weights['idle_wobble'] = self._idle_wobble_weight\n",
        "        self._idle_wobble = IdleWobble(n, len(names), self._device)\n"
        "        self._idle_wobble_weight = float(cfg['idle_wobble']['weight'])\n"
        "        self.loss_term_names = (*self.loss_term_names, 'idle_wobble')\n"
        "        self.loss_weights['idle_wobble'] = self._idle_wobble_weight\n"
        "        direct_cfg = cfg.get('direct_speed_stomp')\n"
        "        self._direct_speed_stomp_enabled = direct_cfg is not None\n"
        "        hard_vel_cfg = cfg.get('loco_hard_velocity_termination')\n"
        "        self._hard_vel_enabled = bool(hard_vel_cfg and hard_vel_cfg.get('enabled', False))\n"
        "        hard_stomp_cfg = cfg.get('loco_hard_idle_stomp_termination')\n"
        "        self._hard_stomp_enabled = bool(hard_stomp_cfg and hard_stomp_cfg.get('enabled', False))\n"
        "        if self._hard_stomp_enabled:\n"
        "            self._hard_stomp_grace = int(hard_stomp_cfg['spawn_grace_ticks'])\n"
        "            self._hard_stomp_kick_exempt = int(hard_stomp_cfg['kick_exempt_ticks'])\n"
        "            self._hard_stomp_rec_lift = float(hard_stomp_cfg['rec_lift_m'])\n"
        "            self._hard_stomp_rec_down = float(hard_stomp_cfg['rec_down_m_s'])\n"
        "            self._hard_stomp_set_lift = float(hard_stomp_cfg['set_lift_m'])\n"
        "            self._hard_stomp_set_down = float(hard_stomp_cfg['set_down_m_s'])\n"
        "            self._hard_stomp_set_h = float(hard_stomp_cfg['set_h_m_s'])\n"
        "            self._hard_stomp_penalty = float(hard_stomp_cfg['failure_penalty'])\n"
        "            self._hard_stomp_cfg = dict(hard_stomp_cfg)\n"
        "        if self._direct_speed_stomp_enabled:\n"
        "            caps_path = Path(direct_cfg['caps_file'])\n"
        "            if hashlib.sha256(caps_path.read_bytes()).hexdigest() != direct_cfg['caps_sha256']:\n"
        "                raise ValueError('Loco speed caps checksum mismatch')\n"
        "            caps_data = json.loads(caps_path.read_text())\n"
        "            if caps_data['bodies'] != names:\n"
        "                raise ValueError('Loco speed caps body order mismatch')\n"
        "            self._speed_ee_bodies = list(caps_data['ee_bodies'])\n"
        "            self._speed_ee_ids = torch.tensor([names.index(b) for b in self._speed_ee_bodies], dtype=torch.long, device=self._device)\n"
        "            m_entries = caps_data['motions']\n"
        "            m_stems = [Path(self._motion_lib.get_motion_file(i)).stem for i in range(self._motion_lib.get_num_motions())]\n"
        "            self._speed_ee_caps = torch.tensor([m_entries[s]['ee_cap_m_s'] for s in m_stems], dtype=torch.float32, device=self._device)\n"
        "            self._speed_ang_caps = torch.tensor([m_entries[s]['ang_cap_rad_s'] for s in m_stems], dtype=torch.float32, device=self._device)\n"
        "            self._speed_pelvis_caps = torch.tensor([m_entries[s]['pelvis_cap_m_s'] for s in m_stems], dtype=torch.float32, device=self._device)\n"
        "            self._direct_cap = float(direct_cfg['cap'])\n"
        "            self._direct_speed_half = float(direct_cfg['speed_half'])\n"
        "            self._direct_stomp_half = float(direct_cfg['stomp_half'])\n"
        "            self._direct_speed_mult = float(direct_cfg.get('speed_multiplier', 1.0))\n"
        "            self._direct_stomp_mult = float(direct_cfg.get('stomp_multiplier', 1.0))\n"
        "            if not (0 < self._direct_cap < 1 and self._direct_speed_half > 0 and self._direct_stomp_half > 0):\n"
        "                raise ValueError('Direct cost cap must be in (0, 1) and half-scales > 0')\n"
        "            self.loss_term_names = (*self.loss_term_names, 'excess_speed_direct', 'idle_stomp_direct')\n"
        "            self.loss_weights['excess_speed_direct'] = 1.0\n"
        "            self.loss_weights['idle_stomp_direct'] = 1.0\n"
        "            if self._hard_vel_enabled:\n"
        "                ang_m = float(hard_vel_cfg['non_idle_ang_mult'])\n"
        "                ang_f = float(hard_vel_cfg['non_idle_ang_floor_rad_s'])\n"
        "                ee_m = float(hard_vel_cfg['non_idle_ee_mult'])\n"
        "                ee_f = float(hard_vel_cfg['non_idle_ee_floor_m_s'])\n"
        "                idle_a = float(hard_vel_cfg['idle_ang_cap_rad_s'])\n"
        "                idle_fa = float(hard_vel_cfg.get('idle_foot_ang_cap_rad_s', idle_a))\n"
        "                idle_e = [float(x) for x in hard_vel_cfg['idle_ee_caps_m_s']]\n"
        "                excl_ang = set(hard_vel_cfg.get('exclude_wrist_ang_bodies', []))\n"
        "                foot_b = {'right_foot', 'left_foot'}\n"
        "                hard_ee_list, hard_ang_list = [], []\n"
        "                for s in m_stems:\n"
        "                    me = m_entries[s]\n"
        "                    if me['is_idle']:\n"
        "                        hard_ee_list.append(idle_e)\n"
        "                        row_ang = [1e9 if bn in excl_ang else (idle_fa if bn in foot_b else idle_a) for bn in names]\n"
        "                        hard_ang_list.append(row_ang)\n"
        "                    else:\n"
        "                        hard_ee_list.append([max(v * ee_m, ee_f) for v in me['ee_max_m_s']])\n"
        "                        row_ang = [1e9 if bn in excl_ang else max(v * ang_m, ang_f) for bn, v in zip(names, me['ang_max_rad_s'])]\n"
        "                        hard_ang_list.append(row_ang)\n"
        "                self._hard_ee_caps = torch.tensor(hard_ee_list, dtype=torch.float32, device=self._device)\n"
        "                self._hard_ang_caps = torch.tensor(hard_ang_list, dtype=torch.float32, device=self._device)\n"
        "                self._hard_vel_grace = int(hard_vel_cfg['spawn_grace_ticks'])\n"
        "                self._hard_vel_kick_exempt = int(hard_vel_cfg.get('kick_exempt_ticks', 6))\n"
        "                self._hard_vel_penalty = float(hard_vel_cfg['failure_penalty'])\n"
        "                self._hard_vel_cfg = dict(hard_vel_cfg)\n",
    )
    prep.edit_once(
        po,
        "        self._idle_extra_keep = torch.tensor([name == 'com2_velocity' or (self._idle_excessive_stepping and name in ('excessive_stepping', 'leg_reversal')) for name in self.loss_term_names[4:]], device=self._device)\n",
        "        self._idle_extra_keep = torch.tensor([name == 'com2_velocity' or (self._idle_excessive_stepping and name in ('excessive_stepping', 'leg_reversal')) or (self._direct_speed_stomp_enabled and name in ('excess_speed_direct', 'idle_stomp_direct')) for name in self.loss_term_names[4:]], device=self._device)\n",
    )
    prep.edit_once(
        po,
        "        terms = torch.cat((terms, foot_terms, leg_cost[:, None], wobble[:, None]), -1)\n"
        "        if self._idle_mse_com2_only:\n"
        "            # Four original MSEs plus explicitly enabled extras; all other idle terms zero.\n"
        "            terms[:, 4:] = torch.where(self._idle_mse_rows[:, None] & ~self._idle_extra_keep[None], 0., terms[:, 4:])\n"
        "        return terms\n",
        "        if self._direct_speed_stomp_enabled:\n"
        "            ticks = torch.round(self._time_buf * 30).long()\n"
        "            m = self._motion_ids\n"
        "            raw_spd = excess_speed_raw(vel, ang, self._speed_ee_ids, self._speed_ee_caps[m], self._speed_ang_caps[m], self._speed_pelvis_caps[m])\n"
        "            if hasattr(self, '_final'):\n"
        "                plus_air = self._final.plus & (self._final.first_foot < 0)\n"
        "                spd_active = (ticks >= 1) & (ticks != self._final.last_kick) & (~(plus_air & (ticks <= 12)))\n"
        "                settle_a = idle_stomp_settle_alpha(ticks, idle, self._final.minus, self._final.pushed, self._final.plus, self._final.last_kick, self._final.first_foot)\n"
        "                stomp_active = idle & (ticks >= 1) & (~plus_air)\n"
        "            else:\n"
        "                spd_active = ticks >= 1\n"
        "                settle_a = torch.where(idle & (ticks >= 1), torch.ones_like(self._time_buf), torch.zeros_like(self._time_buf))\n"
        "                stomp_active = idle & (ticks >= 1)\n"
        "            raw_spd = torch.where(spd_active, raw_spd * self._direct_speed_mult, torch.zeros_like(raw_spd))\n"
        "            raw_stomp = idle_stomp_raw_v3(bottoms, vel[:, ids], ang[:, ids], settle_a, stomp_active) * self._direct_stomp_mult\n"
        "            c_spd, c_stomp = bounded_direct_pair_sqrt(raw_spd, raw_stomp, self._direct_cap, self._direct_speed_half, self._direct_stomp_half)\n"
        "            terms = torch.cat((terms, foot_terms, leg_cost[:, None], wobble[:, None], c_spd[:, None], c_stomp[:, None]), -1)\n"
        "        else:\n"
        "            terms = torch.cat((terms, foot_terms, leg_cost[:, None], wobble[:, None]), -1)\n"
        "        if self._idle_mse_com2_only:\n"
        "            # Four original MSEs plus explicitly enabled extras; all other idle terms zero.\n"
        "            terms[:, 4:] = torch.where(self._idle_mse_rows[:, None] & ~self._idle_extra_keep[None], 0., terms[:, 4:])\n"
        "        return terms\n",
    )
    prep.edit_once(
        po,
        "    def _update_reward(self):\n"
        "        super()._update_reward()\n"
        "        if self._perturb_ready:\n"
        "            motion = self._motion_ids\n"
        "            velocity = com2_velocity(self._engine.get_body_vel(self._get_char_id())[:, self._com2_ids], self._com2_masses)\n"
        "            factor, distance, angle = com2_reward_gate(velocity, self._com2_targets[motion],\n"
        "                self._com2_loss_basis[motion], self._com2_loss_leeway[motion], self._gaits[motion] == -1,\n"
        "                self._perturb_cfg['com2_reward_require_both'])\n"
        "            if self._idle_mse_com2_only:\n"
        "                factor = torch.where(self._idle_mse_rows, 1., factor)\n"
        "            self._com2_reward_values.copy_(torch.stack((factor, distance, angle), -1))\n"
        "            # Failure penalties are applied later in _update_done and must NOT be attenuated.\n"
        "            self._reward_buf.mul_(factor)\n",
        "    def _update_reward(self):\n"
        "        super()._update_reward()\n"
        "        if self._perturb_ready:\n"
        "            if self._direct_speed_stomp_enabled:\n"
        "                tracking_total = self.loss_terms[:, :-2].sum(-1)\n"
        "                self._reward_buf.copy_(torch.reciprocal(1. + tracking_total) if self._reward_form == 'reciprocal_sum' else torch.exp(-tracking_total))\n"
        "            motion = self._motion_ids\n"
        "            velocity = com2_velocity(self._engine.get_body_vel(self._get_char_id())[:, self._com2_ids], self._com2_masses)\n"
        "            factor, distance, angle = com2_reward_gate(velocity, self._com2_targets[motion],\n"
        "                self._com2_loss_basis[motion], self._com2_loss_leeway[motion], self._gaits[motion] == -1,\n"
        "                self._perturb_cfg['com2_reward_require_both'])\n"
        "            if self._idle_mse_com2_only:\n"
        "                factor = torch.where(self._idle_mse_rows, 1., factor)\n"
        "            self._com2_reward_values.copy_(torch.stack((factor, distance, angle), -1))\n"
        "            self._reward_buf.mul_(factor)\n"
        "            if self._direct_speed_stomp_enabled:\n"
        "                self._reward_buf.sub_(self.loss_terms[:, -2] + self.loss_terms[:, -1])\n",
    )
    prep.edit_once(
        po,
        "        flags = torch.where(failed, DoneFlags.FAIL.value, flags)\n"
        "        self._done_buf.copy_(torch.where(self._perturbed_rows, flags, self._done_buf).to(self._done_buf.dtype))\n"
        "        self._reset_reason.copy_(torch.where(self._perturbed_rows,\n"
        "            torch.where(failed, 1, torch.where(head_reset, 2, torch.where(ended, 3, 0))), 0))\n",
        "        vel_cap_failed = torch.zeros_like(failed)\n"
        "        stomp_cap_failed = torch.zeros_like(failed)\n"
        "        if self._hard_vel_enabled or self._hard_stomp_enabled:\n"
        "            char = self._get_char_id()\n"
        "            pos_c = self._engine.get_body_pos(char)\n"
        "            rot_c = self._engine.get_body_rot(char)\n"
        "            ang_c = self._engine.get_body_ang_vel(char)\n"
        "            vel_c = self._engine.get_body_vel(char) - torch.cross(ang_c, q.quat_rotate(rot_c, self._body_com), dim=-1)\n"
        "            m = self._motion_ids\n"
        "            if hasattr(self, '_final'):\n"
        "                minus_m, pushed_m, plus_m, lkick, ffoot = self._final.minus, self._final.pushed, self._final.plus, self._final.last_kick, self._final.first_foot\n"
        "            else:\n"
        "                minus_m = torch.zeros_like(failed)\n"
        "                pushed_m = self._perturbed_rows\n"
        "                plus_m = torch.zeros_like(failed)\n"
        "                lkick = torch.full_like(m, -1)\n"
        "                ffoot = torch.full_like(m, -1)\n"
        "            if self._hard_vel_enabled:\n"
        "                vel_cap_failed = loco_hard_velocity_failure(\n"
        "                    vel_c, ang_c, self._speed_ee_ids, self._hard_ee_caps[m], self._hard_ang_caps[m],\n"
        "                    ticks.long(), pushed_m, plus_m, lkick, ffoot, self._hard_vel_grace, self._hard_vel_kick_exempt)\n"
        "                failed |= vel_cap_failed\n"
        "            if self._hard_stomp_enabled:\n"
        "                f_ids = self._walking_foot_ids\n"
        "                f_bots = foot_box_bottoms(pos_c[:, f_ids], rot_c[:, f_ids], self._walking_foot_centers, self._walking_foot_half_axes)\n"
        "                idle_m = self._gaits[m] == -1\n"
        "                stomp_cap_failed = loco_hard_idle_stomp_failure(\n"
        "                    f_bots, vel_c[:, f_ids], idle_m, minus_m, pushed_m, plus_m, ticks.long(), lkick, ffoot,\n"
        "                    self._hard_stomp_grace, self._hard_stomp_kick_exempt,\n"
        "                    self._hard_stomp_rec_lift, self._hard_stomp_rec_down,\n"
        "                    self._hard_stomp_set_lift, self._hard_stomp_set_down, self._hard_stomp_set_h)\n"
        "                failed |= stomp_cap_failed\n"
        "        flags = torch.where(failed, DoneFlags.FAIL.value, flags)\n"
        "        self._done_buf.copy_(torch.where(self._perturbed_rows, flags, self._done_buf).to(self._done_buf.dtype))\n"
        "        if self._hard_vel_enabled:\n"
        "            self._done_buf.copy_(torch.where(vel_cap_failed, DoneFlags.FAIL.value, self._done_buf).to(self._done_buf.dtype))\n"
        "        if self._hard_stomp_enabled:\n"
        "            self._done_buf.copy_(torch.where(stomp_cap_failed, DoneFlags.FAIL.value, self._done_buf).to(self._done_buf.dtype))\n"
        "        self._reset_reason.copy_(torch.where(self._perturbed_rows,\n"
        "            torch.where(failed, 1, torch.where(head_reset, 2, torch.where(ended, 3, 0))), 0))\n"
        "        if self._hard_vel_enabled:\n"
        "            self._reset_reason.copy_(torch.where(vel_cap_failed, 14, self._reset_reason))\n"
        "        if self._hard_stomp_enabled:\n"
        "            self._reset_reason.copy_(torch.where(stomp_cap_failed & ~vel_cap_failed, 15, self._reset_reason))\n",
    )
    prep.edit_once(
        po,
        "        loco_penalty = float(self._perturb_cfg.get('loco_failure_penalty', 0.))\n"
        "        if loco_penalty:\n"
        "            loco_failed = self._perturbed_rows & (self._gaits[self._motion_ids] != -1) & failed\n"
        "            self._reward_buf.sub_(loco_failed.to(self._reward_buf.dtype) * loco_penalty)\n"
        "        if loco_penalty:\n"
        "            # Same one-time cost as locomotion, after the common velocity gate.\n"
        "            self._reward_buf.sub_((idle_speed_failed & failed).to(self._reward_buf.dtype) * loco_penalty)\n"
        "        normal_penalty = float(self._perturb_cfg.get('normal_getup_failure_penalty', 0.))\n"
        "        if normal_penalty:\n"
        "            normal_failed = self._recovery_rows & ~self._perturbed_rows & (self._done_buf == DoneFlags.FAIL.value)\n"
        "            self._reward_buf.sub_(normal_failed.to(self._reward_buf.dtype) * normal_penalty)\n"
        "        idle_penalty = float(self._perturb_cfg.get('pushed_idle_failure_penalty', 0.))\n"
        "        if idle_penalty and hasattr(self, '_final'):\n"
        "            idle_failed = self._final.minus & (self._done_buf == DoneFlags.FAIL.value)\n"
        "            self._reward_buf.sub_(idle_failed.to(self._reward_buf.dtype) * idle_penalty)\n"
        "        if self._mode == EnvMode.TRAIN:\n"
        "            # Per-world counters only; reduce/copy to CPU at the logging cadence.\n"
        "            self._outcome_ends.add_(self._done_buf != DoneFlags.NULL.value)\n"
        "            self._outcome_failures.add_(self._done_buf == DoneFlags.FAIL.value)\n"
        "            self._outcome_head_resets.add_(head_reset & ~failed)\n",
        "        already_penalized = torch.zeros_like(failed)\n"
        "        loco_penalty = float(self._perturb_cfg.get('loco_failure_penalty', 0.))\n"
        "        if loco_penalty:\n"
        "            loco_failed = self._perturbed_rows & (self._gaits[self._motion_ids] != -1) & failed\n"
        "            self._reward_buf.sub_(loco_failed.to(self._reward_buf.dtype) * loco_penalty)\n"
        "            already_penalized |= loco_failed\n"
        "        if loco_penalty:\n"
        "            idle_spd_pen = idle_speed_failed & failed & ~already_penalized\n"
        "            self._reward_buf.sub_(idle_spd_pen.to(self._reward_buf.dtype) * loco_penalty)\n"
        "            already_penalized |= idle_spd_pen\n"
        "        normal_penalty = float(self._perturb_cfg.get('normal_getup_failure_penalty', 0.))\n"
        "        if normal_penalty:\n"
        "            normal_failed = self._recovery_rows & ~self._perturbed_rows & (self._done_buf == DoneFlags.FAIL.value)\n"
        "            self._reward_buf.sub_(normal_failed.to(self._reward_buf.dtype) * normal_penalty)\n"
        "            already_penalized |= normal_failed\n"
        "        idle_penalty = float(self._perturb_cfg.get('pushed_idle_failure_penalty', 0.))\n"
        "        if idle_penalty and hasattr(self, '_final'):\n"
        "            idle_failed = self._final.minus & (self._done_buf == DoneFlags.FAIL.value)\n"
        "            self._reward_buf.sub_(idle_failed.to(self._reward_buf.dtype) * idle_penalty)\n"
        "            already_penalized |= idle_failed\n"
        "        if self._hard_vel_enabled and self._hard_vel_penalty:\n"
        "            extra_vel = vel_cap_failed & ~already_penalized\n"
        "            self._reward_buf.sub_(extra_vel.to(self._reward_buf.dtype) * self._hard_vel_penalty)\n"
        "            already_penalized |= extra_vel\n"
        "        if self._hard_stomp_enabled and self._hard_stomp_penalty:\n"
        "            extra_stomp = stomp_cap_failed & ~already_penalized\n"
        "            self._reward_buf.sub_(extra_stomp.to(self._reward_buf.dtype) * self._hard_stomp_penalty)\n"
        "            already_penalized |= extra_stomp\n"
        "        if self._mode == EnvMode.TRAIN:\n"
        "            self._outcome_ends.add_(self._done_buf != DoneFlags.NULL.value)\n"
        "            self._outcome_failures.add_(self._done_buf == DoneFlags.FAIL.value)\n"
        "            self._outcome_head_resets.add_(head_reset & ~failed)\n"
        "            self._outcome_vel_cap_fail.add_(vel_cap_failed)\n"
        "            self._outcome_idle_stomp_fail.add_(stomp_cap_failed)\n",
    )
    prep.edit_once(
        po,
        "        values = torch.stack((\n"
        "            self._outcome_failures[loco].sum(), self._outcome_ends[loco].sum(),\n"
        "            self._outcome_failures[getup].sum(), self._outcome_ends[getup].sum(),\n"
        "            self._outcome_head_resets[getup].sum(),\n"
        "            self._outcome_failures[normal_getup].sum(), self._outcome_ends[normal_getup].sum())).cpu().tolist()\n"
        "        self._outcome_ends.zero_()\n"
        "        self._outcome_failures.zero_()\n"
        "        self._outcome_head_resets.zero_()\n"
        "        return dict(zip(('loco_failures','loco_episodes','getup_failures','getup_episodes','getup_head_resets',\n"
        "                         'normal_getup_failures','normal_getup_episodes'),values))\n",
        "        values = torch.stack((\n"
        "            self._outcome_failures[loco].sum(), self._outcome_ends[loco].sum(),\n"
        "            self._outcome_failures[getup].sum(), self._outcome_ends[getup].sum(),\n"
        "            self._outcome_head_resets[getup].sum(),\n"
        "            self._outcome_failures[normal_getup].sum(), self._outcome_ends[normal_getup].sum(),\n"
        "            self._outcome_vel_cap_fail.sum(), self._outcome_idle_stomp_fail.sum())).cpu().tolist()\n"
        "        self._outcome_ends.zero_()\n"
        "        self._outcome_failures.zero_()\n"
        "        self._outcome_head_resets.zero_()\n"
        "        self._outcome_vel_cap_fail.zero_()\n"
        "        self._outcome_idle_stomp_fail.zero_()\n"
        "        return dict(zip(('loco_failures','loco_episodes','getup_failures','getup_episodes','getup_head_resets',\n"
        "                         'normal_getup_failures','normal_getup_episodes','loco_vel_cap_failures','loco_idle_stomp_failures'),values))\n",
    )
    prep.edit_once(
        po,
        "            if self._idle_excessive_stepping:\n"
        "                result['active_loss_terms'].extend(['excessive_stepping', 'leg_reversal'])\n"
        "                result['leg_reversal'] = self._perturb_cfg['leg_reversal']['description']\n"
        "                result['idle_excessive_stepping'] = dict(weight=float(self._foot_loss_weights[0]),\n"
        "                    period_ticks=self._foot_periods[self._motion_ids[world]].cpu().tolist(),\n"
        "                    scope='All idle cohorts, all episode ticks, no prior fade; original cadence detector/weight')\n"
        "                result['reward_definition'] = '1/(1+four original calibrated MSEs+COM2+excessive stepping+leg reversal); existing terminal penalties unchanged'\n",
        "            if self._idle_excessive_stepping:\n"
        "                result['active_loss_terms'].extend(['excessive_stepping', 'leg_reversal'])\n"
        "                result['leg_reversal'] = self._perturb_cfg['leg_reversal']['description']\n"
        "                result['idle_excessive_stepping'] = dict(weight=float(self._foot_loss_weights[0]),\n"
        "                    period_ticks=self._foot_periods[self._motion_ids[world]].cpu().tolist(),\n"
        "                    scope='All idle cohorts, all episode ticks, no prior fade; original cadence detector/weight')\n"
        "                result['reward_definition'] = '1/(1+four original calibrated MSEs+COM2+excessive stepping+leg reversal) - direct_sqrt(excess_speed, idle_stomp_v7) + hard -100 stomp/vel caps'\n"
        "            if self._direct_speed_stomp_enabled:\n"
        "                result['active_loss_terms'].extend(['excess_speed_direct', 'idle_stomp_direct'])\n"
        "                result['post_gate_direct_reward_cost_terms'] = ['excess_speed_direct', 'idle_stomp_direct']\n",
    )
    prep.edit_once(
        po,
        "        result['idle_wobble'] = self._perturb_cfg['idle_wobble']\n",
        "        result['idle_wobble'] = self._perturb_cfg['idle_wobble']\n"
        "        is_normal_only = (not bool(self._perturbed_rows[world])) and (not (hasattr(self, '_final') and bool(self._final.minus[world])))\n"
        "        if self._direct_speed_stomp_enabled:\n"
        "            result['post_gate_direct_reward_cost_terms'] = ['excess_speed_direct', 'idle_stomp_direct']\n"
        "            result['direct_speed_stomp'] = dict(self._perturb_cfg['direct_speed_stomp'])\n"
        "        if self._hard_vel_enabled:\n"
        "            mid = int(self._motion_ids[world])\n"
        "            result['loco_hard_velocity_termination'] = dict(\n"
        "                self._hard_vel_cfg,\n"
        "                ee_bodies=list(self._speed_ee_bodies),\n"
        "                hard_ee_caps_m_s=self._hard_ee_caps[mid].cpu().tolist(),\n"
        "                hard_ang_caps_rad_s=self._hard_ang_caps[mid].cpu().tolist(),\n"
        "            )\n"
        "            if is_normal_only:\n"
        "                result['hard_velocity_extra_failure_penalty'] = self._hard_vel_penalty\n"
        "        if self._hard_stomp_enabled and bool(self._gaits[self._motion_ids[world]] == -1):\n"
        "            result['loco_hard_idle_stomp_termination'] = dict(self._hard_stomp_cfg)\n"
        "            if is_normal_only:\n"
        "                result['hard_stomp_extra_failure_penalty'] = self._hard_stomp_penalty\n",
    )
    prep.edit_once(
        po,
        "        result['perturbed_curriculum'] = dict(self._perturb_cfg)\n",
        "        result['perturbed_curriculum'] = dict(self._perturb_cfg)\n"
        "        if self._direct_speed_stomp_enabled:\n"
        "            result['post_gate_direct_reward_cost_terms'] = ['excess_speed_direct', 'idle_stomp_direct']\n"
        "            result['direct_speed_stomp_definition'] = 'V7 clean kick-rebound (kick_exempt=6, idle foot ang=24) + tightened hard -100 stomp (7.5cm/1.0m/s rec, 3.0cm/0.45m/s set) + sqrt direct costs'\n",
    )

    # 2. Patch cohort_noise.py & omni_policy.py
    cn = pkg / 'pipeline/cohort_noise.py'
    prep.edit_once(
        cn,
        "def normal_idle_mask(env):\n"
        "    return ((env._gaits[env._fixed_motion_ids] == -1) &\n"
        "            ~env._perturbed_rows & ~env._recovery_rows & ~env._final.minus)\n",
        "def normal_idle_mask(env):\n"
        "    return ((env._gaits[env._fixed_motion_ids] == -1) &\n"
        "            ~env._perturbed_rows & ~env._recovery_rows & ~env._final.minus)\n"
        "\n"
        "def perturbed_idle_mask(env):\n"
        "    return ((env._gaits[env._fixed_motion_ids] == -1) &\n"
        "            (env._perturbed_rows | env._final.minus) & ~env._recovery_rows)\n",
    )
    op_pol = pkg / 'pipeline/omni_policy.py'
    prep.edit_once(
        op_pol,
        "from cohort_noise import normal_idle_mask, apply_noise_offset\n",
        "from cohort_noise import normal_idle_mask, perturbed_idle_mask, apply_noise_offset\n",
    )
    prep.edit_once(
        op_pol,
        "        self._action_noise_offset = torch.where(normal_idle_mask(self._env),\n"
        "            math.log(self._normal_idle_noise_multiplier), 0.)\n"
        "        self._env._normal_idle_action_noise_multiplier = self._normal_idle_noise_multiplier\n",
        "        self._action_noise_offset = torch.where(normal_idle_mask(self._env),\n"
        "            math.log(self._normal_idle_noise_multiplier), 0.)\n"
        "        self._perturbed_idle_noise_multiplier = float(getattr(self._env, '_perturb_cfg', {}).get('perturbed_idle_action_noise_multiplier', 1.))\n"
        "        assert 0 < self._perturbed_idle_noise_multiplier <= 1\n"
        "        if self._perturbed_idle_noise_multiplier < 1.0:\n"
        "            self._action_noise_offset = torch.where(perturbed_idle_mask(self._env),\n"
        "                math.log(self._perturbed_idle_noise_multiplier), self._action_noise_offset)\n"
        "        self._env._normal_idle_action_noise_multiplier = self._normal_idle_noise_multiplier\n"
        "        self._env._perturbed_idle_action_noise_multiplier = self._perturbed_idle_noise_multiplier\n",
    )

    # 3. Patch kl_guard.py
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
        "        max_lr = float(getattr(agent, '_actor_max_lr', 1.5e-5))\n"
        "        min_lr = float(max(agent._actor_min_lr, 1.0e-6))\n"
        "        for group in optimizer._optimizer.param_groups:\n"
        "            if rejected == 0 and full_kl < 0.022:\n"
        "                group['lr'] = min(max_lr, group['lr'] * 1.06)\n"
        "            elif full_kl > 0.055:\n"
        "                group['lr'] = max(min_lr, group['lr'] * 0.85)\n",
    )

    # 4. Patch reference_done_graphs_runtime.py
    rdg = pkg / 'pipeline/reference_done_graphs_runtime.py'
    prep.edit_once(
        rdg,
        "DONE_NAMES = ['_done_buf', '_reward_buf', 'target_distances_sq', '_reset_reason',\n"
        "              '_outcome_ends', '_outcome_failures', '_outcome_head_resets']\n",
        "DONE_NAMES = ['_done_buf', '_reward_buf', 'target_distances_sq', '_reset_reason',\n"
        "              '_outcome_ends', '_outcome_failures', '_outcome_head_resets',\n"
        "              '_outcome_vel_cap_fail', '_outcome_idle_stomp_fail']\n",
    )
    prep.edit_once(
        rdg,
        "        result = [e._time_buf, e._motion_ids, e._feedback_phase,\n"
        "                  e._engine.get_body_pos(c), e._engine.get_body_rot(c),\n"
        "                  e._engine.get_body_vel(c), e._engine.get_ground_contact_forces(c)]\n",
        "        result = [e._time_buf, e._motion_ids, e._feedback_phase,\n"
        "                  e._engine.get_body_pos(c), e._engine.get_body_rot(c),\n"
        "                  e._engine.get_body_vel(c), e._engine.get_body_ang_vel(c),\n"
        "                  e._engine.get_ground_contact_forces(c)]\n",
    )

    # 5. Update env_config.yaml & agent_config.yaml for V7
    env_path = pkg / 'prepared/env_config.yaml'
    env = yaml.safe_load(env_path.read_text(encoding='utf-8'))
    env['idle_row_fraction'] = 0.14
    env['position_mse_leeway']['leg_horizontal_radius_m'] = 0.25
    env['position_mse_leeway']['leg_vertical_half_height_m'] = 0.015
    env['perturbed_motion']['idle_minus_min_fraction'] = 0.08
    env['perturbed_motion']['normal_idle_min_fraction'] = 0.03
    env['perturbed_motion']['perturbed_idle_action_noise_multiplier'] = PERTURBED_IDLE_NOISE_MULT
    env['perturbed_motion']['direct_speed_stomp'] = dict(
        version=7,
        caps_file='/workspace/mimickit_loco240/prepared/loco_speed_caps.json',
        caps_sha256=caps_sha,
        cap=0.85,
        compression='sqrt',
        speed_half=SPEED_HALF,
        stomp_half=STOMP_HALF,
        speed_multiplier=1.0,
        stomp_multiplier=1.0,
        head_ee_floor_m_s=1.20,
        airborne_plus_stomp_exempt=True,
        downward_slam_mult=1.5,
        scope='V7 clean kick-rebound + tightened hard idle-stomp polish + zero-sat sqrt direct costs',
        anti_suicide='strictly < 0.85/tick; with gamma=0.99 and failure_penalty=100, worst infinite discounted cost 85 < 100',
    )
    env['perturbed_motion']['loco_hard_velocity_termination'] = dict(
        enabled=True,
        non_idle_ang_mult=2.2,
        non_idle_ang_floor_rad_s=22.0,
        non_idle_ee_mult=1.9,
        non_idle_ee_floor_m_s=5.5,
        idle_ang_cap_rad_s=16.0,
        idle_foot_ang_cap_rad_s=24.0,
        idle_ee_caps_m_s=[4.0, 4.0, 4.0, 4.0, 2.5],
        exclude_wrist_ang_bodies=['right_hand', 'left_hand'],
        spawn_grace_ticks=8,
        kick_exempt_ticks=6,
        minus_kick_interval=60,
        failure_penalty=100.0,
        scope='all loco & idle cohorts; 11 major idle bodies 16 rad/s, idle feet 24 rad/s (ankle contact rebound), all 5 EEs strictly capped; 6-tick external kick rebound settling',
    )
    env['perturbed_motion']['loco_hard_idle_stomp_termination'] = dict(
        enabled=True,
        spawn_grace_ticks=8,
        kick_exempt_ticks=4,
        minus_kick_interval=60,
        rec_lift_m=0.075,
        rec_down_m_s=1.00,
        set_lift_m=0.030,
        set_down_m_s=0.45,
        set_h_m_s=0.45,
        failure_penalty=100.0,
        scope='V7 tightened idle stomp cap (reason 15): >7.5cm lift or >1.0m/s slam in recovery (0.13-1.0s), >3.0cm lift or >0.45m/s slam/horiz when settled',
    )
    env_path.write_text(yaml.safe_dump(env, sort_keys=False), encoding='utf-8')

    ag_path = pkg / 'prepared/agent_config.yaml'
    ag = yaml.safe_load(ag_path.read_text(encoding='utf-8'))
    ag['actor_optimizer']['learning_rate'] = ACTOR_LR_V7_INIT
    ag['actor_optimizer']['grad_clip'] = ACTOR_GRAD_CLIP
    ag_path.write_text(yaml.safe_dump(ag, sort_keys=False), encoding='utf-8')

    # 6. Patch preflight_shared240.py with V7 kick_exempt=6 + idle_foot_ang=24 + tightened 7.5cm stomp assertions
    pre = pkg / 'pipeline/preflight_shared240.py'
    prep.edit_once(
        pre,
        "  assert cfg['idle_row_fraction']==.07 and cfg['perturbed_motion']['fraction']==.7\n",
        "  assert cfg['idle_row_fraction']==.14 and cfg['perturbed_motion']['fraction']==.7\n",
    )
    prep.edit_once(
        pre,
        "  tests['full_locomotion']=dict(idle_rows=int(e._idle_rows),perturbed_rows=int(e._perturbed_rows.sum()),motion_count=int(e._motion_lib.get_num_motions()),gaits=torch.unique(e._gaits[e._motion_ids]).tolist())\n",
        "  tests['full_locomotion']=dict(idle_rows=int(e._idle_rows),idle_minus=int(e._final.minus.sum()),perturbed_rows=int(e._perturbed_rows.sum()),motion_count=int(e._motion_lib.get_num_motions()),gaits=torch.unique(e._gaits[e._motion_ids]).tolist())\n"
        "  assert e._direct_speed_stomp_enabled and e._hard_vel_enabled and e._hard_stomp_enabled\n"
        "  assert e._hard_vel_kick_exempt==6 and abs(e._hard_stomp_rec_lift-0.075)<1e-6 and abs(e._hard_stomp_rec_down-1.0)<1e-6\n"
        "  e.reset();e._time_buf.fill_(70/30);e._final.last_kick.fill_(60);e._final.first_foot.fill_(5)\n"
        "  saved_pos_fn,saved_vel_fn,saved_ang_fn=eng.get_body_pos,eng.get_body_vel,eng.get_body_ang_vel\n"
        "  zero_vel=torch.zeros_like(saved_vel_fn(0));zero_ang=torch.zeros_like(saved_ang_fn(0))\n"
        "  base_pos=saved_pos_fn(0).clone()\n"
        "  idle_m=(e._gaits[e._motion_ids]==-1);minus_m=e._final.minus;plus_idle=e._final.plus & idle_m\n"
        "  # Test A: calm 5cm recovery step PASSES; 9cm stomp FAILS (tightened 7.5cm cap!)\n"
        "  pos_5cm=base_pos.clone();pos_5cm[:,e._walking_foot_ids[0],2]+=0.05\n"
        "  eng.get_body_pos=lambda cid:pos_5cm;eng.get_body_vel=lambda cid:zero_vel;eng.get_body_ang_vel=lambda cid:zero_ang\n"
        "  e._update_done();assert not (e._reset_reason[minus_m]==15).any()\n"
        "  pos_9cm=base_pos.clone();pos_9cm[:,e._walking_foot_ids[0],2]+=0.09\n"
        "  eng.get_body_pos=lambda cid:pos_9cm;e._update_reward();before_r=e._reward_buf.clone();e._update_done()\n"
        "  assert (e._done_buf[minus_m]==1).all() and (e._reset_reason[minus_m]==15).all()\n"
        "  torch.testing.assert_close(e._reward_buf[minus_m],before_r[minus_m]-100.0,atol=2e-4,rtol=1e-5)\n"
        "  # Test B: idle ankle rebound 18 rad/s at tick 70 PASSES (idle_foot_ang=24), torso 18 rad/s FAILS (16)!\n"
        "  ang_foot=zero_ang.clone();ang_foot[:,e._walking_foot_ids[0],0]=18.0\n"
        "  eng.get_body_pos=lambda cid:base_pos;eng.get_body_ang_vel=lambda cid:ang_foot;e._update_done()\n"
        "  assert not (e._reset_reason[minus_m]==14).any(), 'idle foot 18 rad/s must pass 24 cap!'\n"
        "  ang_torso=zero_ang.clone();ang_torso[:,1,0]=18.0\n"
        "  eng.get_body_ang_vel=lambda cid:ang_torso;e._update_done()\n"
        "  assert (e._reset_reason[minus_m]==14).all(), 'idle torso 18 rad/s must fail 16 cap!'\n"
        "  # Test C: dt_kick=5 (tick 65) exempt on r14 (kick_exempt=6)!\n"
        "  e._time_buf.fill_(65/30);e._update_done()\n"
        "  assert not (e._reset_reason[minus_m]==14).any(), 'r14 kick_exempt=6 must exempt tick 65!'\n"
        "  eng.get_body_pos,eng.get_body_vel,eng.get_body_ang_vel=saved_pos_fn,saved_vel_fn,saved_ang_fn\n"
        "  from resume import override_actor_learning_rate\n"
        "  lr_res=override_actor_learning_rate(agent, 7.5e-6)\n"
        "  tests['loco_v7']=dict(kick_exempt_vel=6,idle_foot_ang=24.0,rec_lift=0.075,rec_down=1.0,set_lift=0.030,set_down=0.45,lr_override=lr_res)\n",
    )

    for f in (pkg / 'pipeline').glob('*.py'):
        py_compile.compile(str(f), doraise=True)

    shutil.copy2(ckpt_local, SHARED / 'loco/resume.zip')
    contract = {}
    with zipfile.ZipFile(ckpt_local) as z:
        for name in ('engine_config.yaml', 'env_config.yaml', 'agent_config.yaml'):
            old = yaml.safe_load(z.read(name).decode().replace('/workspace/mimickit_trial', '/workspace/mimickit_loco240'))
            new = yaml.safe_load((pkg / 'prepared' / name).read_text(encoding='utf-8'))
            if name == 'engine_config.yaml':
                assert old == new, 'engine_config.yaml mismatch vs checkpoint'
            elif name == 'agent_config.yaml':
                old_cmp = json.loads(json.dumps(old))
                old_cmp['actor_optimizer']['learning_rate'] = ACTOR_LR_V7_INIT
                old_cmp['actor_optimizer']['grad_clip'] = ACTOR_GRAD_CLIP
                assert old_cmp == new, 'agent_config.yaml unexpected diff vs checkpoint'
            digest_fn = lambda v: hashlib.sha256(json.dumps(v, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
            contract[name] = dict(old=digest_fn(old), new=digest_fn(new))
    (pkg / 'prepared/return240-contract.json').write_text(json.dumps(contract, indent=2), encoding='utf-8')
    src_zip = STAGE_DIR / 'source.zip'
    digest = prep.pack_source(pkg, src_zip)

    plan = json.loads((SHARED / 'loco/plan.json').read_text(encoding='utf-8'))
    plan.update(
        launch_suffix='_loco240_v7_cleanrebound_stomp75_2048',
        actor_lr=ACTOR_LR_V7_INIT,
        checkpoint=dict(
            key=v6_rec['key'], bytes=v6_rec['bytes'], sha256=v6_rec['sha256'],
            local=str(ckpt_local), previous_run=v6_rec['previous_run'],
        ),
        source=dict(local=str(src_zip), sha256=digest, key=f'mimickit/shared240_20261208/loco_v7_{digest[:12]}.zip'),
        direct_speed_stomp=env['perturbed_motion']['direct_speed_stomp'],
        loco_hard_velocity_termination=env['perturbed_motion']['loco_hard_velocity_termination'],
        loco_hard_idle_stomp_termination=env['perturbed_motion']['loco_hard_idle_stomp_termination'],
    )
    (SHARED / 'loco/plan.json').write_text(json.dumps(plan, indent=2), encoding='utf-8')
    print('LOCO V7 prepared cleanly! source sha =', digest, flush=True)


def stage_and_preflight():
    v2.set_both_leases(1200)
    p = json.loads((SHARED / 'loco/plan.json').read_text(encoding='utf-8'))
    pkg = SHARED / 'loco/package'
    overlay_zip = STAGE_DIR / 'v7_overlay.zip'
    changed_rel = [
        'pipeline/loco_speed_stomp.py',
        'pipeline/replay.py',
        'pipeline/perturbed_omni.py',
        'pipeline/cohort_noise.py',
        'pipeline/omni_policy.py',
        'pipeline/kl_guard.py',
        'pipeline/reference_done_graphs_runtime.py',
        'pipeline/preflight_shared240.py',
        'prepared/env_config.yaml',
        'prepared/agent_config.yaml',
        'prepared/return240-contract.json',
        'prepared/loco_speed_caps.json',
        'source-inventory.json',
    ]
    with zipfile.ZipFile(overlay_zip, 'w', zipfile.ZIP_DEFLATED) as z:
        for rel in changed_rel:
            z.write(pkg / rel, rel)
    overlay_sha = v2.sha(overlay_zip)
    print(f'SCP tiny Loco V7 overlay ({overlay_zip.stat().st_size/1024:.1f} KB, sha={overlay_sha[:12]}) to pod...', flush=True)
    op.cloud.rp.scp(op.cloud.state()['connection'], overlay_zip, '/workspace/mimickit_loco240/v7_overlay.zip', timeout=60)

    r = p['root']
    code = f"""
import json, zipfile, hashlib, boto3, os
from pathlib import Path
p = {p!r}
r = Path(p['root'])
ov = r / 'v7_overlay.zip'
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
s3_key = f"mimickit/shared240_20261208/loco_v7_{{src_sha[:12]}}.zip"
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
print('STAGE_LOCO_V7_OK', s3_key, src_sha[:12])
"""
    print(op.remote_py(code, timeout=300), flush=True)

    op.preflight('loco')
    deadline = time.time() + 300
    while time.time() < deadline:
        time.sleep(8)
        res = op.poll_preflight('loco')
        if res['done']:
            assert res['passed'], f'Loco V7 preflight FAILED: {res}'
            print('LOCO V7 FULL 2048-WORLD GPU PREFLIGHT PASSED!', flush=True)
            return
        assert res['alive'], f'Loco V7 preflight exited without result: {res["tail"]}'
    raise TimeoutError('Loco V7 preflight timed out')


def launch():
    v2.STAGE_DIR = STAGE_DIR
    v2.launch()


def verify():
    v2.verify()


if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'prepare' and len(sys.argv) > 2:
        prepare(sys.argv[2])
    else:
        globals()[cmd]()
