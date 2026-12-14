"""End-effector origin speed in the translating AND rotating pelvis frame."""
import torch
from util import torch_util as q


def relative_origin_velocity(pos, rot, origin_velocity, angular_velocity):
    """Inputs [batch, pelvis+effectors, xyz/xyzw], root first; result excludes root."""
    relative = (origin_velocity[:, 1:] - origin_velocity[:, :1]
                - torch.cross(angular_velocity[:, :1].expand_as(pos[:, 1:]),
                              pos[:, 1:] - pos[:, :1], dim=-1))
    inverse = q.quat_conjugate(rot[:, :1]).expand(-1, pos.shape[1]-1, -1)
    return q.quat_rotate(inverse, relative)


def relative_ee_speeds(pos, rot, com_velocity, angular_velocity, local_com):
    origin_velocity = com_velocity - torch.cross(
        angular_velocity, q.quat_rotate(rot, local_com), dim=-1)
    return torch.linalg.vector_norm(
        relative_origin_velocity(pos, rot, origin_velocity, angular_velocity), dim=-1)


def ee_speed_failure(speeds, limits, recovery_rows, ticks):
    return recovery_rows & (ticks >= 1) & torch.any(speeds > limits, dim=-1)
