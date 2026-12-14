"""Proactive Loco V2 upgrade: dual-mode anti-stomp, 0.25m idle stance leeway, 2.7x idle share,
hard excess-velocity FAIL cap, and 4x actor LR (4.5e-6) under kl_guard protection.

Leaves Get-Up 240 Hz training 100% uninterrupted on shared RTX 3090 pod rgzufna70912kj.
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
SCRATCH = Path(r'C:\Users\singerie\.gemini\antigravity\brain\6d5f3791-f272-4fcd-84c0-76bc1cf0126d\scratch')
STAGE_DIR = SHARED / 'loco/stage-v2-20261207'

sys.path.insert(0, str(LABS))
import operate_shared240_20261207 as op
import prepare_shared240_20261207 as prep

ACTOR_LR_V2 = 4.5e-6


def sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1048576), b''):
            h.update(chunk)
    return h.hexdigest()


def set_both_leases(seconds: int = 1200):
    """Renew pod_idle_guard AND shared_pair_guard leases so stopping V1 never disturbs Get-Up."""
    op.lease()
    now = time.time()
    lease_doc = json.dumps(dict(created=now, until=now + seconds, reason='Loco V2 upgrade (Get-Up stays live)'))
    op.remote_py(f"""
from pathlib import Path
Path('/workspace/training-watchdog/startup-lease.json').write_text({lease_doc!r})
print('PAIR_LEASE_SET', {seconds})
""", use_venv=False)


def release_both_leases():
    op.release_guard_lease()
    op.remote_py("""
from pathlib import Path
Path('/workspace/training-watchdog/startup-lease.json').unlink(missing_ok=True)
print('PAIR_LEASE_RELEASED')
""", use_venv=False)


def stop_v1():
    """Gracefully stop loco V1 via stop.request to capture clean _final checkpoint; keep getup alive."""
    set_both_leases(1200)
    STAGE_DIR.mkdir(parents=True, exist_ok=True)
    active_loco = json.loads((SHARED / 'loco/active_run.json').read_text(encoding='utf-8'))
    active_getup = json.loads((SHARED / 'getup/active_run.json').read_text(encoding='utf-8'))
    run_name = active_loco['run']
    pid = active_loco['pid']
    getup_pid = active_getup['pid']

    print(f'Stopping loco V1 ({run_name}, pid={pid}) cleanly while keeping getup pid={getup_pid} live...', flush=True)
    out = op.remote_py(f"""
import json, time
from pathlib import Path
r = Path('/workspace/mimickit_loco240/runs/{run_name}')
assert Path('/proc/{getup_pid}').exists(), 'getup must be alive'
if Path('/proc/{pid}').exists():
    (r / 'stop.request').write_text('Upgrading to Loco V2 anti-stomp + hard velocity cap + LR 4.5e-6')
    deadline = time.time() + 180
    while time.time() < deadline and Path('/proc/{pid}').exists():
        time.sleep(2)
