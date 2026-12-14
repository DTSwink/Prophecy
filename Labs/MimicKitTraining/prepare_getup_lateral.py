"""Prepare a separate recovery fine-tune from the accepted immutable pelvismax save."""
import hashlib, json, shutil, zipfile
from pathlib import Path
import yaml

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'Saved/MimicKitRecoveryLateral'
BASE=ROOT/'Saved/MimicKitTransfer/getup-transfer-20261023'
P=OUT/'package'
CP=ROOT/'Saved/MimicKitEquipment/preserved-latest/20261022_131128_uefn_getup_pelvismax7_1024/checkpoint_0161960_final.zip'

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    OUT.mkdir(exist_ok=True)
    assert sha(CP)=='0dc58150f87f1cb25816235f9e565638e9972d262b9203c5da0d14c0ea736a2b'
    assert P.resolve().is_relative_to(OUT.resolve())
    shutil.copytree(BASE/'source',P,dirs_exist_ok=True,ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
    with zipfile.ZipFile(CP) as z:
        assert z.testzip() is None
        for name in ['engine_config.yaml','env_config.yaml','agent_config.yaml']:
            (P/'prepared'/name).write_bytes(z.read(name))
    analysis=ROOT/'Saved/MimicKitIdleLive/getup-comparison-20261108'
    thigh=json.loads((analysis/'thigh-lateral-analysis.json').read_text())['runs'][:2]
    feet=json.loads((analysis/'feet-lateral-analysis.json').read_text())['runs'][:2]
    settings=dict(first_tick=15,thigh_spread_degrees=max(x['peak_spread_deg'] for x in thigh)*1.05,
                  feet_separation_m=max(x['max_lateral_separation_cm'] for x in feet)*1.05/100,
                  scope='all normal and perturbed recovery rows including perturbed+',
                  axes='pelvis +X forward, +Y left, +Z up',leeway_fraction=.05,
                  thigh_metric='sum of signed outward hip-to-knee angles from pelvis sagittal XZ plane',
                  feet_metric='absolute pelvis-local Y separation of ankle body origins',
                  fail_when='either strictly above limit at episode tick >=15; existing failure penalty applies once')
    cfg=yaml.safe_load((P/'prepared/env_config.yaml').read_text())
    cfg['perturbed_motion']['getup_lateral_termination']=settings
    (P/'prepared/env_config.yaml').write_text(yaml.safe_dump(cfg,sort_keys=False))
    shutil.copy2(ROOT/'Labs/MimicKitTraining/getup_lateral.py',P/'pipeline/getup_lateral.py')
    file=P/'pipeline/perturbed_omni.py';s=file.read_text()
    marker="        self._perturb_cfg = dict(cfg)"
    assert s.count(marker)==1
    s=s.replace(marker,marker+"\n        self._lateral_limits = cfg.get('getup_lateral_termination')\n        self._lateral_ids = [self._kin_char_model.get_body_names().index(n) for n in ('pelvis','right_thigh','right_shin','right_foot','left_thigh','left_shin','left_foot')] if self._lateral_limits else None")
    marker='        flags = torch.where(failed, DoneFlags.FAIL.value, flags)'
    assert s.count(marker)==1
    s=s.replace(marker,"""        lateral_failed = torch.zeros_like(failed)
        if self._lateral_limits:
            from getup_lateral import lateral_failure
            char = self._get_char_id()
            lateral_failed = lateral_failure(self._engine.get_body_pos(char), self._engine.get_body_rot(char),
                self._lateral_ids, self._recovery_rows, ticks, self._lateral_limits)
            failed |= lateral_failed
            # Ordinary recoveries retain their original done path, plus this new failure.
            self._done_buf.copy_(torch.where(lateral_failed, DoneFlags.FAIL.value, self._done_buf))
"""+marker)
    marker='        perturbed = bool(self._perturbed_rows[world])'
    assert s.count(marker)==1
    s=s.replace(marker,"        if self._lateral_limits and bool(self._recovery_rows[world]):\n            result['getup_lateral_termination'] = dict(self._lateral_limits)\n"+marker)
    file.write_text(s)
    # Keep pinned training/physics code. Only refresh the I/O and billing helpers.
    for name in ['billing_stop.py','failure_stop.py','guard.py','runtime_deadline.py','runtime_cache.py','telemetry.py','backup.py']:
        shutil.copy2(ROOT/'Labs/MimicKitTraining'/name,P/'pipeline'/name)
    inventory={p.relative_to(P).as_posix():sha(p) for p in P.rglob('*') if p.is_file()}
    (P/'source-inventory.json').write_text(json.dumps(inventory,indent=2))
    path=OUT/'source.zip'
    with zipfile.ZipFile(path,'w',zipfile.ZIP_DEFLATED) as z:
        for p in P.rglob('*'):
            if p.is_file():z.write(p,p.relative_to(P).as_posix())
    plan=dict(checkpoint=dict(local=str(CP),sha256=sha(CP),key='mimickit/pipeline_20261014/runs/20261022_131128_uefn_getup_pelvismax7_1024/'+CP.name),
              source=dict(local=str(path),sha256=sha(path),key='mimickit/recovery_lateral_20261108/source_'+sha(path)[:12]+'.zip'),
              worlds=1024,until_stopped=True,gpu='NVIDIA RTX 4000 Ada Generation',ceiling=.28,settings=settings)
    (OUT/'plan.json').write_text(json.dumps(plan,indent=2));print(json.dumps(plan,indent=2))

if __name__=='__main__':main()
