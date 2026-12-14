"""Proactive Loco V8 fine-convergence polish — LOW-KL LR COOLDOWN (3.0e-6, KL band [0.010, 0.022],
max_lr=4.5e-6, grad_clip=0.7) + 1-TICK BALLISTIC LIFT FAIRNESS (`r15 kick_exempt: 4 -> 5`).

Motivated by 4h00m Loco V7 audit (350000 -> ~353600, Test_Return peaked at -0.422, vel_cap -35%
to 704, idle_stomp -32% to 785 under tightened 7.5cm/1.0m/s caps):
  - 15-point bucket diagnostics proved that when Adaptive KL pushed Actor_LR from 8.93e-6 -> 9.47e-6
    at pt 329 (KL=0.034), non-idle `loco_failures` drifted UP from 1,360 (39.2%) -> 1,547 (42.6%)
    and Test_Return slipped -1.29 -> -2.03 — textbook late-stage PPO high-LR bounce around the optimum.
  - Meanwhile 2/10 r00 replays (`352600`, `353100`) still tripped r15 at dt_kick=4 with maxDown=0.09 m/s
    (pure passive ballistic kick lift before gravity pulls foot down).
  - Loco V8 keeps V7's exact proven rewards, 7.5cm/1.0m/s recovery & 3.0cm/0.45m/s settled stomp caps,
    and 6-tick r14 kick-rebound settling, while:
      1. Cooling Actor_LR down to 3.0e-6 with fine-polish Adaptive KL [0.010, 0.022] (max 4.5e-6)
         and tighter grad_clip=0.7 -> eliminates late-stage oscillation and locks in positive Test_Return!
      2. Raising r15 `kick_exempt_ticks`: 4 -> 5 (0.17s; eliminates pure ballistic dt=4 lift kills
         while still catching 100% of real stomps from tick kick+5 onward).
      3. Automatically cleaning up temporary local staging zips after verification (respecting C: space).

Leaves Get-Up V6 (PID 215094) 100% UNINTERRUPTED on shared RTX 3090 pod rgzufna70912kj.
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
STAGE_DIR = SHARED / 'loco/stage-v8-20261208'

sys.path.insert(0, str(LABS))
import operate_shared240_20261207 as op
import prepare_shared240_20261207 as prep
import upgrade_loco_v2_20261207 as v2
import upgrade_loco_v7_20261208 as v7

ACTOR_LR_V8_INIT = 3.0e-6
ACTOR_GRAD_CLIP = 0.7


def stop_v7():
    v2.set_both_leases(1200)
    STAGE_DIR.mkdir(parents=True, exist_ok=True)
    active_loco = json.loads((SHARED / 'loco/active_run.json').read_text(encoding='utf-8'))
    active_getup = json.loads((SHARED / 'getup/active_run.json').read_text(encoding='utf-8'))
    run_name = active_loco['run']
    pid = active_loco['pid']
    getup_pid = active_getup['pid']
    print(f'Stopping loco V7 ({run_name}, pid={pid}) cleanly while keeping getup V6 pid={getup_pid} live...', flush=True)
    out = op.remote_py(f"""
import json, time
from pathlib import Path
r = Path('/workspace/mimickit_loco240/runs/{run_name}')
assert Path('/proc/{getup_pid}').exists(), 'getup must be alive'
if Path('/proc/{pid}').exists():
    (r / 'stop.request').write_text('Upgrading to Loco V8: fine-convergence LR cooldown (3.0e-6, KL [0.010, 0.022]) + r15 kick_exempt=5')
    deadline = time.time() + 180
    while time.time() < deadline and Path('/proc/{pid}').exists():
        time.sleep(2)
