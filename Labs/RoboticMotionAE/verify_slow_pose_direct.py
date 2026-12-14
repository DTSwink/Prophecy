"""Independent production replay reward and cost verification."""
import json,sys
from pathlib import Path
import numpy as np
from scipy.spatial.transform import Rotation

def verify(directory):
 p=Path(directory);checks=[]
 with np.load(p/'replay.npz',allow_pickle=False) as z:
  meta=json.loads(str(z['metadata']))
  for i,row in enumerate(meta['replay_rows']):
   suffix='' if i==0 else '_'+str(i);pose=z['pose'+suffix].astype(float);target=z['reference_pose'+suffix].astype(float)
   data=z['data'+suffix];terms=z['loss_terms'+suffix];names=row['loss_term_names'];s=row['pose_direct_cost']
   enabled=np.array([n not in row['excluded_mse_bodies'] for n in row['names']]);dist=np.linalg.norm(pose[:,:,:3]-target[:,:,:3],axis=-1)
   rotation=(Rotation.from_quat(pose[:,:,3:7].reshape(-1,4)).inv()*Rotation.from_quat(target[:,:,3:7].reshape(-1,4))).magnitude().reshape(dist.shape)
   raw=np.column_stack(((np.maximum(dist-.1,0)**2*enabled).mean(-1)*s['position_weight'],(np.maximum(rotation-np.deg2rad(25),0)**2*enabled).mean(-1)*s['rotation_weight']))
   expected=raw*.75/(s['calibration_scale']+raw.sum(-1))[:,None]
   if not row['perturbed_plus_row']:expected[:]=0
   expected[0]=0
   cols=[names.index(n) for n in row['direct_reward_cost_terms']]
   assert np.allclose(expected,terms[:,cols],atol=1e-6)
   assert np.all(expected.sum(-1)<.75)
   reward=1/(1+terms[1:,:4].sum(-1))-expected[1:].sum(-1)-row['loco_failure_penalty']*(data[1:,0]==1)
   assert np.allclose(reward,data[1:,2],atol=5e-5,rtol=2e-6),(row['replay_row_label'],float(abs(reward-data[1:,2]).max()))
   # Existing four terms remain the same weighted objective.
   velocity=z['world_velocities'+suffix].astype(float);weights=enabled.astype(float);weights[row['names'].index('head')]*=3
   for n in row['active_leg_velocity_mse']['affected_bodies_by_motion'].get(row['motion_name'],[]):weights[row['names'].index(n)]*=5
   for col,start,target_start,key in [(1,0,6,'linear_velocity_mse'),(3,3,9,'angular_velocity_mse')]:
    weighted=(((velocity[:,:,start:start+3]-velocity[:,:,target_start:target_start+3])**2)*weights[None,:,None]).mean((1,2))*row['loss_weights'][key]
    assert np.allclose(weighted[1:],terms[1:,col],atol=5e-4,rtol=4e-4)
   checks.append(dict(motion=row['motion_name'],plus=row['perturbed_plus_row'],mean_direct_cost=float(expected[1:].sum(-1).mean()),mean_reward=float(data[1:,2].mean()),frames=len(data)-1))
 assert any(r['plus'] and r['mean_direct_cost']>0 for r in checks)
 resume=json.loads((p/'resume.json').read_text());status=json.loads((p/'status.json').read_text())
 assert resume['normalizer_restored'] and resume['optimizer_restored'] and status['iteration']>resume['iteration_offset']
 return dict(passed=True,rows=checks,iteration=status['iteration'],speed=status['training_transitions_per_second'],all_rewards_verified=True,optimizer_normalizer_restored=True)
if __name__=='__main__':print(json.dumps(verify(sys.argv[1])))
