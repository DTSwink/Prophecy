"""Resume latest recovery at the historical thigh-twist stage; preserve locomotion."""
import sys,json,shutil,zipfile
from pathlib import Path
import yaml
import reenact_getup240 as r
r.audit=r.s/'step2-thigh-20261111'
o=r.o

def stop():
    r.ops.lease();a=r.read(r.s/'active_run.json')
    assert 'relearn_initial_spread' in a['run']
    d=a['root']+'/runs/'+a['run']
    print(o.remote(f"from pathlib import Path;p=Path({d!r})/'stop.request';p.write_text('User requested step2 thigh-twist curriculum. Save latest final checkpoint; preserve shared GPU and locomotion.');print(p)"))

def prepare():
    r.audit.mkdir(exist_ok=True);before=r.audit/'before';assert not before.exists();before.mkdir()
    for name in ('plan.json','active_run.json','observer.json'):
        shutil.copy2(r.s/name,before/name)
    shutil.copytree(r.p/'prepared',before/'prepared')
    cp=r.read(r.audit/'stopped-checkpoint.json')
    assert r.sha(Path(cp['local']))==cp['sha256']
    env=yaml.safe_load((r.p/'prepared/env_config.yaml').read_text())
    original=json.loads(json.dumps(env))
    cfg=env['perturbed_motion']
    assert cfg['getup_position_mse_weight']==10.
    for key in ('getup_thigh_twist_regularizer','getup_ee_speed_termination','getup_head_speed_termination'):assert key not in cfg
    archived=yaml.safe_load((r.s/'reenact-20261111/before/prepared/env_config.yaml').read_text())
    cfg['getup_thigh_twist_regularizer']=archived['perturbed_motion']['getup_thigh_twist_regularizer']
    assert cfg['getup_thigh_twist_regularizer']['weight']==31.847506251391177
    assert cfg['getup_thigh_twist_regularizer']['limit_degrees']==45.
    (r.p/'prepared/env_config.yaml').write_text(yaml.safe_dump(env,sort_keys=False))
    # Bind this exact final checkpoint to the sole authorized configuration change.
    contract={}
    with zipfile.ZipFile(cp['local']) as z:
        assert z.testzip() is None
        for kind in ('env','engine','agent'):
            name=kind+'_config.yaml'
            old=yaml.safe_load(z.read(name).decode().replace('/workspace/mimickit_trial',o.plan('getup')['root']))
            new=yaml.safe_load((r.p/'prepared'/name).read_text())
            assert old==(original if kind=='env' else new),name
            contract[name]=dict(old=r.canonical(old),new=r.canonical(new))
    (r.p/'prepared/return240-contract.json').write_text(json.dumps(contract,indent=2))
    f=r.p/'pipeline/preflight_shared240.py';text=f.read_text()
    text=text.replace('assert not e._thigh_twist_enabled and not e._head_speed_settings and not e._ee_speed_settings','assert e._thigh_twist_enabled and not e._head_speed_settings and not e._ee_speed_settings')
    text=text.replace('position_weight=10,thigh_cost=False','position_weight=10,thigh_cost=True')
    text=text.replace('for i in range(4):','for i in range(2):')
    f.write_text(text)
    inv={f.relative_to(r.p).as_posix():r.sha(f) for f in r.p.rglob('*') if f.is_file() and '__pycache__' not in f.parts and f.name!='source-inventory.json'}
    (r.p/'source-inventory.json').write_text(json.dumps(inv,indent=2))
    archive=r.audit/'source.zip'
    with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as z:
        for name in [*inv,'source-inventory.json']:z.write(r.p/name,name)
    digest=r.sha(archive);plan=o.plan('getup')
    plan.update(checkpoint=cp,thigh_twist_regularizer=True,launch_suffix='_getup240_step2_thightwist45_1024',source_overlays=[],
                source=dict(local=str(archive),sha256=digest,key='mimickit/shared240_20261111/getup_step2_'+digest[:12]+'.zip'))
    o.save('getup','plan.json',plan)
    (r.audit/'stage.json').write_text(json.dumps(dict(stage=2,checkpoint=cp,only_change='thigh-twist regularizer',settings=cfg['getup_thigh_twist_regularizer'],standing_pose_weight=10,ee_head_speed_failures=False,physics_hz=240),indent=2))
    print('Step2 prepared; latest final checkpoint; sole change thigh-twist cost',flush=True)

def verify():
    import observe_shared60 as obs
    import urllib.request,numpy as np
    obs.verify('getup');obs.verify_replay('getup')
    a=r.read(r.s/'active_run.json');v=r.read(r.s/'production-verified.json')
    with urllib.request.urlopen('http://127.0.0.1:8021/api/rollout?run=mimickit_'+a['run'],timeout=30) as response:d=json.load(response)
    rows=[]
    for row in d['rows']:
        m=row['evaluation'];spec=m['thigh_twist_regularizer']
        angles=np.asarray(m['frame_thigh_twist_degrees']);cost=np.asarray(m['frame_losses']['thigh_twist_excess'])
        raw=np.maximum(np.abs(np.deg2rad(angles))-np.pi/4,0.)**2
        np.testing.assert_allclose(cost[1:],spec['weight']*raw[1:].mean(-1),atol=2e-4,rtol=2e-4)
        assert spec['weight']==31.847506251391177
        rows.append(dict(label=row['clip_name'],frames=len(cost),max_loss=float(cost.max())))
    assert any(x['max_loss']>0 for x in rows)
    (r.audit/'replay-loss-verified.json').write_text(json.dumps(dict(run=a['run'],step=d['step'],rows=rows,verified=True),indent=2))
    obs.verify('loco');obs.verify_replay('loco')
    from install_pod_idle_guard import release_lease
    release_lease(o.cloud)
    print('Step2 advancing; both replays/backups verified; per-frame thigh loss verified; lease released')

if __name__=='__main__':
    action=sys.argv[1]
    if action in ('pin','deploy_test','launch'):getattr(r,action)()
    else:globals()[action]()