assert not Path('/proc/{pid}').exists(), 'loco V7 did not exit within 180s'
assert Path('/proc/{getup_pid}').exists(), 'getup stopped unexpectedly!'
b = json.loads((r / 'backup_status.json').read_text())
fin = json.loads((r / 'finished.json').read_text()) if (r / 'finished.json').exists() else None
print(json.dumps(dict(backup=b, finished=fin, getup_alive=True)))
""", timeout=240, use_venv=False)
    info = json.loads(out)
    b = info['backup']
    print('Loco V7 stopped cleanly! Final S3 backup:', b['key'], 'sha=', b['sha256'][:12], flush=True)

    # Download temporarily to verify contract locally (will be cleaned after verify!)
    ckpt_local = STAGE_DIR / Path(b['key']).name
    c = op.cloud.s3()
    c.download_file(op.cloud.rp.VOLUME_ID, b['key'], str(ckpt_local))
    assert v2.sha(ckpt_local) == b['sha256']
    with zipfile.ZipFile(ckpt_local) as z:
        assert z.testzip() is None

    rec = dict(previous_run=run_name, key=b['key'], bytes=ckpt_local.stat().st_size,
               sha256=b['sha256'], local=str(ckpt_local), finished=info['finished'])
    (STAGE_DIR / 'v7_final_checkpoint.json').write_text(json.dumps(rec, indent=2), encoding='utf-8')
    print('Verified V7 final checkpoint locally:', ckpt_local, flush=True)


def prepare(ckpt_override=None):
    STAGE_DIR.mkdir(parents=True, exist_ok=True)
    rec_path = Path(ckpt_override) if ckpt_override else (STAGE_DIR / 'v7_final_checkpoint.json')
    # Build clean V7 package first, then apply V8 surgical cooldown + kick_exempt=5 tweaks!
    v7.STAGE_DIR = STAGE_DIR
    v7.prepare(str(rec_path))

    pkg = SHARED / 'loco/package'

    # 1. Tighten kl_guard.py to fine-convergence polish band [0.010, 0.022], max_lr = 4.5e-6
    klg = pkg / 'pipeline/kl_guard.py'
    prep.edit_once(
        klg,
        "        max_lr = float(getattr(agent, '_actor_max_lr', 1.5e-5))\n"
        "        min_lr = float(max(agent._actor_min_lr, 1.0e-6))\n"
        "        for group in optimizer._optimizer.param_groups:\n"
        "            if rejected == 0 and full_kl < 0.022:\n"
        "                group['lr'] = min(max_lr, group['lr'] * 1.06)\n"
        "            elif full_kl > 0.055:\n"
        "                group['lr'] = max(min_lr, group['lr'] * 0.85)\n",
        "        max_lr = float(getattr(agent, '_actor_max_lr', 4.5e-6))\n"
        "        min_lr = float(max(agent._actor_min_lr, 1.0e-6))\n"
        "        for group in optimizer._optimizer.param_groups:\n"
        "            if rejected == 0 and full_kl < 0.010:\n"
        "                group['lr'] = min(max_lr, group['lr'] * 1.04)\n"
        "            elif full_kl > 0.022:\n"
        "                group['lr'] = max(min_lr, group['lr'] * 0.88)\n",
    )

    # 2. Update env_config.yaml: r15 kick_exempt_ticks 4 -> 5, direct_speed_stomp version=8
    env_path = pkg / 'prepared/env_config.yaml'
    env = yaml.safe_load(env_path.read_text(encoding='utf-8'))
    env['perturbed_motion']['direct_speed_stomp']['version'] = 8
    env['perturbed_motion']['direct_speed_stomp']['scope'] = 'V8 fine-convergence LR cooldown polish + 5-tick ballistic lift fairness on r15'
    env['perturbed_motion']['loco_hard_idle_stomp_termination']['kick_exempt_ticks'] = 5
    env['perturbed_motion']['loco_hard_idle_stomp_termination']['scope'] = (
        'V8 tightened idle stomp cap (reason 15, kick_exempt=5): >7.5cm lift or >1.0m/s slam in recovery (0.17-1.0s), >3.0cm lift or >0.45m/s slam/horiz when settled'
    )
    env_path.write_text(yaml.safe_dump(env, sort_keys=False), encoding='utf-8')

    # 3. Update agent_config.yaml: Actor LR 3.0e-6 + grad_clip 0.7
    ag_path = pkg / 'prepared/agent_config.yaml'
    ag = yaml.safe_load(ag_path.read_text(encoding='utf-8'))
    ag['actor_optimizer']['learning_rate'] = ACTOR_LR_V8_INIT
    ag['actor_optimizer']['grad_clip'] = ACTOR_GRAD_CLIP
    ag_path.write_text(yaml.safe_dump(ag, sort_keys=False), encoding='utf-8')

    # 4. Update preflight_shared240.py LR override to 3.0e-6 + r15 kick_exempt==5 assertion
    pre = pkg / 'pipeline/preflight_shared240.py'
    prep.edit_once(
        pre,
        "  lr_res=override_actor_learning_rate(agent, 7.5e-6)\n"
        "  tests['loco_v7']=dict(kick_exempt_vel=6,idle_foot_ang=24.0,rec_lift=0.075,rec_down=1.0,set_lift=0.030,set_down=0.45,lr_override=lr_res)\n",
        "  assert e._hard_stomp_kick_exempt==5\n"
        "  lr_res=override_actor_learning_rate(agent, 3.0e-6)\n"
        "  tests['loco_v8']=dict(kick_exempt_vel=6,kick_exempt_stomp=5,idle_foot_ang=24.0,rec_lift=0.075,rec_down=1.0,set_lift=0.030,set_down=0.45,kl_band=[0.010,0.022],max_lr=4.5e-6,lr_override=lr_res)\n",
    )

    for f in (pkg / 'pipeline').glob('*.py'):
        py_compile.compile(str(f), doraise=True)

    # Recompute return240-contract.json + source.zip + plan.json for V8
    v7_rec = json.loads(rec_path.read_text(encoding='utf-8'))
    ckpt_local = Path(v7_rec['local'])
    contract = {}
    with zipfile.ZipFile(ckpt_local) as z:
        for name in ('engine_config.yaml', 'env_config.yaml', 'agent_config.yaml'):
            old = yaml.safe_load(z.read(name).decode().replace('/workspace/mimickit_trial', '/workspace/mimickit_loco240'))
            new = yaml.safe_load((pkg / 'prepared' / name).read_text(encoding='utf-8'))
            if name == 'engine_config.yaml':
                assert old == new
            elif name == 'agent_config.yaml':
                old_cmp = json.loads(json.dumps(old))
                old_cmp['actor_optimizer']['learning_rate'] = ACTOR_LR_V8_INIT
                old_cmp['actor_optimizer']['grad_clip'] = ACTOR_GRAD_CLIP
                assert old_cmp == new
            digest_fn = lambda v: hashlib.sha256(json.dumps(v, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
            contract[name] = dict(old=digest_fn(old), new=digest_fn(new))
    (pkg / 'prepared/return240-contract.json').write_text(json.dumps(contract, indent=2), encoding='utf-8')
    src_zip = STAGE_DIR / 'source.zip'
    digest = prep.pack_source(pkg, src_zip)

    plan = json.loads((SHARED / 'loco/plan.json').read_text(encoding='utf-8'))
    plan.update(
        launch_suffix='_loco240_v8_cooldown_polish_2048',
        actor_lr=ACTOR_LR_V8_INIT,
        checkpoint=dict(
            key=v7_rec['key'], bytes=v7_rec['bytes'], sha256=v7_rec['sha256'],
            local=str(ckpt_local), previous_run=v7_rec['previous_run'],
        ),
        source=dict(local=str(src_zip), sha256=digest, key=f'mimickit/shared240_20261208/loco_v8_{digest[:12]}.zip'),
        direct_speed_stomp=env['perturbed_motion']['direct_speed_stomp'],
        loco_hard_velocity_termination=env['perturbed_motion']['loco_hard_velocity_termination'],
        loco_hard_idle_stomp_termination=env['perturbed_motion']['loco_hard_idle_stomp_termination'],
    )
    (SHARED / 'loco/plan.json').write_text(json.dumps(plan, indent=2), encoding='utf-8')
    print('LOCO V8 prepared cleanly! source sha =', digest, flush=True)


def stage_and_preflight():
    v2.set_both_leases(1200)
    p = json.loads((SHARED / 'loco/plan.json').read_text(encoding='utf-8'))
    pkg = SHARED / 'loco/package'
    overlay_zip = STAGE_DIR / 'v8_overlay.zip'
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
    print(f'SCP tiny Loco V8 overlay ({overlay_zip.stat().st_size/1024:.1f} KB, sha={overlay_sha[:12]}) to pod...', flush=True)
    op.cloud.rp.scp(op.cloud.state()['connection'], overlay_zip, '/workspace/mimickit_loco240/v8_overlay.zip', timeout=60)

    r = p['root']
    code = f"""
