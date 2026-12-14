"""Check published per-frame head/torso angular speed against raw capture."""
import json
from pathlib import Path
from urllib.request import urlopen
import numpy as np
import operate_shared60 as o


def main():
    active=json.loads((o.state('getup')/'active_run.json').read_text())
    run='mimickit_'+active['run']
    folder=Path('C:/Users/singerie/Documents/Cursor/stepper/training/runs')/run
    with urlopen('http://127.0.0.1:8021/api/rollout?run='+run,timeout=30) as response:
        shown=json.load(response)
    reports=[]
    with np.load(folder/'replay.npz',allow_pickle=False) as archive:
        meta=json.loads(str(archive['metadata']))
        assert shown['step']==meta['iteration']
        for i,row in enumerate(meta['replay_rows']):
            suffix='' if i==0 else '_'+str(i)
            vel=archive['world_velocities'+suffix];data=archive['data'+suffix]
            spec=row['getup_head_speed_termination']
            head,torso=[row['names'].index(spec[k]) for k in ('head_body','torso_body')]
            speed=np.linalg.norm(vel[:,head,3:6]-vel[:,torso,3:6],axis=-1)
            displayed=shown['rows'][i]['evaluation']
            np.testing.assert_allclose(displayed['frame_head_torso_angular_speed_rad_s'],speed,atol=1e-6)
            np.testing.assert_allclose(displayed['frame_head_torso_angular_speed_deg_s'],np.rad2deg(speed),atol=1e-5)
            fail=(speed>spec['cap_rad_s'])&(np.rint(data[:,1]*30)>=1);fail[0]=False
            np.testing.assert_array_equal(np.isin(row['frame_reset_reason'],[6,7]),fail)
            assert np.all(data[fail,0]==1) and not fail[1:-1].any()
            reports.append(dict(world=row['world'],frames=len(data),head_speed_failure=bool(fail[-1]),max_deg_s=float(np.rad2deg(speed.max())),verified=True))
    assert len(reports)==20
    report=dict(run=active['run'],step=shown['step'],rows=reports,verified=True,independent_world_angular_velocity_reconstruction=True)
    (o.state('getup')/'head-speed-replayer-verified.json').write_text(json.dumps(report,indent=2))
    print(json.dumps(dict(run=active['run'],step=shown['step'],rows=len(reports),head_speed_failures=sum(r['head_speed_failure'] for r in reports),verified=True)))


if __name__=='__main__':main()
