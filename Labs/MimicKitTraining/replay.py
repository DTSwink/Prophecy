"""Convert recorded Newton body transforms to the existing local Stepper viewer."""

import json

from datetime import datetime, timezone

from pathlib import Path

import numpy as np

from scipy.spatial.transform import Rotation



WORLD_TO_VIEW=np.array([[1,0,0],[0,0,1],[0,-1,0]])





def neutral_replay_message(meta,episode_mse):

    losses=meta.get('losses',{})

    def value(number,precision=6):

        return 'not recorded' if number is None else f'{number:.{precision}f}'

    if meta.get('task')=='timed_best_pose_tail':
        v=meta.get('rollout_losses',{})
        detail=' | '.join(f'{"velocity" if k=="joint_velocity" and meta.get("velocity_includes_pelvis") else k}: {v.get(k,float("nan")):.4e}' for k in ('early_pose','tail_mse','joint_velocity','total'))
        velocity_label='joint + pelvis linear/angular velocity' if meta.get('velocity_includes_pelvis') else 'joint velocity'
        return f'Rollout loss: {detail}. Early pose is negative improvement times timing bonus (4 to 1). Weighted tail: pose MSE x{meta.get("loss_weights",{}).get("tail_mse",1):g} + squared {velocity_label} x{meta.get("loss_weights",{}).get("joint_velocity",1):g}. Noise sigma: {meta.get("training_action_noise_std",0):.0e}. Actual training; test disabled. 45+5 frames (1.667s); ending is not recovery.'
    noise=meta.get('training_action_noise_std')

    applied=meta.get('rollout_action_noise_std')

    noise_text=value(noise,3)

    if meta.get('training_action_noise_distribution')=='uniform_fixed_per_agent':

        low,high=meta['training_action_noise_range']

        noise_text=f'U({low:.0e}, {high:.0e}), fixed per agent'

    # Historical captures have no noise metadata: never silently label them

    # with the current run's configured noise.

    label='Best episode MSE' if meta.get('task')=='best_neutral_pose_mse' else 'MSE'

    return (f"{label} (m², lower is better) — train: {value(losses.get('train_mse_m2'))} | "

            f"test: {'disabled' if meta.get('evaluation_disabled') else value(losses.get('test_mse_m2'))} | this rollout: {value(episode_mse)}. "

            f"Action noise σ — training: {noise_text} | this rollout: {value(applied,3)} "

            f"({meta.get('mode','deterministic evaluation')}). Horizon: 1.5s; ending does not mean recovery.")



def geometry(xml):

    import mujoco

    model=mujoco.MjModel.from_xml_path(str(xml))

    ids=list(range(1,model.nbody))

    names=[model.body(i).name for i in ids]

    mapping={b:i for i,b in enumerate(ids)}

    bones=[[mapping[int(model.body_parentid[i])],mapping[i]] for i in ids if int(model.body_parentid[i]) in mapping]

    shapes=[]

    for i in range(model.ngeom):

        body=int(model.geom_bodyid[i])

        if body not in mapping:continue

        shape=dict(bone=names[mapping[body]],position=model.geom_pos[i].tolist(),

                   axes=Rotation.from_quat(model.geom_quat[i][[1,2,3,0]]).as_matrix().T.tolist())

        kind=int(model.geom_type[i])

        if kind==int(mujoco.mjtGeom.mjGEOM_SPHERE):

            shape.update(kind='sphere',radius=float(model.geom_size[i,0]))

        elif kind==int(mujoco.mjtGeom.mjGEOM_CAPSULE):

            shape.update(kind='capsule',radius=float(model.geom_size[i,0]),length=float(2*model.geom_size[i,1]))

        elif kind==int(mujoco.mjtGeom.mjGEOM_BOX):

            shape.update(kind='box',dimensions=(2*model.geom_size[i]).tolist())

        else:raise ValueError(f'Unsupported geometry {kind}')

        shapes.append(shape)

    return dict(names=names,bones=bones,shapes=shapes,
                body_mass_properties=[dict(mass=float(model.body_mass[i]),
                                           com_local=model.body_ipos[i].tolist()) for i in ids])



