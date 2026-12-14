"""Direct bounded excess-speed and idle-stomping penalties + hard velocity cap for 240 Hz locomotion.

Designed to be pure stateless tensor operations (100% CUDA-graph compatible with
lossless_runtime.TrainingRewardGraph and reference_done_graphs_runtime.MethodGraph).
Direct costs are strictly bounded below 0.85/tick so that with gamma=0.99 and
failure_penalty=100 there is zero early-suicide loophole.
"""
import torch


@torch.jit.script
def excess_speed_raw(vel: torch.Tensor, ang: torch.Tensor, ee_ids: torch.Tensor,
                     ee_caps: torch.Tensor, ang_caps: torch.Tensor,
                     pelvis_caps: torch.Tensor) -> torch.Tensor:
    """Dimensionless squared excess speed over per-motion authored caps.

    Combines:
      - pelvis-relative extremity origin linear speed (rf, lf, rh, lh, head)
      - whole-body (all 15 bodies) angular speed
      - pelvis origin linear speed
    Uses max + 0.5*mean so a single whipping limb is penalized at full strength.
    Returns 0.0 whenever every body is within its authored cap.
    """
    rel_ee = torch.linalg.vector_norm(vel[:, ee_ids] - vel[:, :1], dim=-1)
    ee_ex = (rel_ee - ee_caps).clamp_min(0.) / ee_caps.clamp_min(0.3)
    ee_sq = ee_ex.square()

    ang_spd = torch.linalg.vector_norm(ang, dim=-1)
    ang_ex = (ang_spd - ang_caps).clamp_min(0.) / ang_caps.clamp_min(1.0)
    ang_sq = ang_ex.square()

    pelv_spd = torch.linalg.vector_norm(vel[:, 0], dim=-1)
    pelv_ex = (pelv_spd - pelvis_caps).clamp_min(0.) / pelvis_caps.clamp_min(0.5)

    return (ee_sq.amax(dim=-1) + 0.5 * ee_sq.mean(dim=-1)
            + ang_sq.amax(dim=-1) + 0.5 * ang_sq.mean(dim=-1)
            + pelv_ex.square())


@torch.jit.script
def idle_stomp_raw(foot_bottoms: torch.Tensor, foot_vel: torch.Tensor,
                   gate: torch.Tensor) -> torch.Tensor:
    """V1 dimensionless squared idle foot-lifting, vertical stomping, and shuffling."""
    lift = (foot_bottoms - 0.008).clamp_min(0.) / 0.025
    vz = (foot_vel[..., 2].abs() - 0.08).clamp_min(0.) / 0.30
    vxy = (torch.linalg.vector_norm(foot_vel[..., :2], dim=-1) - 0.12).clamp_min(0.) / 0.50
    raw = lift.square().amax(dim=-1) + vz.square().amax(dim=-1) + 0.5 * vxy.square().amax(dim=-1)
    return raw * gate


@torch.jit.script
def idle_stomp_gate(ticks: torch.Tensor, idle_rows: torch.Tensor,
                    perturbed_rows: torch.Tensor, minus_rows: torch.Tensor,
                    pushed_rows: torch.Tensor, plus_rows: torch.Tensor,
                    last_kick: torch.Tensor, first_foot: torch.Tensor) -> torch.Tensor:
    """V1 smooth balance-recovery gate for idle stomping penalty."""
    t = ticks.float()
    gate = torch.ones_like(t)
    has_kick = last_kick >= 0
    since_kick = t - last_kick.float()
    minus_ramp = (0.2 + 0.8 * ((since_kick - 15.0) / 15.0).clamp(0.0, 1.0))
    minus_gate = torch.where(has_kick, minus_ramp, torch.ones_like(t))
    gate = torch.where(minus_rows, minus_gate, gate)
    pushed_settling = (t < 25.0) | ((t >= 80.0) & (t < 105.0))
    gate = torch.where(pushed_rows & pushed_settling, torch.full_like(t, 0.2), gate)
    plus_settling = (first_foot < 0) | (t < first_foot.float() + 20.0)
    gate = torch.where(plus_rows & plus_settling, torch.full_like(t, 0.2), gate)
    return torch.where(idle_rows & (ticks >= 1), gate, torch.zeros_like(t))


