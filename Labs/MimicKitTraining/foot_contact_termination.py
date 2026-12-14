"""Read actual MJWarp foot-foot contacts without changing collision response."""
import numpy as np
import torch
import warp as wp
from envs.base_env import EnvMode

@wp.kernel
def mark_contacts(count: wp.array(dtype=int), geom: wp.array(dtype=wp.vec2i),
                  world: wp.array(dtype=int), distance: wp.array(dtype=float),
                  side: wp.array(dtype=int), hit: wp.array(dtype=int)):
    i=wp.tid()
    if i<count[0]:
        pair=geom[i]
        if pair[0]>=0 and pair[1]>=0:
            a=side[pair[0]];b=side[pair[1]]
            if ((a==1 and b==2) or (a==2 and b==1)) and distance[i]<=0.0:
                wp.atomic_max(hit,world[i],1)

class FootContacts:
    def __init__(self,engine):
        s=engine._solver;m=s.mj_model;d=s.mjw_data
        side=np.zeros(m.ngeom,dtype=np.int32)
        for g in range(m.ngeom):
            name=m.body(int(m.geom_bodyid[g])).name
            if name.endswith('left_foot'):side[g]=1
            if name.endswith('right_foot'):side[g]=2
        assert np.any(side==1) and np.any(side==2)
        self.side=wp.array(side,device=engine._device)
        self.hit=wp.zeros(engine.get_num_envs(),dtype=int,device=engine._device)
        self.tensor=wp.to_torch(self.hit)
        self.device=engine._device;self.data=d
        original=s.step
        def step(*args,**kwargs):
            result=original(*args,**kwargs)
            c=d.contact
            wp.launch(mark_contacts,dim=c.dist.shape[0],inputs=[d.nacon,c.geom,c.worldid,c.dist,self.side,self.hit],device=self.device)
            return result
        s.step=step
    def clear(self):self.hit.zero_()

def install_environment(env,settings):
    """Attach after all existing done rules; no additional reward penalty."""
    monitor=env._engine._foot_contacts
    original=env._update_done
    def done():
        original()
        active=torch.round(env._time_buf*30)>=settings['first_tick']
        failed=active & (env._gaits[env._motion_ids]>=0) & (monitor.tensor!=0)
        if env._mode == EnvMode.TRAIN:
            # Existing rules already counted their ends/failures. Count only
            # newly changed flags, so full-batch cards include foot collisions.
            env._outcome_ends.add_(failed & (env._done_buf==0))
            env._outcome_failures.add_(failed & (env._done_buf!=1))
        env._done_buf.masked_fill_(failed,1)
        env._reset_reason.masked_fill_(failed,4)
    env._update_done=done
    metadata=env.replay_loss_metadata
    env.replay_loss_metadata=lambda:dict(metadata(),foot_foot_termination=settings)