assert not Path('/proc/{pid}').exists(), 'loco V1 did not exit within 180s'
assert Path('/proc/{getup_pid}').exists(), 'getup stopped unexpectedly!'
b = json.loads((r / 'backup_status.json').read_text())
fin = json.loads((r / 'finished.json').read_text()) if (r / 'finished.json').exists() else None
print(json.dumps(dict(backup=b, finished=fin, getup_alive=True)))
""", timeout=240, use_venv=False)
    info = json.loads(out)
    b = info['backup']
    print('Loco V1 stopped cleanly! Final S3 backup:', b['key'], 'sha=', b['sha256'][:12], flush=True)

    # Independent S3 download + SHA256 + ZIP integrity check
    ckpt_local = STAGE_DIR / Path(b['key']).name
    c = op.cloud.s3()
    c.download_file(op.cloud.rp.VOLUME_ID, b['key'], str(ckpt_local))
    assert sha(ckpt_local) == b['sha256'], 'Downloaded V1 final checkpoint SHA mismatch'
    with zipfile.ZipFile(ckpt_local) as z:
        assert z.testzip() is None, 'Corrupt V1 final checkpoint ZIP'

    rec = dict(
        previous_run=run_name,
        key=b['key'],
        bytes=ckpt_local.stat().st_size,
        sha256=b['sha256'],
        local=str(ckpt_local),
        finished=info['finished'],
    )
    (STAGE_DIR / 'v1_final_checkpoint.json').write_text(json.dumps(rec, indent=2), encoding='utf-8')
    print('Verified V1 final checkpoint locally:', ckpt_local, flush=True)


def prepare():
    """Build clean Loco V2 package from pristine backup + V2 anti-stomp/hard-vel/LR upgrades."""
    v1 = json.loads((STAGE_DIR / 'v1_final_checkpoint.json').read_text(encoding='utf-8'))
    ckpt_local = Path(v1['local'])
    assert sha(ckpt_local) == v1['sha256']

    # Restore pristine backup to build reproducibly without stacked drift
    prep.restore_from_backup('loco')
    pkg = SHARED / 'loco/package'
    shutil.copy2(LABS / 'loco_speed_stomp.py', pkg / 'pipeline/loco_speed_stomp.py')
    caps_src = SCRATCH / 'loco_speed_caps.json'
    caps_dst = pkg / 'prepared/loco_speed_caps.json'
    shutil.copy2(caps_src, caps_dst)
    caps_sha = sha(caps_dst)

    # 1. Patch perturbed_omni.py
    po = pkg / 'pipeline/perturbed_omni.py'
    prep.edit_once(
        po,
        "from walking_airborne import foot_box_bottoms, airborne_cost\n",
        "from walking_airborne import foot_box_bottoms, airborne_cost\n"
        "from loco_speed_stomp import (excess_speed_raw, idle_stomp_settle_alpha, idle_stomp_raw_v2,\n"
        "                              loco_hard_velocity_failure, bounded_direct_pair)\n",
    )
    prep.edit_once(
        po,
        "        self._outcome_ends = torch.zeros(n, device=self._device, dtype=torch.long)\n"
        "        self._outcome_failures = torch.zeros_like(self._outcome_ends)\n"
        "        self._outcome_head_resets = torch.zeros_like(self._outcome_ends)\n",
        "        self._outcome_ends = torch.zeros(n, device=self._device, dtype=torch.long)\n"
        "        self._outcome_failures = torch.zeros_like(self._outcome_ends)\n"
        "        self._outcome_head_resets = torch.zeros_like(self._outcome_ends)\n"
        "        self._outcome_vel_cap_fail = torch.zeros_like(self._outcome_ends)\n",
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
        "            self._direct_scale = float(direct_cfg['scale'])\n"
        "            self._direct_speed_mult = float(direct_cfg.get('speed_multiplier', 1.0))\n"
        "            self._direct_stomp_mult = float(direct_cfg.get('stomp_multiplier', 1.0))\n"
        "            if not (0 < self._direct_cap < 1 and self._direct_scale > 0):\n"
        "                raise ValueError('Direct cost cap must be in (0, 1) and scale > 0')\n"
        "            self.loss_term_names = (*self.loss_term_names, 'excess_speed_direct', 'idle_stomp_direct')\n"
        "            self.loss_weights['excess_speed_direct'] = 1.0\n"
        "            self.loss_weights['idle_stomp_direct'] = 1.0\n"
        "            if self._hard_vel_enabled:\n"
        "                ang_m = float(hard_vel_cfg['non_idle_ang_mult'])\n"
        "                ang_f = float(hard_vel_cfg['non_idle_ang_floor_rad_s'])\n"
        "                ee_m = float(hard_vel_cfg['non_idle_ee_mult'])\n"
        "                ee_f = float(hard_vel_cfg['non_idle_ee_floor_m_s'])\n"
        "                idle_a = float(hard_vel_cfg['idle_ang_cap_rad_s'])\n"
        "                idle_e = [float(x) for x in hard_vel_cfg['idle_ee_caps_m_s']]\n"
        "                hard_ee_list, hard_ang_list = [], []\n"
        "                for s in m_stems:\n"
        "                    me = m_entries[s]\n"
        "                    if me['is_idle']:\n"
        "                        hard_ee_list.append(idle_e)\n"
        "                        hard_ang_list.append([idle_a] * len(names))\n"
        "                    else:\n"
        "                        hard_ee_list.append([max(v * ee_m, ee_f) for v in me['ee_max_m_s']])\n"
        "                        hard_ang_list.append([max(v * ang_m, ang_f) for v in me['ang_max_rad_s']])\n"
        "                self._hard_ee_caps = torch.tensor(hard_ee_list, dtype=torch.float32, device=self._device)\n"
        "                self._hard_ang_caps = torch.tensor(hard_ang_list, dtype=torch.float32, device=self._device)\n"
        "                self._hard_vel_grace = int(hard_vel_cfg['spawn_grace_ticks'])\n"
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
        "                spd_active = (ticks >= 1) & (ticks != self._final.last_kick)\n"
        "                settle_a = idle_stomp_settle_alpha(ticks, idle, self._final.minus, self._final.pushed, self._final.plus, self._final.last_kick, self._final.first_foot)\n"
        "            else:\n"
        "                spd_active = ticks >= 1\n"
        "                settle_a = torch.where(idle & (ticks >= 1), torch.ones_like(self._time_buf), torch.zeros_like(self._time_buf))\n"
        "            raw_spd = torch.where(spd_active, raw_spd * self._direct_speed_mult, torch.zeros_like(raw_spd))\n"
        "            raw_stomp = idle_stomp_raw_v2(bottoms, vel[:, ids], ang[:, ids], settle_a, idle & (ticks >= 1)) * self._direct_stomp_mult\n"
        "            c_spd, c_stomp = bounded_direct_pair(raw_spd, raw_stomp, self._direct_cap, self._direct_scale)\n"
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
    # Add hard velocity termination inside _update_done with exact single-penalty accounting & CUDA graph compatibility!
    prep.edit_once(
        po,
        "        flags = torch.where(failed, DoneFlags.FAIL.value, flags)\n"
        "        self._done_buf.copy_(torch.where(self._perturbed_rows, flags, self._done_buf).to(self._done_buf.dtype))\n"
        "        self._reset_reason.copy_(torch.where(self._perturbed_rows,\n"
        "            torch.where(failed, 1, torch.where(head_reset, 2, torch.where(ended, 3, 0))), 0))\n",
        "        vel_cap_failed = torch.zeros_like(failed)\n"
        "        if self._hard_vel_enabled:\n"
        "            char = self._get_char_id()\n"
        "            rot_c = self._engine.get_body_rot(char)\n"
        "            ang_c = self._engine.get_body_ang_vel(char)\n"
        "            vel_c = self._engine.get_body_vel(char) - torch.cross(ang_c, q.quat_rotate(rot_c, self._body_com), dim=-1)\n"
        "            m = self._motion_ids\n"
        "            if hasattr(self, '_final'):\n"
        "                pushed_m, plus_m, lkick, ffoot = self._final.pushed, self._final.plus, self._final.last_kick, self._final.first_foot\n"
        "            else:\n"
        "                pushed_m = self._perturbed_rows\n"
        "                plus_m = torch.zeros_like(failed)\n"
        "                lkick = torch.full_like(m, -1)\n"
        "                ffoot = torch.full_like(m, -1)\n"
        "            vel_cap_failed = loco_hard_velocity_failure(\n"
        "                vel_c, ang_c, self._speed_ee_ids, self._hard_ee_caps[m], self._hard_ang_caps[m],\n"
        "                ticks.long(), pushed_m, plus_m, lkick, ffoot, self._hard_vel_grace)\n"
        "            failed |= vel_cap_failed\n"
        "        flags = torch.where(failed, DoneFlags.FAIL.value, flags)\n"
        "        self._done_buf.copy_(torch.where(self._perturbed_rows, flags, self._done_buf).to(self._done_buf.dtype))\n"
        "        if self._hard_vel_enabled:\n"
        "            self._done_buf.copy_(torch.where(vel_cap_failed, DoneFlags.FAIL.value, self._done_buf).to(self._done_buf.dtype))\n"
        "        self._reset_reason.copy_(torch.where(self._perturbed_rows,\n"
        "            torch.where(failed, 1, torch.where(head_reset, 2, torch.where(ended, 3, 0))), 0))\n"
        "        if self._hard_vel_enabled:\n"
        "            self._reset_reason.copy_(torch.where(vel_cap_failed, 14, self._reset_reason))\n",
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
        "            # Same one-time cost as locomotion, after the common velocity gate.\n"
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
        "            # Applies -100 once on perturbed-idle vel-cap failures and normal vel-cap failures\n"
        "            # without ever double-charging perturbed loco or idle perturbed-.\n"
        "            extra_vel = vel_cap_failed & ~already_penalized\n"
        "            self._reward_buf.sub_(extra_vel.to(self._reward_buf.dtype) * self._hard_vel_penalty)\n"
        "        if self._mode == EnvMode.TRAIN:\n"
        "            # Per-world counters only; reduce/copy to CPU at the logging cadence.\n"
        "            self._outcome_ends.add_(self._done_buf != DoneFlags.NULL.value)\n"
        "            self._outcome_failures.add_(self._done_buf == DoneFlags.FAIL.value)\n"
        "            self._outcome_head_resets.add_(head_reset & ~failed)\n"
        "            self._outcome_vel_cap_fail.add_(vel_cap_failed)\n",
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
        "            self._outcome_vel_cap_fail.sum())).cpu().tolist()\n"
        "        self._outcome_ends.zero_()\n"
        "        self._outcome_failures.zero_()\n"
        "        self._outcome_head_resets.zero_()\n"
        "        self._outcome_vel_cap_fail.zero_()\n"
        "        return dict(zip(('loco_failures','loco_episodes','getup_failures','getup_episodes','getup_head_resets',\n"
        "                         'normal_getup_failures','normal_getup_episodes','loco_vel_cap_failures'),values))\n",
    )
    # Metadata hooks in recovery_row_metadata and replay_loss_metadata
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
        "                result['reward_definition'] = '1/(1+four original calibrated MSEs+COM2+excessive stepping+leg reversal) - direct(excess_speed, idle_stomp_v2); existing terminal penalties unchanged'\n"
        "            if self._direct_speed_stomp_enabled:\n"
        "                result['active_loss_terms'].extend(['excess_speed_direct', 'idle_stomp_direct'])\n"
        "                result['post_gate_direct_reward_cost_terms'] = ['excess_speed_direct', 'idle_stomp_direct']\n",
    )
    prep.edit_once(
        po,
        "        result['idle_wobble'] = self._perturb_cfg['idle_wobble']\n",
        "        result['idle_wobble'] = self._perturb_cfg['idle_wobble']\n"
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
        "            is_normal_only = (not bool(self._perturbed_rows[world])) and (not (hasattr(self, '_final') and bool(self._final.minus[world])))\n"
        "            if is_normal_only:\n"
        "                result['hard_velocity_extra_failure_penalty'] = self._hard_vel_penalty\n",
    )
    prep.edit_once(
        po,
        "        result['perturbed_curriculum'] = dict(self._perturb_cfg)\n",
        "        result['perturbed_curriculum'] = dict(self._perturb_cfg)\n"
        "        if self._direct_speed_stomp_enabled:\n"
        "            result['post_gate_direct_reward_cost_terms'] = ['excess_speed_direct', 'idle_stomp_direct']\n"
        "            result['direct_speed_stomp_definition'] = 'V2 post-COM2-gate direct bounded subtraction cap*(S+I)/(scale+S+I) with cap=0.85, scale=0.12; S=excess speed, I=dual-mode anti-stomp/mini-step (lift, vz, vxy, foot angular)'\n",
    )

    # 2. Patch reference_done_graphs_runtime.py so _outcome_vel_cap_fail and get_body_ang_vel are graph-audited!
    rdg = pkg / 'pipeline/reference_done_graphs_runtime.py'
    prep.edit_once(
        rdg,
        "DONE_NAMES = ['_done_buf', '_reward_buf', 'target_distances_sq', '_reset_reason',\n"
        "              '_outcome_ends', '_outcome_failures', '_outcome_head_resets']\n",
        "DONE_NAMES = ['_done_buf', '_reward_buf', 'target_distances_sq', '_reset_reason',\n"
        "              '_outcome_ends', '_outcome_failures', '_outcome_head_resets', '_outcome_vel_cap_fail']\n",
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

    # 3. Update env_config.yaml & agent_config.yaml
    env_path = pkg / 'prepared/env_config.yaml'
    env = yaml.safe_load(env_path.read_text(encoding='utf-8'))
    env['idle_row_fraction'] = 0.14
    env['position_mse_leeway']['leg_horizontal_radius_m'] = 0.25
    env['position_mse_leeway']['leg_vertical_half_height_m'] = 0.015
    env['perturbed_motion']['idle_minus_min_fraction'] = 0.08
    env['perturbed_motion']['normal_idle_min_fraction'] = 0.03
    env['perturbed_motion']['direct_speed_stomp'] = dict(
        version=2,
        caps_file='/workspace/mimickit_loco240/prepared/loco_speed_caps.json',
        caps_sha256=caps_sha,
        cap=0.85,
        scale=0.12,
        speed_multiplier=1.0,
        stomp_multiplier=1.0,
        scope='excess_speed on all rows (skipping tick 0 and exact external kick tick); dual-mode idle_stomp_raw_v2 (lift, vz, vxy, foot angular summed over both feet) on all idle rows',
        anti_suicide='strictly < 0.85/tick; with gamma=0.99 and failure_penalty=100, worst infinite discounted cost 85 < 100',
    )
    env['perturbed_motion']['loco_hard_velocity_termination'] = dict(
        enabled=True,
        non_idle_ang_mult=2.2,
        non_idle_ang_floor_rad_s=22.0,
        non_idle_ee_mult=1.9,
        non_idle_ee_floor_m_s=5.5,
        idle_ang_cap_rad_s=16.0,
        idle_ee_caps_m_s=[4.0, 4.0, 4.0, 4.0, 2.5],
        spawn_grace_ticks=8,
        minus_kick_interval=60,
        failure_penalty=100.0,
        scope='all loco and idle cohorts; exempts tick 0, kick tick + kick+1, pushed ticks<=8, and plus airborne/landing shock (<=first_foot+3, capped at tick 18)',
    )
    env_path.write_text(yaml.safe_dump(env, sort_keys=False), encoding='utf-8')

    ag_path = pkg / 'prepared/agent_config.yaml'
    ag = yaml.safe_load(ag_path.read_text(encoding='utf-8'))
    ag['actor_optimizer']['learning_rate'] = ACTOR_LR_V2
    ag_path.write_text(yaml.safe_dump(ag, sort_keys=False), encoding='utf-8')

    # 4. Patch preflight_shared240.py to validate V2 direct costs, hard velocity cap + exact single -100 penalty, actor LR override, and CUDA done graph audit!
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
        "  assert e._direct_speed_stomp_enabled and e._hard_vel_enabled\n"
        "  # Test 1: direct costs bounds + exact post-gate subtraction\n"
        "  e.reset();e._time_buf.fill_(1/30);e._update_reward()\n"
        "  d_spd=e.loss_terms[:,-2];d_stomp=e.loss_terms[:,-1]\n"
        "  assert (d_spd>=0).all() and (d_stomp>=0).all() and ((d_spd+d_stomp)<0.85).all()\n"
        "  moving=(e._gaits[e._motion_ids]!=-1)\n"
        "  assert (d_stomp[moving]==0).all()\n"
        "  tracking_only=e.loss_terms[:,:-2].sum(-1)\n"
        "  expect_r=torch.reciprocal(1.+tracking_only)*e._com2_reward_values[:,0]-(d_spd+d_stomp)\n"
        "  torch.testing.assert_close(e._reward_buf,expect_r,atol=1e-5,rtol=1e-5)\n"
        "  # Test 2: forced hard velocity cap at tick 20 -> FAIL & reason 14 & EXACT -100 once on ALL 2048 worlds!\n"
        "  e.reset();e._time_buf.fill_(20/30);e._final.last_kick.fill_(-1);e._final.first_foot.fill_(5)\n"
        "  saved_ang_fn=eng.get_body_ang_vel\n"
        "  fake_ang=saved_ang_fn(0).clone();fake_ang[:,1,0]=50.0\n"
        "  eng.get_body_ang_vel=lambda cid:fake_ang\n"
        "  e._update_reward();before_r=e._reward_buf.clone();e._update_done()\n"
        "  assert (e._done_buf==1).all() and (e._reset_reason==14).all(), (int((e._done_buf==1).sum()), int((e._reset_reason==14).sum()))\n"
        "  torch.testing.assert_close(e._reward_buf,before_r-100.0,atol=2e-4,rtol=1e-5)\n"
        "  # Test 3: kick tick & kick+1 exempt!\n"
        "  e._final.last_kick.fill_(20);e._update_done()\n"
        "  assert not (e._reset_reason==14).any()\n"
        "  e._final.last_kick.fill_(19);e._update_done()\n"
        "  assert not (e._reset_reason==14).any()\n"
        "  # Test 4: spawn grace ticks <= 5 exempt on pushed/plus!\n"
        "  e._time_buf.fill_(5/30);e._final.last_kick.fill_(-1);e._update_done()\n"
        "  assert not (e._reset_reason[e._final.pushed | e._final.plus]==14).any()\n"
        "  eng.get_body_ang_vel=saved_ang_fn\n"
        "  from resume import override_actor_learning_rate\n"
        "  lr_res=override_actor_learning_rate(agent, 4.5e-6)\n"
        "  assert abs(agent._actor_optimizer._optimizer.param_groups[0]['lr']-4.5e-6)<1e-12\n"
        "  tests['loco_v2']=dict(cap=e._direct_cap,scale=e._direct_scale,idle_rows=int(e._idle_rows),idle_minus=int(e._final.minus.sum()),hard_vel_all_2048_exact_minus100=True,kick_and_grace_exempt=True,lr_override=lr_res)\n",
    )

    for f in (pkg / 'pipeline').glob('*.py'):
        py_compile.compile(str(f), doraise=True)

    shutil.copy2(ckpt_local, SHARED / 'loco/resume.zip')
    # Build return240-contract.json strictly verifying engine_config identical and agent_config differing ONLY in actor LR!
    contract = {}
    with zipfile.ZipFile(ckpt_local) as z:
        for name in ('engine_config.yaml', 'env_config.yaml', 'agent_config.yaml'):
            old = yaml.safe_load(z.read(name).decode().replace('/workspace/mimickit_trial', '/workspace/mimickit_loco240'))
            new = yaml.safe_load((pkg / 'prepared' / name).read_text(encoding='utf-8'))
            if name == 'engine_config.yaml':
                assert old == new, 'engine_config.yaml mismatch vs checkpoint'
            elif name == 'agent_config.yaml':
                old_cmp = json.loads(json.dumps(old))
                old_cmp['actor_optimizer']['learning_rate'] = ACTOR_LR_V2
                assert old_cmp == new, 'agent_config.yaml unexpected diff vs checkpoint'
            digest_fn = lambda v: hashlib.sha256(json.dumps(v, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
            contract[name] = dict(old=digest_fn(old), new=digest_fn(new))
    (pkg / 'prepared/return240-contract.json').write_text(json.dumps(contract, indent=2), encoding='utf-8')
    src_zip = STAGE_DIR / 'source.zip'
    digest = prep.pack_source(pkg, src_zip)

    plan = json.loads((SHARED / 'loco/plan.json').read_text(encoding='utf-8'))
    plan.update(
        launch_suffix='_loco240_v2_antistomp_hardvel_lr45_2048',
        actor_lr=ACTOR_LR_V2,
        checkpoint=dict(
            key=v1['key'],
            bytes=v1['bytes'],
            sha256=v1['sha256'],
            local=str(ckpt_local),
            previous_run=v1['previous_run'],
        ),
        source=dict(
            local=str(src_zip),
            sha256=digest,
            key=f'mimickit/shared240_20261207/loco_v2_{digest[:12]}.zip',
        ),
        direct_speed_stomp=env['perturbed_motion']['direct_speed_stomp'],
        loco_hard_velocity_termination=env['perturbed_motion']['loco_hard_velocity_termination'],
    )
    (SHARED / 'loco/plan.json').write_text(json.dumps(plan, indent=2), encoding='utf-8')
    print('LOCO V2 prepared! source sha =', digest, flush=True)


def stage_and_preflight():
    set_both_leases(1200)
    p = json.loads((SHARED / 'loco/plan.json').read_text(encoding='utf-8'))
    pkg = SHARED / 'loco/package'

    # Pack ONLY the small changed overlay files (~80 KB) instead of pushing 37 MB over home uplink!
    overlay_zip = STAGE_DIR / 'v2_overlay.zip'
    changed_rel = [
        'pipeline/loco_speed_stomp.py',
        'pipeline/perturbed_omni.py',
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
    overlay_sha = sha(overlay_zip)
    print(f'SCP tiny Loco V2 overlay ({overlay_zip.stat().st_size/1024:.1f} KB, sha={overlay_sha[:12]}) to pod...', flush=True)
    op.cloud.rp.scp(op.cloud.state()['connection'], overlay_zip, '/workspace/mimickit_loco240/v2_overlay.zip', timeout=60)

    # Apply overlay on pod, verify EVERY file in source-inventory.json, pack & upload source.zip to S3 from pod's fast uplink, and pull V1 final resume.zip from S3!
    r = p['root']
    code = f"""
