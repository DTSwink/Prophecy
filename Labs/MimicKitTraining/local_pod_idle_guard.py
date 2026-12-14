"""Independent idle-pod fallback; no S3 dependency and no app schedule."""
import argparse,json,os,shlex,time
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--state-dir',type=Path,required=True);p.add_argument('--pod',required=True);a=p.parse_args()
os.environ['MIMICKIT_STATE_DIR']=str(a.state_dir)
import cloud
from local_process import ServiceLock
from billing_stop import stop_and_confirm
from pod_idle_guard import should_stop

with ServiceLock(a.state_dir/('idle-guard-'+a.pod+'.lock')):
    idle=None
    while True:
        state=cloud.state()
        if state['pod_id']!=a.pod:break
        try:
            try:
                provider=cloud.rp.request_json('GET','/pods/'+a.pod)
            except Exception:
                provider=(cloud.graphql(f'query {{ pod(input: {{ podId: "{a.pod}" }}) {{ id desiredStatus }} }}').get('pod') or {})
            if provider.get('desiredStatus')=='EXITED':break
            code="import sys,json;sys.path.insert(0,'/workspace/training-watchdog');from pod_idle_guard import live_trainers;print(json.dumps(live_trainers()))"
            live=json.loads(cloud.ssh('python -c '+shlex.quote(code),timeout=15))
            control=json.loads((a.state_dir/'pod-idle-guard.json').read_text())
            stop,idle=should_stop(time.time(),live,control.get('lease',{}),idle,grace=30)
            if stop:
                stop_and_confirm(a.pod,cloud.rp.load_api_key(),a.state_dir/'local-idle-stop.json','Local independent guard: no trainers remain')
                break
        except Exception as error:
            print(type(error).__name__,flush=True) # Remote guard remains authoritative during Internet loss.
        time.sleep(15)
