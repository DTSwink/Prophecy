"""Low-data local bridge: incremental TensorBoard events, small replay, no checkpoints."""

# These local I/O/viewer services do not need numerical worker pools.
# Set before NumPy/SciPy/TensorBoard imports: otherwise each process reserves
# hundreds of MB for threads on Windows. This does not change GPU training.
import os
for _thread_variable in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
    os.environ[_thread_variable] = '1'

import json
import os
import base64
import gzip
from pathlib import Path
import subprocess
import time
import argparse
import re
from datetime import datetime
import cloud
from runtime_deadline import RuntimeDeadline
from replay import convert
from local_process import ServiceLock, stop_child_tree, is_current_run
from bridge_meter import BridgeMeter

STEPPER=Path(r'C:/Users/singerie/Documents/Cursor/stepper')

def atomic_json(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    temp=path.with_suffix('.tmp');temp.write_text(json.dumps(data,separators=(',',':')));temp.replace(path)

def publish_rollout(debug,payload):
    """Keep every received capture before replacing the live pointer."""
    archive=debug/f"rollout_step_{int(payload['step']):08d}.json"
    if not archive.exists():atomic_json(archive,payload)
    captured=datetime.fromisoformat(payload['computed_at']).timestamp()
    os.utime(archive,(captured,captured))
    atomic_json(debug/'last_batch_rollout.json',payload)

def receive_file(local,item,validate=None):
    """Validate chunk continuity and the completed replay before publishing it."""
    offset=item['offset'];data=base64.b64decode(item['data'])
    target=local if local.name.startswith('events.') else local.with_suffix('.part')
    if offset and (not target.exists() or target.stat().st_size!=offset):
        raise ValueError(f'{local.name}: missing or mismatched partial download at {offset}')
    with target.open('ab' if offset else 'wb') as stream:
        stream.write(data)
    payload=None
    if item.get('complete',True):
        if validate is not None:payload=validate(target)
        if target!=local:target.replace(local)
    return payload

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--name',default='humanoid_walk_01')
    parser.add_argument('--poll-seconds',type=float,default=30);args=parser.parse_args()
    assert args.poll_seconds>=5
    assert re.fullmatch(r'[A-Za-z0-9_]+',args.name)
    run='mimickit_'+args.name
    local_root=STEPPER/'training/runs'/run
    s=cloud.state();conn=s['connection']
    geom=json.loads((cloud.OUT/'geometry.json').read_text())
    local_root.mkdir(parents=True,exist_ok=True)
    debug=local_root/'debug';debug.mkdir(exist_ok=True)
    network_path=cloud.OUT/'bridge-network.json'
    network=json.loads(network_path.read_text()) if network_path.exists() else {}
    metered=bool(network.get('metered',False))
    poll_seconds=max(args.poll_seconds,network.get('poll_seconds',30))
    meter=BridgeMeter(cloud.OUT/(args.name+'-bridge-cursor.json'),local_root,
                      int(network.get('bytes_per_hour',5*1024*1024)))
    downloaded=0;seen=meter.seen;client=None;started=time.time();final_retries=0
    deadline=RuntimeDeadline(cloud.OUT/'runtime_control.json',s['pod_id'],s['created_unix']+s['max_initial_runtime_seconds'],reserve=-180)
    try:
        while time.time()<deadline.read():
            if not is_current_run(cloud.OUT,args.name):
                print('Bridge superseded by another run',flush=True)
                break
            try:
                if metered and meter.remaining()<8192:
                    atomic_json(cloud.OUT/(args.name+'-bridge-status.json'),dict(
                        updated_unix=time.time(),state='hourly_data_budget_wait',
                        application_bytes_last_hour=meter.used(),budget_bytes_per_hour=meter.limit,
                        checkpoint_downloads=False))
                    time.sleep(poll_seconds)
                    continue
                if client is None:
                    script=network.get('remote_script','/workspace/mimickit_trial/pipeline/telemetry.py')
                    ssh=cloud.rp.ssh_base(conn)
                    ssh=ssh[:1]+['-o','ConnectTimeout=15','-o','ServerAliveInterval=30','-o','ServerAliveCountMax=2']+ssh[1:]
                    client=subprocess.Popen(ssh+['python','-u',script,args.name],
                                            stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True)
                request=dict(seen)
                if metered:
                    pending=seen.get('replay.npz',{}).get('complete') is False
                    due=time.time()-meter.data.get('last_replay_unix',0)>=network.get('replay_seconds',1800)
                    allow_replay=(pending or due) and meter.remaining()>262144
                    request['__control__']=dict(allow_replay=allow_replay,
                        replay_budget_bytes=max(0,meter.remaining()-262144),
                        max_response_bytes=min(1048576,max(256,meter.remaining()-len(json.dumps(request))-4096-(262144 if allow_replay else 0))))
                message=json.dumps(request,separators=(',',':'))+'\n'
                meter.charge(len(message))
                client.stdin.write(message);client.stdin.flush()
                line=client.stdout.readline()
                if not line:raise ConnectionError('Telemetry SSH connection closed')
                downloaded+=len(line)
                meter.charge(len(line))
                files=json.loads(gzip.decompress(base64.b64decode(line)))
                errors=[]
                for name,item in files.items():
                    local=local_root/name
                    try:
                        payload=receive_file(local,item,
                            (lambda path:convert(path,geom,run)) if name=='replay.npz' else None)
                        if payload is not None:publish_rollout(debug,payload)
                        seen[name]=dict(version=item['version'],size=item['offset']+len(base64.b64decode(item['data'])),complete=item.get('complete',True))
                        if name=='replay.npz' and item.get('complete',True):
                            meter.data['last_replay_unix']=time.time()
                    except Exception as error:
                        # Retry the WHOLE file, not its final chunk. Keep other telemetry flowing.
                        seen.pop(name,None)
                        errors.append(f'{name}: {type(error).__name__}: {error}')
                meter.save()
                finished=(local_root/'finished.json').exists() or (local_root/'failure.json').exists()
                warning=local_root/'solver_warnings.json'
                if warning.exists() and (debug/'last_batch_rollout.json').exists():
                    detail=json.loads(warning.read_text())
                    payload=json.loads((debug/'last_batch_rollout.json').read_text())
                    if payload.setdefault('metadata',{}).get('solver_warning')!=detail:
                        payload['metadata']['solver_warning']=detail
                        atomic_json(debug/'last_batch_rollout.json',payload)
                alerts=[]
                for alert in ['failure.json','numerical_failure.json','backup_errors.json']:
                    if (local_root/alert).exists():alerts.append(dict(source=alert,detail=json.loads((local_root/alert).read_text())))
                if alerts:
                    if (debug/'last_batch_rollout.json').exists():
                        payload=json.loads((debug/'last_batch_rollout.json').read_text())
                        payload.setdefault('metadata',{})['training_health']=dict(state='ERROR',alerts=alerts)
                        atomic_json(debug/'last_batch_rollout.json',payload)
                    if not (local_root/'alert_announced.json').exists():
                        print('TRAINING ALERT '+args.name+': '+json.dumps(alerts),flush=True)
                        if os.name=='nt':
                            import winsound
                            try:winsound.MessageBeep(winsound.MB_ICONHAND)
                            except (OSError,RuntimeError):pass  # Muted/unavailable audio must not block telemetry.
                        atomic_json(local_root/'alert_announced.json',alerts)
                if not finished:
                    atomic_json(debug/'training.active.json',dict(pid=os.getpid(),kind='remote_mimickit'))
                else:
                    (debug/'training.active.json').unlink(missing_ok=True)
                atomic_json(cloud.OUT/(args.name+'-bridge-status.json'),dict(downloaded_bytes=downloaded,elapsed_seconds=time.time()-started,
                            updated_unix=time.time(),finished=finished,checkpoint_downloads=False,
                            metered=metered,application_bytes_last_hour=meter.used(),budget_bytes_per_hour=meter.limit if metered else None,
                            poll_seconds=poll_seconds,replay_seconds=network.get('replay_seconds'),
                            last_replay_unix=meter.data.get('last_replay_unix')))
                error_path=cloud.OUT/(args.name+'-bridge-error.txt')
                if errors:error_path.write_text('\n'.join(errors))
                else:error_path.unlink(missing_ok=True)
                if finished:
                    # A completion/failure receipt can arrive in the FIRST
                    # chunk of a larger final replay. Drain it before exiting.
                    # Retry corrupt final downloads a bounded number of times.
                    pending=any(item.get('complete') is False for item in seen.values())
                    if errors:final_retries+=1
                    if (not pending and not errors) or final_retries>=3:break
                    if not metered:continue
            except Exception as error:
                (cloud.OUT/(args.name+'-bridge-error.txt')).write_text(f'{type(error).__name__}: {error}')
                if client:stop_child_tree(client)
                client=None
            time.sleep(poll_seconds)
    finally:
        if client:stop_child_tree(client)
        (debug/'training.active.json').unlink(missing_ok=True)

if __name__=='__main__':
    with ServiceLock(cloud.OUT/'bridge.lock'):
        main()
