"""Read existing replay JSONs only. No Torch, simulator, or cloud mutation."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
import json
from pathlib import Path
import numpy as np

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'Saved/MimicKitSlowLoco/limp-deep-audit-20261109'
REPLAYS=Path('C:/Users/singerie/Documents/Cursor/stepper/training/runs/mimickit_20261109_004052_uefn_slowloco_retention_sampling_2048/debug')
W=np.array([[1,0,0],[0,0,1],[0,-1,0.]])

def minimum(p,r,shape):
    center=p+np.einsum('tij,j->ti',r,shape['position'])
    axes=np.einsum('tij,kj->tki',r,np.array(shape['axes']))
    if shape['kind']=='box':extent=(np.abs(axes[:,:,2])*np.array(shape['dimensions'])[None]/2).sum(-1)
    elif shape['kind']=='capsule':extent=np.abs(axes[:,2,2])*shape['length']/2+shape['radius']
    else:extent=shape['radius']
    return center[:,2]-extent

def first(mask):
    inds=np.flatnonzero(mask)
    return int(inds[0]) if len(inds) else None

def main():
    results=[];traces={}
    for path in sorted(REPLAYS.glob('rollout_step_*.json')):
        j=json.loads(path.read_text()); names=j['joint_names'];mass=j['metadata']['body_mass_properties']
        masses=np.array([m['mass'] for m in mass]);offsets=np.array([m['com_local'] for m in mass])
        for i,row in enumerate(j['rows']):
            e=row['evaluation'];motion=e['motion_name']
            if not motion.startswith('limp'):continue
            p=np.asarray(j['positions'][i])@W;r=(np.asarray(j['basis'][i])@W).swapaxes(-1,-2)
            tp=np.asarray(j['mse_target_positions'][i])@W;tr=(np.asarray(j['mse_target_basis'][i])@W).swapaxes(-1,-2)
            T=len(p);foot=names.index('right_foot' if motion.startswith('limpL') else 'left_foot')
            centers=p+np.einsum('tbij,bj->tbi',r,offsets)
            com=(centers*masses[None,:,None]).sum(1)/masses.sum()
            lowest=np.full((T,len(names)),np.inf)
            for s in j['metadata']['physical_colliders']:
                b=names.index(s['bone']);lowest[:,b]=np.minimum(lowest[:,b],minimum(p[:,b],r[:,b],s))
            errors={};limits={}
            for point in e['target_deviation']['points']:
                b=names.index(point['body']);off=np.array(point['offset'])
                a=p[:,b]+r[:,b]@off
                target=np.array(e['frame_world_pelvis_target']) if point['body']=='pelvis' else tp[:,b]+tr[:,b]@off
                errors[point['body']]=np.linalg.norm(a-target,axis=1);limits[point['body']]=point['radius_m']
            h=e['head_height_strength'];head=p[:,2]+r[:,2]@np.array(h['head_offset_m'])
            strength=np.clip((head[:,2]-h['vanilla_height_m'])/(h['full_strength_height_m']-h['vanilla_height_m']),0,1)
            refhead=tp[:,2]+tr[:,2]@np.array(h['head_offset_m'])
            losses={k:np.asarray(v) for k,v in e['frame_losses'].items()}
            reward=np.array(e['frame_rewards']);base=1/(1+losses['total'])
            dead=[names.index(b) for b in e['excluded_mse_bodies']]
            q=dict(step=e['iteration'],motion=motion,cohort=e['cohort_index'],code=e['disabled_limb_code'],row=i,
                ticks=T-1,terminal=e['terminal_flag'],source=path.name,init=e['initialization_type'],
                init_lowest_dead_m=float(lowest[0,dead].min()) if dead else None,init_support_clearance_m=float(lowest[0,foot]),
                init_com_support_distance_m=float(np.linalg.norm(com[0,:2]-centers[0,foot,:2])),
                terminal_causes=[k for k,v in errors.items() if v[-1]>limits[k]+1e-5],
                terminal_errors_m={k:float(v[-1]) for k,v in errors.items()},limits_m=limits,
                head_initial_m=float(head[0,2]),head_final_m=float(head[-1,2]),pelvis_final_m=float(p[-1,0,2]),
                head_drop20cm_tick=first(head[:,2]<head[0,2]-.2),strength_below90_tick=first(strength<.9),
                strength_below50_tick=first(strength<.5),
                base_reward_sum=float(base[1:].sum()),terminal_reward=float(reward[-1]),
                first30_mean_loss={k:float(v[1:min(T,31)].mean()) for k,v in losses.items()},
                mean_loss={k:float(v[1:].mean()) for k,v in losses.items()},
                phase=float(e['frame_phase'][0][0]))
            results.append(q)
            if e['iteration']>51500:
                key=f"{e['iteration']}_{i}";traces[key]=dict(head=head[:,2].tolist(),strength=strength.tolist(),pelvis=p[:,0].tolist(),
                    com=com.tolist(),support=centers[:,foot].tolist(),support_clearance=lowest[:,foot].tolist(),
                    errors={k:v.tolist() for k,v in errors.items()},losses={k:v.tolist() for k,v in losses.items()})
        del j
    groups={}
    for q in results:groups.setdefault(f"{q['motion']}/{q['cohort']}",[]).append(q)
    summary={}
    for k,rows in groups.items():
        summary[k]=dict(n=len(rows),mean_seconds=np.mean([r['ticks']/30 for r in rows]),failures=sum(r['terminal']==1 for r in rows),
            head_failures=sum('head' in r['terminal_causes'] for r in rows),pelvis_failures=sum('pelvis' in r['terminal_causes'] for r in rows),
            starts_penetrating_dead_over1cm=sum(r['init_lowest_dead_m'] is not None and r['init_lowest_dead_m']<-.01 for r in rows),
            min_initial_dead_m=min(r['init_lowest_dead_m'] for r in rows if r['init_lowest_dead_m'] is not None),
            mean_reward_sum=np.mean([r['base_reward_sum'] for r in rows]),
            first30_mean_loss={term:np.mean([r['first30_mean_loss'][term] for r in rows]) for term in rows[0]['first30_mean_loss']})
    OUT.mkdir(exist_ok=True);(OUT/'replay-diagnostics.json').write_text(json.dumps(dict(rows=results,summary=summary),indent=2))
    (OUT/'replay-traces.json').write_text(json.dumps(traces))
    print(json.dumps(summary,indent=2))

if __name__=='__main__':main()