def convert(recording, geom, run):

    with np.load(recording,allow_pickle=False) as z:

        meta=json.loads(str(z['metadata']));pose=z['pose'];data=z['data']
        frame_terms=z['loss_terms'] if 'loss_terms' in z else None
        world_velocities=z['world_velocities'] if 'world_velocities' in z else None

    result=convert_arrays(meta,pose,data,frame_terms,geom,run,world_velocities)
    reference = None
    with np.load(recording,allow_pickle=False) as z:
        if 'reference_pose' in z:
            reference = z['reference_pose']
            provenance = dict(source='exact recorded loss target' if meta.get('task') in ('absolute_walk_mse','uefn_omni_absolute_walk') else 'recorded DeepMimic reward reference')
    if reference is None:
        from replay_reference import recover_walk_reference
        recovered = recover_walk_reference(meta,pose,data,run)
        if recovered is not None:
            reference, provenance = recovered
    if reference is not None:
        assert reference.shape == pose.shape and np.isfinite(reference).all()
        result['mse_target_positions'] = [(reference[:,:,:3] @ WORLD_TO_VIEW.T).tolist()]
        reference_axes=Rotation.from_quat(reference[:,:,3:].reshape(-1,4)).as_matrix().reshape(*reference.shape[:2],3,3).swapaxes(-1,-2)@WORLD_TO_VIEW.T
        result['mse_target_basis']=[reference_axes.tolist()]
        result['metadata']['deepmimic_reference'] = provenance
    if meta.get('replay_rows'):
        with np.load(recording,allow_pickle=False) as z:
            result['rows'][0]['evaluation']=result['metadata']['evaluation']
            if meta['replay_rows'][0].get('motion_file'):
                result['rows'][0]['clip_name']=Path(meta['replay_rows'][0]['motion_file']).stem
            for i,row_meta in enumerate(meta['replay_rows'][1:],1):
                item=convert_arrays(row_meta,z[f'pose_{i}'],z[f'data_{i}'],z[f'loss_terms_{i}'],geom,run,
                                    z[f'world_velocities_{i}'] if f'world_velocities_{i}' in z else None)
                for key in ('positions','basis','controller_root_pos','controller_root_rot','frozen_root_pos','frozen_root_rot','source_frame','source_clip_name'):
                    result[key].extend(item[key])
                entry=item['rows'][0];entry['row']=i;entry['evaluation']=item['metadata']['evaluation']
                if row_meta.get('motion_file'):entry['clip_name']=Path(row_meta['motion_file']).stem
                result['rows'].append(entry)
                target_key=f'reference_pose_{i}'
                if target_key in z:
                    target=z[target_key]
                    assert target.shape==z[f'pose_{i}'].shape and np.isfinite(target).all()
                    result['mse_target_positions'].append((target[:,:,:3]@WORLD_TO_VIEW.T).tolist())
                    axes=Rotation.from_quat(target[:,:,3:].reshape(-1,4)).as_matrix().reshape(*target.shape[:2],3,3).swapaxes(-1,-2)@WORLD_TO_VIEW.T
                    result['mse_target_basis'].append(axes.tolist())
    for row in result['rows']:
        metrics=row.get('evaluation',{})
        if metrics.get('replay_row_label'):
            row['clip_name'] = metrics['replay_row_label']
        elif 'perturbed_row' in metrics:
            row['clip_name'] += ' | '+metrics.get('final_phase_cohort', ('perturbed+' if metrics.get('perturbed_plus_row') else 'perturbed' if metrics['perturbed_row'] else 'normal'))
    return result


