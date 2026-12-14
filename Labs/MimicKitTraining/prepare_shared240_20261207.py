"""Prepare 2026-12-07 Shared240 getup & loco continuation packages.

Get-up (resuming getup_checkpoint_0170713.zip, 240 Hz, 1024 worlds):
  - Hard termination + soft pre-threshold shaping: foot never above pelvis in pelvis referential
  - Hard termination + soft shaping: pelvis upward origin velocity cap (2.2937 m/s = authored*1.10, soft 1.50 m/s)
  - Efficient anti-stuck recovery on weird rotations: upper_half_prob 0.70, low_head 60/75 ticks,
    horizon 120 ticks with timeout treated as FAIL (-100) while preserving bounded running cost

Locomotion (resuming loco240_checkpoint_0342640.zip, 240 Hz, 2048 worlds):
  - Harsh direct post-gate excess-speed penalty (all cohorts, per-motion 240Hz authored caps for
    EE pelvis-relative linear speed, all-15-body angular speed, and pelvis linear speed)
  - Direct post-gate idle-stomping penalty (foot collider lift, vertical speed, horizontal shuffle,
    with smooth balance-step recovery gate after pushes/drops)
  - Tighter idle foot vertical position leeway (0.05 -> 0.015 m), keeping 0.10 m horizontal stance leeway
  - Combined direct cost strictly bounded in [0, 0.85) -> zero early-suicide loophole
"""
import hashlib
import json
import py_compile
import shutil
import zipfile
from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parents[2]
SHARED = ROOT / 'Saved/MimicKitShared240'
LABS = ROOT / 'Labs/MimicKitTraining'
SCRATCH = Path(r'C:\Users\singerie\.gemini\antigravity\brain\6d5f3791-f272-4fcd-84c0-76bc1cf0126d\scratch')

GETUP_CKPT = ROOT / r'Checkpoints\training_latest_20261114\getup_checkpoint_0170713.zip'
GETUP_CKPT_KEY = 'mimickit/pipeline_20261014/runs/20261111_151829_getup240_bounded_cost_init_1024/checkpoint_0170713.zip'
GETUP_CKPT_SHA = '7b4f38f990c9d4559e2a720c4cf83e71a8976efbe0e3b34c9075dd58183aba46'

LOCO_CKPT = ROOT / r'Checkpoints\training_latest_20261119\loco240_checkpoint_0342640.zip'
LOCO_CKPT_KEY = 'mimickit/pipeline_20261014/runs/20261111_142005_loco240_current_objectives_2048/checkpoint_0342640.zip'
LOCO_CKPT_SHA = '78c94bc5abab3c1b60be363be9e5d73e327cd3a99d33ef42f27f80344e6ca636'


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def canonical(value) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def edit_once(path: Path, old: str, new: str):
    text = path.read_text(encoding='utf-8').replace('\r\n', '\n')
    old_n = old.replace('\r\n', '\n')
    new_n = new.replace('\r\n', '\n')
    count = text.count(old_n)
    assert count == 1, f'{path.name}: expected 1 match for {old_n[:80]!r}, got {count}'
    path.write_text(text.replace(old_n, new_n, 1), encoding='utf-8', newline='\n')


def archive_previous(kind: str, stage_dir: Path):
    s = SHARED / kind
    before = stage_dir / 'before'
    if before.exists():
        return
    before.mkdir(parents=True)
    for name in ('plan.json', 'active_run.json', 'observer.json', 'production-verified.json', 'replayer-verified.json', 'preflight.json'):
        if (s / name).exists():
            shutil.copy2(s / name, before / name)
    # Also ensure pristine backup of Nov 11 package exists once
    bak = s / 'package-20261111-backup'
    if not bak.exists():
        shutil.copytree(s / 'package', bak, ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))


def restore_from_backup(kind: str):
    s = SHARED / kind
    bak = s / 'package-20261111-backup'
    pkg = s / 'package'
    if bak.exists():
        if pkg.exists():
            shutil.rmtree(pkg)
        shutil.copytree(bak, pkg, ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))


def build_contract(pkg: Path, ckpt: Path, remote_root: str):
    contract = {}
    with zipfile.ZipFile(ckpt) as z:
        assert z.testzip() is None
        for n in ('engine', 'env', 'agent'):
            name = n + '_config.yaml'
            old = yaml.safe_load(z.read(name).decode().replace('/workspace/mimickit_trial', remote_root))
            new = yaml.safe_load((pkg / 'prepared' / name).read_text(encoding='utf-8'))
            if n == 'agent':
                assert old == new, f'{name} mismatch vs checkpoint'
            contract[name] = {'old': canonical(old), 'new': canonical(new)}
    (pkg / 'prepared/return240-contract.json').write_text(json.dumps(contract, indent=2), encoding='utf-8')


def pack_source(pkg: Path, out_zip: Path):
    inv = {
        f.relative_to(pkg).as_posix(): sha(f)
        for f in pkg.rglob('*')
        if f.is_file() and '__pycache__' not in f.parts and f.name != 'source-inventory.json'
    }
    (pkg / 'source-inventory.json').write_text(json.dumps(inv, indent=2), encoding='utf-8')
    with zipfile.ZipFile(out_zip, 'w', zipfile.ZIP_DEFLATED) as z:
        for name in [*inv, 'source-inventory.json']:
            z.write(pkg / name, name)
    return sha(out_zip)


