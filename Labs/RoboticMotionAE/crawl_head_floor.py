"""Floor clearance of the actual head capsule; excludes neck colliders."""
import torch
from util import torch_util as q
SPEC = {'version': 1, 'warmup_ticks': 20, 'clearance_m': 0.002, 'scope': 'moving_crawl_both_legs_disabled', 'shape': 'head_shape0', 'radius_m': 0.08625, 'endpoints': [[0.12003232111257074, 0.017578646168820197, -3.5695495572640054e-10], [0.16919607690289926, -0.012240384134431176, 3.427029783503664e-10]], 'measurement': 'head_capsule_lowest_world_z', 'floor_z': 0.0}

@torch.jit.script
def clearance(pos:torch.Tensor,rot:torch.Tensor,ends:torch.Tensor,radius:float):
    n=pos.shape[0]
    world=pos[:,None,:]+q.quat_rotate(rot[:,None,:].expand(-1,2,-1),ends.expand(n,-1,-1))
    return world[:,:,2].amin(-1)-radius

@torch.jit.script
def detected(bottom:torch.Tensor,ticks:torch.Tensor,active:torch.Tensor):
    return active & (ticks>=20) & (bottom<=0.002)

def recorded(pose,head_id,spec):
    import numpy as np
    p=pose[:,head_id,:3];quat=pose[:,head_id,3:7]
    v=np.asarray(spec['endpoints'])[None,:,:];xyz=quat[:,None,:3];w=quat[:,None,3:4]
    t=2*np.cross(xyz,v);points=p[:,None,:]+v+w*t+np.cross(xyz,t)
    bottom=points[:,:,2].min(-1)-spec['radius_m']
    flags=(np.arange(len(pose))>=spec['warmup_ticks'])&(bottom<=spec['clearance_m'])&spec['enabled']
    return bottom,flags
