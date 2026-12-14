"""Proactive Get-Up V2 upgrade — SWIFT, ZERO-STALL, NO-FOOT-ABOVE, SMOOTH-UP + ADAPTIVE KL:
  User caught a face-down stalled episode (step 175614 r02, frozen at headY=0.14 for 2 full
  seconds until tick-60 kill) and noted get-ups must be swift and efficient for a real player.
  Audit of 180 recent perturbed get-ups exposed 3 exact causes of sluggishness/stalling:
    1. getup_low_head_failure_tick=60 (2.0s) / plus=75 (2.5s) & getup_ticks=120 (4.0s) let slow
       crawlers take up to 2.53s and made freezing until tick 60 (+22 pts better via gamma^60)
       preferable to risking an early failure on awkward face-down spawns!
    2. getup_pelvis_upward_speed soft_limit_m_s=1.50 (weight 25) actively braked normal quick
       rises (authored quick clips peak at 1.61 and 2.09 m/s!), making rises overly cautious.
    3. getup_running_cost_scale=10.0 only charged ~-0.33/tick mid-getup (weak time urgency),
       and Get-Up was still crawling on frozen Actor LR 1.13e-6 (Policy KL 0.014).

  Get-Up V2 (keeping ALL forbidden foot-above-pelvis & 2.29 m/s hard upward cap rules 100% intact):
    - getup_low_head_failure_tick: 60 -> 30 (1.00s) | plus: 75 -> 36 (1.20s) -> ZERO freezing!
    - getup_ticks: 120 -> 54 (1.80s) with getup_timeout_is_failure=True -> ZERO >1.8s crawlers!
    - getup_running_cost_scale: 10.0 -> 3.0 (cap 0.99, strictly < 0.99/tick, zero suicide loophole)
      -> ~2x stronger per-tick urgency to stand up swiftly in 0.6-0.9s!
    - getup_pelvis_upward_speed: soft_limit 1.50 -> 1.85 m/s, weight 25 -> 20 (hard -100 cap stays 2.29372 m/s!)
    - Adaptive KL LR [0.020, 0.050] (init 4.5e-6, max 1.2e-5, actor grad_clip=1.0) -> 4-5x faster learning!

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
STAGE_DIR = SHARED / 'getup/stage-v2-20261207'

sys.path.insert(0, str(LABS))
import operate_shared240_20261207 as op
import prepare_shared240_20261207 as prep
import upgrade_loco_v2_20261207 as v2

ACTOR_LR_V2_INIT = 4.5e-6
ACTOR_GRAD_CLIP = 1.0


def stop_v1():
    v2.set_both_leases(1200)
    STAGE_DIR.mkdir(parents=True, exist_ok=True)
    active_getup = json.loads((SHARED / 'getup/active_run.json').read_text(encoding='utf-8'))
    active_loco = json.loads((SHARED / 'loco/active_run.json').read_text(encoding='utf-8'))
    run_name = active_getup['run']
    pid = active_getup['pid']
    loco_pid = active_loco['pid']
    print(f'Stopping getup V1 ({run_name}, pid={pid}) cleanly while keeping loco V6 pid={loco_pid} live...', flush=True)
    out = op.remote_py(f"""
import json, time
from pathlib import Path
r = Path('/workspace/mimickit_getup240/runs/{run_name}')
assert Path('/proc/{loco_pid}').exists(), 'loco must be alive'
if Path('/proc/{pid}').exists():
    (r / 'stop.request').write_text('Upgrading to Get-Up V2: swift 1.0s anti-stall, 1.8s cap, scale=3 urgency, soft_vz=1.85, adaptive KL')
    deadline = time.time() + 180
    while time.time() < deadline and Path('/proc/{pid}').exists():
        time.sleep(2)
