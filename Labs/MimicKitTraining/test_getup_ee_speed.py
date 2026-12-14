"""Independent rotating-frame and threshold tests, including nonzero COM offsets."""
import sys,json
from pathlib import Path
import numpy as np
import torch
from scipy.spatial.transform import Rotation as R
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'Saved/MimicKitShared60/getup/package/MimicKit/mimickit'))
from getup_ee_speed import relative_ee_speeds,ee_speed_failure

def main():
    rng=np.random.default_rng(17);n=128
    pos=rng.normal(size=(n,5,3));rot=R.random(n*5,random_state=rng).as_quat().reshape(n,5,4)
    com=rng.normal(size=(n,5,3))*.1
    root_v=rng.normal(size=(n,1,3))*10;root_w=rng.normal(size=(n,1,3))*12
    own_w=rng.normal(size=(n,5,3))*5;own_w[:,:1]=root_w
    offset=R.from_quat(rot.reshape(-1,4)).apply(com.reshape(-1,3)).reshape(n,5,3)
    origin=root_v+np.cross(root_w,pos-pos[:,:1])
    com_v=origin+np.cross(own_w,offset)
    tensor=lambda a:torch.tensor(a,dtype=torch.float64)
    speed=relative_ee_speeds(*map(tensor,[pos,rot,com_v,own_w,com]))
    np.testing.assert_allclose(speed.numpy(),0,atol=1e-12)
    extra=rng.normal(size=(n,4,3))*3;com_v[:,1:]+=extra
    speed=relative_ee_speeds(*map(tensor,[pos,rot,com_v,own_w,com]))
    np.testing.assert_allclose(speed.numpy(),np.linalg.norm(extra,axis=-1),atol=1e-12)
    # Same physical state under arbitrary coordinate rotation and translation.
    g=R.from_rotvec([.4,-.7,1.2]);turn=lambda a:g.apply(a.reshape(-1,3)).reshape(a.shape)
    changed=relative_ee_speeds(*map(tensor,[turn(pos)+[3,5,-7],(g*R.from_quat(rot.reshape(-1,4))).as_quat().reshape(rot.shape),turn(com_v),turn(own_w),com]))
    torch.testing.assert_close(speed,changed,atol=1e-12,rtol=1e-12)
    limits=torch.tensor([6.,6.,5.,5.]);v=torch.zeros((8,4));v[0,0]=6;v[1,0]=6.01;v[2,1]=6.01;v[3,2]=5.01;v[4,3]=5.01;v[5:]=10
    mask=torch.ones(8,dtype=torch.bool);mask[7]=False;ticks=torch.ones(8);ticks[6]=0
    assert ee_speed_failure(v,limits,mask,ticks).tolist()==[False,True,True,True,True,True,False,False]
    report=dict(passed=True,rigid_translation_and_rotation_zero=True,com_to_origin=True,global_frame_invariance=True,
                threshold_equality_allowed=True,both_sides_both_groups=True,tick0_exempt=True,tick1_active=True,recovery_scope_only=True,cases=n)
    (ROOT/'Saved/MimicKitShared60/getup/ee-speed-tests.json').write_text(json.dumps(report,indent=2));print(json.dumps(report))

if __name__=='__main__':main()
