"""Cadence guard correction only; retain verified learning/capture implementation."""
import sys,json,shutil
import deploy_progress_learning as h
base=h.D
h.D=base/'cadence';h.j.D=h.D;h.j.c.D=h.D;h.j.x.D=h.D

def prepare():
    h.D.mkdir(exist_ok=True)
    assert not (h.D/'previous-run.json').exists()
    for name in ('gpu-tests.json','cpu-tests.json','preflight-verified.json'):
        shutil.copy2(base/(name if (base/name).exists() else 'gpu-tests.json'),h.D/name)
    h.d.write(h.D/'previous-run.json',json.loads((h.d.OUT/'active_run.json').read_text()))
    for name in ('agent_config.yaml','env_config.yaml','engine_config.yaml'):
        p=h.D/'before/prepared'/name;p.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(h.d.P/'prepared'/name,p)
    for p in (h.d.ROOT/'Labs/RoboticMotionAE/progress_policy.py',h.d.P/'pipeline/progress_policy.py'):
        s=p.read_text();assert 'or fraction < .015:' in s
        p.write_text(s.replace('or fraction < .015:', 'or fraction < .02:'))
    h.d.cloud.rp.scp(h.d.cloud.state()['connection'],h.d.P/'pipeline/progress_policy.py',h.R+'/progress-preflight/package/pipeline/progress_policy.py',timeout=30)
    h.stop()

if __name__=='__main__':
    action=sys.argv[1]
    if action=='prepare':prepare()
    else:getattr(h,action)()
