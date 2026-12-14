"""Proactive anti-freeze / anti-stall cost for 240 Hz get-up recovery.

Penalizes freezing on the floor OR holding a rigid pose waiting passively for gravity
to tumble the robot while the head is still below 85% standing height.
Zero penalty whenever the robot is actively rising (head or pelvis +Z speed) OR
proactively articulating its limbs/torso relative to the pelvis to self-right.
"""
import torch


@torch.jit.script
def getup_freeze_stall_cost(head_pos_z: torch.Tensor, head_vel_z: torch.Tensor,
                            pelvis_vel_z: torch.Tensor, body_ang_vel: torch.Tensor,
                            stand_head_z: torch.Tensor, ticks: torch.Tensor,
                            active_rows: torch.Tensor,
                            head_frac: float = 0.85,
                            head_vz_ref: float = 0.50,
                            pelvis_vz_ref: float = 0.35,
                            rel_ang_ref: float = 2.20) -> torch.Tensor:
    low_head = head_pos_z < (head_frac * stand_head_z)
    active = active_rows & (ticks >= 1) & low_head
    up_h = head_vel_z.clamp_min(0.) / head_vz_ref
    up_p = pelvis_vel_z.clamp_min(0.) / pelvis_vz_ref
    rel_ang = torch.linalg.vector_norm(body_ang_vel[:, 1:] - body_ang_vel[:, :1], dim=-1).mean(dim=-1)
    artic = rel_ang / rel_ang_ref
    activity = torch.maximum(torch.maximum(up_h, up_p), artic)
    raw = (1.0 - activity).clamp_min(0.).square()
    return torch.where(active, raw, torch.zeros_like(raw))


@torch.jit.script
def getup_freeze_stall_cost_v2(head_pos_z: torch.Tensor, head_vel_z: torch.Tensor,
                               pelvis_vel_z: torch.Tensor, body_ang_vel: torch.Tensor,
                               major_ids: torch.Tensor, stand_head_z: torch.Tensor,
                               ticks: torch.Tensor, active_rows: torch.Tensor,
                               head_frac: float = 0.85,
                               head_vz_ref: float = 0.80,
                               pelvis_vz_ref: float = 0.55,
                               rel_ang_ref: float = 4.00) -> torch.Tensor:
    """V2 un-squared, jitter-proof proactive anti-freeze cost in [0, 1].

    Uses ONLY major core/limb bodies (excluding hands/feet so minor extremity
    twitching cannot hide a frozen or passively tumbling pose) and linear
    (1 - activity)+ so partial freezing receives full sharp gradient when
    applied on its own un-saturated direct reward channel (-0.30 * raw).
    """
    low_head = head_pos_z < (head_frac * stand_head_z)
    active = active_rows & (ticks >= 1) & low_head
    up_h = head_vel_z.clamp_min(0.) / head_vz_ref
    up_p = pelvis_vel_z.clamp_min(0.) / pelvis_vz_ref
    rel_ang = torch.linalg.vector_norm(body_ang_vel[:, major_ids] - body_ang_vel[:, :1], dim=-1).mean(dim=-1)
    artic = rel_ang / rel_ang_ref
    activity = torch.maximum(torch.maximum(up_h, up_p), artic)
    raw = (1.0 - activity).clamp_min(0.)
    return torch.where(active, raw, torch.zeros_like(raw))
