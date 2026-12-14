"""Readable local TensorBoard comparison; original event files remain untouched."""

# These local I/O/viewer services do not need numerical worker pools.
# Set before NumPy/SciPy/TensorBoard imports: otherwise each process reserves
# hundreds of MB for threads on Windows. This does not change GPU training.
import os
for _thread_variable in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
    os.environ[_thread_variable] = '1'

import argparse
import json
import math
import time
from pathlib import Path
from local_process import ServiceLock, is_current_run
from runtime_deadline import RuntimeDeadline
from tensorboard.backend.event_processing.event_accumulator import EventAccumulator
from tensorboard.summary.writer.event_file_writer import EventFileWriter
from tensorboard.compat.proto.event_pb2 import Event
from tensorboard.compat.proto.summary_pb2 import Summary
from perturbed_eval_metrics import outcome_scalars


def scalars(path):
    reader=EventAccumulator(str(path),size_guidance={'scalars':0},purge_orphaned_data=False)
    reader.Reload()
    return {tag:reader.Scalars(tag) for tag in reader.Tags()['scalars']}


class Dashboard:
    def __init__(self,manifest):
        self.manifest=manifest
        self.writers={}
        self.seen={}
        self.replay_seen=set()
        self.outcome_cache=Path(manifest["output"]).parent/"PerturbedOutcomeCache"
        self.outcome_cache.mkdir(exist_ok=True)
        for run in manifest['runs']:
            target=Path(manifest['output'])/run['name']
            target.mkdir(parents=True,exist_ok=True)
            self.seen[run['name']]={(tag,e.step) for tag,events in scalars(target).items() for e in events}
            self.writers[run['name']]=EventFileWriter(str(target))

    def update(self):
        count=0
        for run in self.manifest['runs']:
            mse=run['objective'] in ('neutral_pose_mse','continuous_neutral_pose_mse','best_neutral_pose_mse','world_pose_mse')
            mapping={'0_Main/Train_Return':('loss/train' if mse else 'reward/train',-1 if mse else 1),
                     '0_Main/Test_Return':('loss/test' if mse else 'reward/test',-1 if mse else 1),
                     '0_Main/Train_Episode_Length':('episode/train_seconds',1/30),
                     '0_Main/Test_Episode_Length':('episode/test_seconds',1/30),
                     'Misc/Actor_Loss':('optimizer/actor',1),
                     'Misc/Critic_Loss':('optimizer/critic',1),'health/numerical_failure':('health/numerical_failure',1),
                     'health/solver_roundoff_warnings':('health/solver_roundoff_warnings',1)}
            for tag in ('solver_convergence_warnings','solver_motor_residual_nm','solver_contact_limit_velocity_residual'):
                mapping['health/'+tag]=('health/'+tag,1)
            for tag in ('policy_kl','policy_kl_proposed','actor_steps_accepted','actor_steps_rejected','actor_full_rollback','actor_learning_rate'):
                mapping['Misc/'+'_'.join(x.capitalize() for x in tag.split('_'))]=('optimizer/'+tag,1)
            for key in ('overhead_fraction','host_seconds','gpu_seconds','reserved_capacity_seconds','sampled_return','sampled_seconds'):
                mapping['evaluation/'+key]=('evaluation/'+key,1)
            mapping['1_Info/Samples_Per_Second']=('throughput/wall_transitions_per_second',1)
            for key in ('crawl_posture_termination_per_1000_ticks','crawl_posture_new_failure_per_1000_ticks','crawl_head_floor_termination_per_1000_ticks','crawl_head_floor_new_failure_per_1000_ticks','crawl_wrist_budget_termination_per_1000_ticks','crawl_wrist_budget_new_failure_per_1000_ticks'):
                mapping['reward/'+key]=('reward/'+key,1)
            if run.get('training_outcomes'):
                mapping['normal_termination/Get-up failure percent']=('normal_termination/Get-up failure percent',1)
                mapping['normal_termination/Get-up_failure_percent']=('normal_termination/Get-up failure percent',1)
                for label in ('Locomotion','Get-up'):
                    tag='perturbed_termination/'+label+' failure percent'
                    mapping[tag]=(tag,1)
                    mapping[tag.replace(' ', '_')]=(tag,1)
                mapping['perturbed_outcome_counts/loco_vel_cap_failures']=('perturbed_outcome_counts/loco_vel_cap_failures',1)
                mapping['perturbed_outcome_counts/loco_idle_stomp_failures']=('perturbed_outcome_counts/loco_idle_stomp_failures',1)
                mapping['perturbed_outcome_counts/getup_freeze_failures']=('perturbed_outcome_counts/getup_freeze_failures',1)
            if run['objective']=='world_pose_mse':
                mapping.update({('loss/'+key):('loss/'+key,1) for key in ('position_mse','orientation_mse','body_pose_mse','head_height_band','pelvis_height_band','feet_lateral','termination_remaining','total')})
            if run['objective'] in ('absolute_walk_mse','uefn_omni_absolute_walk','uefn_crawl_idle_mse'):
                mapping.update({('loss/'+key):('loss/'+key,1) for key in ('position_mse','linear_velocity_mse','rotation_mse','angular_velocity_mse','flat_com_velocity','pelvis_velocity_extra','motion_prior','extremity_speed_excess','walking_airborne','walking_height_excess','feet_target_velocity','feet_idle_local_rotation','pelvis_horizontal_speed_excess','thigh_twist_excess','foot_above_pelvis_excess','pelvis_upward_speed_excess','freeze_stall_excess','excess_speed_direct','idle_stomp_direct','auto_phase','body_total','total')})
                mapping['motion_prior/raw_cost']=('motion_prior/raw_cost',1)
                for key in ('position','rotation','total'):
                    tag='reward_cost/perturbed_plus_pose_'+key
                    mapping[tag]=(tag,1)
                for key in ('raw','weighted','detected_fraction'):
                    mapping['policy/action_jiggle_'+key]=('policy/action_jiggle_'+key,1)
                mapping['loss/com2_velocity']=('loss/com2_velocity',1)
                mapping['loss/hand_forward']=('loss/hand_forward',1)
                mapping['loss/head_reversal']=('loss/head_reversal',1)
                mapping['loss/idle_wobble']=('loss/idle_wobble',1)
                for term in ('excessive_stepping', 'foot_linear_reversal', 'foot_angular_reversal', 'leg_reversal', 'idle_stop', 'idle_pose', 'idle_smooth', 'idle_steps', 'idle_slip', 'idle_posture'):
                    mapping['loss/'+term]=('loss/'+term,1)
                mapping['reward/com2_multiplier']=('reward/com2_multiplier',1)
                mapping['loss/getup_head_height']=('loss/getup_head_height',1)
                mapping['reward/getup_head_height']=('reward/getup_head_height',1)
                mapping['reward/total']=('reward/total',1)
                for key in ('crawl_forward','crawl_pose','crawl_forward_speed_m_s','crawl_target_speed_m_s',
                            'crawl_jiggle_penalty','crawl_linear_cancellation_m_s','crawl_angular_cancellation_rad_s',
                            'crawl_jiggle_termination_per_1000_ticks','crawl_jiggle_new_failure_per_1000_ticks'):
                    mapping['reward/'+key]=('reward/'+key,1)
                mapping.update({'Misc/Auto_Phase_Mse':('auto_phase/mse',1),'Misc/Auto_Phase_Weighted':('auto_phase/weighted_loss',1)})
            composite=run['objective']=='timed_best_pose_tail'
            if composite:
                mapping.pop('0_Main/Train_Return');mapping.pop('0_Main/Test_Return')
                mapping.update({('loss/'+key):('loss/'+key,1) for key in ('early_pose','tail_mse','joint_velocity','total')})
                if run.get('velocity_includes_pelvis'):
                    mapping['loss/joint_velocity']=('loss/velocity',1)
            name=run['name']
            cache_path=self.outcome_cache/(name+'.json')
            cached=json.loads(cache_path.read_text()) if cache_path.exists() else {}
            cache_changed=False
            amp=run['objective'] in ('amp_spinkick','amp_standing')
            if amp:
                # AMP's environment return is zero: its imitation reward is
                # computed by the discriminator after rollout collection.
                mapping.pop('0_Main/Train_Return')
                mapping.pop('0_Main/Test_Return')
                mapping.update({'Misc/Disc_Reward_Mean':('reward/imitation',1),
                                'Misc/Disc_Loss':('loss/discriminator',1),
                                'Misc/Disc_Agent_Acc':('discriminator/agent_accuracy',1),
                                'Misc/Disc_Demo_Acc':('discriminator/reference_accuracy',1)})
            for source in run['sources']:
                if not Path(source).exists():continue
                # Local replay history is already downloaded by the bridge.
                # Read each capture once; no added simulation or remote traffic.
                # Full-batch counters already supply these runs' outcome cards.
                for capture in ([] if run.get('training_outcomes') else
                                sorted((Path(source)/'debug').glob('rollout_step_*.json'))):
                    capture_key=(name,str(capture))
                    if capture_key in self.replay_seen:continue
                    payload=json.loads(capture.read_text())
                    rows=[r.get('evaluation',{}) for r in payload.get('rows',[])]
                    ref=payload.get('metadata',{}).get('evaluation',{})
                    sample=ref.get('samples')
                    wall=ref.get('generated_unix')
                    if sample is not None and wall is not None:
                        values=outcome_scalars(rows)
                        if values:
                            cached[str(sample)]=dict(wall_time=wall,values=values)
                            cache_changed=True
                    self.replay_seen.add(capture_key)
                data=scalars(source)
                episode_counts={e.step:e.value for e in data.get('1_Info/Train_Episodes',[])}
                for old,(tag,scale) in mapping.items():
                    for e in data.get(old,[]):
                        # The first 32-step batch cannot finish a 45-step episode.
                        # Upstream logs zero then; it is not a measured pose error.
                        if old in ('0_Main/Train_Return','0_Main/Train_Episode_Length') and episode_counts.get(e.step)==0:continue
                        key=(tag,e.step)
                        if key in self.seen[name]:continue
                        self.writers[name].add_event(Event(wall_time=e.wall_time,step=e.step,
                            summary=Summary(value=[Summary.Value(tag=tag,simple_value=e.value*scale)])))
                        self.seen[name].add(key);count+=1
                # Preserve the exact latest measured train return even if a
                # short/failed run ended before the next scalar-file write.
                status_path=Path(source)/'status.json'
                if status_path.exists() and not amp and not composite:
                    status=json.loads(status_path.read_text());metrics=status.get('metrics',{})
                    sample=status.get('samples');value=metrics.get('mean_return')
                    key=('loss/train' if mse else 'reward/train',sample)
                    if (sample is not None and value is not None and metrics.get('num_eps',0)>0
                            and math.isfinite(value) and key not in self.seen[name]):
                        self.writers[name].add_event(Event(wall_time=status['updated_unix'],step=sample,
                            summary=Summary(value=[Summary.Value(tag=key[0],simple_value=value*(-1 if mse else 1))])))
                        self.seen[name].add(key);count+=1
                # Derive interval throughput; upstream's cumulative-samples /
                # segment-time metric is incorrect after a resumed run.
                events=data.get('1_Info/Wall_Time',[])
                for previous,current in zip(events,events[1:]):
                    seconds=(current.value-previous.value)*3600
                    key=('performance/transitions_per_second',current.step)
                    if seconds<=0 or key in self.seen[name]:continue
                    self.writers[name].add_event(Event(wall_time=current.wall_time,step=current.step,
                        summary=Summary(value=[Summary.Value(tag=key[0],simple_value=(current.step-previous.step)/seconds)])))
                    self.seen[name].add(key);count+=1
                final=Path(source)/'finished.json'
                evaluation=Path(source)/'evaluation.json'
                if final.exists() and evaluation.exists() and not amp and not composite:
                    result=json.loads(evaluation.read_text());replay=result.get('replay',{})
                    samples=replay.get('samples')
                    key=('loss/test' if mse else 'reward/test',samples)
                    if samples is not None and key not in self.seen[name]:
                        self.writers[name].add_event(Event(wall_time=replay['generated_unix'],step=samples,
                            summary=Summary(value=[Summary.Value(tag=key[0],simple_value=result['mean_return']*(-1 if mse else 1))])))
                        self.seen[name].add(key);count+=1
            self.writers[name].flush()
            if cache_changed:
                temporary=cache_path.with_suffix('.tmp')
                temporary.write_text(json.dumps(cached))
                temporary.replace(cache_path)
            # Private count cache keeps diagnostic cards out of TensorBoard.
            # Each experiment owns only its own captures, never prior runs.
            history = {}
            prefix='perturbed_eval_sample/'
            for source in ([] if run.get('training_outcomes') else [name]):
                path=self.outcome_cache/(Path(source).name+'.json')
                source_cache=json.loads(path.read_text()) if path.exists() else {}
                for step, record in source_cache.items():
                    values=record['values'];wall=record['wall_time'];step=int(step)
                    if prefix+'locomotion_no_failure_percent' in values:
                        history[('perturbed_termination/Locomotion failure percent',step)]=(wall,100-values[prefix+'locomotion_no_failure_percent'])
                    if prefix+'getup_failure_percent' in values:
                        history[('perturbed_termination/Get-up failure percent',step)]=(wall,values[prefix+'getup_failure_percent'])
                    elif prefix+'getup_head_reset_percent' in values and prefix+'getup_timeout_percent' in values:
                        history[('perturbed_termination/Get-up failure percent',step)]=(wall,max(0.,100-values[prefix+'getup_head_reset_percent']-values[prefix+'getup_timeout_percent']))
            for (tag, step), (wall, value) in sorted(history.items(), key=lambda item: item[0][1]):
                if (tag, step) in self.seen[name]:
                    continue
                self.writers[name].add_event(Event(wall_time=wall,step=step,
                    summary=Summary(value=[Summary.Value(tag=tag,simple_value=value)])))
                self.seen[name].add((tag,step));count+=1
            self.writers[name].flush()
        return count

    def close(self):
        for writer in self.writers.values():writer.close()