def prepare_getup():
    assert sha(GETUP_CKPT) == GETUP_CKPT_SHA
    stage_dir = SHARED / 'getup/stage-20261207'
    stage_dir.mkdir(parents=True, exist_ok=True)
    archive_previous('getup', stage_dir)
    restore_from_backup('getup')

    pkg = SHARED / 'getup/package'
    shutil.copy2(LABS / 'getup_foot_above_pelvis.py', pkg / 'pipeline/getup_foot_above_pelvis.py')
    shutil.copy2(LABS / 'getup_pelvis_upward.py', pkg / 'pipeline/getup_pelvis_upward.py')

    # 1. Patch getup perturbed_omni.py
    po = pkg / 'pipeline/perturbed_omni.py'
    edit_once(
        po,
        "from thigh_twist import thigh_twist_radians, thigh_twist_cost\n",
        "from thigh_twist import thigh_twist_radians, thigh_twist_cost\n"
        "from getup_foot_above_pelvis import foot_pelvis_z, foot_above_pelvis_cost, foot_above_pelvis_failure\n"
        "from getup_pelvis_upward import pelvis_origin_vel_z, getup_pelvis_upward_cost, pelvis_upward_speed_failure\n",
    )
    edit_once(
        po,
        "        self._lateral_limits = cfg.get('getup_lateral_termination')\n"
        "        self._lateral_initial = torch.zeros((self.get_num_envs(), 2), device=self._device)\n"
        "        self._lateral_ids = [self._kin_char_model.get_body_names().index(n) for n in ('pelvis','right_thigh','right_shin','right_foot','left_thigh','left_shin','left_foot')] if self._lateral_limits else None\n",
        "        self._lateral_limits = cfg.get('getup_lateral_termination')\n"
        "        self._lateral_initial = torch.zeros((self.get_num_envs(), 2), device=self._device)\n"
        "        self._lateral_ids = [self._kin_char_model.get_body_names().index(n) for n in ('pelvis','right_thigh','right_shin','right_foot','left_thigh','left_shin','left_foot')] if self._lateral_limits else None\n"
        "        self._foot_above_cfg = cfg.get('getup_foot_above_pelvis')\n"
        "        self._foot_above_enabled = self._foot_above_cfg is not None\n"
        "        self._foot_above_initial = torch.zeros((self.get_num_envs(), 2), device=self._device)\n"
        "        if self._foot_above_enabled:\n"
        "            _fn = self._kin_char_model.get_body_names()\n"
        "            self._foot_above_ids = [_fn.index(n) for n in ('pelvis', 'right_foot', 'left_foot')]\n"
        "            self._foot_above_soft_limit = float(self._foot_above_cfg['soft_limit_m'])\n"
        "            self._foot_above_weight = float(self._foot_above_cfg['weight'])\n"
        "        self._pelvis_upward_cfg = cfg.get('getup_pelvis_upward_speed')\n"
        "        self._pelvis_upward_enabled = self._pelvis_upward_cfg is not None\n"
        "        if self._pelvis_upward_enabled:\n"
        "            self._pelvis_upward_cap = float(self._pelvis_upward_cfg['limit_m_s'])\n"
        "            self._pelvis_upward_soft_limit = float(self._pelvis_upward_cfg['soft_limit_m_s'])\n"
        "            self._pelvis_upward_weight = float(self._pelvis_upward_cfg['weight'])\n",
    )
    edit_once(
        po,
        "        self._outcome_ends = torch.zeros(n, device=self._device, dtype=torch.long)\n"
        "        self._outcome_failures = torch.zeros_like(self._outcome_ends)\n"
        "        self._outcome_head_resets = torch.zeros_like(self._outcome_ends)\n",
        "        self._outcome_ends = torch.zeros(n, device=self._device, dtype=torch.long)\n"
        "        self._outcome_failures = torch.zeros_like(self._outcome_ends)\n"
        "        self._outcome_head_resets = torch.zeros_like(self._outcome_ends)\n"
        "        self._outcome_foot_above = torch.zeros_like(self._outcome_ends)\n"
        "        self._outcome_pelvis_up = torch.zeros_like(self._outcome_ends)\n"
        "        self._outcome_timeout_fail = torch.zeros_like(self._outcome_ends)\n"
        "        self._outcome_ee_fail = torch.zeros_like(self._outcome_ends)\n",
    )
    edit_once(
        po,
        "        if self._thigh_twist_enabled:\n"
        "            self.loss_term_names = (*self.loss_term_names, 'thigh_twist_excess')\n"
        "            self.loss_weights['thigh_twist_excess'] = self._thigh_twist_weight\n",
        "        if self._thigh_twist_enabled:\n"
        "            self.loss_term_names = (*self.loss_term_names, 'thigh_twist_excess')\n"
        "            self.loss_weights['thigh_twist_excess'] = self._thigh_twist_weight\n"
        "        if self._foot_above_enabled:\n"
        "            self.loss_term_names = (*self.loss_term_names, 'foot_above_pelvis_excess')\n"
        "            self.loss_weights['foot_above_pelvis_excess'] = self._foot_above_weight\n"
        "        if self._pelvis_upward_enabled:\n"
        "            self.loss_term_names = (*self.loss_term_names, 'pelvis_upward_speed_excess')\n"
        "            self.loss_weights['pelvis_upward_speed_excess'] = self._pelvis_upward_weight\n",
    )
    edit_once(
        po,
        "        if self._lateral_limits:\n"
        "            from getup_lateral import lateral_measures\n"
        "            measures = lateral_measures(self._engine.get_body_pos(char), self._engine.get_body_rot(char), self._lateral_ids)\n"
        "            self._lateral_initial[env_ids] = torch.stack(measures, dim=-1)[env_ids]\n",
        "        if self._lateral_limits:\n"
        "            from getup_lateral import lateral_measures\n"
        "            measures = lateral_measures(self._engine.get_body_pos(char), self._engine.get_body_rot(char), self._lateral_ids)\n"
        "            self._lateral_initial[env_ids] = torch.stack(measures, dim=-1)[env_ids]\n"
        "        if self._foot_above_enabled:\n"
        "            fz0 = foot_pelvis_z(self._engine.get_body_pos(char), self._engine.get_body_rot(char), self._foot_above_ids)\n"
        "            self._foot_above_initial[env_ids] = fz0[env_ids]\n",
    )
    edit_once(
        po,
        "        if self._thigh_twist_enabled:\n"
        "            angles = thigh_twist_radians(rot[:, self._thigh_twist_pelvis], rot[:, self._thigh_twist_ids],\n"
        "                                        self._thigh_twist_neutral, self._thigh_twist_axis)\n"
        "            raw = thigh_twist_cost(angles, self._thigh_twist_limit)\n"
        "            cost = torch.where(self._recovery_rows, raw*self._thigh_twist_weight, 0.)\n"
        "            terms = torch.cat((terms, cost[:, None]), -1)\n"
        "        return terms\n",
        "        if self._thigh_twist_enabled:\n"
        "            angles = thigh_twist_radians(rot[:, self._thigh_twist_pelvis], rot[:, self._thigh_twist_ids],\n"
        "                                        self._thigh_twist_neutral, self._thigh_twist_axis)\n"
        "            raw = thigh_twist_cost(angles, self._thigh_twist_limit)\n"
        "            cost = torch.where(self._recovery_rows, raw*self._thigh_twist_weight, 0.)\n"
        "            terms = torch.cat((terms, cost[:, None]), -1)\n"
        "        if self._foot_above_enabled:\n"
        "            fz = foot_pelvis_z(pos, rot, self._foot_above_ids)\n"
        "            raw = foot_above_pelvis_cost(fz, self._foot_above_soft_limit)\n"
        "            cost = torch.where(self._recovery_rows, raw*self._foot_above_weight, 0.)\n"
        "            terms = torch.cat((terms, cost[:, None]), -1)\n"
        "        if self._pelvis_upward_enabled:\n"
        "            raw = getup_pelvis_upward_cost(vel[:, 0], self._pelvis_upward_soft_limit)\n"
        "            cost = torch.where(self._perturbed_getup, raw*self._pelvis_upward_weight, 0.)\n"
        "            terms = torch.cat((terms, cost[:, None]), -1)\n"
        "        return terms\n",
    )
    edit_once(
        po,
        "            if self._thigh_twist_enabled:\n"
        "                cost += self.loss_terms[rows, self.loss_term_names.index('thigh_twist_excess')]\n",
        "            if self._thigh_twist_enabled:\n"
        "                cost += self.loss_terms[rows, self.loss_term_names.index('thigh_twist_excess')]\n"
        "            if self._foot_above_enabled:\n"
        "                cost += self.loss_terms[rows, self.loss_term_names.index('foot_above_pelvis_excess')]\n"
        "            if self._pelvis_upward_enabled:\n"
        "                cost += self.loss_terms[rows, self.loss_term_names.index('pelvis_upward_speed_excess')]\n",
    )
    edit_once(
        po,
        "    def getup_ee_speeds(self):\n"
        "        from getup_ee_speed import relative_ee_speeds\n"
        "        char = self._get_char_id(); ids = self._ee_speed_ids\n"
        "        return relative_ee_speeds(self._engine.get_body_pos(char)[:, ids],\n"
        "            self._engine.get_body_rot(char)[:, ids], self._engine.get_body_vel(char)[:, ids],\n"
        "            self._engine.get_body_ang_vel(char)[:, ids], self._body_com[:, ids])\n",
        "    def getup_ee_speeds(self):\n"
        "        from getup_ee_speed import relative_ee_speeds\n"
        "        char = self._get_char_id(); ids = self._ee_speed_ids\n"
        "        return relative_ee_speeds(self._engine.get_body_pos(char)[:, ids],\n"
        "            self._engine.get_body_rot(char)[:, ids], self._engine.get_body_vel(char)[:, ids],\n"
        "            self._engine.get_body_ang_vel(char)[:, ids], self._body_com[:, ids])\n\n"
        "    def getup_pelvis_upward_vel(self):\n"
        "        char = self._get_char_id()\n"
        "        return pelvis_origin_vel_z(self._engine.get_body_rot(char)[:, 0],\n"
        "            self._engine.get_body_vel(char)[:, 0], self._engine.get_body_ang_vel(char)[:, 0],\n"
        "            self._body_com[:, 0])\n",
    )
    edit_once(
        po,
        "        lateral_failed = torch.zeros_like(failed)\n"
        "        if self._lateral_limits:\n"
        "            from getup_lateral import lateral_failure\n"
        "            char = self._get_char_id()\n"
        "            lateral_failed = lateral_failure(self._engine.get_body_pos(char), self._engine.get_body_rot(char),\n"
        "                self._lateral_ids, self._recovery_rows, ticks, self._lateral_limits, self._lateral_initial)\n"
        "            failed |= lateral_failed\n"
        "            # Ordinary recoveries retain their original done path, plus this new failure.\n"
        "            self._done_buf.copy_(torch.where(lateral_failed, DoneFlags.FAIL.value, self._done_buf))\n"
        "        flags = torch.where(failed, DoneFlags.FAIL.value, flags)\n"
        "        self._done_buf.copy_(torch.where(self._perturbed_rows, flags, self._done_buf).to(self._done_buf.dtype))\n"
        "        self._reset_reason.copy_(torch.where(self._perturbed_rows,\n"
        "            torch.where(failed, 1, torch.where(head_reset, 2, torch.where(ended, 3, 0))), 0))\n"
        "        # Distinct replay reason for normal AND perturbed rows; FAIL takes\n"
        "        # precedence over simultaneous success and uses the existing penalty once.\n"
        "        self._reset_reason.copy_(torch.where(ee_failed, 5, self._reset_reason))\n"
        "        self._reset_reason.copy_(torch.where(head_speed_failed,\n"
        "            torch.where(ee_failed, 7, 6), self._reset_reason))\n",
        "        lateral_failed = torch.zeros_like(failed)\n"
        "        if self._lateral_limits:\n"
        "            from getup_lateral import lateral_failure\n"
        "            char = self._get_char_id()\n"
        "            lateral_failed = lateral_failure(self._engine.get_body_pos(char), self._engine.get_body_rot(char),\n"
        "                self._lateral_ids, self._recovery_rows, ticks, self._lateral_limits, self._lateral_initial)\n"
        "            failed |= lateral_failed\n"
        "            # Ordinary recoveries retain their original done path, plus this new failure.\n"
        "            self._done_buf.copy_(torch.where(lateral_failed, DoneFlags.FAIL.value, self._done_buf))\n"
        "        foot_above_failed = torch.zeros_like(failed)\n"
        "        if self._foot_above_enabled:\n"
        "            char = self._get_char_id()\n"
        "            foot_above_failed = foot_above_pelvis_failure(\n"
        "                self._engine.get_body_pos(char), self._engine.get_body_rot(char),\n"
        "                self._foot_above_ids, self._recovery_rows, ticks, self._foot_above_cfg, self._foot_above_initial)\n"
        "            failed |= foot_above_failed\n"
        "            self._done_buf.copy_(torch.where(foot_above_failed, DoneFlags.FAIL.value, self._done_buf))\n"
        "        pelvis_up_failed = torch.zeros_like(failed)\n"
        "        if self._pelvis_upward_enabled:\n"
        "            pelvis_up_failed = pelvis_upward_speed_failure(\n"
        "                self.getup_pelvis_upward_vel(), self._pelvis_upward_cap, self._recovery_rows, ticks)\n"
        "            failed |= pelvis_up_failed\n"
        "            self._done_buf.copy_(torch.where(pelvis_up_failed, DoneFlags.FAIL.value, self._done_buf))\n"
        "        timeout_failed = torch.zeros_like(failed)\n"
        "        if self._perturb_cfg.get('getup_timeout_is_failure', False):\n"
        "            timeout_failed = self._perturbed_getup & ended & ~head_reset\n"
        "            failed |= timeout_failed\n"
        "        flags = torch.where(failed, DoneFlags.FAIL.value, flags)\n"
        "        self._done_buf.copy_(torch.where(self._perturbed_rows, flags, self._done_buf).to(self._done_buf.dtype))\n"
        "        self._reset_reason.copy_(torch.where(self._perturbed_rows,\n"
        "            torch.where(failed, 1, torch.where(head_reset, 2, torch.where(ended, 3, 0))), 0))\n"
        "        # Distinct replay reason for normal AND perturbed rows; FAIL takes\n"
        "        # precedence over simultaneous success and uses the existing penalty once.\n"
        "        combo = ee_failed.long() + 2 * foot_above_failed.long() + 4 * pelvis_up_failed.long()\n"
        "        combo_map = torch.tensor([0, 5, 8, 11, 9, 12, 10, 13], device=self._device, dtype=self._reset_reason.dtype)\n"
        "        self._reset_reason.copy_(torch.where(combo > 0, combo_map[combo], self._reset_reason))\n"
        "        self._reset_reason.copy_(torch.where(head_speed_failed,\n"
        "            torch.where(ee_failed, 7, 6), self._reset_reason))\n",
    )
    edit_once(
        po,
        "        if self._mode == EnvMode.TRAIN:\n"
        "            # Per-world counters only; reduce/copy to CPU at the logging cadence.\n"
        "            self._outcome_ends.add_(self._done_buf != DoneFlags.NULL.value)\n"
        "            self._outcome_failures.add_(self._done_buf == DoneFlags.FAIL.value)\n"
        "            self._outcome_head_resets.add_(head_reset & ~failed)\n",
        "        if self._mode == EnvMode.TRAIN:\n"
        "            # Per-world counters only; reduce/copy to CPU at the logging cadence.\n"
        "            self._outcome_ends.add_(self._done_buf != DoneFlags.NULL.value)\n"
        "            self._outcome_failures.add_(self._done_buf == DoneFlags.FAIL.value)\n"
        "            self._outcome_head_resets.add_(head_reset & ~failed)\n"
        "            self._outcome_foot_above.add_(foot_above_failed)\n"
        "            self._outcome_pelvis_up.add_(pelvis_up_failed)\n"
        "            self._outcome_timeout_fail.add_(timeout_failed)\n"
        "            self._outcome_ee_fail.add_(ee_failed)\n",
    )
    edit_once(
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
        "            self._outcome_foot_above[getup].sum(), self._outcome_pelvis_up[getup].sum(),\n"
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
    )
    edit_once(
        po,
        "        if self._lateral_limits and bool(self._recovery_rows[world]):\n"
        "            result['getup_lateral_termination'] = dict(self._lateral_limits,\n"
        "                initial_thigh_spread_degrees=float(self._lateral_initial[world, 0]),\n"
        "                initial_feet_separation_m=float(self._lateral_initial[world, 1]))\n",
        "        if self._lateral_limits and bool(self._recovery_rows[world]):\n"
        "            result['getup_lateral_termination'] = dict(self._lateral_limits,\n"
        "                initial_thigh_spread_degrees=float(self._lateral_initial[world, 0]),\n"
        "                initial_feet_separation_m=float(self._lateral_initial[world, 1]))\n"
        "        if self._foot_above_enabled and bool(self._recovery_rows[world]):\n"
        "            result['getup_foot_above_pelvis'] = dict(self._foot_above_cfg,\n"
        "                initial_foot_pelvis_z_m=self._foot_above_initial[world].cpu().tolist())\n"
        "        if self._pelvis_upward_enabled and bool(self._recovery_rows[world]):\n"
        "            result['getup_pelvis_upward_speed'] = dict(self._pelvis_upward_cfg)\n",
    )
    edit_once(
        po,
        "        if self._thigh_twist_enabled and bool(self._recovery_rows[world]):\n"
        "            result['thigh_twist_regularizer'] = dict(self._perturb_cfg['getup_thigh_twist_regularizer'])\n"
        "            if 'active_loss_terms' in result:\n"
        "                result['active_loss_terms'] += ['thigh_twist_excess']\n",
        "        if self._thigh_twist_enabled and bool(self._recovery_rows[world]):\n"
        "            result['thigh_twist_regularizer'] = dict(self._perturb_cfg['getup_thigh_twist_regularizer'])\n"
        "            if 'active_loss_terms' in result:\n"
        "                result['active_loss_terms'] += ['thigh_twist_excess']\n"
        "        if self._foot_above_enabled and bool(self._recovery_rows[world]):\n"
        "            if 'active_loss_terms' in result:\n"
        "                result['active_loss_terms'] += ['foot_above_pelvis_excess']\n"
        "        if self._pelvis_upward_enabled and bool(self._perturbed_getup[world]):\n"
        "            if 'active_loss_terms' in result:\n"
        "                result['active_loss_terms'] += ['pelvis_upward_speed_excess']\n",
    )

    # 2. Update getup env_config.yaml
    env_path = pkg / 'prepared/env_config.yaml'
    env = yaml.safe_load(env_path.read_text(encoding='utf-8'))
    cfg = env['perturbed_motion']
    cfg['getup_ticks'] = 120
    cfg['getup_timeout_is_failure'] = True
    cfg['getup_low_head_failure_tick'] = 60
    cfg['getup_plus_low_head_failure_tick'] = 75
    cfg['getup_upper_half_probability'] = 0.7
    cfg['getup_foot_above_pelvis'] = dict(
        limit_m=0.0,
        first_tick=12,
        no_growth_above_limit_from_init=True,
        soft_limit_m=-0.15,
        weight=200.0,
        axes='pelvis local +Z up (toward torso/head)',
        scope='all normal, perturbed, and perturbed+ recovery rows',
        authored_max_m=dict(front_right=-0.6117, front_left=-0.2924, back_right=-0.2159, back_left=-0.4613),
        failure_penalty='existing cohort failure penalty once',
    )
    cfg['getup_pelvis_upward_speed'] = dict(
        limit_m_s=2.29372,
        soft_limit_m_s=1.50,
        weight=25.0,
        authored_peak_m_s=dict(front=1.6131, back=2.0852),
        leeway_fraction=0.10,
        first_tick=1,
        velocity_point='pelvis body origin world +Z (not COM)',
        scope='hard cap on all recovery cohorts; soft cost on perturbed/perturbed+ get-ups',
        failure_penalty='existing cohort failure penalty once',
    )
    env_path.write_text(yaml.safe_dump(env, sort_keys=False), encoding='utf-8')

    # 3. Update getup preflight_shared240.py to validate our two new rules + timeout failure
    pre = pkg / 'pipeline/preflight_shared240.py'
    edit_once(
        pre,
        "  active=['position_mse','motion_prior','feet_target_velocity','feet_idle_local_rotation','pelvis_horizontal_speed_excess','thigh_twist_excess']\n",
        "  active=['position_mse','motion_prior','feet_target_velocity','feet_idle_local_rotation','pelvis_horizontal_speed_excess','thigh_twist_excess','foot_above_pelvis_excess','pelvis_upward_speed_excess']\n",
    )
    edit_once(
        pre,
        " if getattr(e,'_ee_speed_settings',None):\n"
        "  from getup_ee_speed import ee_speed_failure\n"
        "  e.reset();e._time_buf.fill_(1/30)\n"
        "  saved_speed=e.getup_ee_speeds\n"
        "  e.getup_ee_speeds=lambda:e._ee_speed_caps.expand(worlds,-1)+1\n"
        "  e._update_reward();before=e._reward_buf.clone();e._update_done()\n"
        "  assert (e._done_buf==1).all() and ((e._reset_reason==5)|(e._reset_reason==7)).all()\n"
        "  penalty=torch.where(e._perturbed_getup,float(e._perturb_cfg['getup_failure_penalty']),float(e._perturb_cfg['normal_getup_failure_penalty']))\n"
        "  torch.testing.assert_close(e._reward_buf,before-penalty,atol=2e-5,rtol=1e-6)\n"
        "  e.getup_ee_speeds=saved_speed\n"
        "  e.reset();e._time_buf.zero_();e._update_done();assert not (e._reset_reason==5).any()\n"
        "  tests['ee_speed']=dict(failure_all_cohorts=True,existing_penalty_exactly_once=True,tick0_exempt=True,settings=e._ee_speed_settings)\n",
        " if getattr(e,'_ee_speed_settings',None):\n"
        "  from getup_ee_speed import ee_speed_failure\n"
        "  e.reset();e._time_buf.fill_(1/30)\n"
        "  saved_speed=e.getup_ee_speeds\n"
        "  e.getup_ee_speeds=lambda:e._ee_speed_caps.expand(worlds,-1)+1\n"
        "  e._update_reward();before=e._reward_buf.clone();e._update_done()\n"
        "  assert (e._done_buf==1).all() and torch.isin(e._reset_reason, torch.tensor([5,7,11,12,13], device='cuda:0')).all()\n"
        "  penalty=torch.where(e._perturbed_getup,float(e._perturb_cfg['getup_failure_penalty']),float(e._perturb_cfg['normal_getup_failure_penalty']))\n"
        "  torch.testing.assert_close(e._reward_buf,before-penalty,atol=2e-5,rtol=1e-6)\n"
        "  e.getup_ee_speeds=saved_speed\n"
        "  e.reset();e._time_buf.zero_();e._update_done();assert not torch.isin(e._reset_reason, torch.tensor([5,7,11,12,13], device='cuda:0')).any()\n"
        "  tests['ee_speed']=dict(failure_all_cohorts=True,existing_penalty_exactly_once=True,tick0_exempt=True,settings=e._ee_speed_settings)\n"
        " if getattr(e,'_foot_above_enabled',False):\n"
        "  from getup_foot_above_pelvis import foot_pelvis_z, foot_above_pelvis_failure\n"
        "  e.reset()\n"
        "  fz0=foot_pelvis_z(eng.get_body_pos(0),eng.get_body_rot(0),e._foot_above_ids)\n"
        "  torch.testing.assert_close(e._foot_above_initial,fz0,rtol=0,atol=0)\n"
        "  # Forced foot-above-pelvis at tick 1 when init <= 0 -> FAIL with single -100 penalty\n"
        "  pos=eng.get_body_pos(0).clone();rot=eng.get_body_rot(0).clone()\n"
        "  rot.zero_();rot[:,:,3]=1.\n"
        "  pos[:,e._foot_above_ids[1],2]=pos[:,0,2]+0.25\n"
        "  pos[:,e._foot_above_ids[2],2]=pos[:,0,2]-0.50\n"
        "  init_low=torch.full((worlds,2),-0.5,device='cuda:0')\n"
        "  f1=foot_above_pelvis_failure(pos,rot,e._foot_above_ids,e._recovery_rows,torch.ones(worlds,device='cuda:0'),e._foot_above_cfg,init_low)\n"
        "  assert f1.all()\n"
        "  f0=foot_above_pelvis_failure(pos,rot,e._foot_above_ids,e._recovery_rows,torch.zeros(worlds,device='cuda:0'),e._foot_above_cfg,init_low)\n"
        "  assert not f0.any()\n"
        "  # Folded start init=+0.30 -> +0.25 at tick 1 passes (decreasing), +0.35 fails (growing), +0.25 at tick 12 fails\n"
        "  init_hi=torch.full((worlds,2),0.30,device='cuda:0')\n"
        "  assert not foot_above_pelvis_failure(pos,rot,e._foot_above_ids,e._recovery_rows,torch.ones(worlds,device='cuda:0'),e._foot_above_cfg,init_hi).any()\n"
        "  assert foot_above_pelvis_failure(pos,rot,e._foot_above_ids,e._recovery_rows,torch.full((worlds,),12,device='cuda:0'),e._foot_above_cfg,init_hi).all()\n"
        "  tests['foot_above_pelvis']=dict(strict_tick1_when_init_below_zero=True,folded_no_growth_and_tick12_cap=True,settings=e._foot_above_cfg)\n"
        " if getattr(e,'_pelvis_upward_enabled',False):\n"
        "  e.reset();e._time_buf.fill_(1/30)\n"
        "  saved_up=e.getup_pelvis_upward_vel\n"
        "  e.getup_pelvis_upward_vel=lambda:torch.full((worlds,),e._pelvis_upward_cap+0.5,device='cuda:0')\n"
        "  e._update_reward();before=e._reward_buf.clone();e._update_done()\n"
        "  assert (e._done_buf==1).all() and torch.isin(e._reset_reason, torch.tensor([9,10,12,13], device='cuda:0')).all()\n"
        "  penalty=torch.where(e._perturbed_getup,float(e._perturb_cfg['getup_failure_penalty']),float(e._perturb_cfg['normal_getup_failure_penalty']))\n"
        "  torch.testing.assert_close(e._reward_buf,before-penalty,atol=2e-5,rtol=1e-6)\n"
        "  e.getup_pelvis_upward_vel=saved_up\n"
        "  tests['pelvis_upward_speed']=dict(hard_cap_m_s=e._pelvis_upward_cap,soft_limit_m_s=e._pelvis_upward_soft_limit,penalty_once=True)\n",
    )
    edit_once(
        pre,
        "   assert torch.equal((e._reset_reason==5)|(e._reset_reason==7),expect)\n",
        "   assert torch.equal(torch.isin(e._reset_reason, torch.tensor([5,7,11,12,13], device='cuda:0')),expect)\n",
    )

    # Compile all pipeline python files
    for f in (pkg / 'pipeline').glob('*.py'):
        py_compile.compile(str(f), doraise=True)

    # Contract & source zip & plan.json
    shutil.copy2(GETUP_CKPT, SHARED / 'getup/resume.zip')
    build_contract(pkg, GETUP_CKPT, '/workspace/mimickit_getup240')
    src_zip = stage_dir / 'source.zip'
    digest = pack_source(pkg, src_zip)

    plan = json.loads((SHARED / 'getup/plan.json').read_text(encoding='utf-8'))
    plan.update(
        launch_suffix='_getup240_nofootabove_smoothup_1024',
        checkpoint=dict(
            key=GETUP_CKPT_KEY,
            bytes=GETUP_CKPT.stat().st_size,
            sha256=GETUP_CKPT_SHA,
            local=str(GETUP_CKPT),
            previous_run='20261111_151829_getup240_bounded_cost_init_1024',
        ),
        source_overlays=[],
        source=dict(
            local=str(src_zip),
            sha256=digest,
            key=f'mimickit/shared240_20261207/getup_{digest[:12]}.zip',
        ),
        foot_above_pelvis=cfg['getup_foot_above_pelvis'],
        pelvis_upward_speed=cfg['getup_pelvis_upward_speed'],
        anti_stuck=dict(getup_ticks=120, getup_timeout_is_failure=True,
                        low_head_tick=60, plus_low_head_tick=75, upper_half_prob=0.7),
    )
    (SHARED / 'getup/plan.json').write_text(json.dumps(plan, indent=2), encoding='utf-8')
    print('GETUP prepared: source sha =', digest)


