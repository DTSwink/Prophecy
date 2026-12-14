"""Matched captured fault states: old integration versus bounded implicit motors."""
from pathlib import Path
import json,time
import numpy as np,mujoco,mujoco_warp as mjw,warp as wp
from native_bounded_motors import CoupledVelocityMotors
wp.init();wp.set_device('cuda:0');r=Path('/workspace/mimickit_getup60')
z=np.load(r/'failure-trace.npz');results=[]
for mode in ('baseline','safe_only','bounded_only','bounded_safe','bounded_safe_original_gains'):
 m=mujoco.MjModel.from_binary_path(str(r/'failure-trace-model.mjb'))
 if 'safe' in mode:m.geom_solref[:]=[.0175,2];m.jnt_solref[:]=[.02,1]
 if 'original_gains' in mode:
  ids=m.actuator_biasprm[:,2]<0;m.actuator_gainprm[ids,0]*=8;m.actuator_biasprm[ids,2]*=8
 # Start just before the first wrist kick, replay identical recorded controls.
 wm=mjw.put_model(m);d=mjw.make_data(m,nworld=1,nconmax=150,njmax=450)
 for name in ('qpos','qvel','qacc_warmstart','qfrc_applied','xfrc_applied'):
  getattr(d,name).assign(z['11_0_'+name])
 motor=None
 if mode.startswith('bounded'):
  motor=CoupledVelocityMotors(wm,d,m);motor.install()
 speeds=[]
 for t in range(11,16):
  d.ctrl.assign(z[f'{t}_1_ctrl']);mjw.step(wm,d);mjw.step(wm,d)
  speeds.append(float(np.abs(d.qvel.numpy()).max()))
 results.append(dict(mode=mode,peak_speeds_by_tick=speeds))
 if motor:motor.restore()
 print(json.dumps(results[-1]),flush=True)
(r/'captured-fix-comparison.json').write_text(json.dumps(results,indent=2))
