import numpy as np, time, sys
sys.path.insert(0,'.')
from rl import evaluate
d=dict(np.load('ada_head_lod0.npz'))
names=list(d['raw_names'])
def raw(**kw):
    x=np.zeros(len(names))
    for k,v in kw.items(): x[names.index('CTRL_expressions.'+k)]=v
    return x
t=time.time(); P0=evaluate(d,raw()); print('neutral max err', np.abs(P0-d['V']).max(), time.time()-t)
tests={'jawOpen':raw(jawOpen=1),'blinkL':raw(eyeBlinkL=1),'smile':raw(mouthCornerPullL=1,mouthCornerPullR=1,eyeCheekRaiseL=.6,eyeCheekRaiseR=.6)}
out={'neutral':P0}
for k,x in tests.items():
    P=evaluate(d,x); dd=np.linalg.norm(P-P0,axis=1); print(k,'max disp cm',dd.max().round(3),'moved verts',(dd>0.01).sum()); out[k]=P
np.savez('test_poses.npz',**out)