@torch.jit.script
def idle_stomp_settle_alpha(ticks: torch.Tensor, idle_rows: torch.Tensor,
                            minus_rows: torch.Tensor, pushed_rows: torch.Tensor,
                            plus_rows: torch.Tensor, last_kick: torch.Tensor,
                            first_foot: torch.Tensor) -> torch.Tensor:
    """V2 settlement factor in [0, 1]: 0 during brief kick/landing catch, 1 when settled.

    - Normal idle: 1.0 immediately from tick 1
    - Idle perturbed- (minus): 1.0 before first kick; 0.0 for 0..10 ticks after kick,
      linear ramp 0 -> 1 over ticks 10..20 after kick, then 1.0
    - Idle perturbed (pushed): 0.0 for ticks < 15 or ticks in [80, 90], ramp over
      [15, 25] and [90, 100], else 1.0
    - Idle perturbed+ (plus): 0.0 until first_foot >= 0 and ticks >= first_foot + 10,
      ramp 0 -> 1 over +10..+20, else 1.0
    """
    t = ticks.float()
    alpha = torch.ones_like(t)

    # Idle perturbed- (minus)
    has_kick = last_kick >= 0
    since_kick = t - last_kick.float()
    minus_alpha = ((since_kick - 10.0) / 10.0).clamp(0.0, 1.0)
    alpha = torch.where(minus_rows & has_kick, minus_alpha, alpha)

    # Idle perturbed (pushed at tick 80, perturbed spawn at tick 0)
    init_alpha = ((t - 15.0) / 10.0).clamp(0.0, 1.0)
    push_alpha = ((t - 90.0) / 10.0).clamp(0.0, 1.0)
    pushed_alpha = torch.where(t >= 80.0, push_alpha, init_alpha)
    alpha = torch.where(pushed_rows, pushed_alpha, alpha)

    # Idle perturbed+ (airborne drop)
    has_landed = first_foot >= 0
    since_land = t - first_foot.float()
    plus_alpha = torch.where(has_landed, ((since_land - 10.0) / 10.0).clamp(0.0, 1.0), torch.zeros_like(t))
    alpha = torch.where(plus_rows, plus_alpha, alpha)

    return torch.where(idle_rows & (ticks >= 1), alpha, torch.zeros_like(t))


@torch.jit.script
def idle_stomp_raw_v2(foot_bottoms: torch.Tensor, foot_vel: torch.Tensor,
                      foot_ang: torch.Tensor, settle_alpha: torch.Tensor,
                      active_idle: torch.Tensor) -> torch.Tensor:
    """V2 dual-mode anti-stomp & anti-mini-step penalty summed over BOTH feet.

    Never drops penalty weight during kicks (eliminating the V1 0.2 loophole).
    Instead, interpolates deadzones/scales between:
      - Recovery mode (alpha=0): allows ONE calm low balance step (lift<=2.5cm,
        |vz|<=0.25m/s, |vxy|<=0.65m/s, |omega|<=2.5rad/s), hammers stomps/slams!
      - Settled mode (alpha=1): zero tolerance for mini-stepping, toe-tapping,
        shuffling, or lifting (lift>4mm, |vz|>0.04m/s, |vxy|>0.06m/s, |omega|>0.4rad/s).
    Exact 0.0 on the authored idle clip.
    """
    a = settle_alpha.unsqueeze(-1)
    one_m_a = 1.0 - a

    lift_dz = 0.025 * one_m_a + 0.004 * a
    lift_div = 0.030 * one_m_a + 0.012 * a
    vz_dz = 0.25 * one_m_a + 0.04 * a
    vz_div = 0.35 * one_m_a + 0.10 * a
    vxy_dz = 0.65 * one_m_a + 0.06 * a
    vxy_div = 0.60 * one_m_a + 0.15 * a
    ang_dz = 2.50 * one_m_a + 0.40 * a
    ang_div = 3.00 * one_m_a + 1.00 * a

    lift = (foot_bottoms - lift_dz).clamp_min(0.) / lift_div
    vz = (foot_vel[..., 2].abs() - vz_dz).clamp_min(0.) / vz_div
    vxy = (torch.linalg.vector_norm(foot_vel[..., :2], dim=-1) - vxy_dz).clamp_min(0.) / vxy_div
    fang = (torch.linalg.vector_norm(foot_ang, dim=-1) - ang_dz).clamp_min(0.) / ang_div

    raw = (lift.square() + vz.square() + 0.8 * vxy.square() + 0.6 * fang.square()).sum(dim=-1)
    return torch.where(active_idle, raw, torch.zeros_like(raw))


