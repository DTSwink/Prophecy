"""Proactive Get-Up V3 upgrade — PROACTIVE ANTI-FREEZE TERM (`freeze_stall_excess`) + SWIFT V2:
  User requested a dedicated term preventing the robot from freezing on poses waiting passively
  for gravity to tumble him the right way, while staying swift and efficient for a real player.

  Get-Up V3 adds `freeze_stall_excess` (`getup_freeze_stall.py`, weight=25.0 inside bounded
  running cost `scale=3.0, cap=0.99` -> zero suicide loophole):
    - Active on perturbed/perturbed+ get-ups from tick 1 whenever head < 85% standing height.
    - Activity = max(head_vz+ / 0.50, pelvis_vz+ / 0.35, mean(||omega_body - omega_pelvis||) / 2.20).
    - Raw = clamp(1 - activity, 0)^2.
    - Catches BOTH freezing on the floor AND holding a rigid mannequin pose while passively tumbling!
    - Exact 0.0 whenever rising smoothly (>=0.50 m/s head or >=0.35 m/s pelvis) OR proactively
      articulating limbs/torso to right himself (>=2.2 rad/s relative angular speed) OR standing!
  Retains ALL V2 + V1 rules:
    - 1.0s / 1.2s low-head anti-stall fail (30/36 ticks), 1.8s hard max get-up (54 ticks, timeout=fail)
    - 2x stronger time urgency (`scale=3.0`, `cap=0.99`), brisk rise allowance (`soft_vz=1.85 m/s`)
    - Strict hard `-100` foot-above-pelvis ban (`0.0 m`) + hard `2.29372 m/s` upward launch cap
    - Adaptive KL LR [0.020, 0.050] (`init 4.5e-6`, `max 1.2e-5`, `grad_clip=1.0`).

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
STAGE_DIR = SHARED / 'getup/stage-v3-20261207'

sys.path.insert(0, str(LABS))
import operate_shared240_20261207 as op
import prepare_shared240_20261207 as prep
import upgrade_loco_v2_20261207 as v2
import upgrade_getup_v2_20261207 as gv2

ACTOR_LR_V3_INIT = 4.5e-6
ACTOR_GRAD_CLIP = 1.0


def stop_v2():
    v2.set_both_leases(1200)
    STAGE_DIR.mkdir(parents=True, exist_ok=True)
    active_getup = json.loads((SHARED / 'getup/active_run.json').read_text(encoding='utf-8'))
    active_loco = json.loads((SHARED / 'loco/active_run.json').read_text(encoding='utf-8'))
    run_name = active_getup['run']
    pid = active_getup['pid']
    loco_pid = active_loco['pid']
    print(f'Stopping getup V2 ({run_name}, pid={pid}) cleanly while keeping loco V6 pid={loco_pid} live...', flush=True)
    out = op.remote_py(f"""
import json, time
from pathlib import Path
r = Path('/workspace/mimickit_getup240/runs/{run_name}')
assert Path('/proc/{loco_pid}').exists(), 'loco must be alive'
if Path('/proc/{pid}').exists():
    (r / 'stop.request').write_text('Upgrading to Get-Up V3: proactive anti-freeze stall term')
    deadline = time.time() + 180
    while time.time() < deadline and Path('/proc/{pid}').exists():
        time.sleep(2)
