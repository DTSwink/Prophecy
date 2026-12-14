"""Scoped multi-trainer operations; never stop/release the shared pod."""
import os,sys,json,hashlib,zipfile,shlex,time,tempfile,subprocess,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];OUT=ROOT/'Saved/MimicKitShared60'
import operate_runlr60 as owner
cloud=owner.cloud
def state(k):return OUT/k
def plan(k):return json.loads((state(k)/'plan.json').read_text())
def save(k,n,v):(state(k)/n).write_text(json.dumps(v,indent=2))
def remote(code,timeout=60):return cloud.ssh('python -c '+shlex.quote(code),timeout=timeout)
def remote_venv(code,timeout=60):return cloud.ssh('/workspace/mimickit_trial/venv/bin/python -c '+shlex.quote(code),timeout=timeout)
def capture_latest(final=False):
 run=json.loads((owner.OUT/'active_run.json').read_text())['run']
 r=owner.R+'/runs/'+run
 b=json.loads(remote(f"from pathlib import Path;print(Path('{r}/backup_status.json').read_text())"))
 if final:assert '_final.zip' in b['key']
 path=state('loco')/Path(b['key']).name
 cloud.s3().download_file(cloud.rp.VOLUME_ID,b['key'],str(path))
 assert hashlib.sha256(path.read_bytes()).hexdigest()==b['sha256']
 with zipfile.ZipFile(path) as z:assert z.testzip() is None
 p=plan('loco');p['checkpoint']=dict(b,local=str(path));save('loco','plan.json',p)
 save('loco','resume-backup.json',dict(b,local=str(path),final=final,previous_run=run));print('Pinned',path.name,b['sha256'],flush=True)
def provision(k):
 p=plan(k);r=p['root'];s=cloud.state();c=cloud.s3()
 c.upload_file(p['source']['local'],cloud.rp.VOLUME_ID,p['source']['key'])
 from backup import verified_readback
 verified_readback(c,cloud.rp.VOLUME_ID,p['source']['key'],p['source']['sha256'])
 code="""import json,zipfile,hashlib,boto3,os
from pathlib import Path
p=PLAN;r=Path(p['root']);r.mkdir(exist_ok=True)
base=Path('/workspace/mimickit_trial');private=json.loads((base/'private.json').read_text());private['deadline_unix']=4102444800
(r/'private.json').write_text(json.dumps(private));os.chmod(r/'private.json',0o600)
(r/'runtime_control.json').write_text(json.dumps(dict(pod_id=private['pod_id'],hard_stop_unix=4102444800,until_stopped=True,retain_allocation=True,shared_gpu=True)))
client=boto3.client('s3',**private['s3'])
for label,name in [('source','source.zip'),('checkpoint','resume.zip')]:
 item=p[label];file=r/name;client.download_file('aj7d2jzwuq',item['key'],str(file));assert hashlib.sha256(file.read_bytes()).hexdigest()==item['sha256']
 with zipfile.ZipFile(file) as z:
  assert z.testzip() is None
  if label=='source':z.extractall(r)
if not (r/'venv').exists():(r/'venv').symlink_to(base/'venv',target_is_directory=True)
for index,item in enumerate(p.get('source_overlays', [])):
 file=r/('overlay-'+str(index)+'.zip');client.download_file('aj7d2jzwuq',item['key'],str(file))
 assert hashlib.sha256(file.read_bytes()).hexdigest()==item['sha256']
 with zipfile.ZipFile(file) as z:
  assert z.testzip() is None and set(z.namelist())==set(item['changed'])
  z.extractall(r)
for name in ('runtime-freeze.txt',):
 (r/name).write_bytes((base/name).read_bytes())
for name,digest in json.loads((r/'source-inventory.json').read_text()).items():assert hashlib.sha256((r/name).read_bytes()).hexdigest()==digest,name
(r/'download-plan.json').write_text(json.dumps(p));print('Isolated source and checkpoint verified',r)
""".replace('PLAN',repr(p))
 print(remote(code,240),flush=True)
 # Bridge reads state from a separate directory; shared owner and no stop guard.
 shutil.copy2(owner.OUT/'pod.json',state(k)/'pod.json');shutil.copy2(owner.OUT/'runtime_control.json',state(k)/'runtime_control.json')
 shutil.copy2(ROOT/'Saved/MimicKitEquipment/geometry.json',state(k)/'geometry.json')
 save(k,'bridge-network.json',dict(remote_script=r+'/pipeline/telemetry.py',poll_seconds=30))
