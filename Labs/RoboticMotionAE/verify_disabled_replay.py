"""Independent reconstruction from recorded poses/velocities, not environment code."""
import json,sys
import numpy as np

def verify(path):
    checks=[]
    with np.load(path,allow_pickle=False) as z:
        meta=json.loads(str(z['metadata']))
        for i,row in enumerate(meta['replay_rows']):
            suffix='' if i==0 else '_'+str(i)
            pose=z['pose'+suffix][1:].astype(np.float64);target=z['reference_pose'+suffix][1:].astype(np.float64)
            velocities=z['world_velocities'+suffix][1:].astype(np.float64)
            data=z['data'+suffix][1:];terms=z['loss_terms'+suffix][1:]
            enabled=np.array([n not in row['excluded_mse_bodies'] for n in row['names']])
            position=(((pose[:,:,:3]-target[:,:,:3])**2)*enabled[None,:,None]).mean((1,2))*row['loss_weights']['position_mse']
            aq=pose[:,:,3:];tq=target[:,:,3:]
            dot=np.abs((aq*tq).sum(-1)/(np.linalg.norm(aq,axis=-1)*np.linalg.norm(tq,axis=-1)))
            rotation=(8*(1-np.clip(dot,0,1)**2)*enabled[None]).mean(-1)/9*row['loss_weights']['rotation_mse']
            weights=enabled.astype(float);weights[row['names'].index('head')]*=3.
            for name in row['active_leg_velocity_mse']['affected_bodies_by_motion'].get(row['motion_name'],[]):weights[row['names'].index(name)]*=5.
            expected=[position,None,rotation,None];error={}
            for column,actual,reference,key in [(1,0,6,'linear_velocity_mse'),(3,3,9,'angular_velocity_mse')]:
                expected[column]=(((velocities[:,:,actual:actual+3]-velocities[:,:,reference:reference+3])**2)*weights[None,:,None]).mean((1,2))*row['loss_weights'][key]
            for column,prediction in enumerate(expected):
                assert np.allclose(prediction,terms[:,column],atol=5e-5,rtol=3e-4),(row['replay_row_label'],column,float(np.max(abs(prediction-terms[:,column]))))
                error[row['loss_term_names'][column]]=float(np.max(abs(prediction-terms[:,column])))
            if row.get('hand_forward_loss',{}).get('enabled',False):
                from scipy.spatial.transform import Rotation
                spec=row['hand_forward_loss']
                if spec.get('heading')=='target_crawl_world_travel_direction':
                    v=np.asarray(spec['target_direction_xy']);v=v/np.linalg.norm(v)
                    heading=np.broadcast_to(np.r_[v,0.],(len(pose),3))
                else:
                    mat=Rotation.from_quat(pose[:,row['names'].index('pelvis'),3:7]).as_matrix()
                    forward=-mat[:,:2,0];side=mat[:,:2,1]
                    forward=np.where((np.sum(forward**2,-1)<.25**2)[:,None],np.stack((-side[:,1],side[:,0]),-1),forward)
                    forward/=np.linalg.norm(forward,axis=-1,keepdims=True)
                    heading=np.column_stack((forward,np.zeros(len(forward))))
                fingers=np.stack([Rotation.from_quat(pose[:,row['names'].index(side+'_hand'),3:7]).apply(axis) for side,axis in zip(('right','left'),spec['hand_axes'])],1)
                angles=np.arccos(np.clip((fingers*heading[:,None]).sum(-1),-1,1))
                predicted=np.maximum(angles-np.deg2rad(spec['limit_degrees']),0)**2
                predicted=predicted.mean(-1)*spec['weight']
                column=row['loss_term_names'].index('hand_forward')
                assert np.allclose(predicted,terms[:,column],atol=1e-3,rtol=3e-4),(i,float(np.max(abs(predicted-terms[:,column]))))
                assert np.allclose(np.rad2deg(angles),np.asarray(row['frame_hand_forward_degrees'])[1:],atol=.02)
                error['hand_forward']=float(np.max(abs(predicted-terms[:,column])))
            if row.get('mse_base_only',row.get('mse_only',False)):
                assert set(row['loss_term_names']) <= {'position_mse','linear_velocity_mse','rotation_mse','angular_velocity_mse','auto_phase','hand_forward'}
                assert not row.get('policy_action_jiggle',{}).get('enabled',False)
            columns=[j for j,n in enumerate(row['loss_term_names']) if n!='auto_phase']
            total=terms[:,columns].sum(-1)
            form=row.get('reward_from_loss','exp_negative_sum')
            assert form in ('exp_negative_sum','reciprocal_sum'),form
            tracking=1./(1.+total) if form=='reciprocal_sum' else np.exp(-total)
            expected_reward=tracking-row['loco_failure_penalty']*(data[:,0]==1)
            if 'crawl_forward_reward' in row:
                spec=row['crawl_forward_reward']
                active=row['motion_name']=='crawl' and row['disabled_limb_code']==12 and row['cohort_index']>0
                if row.get('mse_only',False):
                    assert not spec['enabled']
                    active=False
                elif row.get('crawl_jiggle_penalty',{}).get('enabled',False):
                    assert not spec['enabled']
                    active=False
                else:assert spec['enabled']==active and np.isfinite(spec['maximum']) and spec['maximum']>0.
                target=np.asarray(spec['target_velocity_xy_m_s'])
                velocity=velocities[:,row['names'].index('pelvis'),:2]
                if spec.get('form')=='signed_net_progress':
                    xy=z['pose'+suffix][:,row['names'].index('pelvis'),:2].astype(np.float64)
                    velocity=np.diff(xy,axis=0)*float(row['fps'])
                    bonus=spec['maximum']*(velocity*target).sum(-1)/(target*target).sum() if active else np.zeros(len(data))
                    if spec.get('positive_cap') is not None:bonus=np.minimum(bonus,spec['positive_cap'])
                    if active:expected_reward+=(spec['pose_weight']-1)*tracking
                elif spec.get('form')=='signed_displacement_v1':
                    xy=z['pose'+suffix][:,row['names'].index('pelvis'),:2].astype(np.float64)
                    velocity=np.diff(xy,axis=0)*float(row['fps'])
                    bonus=float(spec['maximum'])*(1.-np.sqrt(((velocity-target)**2).sum(-1))/np.linalg.norm(target)) if active else np.zeros(len(data))
                else:
                    bonus=float(spec['maximum'])*np.maximum(0.,1.-np.sqrt(((velocity-target)**2).sum(-1))/np.linalg.norm(target)) if active else np.zeros(len(data))
                assert np.allclose(bonus,np.asarray(row['frame_crawl_forward_reward'])[1:],atol=2e-5)
                expected_reward+=bonus
            if 'crawl_jiggle_penalty' in row:
                from crawl_jiggle import recorded_cost
                spec=row['crawl_jiggle_penalty']
                cost=recorded_cost(z['pose'+suffix].astype(np.float64),[row['names'].index(n) for n in spec['bodies']],row['names'].index('pelvis'),float(row['fps']))
                if not spec['enabled']:cost[:]=0.
                assert np.allclose(cost,np.asarray(row['frame_crawl_jiggle_penalty']),atol=2e-4,rtol=2e-4)
                expected_reward-=cost[1:]
            assert np.allclose(expected_reward,data[:,2],atol=2e-4,rtol=2e-4),(row['replay_row_label'],float(np.max(abs(expected_reward-data[:,2]))))
            if 'crawl_jiggle_termination' in row:
                from crawl_jiggle_termination import recorded_detection
                full=z['pose'+suffix].astype(np.float64)
                angular_ids=[row['names'].index(b) for b in row['crawl_jiggle_termination'].get('angular_bodies',['right_hand','left_hand'])]
                flags,streak=recorded_detection(full,[row['names'].index(b) for b in ('right_hand','left_hand')],row['names'].index('pelvis'),row['fps'],angular_ids)
                if not row['crawl_jiggle_termination']['enabled']:flags[:]=False;streak[:]=0
                assert np.array_equal(flags,row['frame_crawl_jiggle_terminated'])
                assert np.array_equal(streak,row['frame_crawl_jiggle_streak'])
                hits=np.flatnonzero(flags)
                if len(hits):
                    assert hits[0]==len(full)-1, 'Rollout continued beyond jiggle failure'
                    assert data[-1,0]==1, 'Jiggle must be failure, not timeout'
            assert row['loco_failure_penalty'] in (100.,500.)
            spec=row.get('hand_rotation_termination',{})
            if spec.get('enabled'):
                from scipy.spatial.transform import Rotation
                ids=[row['names'].index(side+'_hand') for side in ('right','left')]
                qa=z['pose'+suffix][:,ids,3:7].astype(np.float64)
                qt=z['reference_pose'+suffix][:,ids,3:7].astype(np.float64)
                err=(Rotation.from_quat(qt.reshape(-1,4)).inv()*Rotation.from_quat(qa.reshape(-1,4))).magnitude().reshape(-1,2)*180/np.pi
                # Compare quaternion half-angle cosine: acos is ill-conditioned near zero in float32.
                assert np.allclose(np.cos(np.deg2rad(err)/2),np.cos(np.deg2rad(row['frame_hand_rotation_error_degrees'])/2),atol=3e-7,rtol=0)
                flags=(err>50).any(-1)&(np.arange(len(err))>20)
                assert np.array_equal(flags,row['frame_hand_rotation_terminated'])
                hits=np.flatnonzero(flags)
                if len(hits):assert hits[0]==len(err)-1 and row['terminal_flag']==1
            cone=row.get('hand_forward_loss',{})
            if cone.get('termination_limit_degrees') is not None:
                angles=np.asarray(row['frame_hand_forward_degrees'])
                flags=(angles>=cone['termination_limit_degrees']).any(-1)&(np.arange(len(angles))>cone['termination_grace_ticks'])&bool(cone['enabled'])
                assert np.array_equal(flags,row['frame_hand_cone_terminated'])
                hits=np.flatnonzero(flags)
                if len(hits):
                    assert hits[0]==len(angles)-1,'Rollout continued beyond absolute hand cutoff'
                    assert data[-1,0]==1,'Hand direction must be FAIL'
            if 'crawl_wrist_rotation_budget' in row:
                from crawl_wrist_budget import recorded as wrist_recorded
                travel,streak,flags=wrist_recorded(z['pose'+suffix],row['names'],row['crawl_wrist_rotation_budget'])
                assert np.allclose(travel,row['frame_wrist_travel_radians'],atol=1e-7)
                assert np.array_equal(streak,row['frame_wrist_budget_streak'])
                assert np.array_equal(flags,row['frame_wrist_budget_terminated'])
                if row['crawl_wrist_rotation_budget'].get('version',1)>=2:
                    from crawl_wrist_budget import recorded_twist
                    twist,twist_streak=recorded_twist(z['pose'+suffix],row['names'],row['crawl_wrist_rotation_budget'])
                    assert np.allclose(twist,row['frame_wrist_twist_range_radians'],atol=1e-7)
                    assert np.array_equal(twist_streak,row['frame_wrist_twist_streak'])
                hits=np.flatnonzero(flags)
                if len(hits):
                    assert hits[0]==len(z['pose'+suffix])-1,'Rollout continued after wrist budget failure'
                    assert data[-1,0]==1
            if 'crawl_hands_air_termination' in row:
                from scipy.spatial.transform import Rotation
                spec=row['crawl_hands_air_termination'];full=z['pose'+suffix]
                heights=[]
                for side,corners in zip(spec['hands'],spec['corners']):
                    hand=full[:,row['names'].index(side+'_hand')].astype(np.float64)
                    rotation=Rotation.from_quat(hand[:,3:7])
                    norm_sq=(hand[:,3:7]**2).sum(-1)
                    # Preserve the recorded quaternion norm: SciPy normalizes,
                    # whereas the simulator rotates with its raw float32 q.
                    heights.append(np.stack([(hand[:,:3]+v+norm_sq[:,None]*(rotation.apply(v)-v))[:,2] for v in corners],-1).min(-1))
                heights=np.stack(heights,-1)
                flags=(np.arange(len(full))>20)&(heights>.02).all(-1)&spec['enabled']
                assert np.allclose(heights,row['frame_hands_floor_clearance_m'],atol=1e-7,rtol=0.)
                assert np.array_equal(flags,row['frame_hands_air_terminated'])
                hits=np.flatnonzero(flags)
                if len(hits):
                    assert hits[0]==len(full)-1,'Rollout continued after both hands airborne'
                    assert data[-1,0]==1
                if row.get('pelvis_box'):assert row['pelvis_reset_every_ticks']==0
            if 'crawl_head_floor_termination' in row:
                from scipy.spatial.transform import Rotation
                spec=row['crawl_head_floor_termination'];full=z['pose'+suffix];head=full[:,row['names'].index('head')]
                rotations=Rotation.from_quat(head[:,3:7])
                heights=np.stack([(head[:,:3]+rotations.apply(v))[:,2] for v in spec['endpoints']],axis=-1).min(-1)-spec['radius_m']
                flags=(np.arange(len(full))>=20)&(heights<=.002)&spec['enabled']
                assert np.allclose(heights,row['frame_head_floor_clearance_m'],atol=1e-7)
                assert np.array_equal(flags,row['frame_head_floor_terminated'])
                hits=np.flatnonzero(flags)
                if len(hits):
                    assert hits[0]==len(full)-1,'Rollout continued after head floor contact'
                    assert data[-1,0]==1
            if 'crawl_pelvis_head_termination' in row:
                spec=row['crawl_pelvis_head_termination'];full=z['pose'+suffix]
                delta=full[:,row['names'].index('pelvis'),2]-full[:,row['names'].index('head'),2]
                flags=(np.arange(len(full))>=spec['warmup_ticks']) & (delta>=spec['threshold_m']) & spec['enabled']
                assert np.allclose(delta,row['frame_pelvis_minus_head_height_m'],atol=1e-7)
                assert np.array_equal(flags,row['frame_crawl_posture_terminated'])
                hits=np.flatnonzero(flags)
                if len(hits):
                    assert hits[0]==len(full)-1,'Rollout continued after pelvis/head cutoff'
                    assert data[-1,0]==1,'Pelvis/head cutoff must be FAIL'
            if row.get('pelvis_box'):
                spec=row['pelvis_box'];full=z['pose'+suffix]
                actual=full[:,row['names'].index('pelvis'),:3]
                target=np.asarray(row['frame_world_pelvis_target'],dtype=actual.dtype)
                delta=np.abs(actual-target)
                flags=(delta>np.asarray(spec['half_extents_m'],dtype=actual.dtype)+spec['tolerance_m']).any(-1)
                flags &= np.asarray(row['frame_pelvis_window'])[:,1]>0
                flags[0]=False
                assert np.allclose(delta,row['frame_pelvis_box_delta_m'],atol=1e-7)
                assert np.array_equal(flags,row['frame_pelvis_box_terminated'])
                hits=np.flatnonzero(flags)
                if len(hits):assert hits[0]==len(full)-1 and row['terminal_flag']==1
            checks.append(dict(label=row['replay_row_label'],motion=row['motion_name'],cohort=row['cohort_index'],
                terminal_flag=int(data[-1,0]),terminal_reward=float(data[-1,2]),mse_max_abs_errors=error))
    assert len(checks) in (8,33,34,40)
    return dict(passed=True,rows=checks)

if __name__=='__main__':
    result=verify(sys.argv[1])
    if len(sys.argv)>2:
        from pathlib import Path
        Path(sys.argv[2]).write_text(json.dumps(result,indent=2))
    print(json.dumps(dict(passed=True,rows=len(result['rows']))))
