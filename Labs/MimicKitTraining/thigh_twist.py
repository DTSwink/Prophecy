"""Axial hip twist relative to anatomical neutral; xyzw quaternions."""
import torch
from util import torch_util as q


@torch.jit.script
def thigh_twist_radians(pelvis, thighs, neutral, axis):
    local = q.quat_mul(q.quat_conjugate(pelvis[:, None].expand_as(thighs)), thighs)
    delta = q.quat_mul(q.quat_conjugate(neutral.expand_as(local)), local)
    axial = (delta[..., :3] * axis).sum(-1)
    # Swing-twist projection. At exactly 180-degree pure swing, twist is
    # indeterminate; use zero rather than introducing a numerical spike.
    valid = axial.square() + delta[..., 3].square() > 1e-12
    angle = 2. * torch.atan2(axial, delta[..., 3])
    wrapped = torch.remainder(angle + torch.pi, 2. * torch.pi) - torch.pi
    return torch.where(valid, wrapped, 0.)


@torch.jit.script
def thigh_twist_cost(angles, limit: float):
    return (angles.abs() - limit).clamp_min(0.).square().mean(-1)
