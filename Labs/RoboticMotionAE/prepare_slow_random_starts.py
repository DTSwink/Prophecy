"""Offline random local poses, uniform axis/angle and exact floor support."""
import sys,json,hashlib,xml.etree.ElementTree as ET
from pathlib import Path
import numpy as np
import torch
from scipy.spatial.transform import Rotation as R
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'Labs/MimicKitTraining'))
from ground_random_phat_poses import floor_heights,MJCFCharModel

def main():
 torch.set_num_threads(1)
 source=ROOT/'Saved/MimicKitEquipment/random-phat-poses/corpus.npz'
 modelpath=ROOT/'Saved/MimicKitSlowLoco/package/assets/uefn/humanoid_uefn.xml'
 out=ROOT/'Saved/MimicKitSlowLoco/rotation-curriculum-20261110';out.mkdir(exist_ok=True)
 model=MJCFCharModel('cpu');model.load(str(modelpath));names=model.get_body_names()
 with np.load(source,allow_pickle=False) as z:
  assert z['body_names'].tolist()==names
  dof=np.repeat(z['dof'],8,axis=0).copy()
 rng=np.random.default_rng(20261110);n=len(dof)
 axis=rng.normal(size=(n,3));axis/=np.linalg.norm(axis,axis=1,keepdims=True)
 angle=rng.uniform(0,2*np.pi,n)
 quat=R.from_rotvec(axis*angle[:,None]).as_quat().astype(np.float32)
 root=np.zeros((n,3),np.float32);joint=model.dof_to_rot(torch.from_numpy(dof))
 bodies=[];tree=ET.parse(modelpath)
 for name in names:
  b=tree.find(f".//body[@name='{name}']")
  bodies.append(dict(name=name,shapes=[dict(type=g.get('type','sphere'),size=list(map(float,g.get('size').split())),pos=list(map(float,g.get('pos','0 0 0').split())),quat=np.roll(list(map(float,g.get('quat','1 0 0 0').split())),-1).tolist()) for g in b.findall('geom')]))
 def fk():
  with torch.no_grad():p,q=model.forward_kinematics(torch.from_numpy(root),torch.from_numpy(quat),joint)
  return torch.cat((p,q),-1).numpy()
 pose=fk();root[:,2]=-floor_heights(pose,bodies).min(1)+2e-6
 pose=fk();clearance=floor_heights(pose,bodies,corners=True).min(1)
 assert np.isfinite(pose).all() and np.all(clearance>=0)
 np.savez_compressed(out/'nonlimp-random-starts.npz',root_pos=root,root_rot=quat,dof=dof,
                     body_pose=pose,body_names=np.array(names),axis=axis.astype(np.float32),angle=angle.astype(np.float32),minimum_clearance=clearance)
 report=dict(count=n,local_pose_count=n//8,source=str(source),source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),model_sha256=hashlib.sha256(modelpath.read_bytes()).hexdigest(),seed=20261110,rotation='uniform sphere axis; independent uniform angle [0,360) degrees',minimum_clearance_m=float(clearance.min()),maximum_clearance_m=float(clearance.max()),floor_check='all model colliders; box corners independently checked',runtime_work='sample and gather baked transforms; no floor solve',deployment='prepared only, not yet connected to training')
 (out/'random-starts-report.json').write_text(json.dumps(report,indent=2));print(json.dumps(report))
if __name__=='__main__':main()
