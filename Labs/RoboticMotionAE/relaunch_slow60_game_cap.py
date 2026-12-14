"""Resume clean52725 after verified gameplay-cap preflight; preserve retained disks."""
import json,sys,time,shlex,subprocess
from pathlib import Path
import deploy_slow_policy as d
from local_process import ServiceLock
from install_pod_idle_guard import release_lease
D=d.OUT/'physics60-20261109';R='/workspace/mimickit_trial'

def finalize():
    names=['game-cap-tests','game-cap-packaged-tests','game-cap-projection-tests','migration-tests','cpu-tests']
    tests={name:json.loads((D/(name+'.json')).read_text()) for name in names}
    assert all(v['passed'] for v in tests.values())
    long=tests['game-cap-tests'];short=tests['game-cap-packaged-tests']
    assert long['resumed_updates']==100 and long['worlds']==2048 and long['samples_checked']==6553600
    assert short['resumed_updates']==2 and short['resume']['iteration_offset']==52726
    assert long['motor_diagnostics']['disabled_motor_max_nm']==0 and long['peak_dof_speed']<500
    assert short['motor_diagnostics']['disabled_motor_max_nm']==0 and short['peak_dof_speed']<500
    report=dict(kind='native60_gameplay_angular_cap',passed=True,resume_iteration=52725,
        physics_hz=60,policy_hz=30,worlds=2048,tests=tests,verified_unix=time.time())
    d.write(d.OUT/'preflight.json',report)
    d.bundle()
    print('Validated source archived and independently read back; ready for RTX4000Ada')

def preflight():
    v=json.loads((d.OUT/'preflight.json').read_text())
    assert v['passed'] and v['kind']=='native60_gameplay_angular_cap'
    assert v['resume_iteration']==52725
    inv=json.loads((d.P/'source-inventory.json').read_text())
    for n,h in inv.items():assert d.sha(d.P/n)==h,n
    return v

def allocate():
    preflight()
    with ServiceLock(D/'allocation.lock'):
        old=d.cloud.state()
        assert d.cloud.rp.request_json('GET','/pods/'+old['pod_id'])['desiredStatus']=='EXITED'
        live=[p for p in d.cloud.rp.request_json('GET','/pods') if p.get('desiredStatus')=='RUNNING' and p.get('name','').startswith('mimickit-slow60-gamecap-')]
        if live:
            assert len(live)==1
            p=live[0];assert 0<float(p['costPerHr'])<=.29
            d.cloud.save(dict(pod_id=p['id'],name=p['name'],gpu='NVIDIA RTX 4000 Ada Generation',cost_per_hour=p['costPerHr'],created_unix=time.time(),max_initial_runtime_seconds=1200))
        else:
            d.write(D/('retained-'+old['pod_id']+'.json'),old);(d.OUT/'pod.json').unlink()
            try:
                for kind in ('COMMUNITY','SECURE'):
                    try:d.cloud.allocate('NVIDIA RTX 4000 Ada Generation',.29,kind,1200,'mimickit-slow60-gamecap-'+str(int(time.time()))+'-'+kind.lower());break
                    except Exception as e:
                        print(kind,str(e)[:250],flush=True)
                        if (d.OUT/'pod.json').exists():raise
                else:raise RuntimeError('RTX4000Ada unavailable')
            finally:
                if not (d.OUT/'pod.json').exists():d.cloud.save(old)
        d.write(d.OUT/'runtime_control.json',dict(pod_id=d.cloud.state()['pod_id'],hard_stop_unix=time.time()+1200,setup_watchdog=True))
        with (D/'setup-guard.log').open('ab') as log:
            subprocess.Popen([sys.executable,str(d.ROOT/'Labs/MimicKitTraining/local_guard.py')],stdout=log,stderr=log,creationflags=subprocess.CREATE_NO_WINDOW)

def setup():
    preflight();d.setup()

def restore():
    preflight()
    cp=json.loads((D/'resume-checkpoint.json').read_text())
    assert cp['verified'] and cp['iteration']==52725
    assert d.sha(cp['local'])==cp['sha256']
    code='''import json,hashlib,zipfile,boto3
from pathlib import Path
r=Path('/workspace/mimickit_trial');cp=CHECKPOINT
assert (r/'runtime-cache-restored.json').exists() and (r/'runtime-freeze.txt').is_file()
for n,h in json.loads((r/'source-inventory.json').read_text()).items():assert hashlib.sha256((r/n).read_bytes()).hexdigest()==h,n
c=boto3.client('s3',**json.loads((r/'private.json').read_text())['s3']);p=Path(cp['path']);p.parent.mkdir(parents=True,exist_ok=True)
c.download_file('aj7d2jzwuq',cp['backup']['key'],str(p))
assert hashlib.sha256(p.read_bytes()).hexdigest()==cp['sha256']
with zipfile.ZipFile(p) as z:assert z.testzip() is None and {'model.pt','resume_state.pt'}.issubset(z.namelist())
print(json.dumps(dict(checkpoint=str(p),sha256=cp['sha256'],verified=True)))
'''.replace('CHECKPOINT',repr(cp))
    print(d.cloud.ssh(R+'/venv/bin/python -c '+shlex.quote(code),timeout=120))
    d.cloud.rp.scp(d.cloud.state()['connection'],d.ROOT/'Labs/RoboticMotionAE/verify_disabled_replay.py',R+'/verify_disabled_replay.py',timeout=30)

def launch():
    preflight();cp=json.loads((D/'resume-checkpoint.json').read_text())
    d.launch(cp['path'],8,'physics60gamecap',replay_interval_seconds=600,hold_guard_lease=True)
    d.observe()

def verify():
    preflight();d.verify()
    a=json.loads((d.OUT/'active_run.json').read_text())
    code='''import json,sys,time
from pathlib import Path
r=Path('/workspace/mimickit_trial');p=r/'runs'/NAME;sys.path[:0]=[str(r),str(r/'pipeline'),str(r/'MimicKit/mimickit')]
from verify_disabled_replay import verify
replay=verify(p/'replay.npz');resume=json.loads((p/'resume.json').read_text());physics=json.loads((p/'native_physics.json').read_text())
assert resume['iteration_offset']==52726 and resume['optimizer_restored'] and resume['normalizer_restored']
assert physics['physics_hz']==60 and physics['policy_hz']==30
assert abs(physics['gameplay_body_angular_speed_limit_rad_s']-62.831851959228516)<1e-6
assert physics['motor_integration']=='bounded_implicit_joint_solve'
print(json.dumps(dict(replay=replay,resume=resume,physics=physics,verified_unix=time.time())))
'''.replace('NAME',repr(a['run']))
    result=json.loads(d.cloud.ssh(R+'/venv/bin/python -c '+shlex.quote(code),timeout=90))
    d.write(D/'game-cap-production-verified.json',result)
    release_lease(d.cloud)
    print('Slow-loco60 gameplay-cap training and replay verified')

if __name__=='__main__':globals()[sys.argv[1]]()
