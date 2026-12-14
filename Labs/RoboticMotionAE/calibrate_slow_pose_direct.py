"""Calibrate fixed direct pose cost from the exact user-reported stuck rollout."""
from pathlib import Path
import json,math,shutil
import numpy as np
import torch
from scipy.spatial.transform import Rotation,Slerp
from slow_pose_direct import costs,recorded_costs,validate_spec
ROOT=Path(__file__).resolve().parents[2];P=ROOT/'Saved/MimicKitSlowLoco/package';D=P.parent/'pose-direct-20261111'
D.mkdir(exist_ok=True)
def main():
 path=P.parent/'sitting-stall-20261110/exact-replay.npz'
 with np.load(path,allow_pickle=False) as z:
  meta=json.loads(str(z['metadata']));i=next(i for i,r in enumerate(meta['replay_rows']) if r['motion_name']=='sitting');row=meta['replay_rows'][i]
  suffix='_'+str(i) if i else '';pose=z['pose'+suffix].astype(float);target=z['reference_pose'+suffix].astype(float);base=z['loss_terms'+suffix][:,:4].sum(-1);reward=z['data'+suffix][:,2]
 s=dict(version=1,scope='rotation_plus',form='bounded_direct_squared_excess',position_leeway_m=.1,rotation_leeway_degrees=25.,maximum_per_tick=.75,
  position_weight=row['loss_weights']['position_mse']/3.,rotation_weight=row['loss_weights']['rotation_mse']*2./9.,calibration_scale=1.,calibration_source='sitting replay78327 row4 ticks181..300')
 v=recorded_costs(pose,target,row['names'],[],True,s).sum(-1)
 raw=v/(.75-v);s['calibration_scale']=float(raw[181:].mean()/2.)
 validate_spec(s);val=recorded_costs(pose,target,row['names'],[],True,s)
 t=lambda x:torch.tensor(x,dtype=torch.float32)
 actual=costs(t(pose[:,:,:3]),t(pose[:,:,3:7]),t(target[:,:,:3]),t(target[:,:,3:7]),torch.ones(len(row['names'])),torch.ones(len(pose),dtype=torch.bool),s).numpy()
 assert np.allclose(actual,val,atol=1e-6)
 assert np.all(val>=0) and np.all(val.sum(-1)<.75)
 improvements=[]
 for fraction in (0,.1,.5,1.):
  a=pose[285:286].copy();b=target[285:286]
  a[:,:,:3]=(1-fraction)*a[:,:,:3]+fraction*b[:,:,:3]
  for j in range(a.shape[1]):a[0,j,3:7]=Slerp([0,1],Rotation.from_quat(np.vstack((pose[285,j,3:7],b[0,j,3:7]))))([fraction]).as_quat()[0]
  newcost=recorded_costs(a,b,row['names'],[],True,s).sum()
  improvements.append(dict(pose_interpolation=fraction,direct_cost=float(newcost)))
 assert all(improvements[i]['direct_cost']>improvements[i+1]['direct_cost'] for i in range(3))
 assert improvements[-1]['direct_cost']==0
 # Analytic terminal escape check: discounted bound is stricter than an actual
 # 300-tick episode with reciprocal reward >=0. Failure bootstrap remains zero.
 gamma=.99;worst=s['maximum_per_tick']/(1-gamma);assert worst<100
 report=dict(spec=s,backend_agreement_max=float(abs(actual-val).max()),gamma=gamma,worst_infinite_discounted_pose_cost=worst,
  minimum_failure_penalty=100,frame285_direct_cost=float(val[285].sum()),frame285_old_reward=float(reward[285]),frame285_new_reward=float(reward[285]-val[285].sum()),
  pose_improvements=improvements,windows=[])
 for lo,hi in [(1,30),(31,90),(181,300)]:
  report['windows'].append(dict(ticks=[lo,hi],old_reward=float(reward[lo:hi+1].mean()),direct_cost=float(val[lo:hi+1].sum(-1).mean()),new_reward=float((reward[lo:hi+1]-val[lo:hi+1].sum(-1)).mean())))
 (D/'calibration.json').write_text(json.dumps(report,indent=2));(D/'spec.json').write_text(json.dumps(s,indent=2));print(json.dumps(report,indent=2))
if __name__=='__main__':main()
