"""Analytic torque-limited implicit motor and native-contact smoke validation."""
import json,time
from pathlib import Path
import numpy as np,mujoco,mujoco_warp as mjw,warp as wp
from native_bounded_motors import CoupledVelocityMotors
wp.init();wp.set_device('cuda:0')
r=Path('/workspace/mimickit_getup60');report={}
xml='''<mujoco><option timestep="0.016666666666666666" gravity="0 0 0" integrator="implicitfast" solver="Newton" tolerance="1e-10"/><worldbody><body><joint name="j" type="hinge" axis="0 0 1"/><inertial pos="0 0 0" mass="1" diaginertia=".01 .01 .01"/><geom size=".1" contype="0" conaffinity="0"/></body></worldbody><actuator><velocity joint="j" kv="40" forcerange="-50 50"/></actuator></mujoco>'''
m=mujoco.MjModel.from_xml_string(xml);wm=mjw.put_model(m);d=mjw.make_data(m,nworld=6,nconmax=1,njmax=8)
v=np.array([0,0,0,20,-100,100],np.float32);target=np.array([20,-20,1000,0,100,-100],np.float32)
d.qvel.assign(v[:,None]);d.ctrl.assign(target[:,None]);motor=CoupledVelocityMotors(wm,d,m);motor.install();mjw.step(wm,d)
h=m.opt.timestep;expected=np.clip(40*(target-v)/(1+40*h/.01),-50,50);actual=motor.torque.numpy()[:,0]
np.testing.assert_allclose(actual,expected,atol=2e-4);np.testing.assert_allclose(d.qvel.numpy()[:,0],v+h*expected/.01,atol=2e-4)
assert np.max(motor.stats.numpy()[:,0])<.001
report['analytic']=dict(torque=actual.tolist(),expected=expected.tolist(),max_defect=float(motor.stats.numpy()[:,0].max()))
motor.restore()
for safe in (False,True):
 m=mujoco.MjModel.from_binary_path(str(r/'instability-model.mjb'))
 if safe:m.geom_solref[:]=[.0175,2];m.jnt_solref[:]=[.02,1]
 wm=mjw.put_model(m);d=mjw.make_data(m,nworld=64,nconmax=150,njmax=450)
 z=np.load(r/'instability-start.npz')
 for n in z.files:getattr(d,n).assign(z[n])
 motor=CoupledVelocityMotors(wm,d,m);motor.install()
 mjw.step(wm,d)
 with wp.ScopedCapture() as cap:mjw.step(wm,d)
 peak=0.;defect=0.;start=time.time()
 for t in range(180):
  wp.capture_launch(cap.graph)
  if t%10==0:
   q=d.qvel.numpy();assert np.isfinite(q).all()
   peak=max(peak,float(np.abs(q).max()));defect=max(defect,float(motor.stats.numpy()[:,0].max()))
   assert peak<1000 and defect<1,(safe,t,peak,defect)
 report[str(safe)]=dict(peak=peak,defect=defect,seconds=time.time()-start)
 print(json.dumps(report),flush=True);motor.restore()
(r/'motor-oracle.json').write_text(json.dumps(report,indent=2))
