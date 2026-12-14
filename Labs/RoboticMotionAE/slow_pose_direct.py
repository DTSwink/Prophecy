"""Perturbed+ pose costs outside reciprocal tracking reward."""
import math
import numpy as np
import torch

NAMES=('pose_position_direct','pose_rotation_direct')

def validate_spec(s):
    assert s['version']==1 and s['scope']=='rotation_plus'
    assert s['position_leeway_m']==.10 and s['rotation_leeway_degrees']==25.
    assert s['maximum_per_tick']==.75 and s['calibration_scale']>0
    assert s['position_weight']>0 and s['rotation_weight']>0
    assert s['form']=='bounded_direct_squared_excess'

def costs(pos,rot,target_pos,target_rot,enabled,active,s):
    distance=torch.linalg.vector_norm(pos-target_pos,dim=-1)
    dot=(rot*target_rot).sum(-1).abs()/(rot.norm(dim=-1)*target_rot.norm(dim=-1)).clamp_min(1e-12)
    angle=2*torch.acos(dot.clamp(0.,1.))
    p=(torch.clamp_min(distance-s['position_leeway_m'],0.).square()*enabled).mean(-1)*s['position_weight']
    r=(torch.clamp_min(angle-math.radians(s['rotation_leeway_degrees']),0.).square()*enabled).mean(-1)*s['rotation_weight']
    scale=s['maximum_per_tick']/(s['calibration_scale']+p+r)
    return torch.stack((p*scale,r*scale),-1)*active[:,None]

def recorded_costs(pose,target,names,excluded,active,s):
    """Independent NumPy geometry for replay export and validation."""
    from scipy.spatial.transform import Rotation
    enabled=np.array([n not in excluded for n in names])
    distance=np.linalg.norm(pose[:,:,:3]-target[:,:,:3],axis=-1)
    a=Rotation.from_quat(pose[:,:,3:7].reshape(-1,4));b=Rotation.from_quat(target[:,:,3:7].reshape(-1,4))
    angle=(a.inv()*b).magnitude().reshape(distance.shape)
    p=(np.maximum(distance-s['position_leeway_m'],0.)**2*enabled).mean(-1)*s['position_weight']
    r=(np.maximum(angle-np.deg2rad(s['rotation_leeway_degrees']),0.)**2*enabled).mean(-1)*s['rotation_weight']
    values=np.column_stack((p,r))*s['maximum_per_tick']/(s['calibration_scale']+p+r)[:,None]
    return values*active