def convert_arrays(meta,pose,data,frame_terms,geom,run,world_velocities=None):
    assert meta['complete_episode'] and meta['names']==geom['names']

    assert data[-1,0]!=0 and np.all(data[1:-1,0]==0)

    assert np.isfinite(pose).all()

    pos=pose[:,:,:3]@WORLD_TO_VIEW.T

    axes=Rotation.from_quat(pose[:,:,3:].reshape(-1,4)).as_matrix().reshape(*pose.shape[:2],3,3).swapaxes(-1,-2)@WORLD_TO_VIEW.T

    n=len(pose)
    if meta.get('getup_ee_speed_termination'):
        # The optimized batched recorder already captures exact body-origin
        # velocities. Derive display values here; never trust an optional extra
        # recorder buffer that an optimized capture path may not populate.
        assert world_velocities is not None
        spec=meta['getup_ee_speed_termination'];root=meta['names'].index('pelvis')
        ids=[meta['names'].index(name) for name in spec['body_order']]
        relative=(world_velocities[:,ids,:3]-world_velocities[:,root,None,:3]
                  -np.cross(world_velocities[:,root,None,3:6],pose[:,ids,:3]-pose[:,root,None,:3]))
        inverse=Rotation.from_quat(pose[:,root,3:]).as_matrix().transpose(0,2,1)
        speed=np.linalg.norm(np.einsum('tij,tkj->tki',inverse,relative),axis=-1)
        assert np.isfinite(speed).all()
        meta['frame_ee_root_relative_speed_m_s']=speed.tolist()
        meta['ee_speed_display_source']='reconstructed from exact recorded body-origin world velocities and pelvis angular velocity'
        caps=np.array([spec['limits_m_s']['hands']]*2+[spec['limits_m_s']['feet']]*2)
        exceeded=(speed>caps).any(-1)&(np.rint(data[:,1]*30)>=1);exceeded[0]=False
        np.testing.assert_array_equal(np.isin(meta['frame_reset_reason'],[5,7,11,12,13]),exceeded)
        assert np.all(data[exceeded,0]==1)
        meta.setdefault('reset_reason_codes',{})['5']='root-relative hand/foot speed exceeded (failure)'
    if meta.get('getup_foot_above_pelvis'):
        spec=meta['getup_foot_above_pelvis']
        root=meta['names'].index('pelvis')
        rf,lf=meta['names'].index('right_foot'),meta['names'].index('left_foot')
        inv=Rotation.from_quat(pose[:,root,3:]).as_matrix().transpose(0,2,1)
        rel_r=np.einsum('tij,tj->ti',inv,pose[:,rf,:3]-pose[:,root,:3])[:,2]
        rel_l=np.einsum('tij,tj->ti',inv,pose[:,lf,:3]-pose[:,root,:3])[:,2]
        fz=np.stack((rel_r,rel_l),axis=-1)
        assert np.isfinite(fz).all()
        meta['frame_foot_pelvis_z_m']=fz.tolist()
        limit=float(spec['limit_m']);first_tick=int(spec['first_tick'])
        ticks=np.rint(data[:,1]*30)
        exceeded=(ticks>=first_tick)&(fz>limit).any(-1)
        if spec.get('no_growth_above_limit_from_init',True):
            init_fz=np.asarray(spec['initial_foot_pelvis_z_m'],dtype=np.float64)[None]
            exceeded|=(ticks>=1)&((fz>limit)&(fz>init_fz)).any(-1)
        exceeded[0]=False
        np.testing.assert_array_equal(np.isin(meta['frame_reset_reason'],[8,10,11,13]),exceeded)
        assert np.all(data[exceeded,0]==1)
        meta.setdefault('reset_reason_codes',{}).update({'8':'foot above pelvis in pelvis frame (failure)','10':'foot above pelvis and pelvis upward speed exceeded','11':'EE speed and foot above pelvis exceeded','13':'EE speed, foot above pelvis and pelvis upward speed exceeded'})
        if frame_terms is not None and 'foot_above_pelvis_excess' in meta.get('loss_term_names',[]):
            idx=meta['loss_term_names'].index('foot_above_pelvis_excess')
            raw=(np.maximum(fz-float(spec['soft_limit_m']),0.)**2).mean(-1)
            assert np.allclose(frame_terms[1:,idx],raw[1:]*float(spec['weight']),atol=2e-4,rtol=2e-4),'Foot above pelvis replay/training mismatch'
    if meta.get('getup_pelvis_upward_speed'):
        assert world_velocities is not None
        spec=meta['getup_pelvis_upward_speed']
        root=meta['names'].index('pelvis')
        vz=world_velocities[:,root,2]
        assert np.isfinite(vz).all()
        meta['frame_pelvis_upward_speed_m_s']=vz.tolist()
        ticks=np.rint(data[:,1]*30)
        exceeded=(ticks>=1)&(vz>float(spec['limit_m_s']));exceeded[0]=False
        np.testing.assert_array_equal(np.isin(meta['frame_reset_reason'],[9,10,12,13]),exceeded)
        assert np.all(data[exceeded,0]==1)
        meta.setdefault('reset_reason_codes',{}).update({'9':'pelvis upward speed exceeded (failure)','12':'EE speed and pelvis upward speed exceeded'})
        if frame_terms is not None and meta.get('perturbed_row') and 'pelvis_upward_speed_excess' in meta.get('loss_term_names',[]):
            idx=meta['loss_term_names'].index('pelvis_upward_speed_excess')
            raw=np.maximum(vz-float(spec['soft_limit_m_s']),0.)**2
            assert np.allclose(frame_terms[1:,idx],raw[1:]*float(spec['weight']),atol=2e-4,rtol=2e-4),'Pelvis upward speed replay/training mismatch'
    if meta.get('getup_freeze_stall') and frame_terms is not None and meta.get('perturbed_row') and 'freeze_stall_excess' in meta.get('loss_term_names',[]):
        assert world_velocities is not None
        spec=meta['getup_freeze_stall']
        head_i=meta['names'].index('head');pelv_i=meta['names'].index('pelvis')
        hz=pose[:,head_i,2];hvz=world_velocities[:,head_i,2];pvz=world_velocities[:,pelv_i,2]
        ang=world_velocities[:,:,3:6]
        if int(spec.get('version',1))>=2 and spec.get('major_body_names'):
            m_ids=[meta['names'].index(bn) for bn in spec['major_body_names']]
            rel_ang=np.linalg.norm(ang[:,m_ids]-ang[:,:1],axis=-1).mean(axis=-1)
        else:
            rel_ang=np.linalg.norm(ang[:,1:]-ang[:,:1],axis=-1).mean(axis=-1)
        stand_h=float(spec['stand_head_z_m'])
        low=hz<(float(spec['head_frac'])*stand_h)
        act=np.maximum(np.maximum(np.maximum(hvz,0.)/float(spec['head_vz_ref']),np.maximum(pvz,0.)/float(spec['pelvis_vz_ref'])),rel_ang/float(spec['rel_ang_ref']))
        if int(spec.get('version',1))>=2:
            raw=np.where(low,np.maximum(1.-act,0.),0.)
        else:
            raw=np.where(low,np.maximum(1.-act,0.)**2,0.)
        idx=meta['loss_term_names'].index('freeze_stall_excess')
        assert np.allclose(frame_terms[1:,idx],raw[1:]*float(spec['weight']),atol=2e-4,rtol=2e-4),'Freeze stall replay/training mismatch'
        h_thr=float(spec.get('hard_thresh',0.))
        if h_thr>0.:
            h_min=float(spec.get('hard_min_raw',0.25));h_dec=float(spec.get('hard_decay',0.50))
            acc=0.;f_exc=np.zeros(n,dtype=bool)
            for t in range(1,n):
                r_t=float(raw[t])
                if r_t>h_min:acc+=r_t
                else:acc=max(0.,acc-h_dec)
                if acc>=h_thr:f_exc[t]=True
            if 'frame_reset_reason' in meta:
                reasons_arr=np.asarray(meta['frame_reset_reason'])
                higher=np.isin(reasons_arr,[5,6,7,8,9,10,11,12,13])
                np.testing.assert_array_equal(reasons_arr==16,f_exc&(~higher))
            assert np.all(data[f_exc,0]==1)
            meta.setdefault('reset_reason_codes',{})['16']='proactive anti-freeze stall exceeded (failure)'
    vel_cap_exceeded=None
    if meta.get('loco_hard_velocity_termination'):
        assert world_velocities is not None
        spec=meta['loco_hard_velocity_termination']
        root=meta['names'].index('pelvis')
        ee_ids=[meta['names'].index(b) for b in spec['ee_bodies']]
        rel_ee=np.linalg.norm(world_velocities[:,ee_ids,:3]-world_velocities[:,root:root+1,:3],axis=-1)
        ang_spd=np.linalg.norm(world_velocities[:,:,3:6],axis=-1)
        assert np.isfinite(rel_ee).all() and np.isfinite(ang_spd).all()
        meta['frame_loco_max_ee_speed_m_s']=rel_ee.max(-1).tolist()
        meta['frame_loco_max_ang_speed_rad_s']=ang_spd.max(-1).tolist()
        ee_caps=np.asarray(spec['hard_ee_caps_m_s'],dtype=np.float64)[None]
        ang_caps=np.asarray(spec['hard_ang_caps_rad_s'],dtype=np.float64)[None]
        if spec.get('exclude_wrist_ang_bodies'):
            for bn in spec['exclude_wrist_ang_bodies']:
                if bn in meta['names']:
                    ang_caps[0,meta['names'].index(bn)]=1e9
        ticks=np.rint(data[:,1]*30).astype(np.int64)
        coh=meta.get('final_phase_cohort','')
        exempt=(ticks<1)
        k_ex=int(spec.get('kick_exempt_ticks',2))
        if coh=='perturbed':
            exempt|=(ticks<=int(spec['spawn_grace_ticks']))|((ticks>=80)&(ticks<80+k_ex))
        elif coh=='perturbed+':
            # Reconstruct exact first_foot tick (foot box bottom < 0.01m) from recorded pose + geom
            # because FinalLocomotion.reference resets first_foot_tick to -1 after episode end.
            ff=int(meta.get('first_foot_tick',-1))
            if ff<0:
                fshapes={s['bone']:s for s in geom['shapes'] if s['bone'] in ('right_foot','left_foot')}
                bottoms=[]
                for bn in ('right_foot','left_foot'):
                    bi=meta['names'].index(bn);sh=fshapes[bn]
                    Rm=Rotation.from_quat(pose[:,bi,3:]).as_matrix()
                    lc=np.asarray(sh['position'],dtype=np.float64)
                    la=np.asarray(sh['axes'],dtype=np.float64)
                    hs=np.asarray(sh['dimensions'],dtype=np.float64)*0.5
                    wcz=pose[:,bi,2]+np.einsum('tj,j->t',Rm[:,2,:],lc)
                    # world-Z projection of the 3 local box axes
                    waz=np.abs(np.einsum('tj,kj->tk',Rm[:,2,:],la))
                    bottoms.append(wcz-np.einsum('tk,k->t',waz,hs))
                hit=np.where((np.minimum(bottoms[0],bottoms[1])<0.01)&(ticks>=1))[0]
                ff=int(ticks[hit[0]]) if len(hit) else -1
            plus_land=(ticks<=int(spec['spawn_grace_ticks']))|(((ff<0)|(ticks<=ff+3))&(ticks<=18))
            exempt|=plus_land
        elif coh=='idle perturbed-':
            interval=int(spec.get('minus_kick_interval',60))
            for dt in range(k_ex):
                exempt|=(ticks>dt)&((ticks-dt)%interval==0)
        exceeded=(~exempt)&((rel_ee>ee_caps).any(-1)|(ang_spd>ang_caps).any(-1))
        exceeded[0]=False
        vel_cap_exceeded=exceeded
        if 'frame_reset_reason' in meta:
            reasons_arr=np.asarray(meta['frame_reset_reason'])
            # foot_foot_termination overwrites reason to 4 when simultaneous; otherwise exact 14.
            np.testing.assert_array_equal(reasons_arr==14, exceeded & (reasons_arr!=4))
        assert np.all(data[exceeded,0]==1)
        meta.setdefault('reset_reason_codes',{})['14']='excess body/EE velocity exceeded (failure)'
    stomp_cap_exceeded=None
    if meta.get('loco_hard_idle_stomp_termination') and meta.get('idle_row'):
        assert world_velocities is not None
        spec=meta['loco_hard_idle_stomp_termination']
        fshapes={s['bone']:s for s in geom['shapes'] if s['bone'] in ('right_foot','left_foot')}
        bottoms=[]
        foot_ids=[]
        for bn in ('right_foot','left_foot'):
            bi=meta['names'].index(bn);foot_ids.append(bi);sh=fshapes[bn]
            Rm=Rotation.from_quat(pose[:,bi,3:]).as_matrix()
            lc=np.asarray(sh['position'],dtype=np.float64)
            la=np.asarray(sh['axes'],dtype=np.float64)
            hs=np.asarray(sh['dimensions'],dtype=np.float64)*0.5
            wcz=pose[:,bi,2]+np.einsum('tj,j->t',Rm[:,2,:],lc)
            waz=np.abs(np.einsum('tj,kj->tk',Rm[:,2,:],la))
            bottoms.append(wcz-np.einsum('tk,k->t',waz,hs))
        bot_arr=np.stack(bottoms,axis=-1)
        fvel=world_velocities[:,foot_ids,:3]
        max_lift=bot_arr.max(axis=-1)
        max_down=np.maximum(-fvel[:,:,2],0.).max(axis=-1)
        max_h=np.linalg.norm(fvel[:,:,:2],axis=-1).max(axis=-1)
        ticks=np.rint(data[:,1]*30).astype(np.int64)
        coh=meta.get('final_phase_cohort','')
        k_ex=int(spec.get('kick_exempt_ticks',4))
        sg=int(spec.get('spawn_grace_ticks',8))
        exempt=(ticks<1)
        in_rec=np.zeros_like(exempt)
        if coh=='idle perturbed-':
            interval=int(spec.get('minus_kick_interval',60))
            last_k=np.where(ticks>=interval,(ticks//interval)*interval,-1)
            has_k=last_k>=0
            exempt|=has_k&(ticks>=last_k)&(ticks<last_k+k_ex)
            in_rec|=has_k&(ticks>=last_k+k_ex)&(ticks<last_k+30)
        elif coh=='perturbed':
            exempt|=(ticks<=sg)|((ticks>=80)&(ticks<80+k_ex))
            in_rec|=((ticks>sg)&(ticks<30))|((ticks>=80+k_ex)&(ticks<110))
        elif coh=='perturbed+':
            ff=int(meta.get('first_foot_tick',-1))
            if ff<0:
                hit=np.where((bot_arr.min(axis=-1)<0.01)&(ticks>=1))[0]
                ff=int(ticks[hit[0]]) if len(hit) else -1
            exempt|=(ff<0)|(ticks<=ff+10)
            in_rec|=(ff>=0)&(ticks>ff+10)&(ticks<=ff+35)
        rec_v=(max_lift>float(spec['rec_lift_m']))|(max_down>float(spec['rec_down_m_s']))
        set_v=(max_lift>float(spec['set_lift_m']))|(max_down>float(spec['set_down_m_s']))|(max_h>float(spec['set_h_m_s']))
        stomp_cap_exceeded=(~exempt)&np.where(in_rec,rec_v,set_v)
        stomp_cap_exceeded[0]=False
        if 'frame_reset_reason' in meta:
            reasons_arr=np.asarray(meta['frame_reset_reason'])
            np.testing.assert_array_equal(reasons_arr==15, stomp_cap_exceeded & (reasons_arr!=4) & (reasons_arr!=14))
        assert np.all(data[stomp_cap_exceeded,0]==1)
        meta.setdefault('reset_reason_codes',{})['15']='idle stomp / mini-step exceeded (failure)'
    if meta.get('getup_head_speed_termination'):
        assert world_velocities is not None
        spec=meta['getup_head_speed_termination']
        head,torso=[meta['names'].index(spec[k]) for k in ('head_body','torso_body')]
        speed=np.linalg.norm(world_velocities[:,head,3:6]-world_velocities[:,torso,3:6],axis=-1)
        assert np.isfinite(speed).all()
        meta['frame_head_torso_angular_speed_rad_s']=speed.tolist()
        meta['frame_head_torso_angular_speed_deg_s']=np.rad2deg(speed).tolist()
        exceeded=(speed>spec['cap_rad_s'])&(np.rint(data[:,1]*30)>=1);exceeded[0]=False
        np.testing.assert_array_equal(np.isin(meta['frame_reset_reason'],[6,7]),exceeded)
        assert np.all(data[exceeded,0]==1)
        meta.setdefault('reset_reason_codes',{}).update({'6':'head relative to torso angular speed exceeded (failure)',
                                                       '7':'head angular speed and hand/foot speed exceeded (failure)'})
    # Normal recovery metadata returns before perturbed-row overrides, but the
    # shared recorded curriculum carries the identical all-recovery loss spec.
    if meta.get('recovery_row') and not meta.get('thigh_twist_regularizer'):
        spec=meta.get('perturbed_curriculum',{}).get('getup_thigh_twist_regularizer')
        if spec is not None:meta['thigh_twist_regularizer']=dict(spec)
    if meta.get('thigh_twist_regularizer'):
        spec=meta['thigh_twist_regularizer']
        thigh_ids=[meta['names'].index(side+'_thigh') for side in spec['sides']]
        pelvis_id=meta['names'].index('pelvis')
        parent=Rotation.from_quat(np.repeat(pose[:,pelvis_id,None,3:],2,axis=1).reshape(-1,4))
        child=Rotation.from_quat(pose[:,thigh_ids,3:].reshape(-1,4))
        neutral=Rotation.from_quat(np.tile(spec['neutral_local_xyzw'],(n,1)))
        delta=(neutral.inv()*parent.inv()*child).as_quat().reshape(n,2,4)
        axial=(delta[...,:3]*np.asarray(spec['axis_local'])).sum(-1)
        angle=(2*np.arctan2(axial,delta[...,3])+np.pi)%(2*np.pi)-np.pi
        angle=np.where(axial**2+delta[...,3]**2>1e-12,angle,0.)
        meta['frame_thigh_twist_degrees']=np.rad2deg(angle).tolist()
        raw=np.maximum(np.abs(angle)-np.deg2rad(spec['limit_degrees']),0.)**2
        raw=raw.mean(-1)
        meta['frame_thigh_twist_raw']=raw.tolist()
        if frame_terms is not None:
            index=meta['loss_term_names'].index('thigh_twist_excess')
            # Tick0 has no transition/reward. All subsequent display angles must
            # reconstruct the actual trainer's weighted loss independently.
            assert np.allclose(frame_terms[1:,index],raw[1:]*spec['weight'],atol=2e-4,rtol=2e-4), 'Thigh twist replay/training mismatch'
    if meta.get('task') in (None, 'deepmimic_walk') and frame_terms is None:
        meta['frame_rewards'] = data[:,2].tolist()
        meta['episode_return'] = float(data[1:,2].sum())
    if frame_terms is not None:
        # The existing recorder stores the exact weighted terms for each tick.
        # Legacy captures list their columns in rollout_losses insertion order.
        names=meta.get('loss_term_names') or [key for key in meta['rollout_losses'] if key != 'total']
        assert frame_terms.shape == (n,len(names)) and np.isfinite(frame_terms).all()
        if meta.get('reward_from_loss') in ('exp_negative_sum','reciprocal_sum','reciprocal_tracking_minus_termination_remaining','reciprocal_sum_plus_getup_head_height','linear_cost','bounded_negative_cost','idle_recovery_bounded'):
            # Auto-phase supervises the prediction head; it is displayed in the
            # total loss but is not part of the environment's physical reward.
            remaining_penalty=meta['reward_from_loss']=='reciprocal_tracking_minus_termination_remaining'
            reward_columns=[i for i,key in enumerate(names)
                            if not (key=='auto_phase' and meta.get('auto_phase_scope'))
                            and key not in meta.get('direct_reward_cost_terms',[])
                            and key not in meta.get('post_gate_direct_reward_cost_terms',[])
                            and not (remaining_penalty and key=='termination_remaining')]
            total=frame_terms[1:,reward_columns].sum(axis=1)
            expected=(1./(1.+total) if meta['reward_from_loss']!='exp_negative_sum'
                      else np.exp(-total))
            direct_columns=[names.index(key) for key in meta.get('direct_reward_cost_terms',[])]
            if direct_columns:expected-=frame_terms[1:,direct_columns].sum(axis=1)
            if meta['reward_from_loss']=='idle_recovery_bounded':
                expected=np.clip(1.-total,0.,1.)
            if 'frame_com2_reward_multiplier' in meta:
                multiplier=np.asarray(meta['frame_com2_reward_multiplier'])
                assert meta['reward_from_loss'] in ('reciprocal_sum','idle_recovery_bounded')
                assert multiplier.shape==(n,) and np.isfinite(multiplier).all()
                assert np.all((multiplier>=.00099)&(multiplier<=1.00001))
                expected*=multiplier[1:]
            post_direct_columns=[names.index(key) for key in meta.get('post_gate_direct_reward_cost_terms',[])]
            if post_direct_columns:expected-=frame_terms[1:,post_direct_columns].sum(axis=1)
            if meta['reward_from_loss']=='linear_cost':
                expected=1.-total
            if meta['reward_from_loss']=='bounded_negative_cost':
                cap=float(meta['getup_running_cost_cap']);scale=float(meta['getup_running_cost_scale'])
                expected=-cap*total/(scale+total)
                if post_direct_columns:expected-=frame_terms[1:,post_direct_columns].sum(axis=1)
            if meta['reward_from_loss'] in ('linear_cost','bounded_negative_cost'):
                expected-=float(meta.get('getup_failure_penalty',0.))*(data[1:,0]==1)
                expected+=float(meta.get('getup_success_bonus',0.))*(data[1:,0]==2)
            if remaining_penalty:
                expected-=frame_terms[1:,names.index('termination_remaining')]
            if meta['reward_from_loss']=='reciprocal_sum_plus_getup_head_height':
                expected = expected + np.asarray(meta['frame_head_height_reward'])[1:]
            if meta.get('crawl_forward_reward',{}).get('enabled'):
                expected*=float(meta['crawl_forward_reward'].get('pose_weight',1.))
            # Preserve tiny pose rewards when comparing with/without a large
            # terminal cost; float32 subtraction/addition of100 loses them.
            expected=expected.astype(np.float64)
            expected-=float(meta.get('loco_failure_penalty',0.))*(data[1:,0]==1)
            if 'frame_crawl_forward_reward' in meta:
                expected+=np.asarray(meta['frame_crawl_forward_reward'])[1:]
            if 'frame_crawl_jiggle_penalty' in meta:
                expected-=np.asarray(meta['frame_crawl_jiggle_penalty'])[1:]
            expected-=float(meta.get('normal_getup_failure_penalty',0.))*(data[1:,0]==1)
            expected-=float(meta.get('pushed_idle_failure_penalty',0.))*(data[1:,0]==1)
            expected-=float(meta.get('idle_velocity_failure_penalty',0.))*(data[1:,0]==1)
            vel_pen=float(meta.get('hard_velocity_extra_failure_penalty',0.))
            vel_hit=np.zeros(len(expected),dtype=bool)
            if vel_pen and vel_cap_exceeded is not None:
                vel_hit=vel_cap_exceeded[1:]&(data[1:,0]==1)
                expected-=vel_pen*vel_hit
            stomp_pen=float(meta.get('hard_stomp_extra_failure_penalty',0.))
            if stomp_pen and stomp_cap_exceeded is not None:
                stomp_hit=stomp_cap_exceeded[1:]&(data[1:,0]==1)&(~vel_hit)
                expected-=stomp_pen*stomp_hit
            matches=np.isclose(expected,data[1:,2],atol=1e-6)
            if meta.get('foot_foot_termination') and 'frame_reset_reason' in meta:
                # The foot-contact rule adds a terminal, not another reward cost.
                # Older captures use reason4 even when an existing COM2 failure
                # already applied its cost on this tick. Validate either exact
                # permitted value on that terminal only; never change the reward.
                reasons=np.asarray(meta['frame_reset_reason'])[1:]
                assert reasons.shape==expected.shape
                foot=(reasons==4)&(data[1:,0]==1)&(np.rint(data[1:,1]*30)>=meta['foot_foot_termination']['first_tick'])
                without_loco_cost=expected+float(meta.get('loco_failure_penalty',0.))*foot
                matches |= foot & np.isclose(without_loco_cost,data[1:,2],atol=1e-6)
                meta['foot_contact_reward_note']='Foot-foot termination adds no penalty; a simultaneous existing failure retains its existing cost.'
            assert matches.all(), 'Recorded reward does not match '+meta['reward_from_loss']
        else:
            assert np.allclose(-frame_terms.sum(axis=1),data[:,2],atol=1e-6)
        meta['frame_losses']={key:frame_terms[:,i].tolist() for i,key in enumerate(names)}
        meta['frame_losses']['total']=frame_terms.sum(axis=1).tolist()

    combined=meta.get('task')=='pelvis_head_height'

    minimum=meta.get('task')=='minimum_height_peaks'

    world_mse=meta.get('task')=='world_pose_mse'

    neutral=meta.get('task') in ('neutral_pose_mse','continuous_neutral_pose_mse','best_neutral_pose_mse','timed_best_pose_tail')

    if neutral: meta['episode_mse_m2']=-float(data[1:,2].sum())
    if meta.get('task')=='timed_best_pose_tail':
        meta['episode_total_loss']=meta.pop('episode_mse_m2')

    if meta.get('task')=='continuous_neutral_pose_mse':meta['loss_aggregation']='mean over all 45 frames'

    pure=meta.get('task') in ['head_height','pelvis_head_height','minimum_height_peaks']

    score=pose[:,meta['names'].index('head'),2]

    if combined: score=score+pose[:,meta['names'].index('pelvis'),2]

    measured_score=min(score.max(),pose[:,meta['names'].index('pelvis'),2].max()) if minimum else score.max()

    label='minimum of head/pelvis episode peaks' if minimum else 'pelvis + head' if combined else 'head'

    return dict(schema_version=2,computed_at=datetime.fromtimestamp(meta['generated_unix'],timezone.utc).isoformat(),

        run_id=run,step=meta['iteration'],fps=meta['fps'],joint_names=meta['names'],bones=geom['bones'],

        positions=[pos.tolist()],basis=[axes.tolist()],controller_root_pos=[pos[:,0].tolist()],

        controller_root_rot=[axes[:,0].tolist()],frozen_root_pos=[pos[:,0].tolist()],frozen_root_rot=[axes[:,0].tolist()],

        source_frame=[list(range(n))],source_clip_name=[['Newton '+meta.get('mode','evaluation')+f' world {meta.get("world",0)}']*n],

        rows=[dict(row=0,clip_id=0,clip_name=(f"AMP {meta.get('cohort','floor')} start - world {meta.get('world',0)}" if meta.get('task')=='amp_standing' else 'MimicKit AMP humanoid spinkick' if meta.get('task')=='amp_spinkick' else 'Pure RL fixed-heading world pose MSE' if world_mse else 'Pure RL upright neutral body MSE' if neutral else ('Pure RL '+label) if pure else 'MimicKit humanoid walk · complete evaluation'),clip_path='',start=0,

                   effective_k=n-1,virtual=False,noisy=meta.get('mode')=='actual training episode',has_sword=False,locomotion_category='physical_walk',gaze_normalized=[0,0])],

        metadata=dict(body_mode='full',checkpoint_kind='mimickit',has_sword=False,physical_colliders=geom['shapes'],
            body_mass_properties=geom.get('body_mass_properties'),

            capture_source='actual_newton_physics',physics_hz=meta.get('physics_hz',geom.get('physics_hz',240)),policy_hz=30,step_unit='PPO iteration',

            training_progress=dict(training_transitions=meta['samples'],num_envs=meta.get('worlds')),evaluation=meta,

            display_geometry='Stock MimicKit humanoid collider surfaces'),

        message=(f"{meta.get('objective','Fixed-heading world pose MSE')}. Averaged over 60 ticks. No AMP reward. Noise training .05, replay zero." if world_mse else f"AMP static standing reference; displayed floor start {meta.get('start_side')}. Negative imitation reward is shown per tick. Upright cohort 102/512; only that cohort can terminate early. Timeout is not recovery success." if meta.get('task')=='amp_standing' else f"AMP spinkick · actual physics · episode {meta['duration_seconds']:.2f}s. Action noise σ: training {meta.get('training_action_noise_std',0.05):.0e}; displayed evaluation 0. Imitation reward and discriminator loss are in TensorBoard; no upright-pose MSE." if meta.get('task')=='amp_spinkick' else neutral_replay_message(meta,meta.get('episode_mse_m2')) if neutral else f"Pure RL complete 1.5s episode; {label} {measured_score:.3f}m. End flag is horizon, NOT recovery success." if pure else f"Complete deterministic episode: {meta['duration_seconds']:.2f}s; terminal flag {meta['terminal_flag']} (1=failure,3=timeout). Actual physics, not reference animation."))



if __name__=='__main__':

    import sys

    Path(sys.argv[2]).write_text(json.dumps(geometry(sys.argv[1])))