assert not Path('/proc/{pid}').exists(), 'getup V2 did not exit within 180s'
assert Path('/proc/{loco_pid}').exists(), 'loco stopped unexpectedly!'
b = json.loads((r / 'backup_status.json').read_text())
fin = json.loads((r / 'finished.json').read_text()) if (r / 'finished.json').exists() else None
print(json.dumps(dict(backup=b, finished=fin, loco_alive=True)))
""", timeout=240, use_venv=False)
    info = json.loads(out)
    b = info['backup']
    print('Get-Up V2 stopped cleanly! Final S3 backup:', b['key'], 'sha=', b['sha256'][:12], flush=True)

    ckpt_local = STAGE_DIR / Path(b['key']).name
    c = op.cloud.s3()
    c.download_file(op.cloud.rp.VOLUME_ID, b['key'], str(ckpt_local))
    assert v2.sha(ckpt_local) == b['sha256']
    with zipfile.ZipFile(ckpt_local) as z:
        assert z.testzip() is None

    rec = dict(previous_run=run_name, key=b['key'], bytes=ckpt_local.stat().st_size,
               sha256=b['sha256'], local=str(ckpt_local), finished=info['finished'])
    (STAGE_DIR / 'v2_final_checkpoint.json').write_text(json.dumps(rec, indent=2), encoding='utf-8')
    print('Verified Get-Up V2 final checkpoint locally:', ckpt_local, flush=True)


def prepare():
    v2_rec = json.loads((STAGE_DIR / 'v2_final_checkpoint.json').read_text(encoding='utf-8'))
    ckpt_local = Path(v2_rec['local'])
    assert v2.sha(ckpt_local) == v2_rec['sha256']

    pkg = SHARED / 'getup/package'
    prep.prepare_getup()
    shutil.copy2(LABS / 'getup_freeze_stall.py', pkg / 'pipeline/getup_freeze_stall.py')

    # 1. Patch perturbed_omni.py to add freeze_stall_excess
    po = pkg / 'pipeline/perturbed_omni.py'
    prep.edit_once(
        po,
        "from getup_pelvis_upward import pelvis_origin_vel_z, getup_pelvis_upward_cost, pelvis_upward_speed_failure\n",
        "from getup_pelvis_upward import pelvis_origin_vel_z, getup_pelvis_upward_cost, pelvis_upward_speed_failure\n"
        "from getup_freeze_stall import getup_freeze_stall_cost\n",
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
        "        if self._freeze_stall_enabled:\n"
        "            self._freeze_stall_cfg = dict(freeze_cfg)\n"
        "            self._freeze_stall_weight = float(freeze_cfg['weight'])\n"
        "            self._freeze_stall_head_frac = float(freeze_cfg['head_frac'])\n"
        "            self._freeze_stall_hvz_ref = float(freeze_cfg['head_vz_ref'])\n"
        "            self._freeze_stall_pvz_ref = float(freeze_cfg['pelvis_vz_ref'])\n"
        "            self._freeze_stall_rel_ang_ref = float(freeze_cfg['rel_ang_ref'])\n"
        "            self.loss_term_names = (*self.loss_term_names, 'freeze_stall_excess')\n"
        "            self.loss_weights['freeze_stall_excess'] = self._freeze_stall_weight\n",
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
        "            raw = getup_freeze_stall_cost(\n"
        "                pos[:, self._head_id, 2], vel[:, self._head_id, 2], vel[:, 0, 2], ang,\n"
        "                self._idle_head_height[self._motion_ids], ticks, self._perturbed_getup,\n"
        "                self._freeze_stall_head_frac, self._freeze_stall_hvz_ref,\n"
        "                self._freeze_stall_pvz_ref, self._freeze_stall_rel_ang_ref)\n"
        "            cost = raw * self._freeze_stall_weight\n"
        "            terms = torch.cat((terms, cost[:, None]), -1)\n"
        "        return terms\n",
    )
    prep.edit_once(
        po,
        "            if self._pelvis_upward_enabled:\n"
        "                cost += self.loss_terms[rows, self.loss_term_names.index('pelvis_upward_speed_excess')]\n",
        "            if self._pelvis_upward_enabled:\n"
        "                cost += self.loss_terms[rows, self.loss_term_names.index('pelvis_upward_speed_excess')]\n"
        "            if self._freeze_stall_enabled:\n"
        "                cost += self.loss_terms[rows, self.loss_term_names.index('freeze_stall_excess')]\n",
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
        "            if 'active_loss_terms' in result:\n"
        "                result['active_loss_terms'] += ['freeze_stall_excess']\n",
    )

    # 2. Update getup env_config.yaml for V3 (V2 swiftness + proactive anti-freeze)
    env_path = pkg / 'prepared/env_config.yaml'
    env = yaml.safe_load(env_path.read_text(encoding='utf-8'))
    cfg = env['perturbed_motion']
    cfg['getup_ticks'] = 54
    cfg['getup_timeout_is_failure'] = True
    cfg['getup_low_head_failure_tick'] = 30
    cfg['getup_plus_low_head_failure_tick'] = 36
    cfg['getup_running_cost_scale'] = 3.0
    cfg['getup_pelvis_upward_speed']['soft_limit_m_s'] = 1.85
    cfg['getup_pelvis_upward_speed']['weight'] = 20.0
    cfg['getup_freeze_stall'] = dict(
        enabled=True,
        head_frac=0.85,
        head_vz_ref=0.50,
        pelvis_vz_ref=0.35,
        rel_ang_ref=2.20,
        weight=25.0,
        scope='perturbed & perturbed+ get-ups from tick 1 while head < 85% standing height; penalizes freezing on floor OR holding rigid pose while passively tumbling',
    )
    env_path.write_text(yaml.safe_dump(env, sort_keys=False), encoding='utf-8')

    # 3. Update agent_config.yaml: Actor LR 4.5e-6 + grad_clip 1.0
    ag_path = pkg / 'prepared/agent_config.yaml'
    ag = yaml.safe_load(ag_path.read_text(encoding='utf-8'))
    ag['actor_optimizer']['learning_rate'] = ACTOR_LR_V3_INIT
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

    # 5. Update getup preflight_shared240.py for scale=3.0 + freeze_stall_excess assertions!
    pre = pkg / 'pipeline/preflight_shared240.py'
    prep.edit_once(
        pre,
        "  active=['position_mse','motion_prior','feet_target_velocity','feet_idle_local_rotation','pelvis_horizontal_speed_excess','thigh_twist_excess','foot_above_pelvis_excess','pelvis_upward_speed_excess']\n",
        "  active=['position_mse','motion_prior','feet_target_velocity','feet_idle_local_rotation','pelvis_horizontal_speed_excess','thigh_twist_excess','foot_above_pelvis_excess','pelvis_upward_speed_excess','freeze_stall_excess']\n",
    )
    prep.edit_once(
        pre,
        "  assert e._getup_running_cost_cap==.99 and e._getup_running_cost_scale==10.\n"
        "  tests['historical_stage']=dict(position_weight=50,thigh_cost=True,ee_speed_failure=True,head_speed_failure=False,physics_hz=240,\n"
        "                                  reward_form='bounded_negative_cost',running_cost_cap=.99,running_cost_scale=10.)\n",
        "  assert e._getup_running_cost_cap==.99 and e._getup_running_cost_scale==3.0 and e._freeze_stall_enabled\n"
        "  from getup_freeze_stall import getup_freeze_stall_cost\n"
        "  # Unit assertions on GPU for proactive anti-freeze term!\n"
        "  hz_low=torch.full((4,),0.3,device='cuda:0');hz_hi=torch.full((4,),1.3,device='cuda:0')\n"
        "  stand_h=torch.full((4,),1.4,device='cuda:0');tk=torch.full((4,),5,dtype=torch.long,device='cuda:0');act_r=torch.ones(4,dtype=torch.bool,device='cuda:0')\n"
        "  z0=torch.zeros(4,device='cuda:0');a_zero=torch.zeros((4,15,3),device='cuda:0')\n"
        "  # 1) Frozen on floor -> raw == 1.0\n"
        "  assert torch.allclose(getup_freeze_stall_cost(hz_low,z0,z0,a_zero,stand_h,tk,act_r),torch.ones(4,device='cuda:0'))\n"
        "  # 2) Rigid passive tumble (all 15 bodies spinning rigidly at 5 rad/s) -> rel_ang == 0 -> raw == 1.0!\n"
        "  a_rigid=torch.full((4,15,3),5.0,device='cuda:0')\n"
        "  assert torch.allclose(getup_freeze_stall_cost(hz_low,z0,z0,a_rigid,stand_h,tk,act_r),torch.ones(4,device='cuda:0'))\n"
        "  # 3) Actively rising head_vz=0.6 m/s -> raw == 0.0\n"
        "  assert (getup_freeze_stall_cost(hz_low,torch.full((4,),0.6,device='cuda:0'),z0,a_zero,stand_h,tk,act_r)==0).all()\n"
        "  # 4) Proactively articulating limbs rel_ang=3.0 rad/s -> raw == 0.0\n"
        "  a_art=torch.zeros((4,15,3),device='cuda:0');a_art[:,1:,0]=3.0\n"
        "  assert (getup_freeze_stall_cost(hz_low,z0,z0,a_art,stand_h,tk,act_r)==0).all()\n"
        "  # 5) Standing head >= 85% -> raw == 0.0\n"
        "  assert (getup_freeze_stall_cost(hz_hi,z0,z0,a_zero,stand_h,tk,act_r)==0).all()\n"
        "  from resume import override_actor_learning_rate\n"
        "  lr_res=override_actor_learning_rate(agent, 4.5e-6)\n"
        "  tests['historical_stage']=dict(position_weight=50,thigh_cost=True,ee_speed_failure=True,head_speed_failure=False,physics_hz=240,\n"
        "                                  reward_form='bounded_negative_cost',running_cost_cap=.99,running_cost_scale=3.0,low_head_ticks=[30,36],max_ticks=54,soft_vz=1.85,freeze_stall_verified=True,lr_override=lr_res)\n",
    )
    prep.edit_once(pre, "bounded_negative_cost(cost50,.99,10.)", "bounded_negative_cost(cost50,.99,3.0)")
    prep.edit_once(pre, "bounded_negative_cost(cost10,.99,10.)", "bounded_negative_cost(cost10,.99,3.0)")
    prep.edit_once(pre, "bounded_negative_cost(samples,.99,10.)", "bounded_negative_cost(samples,.99,3.0)")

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
                old_cmp['actor_optimizer']['learning_rate'] = ACTOR_LR_V3_INIT
                old_cmp['actor_optimizer']['grad_clip'] = ACTOR_GRAD_CLIP
                assert old_cmp == new, 'agent_config.yaml unexpected diff vs checkpoint'
            digest_fn = lambda v: hashlib.sha256(json.dumps(v, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
            contract[name] = dict(old=digest_fn(old), new=digest_fn(new))
    (pkg / 'prepared/return240-contract.json').write_text(json.dumps(contract, indent=2), encoding='utf-8')
    src_zip = STAGE_DIR / 'source.zip'
    digest = prep.pack_source(pkg, src_zip)

    plan = json.loads((SHARED / 'getup/plan.json').read_text(encoding='utf-8'))
    plan.update(
        launch_suffix='_getup240_v3_proactive_antifreeze_1024',
        actor_lr=ACTOR_LR_V3_INIT,
        checkpoint=dict(
            key=v2_rec['key'], bytes=v2_rec['bytes'], sha256=v2_rec['sha256'],
            local=str(ckpt_local), previous_run=v2_rec['previous_run'],
        ),
        source=dict(local=str(src_zip), sha256=digest, key=f'mimickit/shared240_20261207/getup_v3_{digest[:12]}.zip'),
    )
    (SHARED / 'getup/plan.json').write_text(json.dumps(plan, indent=2), encoding='utf-8')
    print('GETUP V3 prepared! source sha =', digest, flush=True)


def stage_and_preflight():
    v2.set_both_leases(1200)
    p = json.loads((SHARED / 'getup/plan.json').read_text(encoding='utf-8'))
    pkg = SHARED / 'getup/package'
    overlay_zip = STAGE_DIR / 'getup_v3_overlay.zip'
    changed_rel = [
        'pipeline/getup_freeze_stall.py',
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
    print(f'SCP tiny Get-Up V3 overlay ({overlay_zip.stat().st_size/1024:.1f} KB, sha={overlay_sha[:12]}) to pod...', flush=True)
    op.cloud.rp.scp(op.cloud.state()['connection'], overlay_zip, '/workspace/mimickit_getup240/getup_v3_overlay.zip', timeout=60)

    r = p['root']
    code = f"""
import json, zipfile, hashlib, boto3, os
from pathlib import Path
p = {p!r}
r = Path(p['root'])
ov = r / 'getup_v3_overlay.zip'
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
s3_key = f"mimickit/shared240_20261207/getup_v3_{{src_sha[:12]}}.zip"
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
print('STAGE_GETUP_V3_OK', s3_key, src_sha[:12])
"""
    print(op.remote_py(code, timeout=300), flush=True)

    op.preflight('getup')
    deadline = time.time() + 300
    while time.time() < deadline:
        time.sleep(8)
        res = op.poll_preflight('getup')
        if res['done']:
            assert res['passed'], f'Get-Up V3 preflight FAILED: {res}'
            print('GET-UP V3 FULL 1024-WORLD GPU PREFLIGHT PASSED!', flush=True)
            return
        assert res['alive'], f'Get-Up V3 preflight exited without result: {res["tail"]}'
    raise TimeoutError('Get-Up V3 preflight timed out')


def launch():
    gv2.STAGE_DIR = STAGE_DIR
    gv2.launch()


def verify():
    v2.verify()


if __name__ == '__main__':
    globals()[sys.argv[1]]()
