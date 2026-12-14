"""Restore the archived 240 Hz physics while retaining current objectives."""
from pathlib import Path
import json, hashlib, shutil, zipfile, py_compile
import yaml

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'Saved/MimicKitShared240'
BASE=ROOT/'Saved/MimicKitShared60'
ORIGINAL={'loco':ROOT/'Saved/MimicKitIdleLive/snapshots/20261031_003531_loco329638/source',
          'getup':ROOT/'Saved/MimicKitRecoveryLateral/package'}
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def canonical(v):return hashlib.sha256(json.dumps(v,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def edit(p,a,b):
    s=p.read_text();assert s.count(a)==1,(p,a[:80],s.count(a));p.write_text(s.replace(a,b))
def prepare():
    OUT.mkdir(exist_ok=True)
    cps={'loco':json.loads((ORIGINAL['loco'].parent/'checkpoint.json').read_text()),
         'getup':json.loads((ROOT/'Saved/MimicKitRecoveryLateral/plan.json').read_text())['checkpoint']}
    for k in ['loco','getup']:
        s=OUT/k;s.mkdir(exist_ok=True);p=s/'package';assert not p.exists()
        shutil.copytree(BASE/k/'package',p,ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
        remote='/workspace/mimickit_'+k+'240';oldremote='/workspace/mimickit_'+k+'60'
        for f in p.rglob('*'):
            if f.is_file() and f.suffix in ('.py','.yaml','.json','.xml','.txt'):
                text=f.read_text();f.write_text(text.replace(oldremote,remote))
        # Restore every physics asset byte-for-byte, including the archived runtime.
        assets={}
        for f in (ORIGINAL[k]/'assets/uefn').rglob('*'):
            if f.is_file() and '__pycache__' not in f.parts:
                rel=f.relative_to(ORIGINAL[k]);shutil.copy2(f,p/rel);assets[rel.as_posix()]=sha(f)
        native=p/'pipeline/native_uefn_engine.py'
        shutil.copy2(ORIGINAL[k]/'pipeline/native_uefn_engine.py',native)
        # New failure detector observes all eight substeps, never alters dynamics.
        marker="        self.native_profile_report['body_velocity_coordinates'] = 'child_axes_world_com_v1'"
        edit(native,marker,marker+"\n        self._foot_contacts = None\n        if self._native_config.get('track_foot_foot_contact'):\n            from foot_contact_termination import FootContacts\n            self._foot_contacts = FootContacts(self)")
        edit(native,'    def _simulate(self):\n        super()._simulate()',
             '    def _simulate(self):\n        if self._foot_contacts is not None:self._foot_contacts.clear()\n        super()._simulate()')
        ec=yaml.safe_load((p/'prepared/engine_config.yaml').read_text())
        ec.update(sim_freq=240,uefn_bounded_velocity_motors=False)
        for key in ['uefn_preserve_solref_stiffness','uefn_velocity_gain_scale']:ec.pop(key,None)
        (p/'prepared/engine_config.yaml').write_text(yaml.safe_dump(ec,sort_keys=False))
        # Explicit exact-checkpoint contract replaces historical one-way 60 Hz migrations.
        cp=cps[k];cpfile=Path(cp['local']);assert sha(cpfile)==cp['sha256']
        shutil.copy2(cpfile,s/'resume.zip');cp=dict(cp,local=str(s/'resume.zip'))
        contract={}
        with zipfile.ZipFile(cpfile) as z:
            assert z.testzip() is None
            for n in ['engine','env','agent']:
                name=n+'_config.yaml'
                old=yaml.safe_load(z.read(name).decode().replace('/workspace/mimickit_trial',remote))
                new=yaml.safe_load((p/'prepared'/name).read_text())
                if n=='agent':assert old==new,'Do not change original optimizer/agent settings'
                contract[name]={'old':canonical(old),'new':canonical(new)}
        (p/'prepared/return240-contract.json').write_text(json.dumps(contract,indent=2))
        marker='                new=yaml.safe_load((directory/name).read_text())'
        edit(p/'pipeline/train.py',marker,marker+"\n                contract=json.loads((ROOT/'prepared/return240-contract.json').read_text())[name]\n                digest=lambda v:hashlib.sha256(json.dumps(v,sort_keys=True,separators=(',',':')).encode()).hexdigest()\n                assert digest(old)==contract['old'] and digest(new)==contract['new'], f'240Hz resume contract mismatch: {name}'\n                continue  # Exact archived checkpoint + reviewed current objective configuration.")
        pre=(ROOT/'Labs/MimicKitTraining/preflight_shared60.py').read_text()
        pre=pre.replace('eng._sim_steps==2 and abs(eng._solver.mj_model.opt.timestep-1/60)', 'eng._sim_steps==8 and abs(eng._solver.mj_model.opt.timestep-1/240)')
        # This prior block tests the abandoned reduced-gain 60 Hz candidate only.
        start=pre.index(" if kind=='getup' and not ec.get('uefn_bounded_velocity_motors', False):")
        end=pre.index(" if kind=='loco':",start)
        pre=pre[:start]+pre[end:]
        pre=pre.replace('range(20 if kind==\'loco\' else 2)','range(4)')
        pre=pre.replace('physics_hz=60,policy_hz=30','physics_hz=240,policy_hz=30')
        (p/'pipeline/preflight_shared240.py').write_text(pre)
        for f in (p/'pipeline').glob('*.py'):py_compile.compile(str(f),doraise=True)
        for rel,h in assets.items():assert sha(p/rel)==h
        # Current environment and agent settings are preserved, apart from paths.
        for n in ['env','agent']:
            old=yaml.safe_load((BASE/k/f'package/prepared/{n}_config.yaml').read_text().replace(oldremote,remote))
            new=yaml.safe_load((p/f'prepared/{n}_config.yaml').read_text());assert old==new
        plan=json.loads((BASE/k/'plan.json').read_text())
        plan.update(root=remote,checkpoint=cp,physics_hz=240,policy_hz=30,source_overlays=[],
                    launch_suffix=f'_{k}240_current_objectives_'+str(plan['worlds']),
                    restore_original_physics=True,original_source=str(ORIGINAL[k]))
        inv={f.relative_to(p).as_posix():sha(f) for f in p.rglob('*') if f.is_file() and '__pycache__' not in f.parts and f.name!='source-inventory.json'}
        (p/'source-inventory.json').write_text(json.dumps(inv,indent=2));archive=s/'source.zip'
        with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as z:
            for n in [*inv,'source-inventory.json']:z.write(p/n,n)
        h=sha(archive);plan['source']=dict(local=str(archive),sha256=h,key='mimickit/shared240_20261111/'+k+'_'+h[:12]+'.zip')
        (s/'plan.json').write_text(json.dumps(plan,indent=2))
        (s/'preparation.json').write_text(json.dumps(dict(original_assets=assets,unchanged_current_environment=True,unchanged_agent=True,checkpoint=cp,physics_hz=240,original_native_motor_integration=True),indent=2))
        print(k,'prepared',cpfile.name,'source',h,flush=True)
if __name__=='__main__':prepare()
