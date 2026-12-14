"""Screen native servo gains on frozen starts, preserving all force caps."""
import mujoco,numpy as np,json,time
from pathlib import Path
r=Path('/workspace/mimickit_getup60');z=np.load(r/'instability-start.npz');reports=[]
for scope,scale in [('distal',.5),('distal',.25),('distal',.125),('distal',.0625),('all',.25),('all',.125),('all',.0625),('all',.03125)]:
 m=mujoco.MjModel.from_binary_path(str(r/'instability-model.mjb'));m.opt.timestep=1/60
 ids=[]
 for a in range(m.nu):
  if m.actuator_biasprm[a,2]>=0:continue
  joint=int(m.actuator_trnid[a,0]);body=int(m.jnt_bodyid[joint]);name=m.body(body).name
  if scope=='all' or name.endswith(('left_foot','right_foot','left_hand','right_hand')):ids.append(a)
 assert ids
 before=m.actuator_gainprm[ids,0].copy();m.actuator_gainprm[ids,0]*=scale;m.actuator_biasprm[ids,2]*=scale
 results=[];start=time.perf_counter()
 for row in range(len(z['qpos'])):
  d=mujoco.MjData(m)
  for name in z.files:getattr(d,name)[:]=z[name][row]
  peak=0.;bad=False
  for tick in range(180):
   mujoco.mj_step(m,d);peak=max(peak,float(np.max(np.abs(d.qvel))))
   if not np.isfinite(d.qvel).all() or peak>1000 or d.warning.number.sum():bad=True;break
  results.append(dict(row=row,unstable=bad,peak_speed=peak,ticks=tick+1))
 v=dict(scope=scope,scale=scale,changed_motors=len(ids),old_gains=before.tolist(),failed=sum(x['unstable'] for x in results),tested=len(results),max_speed=max(x['peak_speed'] for x in results),seconds=time.perf_counter()-start,rows=results)
 reports.append(v);print(json.dumps({k:v[k] for k in ('scope','scale','changed_motors','failed','tested','max_speed','seconds')}),flush=True)
 if v['failed']==0:break
(r/'gain-screen.json').write_text(json.dumps(reports,indent=2))