@torch.jit.script
def idle_stomp_raw_v3(foot_bottoms: torch.Tensor, foot_vel: torch.Tensor,
                      foot_ang: torch.Tensor, settle_alpha: torch.Tensor,
                      active_idle: torch.Tensor) -> torch.Tensor:
    """V3 dual-mode anti-stomp & anti-mini-step penalty with downward-slam emphasis.

    Compared to V2:
      - Downward foot velocity (vz < 0, stomping/slamming down) is weighted 1.5x
        harder than upward lift velocity.
      - Recovery horizontal glide deadzone slightly widened (0.65 -> 0.80 m/s)
        while keeping lift tight (2.5 cm) so a calm low balance slide is cheap
        while lifting 15-20 cm and double-stomping is hammered cleanly.
    Exact 0.0 on the authored idle clip.
    """
    a = settle_alpha.unsqueeze(-1)
    one_m_a = 1.0 - a

    lift_dz = 0.025 * one_m_a + 0.004 * a
    lift_div = 0.030 * one_m_a + 0.012 * a
    vz_dz = 0.25 * one_m_a + 0.04 * a
    vz_div = 0.35 * one_m_a + 0.10 * a
    vxy_dz = 0.80 * one_m_a + 0.06 * a
    vxy_div = 0.65 * one_m_a + 0.15 * a
    ang_dz = 2.50 * one_m_a + 0.40 * a
    ang_div = 3.00 * one_m_a + 1.00 * a

    vz_raw = foot_vel[..., 2]
    vz_eff = torch.where(vz_raw < 0., -1.5 * vz_raw, vz_raw)

    lift = (foot_bottoms - lift_dz).clamp_min(0.) / lift_div
    vz = (vz_eff - vz_dz).clamp_min(0.) / vz_div
    vxy = (torch.linalg.vector_norm(foot_vel[..., :2], dim=-1) - vxy_dz).clamp_min(0.) / vxy_div
    fang = (torch.linalg.vector_norm(foot_ang, dim=-1) - ang_dz).clamp_min(0.) / ang_div

    raw = (lift.square() + vz.square() + 0.8 * vxy.square() + 0.6 * fang.square()).sum(dim=-1)
    return torch.where(active_idle, raw, torch.zeros_like(raw))


@torch.jit.script
def bounded_direct_pair_sqrt(raw_speed: torch.Tensor, raw_stomp: torch.Tensor,
                             cap: float, speed_half: float, stomp_half: float):
    """Zero-saturation C1-smooth sqrt-compressed bounded direct cost pair.

    Maps squared raw excess back to physical linear units via
      u(r) = sqrt(r + 0.01) - 0.1   (exact 0 at r=0, finite derivative 5.0 at r=0)
    with separately calibrated half-saturation scales (speed_half, stomp_half),
    preventing flat-ceiling saturation across 3 orders of magnitude (raw=0.05..600)
    while keeping c_speed + c_stomp strictly in [0, cap) (< 0.85/tick, zero suicide).
    """
    u_s = torch.sqrt(raw_speed.clamp_min(0.) + 0.01) - 0.1
    u_i = torch.sqrt(raw_stomp.clamp_min(0.) + 0.01) - 0.1
    ns = u_s / speed_half
    ni = u_i / stomp_half
    denom = 1.0 + ns + ni
    return cap * ns / denom, cap * ni / denom


@torch.jit.script
def loco_hard_velocity_failure(vel: torch.Tensor, ang: torch.Tensor,
                               ee_ids: torch.Tensor, hard_ee_caps: torch.Tensor,
                               hard_ang_caps: torch.Tensor, ticks: torch.Tensor,
                               pushed: torch.Tensor, plus: torch.Tensor,
                               last_kick: torch.Tensor, first_foot: torch.Tensor,
                               spawn_grace_ticks: int,
                               kick_exempt_ticks: int = 3) -> torch.Tensor:
    """Hard FAIL termination for extreme body angular or EE linear velocity whips.

    Exempts:
      - tick 0
      - external kick impulse window [last_kick, last_kick + kick_exempt_ticks - 1]
        (default 3 ticks = 0.10 s for joint-constraint rebound settling)
      - first `spawn_grace_ticks` ticks on perturbed (pushed) spawns
      - on perturbed+ (plus) airborne drop spawns: ticks <= spawn_grace_ticks OR
        still airborne / landing shock (first_foot < 0 or ticks <= first_foot + 3),
        capped at tick 18 so staying airborne cannot evade the velocity cap.
    """
    exempt = (ticks < 1)
    has_kick = last_kick >= 0
    exempt = exempt | (has_kick & (ticks >= last_kick) & (ticks < last_kick + kick_exempt_ticks))
    exempt = exempt | (pushed & (ticks <= spawn_grace_ticks))
    plus_landing = (ticks <= spawn_grace_ticks) | (((first_foot < 0) | (ticks <= first_foot + 3)) & (ticks <= 18))
    exempt = exempt | (plus & plus_landing)

    rel_ee = torch.linalg.vector_norm(vel[:, ee_ids] - vel[:, :1], dim=-1)
    ang_spd = torch.linalg.vector_norm(ang, dim=-1)
    viol = (rel_ee > hard_ee_caps).any(dim=-1) | (ang_spd > hard_ang_caps).any(dim=-1)
    return (~exempt) & viol


