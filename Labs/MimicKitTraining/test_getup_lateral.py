"""Independent geometry parity, invariance and episode grace checks."""
import ast,json,sys
from pathlib import Path
import numpy as np
import torch
from scipy.spatial.transform import Rotation
ROOT=Path(__file__).resolve().parents[2]
P=ROOT/'Saved/MimicKitRecoveryLateral/package'
sys.path[:0]=[str(P/'pipeline'),str(P/'MimicKit/mimickit')]
from getup_lateral import lateral_measures,lateral_failure

def terminal_integration(settings,ids):
    from types import SimpleNamespace
    from envs.base_env import DoneFlags,EnvMode
    tree=ast.parse((P/'pipeline/perturbed_omni.py').read_text())
    method=next(n for c in tree.body if isinstance(c,ast.ClassDef) for n in c.body if isinstance(n,ast.FunctionDef) and n.name=='_update_done')
    parent=type('Parent',(),{'_update_done':lambda self:None})
    ns=dict(Parent=parent,torch=torch,DoneFlags=DoneFlags,EnvMode=EnvMode,
            com2_velocity=lambda v,m:torch.zeros(6,2),com2_failure=lambda *a:torch.zeros(6,dtype=torch.bool))
    cls=ast.ClassDef(name='TestEnv',bases=[ast.Name(id='Parent',ctx=ast.Load())],keywords=[],body=[method],decorator_list=[])
    exec(compile(ast.fix_missing_locations(ast.Module(body=[cls],type_ignores=[])),'actual_done_method','exec'),ns)
    e=ns['TestEnv']();e._perturb_ready=True;e._time_buf=torch.tensor([14,15,14,15,15,16])/30
    e._perturbed_rows=torch.tensor([0,0,1,1,1,1],dtype=torch.bool)
    e._recovery_rows=torch.tensor([1,1,1,1,0,1],dtype=torch.bool)
    e._perturbed_getup=e._perturbed_rows&e._recovery_rows;e._episode_length=10.
    e._perturb_cfg=dict(getup_ticks=180,grace_ticks=8,min_speed_ratio=.7,getup_success_value=100.,getup_success_discount=.99,getup_failure_penalty=100.,normal_getup_failure_penalty=100.)
    e._motion_ids=torch.zeros(6,dtype=torch.long);e._gaits=torch.tensor([-1]);e._head_id=2
    e._head_reset_height=torch.tensor([1.25]);e._success_feet_limit=None;e._pelvis_ceiling=None
    e._com2_ids=[0,1,2];e._com2_masses=torch.ones(3);e._com2_targets=torch.zeros(1,2)
    e._lateral_limits=settings;e._lateral_ids=ids;e._get_char_id=lambda:0
    e._mode=EnvMode.TRAIN
    p=torch.zeros(6,15,3);q=torch.zeros(6,15,4);q[:,:,3]=1
    p[:,10,2]=-1;p[:,13,2]=-1;p[:,14,1]=settings['feet_separation_m']+.001
    e._engine=SimpleNamespace(get_body_pos=lambda _:p,get_body_rot=lambda _:q,get_body_vel=lambda _:torch.zeros(6,15,3))
    for success in (False,True):
        p[:,2,2]=2. if success else 0.
        e._done_buf=torch.zeros(6,dtype=torch.int64);e._reward_buf=torch.ones(6);e._reset_reason=torch.zeros(6,dtype=torch.int64)
        for name in ('_outcome_ends','_outcome_failures','_outcome_head_resets'):setattr(e,name,torch.zeros(6))
        e._update_done()
        assert e._done_buf.tolist()==([0,1,2,1,0,1] if success else [0,1,0,1,0,1])
        assert e._reward_buf.tolist()==([1.,-99.,100.,-99.,1.,-99.] if success else [1.,-99.,1.,-99.,1.,-99.])
        assert e._outcome_failures.tolist()==[0,1,0,1,0,1]
    return True

def main():
    ids=[0,9,10,11,12,13,14]
    d=ROOT/'Saved/MimicKitIdleLive/getup-comparison-20261108'
    runs=json.loads((d/'data.json').read_text())['clips'][0]['runs']
    angles=json.loads((d/'thigh-lateral-analysis.json').read_text())['runs']
    widths=json.loads((d/'feet-lateral-analysis.json').read_text())['runs']
    settings=json.loads((P.parent/'plan.json').read_text())['settings']
    results=[]
    for r,a,w in zip(runs,angles,widths):
        s=torch.tensor(r['states']);pos=s[:,:,:3];rot=s[:,:,3:7]
        angle,width=lateral_measures(pos,rot,ids)
        np.testing.assert_allclose(angle,a['spread_deg'],atol=4e-5)
        np.testing.assert_allclose(width,np.asarray(w['width_cm'])/100,atol=2e-6)
        ticks=torch.arange(len(s));mask=torch.ones(len(s),dtype=torch.bool)
        fail=lateral_failure(pos,rot,ids,mask,ticks,settings)
        assert not fail[:15].any()
        expected=(np.asarray(a['spread_deg'])>settings['thigh_spread_degrees'])|(np.asarray(w['width_cm'])/100>settings['feet_separation_m'])
        np.testing.assert_array_equal(fail[15:],expected[15:])
        if r['kind']=='authored':assert not fail.any()
        # Rotate every body and translate world coordinates; readings must not change.
        world=Rotation.from_euler('xyz',[43,-71,119],degrees=True)
        p2=world.apply(pos.numpy().reshape(-1,3)).reshape(pos.shape)+[2,3,-4]
        q2=(world*Rotation.from_quat(rot.numpy().reshape(-1,4))).as_quat().reshape(rot.shape)
        a2,w2=lateral_measures(torch.tensor(p2,dtype=s.dtype),torch.tensor(q2,dtype=s.dtype),ids)
        torch.testing.assert_close(a2,angle,atol=1e-4,rtol=1e-5)
        torch.testing.assert_close(w2,width,atol=2e-6,rtol=1e-5)
        results.append(dict(name=r['name'],first_failure_tick=int(torch.where(fail)[0][0]) if fail.any() else None))
    # Active exactly at15, scope excludes nonrecovery, either independent boundary works.
    p=torch.zeros(4,15,3);q=torch.zeros(4,15,4);q[:,:,3]=1
    p[:,10,2]=-1;p[:,13,2]=-1;p[:,14,1]=settings['feet_separation_m']+.001
    assert lateral_failure(p,q,ids,torch.tensor([1,1,0,1],dtype=torch.bool),torch.tensor([14,15,15,16]),settings).tolist()==[False,True,False,True]
    p[:,14,1]=0;p[:,10]=torch.tensor([0.,-.9,-.1]);p[:,13]=torch.tensor([0.,.9,-.1])
    assert lateral_failure(p,q,ids,torch.ones(4,dtype=torch.bool),torch.full((4,),15),settings).all()
    p[:,10]=torch.tensor([1.,0.,0.]);p[:,13]=torch.tensor([-1.,0.,0.])
    assert not lateral_failure(p,q,ids,torch.ones(4,dtype=torch.bool),torch.full((4,),15),settings).any()
    report=dict(passed=True,settings=settings,clips=results,actual_done_method_penalty_and_success_precedence=terminal_integration(settings,ids))
    (P.parent/'geometry-tests.json').write_text(json.dumps(report,indent=2));print(json.dumps(report))

if __name__=='__main__':main()
