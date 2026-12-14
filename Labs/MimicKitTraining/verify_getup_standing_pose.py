"""Verify the live perturbed standing-pose cost from exact recorded positions."""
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
    with np.load(folder/'replay.npz',allow_pickle=False) as z:
        meta=json.loads(str(z['metadata']));assert shown['step']==meta['iteration']
        for i,row in enumerate(meta['replay_rows']):
            if not row.get('perturbed_row'):continue
            suffix='' if i==0 else '_'+str(i)
            assert row['getup_position_mse_weight']==50
            raw=np.square(z['pose'+suffix][1:,:,:3]-z['reference_pose'+suffix][1:,:,:3]).mean((1,2))
            expected=50*raw
            recorded=z['loss_terms'+suffix][1:,0]
            np.testing.assert_allclose(recorded,expected,atol=2e-5,rtol=2e-5)
            evaluation=shown['rows'][i]['evaluation']
            assert evaluation['getup_position_mse_weight']==50
            np.testing.assert_allclose(evaluation['frame_losses']['position_mse'][1:],expected,atol=2e-5,rtol=2e-5)
            reports.append(dict(world=row['world'],frames=len(expected),verified=True))
    assert len(reports)==18
    result=dict(run=active['run'],step=shown['step'],weight=50,rows=reports,verified=True)
    (o.state('getup')/'standing-pose-x5-replayer-verified.json').write_text(json.dumps(result,indent=2))
    print(json.dumps(dict(run=active['run'],step=shown['step'],rows=len(reports),weight=50,verified=True)))

if __name__=='__main__':main()
