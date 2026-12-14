"""Package only this task's isolated code and evidence; never production binaries."""
from pathlib import Path
import hashlib, difflib, json, shutil, subprocess, sys

root=Path(__file__).resolve().parents[3]
tools=Path(__file__).resolve().parent
work=root/'Intermediate/PairSubstepLab'
out=root/'Exports/JoltPairSubsteps20261109'
if out.exists(): raise SystemExit(f'Refusing to overwrite {out}')
subprocess.run([sys.executable,str(tools/'verify.py'),str(work)],check=True)
receipt=json.loads((work/'source-receipt.json').read_text())
for name,digest in receipt['output_sha256'].items():
    assert hashlib.sha256((work/'source'/name).read_bytes()).hexdigest()==digest,name
    assert hashlib.sha256((Path(receipt['source'])/name).read_bytes()).hexdigest()==receipt['input_sha256'][name], 'Production source changed: '+name
out.mkdir(parents=True)
code=out/'Code';code.mkdir()
for name in ('main.cpp','CMakeLists.txt','PairPromotion.h','prepare.py','optimize.py','history.py','verify.py'):
    shutil.copy2(tools/name,code/name)
shutil.copy2(tools/'HANDOFF.md',out/'HANDOFF.md')
shutil.copy2(tools/'BuildBundle.ps1',out/'Build.ps1')
shutil.copytree(work/'source',out/'JoltSource')
evidence=out/'Evidence';evidence.mkdir()
for name in ('impacts-accepted.jsonl','impacts-accepted.err','interaction-accepted.jsonl','interaction-accepted.err',
             'stock-interaction.jsonl','stock-interaction.err','crowd-accepted.jsonl','crowd-accepted.err',
             'verification.json','source-receipt.json','crowd-final-single.jsonl',
             'impacts.jsonl'):
    shutil.copy2(work/name,evidence/name)
shutil.copy2(root/'Intermediate/JoltMigration/Install/Development/manifest.json',evidence/'installed-jolt-manifest.json')
(out/'Bin').mkdir()
shutil.copy2(work/'build/Release/PairSubstepLab.exe',out/'Bin/PairSubstepLab.exe')
patch=[]
for name in receipt['output_sha256']:
    old=(Path(receipt['source'])/name).read_text(encoding='utf-8').splitlines(keepends=True)
    new=(work/'source'/name).read_text(encoding='utf-8').splitlines(keepends=True)
    patch.extend(difflib.unified_diff(old,new,fromfile='a/'+name,tofile='b/'+name))
(out/'pair-substeps.patch').write_text(''.join(patch),encoding='utf-8',newline='\n')
manifest={str(p.relative_to(out)).replace('\\','/'):{'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()}
          for p in sorted(out.rglob('*')) if p.is_file()}
(out/'MANIFEST.json').write_text(json.dumps(manifest,indent=2)+'\n')
for name,info in manifest.items(): assert hashlib.sha256((out/name).read_bytes()).hexdigest()==info['sha256']
print('Packaged:',out)
print('Files:',len(manifest),'MiB:',sum(x['bytes'] for x in manifest.values())/1024**2)