def send_preflight(k):
 p=plan(k);r=p['root'];con=cloud.state()['connection']
 cloud.rp.scp(con,ROOT/'Labs/MimicKitTraining/preflight_shared60.py',r+'/pipeline/preflight_shared60.py',timeout=30)
 cmd=[r+'/venv/bin/python','-u',r+'/pipeline/preflight_shared60.py',r,k,str(p['worlds'])]+sys.argv[3:]
 code=f"import subprocess;from pathlib import Path\nr=Path({r!r})\nwith (r/'preflight.log').open('ab') as log:\n p=subprocess.Popen({cmd!r},cwd=r,stdin=subprocess.DEVNULL,stdout=log,stderr=log,start_new_session=True)\nprint(p.pid)"
 print('preflight',k,remote(code),flush=True)

def diagnose_getup(k):
 r=plan('getup')['root'];cloud.rp.scp(cloud.state()['connection'],ROOT/'Labs/MimicKitTraining/preflight_shared60.py',r+'/pipeline/preflight_shared60.py',timeout=30)
 args=[r+'/venv/bin/python','-u',r+'/pipeline/preflight_shared60.py',r,'getup','64','--audit-cpu']
 print(remote(f"import subprocess;from pathlib import Path\nr=Path({r!r})\nwith (r/'standard-solref.log').open('ab') as log:\n p=subprocess.Popen({args!r},cwd=r,stdin=subprocess.DEVNULL,stdout=log,stderr=log,start_new_session=True)\nprint(p.pid)"))

def cpu_diagnosis(k):
 r=plan('getup')['root'];cloud.rp.scp(cloud.state()['connection'],ROOT/'Labs/MimicKitTraining/diagnose_getup60_cpu.py',r+'/pipeline/diagnose_getup60_cpu.py',timeout=30)
 print(cloud.ssh(r+'/venv/bin/python '+r+'/pipeline/diagnose_getup60_cpu.py',timeout=60))

def gains(k):
 r=plan('getup')['root'];cloud.rp.scp(cloud.state()['connection'],ROOT/'Labs/MimicKitTraining/tune_getup60_gains.py',r+'/pipeline/tune_getup60_gains.py',timeout=30)
 print(cloud.ssh(r+'/venv/bin/python '+r+'/pipeline/tune_getup60_gains.py',timeout=120))
def poll(k):
 r=plan(k)['root'];print(remote(f"from pathlib import Path;r=Path({r!r});print((r/'preflight.log').read_text()[-2400:]);print('ready',(r/'preflight.json').exists())"))
def stop_old():
 run=json.loads((owner.OUT/'active_run.json').read_text())['run']
 print(remote(f"from pathlib import Path;p=Path('{owner.R}/runs/{run}/stop.request');p.write_text('User-authorized shared-GPU continuation; preserve final checkpoint. Keep pod allocated.');print(p)"))
def old_status():
 run=json.loads((owner.OUT/'active_run.json').read_text())['run']
 print(remote(f"from pathlib import Path;import json;r=Path('{owner.R}/runs/{run}');print('finished',(r/'finished.json').exists());print((r/'backup_status.json').read_text());print((r/'failure.json').read_text() if (r/'failure.json').exists() else 'no failure')"))
def update_resume(k):
 p=plan(k);r=p['root']
 print(remote_venv("import json,boto3,hashlib,zipfile;from pathlib import Path\nr=Path("+repr(r)+");p="+repr(p)+"\nc=boto3.client('s3',**json.loads((r/'private.json').read_text())['s3']);c.download_file('aj7d2jzwuq',p['checkpoint']['key'],str(r/'resume.zip'));assert hashlib.sha256((r/'resume.zip').read_bytes()).hexdigest()==p['checkpoint']['sha256'];assert zipfile.ZipFile(r/'resume.zip').testzip() is None;(r/'download-plan.json').write_text(json.dumps(p));print('Latest resume verified')",120))
