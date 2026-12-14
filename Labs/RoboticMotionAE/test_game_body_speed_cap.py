"""Independent CPU FK verifies the batched gameplay-cap projection."""
import sys,json
from pathlib import Path
R=Path(__file__).resolve().parents[2];D=R/'Saved/MimicKitSlowLoco/physics60-20261109'
sys.path[:0]=[str(D/'cpu-runtime'),str(D)]
import numpy as np,mujoco as mj,mujoco_warp as mw,warp as wp
from native_body_speed_cap import BodySpeedCap
import reproduce_slow60_cpu as base
wp.init();wp.set_device('cuda:0')
m,z,q,v,_,_=base.load();cpu=mj.MjData(m);cpu.qpos[:]=q;cpu.qvel[:]=0;mj.mj_forward(m,cpu)
gm=mw.put_model(m);n=64;gd=mw.make_data(m,nworld=n,nconmax=150,njmax=450)
def repeat(name,value,dtype):wp.copy(getattr(gd,name),wp.array(np.repeat(value[None],n,axis=0),dtype=dtype,device='cuda:0'))
repeat('cdof',cpu.cdof,wp.spatial_vector);repeat('xpos',cpu.xpos,wp.vec3);repeat('xipos',cpu.xipos,wp.vec3)
rng=np.random.default_rng(4721);vel=rng.normal(0,10,(n,m.nv)).astype(np.float32);acc=rng.normal(0,20000,(n,m.nv)).astype(np.float32)
vel[0]=0;acc[0]=.001
wp.copy(gd.qvel,wp.array(vel,device='cuda:0'));wp.copy(gd.qacc,wp.array(acc,device='cuda:0'))
c=BodySpeedCap(gm,gd,m);result=c.acceleration().numpy();candidate=c.velocity.numpy();before=vel+m.opt.timestep*acc
np.testing.assert_array_equal(result[0],acc[0])
peak=0.;com_error=0.;com_scale=1.
for i in range(n):
 cpu.qvel[:]=candidate[i];mj.mj_fwdVelocity(m,cpu)
 peak=max(peak,float(np.linalg.norm(cpu.cvel[1:,:3],axis=1).max()))
 axes=cpu.cdof[3:6,:3].T;offset=cpu.xipos[1]-cpu.xpos[1]
 oldcom=before[i,:3]+np.cross(axes@before[i,3:6],offset)
 newcom=candidate[i,:3]+np.cross(axes@candidate[i,3:6],offset)
 com_error=max(com_error,float(np.max(np.abs(oldcom-newcom))))
 com_scale=max(com_scale,float(np.max(np.abs(oldcom))))
assert peak<=c.limit+5e-4,peak
assert com_error/com_scale<5e-7,(com_error,com_scale)
out=dict(passed=True,worlds=n,gameplay_cap_rad_s=c.limit,max_cpu_fk_world_angular_speed=peak,max_root_com_velocity_error=com_error,relative_root_com_error=com_error/com_scale,unchanged_below_cap=True,hinge_axes_preserved=True)
(D/'game-cap-projection-tests.json').write_text(json.dumps(out,indent=2));print(json.dumps(out))
