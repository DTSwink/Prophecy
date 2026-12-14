"""Pelvis upward velocity soft shaping and hard cap for get-ups.

Uses pelvis body-origin world +Z velocity (COM offset already removed), matching
getup_pelvis_horizontal_regularizer and getup_ee_speed.
"""
import torch
from util import torch_util as q


def pelvis_origin_vel_z(rot, com_vel, ang_vel, local_com):
    """World +Z velocity of pelvis body origin [batch]."""
    origin_vel = com_vel - torch.cross(ang_vel, q.quat_rotate(rot, local_com), dim=-1)
    return origin_vel[:, 2]


@torch.jit.script
def getup_pelvis_upward_cost(pelvis_origin_vel: torch.Tensor, soft_limit: float):
    """Squared excess of upward pelvis origin velocity above soft_limit (m/s)."""
    return (pelvis_origin_vel[..., 2] - soft_limit).clamp_min(0.).square()


def pelvis_upward_speed_failure(pelvis_vz, cap_m_s, recovery_rows, ticks):
    """Hard failure if pelvis upward origin velocity exceeds cap_m_s from tick 1."""
    return recovery_rows & (ticks >= 1) & (pelvis_vz > float(cap_m_s))
