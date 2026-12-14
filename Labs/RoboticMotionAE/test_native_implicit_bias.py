"""Compare the GPU backport to MuJoCo's CPU implicit integrator on saved state."""
from pathlib import Path
import sys,json
ROOT=Path(__file__).resolve().parents[2];D=ROOT/'Saved/MimicKitSlowLoco/physics60-20261109'
sys.path[:0]=[str(D/'cpu-runtime'),str(D),str(Path(__file__).parent)]
import reproduce_slow60_cpu as fixture
import mujoco as mj,mujoco_warp as mjw,numpy as np,warp as wp
from native_implicit_bias import NativeImplicitBias
wp.init();wp.set_device('cuda:0')
results=[]
for scale in [0.,.1,.5,1.]:
    m,z,q,v,ids,dofs=fixture.load();m.actuator_gainprm[:]=0;m.actuator_biasprm[:]=0
    m.opt.integrator=mj.mjtIntegrator.mjINT_IMPLICITFAST
    d=mj.MjData(m);d.qpos[:]=q;d.qvel[:]=v*scale;mj.mj_forward(m,d)
    M=np.zeros((m.nv,m.nv));mj.mj_fullM(m,M,d.qM);rhs=M@d.qacc
    wm=mjw.put_model(m);wd=mjw.put_data(m,d,nworld=1,nconmax=150,njmax=450)
    wd.efc.Ma.assign(rhs[None].astype(np.float32))
    solve=NativeImplicitBias(wm,wd,m);gpu=solve.solve().numpy()[0]
    initial=d.qvel.copy();m.opt.integrator=mj.mjtIntegrator.mjINT_IMPLICIT;mj.mj_implicit(m,d)
    expected=(d.qvel-initial)/m.opt.timestep
    error=float(np.max(np.abs(gpu-expected)));rel=float(np.linalg.norm(gpu-expected)/max(np.linalg.norm(expected),1e-8))
    print(json.dumps(dict(scale=scale,max_error=error,relative_error=rel)),flush=True)
    assert rel<5e-4
    results.append(dict(scale=scale,max_error=error,relative_error=rel))
(D/'native-implicit-cpu-parity.json').write_text(json.dumps(dict(passed=True,results=results),indent=2))
