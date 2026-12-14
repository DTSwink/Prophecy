"""Reserve the next replay's cost; preserve all tested learning changes."""
import ast,json,shutil,sys
import deploy_progress_learning as h
base=h.D
h.D=base/'budget-reserve';h.j.D=h.D;h.j.c.D=h.D;h.j.x.D=h.D

def prepare():
    h.D.mkdir(exist_ok=True)
    assert not (h.D/'previous-run.json').exists()
    for name in ('gpu-tests.json','cpu-tests.json'):
        shutil.copy2(base/name,h.D/name)
    source=(h.d.ROOT/'Labs/RoboticMotionAE/progress_policy.py').read_text()
    tree=ast.parse(source)
    fn=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='replay_budget_ready')
    scope={};exec(compile(ast.Module(body=[fn],type_ignores=[]),'budget-test','exec'),scope)
    ready=scope['replay_budget_ready']
    assert ready(0,0,0,0)
    assert not ready(600,13,13,1) and not ready(1000,13,13,1)
    assert ready(1400,13,13,1)
    # Cost variability, 600s requested cadence. After bootstrap, every admitted
    # capture remains below 2%, including its complete cost charged immediately.
    spent=13.;peak=13.;count=1;last=0;starts=[]
    for elapsed in range(1,20001):
        if elapsed-last>=600 and ready(elapsed,spent,peak,count):
            cost=(10.,12.,13.,14.)[count%4]
            spent+=cost;peak=max(peak,cost);count+=1;last=elapsed
            assert spent/elapsed<=.02
            starts.append(elapsed)
    assert len(starts)>10
    h.d.write(h.D/'budget-tests.json',dict(passed=True,captures=count,first_admitted=starts[0],starts=starts))
    h.d.write(h.D/'previous-run.json',json.loads((h.d.OUT/'active_run.json').read_text()))
    for name in ('agent_config.yaml','env_config.yaml','engine_config.yaml'):
        p=h.D/'before/prepared'/name;p.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(h.d.P/'prepared'/name,p)
    h.d.cloud.rp.scp(h.d.cloud.state()['connection'],h.d.P/'pipeline/progress_policy.py',h.R+'/progress-preflight/package/pipeline/progress_policy.py',timeout=30)
    h.stop()

if __name__=='__main__':
    action=sys.argv[1]
    if action=='prepare':prepare()
    else:getattr(h,action)()
