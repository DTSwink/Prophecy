"""Checkpoint-first calibrated pose-cost restart on the existing slow GPU."""
import json,sys
from pathlib import Path
import resume_slow_rotation as r
d=r.d;D=d.OUT/'pose-direct-20261111';R=r.R;remote=r.remote;r.D=D;r.old.D=D
stop=r.stop;pin=r.pin;status=r.status
def deploy():
 inventory=json.loads((d.P/'source-inventory.json').read_text());d.bundle()
 new=json.loads((d.P/'source-inventory.json').read_text());changed=[n for n,h in new.items() if inventory.get(n)!=h]
 assert set(changed)<={'pipeline/'+n for n in ['rotation_slow_loco.py','slow_pose_direct.py','observe.py','train.py']}|{'prepared/env_config.yaml'},changed
 for n in changed+['source-inventory.json']:d.cloud.rp.scp(d.cloud.state()['connection'],d.P/n,R+'/'+n,timeout=90)
 print(remote("from pathlib import Path;import json,hashlib;r=Path("+repr(R)+");inv=json.loads((r/'source-inventory.json').read_text());assert all(hashlib.sha256((r/n).read_bytes()).hexdigest()==h for n,h in inv.items());print('Source verified')"))
 d.write(D/'source-changes.json',changed)
def test():
 cp=json.loads((D/'checkpoint.json').read_text());script=d.ROOT/'Labs/RoboticMotionAE/test_slow_pose_direct_remote.py'
 d.cloud.rp.scp(d.cloud.state()['connection'],script,R+'/test_slow_pose_direct_remote.py',timeout=30)
 print(remote(f"import subprocess;from pathlib import Path;r=Path({R!r});f=(r/'pose-direct-test.log').open('wb');p=subprocess.Popen([str(r/'venv/bin/python'),str(r/'test_slow_pose_direct_remote.py'),{cp['remote']!r}],cwd=r,stdout=f,stderr=subprocess.STDOUT,start_new_session=True);print(p.pid)"))
def test_status():print(remote(f"from pathlib import Path;r=Path({R!r});print((r/'pose-direct-test.log').read_text()[-1800:]);print((r/'pose-direct-test.json').read_text() if (r/'pose-direct-test.json').exists() else 'pending')"))
def launch():
 result=json.loads(remote(f"from pathlib import Path;print(Path({R+'/pose-direct-test.json'!r}).read_text())"));assert result['passed'];d.write(D/'gpu-tests.json',result)
 cp=json.loads((D/'checkpoint.json').read_text());d.launch(cp['remote'],8,'physics60gamecap_posecost',replay_interval_seconds=600,hold_guard_lease=True);d.observe()
def verify():
 a=json.loads((d.OUT/'active_run.json').read_text());script=d.ROOT/'Labs/RoboticMotionAE/verify_slow_pose_direct.py'
 d.cloud.rp.scp(d.cloud.state()['connection'],script,R+'/verify_slow_pose_direct.py',timeout=30)
 result=json.loads(remote(f"import sys,json;sys.path[:0]=[{R!r},{R+'/pipeline'!r}];from verify_slow_pose_direct import verify;print(json.dumps(verify({R+'/runs/'+a['run']!r})))"))
 d.write(D/'replay-verified.json',result);d.verify()
 from install_pod_idle_guard import release_lease
 release_lease(d.cloud);print(json.dumps(result))
if __name__=='__main__':globals()[sys.argv[1]]()
