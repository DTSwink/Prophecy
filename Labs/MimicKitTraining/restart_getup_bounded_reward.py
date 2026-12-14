"""Restart get-up from its stage-init checkpoint with bounded dense rewards."""
import hashlib
import json
import shutil
import subprocess
import sys
import time
import zipfile
from pathlib import Path

import yaml

import operate_shared240 as ops
from backup import verified_readback
from install_pod_idle_guard import release_lease

o = ops.o
s = o.state('getup')
p = s/'package'
audit = s/'bounded-reward-20261111'


def read(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def canonical(value):
    encoded = json.dumps(value, sort_keys=True, separators=(',', ':')).encode()
    return hashlib.sha256(encoded).hexdigest()


def stop_local(pid, required):
    command = f"$p=Get-CimInstance Win32_Process -Filter 'ProcessId = {int(pid)}'; if ($p) {{$p.CommandLine | ConvertTo-Json -Compress}}"
    result = subprocess.run(['powershell', '-NoProfile', '-Command', command], capture_output=True, text=True, check=True)
    if result.stdout.strip():
        line = json.loads(result.stdout)
        assert all(term in line for term in required), (pid, line)
        subprocess.run(['powershell', '-NoProfile', '-Command', f'Stop-Process -Id {int(pid)} -ErrorAction Stop'], check=True)


def stop():
    ops.lease()
    active = read(s/'active_run.json')
    assert active['run'] == '20261111_142808_getup240_nohead_ee15_1024'
    run = active['root']+'/runs/'+active['run']
    reason = 'User requested bounded get-up reward and restart from this stage init; save final but do not resume it. Keep locomotion and shared GPU.'
    print(o.remote(f"from pathlib import Path;p=Path({run!r})/'stop.request';p.write_text({reason!r});print(p)"))


def wait_stop():
    active = read(s/'active_run.json')
    run = active['root']+'/runs/'+active['run']
    deadline = time.time()+900
    while time.time() < deadline:
        state = json.loads(o.remote(
            f"from pathlib import Path;import json;r=Path({run!r});"
            f"print(json.dumps(dict(alive=Path('/proc/{active['pid']}').exists(),finished=(r/'finished.json').exists(),"
            "failure=(r/'failure.json').read_text() if (r/'failure.json').exists() else None)))"))
        print(state, flush=True)
        if state['finished'] and not state['alive']:
            return
        if state['failure']:
            raise RuntimeError(state['failure'])
        time.sleep(15)
    raise TimeoutError('Get-up trainer did not stop cleanly')


def pin():
    active = read(s/'active_run.json')
    run = active['root']+'/runs/'+active['run']
    status = json.loads(o.remote(
        f"from pathlib import Path;r=Path({run!r});assert (r/'finished.json').exists();"
        f"assert not Path('/proc/{active['pid']}').exists();print((r/'backup_status.json').read_text())"))
    assert status['key'].endswith('_final.zip')
    audit.mkdir(exist_ok=True)
    local = audit/('interrupted-'+Path(status['key']).name)
    client = o.cloud.s3()
    client.download_file(o.cloud.rp.VOLUME_ID, status['key'], str(local))
    assert sha(local) == status['sha256']
    with zipfile.ZipFile(local) as archive:
        assert archive.testzip() is None
    verified_readback(client, o.cloud.rp.VOLUME_ID, status['key'], status['sha256'])
    receipt = dict(status, local=str(local), previous_run=active['run'], retained_only=True,
                   resume_selection='stage init checkpoint_0167012_final.zip')
    (audit/'interrupted-checkpoint.json').write_text(json.dumps(receipt, indent=2))
    print('Preserved interrupted run', local.name, status['sha256'], flush=True)


def prepare():
    audit.mkdir(exist_ok=True)
    before = audit/'before'
    assert not before.exists()
    before.mkdir()
    for name in ('plan.json', 'active_run.json', 'observer.json', 'production-verified.json', 'replayer-verified.json'):
        if (s/name).exists():
            shutil.copy2(s/name, before/name)
    current_plan = o.plan('getup')
    checkpoint = current_plan['checkpoint']
    assert checkpoint['key'].endswith('/checkpoint_0167012_final.zip')
    assert checkpoint['sha256'] == '3f23e47e28b528c669e44a935a3c3df001ae96c17b58466a10c166e4e42f52c1'
    assert sha(Path(checkpoint['local'])) == checkpoint['sha256']
    verified_readback(o.cloud.s3(), o.cloud.rp.VOLUME_ID, checkpoint['key'], checkpoint['sha256'])

    env = yaml.safe_load((p/'prepared/env_config.yaml').read_text())
    cfg = env['perturbed_motion']
    assert cfg['getup_position_mse_weight'] == 50.
    assert cfg['getup_position_reward_form'] == 'bounded_negative_cost'
    assert cfg['getup_running_cost_cap'] == .99 and cfg['getup_running_cost_scale'] == 10.
    assert cfg['getup_failure_penalty'] == 100. and cfg['getup_success_value'] == 100.
    assert cfg['getup_success_discount'] == .99
    assert 'getup_head_speed_termination' not in cfg
    assert cfg['getup_ee_speed_termination']['limits_m_s'] == {'hands': 6.80535019016079, 'feet': 5.6638113778944925}
    agent = yaml.safe_load((p/'prepared/agent_config.yaml').read_text())
    assert agent['discount'] == .99
    delay_failure_advantage = (1-agent['discount'])*cfg['getup_failure_penalty']-agent['discount']*cfg['getup_running_cost_cap']
    success = cfg['getup_success_value']*cfg['getup_success_discount']
    earlier_success_advantage = success-(-cfg['getup_running_cost_cap']+agent['discount']*success)
    assert delay_failure_advantage > 0 and earlier_success_advantage > 0

    contract = read(p/'prepared/return240-contract.json')
    contract['env_config.yaml']['new'] = canonical(env)
    (p/'prepared/return240-contract.json').write_text(json.dumps(contract, indent=2))
    inventory = {file.relative_to(p).as_posix(): sha(file) for file in p.rglob('*')
                 if file.is_file() and '__pycache__' not in file.parts and file.name != 'source-inventory.json'}
    (p/'source-inventory.json').write_text(json.dumps(inventory, indent=2))
    source = audit/'source.zip'
    with zipfile.ZipFile(source, 'w', zipfile.ZIP_DEFLATED) as archive:
        for name in [*inventory, 'source-inventory.json']:
            archive.write(p/name, name)
    digest = sha(source)
    current_plan.update(
        launch_suffix='_getup240_bounded_cost_init_1024',
        getup_reward=dict(form='bounded_negative_cost', cap=.99, scale=10.,
                          delay_failure_advantage=delay_failure_advantage,
                          earlier_success_advantage=earlier_success_advantage),
        source_overlays=[],
        source=dict(local=str(source), sha256=digest,
                    key='mimickit/shared240_20261111/getup_bounded_'+digest[:12]+'.zip'))
    o.save('getup', 'plan.json', current_plan)
    stage = dict(
        checkpoint=checkpoint,
        restart_selection='stage init, not interrupted latest',
        only_objective_change='bounded dense running reward',
        reward=current_plan['getup_reward'],
        unchanged=dict(physics_hz=240, policy_hz=30, worlds=1024, standing_pose_weight=50,
                       head_speed_failure=False, ee_speed_limits_m_s=cfg['getup_ee_speed_termination']['limits_m_s'],
                       failure_penalty=100, success_bonus=99))
    (audit/'stage.json').write_text(json.dumps(stage, indent=2))
    print('Prepared bounded reward from stage-init checkpoint', digest, flush=True)


def deploy_test():
    ops.lease()
    o.provision('getup')
    root = o.plan('getup')['root']
    args = [root+'/venv/bin/python', '-u', root+'/pipeline/preflight_shared240.py', root, 'getup', '1024']
    code = (f"import subprocess;from pathlib import Path;r=Path({root!r});"
            "(r/'preflight.json').unlink(missing_ok=True);(r/'preflight.log').write_text('');"
            f"f=(r/'preflight.log').open('ab');p=subprocess.Popen({args!r},cwd=r,stdout=f,stderr=subprocess.STDOUT,start_new_session=True);print(p.pid)")
    print('Preflight PID', o.remote(code), flush=True)


def wait_preflight():
    root = o.plan('getup')['root']
    deadline = time.time()+1200
    while time.time() < deadline:
        result = json.loads(o.remote(
            f"from pathlib import Path;import json;r=Path({root!r});p=r/'preflight.json';"
            "print(json.dumps(dict(done=p.exists(),result=json.loads(p.read_text()) if p.exists() else None,tail=(r/'preflight.log').read_text()[-1200:])))"))
        print(result['tail'], flush=True)
        if result['done']:
            assert result['result']['passed'] and result['result']['worlds'] == 1024
            return
        time.sleep(20)
    raise TimeoutError('Full-shape get-up preflight did not finish')


def launch():
    ops.lease()
    active = read(s/'active_run.json')
    root = active['root']
    assert o.remote(f"from pathlib import Path;print(Path('/proc/{active['pid']}').exists())").strip() == 'False'
    history = s/'history'/active['run']
    history.mkdir(parents=True, exist_ok=True)
    observer = read(s/'observer.json') if (s/'observer.json').exists() else None
    if observer:
        stop_local(observer['pid'], ['bridge.py', active['run']])
    for name in ('active_run.json', 'observer.json', 'production-verified.json', 'preflight.json', 'replayer-verified.json'):
        if (s/name).exists():
            (s/name).replace(history/name)
    o.launch('getup', hold_guard_lease=True)
    rows = [read(o.state(kind)/'active_run.json') for kind in ('loco', 'getup')]
    print(o.remote("from pathlib import Path;Path('/workspace/training-watchdog/active-pair.json').write_text("+
                   repr(json.dumps(dict(trainers=rows)))+");print('Pair guard manifest updated')"))
    control = dict(pod_id=o.cloud.state()['pod_id'], hard_stop_unix=4102444800,
                   until_stopped=True, shared_gpu=True)
    (o.owner.OUT/'runtime_control.json').write_text(json.dumps(control))
    o.save('getup', 'runtime_control.json', control)
    print(o.remote("from pathlib import Path;Path('/workspace/mimickit_trial/runtime_control.json').write_text("+
                   repr(json.dumps(control))+")"))
    import observe_shared60 as observer_ops
    observer_ops.bridges()


def verify():
    import observe_shared60 as observer_ops
    before = read(s/'active_run.json')
    time.sleep(45)
    ops.status()
    observer_ops.verify('getup')
    observer_ops.verify_replay('getup')
    after = read(s/'active_run.json')
    assert before['run'] == after['run']
    observer_ops.verify('loco')
    release_lease(o.cloud)
    print('Bounded-reward get-up and retained locomotion verified; lease released', flush=True)


if __name__ == '__main__':
    globals()[sys.argv[1]]()
