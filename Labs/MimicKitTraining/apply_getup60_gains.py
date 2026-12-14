"""Deploy an immutable native-gain overlay to the unstarted recovery trainer."""
import json,hashlib,zipfile,shutil,py_compile
from pathlib import Path
import yaml
import operate_shared60 as o
from backup import verified_readback
s=o.state('getup');p=s/'package';assert not (s/'active_run.json').exists()
oldinv=json.loads((p/'source-inventory.json').read_text())
f=p/'pipeline/native_uefn_engine.py';text=f.read_text()
anchor='        solver.mjw_model = mjw.put_model(m)'
replacement='''        gain_scale = float(self._native_config.get('uefn_velocity_gain_scale', 1.))
        if not 0 < gain_scale <= 1.:raise ValueError('Velocity gain scale must be in (0,1]')
        velocity_ids = np.flatnonzero(m.actuator_biasprm[:, 2] < 0)
        old_gains = m.actuator_gainprm[velocity_ids, 0].copy()
        np.testing.assert_allclose(m.actuator_biasprm[velocity_ids, 2], -old_gains)
        m.actuator_gainprm[velocity_ids, 0] *= gain_scale
        m.actuator_biasprm[velocity_ids, 2] *= gain_scale
        self.velocity_gain_report = dict(scale=gain_scale, actuator_ids=velocity_ids.tolist(),
            original_gains=old_gains.tolist(), effective_gains=m.actuator_gainprm[velocity_ids, 0].tolist(),
            torque_caps_unchanged=True, native_solver=True)
        solver.mjw_model = mjw.put_model(m)'''
assert text.count(anchor)==1;text=text.replace(anchor,replacement);f.write_text(text)
f=p/'prepared/engine_config.yaml';ec=yaml.safe_load(f.read_text());ec['uefn_velocity_gain_scale']=.25;f.write_text(yaml.safe_dump(ec,sort_keys=False))
f=p/'pipeline/train.py';text=f.read_text();anchor="                    old.update(sim_freq=60,uefn_preserve_solref_stiffness=True)";assert text.count(anchor)==1
text=text.replace(anchor,anchor+"\n                    assert new['uefn_velocity_gain_scale']==.25\n                    old['uefn_velocity_gain_scale']=new['uefn_velocity_gain_scale']");f.write_text(text)
for name in ('native_uefn_engine.py','train.py'):py_compile.compile(str(p/'pipeline'/name),doraise=True)
inv={f.relative_to(p).as_posix():hashlib.sha256(f.read_bytes()).hexdigest() for f in p.rglob('*') if f.is_file() and '__pycache__' not in f.parts and f.name!='source-inventory.json'}
(p/'source-inventory.json').write_text(json.dumps(inv,indent=2))
changed=[n for n,d in inv.items() if oldinv.get(n)!=d]+['source-inventory.json']
archive=s/'native-gain025-overlay.zip'
with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as z:
 for n in changed:z.write(p/n,n)
sha=hashlib.sha256(archive.read_bytes()).hexdigest();key='mimickit/shared60_20261109/getup_gain025_'+sha[:12]+'.zip'
c=o.cloud.s3();c.upload_file(str(archive),o.cloud.rp.VOLUME_ID,key);verified_readback(c,o.cloud.rp.VOLUME_ID,key,sha)
plan=o.plan('getup');overlay=dict(local=str(archive),key=key,sha256=sha,changed=changed)
plan['source_overlays']=[overlay];plan['velocity_gain_scale']=.25;o.save('getup','plan.json',plan)
r=plan['root'];o.cloud.rp.scp(o.cloud.state()['connection'],archive,r+'/gain-overlay.zip',timeout=30)
code='''import json,hashlib,zipfile
from pathlib import Path
r=Path(ROOT);p=PLAN
assert hashlib.sha256((r/'gain-overlay.zip').read_bytes()).hexdigest()==SHA
with zipfile.ZipFile(r/'gain-overlay.zip') as z:
 assert set(z.namelist())==set(CHANGED)
 for n in z.namelist():assert not Path(n).is_absolute() and '..' not in Path(n).parts
 z.extractall(r)
for n,digest in json.loads((r/'source-inventory.json').read_text()).items():assert hashlib.sha256((r/n).read_bytes()).hexdigest()==digest,n
(r/'download-plan.json').write_text(json.dumps(p))
print('Native gain overlay verified; caps unchanged')
'''.replace('ROOT',repr(r)).replace('PLAN',repr(plan)).replace('SHA',repr(sha)).replace('CHANGED',repr(changed))
print(o.remote(code),flush=True)
o.save('getup','gain-overlay.json',overlay)
