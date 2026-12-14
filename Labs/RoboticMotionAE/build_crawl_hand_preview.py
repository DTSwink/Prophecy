"""Lightweight FK export only: no torch, simulator, or training mutation."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='1'
import json,pickle,hashlib,xml.etree.ElementTree as ET
from pathlib import Path
import numpy as np
from scipy.spatial.transform import Rotation as R
ROOT=Path(__file__).resolve().parents[2]
P=ROOT/'Saved/MimicKitSlowLoco/package'
OUT=ROOT/'Saved/MimicKitSlowLoco/crawl-hand-blend-20261107'
OUT.mkdir(exist_ok=True)
nodes=[];geometry=[];cursor=6
def vec(e,k,default):return np.fromstring(e.get(k,default),sep=' ')
def quat(e):return R.from_quat(vec(e,'quat','1 0 0 0')[[1,2,3,0]])
def visit(e,parent):
 global cursor
 i=len(nodes);j=e.findall('joint');n=len(j)
 nodes.append(dict(name=e.get('name'),parent=parent,p=vec(e,'pos','0 0 0'),r=quat(e),start=cursor,n=n,axis=vec(j[0],'axis','0 0 1') if n==1 else None))
 if parent>=0:cursor+=n
 for g in e.findall('geom'):
  geometry.append(dict(name=g.get('name'),body=e.get('name'),body_id=i,type=g.get('type'),size=vec(g,'size','').tolist(),local_p=vec(g,'pos','0 0 0').tolist(),local_q=quat(g).as_quat().tolist()))
 for ch in e.findall('body'):visit(ch,i)
visit(ET.parse(P/'assets/uefn/humanoid_uefn.xml').find('./worldbody/body'),-1)
clips=[]
for name in ['crawl','crawl_idle']:
 path=P/'motions'/f'{name}.pkl';m=pickle.loads(path.read_bytes());frames=np.asarray(m['frames']);assert frames.shape[1]==cursor
 rows=[]
 for f in frames:
  positions=[];rotations=[]
  for i,n in enumerate(nodes):
   if i==0:p=f[:3];r=R.from_rotvec(f[3:6])
   else:
    parent=n['parent'];p=positions[parent]+rotations[parent].apply(n['p']);v=f[n['start']:n['start']+n['n']]
    r=rotations[parent]*n['r']*R.from_rotvec(v if n['n']==3 else n['axis']*v[0])
   positions.append(p);rotations.append(r)
  rows.append(dict(p=np.round(positions,8).tolist(),q=np.round([r.as_quat() for r in rotations],8).tolist()))
 delta=frames[-1,:3]-frames[0,:3];delta[2]=0
 if name=='crawl_idle':
  delta=np.asarray(clips[0]['forward']) # Same authored world heading; idle has no travel.
 elif np.linalg.norm(delta)<1e-5:
  delta=R.from_rotvec(frames[0,3:6]).apply([1,0,0]);delta[2]=0
 delta/=np.linalg.norm(delta)
 clips.append(dict(name=name,fps=float(m['fps']),rows=rows,forward=delta.tolist(),sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
(OUT/'data.json').write_text(json.dumps(dict(names=[n['name'] for n in nodes],geometry=geometry,clips=clips),separators=(',',':')))
print(json.dumps(dict(output=str(OUT),clips=[dict(name=c['name'],frames=len(c['rows']),forward=c['forward']) for c in clips])))
