"""Pelvis-referential foot height constraint for get-ups.

In humanoid_uefn.xml, the pelvis local frame has +X forward, +Y left, +Z up
(toward torso and head). A foot is above the pelvis in the pelvis referential
iff dot(p_foot - p_pelvis, pelvis_up_world) > 0, equivalently the Z component
of R_pelvis^T * (p_foot - p_pelvis).
"""
import torch
from util import torch_util as q


def foot_pelvis_z(pos, rot, ids):
    """Return [batch, 2] pelvis-local Z of [right_foot, left_foot] body origins."""
    pelvis, right_foot, left_foot = ids
    root_rot = torch.nn.functional.normalize(rot[:, pelvis], dim=-1)
    inv = q.quat_conjugate(root_rot)
    root_pos = pos[:, pelvis]
    right_z = q.quat_rotate(inv, pos[:, right_foot] - root_pos)[:, 2]
    left_z = q.quat_rotate(inv, pos[:, left_foot] - root_pos)[:, 2]
    return torch.stack((right_z, left_z), dim=-1)


def foot_above_pelvis_cost(foot_z, soft_limit_m):
    """Mean squared excess above soft_limit_m across both feet."""
    return (foot_z - float(soft_limit_m)).clamp_min(0.).square().mean(dim=-1)


def foot_above_pelvis_failure(pos, rot, ids, recovery_rows, ticks, settings, initial=None):
    """Hard failure if either foot rises above limit_m in the pelvis referential.

    For starts where a foot already begins <= limit_m (>92% perturbed, 100% normal),
    no_growth_above_limit_from_init enforces strict failure from tick 1 (zero grace).
    For the ~8% of ragdoll limp starts that spawn already folded above limit_m,
    forbids any upward growth from tick 1 and enforces <= limit_m unconditionally
    by first_tick (default 12 = 0.40s).
    """
    foot_z = foot_pelvis_z(pos, rot, ids)
    limit = float(settings['limit_m'])
    first_tick = int(settings['first_tick'])
    absolute = (ticks >= first_tick) & (foot_z > limit).any(dim=-1)
    growth = torch.zeros_like(absolute)
    if settings.get('no_growth_above_limit_from_init', True):
        assert initial is not None
        growth = (ticks >= 1) & ((foot_z > limit) & (foot_z > initial)).any(dim=-1)
    return recovery_rows & (absolute | growth)
