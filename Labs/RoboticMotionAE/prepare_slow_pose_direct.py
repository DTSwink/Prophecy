"""Install scoped direct-pose reward and truthful replay support."""
from pathlib import Path
import json,shutil,yaml
ROOT=Path(__file__).resolve().parents[2];P=ROOT/'Saved/MimicKitSlowLoco/package';D=P.parent/'pose-direct-20261111'
def edit(path,old,new):
 s=path.read_text();assert old in s,path
 backup=D/'before'/path.name;backup.parent.mkdir(exist_ok=True);shutil.copy2(path,backup)
 path.write_text(s.replace(old,new))
def main():
 for name in ['rotation_slow_loco.py','slow_pose_direct.py']:
  dest=P/'pipeline'/name
  if dest.exists():
   (D/'before').mkdir(exist_ok=True);shutil.copy2(dest,D/'before'/name)
  shutil.copy2(ROOT/'Labs/RoboticMotionAE'/name,dest)
 p=P/'prepared/env_config.yaml';shutil.copy2(p,D/'before/env_config.yaml');cfg=yaml.safe_load(p.read_text())
 cfg['slow_loco_rotation_curriculum']['pose_direct']=json.loads((D/'spec.json').read_text());p.write_text(yaml.safe_dump(cfg,sort_keys=False))
 edit(P/'pipeline/observe.py',"        if _arrays_only:return metadata,dict(pose=pose,data=data,**arrays)",'''        if metadata.get('pose_direct_cost'):
            from slow_pose_direct import recorded_costs,NAMES
            spec=metadata['pose_direct_cost']
            direct=recorded_costs(pose.astype(np.float64),arrays['reference_pose'].astype(np.float64),
                metadata['names'],metadata['excluded_mse_bodies'],spec['enabled'],spec)
            direct[0]=0.
            arrays['loss_terms']=np.column_stack((arrays['loss_terms'],direct))
            metadata['direct_reward_cost_terms']=list(NAMES)
            for j,name in enumerate(NAMES):
                metadata['loss_term_names'].append(name)
                metadata['loss_weights'][name]=1.
                metadata['rollout_losses'][name]=float(direct[:,j].sum())
            metadata['rollout_losses']['total']+=float(direct.sum())
            metadata['pose_direct_reward_definition']='reciprocal original tracking reward minus displayed direct pose costs minus existing failure penalty'
        if _arrays_only:return metadata,dict(pose=pose,data=data,**arrays)''')
 edit(P/'pipeline/train.py',"                if hasattr(env, 'take_prior_diagnostics'):",'''                if getattr(env, '_pose_direct_spec', None):
                    for key,value in env.take_pose_direct_statistics().items():
                        agent._logger._writer.add_scalar('reward_cost/perturbed_plus_pose_'+key,value,agent._sample_count+a.worlds*agent._steps_per_iter)
                if hasattr(env, 'take_prior_diagnostics'):''')
 p=P/'pipeline/train.py';s=p.read_text();s=s.replace("'disabled_limb_rules.py','rotation_slow_loco.py')","'disabled_limb_rules.py','rotation_slow_loco.py','slow_pose_direct.py')");p.write_text(s)
 replay=ROOT/'Labs/MimicKitTraining/replay.py'
 edit(replay,"                            and not (remaining_penalty and key=='termination_remaining')]", "                            and key not in meta.get('direct_reward_cost_terms',[])\n                            and not (remaining_penalty and key=='termination_remaining')]")
 s=replay.read_text();needle="            if meta['reward_from_loss']=='idle_recovery_bounded':"
 s=s.replace(needle,"            direct_columns=[names.index(key) for key in meta.get('direct_reward_cost_terms',[])]\n            if direct_columns:expected-=frame_terms[1:,direct_columns].sum(axis=1)\n"+needle);replay.write_text(s)
 print('Direct pose reward and replay display prepared')
if __name__=='__main__':main()
