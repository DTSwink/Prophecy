"""Soft 60-degree finger-direction cone around target motion world heading."""
import torch
from util import torch_util as q

SPEC = {'version': 2, 'scope': 'moving_crawl_both_legs_disabled', 'limit_degrees': 60.0,
        'weight': 38.79580695994729,
        'heading': 'target_crawl_world_travel_direction',
        'hand_axes': [[-1.0, 0.0, 0.0], [1.0, 0.0, 0.0]],
        'form': 'mean_squared_excess_angle_radians',
        'reward_application': 'inside_reciprocal_tracking_loss',
        'calibration_run': '20261105_183054_uefn_slowloco_crawl_wrist_budget110_2048',
        'calibration_replay_sha256': '0efee6df4c075ed757f575d20685018306d35a9b4fc078d85ff683bba9039952'}

@torch.jit.script
def hand_angles(direction_xy: torch.Tensor, hands: torch.Tensor):
    # Deliberately independent of every pelvis orientation component.
    hands = hands / torch.linalg.vector_norm(hands, dim=-1, keepdim=True).clamp_min(1e-8)
    forward = direction_xy / torch.linalg.vector_norm(direction_xy,dim=-1,keepdim=True).clamp_min(1e-8)
    heading = torch.cat((forward,torch.zeros_like(forward[...,:1])),-1)
    axes = torch.zeros_like(hands[..., :3]); axes[..., 0, 0] = -1.; axes[..., 1, 0] = 1.
    fingers = q.quat_rotate(hands, axes)
    return torch.acos((fingers * heading[..., None, :]).sum(-1).clamp(-1., 1.))

@torch.jit.script
def raw_loss(direction_xy: torch.Tensor, hands: torch.Tensor, enabled: torch.Tensor):
    excess = (hand_angles(direction_xy, hands) - 1.0471975511965976).clamp_min(0.).square()
    return (excess * enabled).sum(-1) / enabled.sum(-1).clamp_min(1.)

def recorded_angles(pose, names, direction_xy):
    """Replay overlay only; independent verification uses SciPy separately."""
    p = torch.as_tensor(pose)
    ids = [names.index(side+'_hand') for side in ('right', 'left')]
    direction=torch.as_tensor(direction_xy,dtype=p.dtype).expand(len(pose),2)
    return hand_angles(direction,p[:, ids, 3:7]).numpy()