@torch.jit.script
def loco_hard_idle_stomp_failure(foot_bottoms: torch.Tensor, foot_vel: torch.Tensor,
                                 idle_rows: torch.Tensor, minus: torch.Tensor,
                                 pushed: torch.Tensor, plus: torch.Tensor,
                                 ticks: torch.Tensor, last_kick: torch.Tensor,
                                 first_foot: torch.Tensor,
                                 spawn_grace_ticks: int = 8,
                                 kick_exempt_ticks: int = 4,
                                 rec_lift_m: float = 0.09,
                                 rec_down_m_s: float = 1.20,
                                 set_lift_m: float = 0.035,
                                 set_down_m_s: float = 0.55,
                                 set_h_m_s: float = 0.55) -> torch.Tensor:
    """Hard FAIL termination (reason 15, -100) for violent idle stomping & settled mini-stepping.

    Enforces two clean physical regimes on all idle cohorts (normal, idle perturbed-,
    pushed_idle, plus_idle):
      - Exempt: tick 0; external kick impulse [last_kick, last_kick + kick_exempt_ticks - 1];
        pushed spawn ticks <= spawn_grace_ticks and push ticks [80, 80 + kick_exempt_ticks - 1];
        plus airborne drop & landing shock (first_foot < 0 or ticks <= first_foot + 10).
      - Recovery window (0.13s..1.0s post-kick/push/landing): allows ONE calm low balance
        step, FAILs if either foot lifts > rec_lift_m (9 cm) or slams down > rec_down_m_s (1.2 m/s).
      - Settled window (normal idle from tick 1; pre-kick; or >= 1.0s post-kick/push/landing):
        FAILs if either foot lifts > set_lift_m (3.5 cm), slams down > set_down_m_s (0.55 m/s),
        or moves horizontally > set_h_m_s (0.55 m/s).
    """
    exempt = (~idle_rows) | (ticks < 1)
    has_kick = last_kick >= 0
    minus_exempt = minus & has_kick & (ticks >= last_kick) & (ticks < last_kick + kick_exempt_ticks)
    pushed_exempt = pushed & ((ticks <= spawn_grace_ticks) | ((ticks >= 80) & (ticks < 80 + kick_exempt_ticks)))
    plus_exempt = plus & ((first_foot < 0) | (ticks <= first_foot + 10))
    exempt = exempt | minus_exempt | pushed_exempt | plus_exempt

    minus_rec = minus & has_kick & (ticks >= last_kick + kick_exempt_ticks) & (ticks < last_kick + 30)
    pushed_rec = pushed & (((ticks > spawn_grace_ticks) & (ticks < 30)) | ((ticks >= 80 + kick_exempt_ticks) & (ticks < 110)))
    plus_rec = plus & (first_foot >= 0) & (ticks > first_foot + 10) & (ticks <= first_foot + 35)
    in_rec = minus_rec | pushed_rec | plus_rec

    max_lift = foot_bottoms.amax(dim=-1)
    max_down = (-foot_vel[..., 2]).clamp_min(0.).amax(dim=-1)
    max_h = torch.linalg.vector_norm(foot_vel[..., :2], dim=-1).amax(dim=-1)

    rec_viol = (max_lift > rec_lift_m) | (max_down > rec_down_m_s)
    set_viol = (max_lift > set_lift_m) | (max_down > set_down_m_s) | (max_h > set_h_m_s)
    viol = torch.where(in_rec, rec_viol, set_viol)
    return (~exempt) & viol


@torch.jit.script
def bounded_direct_pair(raw_speed: torch.Tensor, raw_stomp: torch.Tensor,
                        cap: float, scale: float):
    """Decompose cap * (S + I) / (scale + S + I) into proportional (speed, stomp).

    Sum is strictly in [0, cap).
    """
    s = raw_speed.clamp_min(0.)
    i = raw_stomp.clamp_min(0.)
    denom = scale + s + i
    return cap * s / denom, cap * i / denom
