"""Stop this owned GPU if either member of its training pair exits."""
import json,time
from pathlib import Path
from billing_stop import stop_and_confirm

def alive(a):
    p=Path('/proc')/str(a['pid'])
    try:
        args=(p/'cmdline').read_bytes().split(b'\0')
        return a['run'].encode() in args and not (p/'stat').read_text().rsplit(')',1)[-1].strip().startswith('Z')
    except OSError:return False

def main():
    root=Path('/workspace/training-watchdog')
    private=json.loads(Path('/workspace/mimickit_trial/private.json').read_text())
    while True:
        manifest=json.loads((root/'active-pair.json').read_text())
        try:lease=json.loads((root/'startup-lease.json').read_text())
        except (OSError,ValueError):lease={}
        until=min(float(lease.get('until',0)),float(lease.get('created',0))+1200)
        rows=manifest['trainers']
        failed=[a for a in rows if not alive(a) or (Path(a['root'])/'runs'/a['run']/'failure.json').exists()]
        if failed and time.time()>=until:
            for a in rows:
                if alive(a):
                    try:(Path(a['root'])/'runs'/a['run']/'stop.request').write_text('Paired trainer stopped; save final checkpoint and stop billing')
                    except OSError:pass
            deadline=time.time()+120
            while time.time()<deadline and any(alive(a) for a in rows):time.sleep(2)
            stop_and_confirm(private['pod_id'],private['runpod_api_key'],root/'pair-stopped.json',
                             'Paired trainer exited: '+','.join(a['run'] for a in failed))
            return
        time.sleep(10)
if __name__=='__main__':main()
