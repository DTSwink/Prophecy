"""Proactive Get-Up V6 upgrade — SURGICAL START-STUCK ELIMINATION (`thr: 5.50 -> 3.20`,
`min_raw: 0.25 -> 0.18`, `decay: 0.50 -> 0.25`) on top of Get-Up V5's proven hard anti-freeze.

Motivated directly by user feedback on Get-Up V5 `step 177842 r15` (`getUp_back_quick_robotic |
perturbed+ · 38 ticks`, Frame 14/38 = 0.47s):
  - Tick-by-tick inspection showed V5's policy learned to surf right under the 5.50 ceiling
    (`acc = 4.16` on 177842 r15, up to `5.37` on 177742 r13 / `5.30` on 177842 r02!), pausing
    face-down for 0.5-0.8s at the start before shooting up in 0.43s.
  - Exhaustive calibration across all 155 V5 OK rollouts proved exact razor separation:
      `min_raw = 0.18, decay = 0.25, hard_thresh = 3.20`
      -> 0/99 (0.0%!) hits on fast <= 1.0s get-ups
      -> catches 18/56 (32.1%) of slow > 1.0s start-stuck/hesitating rows (only 11.6% overall)
      -> catches user's exact `step 177842 r15` at tick 15 (0.50s, right at screenshot frame 14!).
  - Single surgical curriculum tightening; retains ALL V5 wins (split urgency cap=0.84/scale=6.5,
    direct -0.15 freeze shaping, strictly > -0.99/tick zero suicide, 42/50/66 tick limits,
    0.0m foot-above cap, 2.29372 m/s pelvis-up cap, Adaptive KL [0.020, 0.050]).

Leaves Loco V7 (PID 211679) 100% UNINTERRUPTED on shared RTX 3090 pod rgzufna70912kj.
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
STAGE_DIR = SHARED / 'getup/stage-v6-20261208'

sys.path.insert(0, str(LABS))
import operate_shared240_20261207 as op
import prepare_shared240_20261207 as prep
import upgrade_loco_v2_20261207 as v2
import upgrade_getup_v2_20261207 as gv2
import upgrade_getup_v5_20261208 as gv5

ACTOR_LR_V6_INIT = 4.5e-6
ACTOR_GRAD_CLIP = 1.0


def stop_v5():
    v2.set_both_leases(1200)
    STAGE_DIR.mkdir(parents=True, exist_ok=True)
    active_getup = json.loads((SHARED / 'getup/active_run.json').read_text(encoding='utf-8'))
    active_loco = json.loads((SHARED / 'loco/active_run.json').read_text(encoding='utf-8'))
    run_name = active_getup['run']
    pid = active_getup['pid']
    loco_pid = active_loco['pid']
    print(f'Stopping getup V5 ({run_name}, pid={pid}) cleanly while keeping loco V7 pid={loco_pid} live...', flush=True)
    out = op.remote_py(f"""
import json, time
from pathlib import Path
r = Path('/workspace/mimickit_getup240/runs/{run_name}')
assert Path('/proc/{loco_pid}').exists(), 'loco must be alive'
if Path('/proc/{pid}').exists():
    (r / 'stop.request').write_text('Upgrading to Get-Up V6: surgical start-stuck anti-freeze tightening (thr=3.20, min=0.18, decay=0.25)')
    deadline = time.time() + 180
    while time.time() < deadline and Path('/proc/{pid}').exists():
        time.sleep(2)
