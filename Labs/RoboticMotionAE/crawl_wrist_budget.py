"""Rolling angular travel budget, measured in each forearm's frame."""
import torch
from util import torch_util as q

SPEC = {'version': 2, 'scope': 'moving_crawl_both_legs_disabled', 'window_ticks': 15, 'policy_fps': 30, 'playback_rate': 0.4, 'warmup_ticks': 20, 'persistence_ticks': 3, 'multiplier': 1.1, 'hands': ['right', 'left'], 'reference_max_radians': [2.386370635356716, 2.062750849138364], 'budget_radians': [2.6250076988923876, 2.2690259340522005], 'reference_motion_sha256': '7b1e3f15843521a6495906629582f50ae2ac5e24841f329f7b62cc274aa3698a', 'measurement': 'short_window_travel_plus_episode_unwrapped_forearm_x_twist_range', 'episode_twist_reference_range_radians': [1.4826164048619133, 1.4486547724038075], 'episode_twist_budget_radians': [1.6308780453481047, 1.5935202496441883], 'twist_projection_epsilon': 0.05}

@torch.jit.script
def relative_rotation(forearm: torch.Tensor, hand: torch.Tensor):
    return q.quat_mul(q.quat_conjugate(forearm), hand)

@torch.jit.script
def angle_step(previous: torch.Tensor, current: torch.Tensor):
    delta = q.quat_mul(current, q.quat_conjugate(previous))
    return 2. * torch.atan2(torch.linalg.vector_norm(delta[..., :3], dim=-1), delta[..., 3].abs())

@torch.jit.script
def twist_increment(previous: torch.Tensor, current: torch.Tensor):
    # Quaternion sign invariant wrapped swing-twist increment about forearm X.
    # Near the 180-degree swing singularity, integrate local axial angular
    # displacement instead; never clear accumulated turns or restart history.
    previous=previous/torch.linalg.vector_norm(previous,dim=-1,keepdim=True).clamp_min(1e-8)
    current=current/torch.linalg.vector_norm(current,dim=-1,keepdim=True).clamp_min(1e-8)
    current=torch.where((previous*current).sum(-1,keepdim=True)<0.,-current,current)
    px,pw=previous[...,0],previous[...,3];cx,cw=current[...,0],current[...,3]
    delta=2.*torch.atan2(cx*pw-cw*px,cw*pw+cx*px)
    delta=torch.atan2(torch.sin(delta),torch.cos(delta))
    relative=q.quat_mul(current,q.quat_conjugate(previous))
    relative=torch.where(relative[...,3:4]<0.,-relative,relative)
    norm=torch.linalg.vector_norm(relative[...,:3],dim=-1)
    axial=2.*torch.atan2(norm,relative[...,3])*relative[...,0]/norm.clamp_min(1e-8)
    valid=((px.square()+pw.square())>=.05**2)&((cx.square()+cw.square())>=.05**2)
    return torch.where(valid,delta,axial)

