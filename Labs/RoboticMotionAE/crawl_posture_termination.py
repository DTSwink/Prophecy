"""World-vertical pelvis/head separation, calibrated from rollout31602 frame50."""
import torch

SPEC = dict(version=1, threshold_m=0.22541552782058716, warmup_ticks=15,
            scope='moving_crawl_both_legs_disabled',
            measurement='pelvis_origin_world_z_minus_head_origin_world_z',
            calibration_iteration=31602, calibration_frame=50)

@torch.jit.script
def detected(delta: torch.Tensor, ticks: torch.Tensor, active: torch.Tensor,
             threshold: float, warmup: int):
    return active & (ticks >= warmup) & (delta >= threshold)

def recorded(pose, pelvis_id, head_id, enabled, spec):
    import numpy as np
    delta = pose[:,pelvis_id,2]-pose[:,head_id,2]
    flags = (np.arange(len(pose)) >= spec['warmup_ticks']) & (delta >= spec['threshold_m'])
    if not enabled:flags[:]=False
    return delta, flags
