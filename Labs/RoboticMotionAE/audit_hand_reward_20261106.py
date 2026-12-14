"""Read-only, stdlib-only audit of screenshot checkpoint35440 row4 frame64."""
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RUN = 'mimickit_20261105_210756_uefn_slowloco_crawl_worldhands_rollstop_2048'
PATH = Path('C:/Users/singerie/Documents/Cursor/stepper/training/runs') / RUN / 'debug/rollout_step_00035440.json'
data = json.loads(PATH.read_text())
keys = ('position_mse', 'linear_velocity_mse', 'rotation_mse', 'angular_velocity_mse')
rows = []
max_angle_error = max_loss_error = max_reward_error = 0.
for r, row in enumerate(data['rows']):
    e = row['evaluation']; f = e['frame_losses']; spec = e['hand_forward_loss']
    direction = spec['target_direction_xy']
    length = math.hypot(*direction)
    # Viewer coordinates are simulation (x,z,-y); basis rows are local axes.
    heading = [direction[0]/length, 0., -direction[1]/length]
    hand_ids = [data['joint_names'].index(side+'_hand') for side in ('right', 'left')]
    gains = []; errors = []; backward = 0; count = 0
    for t in range(1, len(e['frame_rewards'])):
        angles = []
        for body, sign in zip(hand_ids, (-1., 1.)):
            axis = data['basis'][r][t][body][0]
            norm = math.sqrt(sum(v*v for v in axis))
            dot = sign*sum(a*b for a,b in zip(axis,heading))/norm
            angles.append(math.acos(max(-1., min(1.,dot))))
        max_angle_error = max(max_angle_error, *(abs(math.degrees(a)-b) for a,b in zip(angles,e['frame_hand_forward_degrees'][t])))
        hand = spec['weight']*sum(max(0., a-math.pi/3)**2 for a in angles)/2
        max_loss_error = max(max_loss_error,abs(hand-f['hand_forward'][t]))
        body = sum(f[k][t] for k in keys)
        tracking = .1/(1+body+f['hand_forward'][t])
        failure = t == len(e['frame_rewards'])-1 and e['terminal_flag'] == 1
        expected = tracking + e['frame_crawl_forward_reward'][t] - (500 if failure else 0)
        max_reward_error = max(max_reward_error,abs(expected-e['frame_rewards'][t]))
        gains.append(.1/(1+body)-tracking)
        backward += sum(a>math.pi/2 for a in angles);count += 2
    rows.append(dict(row=r,ticks=len(gains),backward_hand_fraction=backward/count,
                     mean_reward_gain_if_hand_cost_removed=sum(gains)/len(gains)))
e = data['rows'][4]['evaluation']; f = e['frame_losses']; t = 64
assert all(abs(a-b)<.001 for a,b in zip(data['controller_root_pos'][4][t],[.696,.219,.056]))
body = sum(f[k][t] for k in keys);hand=f['hand_forward'][t]
tracking=.1/(1+body+hand);perfect=.1/(1+body);forward=e['frame_crawl_forward_reward'][t]
assert max_angle_error<.03 and max_loss_error<.005 and max_reward_error<.0001
result=dict(run=RUN,checkpoint=35440,row=4,frame=64,
    angles_degrees=e['frame_hand_forward_degrees'][t],body_mse=body,hand_loss=hand,
    actual_tracking_reward=tracking,forward_reward=forward,recorded_total_reward=e['frame_rewards'][t],
    counterfactual_same_state_no_hand_error_tracking_reward=perfect,
    reward_gain_from_removing_hand_error=perfect-tracking,
    gain_fraction_of_forward_reward=(perfect-tracking)/forward,
    equivalent_forward_speed_gain_m_s=(perfect-tracking)*math.hypot(*e['crawl_forward_reward']['target_velocity_xy_m_s'])/5,
    wrist_twist_range_degrees=[math.degrees(v) for v in e['frame_wrist_twist_range_radians'][t]],
    wrist_twist_budget_degrees=[math.degrees(v) for v in e['crawl_wrist_rotation_budget']['episode_twist_budget_radians']],
    wrist_failed=e['frame_wrist_budget_terminated'][t],
    stale_screenshot_tracking_reward=perfect,
    verification=dict(max_angle_error_degrees=max_angle_error,max_hand_loss_error=max_loss_error,
                      max_total_reward_error=max_reward_error),rows=rows,
    training_changed=False)
out=ROOT/'Saved/MimicKitSlowLoco/hand-reward-audit-20261106';out.mkdir(exist_ok=True)
(out/'audit.json').write_text(json.dumps(result,indent=2))
print(json.dumps(result,indent=2))
