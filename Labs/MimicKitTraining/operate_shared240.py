"""Current objectives on archived robot physics; reuse the stopped slow GPU."""
import json,sys,time,shlex,shutil,subprocess
from pathlib import Path
import operate_shared60 as o
from install_pod_idle_guard import install,release_lease
o.OUT=o.ROOT/'Saved/MimicKitShared240'
# Retain the existing allocation and its independent billing guards.
o.owner.OUT=o.ROOT/'Saved/MimicKitSlowLoco'
o.cloud.OUT=o.owner.OUT
o.remote=o.remote_venv

def lease():
    s=o.cloud.state()
    active=[json.loads((o.state(k)/'active_run.json').read_text()) for k in ('loco','getup')
            if (o.state(k)/'active_run.json').exists()]
    assert active and all(row['pod']==s['pod_id'] for row in active)
    provider=o.cloud.rp.request_json('GET','/pods/'+s['pod_id'])
    assert provider['desiredStatus']=='RUNNING' and float(provider['costPerHr'])<=.29
    control=dict(pod_id=s['pod_id'],hard_stop_unix=time.time()+1200,setup_watchdog=True)
    (o.owner.OUT/'runtime_control.json').write_text(json.dumps(control))
    print(o.remote("from pathlib import Path;import json,shutil;r=Path('/workspace/mimickit_trial');(r/'runtime_control.json').write_text("+repr(json.dumps(control))+");print('Disk',shutil.disk_usage('/workspace'));print('Lease renewed')"))
    install(o.cloud,lease_seconds=1200)

def stage():
    lease()
    from backup import verified_readback
    c=o.cloud.s3()
    for k in ['loco','getup']:
        p=o.plan(k);verified_readback(c,o.cloud.rp.VOLUME_ID,p['checkpoint']['key'],p['checkpoint']['sha256'])
        o.provision(k)
        # Until-stopped controls for bridges and scoped trainers; setup idle lease stays bounded.
        control=dict(pod_id=o.cloud.state()['pod_id'],hard_stop_unix=4102444800,until_stopped=True,shared_gpu=True)
        o.save(k,'runtime_control.json',control)

def test():
    lease()
    for k in ['loco','getup']:
        p=o.plan(k);r=p['root']
        args=[r+'/venv/bin/python','-u',r+'/pipeline/preflight_shared240.py',r,k,str(p['worlds'])]
        code=f"import subprocess;from pathlib import Path;r=Path({r!r});f=(r/'preflight.log').open('wb');p=subprocess.Popen({args!r},cwd=r,stdout=f,stderr=subprocess.STDOUT,start_new_session=True);print(p.pid)"
        print(k,'preflight PID',o.remote(code),flush=True)

def poll():
    for k in ['loco','getup']:
        r=o.plan(k)['root']
        print(k,o.remote(f"from pathlib import Path;import json;r=Path({r!r});p=r/'preflight.json';print('PASS',json.loads(p.read_text())['passed'] if p.exists() else False);print((r/'preflight.log').read_text()[-1500:])"),flush=True)

def launch():
    lease()
    for k in ['loco','getup']:o.launch(k,hold_guard_lease=True)
    control=dict(pod_id=o.cloud.state()['pod_id'],hard_stop_unix=4102444800,until_stopped=True,shared_gpu=True)
    (o.owner.OUT/'runtime_control.json').write_text(json.dumps(control))
    print(o.remote("from pathlib import Path;Path('/workspace/mimickit_trial/runtime_control.json').write_text("+repr(json.dumps(control))+")"))
    import observe_shared60 as obs
    obs.bridges()
    pairguard()

def pairguard():
    rows=[json.loads((o.state(k)/'active_run.json').read_text()) for k in ['loco','getup']]
    path='/workspace/training-watchdog/shared_pair_guard.py'
    o.cloud.rp.scp(o.cloud.state()['connection'],Path(__file__).with_name('shared_pair_guard.py'),path,timeout=30)
    code=f"import json,subprocess;from pathlib import Path;r=Path('/workspace/training-watchdog');(r/'active-pair.json').write_text({json.dumps(dict(trainers=rows))!r});f=(r/'pair-guard.log').open('ab');p=subprocess.Popen(['python',{path!r}],stdout=f,stderr=f,start_new_session=True);print(p.pid)"
    print('Pair exit guard',o.remote(code),flush=True)

def status():
    for k in ['loco','getup']:o.status(k)

def verify():
    import observe_shared60 as obs
    for k in ['loco','getup']:
        obs.verify(k);obs.verify_replay(k)
    release_lease(o.cloud)

def tb():
    dirs=[]
    for k,label in [('loco','Locomotion240'),('getup','Getups240')]:
        a=json.loads((o.state(k)/'active_run.json').read_text())
        path=Path('C:/Users/singerie/Documents/Cursor/stepper/training/runs')/('mimickit_'+a['run'])
        path.mkdir(exist_ok=True,parents=True);dirs.append(label+':'+str(path))
    port=8042
    cmd=[sys.executable,'-m','tensorboard.main','--logdir_spec',','.join(dirs),'--host','127.0.0.1','--port',str(port),'--reload_interval','15','--samples_per_plugin','scalars=100000','--purge_orphaned_data=false']
    with (o.OUT/'tensorboard.log').open('ab') as log:
        p=subprocess.Popen(cmd,stdout=log,stderr=log,creationflags=subprocess.CREATE_NO_WINDOW)
    (o.OUT/'tensorboard.json').write_text(json.dumps(dict(pid=p.pid,url=f'http://127.0.0.1:{port}/',logdirs=dirs)))
    print('TensorBoard',p.pid,port)

if __name__=='__main__':globals()[sys.argv[1]]()
