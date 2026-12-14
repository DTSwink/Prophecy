"""Exercise the actual recovery done method: new early failure wins over success."""
import ast,sys
from pathlib import Path
from types import SimpleNamespace
import torch
ROOT=Path(__file__).resolve().parents[2]
P=ROOT/'Saved/MimicKitShared60/getup/package'
sys.path[:0]=[str(P/'pipeline'),str(P/'MimicKit/mimickit')]
from envs.base_env import DoneFlags,EnvMode
from getup_lateral import lateral_measures
tree=ast.parse((P/'pipeline/perturbed_omni.py').read_text())
method=next(n for c in tree.body if isinstance(c,ast.ClassDef) for n in c.body if isinstance(n,ast.FunctionDef) and n.name=='_update_done')
ns=dict(Parent=type('Parent',(),{'_update_done':lambda self:None}),torch=torch,DoneFlags=DoneFlags,EnvMode=EnvMode,
        com2_velocity=lambda v,m:torch.zeros(6,2),com2_failure=lambda *a:torch.zeros(6,dtype=torch.bool))
cls=ast.ClassDef(name='TestEnv',bases=[ast.Name(id='Parent',ctx=ast.Load())],keywords=[],body=[method],decorator_list=[])
exec(compile(ast.fix_missing_locations(ast.Module(body=[cls],type_ignores=[])),'actual_done_method','exec'),ns)
e=ns['TestEnv']();e._perturb_ready=True;e._time_buf=torch.tensor([1,1,1,1,1,15])/30
e._perturbed_rows=torch.tensor([0,0,1,1,1,1],dtype=torch.bool)
e._recovery_rows=torch.tensor([1,1,1,1,0,1],dtype=torch.bool);e._perturbed_getup=e._perturbed_rows&e._recovery_rows
e._episode_length=10.;e._perturb_cfg=dict(getup_ticks=180,grace_ticks=8,min_speed_ratio=.7,getup_success_value=100.,getup_success_discount=.99,getup_failure_penalty=100.,normal_getup_failure_penalty=100.)
e._motion_ids=torch.zeros(6,dtype=torch.long);e._gaits=torch.tensor([-1]);e._head_id=2
e._head_reset_height=torch.tensor([1.25]);e._success_feet_limit=None;e._pelvis_ceiling=None
e._com2_ids=[0,1,2];e._com2_masses=torch.ones(3);e._com2_targets=torch.zeros(1,2)
e._lateral_limits=dict(first_tick=15,thigh_spread_degrees=76.60980528117342,feet_separation_m=.5417008512396402,no_growth_above_limit_from_init=True)
e._lateral_ids=[0,9,10,11,12,13,14];e._get_char_id=lambda:0;e._mode=EnvMode.TRAIN
p=torch.zeros(6,15,3);q=torch.zeros(6,15,4);q[:,:,3]=1
p[:,10,2]=-1;p[:,13,2]=-1;p[:,14,1]=.6
e._lateral_initial=torch.stack(lateral_measures(p,q,e._lateral_ids),-1)
# Equal and narrowing starts may continue before15. Growing above cap fails now.
p[[1,3,4],14,1]=.61;p[5,14,1]=.59
e._engine=SimpleNamespace(get_body_pos=lambda _:p,get_body_rot=lambda _:q,get_body_vel=lambda _:torch.zeros(6,15,3))
for success in (False,True):
 p[:,2,2]=2. if success else 0.
 e._done_buf=torch.zeros(6,dtype=torch.int64);e._reward_buf=torch.ones(6);e._reset_reason=torch.zeros(6,dtype=torch.int64)
 for n in ('_outcome_ends','_outcome_failures','_outcome_head_resets'):setattr(e,n,torch.zeros(6))
 e._update_done()
 assert e._done_buf.tolist()==([0,1,2,1,0,1] if success else [0,1,0,1,0,1])
 assert e._reward_buf.tolist()==([1.,-99.,100.,-99.,1.,-99.] if success else [1.,-99.,1.,-99.,1.,-99.])
 assert e._outcome_failures.tolist()==[0,1,0,1,0,1]
print('Actual done method: early growth failure, one penalty, no success bonus on failure, non-recovery excluded; passed')