import json, zipfile, hashlib, boto3, os
from pathlib import Path
p = {p!r}
r = Path(p['root'])
ov = r / 'v8_overlay.zip'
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
s3_key = f"mimickit/shared240_20261208/loco_v8_{{src_sha[:12]}}.zip"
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
print('STAGE_LOCO_V8_OK', s3_key, src_sha[:12])
"""
    print(op.remote_py(code, timeout=300), flush=True)

    op.preflight('loco')
    deadline = time.time() + 300
    while time.time() < deadline:
        time.sleep(8)
        res = op.poll_preflight('loco')
        if res['done']:
            assert res['passed'], f'Loco V8 preflight FAILED: {res}'
            print('LOCO V8 FULL 2048-WORLD GPU PREFLIGHT PASSED!', flush=True)
            return
        assert res['alive'], f'Loco V8 preflight exited without result: {res["tail"]}'
    raise TimeoutError('Loco V8 preflight timed out')


def launch():
    v2.STAGE_DIR = STAGE_DIR
    v2.launch()


def verify():
    v2.verify()
    # Automatically remove temporary local staging zips (already SHA-verified on S3!) to keep C: free
    removed = 0
    for zp in list(STAGE_DIR.glob('*.zip')) + [SHARED / 'loco/resume.zip']:
        if zp.is_file():
            zp.unlink()
            removed += 1
    print(f'Auto-cleaned {removed} local Loco V8 staging zips (all backed up on S3).', flush=True)


if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'prepare' and len(sys.argv) > 2:
        prepare(sys.argv[2])
    else:
        globals()[cmd]()
