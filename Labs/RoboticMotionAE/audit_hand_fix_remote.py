import os,sys,json,pickle
from pathlib import Path
import numpy as np,torch
from scipy.spatial.transform import Rotation as Rot,Slerp
R=Path('/workspace/mimickit_trial');D=R/'hand-fix-20261105';D.mkdir(exist_ok=True)
sys.path[:0]=[str(R/'pipeline'),str(R/'MimicKit/mimickit')]
torch.set_num_threads(1)
from anim.mjcf_char_model import MJCFCharModel
from util import torch_util as q
model=MJCFCharModel('cpu');model.load(str(R/'assets/uefn/humanoid_uefn.xml'));names=model.get_body_names()
with (R/'motions/crawl.pkl').open('rb') as f:m=pickle.load(f)
frames=torch.tensor(m['frames'],dtype=torch.float32);pos,rot=model.forward_kinematics(frames[:,:3],q.exp_map_to_quat(frames[:,3:6]),model.dof_to_rot(frames[:,6:]));pos=pos.numpy();rot=rot.numpy()
def wrist(p,r):
 out=[]
 for side in ('right','left'):
  rel=Rot.from_quat(r[:,names.index(side+'_lower_arm')]).inv()*Rot.from_quat(r[:,names.index(side+'_hand')]);v=rel.as_quat();twist=np.unwrap(2*np.arctan2(v[:,0],v[:,3]))
  steps=(rel[1:]*rel[:-1].inv()).magnitude();s=np.r_[0,np.cumsum(steps)];travel=s-s[np.maximum(0,np.arange(len(s))-15)]
  out.append(dict(side=side,twist_range_deg=float(np.rad2deg(np.ptp(twist))),net_twist_deg=float(np.rad2deg(twist[-1]-twist[0])),twist_projection_min=float(np.linalg.norm(v[:,[0,3]],axis=-1).min()),travel15_max_deg=float(np.rad2deg(travel.max())),twist_degrees=np.rad2deg(twist).tolist()))
 return out
out=dict(reference=wrist(pos,rot),reference_frame0=dict(pelvis=pos[0,0].tolist(),head=pos[0,names.index('head')].tolist(),pelvis_matrix=Rot.from_quat(rot[0,0]).as_matrix().tolist()),rows=[])
payload=json.loads((D/'rollout34981.json').read_text());conv=np.array([[1,0,0],[0,0,1],[0,-1,0]])
for i,row in enumerate(payload['rows']):
 p=np.asarray(payload['positions'][i])@conv;r=Rot.from_matrix((np.asarray(payload['basis'][i])@conv).swapaxes(-1,-2).reshape(-1,3,3)).as_quat().reshape(len(p),-1,4)
 rec=wrist(p,r);t=min(44,len(p)-1);mat=Rot.from_quat(r[t,0]).as_matrix();head=p[t,names.index('head')]-p[t,0]
 old=-mat[:2,0];fallback=np.array([-mat[1,1],mat[0,1]])
 out['rows'].append(dict(row=i,frames=len(p),wrist=rec,at44=dict(pelvis_axes=mat.tolist(),head_direction=head.tolist(),old_heading_deg=float(np.rad2deg(np.arctan2(old[1],old[0]))),lateral_heading_deg=float(np.rad2deg(np.arctan2(fallback[1],fallback[0]))),hand_axes=[Rot.from_quat(r[t,names.index(s+'_hand')]).apply([sgn,0,0]).tolist() for s,sgn in [('right',-1),('left',1)]])))
(D/'audit.json').write_text(json.dumps(out,indent=2))
compact=json.loads(json.dumps(out))
for group in [compact['reference']]+[x['wrist'] for x in compact['rows']]:
 for x in group:x.pop('twist_degrees')
print(json.dumps(compact))
