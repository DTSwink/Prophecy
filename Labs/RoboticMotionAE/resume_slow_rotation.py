"""Owned slow-loco checkpoint-first rotation curriculum continuation."""
import json,sys,shlex,time
from pathlib import Path
import resume_slow_velocity10 as old
d=old.d;D=d.OUT/'rotation-curriculum-20261110';old.D=D;remote=old.remote;R=old.R
def stop():
 from install_pod_idle_guard import install
 install(d.cloud,lease_seconds=1200)
 control=dict(pod_id=d.cloud.state()['pod_id'],hard_stop_unix=time.time()+1200,setup_watchdog=True)
 d.write(d.OUT/'runtime_control.json',control)
 a=json.loads((d.OUT/'active_run.json').read_text());d.write(D/'previous-run.json',a)
 print(remote(f"from pathlib import Path;import json;r=Path({R!r});(r/'runtime_control.json').write_text({json.dumps(control)!r});(r/'runs'/{a['run']!r}/'stop.request').write_text('User rotation curriculum; checkpoint-first restart');print('Graceful stop requested')"))
def pin():old.pin()
def deploy():
 inventory=json.loads((d.P/'source-inventory.json').read_text());d.bundle()
 new=json.loads((d.P/'source-inventory.json').read_text());changed=[n for n,h in new.items() if inventory.get(n)!=h]
 allowed={'pipeline/'+n for n in ['slow_loco_env.py','adaptive_slow_rows.py','resume.py','progress_policy.py','train.py','rotation_slow_loco.py']}
 allowed|={'prepared/env_config.yaml','prepared/nonlimp-random-starts.npz'}
 assert set(changed)<=allowed,changed
 for n in changed+['source-inventory.json']:d.cloud.rp.scp(d.cloud.state()['connection'],d.P/n,R+'/'+n,timeout=90)
 print(remote("from pathlib import Path;import json,hashlib;r=Path("+repr(R)+");inv=json.loads((r/'source-inventory.json').read_text());assert all(hashlib.sha256((r/n).read_bytes()).hexdigest()==h for n,h in inv.items());print('Source verified')"))
 d.write(D/'source-changes.json',changed)
def test():
 cp=json.loads((D/'checkpoint.json').read_text());script=d.ROOT/'Labs/RoboticMotionAE/test_slow_rotation_remote.py'
 d.cloud.rp.scp(d.cloud.state()['connection'],script,R+'/test_slow_rotation_remote.py',timeout=30)
 code=f"import subprocess;from pathlib import Path;r=Path({R!r});f=(r/'rotation-test.log').open('wb');p=subprocess.Popen([str(r/'venv/bin/python'),str(r/'test_slow_rotation_remote.py'),{cp['remote']!r}],cwd=r,stdout=f,stderr=subprocess.STDOUT,start_new_session=True);print(p.pid)"
 print(remote(code))
def test_status():print(remote(f"from pathlib import Path;r=Path({R!r});print((r/'rotation-test.log').read_text()[-2500:]);print((r/'rotation-test.json').read_text() if (r/'rotation-test.json').exists() else 'pending')"))
def launch():
 result=json.loads(remote(f"from pathlib import Path;print(Path({R+'/rotation-test.json'!r}).read_text())"));assert result['passed'];d.write(D/'gpu-tests.json',result)
 cp=json.loads((D/'checkpoint.json').read_text());d.launch(cp['remote'],8,'physics60gamecap_rotation60',replay_interval_seconds=600,hold_guard_lease=True);d.observe()
def status():old.status()
def verify():
 old.verify()
 a=json.loads((d.OUT/'active_run.json').read_text())
 print(remote(f"import numpy as np,json;from pathlib import Path;r=Path({R!r})/'runs'/{a['run']!r};z=np.load(r/'replay.npz',allow_pickle=False);m=json.loads(str(z['metadata']));rows=m['replay_rows'];assert all(x['motion_name'] not in ['crawl','crawl_idle'] for x in rows);print(json.dumps([{{k:x.get(k) for k in ['motion_name','perturbed_plus_row','auto_phase_feedback','only_failure']}} for x in rows]))"))
if __name__=='__main__':globals()[sys.argv[1]]()