def prepare_loco():
    assert sha(LOCO_CKPT) == LOCO_CKPT_SHA
    stage_dir = SHARED / 'loco/stage-20261207'
    stage_dir.mkdir(parents=True, exist_ok=True)
    archive_previous('loco', stage_dir)
    restore_from_backup('loco')

    pkg = SHARED / 'loco/package'
    shutil.copy2(LABS / 'loco_speed_stomp.py', pkg / 'pipeline/loco_speed_stomp.py')
    caps_src = SCRATCH / 'loco_speed_caps.json'
    assert caps_src.exists(), 'Run calibrate_new_objectives.py first'
    caps_dst = pkg / 'prepared/loco_speed_caps.json'
    shutil.copy2(caps_src, caps_dst)
    caps_sha = sha(caps_dst)

    # 1. Patch loco perturbed_omni.py
    po = pkg / 'pipeline/perturbed_omni.py'
    edit_once(
        po,
        "from walking_airborne import foot_box_bottoms, airborne_cost\n",
        "from walking_airborne import foot_box_bottoms, airborne_cost\n"
        "from loco_speed_stomp import excess_speed_raw, idle_stomp_raw, idle_stomp_gate, bounded_direct_pair\n",
    )
    edit_once(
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
        "        if self._direct_speed_stomp_enabled:\n"
        "            caps_path = Path(direct_cfg['caps_file'])\n"
        "            if hashlib.sha256(caps_path.read_bytes()).hexdigest() != direct_cfg['caps_sha256']:\n"
        "                raise ValueError('Loco speed caps checksum mismatch')\n"
        "            caps_data = json.loads(caps_path.read_text())\n"
        "            if caps_data['bodies'] != names:\n"
        "                raise ValueError('Loco speed caps body order mismatch')\n"
        "            self._speed_ee_ids = torch.tensor([names.index(b) for b in caps_data['ee_bodies']], dtype=torch.long, device=self._device)\n"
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
        "            self.loss_weights['idle_stomp_direct'] = 1.0\n",
    )
    edit_once(
        po,
        "        self._idle_extra_keep = torch.tensor([name == 'com2_velocity' or (self._idle_excessive_stepping and name in ('excessive_stepping', 'leg_reversal')) for name in self.loss_term_names[4:]], device=self._device)\n",
        "        self._idle_extra_keep = torch.tensor([name == 'com2_velocity' or (self._idle_excessive_stepping and name in ('excessive_stepping', 'leg_reversal')) or (self._direct_speed_stomp_enabled and name in ('excess_speed_direct', 'idle_stomp_direct')) for name in self.loss_term_names[4:]], device=self._device)\n",
    )
    edit_once(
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
        "                stomp_g = idle_stomp_gate(ticks, idle, self._perturbed_rows, self._final.minus, self._final.pushed, self._final.plus, self._final.last_kick, self._final.first_foot)\n"
        "            else:\n"
        "                spd_active = ticks >= 1\n"
        "                stomp_g = torch.where(idle & (ticks >= 1), torch.ones_like(self._time_buf), torch.zeros_like(self._time_buf))\n"
        "            raw_spd = torch.where(spd_active, raw_spd * self._direct_speed_mult, torch.zeros_like(raw_spd))\n"
        "            raw_stomp = idle_stomp_raw(bottoms, vel[:, ids], stomp_g) * self._direct_stomp_mult\n"
        "            c_spd, c_stomp = bounded_direct_pair(raw_spd, raw_stomp, self._direct_cap, self._direct_scale)\n"
        "            terms = torch.cat((terms, foot_terms, leg_cost[:, None], wobble[:, None], c_spd[:, None], c_stomp[:, None]), -1)\n"
        "        else:\n"
        "            terms = torch.cat((terms, foot_terms, leg_cost[:, None], wobble[:, None]), -1)\n"
        "        if self._idle_mse_com2_only:\n"
        "            # Four original MSEs plus explicitly enabled extras; all other idle terms zero.\n"
        "            terms[:, 4:] = torch.where(self._idle_mse_rows[:, None] & ~self._idle_extra_keep[None], 0., terms[:, 4:])\n"
        "        return terms\n",
    )
    edit_once(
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
        "                # Direct costs are subtracted post-gate, never included inside 1/(1+tracking_loss).\n"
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
        "            # Failure penalties and direct excess-speed/stomp costs must NOT be attenuated by com2 gate.\n"
        "            self._reward_buf.mul_(factor)\n"
        "            if self._direct_speed_stomp_enabled:\n"
        "                self._reward_buf.sub_(self.loss_terms[:, -2] + self.loss_terms[:, -1])\n",
    )
    edit_once(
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
        "                result['reward_definition'] = '1/(1+four original calibrated MSEs+COM2+excessive stepping+leg reversal) - direct(excess_speed, idle_stomp); existing terminal penalties unchanged'\n"
        "            if self._direct_speed_stomp_enabled:\n"
        "                result['active_loss_terms'].extend(['excess_speed_direct', 'idle_stomp_direct'])\n"
        "                result['post_gate_direct_reward_cost_terms'] = ['excess_speed_direct', 'idle_stomp_direct']\n",
    )
    edit_once(
        po,
        "        result['idle_wobble'] = self._perturb_cfg['idle_wobble']\n",
        "        result['idle_wobble'] = self._perturb_cfg['idle_wobble']\n"
        "        if self._direct_speed_stomp_enabled:\n"
        "            result['post_gate_direct_reward_cost_terms'] = ['excess_speed_direct', 'idle_stomp_direct']\n"
        "            result['direct_speed_stomp'] = dict(self._perturb_cfg['direct_speed_stomp'])\n",
    )
    edit_once(
        po,
        "        result['perturbed_curriculum'] = dict(self._perturb_cfg)\n",
        "        result['perturbed_curriculum'] = dict(self._perturb_cfg)\n"
        "        if self._direct_speed_stomp_enabled:\n"
        "            result['post_gate_direct_reward_cost_terms'] = ['excess_speed_direct', 'idle_stomp_direct']\n"
        "            result['direct_speed_stomp_definition'] = 'Post-COM2-gate direct bounded subtraction cap*(S+I)/(scale+S+I) with cap=0.85, scale=0.25; S=excess speed (EE linear, all-body angular, pelvis linear), I=gated idle foot lift/vertical/shuffle stomping'\n",
    )

    # 2. Update loco env_config.yaml
    env_path = pkg / 'prepared/env_config.yaml'
    env = yaml.safe_load(env_path.read_text(encoding='utf-8'))
    # Tighten idle leg vertical deadband from 5cm -> 1.5cm while preserving 10cm horizontal stance leeway
    env['position_mse_leeway']['leg_vertical_half_height_m'] = 0.015
    env['perturbed_motion']['direct_speed_stomp'] = dict(
        caps_file='/workspace/mimickit_loco240/prepared/loco_speed_caps.json',
        caps_sha256=caps_sha,
        cap=0.85,
        scale=0.25,
        speed_multiplier=1.0,
        stomp_multiplier=1.0,
        scope='excess_speed on all rows (skipping tick 0 and exact external kick tick); idle_stomp on all idle rows with smooth balance-recovery gate',
        anti_suicide='strictly < 0.85/tick; with gamma=0.99 and failure_penalty=100, worst infinite discounted cost 85 < 100',
    )
    env_path.write_text(yaml.safe_dump(env, sort_keys=False), encoding='utf-8')

    # 3. Update loco preflight_shared240.py to validate direct speed & stomp costs + CUDA graph parity
    pre = pkg / 'pipeline/preflight_shared240.py'
    edit_once(
        pre,
        "  tests['full_locomotion']=dict(idle_rows=int(e._idle_rows),perturbed_rows=int(e._perturbed_rows.sum()),motion_count=int(e._motion_lib.get_num_motions()),gaits=torch.unique(e._gaits[e._motion_ids]).tolist())\n",
        "  tests['full_locomotion']=dict(idle_rows=int(e._idle_rows),perturbed_rows=int(e._perturbed_rows.sum()),motion_count=int(e._motion_lib.get_num_motions()),gaits=torch.unique(e._gaits[e._motion_ids]).tolist())\n"
        "  assert e._direct_speed_stomp_enabled\n"
        "  e.reset();e._time_buf.fill_(1/30);e._update_reward()\n"
        "  d_spd=e.loss_terms[:,-2];d_stomp=e.loss_terms[:,-1]\n"
        "  assert (d_spd>=0).all() and (d_stomp>=0).all() and ((d_spd+d_stomp)<0.85).all()\n"
        "  moving=(e._gaits[e._motion_ids]!=-1)\n"
        "  assert (d_stomp[moving]==0).all()\n"
        "  tracking_only=e.loss_terms[:,:-2].sum(-1)\n"
        "  expect_r=torch.reciprocal(1.+tracking_only)*e._com2_reward_values[:,0]-(d_spd+d_stomp)\n"
        "  torch.testing.assert_close(e._reward_buf,expect_r,atol=1e-5,rtol=1e-5)\n"
        "  tests['direct_speed_stomp']=dict(cap=e._direct_cap,scale=e._direct_scale,moving_stomp_zero=True,post_gate_subtraction_exact=True,mean_speed_cost=float(d_spd.mean()),mean_idle_stomp_cost=float(d_stomp[~moving].mean()))\n",
    )

    for f in (pkg / 'pipeline').glob('*.py'):
        py_compile.compile(str(f), doraise=True)

    shutil.copy2(LOCO_CKPT, SHARED / 'loco/resume.zip')
    build_contract(pkg, LOCO_CKPT, '/workspace/mimickit_loco240')
    src_zip = stage_dir / 'source.zip'
    digest = pack_source(pkg, src_zip)

    plan = json.loads((SHARED / 'loco/plan.json').read_text(encoding='utf-8'))
    plan.update(
        launch_suffix='_loco240_harshspeed_idlestomp_2048',
        checkpoint=dict(
            key=LOCO_CKPT_KEY,
            bytes=LOCO_CKPT.stat().st_size,
            sha256=LOCO_CKPT_SHA,
            local=str(LOCO_CKPT),
            previous_run='20261111_142005_loco240_current_objectives_2048',
        ),
        source_overlays=[],
        source=dict(
            local=str(src_zip),
            sha256=digest,
            key=f'mimickit/shared240_20261207/loco_{digest[:12]}.zip',
        ),
        direct_speed_stomp=env['perturbed_motion']['direct_speed_stomp'],
    )
    (SHARED / 'loco/plan.json').write_text(json.dumps(plan, indent=2), encoding='utf-8')
    print('LOCO prepared: source sha =', digest)


if __name__ == '__main__':
    prepare_getup()
    prepare_loco()