import json, zipfile, hashlib, boto3, os, shutil
from pathlib import Path
p = {p!r}
r = Path(p['root'])
ov = r / 'v2_overlay.zip'
assert hashlib.sha256(ov.read_bytes()).hexdigest() == {overlay_sha!r}
with zipfile.ZipFile(ov) as z:
    assert z.testzip() is None
    z.extractall(r)
ov.unlink()
inv = json.loads((r / 'source-inventory.json').read_text())
for name, digest in inv.items():
    assert hashlib.sha256((r / name).read_bytes()).hexdigest() == digest, ('inventory mismatch', name)
# Pack full verified source.zip on pod and upload to S3 with independent readback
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
(r/'runtime_control.json').write_text(json.dumps(dict(
    pod_id=private['pod_id'], hard_stop_unix=4102444800,
    until_stopped=True, retain_allocation=True, shared_gpu=True)))
client = boto3.client('s3', **private['s3'])
s3_key = f"mimickit/shared240_20261207/loco_v2_{{src_sha[:12]}}.zip"
client.upload_file(str(src_zip), 'aj7d2jzwuq', s3_key)
body = client.get_object(Bucket='aj7d2jzwuq', Key=s3_key)['Body']
h = hashlib.sha256()
for chunk in iter(lambda: body.read(1048576), b''): h.update(chunk)
body.close()
assert h.hexdigest() == src_sha, 'S3 source readback mismatch'
# Download & verify V1 final checkpoint from S3
item = p['checkpoint']
res_file = r / 'resume.zip'
client.download_file('aj7d2jzwuq', item['key'], str(res_file))
assert hashlib.sha256(res_file.read_bytes()).hexdigest() == item['sha256'], 'resume sha mismatch'
with zipfile.ZipFile(res_file) as z:
    assert z.testzip() is None
