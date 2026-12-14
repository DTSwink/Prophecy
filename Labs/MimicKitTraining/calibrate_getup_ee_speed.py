"""Analytic FK derivatives of the two authored get-ups, with pelvis fixed.

Use the same per-joint shortest-arc SLERP as MotionLib. Search within every
frame interval, not between the end of front and the start of back.
"""
import sys, json, pickle, hashlib
from pathlib import Path
import numpy as np
import torch
from scipy.spatial.transform import Rotation as R

ROOT = Path(__file__).resolve().parents[2]
PACKAGE = ROOT/'Saved/MimicKitShared60/getup/package'
sys.path.insert(0, str(PACKAGE/'MimicKit/mimickit'))
from anim.mjcf_char_model import MJCFCharModel


def trajectory(model, joint0, delta, blend, fps):
    n = len(blend); bodies = model.get_num_joints()
    p = np.zeros((n, bodies, 3)); v = p.copy(); w = p.copy()
    rotations = [R.identity(n)]
    for b in range(1, bodies):
        parent = model.get_parent_id(b)
        offset = rotations[parent].apply(np.broadcast_to(model._local_translation[b].numpy(), (n,3)))
        p[:, b] = p[:, parent]+offset
        v[:, b] = v[:, parent]+np.cross(w[:, parent], offset)
        fixed = R.from_quat(model._local_rotation[b].numpy())
        joint = R.from_rotvec(delta[:, b-1]*blend[:, None])*R.from_quat(joint0[:, b-1])
        rotations.append(rotations[parent]*fixed*joint)
        w[:, b] = w[:, parent]+(rotations[parent]*fixed).apply(delta[:, b-1]*fps)
    return p, v


def main():
    model = MJCFCharModel('cpu');model.load(str(PACKAGE/'assets/uefn/humanoid_uefn.xml'))
    model._local_translation=model._local_translation.double()
    model._local_rotation=model._local_rotation.double()
    names = model.get_body_names();ees = ['right_hand','left_hand','right_foot','left_foot']
    ids = [names.index(n) for n in ees]; clips=[]
    for side in ['front','back']:
        path=PACKAGE/f'motions/recovery/getUp_{side}_quick_robotic.pkl'
        data=pickle.loads(path.read_bytes());frames=np.asarray(data['frames']);fps=float(data['fps'])
        jr=model.dof_to_rot(torch.as_tensor(frames[:,6:],dtype=torch.float64)).numpy()
        # Spatial relative angular displacement in the joint's parent frame.
        delta=(R.from_quat(jr[1:].reshape(-1,4))*R.from_quat(jr[:-1].reshape(-1,4)).inv()).as_rotvec().reshape(-1,len(names)-1,3)
        peaks=[]
        for subdivisions in [32,128]:
            blend=np.tile(np.linspace(0,1,subdivisions+1),len(delta))
            j0=np.repeat(jr[:-1],subdivisions+1,axis=0);d=np.repeat(delta,subdivisions+1,axis=0)
            pos,vel=trajectory(model,j0,d,blend,fps)
            speed=np.linalg.norm(vel[:,ids],axis=-1);imax=speed.argmax(0)
            peaks.append(speed.max(0))
        assert np.max(np.abs(peaks[-1]-peaks[-2])) < 0.001, 'Peak search needs refinement'
        # Independent central finite differences validate the analytic derivative.
        indices=np.arange(0,len(blend),max(1,len(blend)//150));h=1e-5
        a=trajectory(model,j0[indices],d[indices],blend[indices]+h,fps)[0]
        b=trajectory(model,j0[indices],d[indices],blend[indices]-h,fps)[0]
        np.testing.assert_allclose((a-b)*fps/(2*h),vel[indices],atol=2e-7,rtol=2e-6)
        # Confirm our independent FK agrees with the training model.
        j=(R.from_rotvec((d[indices]*blend[indices,None,None]).reshape(-1,3))*R.from_quat(j0[indices].reshape(-1,4))).as_quat().reshape(len(indices),-1,4)
        root=torch.zeros((len(indices),3),dtype=torch.float64);quat=torch.zeros((len(indices),4),dtype=torch.float64);quat[:,3]=1
        fk,_=model.forward_kinematics(root,quat,torch.tensor(j))
        np.testing.assert_allclose(fk.numpy(),pos[indices],atol=2e-7)
        clips.append(dict(clip=path.stem,sha256=hashlib.sha256(path.read_bytes()).hexdigest(),fps=fps,frames=len(frames),
            peak_m_s=dict(zip(ees,map(float,peaks[-1]))),peak_frame=dict(zip(ees,(imax//129+(imax%129)/128).tolist())),
            refinement_max_difference_m_s=float(np.max(peaks[-1]-peaks[-2]))))
    peak={group:max(c['peak_m_s'][side+'_'+body] for c in clips for side in ['right','left']) for group,body in [('hands','hand'),('feet','foot')]}
    report=dict(peak_m_s=peak,limits_m_s={k:v*1.1 for k,v in peak.items()},leeway_fraction=.1,first_tick=1,
        body_order=ees,scope='all normal, perturbed and perturbed+ get-ups; shared front/back caps',
        point='hand/foot body origins (wrist/ankle), not COM',
        metric='norm(R_pelvis^-1 * (v_EE_origin - v_pelvis_origin - omega_pelvis cross (p_EE - p_pelvis)))',
        reference='analytic derivative of authored per-joint SLERP, pelvis fixed; 128 samples per frame interval, convergence checked',
        failure_penalty='existing cohort failure penalty once',clips=clips,analytic_derivative_and_fk_verified=True)
    out=ROOT/'Saved/MimicKitShared60/getup/ee-speed-limits.json';out.write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps(report,indent=2))


if __name__=='__main__':main()
