"""Pod-wide idle shutdown, independent of trainer exits and checkpoint storage.

One guard covers every train.py process on a shared pod. A bounded, explicit
startup lease permits setup/restarts; retain_allocation never disables shutdown.
No S3 uploads precede stopping billing.
"""
import argparse,json,time
from pathlib import Path
from billing_stop import stop_and_confirm

def live_trainers(proc_root=Path('/proc')):
    result=[]
    for p in proc_root.iterdir():
        if not p.name.isdigit():continue
        try:
            args=(p/'cmdline').read_bytes().split(b'\0')
            stat=(p/'stat').read_text()
        except OSError:continue
        if stat.rsplit(')',1)[-1].strip().startswith('Z'):continue
        if any(a.startswith(b'/workspace/') and a.endswith(b'/pipeline/train.py') for a in args):
            result.append(int(p.name))
    return result

def should_stop(now, live, lease, idle_since, grace=15):
    if live:return False,None
    # A lease is bounded from creation; a far-future runtime deadline is NOT a lease.
    until=min(float(lease.get('until',0)),float(lease.get('created',0))+1200)
    if now<until:return False,None
    idle_since=now if idle_since is None else idle_since
    return now-idle_since>=grace,idle_since

def main():
    p=argparse.ArgumentParser();p.add_argument('--private',required=True,type=Path)
    p.add_argument('--state-dir',type=Path,default=Path('/workspace/training-watchdog'));a=p.parse_args()
    a.state_dir.mkdir(parents=True,exist_ok=True)
    private=json.loads(a.private.read_text());idle=None
    while True:
        try:lease=json.loads((a.state_dir/'startup-lease.json').read_text())
        except (OSError,ValueError):lease={}
        live=live_trainers();now=time.time();stop,idle=should_stop(now,live,lease,idle)
        try:
            (a.state_dir/'status.json').write_text(json.dumps(dict(pod=private['pod_id'],time=now,trainers=live,idle_since=idle,stop=stop)))
        except OSError:pass # A full disk must never prevent shutdown.
        if stop:
            stop_and_confirm(private['pod_id'],private['runpod_api_key'],a.state_dir/'stopped.json','No training processes remain on owned GPU')
            return
        time.sleep(5)

if __name__=='__main__':main()