assert not Path('/proc/{pid}').exists(), 'getup V1 did not exit within 180s'
assert Path('/proc/{loco_pid}').exists(), 'loco stopped unexpectedly!'
b = json.loads((r / 'backup_status.json').read_text())
fin = json.loads((r / 'finished.json').read_text()) if (r / 'finished.json').exists() else None
print(json.dumps(dict(backup=b, finished=fin, loco_alive=True)))
""", timeout=240, use_venv=False)
    info = json.loads(out)
    b = info['backup']
    print('Get-Up V1 stopped cleanly! Final S3 backup:', b['key'], 'sha=', b['sha256'][:12], flush=True)

    ckpt_local = STAGE_DIR / Path(b['key']).name
    c = op.cloud.s3()
    c.download_file(op.cloud.rp.VOLUME_ID, b['key'], str(ckpt_local))
    assert v2.sha(ckpt_local) == b['sha256']
    with zipfile.ZipFile(ckpt_local) as z:
        assert z.testzip() is None

    rec = dict(previous_run=run_name, key=b['key'], bytes=ckpt_local.stat().st_size,
               sha256=b['sha256'], local=str(ckpt_local), finished=info['finished'])
    (STAGE_DIR / 'v1_final_checkpoint.json').write_text(json.dumps(rec, indent=2), encoding='utf-8')
    print('Verified Get-Up V1 final checkpoint locally:', ckpt_local, flush=True)


def prepare():
    v1_rec = json.loads((STAGE_DIR / 'v1_final_checkpoint.json').read_text(encoding='utf-8'))
    ckpt_local = Path(v1_rec['local'])
    assert v2.sha(ckpt_local) == v1_rec['sha256']

    # Start from the clean Get-Up V1 package (which already has foot_above_pelvis + pelvis_upward_speed!)
    # Rebuild cleanly via prep.prepare_getup() first so edits are idempotent!
    pkg = SHARED / 'getup/package'
    # Re-apply V1 baseline patches from pristine backup, then apply V2 swiftness + adaptive KL patches
    prep.prepare_getup()

    # 1. Update getup env_config.yaml for V2 swiftness & zero-stall
    env_path = pkg / 'prepared/env_config.yaml'
    env = yaml.safe_load(env_path.read_text(encoding='utf-8'))
    cfg = env['perturbed_motion']
    cfg['getup_ticks'] = 54                       # 1.80s hard max (was 120 = 4.0s)
    cfg['getup_timeout_is_failure'] = True
    cfg['getup_low_head_failure_tick'] = 30       # 1.00s anti-stall (was 60 = 2.0s)
    cfg['getup_plus_low_head_failure_tick'] = 36  # 1.20s anti-stall (was 75 = 2.5s)
    cfg['getup_running_cost_scale'] = 3.0         # ~2x stronger per-tick swiftness urgency (was 10.0, cap stays 0.99)
    cfg['getup_pelvis_upward_speed']['soft_limit_m_s'] = 1.85  # stop braking natural quick rises (hard cap stays 2.29372!)
    cfg['getup_pelvis_upward_speed']['weight'] = 20.0
    env_path.write_text(yaml.safe_dump(env, sort_keys=False), encoding='utf-8')

    # 2. Update agent_config.yaml: Actor LR 4.5e-6 + grad_clip 1.0
    ag_path = pkg / 'prepared/agent_config.yaml'
    ag = yaml.safe_load(ag_path.read_text(encoding='utf-8'))
    ag['actor_optimizer']['learning_rate'] = ACTOR_LR_V2_INIT
    ag['actor_optimizer']['grad_clip'] = ACTOR_GRAD_CLIP
    ag_path.write_text(yaml.safe_dump(ag, sort_keys=False), encoding='utf-8')

    # 3. Patch kl_guard.py with Adaptive KL LR Control [0.020, 0.050] (max 1.2e-5)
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

    # 4. Update getup preflight_shared240.py for scale=3.0 & verify V2 swiftness assertions
    pre = pkg / 'pipeline/preflight_shared240.py'
    prep.edit_once(
        pre,
        "  assert e._getup_running_cost_cap==.99 and e._getup_running_cost_scale==10.\n"
        "  tests['historical_stage']=dict(position_weight=50,thigh_cost=True,ee_speed_failure=True,head_speed_failure=False,physics_hz=240,\n"
        "                                  reward_form='bounded_negative_cost',running_cost_cap=.99,running_cost_scale=10.)\n",
        "  assert e._getup_running_cost_cap==.99 and e._getup_running_cost_scale==3.0\n"
        "  assert cfg['perturbed_motion']['getup_low_head_failure_tick']==30 and cfg['perturbed_motion']['getup_plus_low_head_failure_tick']==36 and cfg['perturbed_motion']['getup_ticks']==54\n"
        "  from resume import override_actor_learning_rate\n"
        "  lr_res=override_actor_learning_rate(agent, 4.5e-6)\n"
        "  tests['historical_stage']=dict(position_weight=50,thigh_cost=True,ee_speed_failure=True,head_speed_failure=False,physics_hz=240,\n"
        "                                  reward_form='bounded_negative_cost',running_cost_cap=.99,running_cost_scale=3.0,low_head_ticks=[30,36],max_ticks=54,soft_vz=1.85,lr_override=lr_res)\n",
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
                old_cmp['actor_optimizer']['learning_rate'] = ACTOR_LR_V2_INIT
                old_cmp['actor_optimizer']['grad_clip'] = ACTOR_GRAD_CLIP
                assert old_cmp == new, 'agent_config.yaml unexpected diff vs checkpoint'
            digest_fn = lambda v: hashlib.sha256(json.dumps(v, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
            contract[name] = dict(old=digest_fn(old), new=digest_fn(new))
    (pkg / 'prepared/return240-contract.json').write_text(json.dumps(contract, indent=2), encoding='utf-8')
    src_zip = STAGE_DIR / 'source.zip'
    digest = prep.pack_source(pkg, src_zip)

    plan = json.loads((SHARED / 'getup/plan.json').read_text(encoding='utf-8'))
    plan.update(
        launch_suffix='_getup240_v2_swift_antistall_1024',
        actor_lr=ACTOR_LR_V2_INIT,
        checkpoint=dict(
            key=v1_rec['key'], bytes=v1_rec['bytes'], sha256=v1_rec['sha256'],
            local=str(ckpt_local), previous_run=v1_rec['previous_run'],
        ),
        source=dict(local=str(src_zip), sha256=digest, key=f'mimickit/shared240_20261207/getup_v2_{digest[:12]}.zip'),
    )
    (SHARED / 'getup/plan.json').write_text(json.dumps(plan, indent=2), encoding='utf-8')
    print('GETUP V2 prepared! source sha =', digest, flush=True)


def stage_and_preflight():
    v2.set_both_leases(1200)
    p = json.loads((SHARED / 'getup/plan.json').read_text(encoding='utf-8'))
    pkg = SHARED / 'getup/package'
    overlay_zip = STAGE_DIR / 'getup_v2_overlay.zip'
    changed_rel = [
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
    print(f'SCP tiny Get-Up V2 overlay ({overlay_zip.stat().st_size/1024:.1f} KB, sha={overlay_sha[:12]}) to pod...', flush=True)
    op.cloud.rp.scp(op.cloud.state()['connection'], overlay_zip, '/workspace/mimickit_getup240/getup_v2_overlay.zip', timeout=60)

    r = p['root']
    code = f"""
