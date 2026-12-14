"""No-crawl random-start curriculum, with autoregressive phase and floor failures."""
import hashlib,math
from pathlib import Path
import numpy as np
import torch
from slow_loco_disabled import DisabledSlowLocoEnv
from absolute_walk import world_velocities
from envs.base_env import DoneFlags
from util import torch_util as q

def validate_spec(s):
    assert s['version']==1 and s['fraction']==.6 and s['limp_floor_m']==.15
    assert s['excluded_motions']==['crawl','crawl_idle']
    assert s['random_velocities'] is False

class RotationSlowLocoEnv(DisabledSlowLocoEnv):
    def _build_sim_tensors(self,cfg):
        self._rotation_ready=False
        super()._build_sim_tensors(cfg)
        self._rotation_spec=cfg['slow_loco_rotation_curriculum'];validate_spec(self._rotation_spec)
        n=self.get_num_envs();dev=self._device
        self._pose_direct_spec=self._rotation_spec.get('pose_direct')
        if self._pose_direct_spec:
            from slow_pose_direct import validate_spec as validate_pose
            validate_pose(self._pose_direct_spec)
        self._pose_direct_values=torch.zeros(n,2,device=dev)
        self._pose_direct_totals=torch.zeros(3,device=dev,dtype=torch.float64)
        self._rotation_plus=torch.zeros(n,dtype=torch.bool,device=dev)
        # Exact rounded 60% inside each original allocation cohort.
        for k in range(4):
            ids=torch.where(self._cohort==k)[0];count=round(len(ids)*.6)
            mask=((torch.arange(len(ids),device=dev)+1)*count//len(ids))>(torch.arange(len(ids),device=dev)*count//len(ids))
            self._rotation_plus[ids[mask]]=True
        self._phase_feedback_ids=self._all_worlds
        self._feedback_phase=torch.zeros(n,2,device=dev);self._feedback_phase[:,0]=1
        self._pending_phase=self._feedback_phase.clone()
        self._rotation_bank_index=torch.full((n,),-1,device=dev,dtype=torch.long)
        self._rotation_yaw=torch.zeros(n,device=dev)
        path=Path(cfg['motion_file']).parent/self._rotation_spec['bank']
        assert hashlib.sha256(path.read_bytes()).hexdigest()==self._rotation_spec['bank_sha256']
        with np.load(path,allow_pickle=False) as z:
            assert z['body_names'].tolist()==self._kin_char_model.get_body_names()
            self._rotation_bank={k:torch.tensor(z[k],device=dev) for k in ['root_pos','root_rot','dof','body_pose']}
        self._limp_floor_min=torch.zeros(n,device=dev)
        # Exact collider support represented by local endpoints/radius or box corners.
        specs=self._rotation_spec['nonleg_support']
        names=self._kin_char_model.get_body_names()
        self._support_ids=torch.tensor([names.index(s['body']) for s in specs],device=dev)
        self._support_points=torch.tensor([s['point'] for s in specs],device=dev)
        self._support_radii=torch.tensor([s['radius'] for s in specs],device=dev)
        self._rotation_ready=True
        self.motion_sampling.update(rotation_plus_fraction=.6,rotation_plus_rows=int(self._rotation_plus.sum()),excluded_motions=['crawl','crawl_idle'])

    def _is_limp(self,ids):
        m=self._motion_ids[ids]
        return (m==4)|(m==5)|(m==8)|(m==9)

    def queue_phase_prediction(self,prediction,ids=None):
        ids=self._phase_feedback_ids if ids is None else ids;length=prediction.norm(dim=-1,keepdim=True)
        self._pending_phase[ids]=torch.where(length>1e-6,prediction/length.clamp_min(1e-6),self._feedback_phase[ids])

    def step(self,action):
        if self._rotation_ready:self._feedback_phase[self._phase_feedback_ids]=self._pending_phase[self._phase_feedback_ids]
        return super().step(action)

    def _get_motion_times(self,env_ids=None):
        clock=super()._get_motion_times(env_ids)
        if not self._rotation_ready:return clock
        ids=self._all_worlds if env_ids is None else env_ids;m=self._motion_ids[ids]
        phase=self._feedback_phase[ids]
        fraction=torch.remainder(torch.atan2(phase[:,1],phase[:,0])/(2*math.pi)-self._phase_offsets[m],1.)
        return torch.where(self._rotation_plus[ids],fraction*self._motion_lib.get_motion_length(m),clock)

    def _command_phase(self,env_ids=None,dt=0.):
        m,p=super()._command_phase(env_ids,dt)
        if not self._rotation_ready:return m,p
        ids=self._all_worlds if env_ids is None else env_ids
        return m,torch.where(self._rotation_plus[ids,None],self._feedback_phase[ids],p)

    def _reset_ref_motion(self,ids):
        super()._reset_ref_motion(ids)
        if self._rotation_ready:
            from omni_walk import phase_at
            m=self._motion_ids[ids]
            phase=phase_at(self._motion_time_offsets[ids],self._motion_lib.get_motion_length(m),self._phase_offsets[m],0.)
            self._feedback_phase[ids]=phase;self._pending_phase[ids]=phase

    def _ref_state_init(self,ids):
        super()._ref_state_init(ids)
        if not self._rotation_ready:return
        # Rebalance only resetting rows after adaptive task/cohort reassignment.
        # Never change phase mode midway through an episode.
        resetting=torch.zeros_like(self._rotation_plus);resetting[ids]=True
        for k in range(4):
            cohort=self._cohort==k;batch=ids[cohort[ids]]
            if len(batch):
                needed=round(int(cohort.sum())*.6)-int((cohort & ~resetting & self._rotation_plus).sum())
                count=max(0,min(len(batch),needed));rank=torch.randperm(len(batch),device=self._device)
                self._rotation_plus[batch]=rank<count
        ids=ids[self._rotation_plus[ids]]
        if not len(ids):return
        eng=self._engine;char=self._get_char_id();limp=self._is_limp(ids)
        oldrot=eng.get_root_rot(char)[ids].clone()
        rp=eng.get_root_pos(char)[ids].clone();rq=oldrot.clone()
        self._rotation_bank_index[ids]=-1;self._rotation_yaw[ids]=0
        if limp.any():
            angle=torch.rand(int(limp.sum()),device=self._device)*2*math.pi
            yaw=torch.zeros(len(angle),4,device=self._device);yaw[:,2]=torch.sin(angle/2);yaw[:,3]=torch.cos(angle/2)
            rq[limp]=q.quat_mul(yaw,oldrot[limp]);self._rotation_yaw[ids[limp]]=angle
        other=~limp
        if other.any():
            choice=torch.randint(len(self._rotation_bank['dof']),(int(other.sum()),),device=self._device)
            self._rotation_bank_index[ids[other]]=choice
            rp[other,2]=self._rotation_bank['root_pos'][choice,2];rq[other]=self._rotation_bank['root_rot'][choice]
            eng.set_dof_pos(ids[other],char,self._rotation_bank['dof'][choice])
        turn=q.quat_mul(rq,q.quat_conjugate(oldrot))
        eng.set_root_vel(ids,char,q.quat_rotate(turn,eng.get_root_vel(char)[ids]))
        eng.set_root_ang_vel(ids,char,q.quat_rotate(turn,eng.get_root_ang_vel(char)[ids]))
        eng.set_root_pos(ids,char,rp);eng.set_root_rot(ids,char,rq)

    def _reset_char_rigid_body_state(self,ids):
        super()._reset_char_rigid_body_state(ids)
        if not self._rotation_ready:return
        ids=ids[self._rotation_plus[ids]]
        if not len(ids):return
        eng=self._engine;c=self._get_char_id();root=eng.get_root_pos(c)[ids];rot=eng.get_root_rot(c)[ids]
        joints=self._kin_char_model.dof_to_rot(eng.get_dof_pos(c)[ids])
        pos,quat=self._kin_char_model.forward_kinematics(root,rot,joints)
        omega=eng.get_root_ang_vel(c)[ids]
        origin=eng.get_root_vel(c)[ids]-torch.cross(omega,q.quat_rotate(rot,self._body_com[ids,0]),dim=-1)
        local=(eng.get_dof_vel(c)[ids]@self._velocity_mapping).view(len(ids),-1,3)
        vel,ang=world_velocities(pos,quat,origin,omega,local,[int(p) for p in self._kin_char_model._parent_indices])
        eng.set_body_pos(ids,c,pos);eng.set_body_rot(ids,c,quat)
        eng.set_body_vel(ids,c,vel+torch.cross(ang,q.quat_rotate(quat,self._body_com[ids]),dim=-1));eng.set_body_ang_vel(ids,c,ang)

    def _update_reward(self):
        super()._update_reward()
        if not getattr(self,'_pose_direct_spec',None):return
        from slow_pose_direct import costs
        c=self._get_char_id();active=self._rotation_plus & (self._time_buf>0)
        self._pose_direct_values.copy_(costs(self._engine.get_body_pos(c),self._engine.get_body_rot(c),
            self.reward_target_pos,self.reward_target_rot,self._mse_body_enabled.squeeze(-1),active,self._pose_direct_spec))
        self._reward_buf.sub_(self._pose_direct_values.sum(-1))
        self._pose_direct_totals[:2].add_(self._pose_direct_values.sum(0))
        self._pose_direct_totals[2].add_(active.sum())

    def take_pose_direct_statistics(self):
        values=self._pose_direct_totals.clone();self._pose_direct_totals.zero_()
        mean=values[:2]/values[2].clamp_min(1)
        return dict(position=float(mean[0]),rotation=float(mean[1]),total=float(mean.sum()))

    def _update_done(self):
        if not self._rotation_ready:return super()._update_done()
        # All historical failure predicates are bypassed, not charged then undone.
        self._done_buf.copy_(torch.where(self._time_buf>=self._row_episode_seconds,DoneFlags.TIME.value,DoneFlags.NULL.value))
        ids=self._all_worlds[self._is_limp(self._all_worlds)]
        pos=self._engine.get_body_pos(self._get_char_id())[ids][:,self._support_ids]
        rot=self._engine.get_body_rot(self._get_char_id())[ids][:,self._support_ids]
        bottoms=(pos+q.quat_rotate(rot,self._support_points.expand(len(ids),-1,-1)))[:,:,2]-self._support_radii
        minimum=bottoms.min(-1).values;self._limp_floor_min[ids]=minimum
        fail=(minimum<.15)&(self._time_buf[ids]>0)
        self._done_buf[ids[fail]]=DoneFlags.FAIL.value
        self._reward_buf[ids[fail]]-=self._failure_penalty_by_row[ids[fail]]

    def disabled_row_metadata(self,w):
        result=super().disabled_row_metadata(w)
        if not self._rotation_ready:return result
        plus=bool(self._rotation_plus[w]);limp=bool(self._is_limp(torch.tensor([w],device=self._device))[0])
        result.update(perturbed_plus_row=plus,auto_phase_feedback=plus,auto_phase_supervised=False,
            target_termination_bodies=[],target_sphere_radius_m=None,world_pelvis_termination=False,
            row_target_radii_m={n:None for n in result['row_target_radii_m']},pelvis_box=None,
            failure_termination_enabled=limp,initialization_type=('yaw_only' if limp else 'grounded_random_pose') if plus else result['initialization_type'],
            rotation_curriculum=self._rotation_spec,rotation_bank_index=int(self._rotation_bank_index[w]),
            initial_yaw_degrees=float(self._rotation_yaw[w]*180/math.pi),
            phase_target_mode='prior prediction controls next-tick input and MSE target' if plus else 'authored clock',
            only_failure='non-leg collider bottom below 0.15m' if limp else None,
            replay_row_label=result['replay_row_label']+(' | rotation+' if plus else ''))
        if self._pose_direct_spec:
            result['pose_direct_cost']=dict(self._pose_direct_spec,enabled=plus)
        return result
