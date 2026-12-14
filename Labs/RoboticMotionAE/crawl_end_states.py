"""Fixed rollout-tail start bank, preserving actual physical state and reference phase."""
import hashlib,json
from pathlib import Path
import numpy as np
import torch
from util import torch_util as q

class EndStateStarts:
    def build_end_states(self,config):
        n=self.get_num_envs();device=self._device
        self._end_rows=torch.zeros(n,device=device,dtype=torch.bool)
        self._end_selection=torch.full((n,),-1,device=device,dtype=torch.long)
        self._end_spec=config.get('slow_loco_end_state_starts')
        if not self._end_spec:return
        spec=self._end_spec
        assert spec['version']==1 and spec['fraction'] in (.6,.9) and self._crawl_only_experiment
        path=Path(config['motion_file']).parent/spec['bank']
        assert hashlib.sha256(path.read_bytes()).hexdigest()==spec['sha256']
        with np.load(path,allow_pickle=False) as z:
            self._end_bank={key:torch.tensor(z[key],device=device) for key in
                ('pose','world_velocities','root_vel','root_ang_vel','dof_pos','dof_vel','times')}
            self._end_sources=json.loads(str(z['sources']))
        count=int(n*spec['fraction']+.5);indices=torch.arange(n,device=device)
        self._end_rows=((indices+1)*count//n)>(indices*count//n)
        assert self._end_bank['pose'].shape[1:]==(15,7)
        assert all(torch.isfinite(t).all() for t in self._end_bank.values())
        self.motion_sampling['end_state_start_rows']=count
        self.motion_sampling['original_start_rows']=n-count

    def reset_end_reference(self,ids):
        if not getattr(self,'_end_spec',None):return
        ids=ids[self._end_rows[ids]]
        if not len(ids):return
        choice=torch.randint(len(self._end_bank['times']),(len(ids),),device=self._device)
        self._end_selection[ids]=choice
        times=self._end_bank['times'][choice]
        self._motion_time_offsets[ids]=times
        vals=self._motion_lib.calc_motion_frame(self._motion_ids[ids],times)
        for dest,v in zip((self._ref_root_pos,self._ref_root_rot,self._ref_root_vel,self._ref_root_ang_vel,self._ref_joint_rot,self._ref_dof_vel),vals):dest[ids]=v
        self._ref_dof_pos[ids]=self._motion_lib.joint_rot_to_dof(vals[4])
        pos,rot=self._kin_char_model.forward_kinematics(vals[0],vals[1],vals[4])
        self._ref_body_pos[ids]=pos;self._ref_body_rot[ids]=rot
        for dest in (self._ref_root_vel,self._ref_root_ang_vel,self._ref_dof_vel):dest[ids]*=self._rates[ids,None]

    def apply_end_generalized(self,ids):
        if not getattr(self,'_end_spec',None):return
        ids=ids[self._end_rows[ids]]
        if not len(ids):return
        k=self._end_selection[ids];b=self._end_bank;e=self._engine;c=self._get_char_id()
        e.set_root_pos(ids,c,b['pose'][k,0,:3]);e.set_root_rot(ids,c,b['pose'][k,0,3:])
        for key in ('root_vel','root_ang_vel','dof_pos','dof_vel'):getattr(e,'set_'+key)(ids,c,b[key][k])

    def apply_end_bodies(self,ids):
        if not getattr(self,'_end_spec',None):return
        ids=ids[self._end_rows[ids]]
        if not len(ids):return
        k=self._end_selection[ids];b=self._end_bank;e=self._engine;c=self._get_char_id()
        pose=b['pose'][k];vel=b['world_velocities'][k]
        e.set_body_pos(ids,c,pose[:,:,:3]);e.set_body_rot(ids,c,pose[:,:,3:])
        # Saved linear velocity is at body origin; Newton stores COM velocity.
        com_vel=vel[:,:,:3]+torch.cross(vel[:,:,3:6],q.quat_rotate(pose[:,:,3:],self._body_com[ids]),dim=-1)
        e.set_body_vel(ids,c,com_vel);e.set_body_ang_vel(ids,c,vel[:,:,3:6])

    def end_state_metadata(self,w):
        active=bool(self._end_rows[w]) if hasattr(self,'_end_rows') else False
        k=int(self._end_selection[w]) if active else -1
        return dict(initialization_type='rollout_end' if active else 'original',
            end_state_bank_index=k if active else None,
            end_state_source=self._end_sources[k] if active and k>=0 else None,
            end_state_start_fraction=float(self._end_spec['fraction']) if getattr(self,'_end_spec',None) else 0.,
            end_state_bank_sha256=self._end_spec['sha256'] if getattr(self,'_end_spec',None) else None)
