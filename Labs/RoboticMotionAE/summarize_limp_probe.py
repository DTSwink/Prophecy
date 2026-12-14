"""Compact offline summaries of the frozen diagnostic. NumPy only."""
import json,sys
from pathlib import Path
import numpy as np

def summarize(d):
 with np.load(d/'frozen-diagnostic.npz') as archive:z={k:archive[k] for k in archive.files}
 meta=json.loads((d/'diagnostic-meta.json').read_text())
 m,g,code,age=[z[k] for k in ('motion','cohort','code','age')];T,N=m.shape
 out=dict(meta=meta,groups={},episodes=[])
 cap=np.array([200]*3+[50]*3+[100]*3+[70]+[50]*3+[100]*3+[70]+[50]*3+[200]*3+[150]+[90]*3+[200]*3+[150]+[90]*3)
 ratio=np.abs(z['torque'])/np.maximum(z['motor_mask']*cap[None,None],1e-9)
 for mid in [4,5,8,9]:
  for cohort in range(4):
   mask=(m==mid)&(g==cohort);begin=mask&(age<20);standing=mask&(z['head']>1.1)
   if not mask.any():continue
   kl=f'{mid}/{cohort}';v=z['value'][mask];err=z['target_value'][mask]-v
   clips=z['obs_clipped'][mask].mean(0);top=np.argsort(clips)[-12:][::-1]
   joint=slice(20,27) if mid in (4,8) else slice(27,34)
   rr=ratio[:,:,joint][standing];aa=np.abs(z['action'][:,:,joint][standing]);scale=np.array(meta['action_scale'])[joint]
   out['groups'][kl]=dict(samples=int(mask.sum()),failures=int(((z['done']==1)&mask).sum()),
       value_mean=float(v.mean()),td_error_mean=float(err.mean()),td_rmse=float(np.sqrt((err**2).mean())),
       advantage_mean=float(z['advantage'][mask].mean()),positive_advantage_fraction=float((z['advantage'][mask]>0).mean()),
       first20_advantage_mean=float(z['advantage'][begin].mean()),first20_value_mean=float(z['value'][begin].mean()),
       base_reward_mean=float((1/(1+z['loss'].sum(-1)))[mask].mean()),
       first20_loss_mean=z['loss'][begin].mean(0).tolist(),first20_strength_mean=float(z['strength'][begin].mean()),
       flag_effect_normalized_action_rms=float(z['flag_effect'][mask].mean()),
       obs_clipped_fraction=float(clips.mean()),top_clipped_channels=[dict(channel=int(i),fraction=float(clips[i]),std=meta['norm_std'][i]) for i in top if clips[i]>0],
       standing_support_cap_fraction_above95=(rr>.95).mean(0).tolist(),standing_support_cap_p95=np.quantile(rr,.95,axis=0).tolist(),
       standing_support_action_normalizer_scale_fraction=(aa>scale*.99).mean(0).tolist())
 for w in range(N):
  start=0
  for t in range(T):
   if z['done'][t,w]==0:continue
   if z['done'][t,w]==1 and m[start,w] in (4,5,8,9):
    r=z['reward'][start:t+1,w];discount=.99**np.arange(len(r));mc=float((r*discount).sum())
    out['episodes'].append(dict(motion=int(m[start,w]),cohort=int(g[start,w]),code=int(code[start,w]),ticks=t-start+1,
          value=float(z['value'][start,w]),observed_discounted_return=mc,value_error=float(z['value'][start,w])-mc,
          undiscounted_positive_reward=float((r+500*(z['done'][start:t+1,w]==1) if g[start,w]>0 else r+100*(z['done'][start:t+1,w]==1)).sum())))
   start=t+1
 out['episode_summary']={}
 for k in out['groups']:
  rows=[e for e in out['episodes'] if f"{e['motion']}/{e['cohort']}"==k]
  if rows:out['episode_summary'][k]={field:float(np.mean([r[field] for r in rows])) for field in ['ticks','value','observed_discounted_return','value_error','undiscounted_positive_reward']}|dict(n=len(rows))
 (d/'probe-summary.json').write_text(json.dumps(out,indent=2))
 print(json.dumps(dict(groups=out['groups'],episodes=out['episode_summary']),indent=2))

if __name__=='__main__':summarize(Path(sys.argv[1]))