p['source']['sha256'] = src_sha
p['source']['key'] = s3_key
(r/'download-plan.json').write_text(json.dumps(p))
print('STAGE_LOCO_V2_OK', s3_key, src_sha[:12])
"""
    print(op.remote_py(code, timeout=300), flush=True)

    # Run full 2048-world GPU preflight synchronously (polls until done, ~60-90s)
    op.preflight('loco')
    deadline = time.time() + 300
    while time.time() < deadline:
        time.sleep(8)
        res = op.poll_preflight('loco')
        if res['done']:
            assert res['passed'], f'Loco V2 preflight FAILED: {res}'
            print('LOCO V2 FULL 2048-WORLD GPU PREFLIGHT PASSED!', flush=True)
            return
        assert res['alive'], f'Loco V2 preflight exited without result: {res["tail"]}'
    raise TimeoutError('Loco V2 preflight timed out')


def launch():
    set_both_leases(1200)
    p = json.loads((SHARED / 'loco/plan.json').read_text(encoding='utf-8'))
    r = p['root']
    pre = json.loads(op.remote_py(f"from pathlib import Path; print((Path({r!r})/'preflight.json').read_text())"))
    assert pre['passed'] and pre['worlds'] == p['worlds']
    op.save('loco', 'preflight.json', pre)

    hist_dir = STAGE_DIR / 'replaced'
    hist_dir.mkdir(parents=True, exist_ok=True)
    for nm in ('active_run.json', 'observer.json', 'production-verified.json', 'replayer-verified.json'):
        f = SHARED / 'loco' / nm
        if f.exists():
            shutil.copy2(f, hist_dir / nm)
            f.unlink()

    name = time.strftime('%Y%m%d_%H%M%S') + p['launch_suffix']
    args = [
        r + '/venv/bin/python', '-u', r + '/pipeline/train.py',
        '--name', name, '--seconds', '86400', '--worlds', str(p['worlds']),
        '--control-mode', 'vel', '--absolute-walk', '--equipment-omni', r + '/prepared',
        '--evaluate', '--output-interval', '100', '--replay-rows', '20',
        '--resume', r + '/resume.zip', '--resume-perturbed-motion',
        '--actor-lr', str(p['actor_lr']),
    ]
    code = f"""
