import numpy as np, json
from PIL import Image
M='dnacal/data/'
def nrm(f):
    a=np.asarray(Image.open(M+'maps/'+f).convert('RGB'),np.float64)/255*2-1
    return a/np.linalg.norm(a,axis=2,keepdims=True)
base=nrm('head_normal_map.tga'); wm={k:nrm(f'head_{k}_normal_map.tga') for k in ('wm1','wm2','wm3')}
def slopes(n): return -n[...,0]/n[...,2], -n[...,1]/n[...,2]
# integrability test on base normal: curl with image rows as +y vs -y
sx,sy=slopes(base)
for sign in (1,-1):
    gy=sign*sy
    curl=np.gradient(gy,axis=1)-np.gradient(sx,axis=0)*1  # d(gy)/dcol - d(sx)/drow
    print('green sign',sign,'curl rms',np.sqrt((curl**2).mean()))
# detail energy per wm
for k,n in wm.items():
    d=np.linalg.norm(np.stack(slopes(n),-1)-np.stack(slopes(base),-1),axis=2)
    print(k,'detail slope mean',d.mean().round(4),'p99',np.percentile(d,99).round(3))
W=json.load(open('anim_weights.json'))
def mask(name): return np.asarray(Image.open(M+f'masks/{name}_msk.tga').convert('L').resize((1024,1024),Image.BILINEAR),np.float64)/255
A={k:np.zeros((1024,1024)) for k in ('wm1','wm2','wm3')}
for e,ws in W.items():
    acc={k:np.zeros((1024,1024)) for k in A}
    for key,w in ws.items():
        nm,mp=key.split('|')
        if mp in A: acc[mp]+=w*mask(nm)
    for k in A: A[k]=np.maximum(A[k],np.clip(acc[k],0,1))
tot=sum(A.values()); dom=np.max(np.stack(list(A.values())),0)
print('overlap fraction (non-dominant energy / total)', ((tot-dom).sum()/tot.sum()).round(4))
for a in ('wm1','wm2','wm3'):
    for b in ('wm1','wm2','wm3'):
        if a<b: print(a,b,'overlap', (np.minimum(A[a],A[b]).sum()/min(A[a].sum(),A[b].sum())).round(4))
np.savez_compressed('wr_A.npz',**A)
E={}
for k,n in wm.items():
    E[k]=A[k]*np.linalg.norm(np.stack(slopes(n),-1)-np.stack(slopes(base),-1),axis=2)
S=sum(E.values()); Mx=np.max(np.stack(list(E.values())),0)
print('detail-energy conflict fraction', ((S-Mx).sum()/S.sum()).round(4))
for grp in (('wm1','wm3'),('wm1','wm2'),('wm2','wm3')):
    S=E[grp[0]]+E[grp[1]]; Mx=np.maximum(E[grp[0]],E[grp[1]])
    print(grp,'conflict', ((S-Mx).sum()/S.sum()).round(4), 'share of all energy', ((S-Mx).sum()/sum(E.values()).sum()).round(4))
