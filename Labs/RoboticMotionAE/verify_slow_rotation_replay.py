"""Independent geometry and phase checks on the actual exported replay."""
import sys,json,numpy as np
from scipy.spatial.transform import Rotation
def verify(path):
 result=[]
 with np.load(path,allow_pickle=False) as z:
  meta=json.loads(str(z['metadata']))
  for i,row in enumerate(meta['replay_rows']):
   suffix='' if i==0 else '_'+str(i);pose=z['pose'+suffix].astype(np.float64);data=z['data'+suffix]
   assert row['motion_name'] not in ('crawl','crawl_idle')
   limp=row['motion_name'] in ('limpL','limpR','limpL_idle','limpR_idle')
   phase=np.asarray(row['frame_phase']);plus=row['perturbed_plus_row']
   if plus:
    pred=phase[:-1,2:4];pred/=np.linalg.norm(pred,axis=-1,keepdims=True).clip(1e-6)
    assert np.allclose(phase[1:,:2],pred,atol=2e-5),(row['replay_row_label'],float(abs(phase[1:,:2]-pred).max()))
   bottoms=[]
   for g in row['rotation_curriculum']['nonleg_support']:
    body=pose[:,row['names'].index(g['body'])]
    bottoms.append((body[:,:3]+Rotation.from_quat(body[:,3:7]).apply(g['point']))[:,2]-g['radius'])
   minimum=np.min(bottoms,axis=0);expected=(minimum<.15) if limp else np.zeros(len(minimum),bool);expected[0]=False
   assert np.array_equal(data[:,0]==1,expected),(row['replay_row_label'],minimum.tolist(),data[:,0].tolist())
   assert all(v is None for v in row['row_target_radii_m'].values())
   result.append(dict(motion=row['motion_name'],rotation_plus=plus,frames=len(pose)-1,failed=bool(expected[-1]),minimum_nonleg_bottom=float(minimum.min())))
 assert any(x['rotation_plus'] for x in result)
 return dict(passed=True,rows=result,phase_feedback_verified=True,actual_collider_failures_verified=True)
if __name__=='__main__':print(json.dumps(verify(sys.argv[1])))