import subprocess, json, hashlib, time
from pathlib import Path
r = Path({r!r})
p = json.loads((r/'download-plan.json').read_text())
assert hashlib.sha256((r/'resume.zip').read_bytes()).hexdigest() == p['checkpoint']['sha256']
assert (r/'runtime-freeze.txt').is_file()
for nm, dg in json.loads((r/'source-inventory.json').read_text()).items():
    assert hashlib.sha256((r/nm).read_bytes()).hexdigest() == dg, nm
with (r/({name!r}+'.log')).open('ab') as log:
    child = subprocess.Popen({args!r}, cwd=r, stdin=subprocess.DEVNULL, stdout=log, stderr=log, start_new_session=True)
receipt = dict(run={name!r}, pid=child.pid, root=str(r), pod={op.POD_ID!r}, launched_unix=time.time(), shared_gpu=True, retain_allocation=True, actor_lr={p['actor_lr']})
(r/({name!r}+'-launch.json')).write_text(json.dumps(receipt))
print(json.dumps(receipt))
"""
    rec = json.loads(op.remote_py(code, timeout=60))
    op.save('loco', 'active_run.json', rec)
    print('LAUNCHED LOCO V2:', json.dumps(rec), flush=True)

    # Update active-pair.json so shared_pair_guard tracks new Loco V2 PID + untouched Get-Up PID!
    rows = [json.loads((SHARED / k / 'active_run.json').read_text()) for k in ('loco', 'getup')]
    op.remote_py(f"""
from pathlib import Path
Path('/workspace/training-watchdog/active-pair.json').write_text({json.dumps(dict(trainers=rows))!r})
print('PAIR_MANIFEST_UPDATED', {[x['pid'] for x in rows]})
""", use_venv=False)


def verify():
    op.verify()
    release_both_leases()
    print('LOCO V2 + UNTOUCHED GET-UP BOTH VERIFIED LIVE; ALL LEASES RELEASED!', flush=True)


if __name__ == '__main__':
    globals()[sys.argv[1]]()
