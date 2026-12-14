"""Head-versus-torso angular speed; both angular velocities use world axes."""
import torch


def head_relative_speed(head_omega, torso_omega):
    # Subtract vectors BEFORE taking magnitude, never subtract scalar speeds.
    return torch.linalg.vector_norm(head_omega-torso_omega, dim=-1)


def head_speed_failure(speed, cap, recovery_rows, ticks):
    return recovery_rows & (ticks >= 1) & (speed > cap)
