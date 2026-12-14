"""Pelvis-relative sideways get-up limits; independent of forward thigh swing."""
import torch
from util import torch_util as q


def lateral_measures(pos, rot, ids):
    pelvis, right_thigh, right_shin, right_foot, left_thigh, left_shin, left_foot = ids
    root_rot = torch.nn.functional.normalize(rot[:, pelvis], dim=-1)
    inv = q.quat_conjugate(root_rot)
    right = q.quat_rotate(inv, pos[:, right_shin] - pos[:, right_thigh])
    left = q.quat_rotate(inv, pos[:, left_shin] - pos[:, left_thigh])
    right_angle = torch.atan2(-right[:, 1], torch.linalg.vector_norm(right[:, [0, 2]], dim=-1))
    left_angle = torch.atan2(left[:, 1], torch.linalg.vector_norm(left[:, [0, 2]], dim=-1))
    foot_delta = q.quat_rotate(inv, pos[:, left_foot] - pos[:, right_foot])
    return torch.rad2deg(left_angle + right_angle), torch.abs(foot_delta[:, 1])


def lateral_failure(pos, rot, ids, recovery_rows, ticks, settings, initial=None):
    angle, distance = lateral_measures(pos, rot, ids)
    absolute = (ticks >= settings['first_tick']) & (
        (angle > settings['thigh_spread_degrees']) | (distance > settings['feet_separation_m']))
    growth = torch.zeros_like(absolute)
    if settings.get('no_growth_above_limit_from_init'):
        assert initial is not None
        # Each dimension has its own initial baseline and authored +5% limit.
        # Permit narrowing and initial poses already outside the authored range;
        # prohibit further widening above BOTH the baseline and the +5% cap.
        growth = (ticks > 0) & (
            ((angle > settings['thigh_spread_degrees']) & (angle > initial[:, 0])) |
            ((distance > settings['feet_separation_m']) & (distance > initial[:, 1])))
    return recovery_rows & (absolute | growth)