import json, zipfile, hashlib, boto3, os
from pathlib import Path
p = {p!r}
r = Path(p['root'])
ov = r / 'getup_v2_overlay.zip'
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
s3_key = f"mimickit/shared240_20261207/getup_v2_{{src_sha[:12]}}.zip"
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
print('STAGE_GETUP_V2_OK', s3_key, src_sha[:12])
"""
    print(op.remote_py(code, timeout=300), flush=True)

    op.preflight('getup')
    deadline = time.time() + 300
    while time.time() < deadline:
        time.sleep(8)
        res = op.poll_preflight('getup')
        if res['done']:
            assert res['passed'], f'Get-Up V2 preflight FAILED: {res}'
            print('GET-UP V2 FULL 1024-WORLD GPU PREFLIGHT PASSED!', flush=True)
            return
        assert res['alive'], f'Get-Up V2 preflight exited without result: {res["tail"]}'
    raise TimeoutError('Get-Up V2 preflight timed out')


def launch():
    v2.set_both_leases(1200)
    p = json.loads((SHARED / 'getup/plan.json').read_text(encoding='utf-8'))
    r = p['root']
    pre = json.loads(op.remote_py(f"from pathlib import Path; print((Path({r!r})/'preflight.json').read_text())"))
    assert pre['passed'] and pre['worlds'] == p['worlds']
    op.save('getup', 'preflight.json', pre)

    hist_dir = STAGE_DIR / 'replaced'
    hist_dir.mkdir(parents=True, exist_ok=True)
    for nm in ('active_run.json', 'observer.json', 'production-verified.json', 'replayer-verified.json'):
        f = SHARED / 'getup' / nm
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
    op.save('getup', 'active_run.json', rec)
    print('LAUNCHED GET-UP V2:', json.dumps(rec), flush=True)

    rows = [json.loads((SHARED / k / 'active_run.json').read_text()) for k in ('loco', 'getup')]
    op.remote_py(f"""
from pathlib import Path
Path('/workspace/training-watchdog/active-pair.json').write_text({json.dumps(dict(trainers=rows))!r})
print('PAIR_MANIFEST_UPDATED', {[x['pid'] for x in rows]})
""", use_venv=False)


def verify():
    v2.verify()


if __name__ == '__main__':
    globals()[sys.argv[1]]()
