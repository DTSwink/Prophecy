"""Recompute credit assignment from existing frozen trajectories; no simulation."""
import sys,json
from pathlib import Path
import numpy as np

def main(d):
 with np.load(d/'frozen-diagnostic.npz') as f:z={k:f[k] for k in ['reward','done','value','next_value','target_value','age','motion','cohort']}
 r,done,v,nv=[z[k] for k in ['reward','done','value','next_value']];nv=nv.copy();nv[done==1]=0
 T,N=r.shape;mc=np.full_like(r,np.nan);start_records=[]
 for w in range(N):
  start=0
  for t in range(T):
   if done[t,w]==0:continue
   if done[t,w]==1:
    ret=0.
    for s in range(t,start-1,-1):ret=float(r[s,w])+.99*ret;mc[s,w]=ret
    if z['motion'][start,w] in (4,5) and z['cohort'][start,w]>=2:start_records.append((start,w,t))
   start=t+1
 early=np.isfinite(mc)&np.isin(z['motion'],[4,5])&(z['cohort']>=2)&(z['age']<20)
 out={'episodes':len(start_records),'early_samples':int(early.sum()),'configs':{}}
 for horizon,lam in [(32,.95),(64,.95),(128,.95),(128,.98),(128,.99)]:
  target=np.empty_like(r)
  for begin in range(0,T,horizon):
   end=min(T,begin+horizon);target[end-1]=r[end-1]+.99*nv[end-1]
   for t in range(end-2,begin-1,-1):
    l=lam*(done[t]==0);target[t]=r[t]+.99*((1-l)*nv[t]+l*target[t+1])
  adv=target-v;realized=mc-v
  x=adv[early];y=realized[early]
  out['configs'][f'{horizon}/{lam}']=dict(correlation_with_realized_advantage=float(np.corrcoef(x,y)[0,1]),
     rmse_to_realized_advantage=float(np.sqrt(np.mean((x-y)**2))),early_adv_std=float(x.std()),realized_adv_std=float(y.std()),
     sign_agreement=float(np.mean((x>0)==(y>0))),
     episode_start_and_terminal_same_chunk_fraction=float(np.mean([t//horizon==s//horizon for s,w,t in start_records])),
     terminal_direct_weight_at90frames=float((.99*lam)**89))
  if horizon==32:out['production_target_reconstruction_max_error']=float(np.max(np.abs(target-z['target_value'])))
 (d/'credit-audit.json').write_text(json.dumps(out,indent=2));print(json.dumps(out,indent=2))

if __name__=='__main__':main(Path(sys.argv[1]))
