"""Read-only fixed-weight calibration from the latest saved production replay."""
import json,sys,shutil,hashlib
from pathlib import Path
import numpy as np
from scipy.spatial.transform import Rotation
R=Path('/workspace/mimickit_trial');D=R/'hand-forward-20261105';D.mkdir(exist_ok=True)
run=sys.argv[1];src=R/'runs'/run/'replay.npz';dst=D/'calibration-replay.npz';shutil.copy2(src,dst)
def angles(pose,names):
    mat=Rotation.from_quat(pose[:,names.index('pelvis'),3:7]).as_matrix()
    forward=-mat[:,:2,0];side=mat[:,:2,1]
    forward=np.where((np.sum(forward**2,axis=-1)<.25**2)[:,None],np.stack((-side[:,1],side[:,0]),-1),forward)
    forward=forward/np.linalg.norm(forward,axis=-1,keepdims=True)
    heading=np.column_stack((forward,np.zeros(len(forward))))
    hand=np.stack([Rotation.from_quat(pose[:,names.index(s+'_hand'),3:7]).apply([sign,0,0]) for s,sign in [('right',-1),('left',1)]],1)
    return np.arccos(np.clip((hand*heading[:,None]).sum(-1),-1,1))
raw=[];body=[];rows=[]
with np.load(dst,allow_pickle=False) as z:
    meta=json.loads(str(z['metadata']))
    for i,row in enumerate(meta['replay_rows']):
        suffix='' if i==0 else '_'+str(i);a=angles(z['pose'+suffix][1:],row['names'])
        r=np.maximum(a-np.pi/3,0)**2;r=r.mean(-1)
        b=z['loss_terms'+suffix][1:,:4].sum(-1)
        assert row['motion_name']=='crawl' and row['disabled_limb_code']==12
        raw.extend(r.tolist());body.extend(b.tolist())
        rows.append(dict(row=i,frames=len(r),angles_mean_deg=np.rad2deg(a.mean(0)).tolist(),outside_fraction=(a>np.pi/3).mean(0).tolist(),raw_mean=float(r.mean()),body_mean=float(b.mean())))
weight=float(np.mean(body)/np.mean(raw));assert np.isfinite(weight) and weight>0
spec=dict(version=1,scope='moving_crawl_both_legs_disabled',limit_degrees=60.,weight=weight,heading='pelvis_negative_x_horizontal_side_y_fallback_0.25',hand_axes=[[-1.,0.,0.],[1.,0.,0.]],form='mean_squared_excess_angle_radians',reward_application='inside_reciprocal_tracking_loss',calibration_run=run,calibration_replay_sha256=hashlib.sha256(dst.read_bytes()).hexdigest())
out=dict(spec=spec,frames=len(raw),body_mse_mean=float(np.mean(body)),raw_mean=float(np.mean(raw)),weighted_mean=float(np.mean(raw)*weight),rows=rows)
(D/'calibration.json').write_text(json.dumps(out,indent=2));print(json.dumps(out))