def launch(k,hold_guard_lease=False):
 from install_pod_idle_guard import install,release_lease
 install(cloud,plan(k)['root'],lease_seconds=1200 if hold_guard_lease else 180)
 p=plan(k);r=p['root'];assert not (state(k)/'active_run.json').exists()
 pre=json.loads(remote(f"from pathlib import Path;print(Path('{r}/preflight.json').read_text())"));assert pre['passed'] and pre['worlds']==p['worlds'];save(k,'preflight.json',pre)
 suffix=('_getup60_standing_pose_x5_1024' if k=='getup' and p.get('standing_pose_weight')==50 else
         '_getup60_head_relative_speed_1024' if k=='getup' and p.get('head_speed_termination') else
         '_getup60_ee_relative_speed_1024' if k=='getup' and p.get('ee_speed_termination') else
         '_loco60_full_footcontact_2048' if k=='loco' and p.get('full_locomotion') else
         '_runLR60_footcontact_2048' if k=='loco' else
         '_getup60_thightwist45_1024' if p.get('thigh_twist_regularizer') else
         '_getup60_initial_spread_1024' if p.get('initial_lateral_growth_guard') else
         '_getup60_implicit_motors_lateral5_1024' if p.get('bounded_implicit_motors') else
         '_getup60_gain'+str(p['velocity_gain_scale']).replace('.','')+'_lateral5_1024')
 name=time.strftime('%Y%m%d_%H%M%S')+p.get('launch_suffix',suffix)
 args=[r+'/venv/bin/python','-u',r+'/pipeline/train.py','--name',name,'--seconds','86400','--worlds',str(p['worlds']),'--control-mode','vel','--absolute-walk','--equipment-omni',r+'/prepared','--evaluate','--output-interval','100','--replay-rows','20' if k=='getup' or p.get('full_locomotion') else '4','--resume',r+'/resume.zip','--resume-perturbed-motion']
 code="""import subprocess,json,hashlib,time
from pathlib import Path
r=Path(ROOT);p=json.loads((r/'download-plan.json').read_text());assert hashlib.sha256((r/'resume.zip').read_bytes()).hexdigest()==p['checkpoint']['sha256']
assert (r/'runtime-freeze.txt').is_file(), 'Runtime manifest required by checkpoint writer'
for name,digest in json.loads((r/'source-inventory.json').read_text()).items():assert hashlib.sha256((r/name).read_bytes()).hexdigest()==digest,name
with (r/(NAME+'.log')).open('ab') as log:
 child=subprocess.Popen(ARGS,cwd=r,stdin=subprocess.DEVNULL,stdout=log,stderr=log,start_new_session=True)
receipt=dict(run=NAME,pid=child.pid,root=str(r),pod=PODID,launched_unix=time.time(),shared_gpu=True,retain_allocation=True)
(r/(NAME+'-launch.json')).write_text(json.dumps(receipt));print(json.dumps(receipt))
""".replace('ROOT',repr(r)).replace('NAME',repr(name)).replace('ARGS',repr(args)).replace('PODID',repr(cloud.state()['pod_id']))
 rec=json.loads(remote(code));save(k,'active_run.json',rec)
 if not hold_guard_lease:release_lease(cloud)
 print(json.dumps(rec),flush=True)
def status(k):
 r=plan(k)['root'];a=json.loads((state(k)/'active_run.json').read_text());name=a['run']
 code=f"from pathlib import Path;import json;r=Path({r!r});d=r/'runs'/{name!r}\nfor n in ('status.json','backup_status.json','failure.json','resume.json','perturbed_setup.json','recovery_setup.json'):\n if (d/n).exists():\n  v=json.loads((d/n).read_text());v={{key:v[key] for key in ('state','iteration','samples','training_transitions_per_second','worlds','reason','optimizer_restored','normalizer_restored','key','sha256','normal_locomotion','perturbed_locomotion','normal_idle','perturbed_idle','recovery_rows','recovery_random_start_rows','recovery_frame_zero_rows') if key in v}};print(n,json.dumps(v))\nprint('LOG',(r/({name!r}+'.log')).read_text()[-900:])"
 print(remote(code),flush=True)
if __name__=='__main__':
 cmd=sys.argv[1];k=sys.argv[2] if len(sys.argv)>2 else None
 if cmd=='capture':capture_latest(k=='final')
 elif cmd in ('stop_old','old_status'):globals()[cmd]()
 else:globals()[cmd](k)