class WristBudget:
    def __init__(self, n, device):
        self.previous = torch.zeros((n, 2, 4), device=device)
        self.previous[..., 3] = 1.
        self.history = torch.zeros((n, 15, 2), device=device)
        self.travel = torch.zeros((n, 2), device=device)
        self.streak = torch.zeros((n, 2), device=device, dtype=torch.long)
        self.failed = torch.zeros(n, device=device, dtype=torch.bool)
        self.budget = torch.tensor(SPEC['budget_radians'], device=device)
        self.twist_budget = torch.tensor(SPEC['episode_twist_budget_radians'], device=device)
        self.twist = torch.zeros((n,2),device=device)
        self.twist_min = torch.zeros_like(self.twist)
        self.twist_max = torch.zeros_like(self.twist)
        self.twist_range = torch.zeros_like(self.twist)
        self.travel_streak = torch.zeros_like(self.streak)
        self.twist_streak = torch.zeros_like(self.streak)

    def reset(self, ids, relative):
        self.previous[ids] = relative
        self.history[ids] = 0.
        self.travel[ids] = 0.
        self.streak[ids] = 0
        self.failed[ids] = False
        self.twist[ids]=0.;self.twist_min[ids]=0.;self.twist_max[ids]=0.;self.twist_range[ids]=0.
        self.travel_streak[ids]=0;self.twist_streak[ids]=0

    def update(self, relative, ticks, active):
        step = angle_step(self.previous, relative)
        self.twist.add_(twist_increment(self.previous,relative))
        self.twist_min.copy_(torch.minimum(self.twist_min,self.twist))
        self.twist_max.copy_(torch.maximum(self.twist_max,self.twist))
        self.twist_range.copy_(self.twist_max-self.twist_min)
        self.previous.copy_(relative)
        self.history = torch.roll(self.history, -1, 1)
        self.history[:, -1] = step
        self.travel.copy_(self.history.sum(1))
        high = (self.travel > self.budget) & (ticks[:, None] >= 20) & active[:, None]
        self.travel_streak.copy_(torch.where(high,self.travel_streak+1,0))
        twist_high=(self.twist_range>self.twist_budget)&(ticks[:,None]>=20)&active[:,None]
        self.twist_streak.copy_(torch.where(twist_high,self.twist_streak+1,0))
        self.streak.copy_(torch.maximum(self.travel_streak,self.twist_streak))
        self.failed.copy_((self.streak >= 3).any(-1))
        return self.failed

def recorded(pose, names, spec):
    """Independent SciPy reconstruction, including reset, grace and persistence."""
    import numpy as np
    from scipy.spatial.transform import Rotation
    travel = np.zeros((len(pose), 2))
    streak = np.zeros((len(pose), 2), dtype=np.int64)
    for j, side in enumerate(spec['hands']):
        arm = Rotation.from_quat(pose[:, names.index(side+'_lower_arm'), 3:7])
        hand = Rotation.from_quat(pose[:, names.index(side+'_hand'), 3:7])
        relative = arm.inv()*hand
        steps = (relative[1:]*relative[:-1].inv()).magnitude()
        sums = np.r_[0., np.cumsum(steps)]
        for t in range(1, len(pose)):
            travel[t, j] = sums[t]-sums[max(0, t-15)]
            high = spec['enabled'] and t >= 20 and travel[t, j] > spec['budget_radians'][j]
            streak[t, j] = streak[t-1, j]+1 if high else 0
    if spec.get('version',1)>=2:
        _,twist_streak=recorded_twist(pose,names,spec)
        streak=np.maximum(streak,twist_streak)
    return travel, streak, (streak >= 3).any(-1)

def recorded_twist(pose,names,spec):
    import numpy as np
    from scipy.spatial.transform import Rotation
    ranges=np.zeros((len(pose),2));streak=np.zeros((len(pose),2),dtype=np.int64)
    for j,side in enumerate(spec['hands']):
        relative=Rotation.from_quat(pose[:,names.index(side+'_lower_arm'),3:7]).inv()*Rotation.from_quat(pose[:,names.index(side+'_hand'),3:7])
        quat=relative.as_quat();twist=np.unwrap(2*np.arctan2(quat[:,0],quat[:,3]));increments=np.diff(twist)
        valid=np.linalg.norm(quat[:,[0,3]],axis=-1)>=spec['twist_projection_epsilon']
        axial=(relative[1:]*relative[:-1].inv()).as_rotvec()[:,0]
        increments=np.where(valid[:-1]&valid[1:],increments,axial)
        accumulated=np.r_[0.,np.cumsum(increments)]
        ranges[:,j]=np.maximum.accumulate(accumulated)-np.minimum.accumulate(accumulated)
        for t in range(1,len(pose)):
            high=spec['enabled'] and t>=20 and ranges[t,j]>spec['episode_twist_budget_radians'][j]
            streak[t,j]=streak[t-1,j]+1 if high else 0
    return ranges,streak
