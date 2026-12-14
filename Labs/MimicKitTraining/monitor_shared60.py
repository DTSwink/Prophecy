"""Read-only five-minute health snapshot for the two owned 60 Hz trainers."""
import json,time
from pathlib import Path
import operate_shared60 as o
active={k:json.loads((o.state(k)/'active_run.json').read_text()) for k in ('loco','getup')}
code='''import json,time,shutil
from pathlib import Path
out={'checked_unix':time.time(),'runs':{},'disk_free_gb':shutil.disk_usage('/workspace').free/1e9}
for kind,a in ACTIVE.items():
 r=Path(a['root'])/'runs'/a['run'];v={'run':a['run'],'pid':a['pid'],'process_alive':Path('/proc/'+str(a['pid'])).exists()}
 for n in ('status','backup_status','failure','finished','solver_diagnostics','numerical_failure','training_outcomes'):
  f=r/(n+'.json')
  if f.exists():
   data=json.loads(f.read_text())
   if n=='status':data={k:data[k] for k in ('state','iteration','samples','training_transitions_per_second','elapsed_seconds') if k in data}
   v[n]=data;v[n+'_age_seconds']=time.time()-f.stat().st_mtime
 out['runs'][kind]=v
print(json.dumps(out))
'''.replace('ACTIVE',repr(active))
report=json.loads(o.remote(code,45));report['alerts']=[]
path=o.OUT/'monitor-latest.json';old=json.loads(path.read_text()) if path.exists() else None
for kind,v in report['runs'].items():
 if not v['process_alive'] or 'failure' in v or 'numerical_failure' in v:report['alerts'].append(kind+': trainer stopped or numerical failure')
 if v.get('status_age_seconds',0)>300:report['alerts'].append(kind+': no status update for five minutes')
 if v.get('backup_status_age_seconds',0)>900:report['alerts'].append(kind+': verified backup older than fifteen minutes')
 diagnostics=v.get('solver_diagnostics',{})
 if diagnostics.get('motor_equation_max_error_nm',0)>1:report['alerts'].append(kind+': motor solve residual exceeds 1 Nm')
 if diagnostics.get('direct_torque_max',0)>1e-6:report['alerts'].append(kind+': unexpected direct torque command')
 outcomes=v.get('training_outcomes',{})
 for group in ('getup','normal_getup'):
  count=outcomes.get(group+'_episodes',0)
  if count:v.setdefault('failure_percent',{})[group]=100*outcomes[group+'_failures']/count
 if old and old['runs'].get(kind,{}).get('run')==v['run'] and 'iteration' in old['runs'][kind].get('status',{}):
  prior=old['runs'][kind].get('status',{}).get('iteration',0);now=v.get('status',{}).get('iteration',0)
  v['updates_since_previous_check']=now-prior
  if now<=prior and report['checked_unix']-old['checked_unix']>=290:report['alerts'].append(kind+': iteration did not advance')
if report['disk_free_gb']<5:report['alerts'].append('Less than 5 GB free on shared workspace')
path.write_text(json.dumps(report,indent=2))
with (o.OUT/'monitor-history.jsonl').open('a') as f:f.write(json.dumps(report)+'\n')
print(json.dumps(report,indent=2))
