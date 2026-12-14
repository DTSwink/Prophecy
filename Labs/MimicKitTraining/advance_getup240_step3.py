"""Historical EE-speed stage, from latest recovery weights, on the retained GPU."""
import sys,json,shutil,zipfile
from pathlib import Path
import yaml
import reenact_getup240 as r
r.audit=r.s/'step3-ee-20261111'
o=r.o

def stop():
    r.ops.lease();a=r.read(r.s/'active_run.json');assert 'step2_thightwist45' in a['run']
    d=a['root']+'/runs/'+a['run']
    print(o.remote(f"from pathlib import Path;p=Path({d!r})/'stop.request';p.write_text('User requested step3 EE speed curriculum. Save final checkpoint; retain locomotion and shared GPU.');print(p)"))

def prepare():
    before=r.audit/'before';assert not before.exists();before.mkdir()
    for name in ('plan.json','active_run.json','observer.json'):shutil.copy2(r.s/name,before/name)
    shutil.copytree(r.p/'prepared',before/'prepared')
    cp=r.read(r.audit/'stopped-checkpoint.json');assert r.sha(Path(cp['local']))==cp['sha256']
    env=yaml.safe_load((r.p/'prepared/env_config.yaml').read_text());original=json.loads(json.dumps(env));cfg=env['perturbed_motion']
    assert cfg['getup_position_mse_weight']==10. and cfg['getup_thigh_twist_regularizer']['weight']==31.847506251391177
    assert 'getup_ee_speed_termination' not in cfg and 'getup_head_speed_termination' not in cfg
    archived=yaml.safe_load((r.s/'reenact-20261111/before/prepared/env_config.yaml').read_text())
    spec=archived['perturbed_motion']['getup_ee_speed_termination'];cfg['getup_ee_speed_termination']=spec
    assert spec['first_tick']==1 and spec['limits_m_s']==dict(hands=5.917695817531122,feet=4.925053372082168)
    (r.p/'prepared/env_config.yaml').write_text(yaml.safe_dump(env,sort_keys=False))
    contract={}
    with zipfile.ZipFile(cp['local']) as z:
        assert z.testzip() is None
        for kind in ('env','engine','agent'):
            name=kind+'_config.yaml'
            old=yaml.safe_load(z.read(name).decode().replace('/workspace/mimickit_trial',o.plan('getup')['root']))
            new=yaml.safe_load((r.p/'prepared'/name).read_text());assert old==(original if kind=='env' else new),name
            contract[name]=dict(old=r.canonical(old),new=r.canonical(new))
    (r.p/'prepared/return240-contract.json').write_text(json.dumps(contract,indent=2))
    f=r.p/'pipeline/preflight_shared240.py';text=f.read_text()
    old='assert e._thigh_twist_enabled and not e._head_speed_settings and not e._ee_speed_settings'
    assert text.count(old)==1
    text=text.replace(old,'assert e._thigh_twist_enabled and not e._head_speed_settings and e._ee_speed_settings')
    text=text.replace('thigh_cost=True,ee_speed_failure=False','thigh_cost=True,ee_speed_failure=True');f.write_text(text)
    inv={f.relative_to(r.p).as_posix():r.sha(f) for f in r.p.rglob('*') if f.is_file() and '__pycache__' not in f.parts and f.name!='source-inventory.json'}
    (r.p/'source-inventory.json').write_text(json.dumps(inv,indent=2));archive=r.audit/'source.zip'
    with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as z:
        for name in [*inv,'source-inventory.json']:z.write(r.p/name,name)
    digest=r.sha(archive);plan=o.plan('getup')
    plan.update(checkpoint=cp,ee_speed_termination=spec,launch_suffix='_getup240_step3_ee_speed_1024',source_overlays=[],
                source=dict(local=str(archive),sha256=digest,key='mimickit/shared240_20261111/getup_step3_'+digest[:12]+'.zip'))
    o.save('getup','plan.json',plan)
    (r.audit/'stage.json').write_text(json.dumps(dict(stage=3,checkpoint=cp,only_change='root-relative hand/foot speed termination',settings=spec,standing_pose_weight=10,head_speed_failure=False,physics_hz=240),indent=2))
    print('Step3 prepared from latest final; sole change EE-speed failure',flush=True)

def verify():
    import observe_shared60 as obs
    import verify_getup_ee_speed as ee
    obs.verify('getup');obs.verify_replay('getup');ee.main()
    shutil.copy2(r.s/'ee-speed-replayer-verified.json',r.audit/'ee-speed-replayer-verified.json')
    obs.verify('loco');obs.verify_replay('loco')
    from install_pod_idle_guard import release_lease
    release_lease(o.cloud)
    print('Step3 and both streams verified; EE replay geometry/failure checks passed; lease released')

if __name__=='__main__':
    action=sys.argv[1]
    if action in ('pin','deploy_test','launch'):getattr(r,action)()
    else:globals()[action]()
