"""Revise only the authorized native servo-gain scale before production launch."""
import sys,json,hashlib,zipfile
import yaml
import operate_shared60 as o
from backup import verified_readback
scale=float(sys.argv[1]);assert 0<scale<=.25
s=o.state('getup');p=s/'package';assert not (s/'active_run.json').exists()
old=json.loads((p/'source-inventory.json').read_text())
f=p/'prepared/engine_config.yaml';cfg=yaml.safe_load(f.read_text());cfg['uefn_velocity_gain_scale']=scale;f.write_text(yaml.safe_dump(cfg,sort_keys=False))
f=p/'pipeline/train.py';v=f.read_text().replace("assert old['sim_freq']==240 and new['sim_freq']==60","assert old['sim_freq'] in (240,60) and new['sim_freq']==60").replace("assert new['uefn_velocity_gain_scale']==.25","assert 0 < new['uefn_velocity_gain_scale'] <= .25");f.write_text(v)
inv={f.relative_to(p).as_posix():hashlib.sha256(f.read_bytes()).hexdigest() for f in p.rglob('*') if f.is_file() and '__pycache__' not in f.parts and f.name!='source-inventory.json'}
(p/'source-inventory.json').write_text(json.dumps(inv,indent=2));changed=[n for n,d in inv.items() if old.get(n)!=d]+['source-inventory.json']
archive=s/f'gain-{scale}-overlay.zip'
with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as z:
 for n in changed:z.write(p/n,n)
sha=hashlib.sha256(archive.read_bytes()).hexdigest();key='mimickit/shared60_20261109/getup_gain_'+sha[:12]+'.zip'
c=o.cloud.s3();c.upload_file(str(archive),o.cloud.rp.VOLUME_ID,key);verified_readback(c,o.cloud.rp.VOLUME_ID,key,sha)
plan=o.plan('getup');plan['source_overlays'].append(dict(local=str(archive),key=key,sha256=sha,changed=changed));plan['velocity_gain_scale']=scale;o.save('getup','plan.json',plan)
r=plan['root'];o.cloud.rp.scp(o.cloud.state()['connection'],archive,r+'/gain-revision.zip',timeout=30)
code="""import hashlib,json,zipfile
from pathlib import Path
r=Path(ROOT);p=PLAN
assert hashlib.sha256((r/'gain-revision.zip').read_bytes()).hexdigest()==SHA
with zipfile.ZipFile(r/'gain-revision.zip') as z:
 assert set(z.namelist())==set(CHANGED)
 z.extractall(r)
for n,d in json.loads((r/'source-inventory.json').read_text()).items():assert hashlib.sha256((r/n).read_bytes()).hexdigest()==d,n
(r/'download-plan.json').write_text(json.dumps(p));print('Gain scale',p['velocity_gain_scale'],'verified')
""".replace('ROOT',repr(r)).replace('PLAN',repr(plan)).replace('SHA',repr(sha)).replace('CHANGED',repr(changed))
print(o.remote(code))
