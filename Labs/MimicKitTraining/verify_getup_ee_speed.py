"""Independently reconstruct root-frame speeds from the published replay archive."""
import json
from pathlib import Path
from urllib.request import urlopen
import numpy as np
from scipy.spatial.transform import Rotation as R
import operate_shared60 as o


def main():
    active=json.loads((o.state('getup')/'active_run.json').read_text())
    run='mimickit_'+active['run']
    folder=Path('C:/Users/singerie/Documents/Cursor/stepper/training/runs')/run
    with urlopen('http://127.0.0.1:8021/api/rollout?run='+run,timeout=30) as response:shown=json.load(response)
    reports=[]
    with np.load(folder/'replay.npz',allow_pickle=False) as archive:
        meta=json.loads(str(archive['metadata']))
        assert shown['step']==meta['iteration']
        for i,row in enumerate(meta['replay_rows']):
            suffix='' if i==0 else '_'+str(i)
            pose=archive['pose'+suffix];vel=archive['world_velocities'+suffix];data=archive['data'+suffix]
            spec=row['getup_ee_speed_termination'];names=row['names'];root=names.index('pelvis')
            ids=[names.index(n) for n in spec['body_order']]
            relative=vel[:,ids,:3]-vel[:,root,None,:3]-np.cross(vel[:,root,None,3:6],pose[:,ids,:3]-pose[:,root,None,:3])
            matrix=R.from_quat(pose[:,root,3:]).as_matrix().transpose(0,2,1)
            local=np.einsum('tij,tkj->tki',matrix,relative);speed=np.linalg.norm(local,axis=-1)
            displayed=shown['rows'][i]['evaluation']
            recorded=np.asarray(displayed['frame_ee_root_relative_speed_m_s'])
            np.testing.assert_allclose(recorded,speed,atol=2e-5,rtol=2e-5)
            caps=np.array([spec['limits_m_s']['hands']]*2+[spec['limits_m_s']['feet']]*2)
            fail=np.any(recorded>caps,axis=-1)&(np.rint(data[:,1]*30)>=1);fail[0]=False
            reason=np.asarray(row['frame_reset_reason']);np.testing.assert_array_equal(np.isin(reason,[5,7]),fail)
            assert np.all(data[fail,0]==1)
            assert not fail[1:-1].any()
            reports.append(dict(world=row['world'],frames=len(data),ee_speed_failure=bool(fail[-1]),max_speed=recorded.max(0).tolist(),verified=True))
    assert len(reports)==20 and any(r['ee_speed_failure'] for r in reports)
    report=dict(run=active['run'],step=shown['step'],rows=reports,verified=True,independent_world_origin_velocity_reconstruction=True)
    (o.state('getup')/'ee-speed-replayer-verified.json').write_text(json.dumps(report,indent=2))
    print(json.dumps(dict(run=active['run'],step=shown['step'],rows=len(reports),speed_failures=sum(r['ee_speed_failure'] for r in reports),verified=True)))


if __name__=='__main__':main()
