"""Restore previous tasks without spreading isolated-crawl settings to them."""
import torch

LEGACY_WEIGHTS=dict(position_mse=814.227101985491,linear_velocity_mse=3.2992958902731857,
                    rotation_mse=95.71449429816654,angular_velocity_mse=.27135354813104584)

def validate_spec(s):
    s=dict(s)
    multiplier=s.pop('velocity_mse_multiplier',1.)
    assert multiplier in (1.,10.)
    assert s==dict(version=1,legacy_mse_weights=LEGACY_WEIGHTS,legacy_episode_seconds=10.,
        learned_crawl_episode_seconds=20.,legacy_crawl_recenter_ticks=130,legacy_other_recenter_ticks=70,
        disabled_leg_friction=.5,disabled_arm_friction=1.,no_crawl_arm_disabling=True,
        preserve_learned_moving_crawl_both_legs=True)

def configure(e):
    validate_spec(e._restored_spec)
    learned=(e._fixed_motion_ids==0)&(e._cohort==2)
    e._learned_crawl_rows=learned
    e._bank_start_rows=e._injured & ~learned
    e._row_episode_seconds=torch.where(learned,20.,10.)
    old=torch.tensor([LEGACY_WEIGHTS[k] for k in e.loss_term_names],device=e._device)
    e._row_mse_scale=torch.where(learned[:,None],torch.ones_like(old),old/e._loss_weights)
    multiplier=float(e._restored_spec.get('velocity_mse_multiplier',1.))
    scale=torch.tensor([multiplier if k in ('linear_velocity_mse','angular_velocity_mse') else 1.
                        for k in e.loss_term_names],device=e._device)
    e._row_mse_scale*=scale
    e._row_loss_weights=e._row_mse_scale*e._loss_weights
    # The existing experiment's world box applies only to the learned task.
    e._target_radii_sq[~learned]=e._legacy_target_radii_sq[~learned]
    w=e._pelvis_window;w.box_rows=learned
    w.radius[~learned]=torch.where(e._injured[~learned],.8,.4)
    w.windows[~learned]=torch.where(e._fixed_motion_ids[~learned]<2,130,70)
    e._base_target_radii_sq=e._target_radii_sq.clone()
    names=e._kin_char_model.get_body_names()
    e._friction_leg_mask=torch.tensor([n in ('right_thigh','right_shin','right_foot','left_thigh','left_shin','left_foot') for n in names],device=e._device)
    # Restore the old crawl-idle two-leg playback; learned moving crawl stays40%.
    for code in range(16):
        if code&12==12:e._rates_by_motion_code[1,code]=.5

def row_metadata(e,w):
    learned=bool(e._learned_crawl_rows[w])
    return dict(row_loss_weights=dict(zip(e.loss_term_names,e._row_loss_weights[w].cpu().tolist())),
        episode_length_seconds=float(e._row_episode_seconds[w]),
        pelvis_box=e._pelvis_box_spec if learned else None,
        restored_curriculum=True,learned_legless_crawl=learned,
        disabled_limb_friction=dict(multiplier=.5,scope='disabled legs only',disabled_arm_multiplier=1.,enabled_multiplier=1.,all_segments=True,pair_rule='minimum, applied once'))
