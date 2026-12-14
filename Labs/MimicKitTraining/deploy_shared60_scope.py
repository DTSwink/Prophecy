"""Checkpoint-first scoped restarts on the retained shared GPU."""
import sys,json,hashlib,zipfile,time
from pathlib import Path
import operate_shared60 as o
from backup import verified_readback
k=sys.argv[2];s=o.state(k);plan=o.plan(k);r=plan['root'];a=json.loads((s/'active_run.json').read_text())
d=r+'/runs/'+a['run']
if sys.argv[1]=='stop':
 print(o.remote(f"from pathlib import Path;p=Path({d!r})/'stop.request';p.write_text('User requested scope/rule change. Save final checkpoint; retain shared GPU and other trainer.');print(p)"))
elif sys.argv[1]=='pin':
 b=json.loads(o.remote(f"from pathlib import Path;assert Path({d!r}+'/finished.json').exists();assert not Path('/proc/{a['pid']}').exists();print(Path({d!r}+'/backup_status.json').read_text())"))
 assert b['key'].endswith('_final.zip')
 f=s/Path(b['key']).name;c=o.cloud.s3();c.download_file(o.cloud.rp.VOLUME_ID,b['key'],str(f))
 assert hashlib.sha256(f.read_bytes()).hexdigest()==b['sha256']
 with zipfile.ZipFile(f) as z:assert z.testzip() is None
 verified_readback(c,o.cloud.rp.VOLUME_ID,b['key'],b['sha256'])
 plan['checkpoint']=dict(b,local=str(f));o.save(k,'plan.json',plan)
 o.save(k,'resume-backup.json',dict(b,local=str(f),previous_run=a['run']))
 o.update_resume(k);print('Pinned latest',f.name,b['sha256'])
elif sys.argv[1]=='deploy':
 assert o.remote(f"from pathlib import Path;print(Path('/proc/{a['pid']}').exists())").strip()=='False'
 p=s/'package';old=json.loads((p/'source-inventory.json').read_text())
 inv={f.relative_to(p).as_posix():hashlib.sha256(f.read_bytes()).hexdigest() for f in p.rglob('*') if f.is_file() and '__pycache__' not in f.parts and f.name!='source-inventory.json'}
 changed=[n for n,v in inv.items() if old.get(n)!=v]+['source-inventory.json']
 (p/'source-inventory.json').write_text(json.dumps(inv,indent=2))
 archive=s/'scope-fix-overlay.tmp.zip'
 with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as z:
  for n in changed:z.write(p/n,n)
 digest=hashlib.sha256(archive.read_bytes()).hexdigest();immutable=s/f'scope-fix-{digest[:12]}.zip';archive.replace(immutable);archive=immutable
 key=f'mimickit/shared60_20261109/{k}_scope_{digest[:12]}.zip'
 c=o.cloud.s3();c.upload_file(str(archive),o.cloud.rp.VOLUME_ID,key);verified_readback(c,o.cloud.rp.VOLUME_ID,key,digest)
 plan.setdefault('source_overlays',[]).append(dict(local=str(archive),key=key,sha256=digest,changed=changed))
 o.cloud.rp.scp(o.cloud.state()['connection'],archive,r+'/scope-fix.zip',timeout=45)
 print(o.remote(f"from pathlib import Path;import zipfile,hashlib,json\nr=Path({r!r});assert not Path('/proc/{a['pid']}').exists();assert hashlib.sha256((r/'scope-fix.zip').read_bytes()).hexdigest()=={digest!r}\nwith zipfile.ZipFile(r/'scope-fix.zip') as z:\n assert z.testzip() is None;z.extractall(r)\nfor n,h in json.loads((r/'source-inventory.json').read_text()).items():assert hashlib.sha256((r/n).read_bytes()).hexdigest()==h,n\n(r/'download-plan.json').write_text(json.dumps({plan!r}));(r/'preflight.json').unlink(missing_ok=True);print('Deployed verified overlay')"))
 o.save(k,'plan.json',plan);print(changed)
elif sys.argv[1]=='archive':
 assert o.remote(f"from pathlib import Path;print(Path('/proc/{a['pid']}').exists())").strip()=='False'
 h=s/'history'/a['run'];h.mkdir(parents=True,exist_ok=True)
 for n in ('active_run.json','observer.json','production-verified.json','preflight.json'):
  f=s/n
  if f.exists():f.replace(h/n)
 print('Archived receipts only',a['run'])
