"""One read-only initial-health check; no schedule or lifecycle changes."""
import json,time
import deploy_slow60 as h

a=json.loads((h.d.OUT/'active_run.json').read_text())
assert 'physics60' in a['run']
code='''import json,time;from pathlib import Path
r=Path('/workspace/mimickit_trial');p=r/'runs'/NAME
def read(n):return json.loads((p/n).read_text()) if (p/n).exists() else None
status=read('status.json');allocation=read('adaptive_rows.json')
out=dict(checked_unix=time.time(),run=NAME,process_alive=Path('/proc/'+str(PID)).exists(),status=status,
 backup=read('backup_status.json'),backup_errors=read('backup_errors.json'),failure=read('failure.json'),
 numerical=read('numerical_failure.json'),finished=read('finished.json'),adaptive=allocation,
 warnings=read('solver_warnings.json'))
print(json.dumps(out))
'''.replace('NAME',repr(a['run'])).replace('PID',str(a['pid']))
v=json.loads(h.remote(code))
with (h.D/'initial-monitor.jsonl').open('a') as f:f.write(json.dumps(v)+'\n')
assert v['process_alive'] and not any(v[k] for k in ('failure','numerical','finished','backup_errors')),v
s=v['status'];assert s and s['state']=='training' and time.time()-s['updated_unix']<180
losses=s.get('losses',{})
# An exploding state can remain finite and reset before the next report. This is
# a diagnostic alarm only: never clip a state, discard a row or change reward.
assert all(abs(float(losses.get(k,0)))<1e4 for k in
 ('position_mse','linear_velocity_mse','angular_velocity_mse')), ('Physical-loss explosion',losses)
assert v['backup'] and time.time()-v['backup']['verified_unix']<900
print(json.dumps(dict(iteration=s['iteration'],samples=s['samples'],speed=s['training_transitions_per_second'],
 elapsed=s['elapsed_seconds'],losses=s.get('losses'),metrics=s.get('metrics'),
 backup_age_seconds=round(time.time()-v['backup']['verified_unix']),alerts=[])))