assert not Path('/proc/{pid}').exists(), 'getup V5 did not exit within 180s'
assert Path('/proc/{loco_pid}').exists(), 'loco stopped unexpectedly!'
b = json.loads((r / 'backup_status.json').read_text())
fin = json.loads((r / 'finished.json').read_text()) if (r / 'finished.json').exists() else None
print(json.dumps(dict(backup=b, finished=fin, loco_alive=True)))
""", timeout=240, use_venv=False)
    info = json.loads(out)
    b = info['backup']
    print('Get-Up V5 stopped cleanly! Final S3 backup:', b['key'], 'sha=', b['sha256'][:12], flush=True)

    ckpt_local = STAGE_DIR / Path(b['key']).name
    c = op.cloud.s3()
    c.download_file(op.cloud.rp.VOLUME_ID, b['key'], str(ckpt_local))
    assert v2.sha(ckpt_local) == b['sha256']
    with zipfile.ZipFile(ckpt_local) as z:
        assert z.testzip() is None

    rec = dict(previous_run=run_name, key=b['key'], bytes=ckpt_local.stat().st_size,
               sha256=b['sha256'], local=str(ckpt_local), finished=info['finished'])
    (STAGE_DIR / 'v5_final_checkpoint.json').write_text(json.dumps(rec, indent=2), encoding='utf-8')
    print('Verified Get-Up V5 final checkpoint locally:', ckpt_local, flush=True)


def prepare(ckpt_override=None):
    STAGE_DIR.mkdir(parents=True, exist_ok=True)
    rec_path = Path(ckpt_override) if ckpt_override else (STAGE_DIR / 'v5_final_checkpoint.json')
    # Reuse V5's clean full package build, then tighten ONLY the 3 anti-freeze hard thresholds + preflight assertions!
    gv5.STAGE_DIR = STAGE_DIR
    gv5.prepare(str(rec_path))

    pkg = SHARED / 'getup/package'
    env_path = pkg / 'prepared/env_config.yaml'
    env = yaml.safe_load(env_path.read_text(encoding='utf-8'))
    fs = env['perturbed_motion']['getup_freeze_stall']
    fs['hard_min_raw'] = 0.18
    fs['hard_decay'] = 0.25
    fs['hard_thresh'] = 3.20
    fs['scope'] = (
        'V6 sharpened proactive anti-freeze: direct (-0.15*raw) + HARD -100 termination (reason 16) '
        'when leaky freeze accumulator reaches 3.20 (min_raw=0.18, decay=0.25; 0/99 false positives on '
        'fast <=1.0s get-ups, eliminates start-stuck pausing like 177842 r15 at 0.50s)'
    )
    env_path.write_text(yaml.safe_dump(env, sort_keys=False), encoding='utf-8')

    pre = pkg / 'pipeline/preflight_shared240.py'
    prep.edit_once(
        pre,
        "abs(e._freeze_stall_hard_thresh-5.5)<1e-6",
        "abs(e._freeze_stall_hard_thresh-3.2)<1e-6",
    )
    prep.edit_once(
        pre,
        "  for step_i in range(5):\n"
        "    e._reward_buf.zero_();e._update_done()\n"
        "    assert abs(float(e._freeze_stall_acc[pg])-(step_i+1.0))<1e-5\n"
        "    assert int(e._reset_reason[pg])!=16\n"
        "  e._reward_buf.zero_();e._update_done()\n"
        "  assert abs(float(e._freeze_stall_acc[pg])-6.0)<1e-5\n"
        "  assert int(e._done_buf[pg])==1 and float(e._reward_buf[pg])<=-99.9\n"
        "  e._freeze_stall_raw[pg]=0.0;e._update_done()\n"
        "  assert abs(float(e._freeze_stall_acc[pg])-5.5)<1e-5\n",
        "  for step_i in range(3):\n"
        "    e._reward_buf.zero_();e._update_done()\n"
        "    assert abs(float(e._freeze_stall_acc[pg])-(step_i+1.0))<1e-5\n"
        "    assert int(e._reset_reason[pg])!=16\n"
        "  e._reward_buf.zero_();e._update_done()\n"
        "  assert abs(float(e._freeze_stall_acc[pg])-4.0)<1e-5\n"
        "  assert int(e._done_buf[pg])==1 and float(e._reward_buf[pg])<=-99.9\n"
        "  e._freeze_stall_raw[pg]=0.0;e._update_done()\n"
        "  assert abs(float(e._freeze_stall_acc[pg])-3.75)<1e-5\n",
    )
    prep.edit_once(
        pre,
        "freeze_hard_thresh=5.5,freeze_hard_decay=0.5,",
        "freeze_hard_thresh=3.2,freeze_hard_decay=0.25,freeze_hard_min_raw=0.18,",
    )

    for f in (pkg / 'pipeline').glob('*.py'):
        py_compile.compile(str(f), doraise=True)

    # Recompute return240-contract.json + source.zip + plan.json for V6
    v5_rec = json.loads(rec_path.read_text(encoding='utf-8'))
    ckpt_local = Path(v5_rec['local'])
    contract = {}
    with zipfile.ZipFile(ckpt_local) as z:
        for name in ('engine_config.yaml', 'env_config.yaml', 'agent_config.yaml'):
            old = yaml.safe_load(z.read(name).decode().replace('/workspace/mimickit_trial', '/workspace/mimickit_getup240'))
            new = yaml.safe_load((pkg / 'prepared' / name).read_text(encoding='utf-8'))
            if name == 'engine_config.yaml':
                assert old == new
            elif name == 'agent_config.yaml':
                old_cmp = json.loads(json.dumps(old))
                old_cmp['actor_optimizer']['learning_rate'] = ACTOR_LR_V6_INIT
                old_cmp['actor_optimizer']['grad_clip'] = ACTOR_GRAD_CLIP
                assert old_cmp == new
            digest_fn = lambda v: hashlib.sha256(json.dumps(v, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
            contract[name] = dict(old=digest_fn(old), new=digest_fn(new))
    (pkg / 'prepared/return240-contract.json').write_text(json.dumps(contract, indent=2), encoding='utf-8')
    src_zip = STAGE_DIR / 'source.zip'
    digest = prep.pack_source(pkg, src_zip)

    plan = json.loads((SHARED / 'getup/plan.json').read_text(encoding='utf-8'))
    plan.update(
        launch_suffix='_getup240_v6_nostartstuck_1024',
        actor_lr=ACTOR_LR_V6_INIT,
        checkpoint=dict(
            key=v5_rec['key'], bytes=v5_rec['bytes'], sha256=v5_rec['sha256'],
            local=str(ckpt_local), previous_run=v5_rec['previous_run'],
        ),
        source=dict(local=str(src_zip), sha256=digest, key=f'mimickit/shared240_20261208/getup_v6_{digest[:12]}.zip'),
    )
    (SHARED / 'getup/plan.json').write_text(json.dumps(plan, indent=2), encoding='utf-8')
    print('GETUP V6 prepared cleanly! source sha =', digest, flush=True)


def stage_and_preflight():
    v2.set_both_leases(1200)
    p = json.loads((SHARED / 'getup/plan.json').read_text(encoding='utf-8'))
    pkg = SHARED / 'getup/package'
    overlay_zip = STAGE_DIR / 'getup_v6_overlay.zip'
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
    print(f'SCP tiny Get-Up V6 overlay ({overlay_zip.stat().st_size/1024:.1f} KB, sha={overlay_sha[:12]}) to pod...', flush=True)
    op.cloud.rp.scp(op.cloud.state()['connection'], overlay_zip, '/workspace/mimickit_getup240/getup_v6_overlay.zip', timeout=60)

    r = p['root']
    code = f"""
import json, zipfile, hashlib, boto3, os
from pathlib import Path
p = {p!r}
r = Path(p['root'])
ov = r / 'getup_v6_overlay.zip'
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
s3_key = f"mimickit/shared240_20261208/getup_v6_{{src_sha[:12]}}.zip"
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
print('STAGE_GETUP_V6_OK', s3_key, src_sha[:12])
"""
    print(op.remote_py(code, timeout=300), flush=True)

    op.preflight('getup')
    deadline = time.time() + 300
    while time.time() < deadline:
        time.sleep(8)
        res = op.poll_preflight('getup')
        if res['done']:
            assert res['passed'], f'Get-Up V6 preflight FAILED: {res}'
            print('GET-UP V6 FULL 1024-WORLD GPU PREFLIGHT PASSED!', flush=True)
            return
        assert res['alive'], f'Get-Up V6 preflight exited without result: {res["tail"]}'
    raise TimeoutError('Get-Up V6 preflight timed out')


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
