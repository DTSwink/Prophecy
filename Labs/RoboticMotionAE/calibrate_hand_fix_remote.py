import json,sys,pickle,hashlib
from pathlib import Path
import numpy as np,torch
from scipy.spatial.transform import Rotation as Rot,Slerp
R=Path('/workspace/mimickit_trial');D=R/'hand-fix-20261105'
sys.path[:0]=[str(R/'pipeline'),str(R/'MimicKit/mimickit')]
torch.set_num_threads(1)
from anim.mjcf_char_model import MJCFCharModel
from util import torch_util as q
model=MJCFCharModel('cpu');model.load(str(R/'assets/uefn/humanoid_uefn.xml'));names=model.get_body_names()
with (R/'motions/crawl.pkl').open('rb') as f:m=pickle.load(f)
frames=torch.tensor(m['frames'],dtype=torch.float32);p,r=model.forward_kinematics(frames[:,:3],q.exp_map_to_quat(frames[:,3:6]),model.dof_to_rot(frames[:,6:]));r=r.numpy()
duration=(len(frames)-1)/m['fps'];ranges=[];mins=[]
for side in ('right','left'):
 rel=Rot.from_quat(r[:,names.index(side+'_lower_arm')]).inv()*Rot.from_quat(r[:,names.index(side+'_hand')])
 dense=Slerp(np.arange(len(frames))/m['fps'],rel)(np.linspace(0,duration,32769)).as_quat()
 twist=np.unwrap(2*np.arctan2(dense[:,0],dense[:,3]));ranges.append(float(np.ptp(twist)));mins.append(float(np.linalg.norm(dense[:,[0,3]],axis=-1).min()))
# Keep the calibration capture from the initialization checkpoint's run, rather
# than letting this rejected run's reward scale determine the restart.
raw=[];body=[];ref_angles=[]
with np.load(R/'hand-forward-20261105/calibration-replay.npz',allow_pickle=False) as z:
 meta=json.loads(str(z['metadata']))
 for i,row in enumerate(meta['replay_rows']):
  suffix='' if i==0 else '_'+str(i);pose=z['pose'+suffix][1:]
  heading=np.asarray(row['crawl_forward_reward']['target_velocity_xy_m_s']);heading=heading/np.linalg.norm(heading);heading=np.broadcast_to(heading,(len(pose),2))
  fingers=np.stack([Rot.from_quat(pose[:,names.index(s+'_hand'),3:7]).apply(axis) for s,axis in [('right',[-1,0,0]),('left',[1,0,0])]],1)
  angle=np.arccos(np.clip((fingers[:,:,:2]*heading[:,None]).sum(-1),-1,1))
  raw.extend((np.maximum(angle-np.pi/3,0)**2).mean(-1).tolist());body.extend(z['loss_terms'+suffix][1:,:4].sum(-1).tolist())
weight=float(np.mean(body)/np.mean(raw))
out=dict(twist_reference_range_radians=ranges,twist_budget_radians=[1.1*x for x in ranges],twist_projection_min=mins,weight=weight,body_mse_mean=float(np.mean(body)),raw_mean=float(np.mean(raw)),frames=len(raw))
(D/'calibration.json').write_text(json.dumps(out,indent=2));print(json.dumps(out))