def run_dashboard(args, manifest):
    dashboard=Dashboard(manifest)
    live=dashboard.manifest.get('runtime_control')
    deadline=RuntimeDeadline(live['path'],live['pod_id'],args.until-180,reserve=-180) if live else None
    try:
        while True:
            if live and manifest.get('owner_run'):
                if not is_current_run(Path(live['path']).parent,manifest['owner_run']):
                    print('Dashboard superseded by another run',flush=True)
                    break
            count=dashboard.update()
            if count:print(f'Published {count} comparison points',flush=True)
            sources=[Path(s) for run in manifest['runs'] for s in run['sources']]
            if sources and all((p/'finished.json').exists() or (p/'failure.json').exists() for p in sources):
                print('All source runs finished; dashboard publisher exiting',flush=True)
                break
            until=deadline.read() if deadline else args.until
            if time.time()>=until:break
            time.sleep(min(15,max(0,until-time.time())))
    finally:dashboard.close()


def main():
    parser=argparse.ArgumentParser();parser.add_argument('manifest',type=Path)
    parser.add_argument('--until',type=float,default=0);args=parser.parse_args()
    manifest=json.loads(args.manifest.read_text())
    live=manifest.get('runtime_control')
    scope=Path(live['path']).parent if live else args.manifest.resolve().parent/args.manifest.stem
    with ServiceLock(scope/'dashboard.lock'):
        run_dashboard(args,manifest)


if __name__=='__main__':main()
