import operate_shared60 as o
print(o.remote(r'''from pathlib import Path
for root in ('/workspace/mimickit_loco60','/workspace/mimickit_getup60'):
 print(root,(Path(root)/'download-plan.json').exists())
p=next(Path('/workspace/mimickit_trial/venv/lib').glob('python*/site-packages/mujoco_warp/_src/types.py'))
s=p.read_text();i=s.index('class Contact:');s=s[i:i+9000]
print('\n'.join(x for x in s.splitlines() if any(y in x for y in ('geom:', 'worldid:', 'dist:', 'nacon:'))))
log=Path('/workspace/mimickit_getup60/standard-solref.log');print(log.read_text()[-3400:] if log.exists() else 'no standard log')
import subprocess
print(subprocess.check_output(['ps','-eo','pid,stat,pcpu,rss,args'],text=True)[-7000:])
print(subprocess.check_output(['free','-m'],text=True))
'''))
