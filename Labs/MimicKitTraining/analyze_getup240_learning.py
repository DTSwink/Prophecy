"""Read-only event/replay comparison for the November11 learning audit."""
from pathlib import Path
import json,collections
import numpy as np
from tensorboard.backend.event_processing.event_accumulator import EventAccumulator
ROOT=Path(__file__).resolve().parents[2];OUT=ROOT/'Saved/MimicKitShared240/getup/learning-audit';OUT.mkdir(exist_ok=True)
RUNS=Path('C:/Users/singerie/Documents/Cursor/stepper/training/runs')
summary={}
for p in sorted(RUNS.glob('mimickit_202611*getup*')):
 e=EventAccumulator(str(p),size_guidance={'scalars':0});e.Reload();tags=e.Tags()['scalars']
 tag='perturbed_termination/Get-up_failure_percent'
 if tag not in tags:continue
 data={t:e.Scalars(t) for t in tags};v=data[tag];origin=v[0].step;start=v[0].wall_time
 def window(lo,hi):
  result={}
  for g in ['getup','normal_getup']:
   num=data['perturbed_outcome_counts/'+g+'_failures'];den=data['perturbed_outcome_counts/'+g+'_episodes']
   ns=sum(x.value for x in num if lo<=(x.step-origin)/1e6<hi);ds=sum(x.value for x in den if lo<=(x.step-origin)/1e6<hi)
   result[g]=100*ns/ds if ds else None
  for t in ['Misc/Actor_Learning_Rate','Misc/Policy_Kl','Misc/Actor_Steps_Rejected','Misc/Actor_Full_Rollback','0_Main/Train_Episode_Length','loss/total']:
   vals=[x.value for x in data[t] if lo<=(x.step-origin)/1e6<hi];result[t]=float(np.mean(vals)) if vals else None
  return result
 summary[p.name]=dict(points=len(v),new_samples=v[-1].step-origin,hours=(v[-1].wall_time-start)/3600,
    measured_transitions_per_second=(v[-1].step-origin)/max(1,v[-1].wall_time-start),
    first_3M=window(0,3),at_45_51M=window(45,51),last_3M=window((v[-1].step-origin)/1e6-3,1e9))
rows=[];p=RUNS/'mimickit_20261111_022252_getup240_current_objectives_1024'
for f in sorted((p/'debug').glob('rollout_step_*.json')):
 v=json.loads(f.read_text());names=v['joint_names'];ix={n:i for i,n in enumerate(names)}
 for i,r in enumerate(v['rows']):
  e=r['evaluation'];pos=np.array(v['positions'][i]);basis=np.array(v['basis'][i]);root=basis[:,ix['pelvis']]
  def local(x):return np.einsum('tij,tj->ti',root,x)
  right=local(pos[:,ix['right_shin']]-pos[:,ix['right_thigh']]);left=local(pos[:,ix['left_shin']]-pos[:,ix['left_thigh']])
  angle=np.degrees(np.arctan2(-right[:,1],np.linalg.norm(right[:,[0,2]],axis=1))+np.arctan2(left[:,1],np.linalg.norm(left[:,[0,2]],axis=1)))
  foot=abs(local(pos[:,ix['left_foot']]-pos[:,ix['right_foot']])[:,1]);lim=e['getup_lateral_termination'];ticks=np.arange(len(pos))
  lateral=((ticks>=15)&((angle>lim['thigh_spread_degrees'])|(foot>lim['feet_separation_m'])))|((ticks>0)&(((angle>lim['thigh_spread_degrees'])&(angle>lim['initial_thigh_spread_degrees']))|((foot>lim['feet_separation_m'])&(foot>lim['initial_feet_separation_m']))))
  speed=np.array(e['frame_ee_root_relative_speed_m_s']);caps=e['getup_ee_speed_termination']['limits_m_s'];ee=(speed>np.array([caps['hands']]*2+[caps['feet']]*2)).any(-1)
  head=np.array(e['frame_head_torso_angular_speed_rad_s'])>e['getup_head_speed_termination']['cap_rad_s']
  flag=e['terminal_flag'];causes=[n for n,a in [('lateral',lateral),('ee',ee),('head',head)] if a[-1]] if flag==1 else []
  group='normal' if '| normal' in r['clip_name'] else ('perturbed+' if '| perturbed+' in r['clip_name'] else 'perturbed')
  rows.append(dict(step=v['step'],row=i,group=group,ticks=len(pos)-1,flag=flag,causes=causes,foot_sep=foot[-1],thigh_spread=angle[-1]))
hist={}
for g in ['normal','perturbed','perturbed+']:
 a=[r for r in rows if r['group']==g];fail=[r for r in a if r['flag']==1]
 hist[g]=dict(rows=len(a),failures=len(fail),mean_ticks=float(np.mean([r['ticks'] for r in a])),fail_at_ticks_1_to_3=sum(r['ticks']<=3 for r in fail),causes=dict(collections.Counter('+'.join(r['causes']) or 'other' for r in fail)))
(OUT/'events.json').write_text(json.dumps(summary,indent=2));(OUT/'replays.json').write_text(json.dumps(dict(summary=hist,rows=rows),indent=2))
for n in ['mimickit_20261109_062458_getup60_initial_spread_1024','mimickit_20261110_015714_getup60_standing_pose_x5_1024','mimickit_20261111_022252_getup240_current_objectives_1024']:print(n,json.dumps(summary[n]))
print('REPLAYS',json.dumps(hist))
