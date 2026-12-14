"""Restore the successful pre-speed-cap recovery stage, preserving live locomotion."""
import sys,json,hashlib,zipfile,shutil,time,subprocess
from pathlib import Path
import yaml
import operate_shared240 as ops
from backup import verified_readback
o=ops.o
s=o.state('getup');p=s/'package';audit=s/'reenact-20261111'

def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def canonical(v):return hashlib.sha256(json.dumps(v,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def read(f):return json.loads(f.read_text())
def stop_local(pid,required):
    cmd=f"$p=Get-CimInstance Win32_Process -Filter 'ProcessId = {int(pid)}'; if ($p) {{$p.CommandLine | ConvertTo-Json -Compress}}"
    result=subprocess.run(['powershell','-NoProfile','-Command',cmd],capture_output=True,text=True,check=True)
    if result.stdout.strip():
        line=json.loads(result.stdout)
        assert all(term in line for term in required),(pid,line)
        subprocess.run(['powershell','-NoProfile','-Command',f'Stop-Process -Id {int(pid)} -ErrorAction Stop'],check=True)

def pin():
    a=read(s/'active_run.json');d=a['root']+'/runs/'+a['run']
    b=json.loads(o.remote(f"from pathlib import Path;r=Path({d!r});assert (r/'finished.json').exists();assert not Path('/proc/{a['pid']}').exists();print((r/'backup_status.json').read_text())"))
    assert b['key'].endswith('_final.zip')
    audit.mkdir(exist_ok=True)
    f=audit/Path(b['key']).name;c=o.cloud.s3();c.download_file(o.cloud.rp.VOLUME_ID,b['key'],str(f))
    assert sha(f)==b['sha256']
    with zipfile.ZipFile(f) as z:assert z.testzip() is None
    verified_readback(c,o.cloud.rp.VOLUME_ID,b['key'],b['sha256'])
    (audit/'stopped-checkpoint.json').write_text(json.dumps(dict(b,local=str(f),previous_run=a['run']),indent=2))
    print('Preserved stopped run',f.name,b['sha256'],flush=True)

def prepare():
    assert (audit/'stopped-checkpoint.json').exists()
    assert not (audit/'before').exists()
    before=audit/'before';before.mkdir()
    for n in ['plan.json','active_run.json','observer.json','source.zip']:
        if (s/n).exists():shutil.copy2(s/n,before/n)
    shutil.copytree(p/'prepared',before/'prepared')
    historical=o.ROOT/'Saved/MimicKitShared60/getup/checkpoint_0165232_final.zip'
    with zipfile.ZipFile(historical) as z:
        env=yaml.safe_load(z.read('env_config.yaml').decode().replace('/workspace/mimickit_getup60','/workspace/mimickit_getup240').replace('/workspace/mimickit_trial','/workspace/mimickit_getup240'))
        agent=yaml.safe_load(z.read('agent_config.yaml').decode())
    current=yaml.safe_load((p/'prepared/env_config.yaml').read_text())
    expected=json.loads(json.dumps(current))
    for key in ('getup_thigh_twist_regularizer','getup_ee_speed_termination','getup_head_speed_termination'):expected['perturbed_motion'].pop(key)
    expected['perturbed_motion']['getup_position_mse_weight']=10.
    assert env==expected,'Unexpected historical setting difference'
    assert agent==yaml.safe_load((p/'prepared/agent_config.yaml').read_text())
    ec=yaml.safe_load((p/'prepared/engine_config.yaml').read_text());assert ec['sim_freq']==240
    (p/'prepared/env_config.yaml').write_text(yaml.safe_dump(env,sort_keys=False))
    contract=read(p/'prepared/return240-contract.json');contract['env_config.yaml']['new']=canonical(env)
    (p/'prepared/return240-contract.json').write_text(json.dumps(contract,indent=2))
    # Test runtime flags as well as matching the historical environment exactly.
    f=p/'pipeline/preflight_shared240.py';text=f.read_text()
    marker=" tests={}\n"
    addition=""" tests={}
 if kind=='getup':
  assert not e._thigh_twist_enabled and not e._head_speed_settings and not e._ee_speed_settings
  assert e._getup_position_weight==10.
  tests['historical_stage']=dict(position_weight=10,thigh_cost=False,ee_speed_failure=False,head_speed_failure=False,physics_hz=240)
"""
    assert text.count(marker)==1;f.write_text(text.replace(marker,addition))
    plan=o.plan('getup')
    assert plan['checkpoint']['sha256']=='0dc58150f87f1cb25816235f9e565638e9972d262b9203c5da0d14c0ea736a2b'
    assert sha(Path(plan['checkpoint']['local']))==plan['checkpoint']['sha256']
    verified_readback(o.cloud.s3(),o.cloud.rp.VOLUME_ID,plan['checkpoint']['key'],plan['checkpoint']['sha256'])
    for key in ('thigh_twist_regularizer','ee_speed_termination','head_speed_termination'):plan.pop(key,None)
    plan.update(standing_pose_weight=10,launch_suffix='_getup240_relearn_initial_spread_1024',source_overlays=[])
    inv={f.relative_to(p).as_posix():sha(f) for f in p.rglob('*') if f.is_file() and '__pycache__' not in f.parts and f.name!='source-inventory.json'}
    (p/'source-inventory.json').write_text(json.dumps(inv,indent=2))
    archive=audit/'source.zip'
    with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as z:
        for n in [*inv,'source-inventory.json']:z.write(p/n,n)
    digest=sha(archive);plan['source']=dict(local=str(archive),sha256=digest,key='mimickit/shared240_20261111/getup_relearn_'+digest[:12]+'.zip')
    o.save('getup','plan.json',plan)
    (audit/'stage.json').write_text(json.dumps(dict(stage='initial_spread',historical_config=str(historical),historical_sha256=sha(historical),exact_historical_env_and_agent=True,physics_hz=240,checkpoint=plan['checkpoint'],later_settings_preserved=str(before/'prepared/env_config.yaml'),automatic_stage_changes=False),indent=2))
    print('Prepared exact historical environment and agent with original240 physics/checkpoint',flush=True)

def deploy_test():
    ops.lease();o.provision('getup')
    r=o.plan('getup')['root']
    args=[r+'/venv/bin/python','-u',r+'/pipeline/preflight_shared240.py',r,'getup','1024']
    print(o.remote(f"import subprocess;from pathlib import Path;r=Path({r!r});(r/'preflight.json').unlink(missing_ok=True);f=(r/'preflight.log').open('wb');p=subprocess.Popen({args!r},cwd=r,stdout=f,stderr=subprocess.STDOUT,start_new_session=True);print(p.pid)"))

def launch():
    ops.lease();a=read(s/'active_run.json');r=a['root']
    assert o.remote(f"from pathlib import Path;print(Path('/proc/{a['pid']}').exists())").strip()=='False'
    h=s/'history'/a['run'];h.mkdir(parents=True,exist_ok=True)
    observer=read(s/'observer.json') if (s/'observer.json').exists() else None
    if observer:stop_local(observer['pid'],['bridge.py',a['run']])
    for n in ('active_run.json','observer.json','production-verified.json','preflight.json','replayer-verified.json'):
        if (s/n).exists():(s/n).replace(h/n)
    o.launch('getup',hold_guard_lease=True)
    # Existing guard re-reads this manifest; do not create another guard process.
    rows=[read(o.state(k)/'active_run.json') for k in ('loco','getup')]
    print(o.remote("from pathlib import Path;Path('/workspace/training-watchdog/active-pair.json').write_text("+repr(json.dumps(dict(trainers=rows)))+");print('Pair guard manifest updated')"))
    control=dict(pod_id=o.cloud.state()['pod_id'],hard_stop_unix=4102444800,until_stopped=True,shared_gpu=True)
    (o.owner.OUT/'runtime_control.json').write_text(json.dumps(control))
    o.save('getup','runtime_control.json',control)
    print(o.remote("from pathlib import Path;Path('/workspace/mimickit_trial/runtime_control.json').write_text("+repr(json.dumps(control))+")"))
    import observe_shared60 as obs
    obs.bridges()
    tb=read(o.OUT/'tensorboard.json');pid=tb['pid']
    stop_local(pid,['tensorboard.main','8042'])
    shutil.copy2(o.OUT/'tensorboard.json',audit/'tensorboard-before.json');ops.tb()

if __name__=='__main__':globals()[sys.argv[1]]()
