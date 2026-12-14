"""Verify the published thigh loss, record the resumed run, leave schedules off."""
import json, urllib.request
from pathlib import Path
import numpy as np
import operate_shared60 as o

s=o.state('getup');a=json.loads((s/'active_run.json').read_text())
v=json.loads((s/'production-verified.json').read_text())
assert v['verified'] and a['run'] in v['backup']['key']
assert v['resume']['prior_samples']==3776200704
url='http://127.0.0.1:8021/api/rollout?run=mimickit_'+a['run']
with urllib.request.urlopen(url,timeout=30) as r:d=json.load(r)
assert len(d['rows'])==20
rows=[]
for row in d['rows']:
    m=row['evaluation'];spec=m['thigh_twist_regularizer']
    angles=np.asarray(m['frame_thigh_twist_degrees'])
    loss=np.asarray(m['frame_losses']['thigh_twist_excess'])
    assert len(angles)==len(loss)==row['effective_k']+1
    raw=np.maximum(np.abs(np.deg2rad(angles))-np.pi/4,0.)**2
    np.testing.assert_allclose(loss[1:],spec['weight']*raw[1:].mean(-1),atol=2e-4,rtol=2e-4)
    if 'active_loss_terms' in m:assert 'thigh_twist_excess' in m['active_loss_terms']
    rows.append(dict(label=row['clip_name'],frames=len(loss),max_loss=float(loss.max()),max_angles=np.abs(angles).max(0).tolist()))
assert any(x['max_loss']>0 for x in rows)
with urllib.request.urlopen('http://127.0.0.1:8041/data/plugin/scalars/tags',timeout=15) as r:tags=json.load(r)
assert any('Getups60' in k and 'loss/thigh_twist_excess' in tags[k] for k in tags), list(tags)
receipt=dict(run=a['run'],step=d['step'],rows=rows,weight=spec['weight'],verified=True,url=url)
(s/'thigh-twist-replayer-verified.json').write_text(json.dumps(receipt,indent=2))
note=f'''**November 9 thigh-twist loss LIVE and verified.** Recovery `{a['run']}` resumed latest165232_final (3,776,200,704samples), local plus independent persistent SHA5654500321985089e98b4bacd17c39b62d56b0a10a637e6a88e070ae3a2d83dd. Same1024worlds, optimizer/normalizer restored; both locomotion and GPU retained. Both thighs, all normal/perturbed/plus recovery rows: mean squared axial swing-twist excess above45deg from anatomical model qpos0 neutral, measured pelvis-relative about each hip-to-knee axis. Fixed coefficient31.847506251391177, calibrated from65,536 full-batch transitions; independent repeat measured30.141% of combined physical loss. This is a calibration average, not a forced per-frame fraction; terminal payouts/phase loss excluded. Twenty-one synthetic swing/global-rotation/quaternion-sign boundary cases and exact screenshot165001/row9/frame26 pass (R58.8568deg,L26.4062deg). Full1024 two-update final validation finite with exact per-step loss checks. Actual production advances; latest backup independently readback; all20published replay rows independently reconstruct weighted loss from angles. Replayer8021 shows R/L axial degrees and weighted Thigh twist excess per frame; TB8041 includes loss/thigh_twist_excess. No new termination, physics, proportions, exploration or learning settings. Schedules remain PAUSED per user. Evidence getup/thigh-twist-{{spec,example,tests,calibration,batch-calibration,validation,replayer-verified}}.json; production-verified.json.\n\n'''
for filename in ('TrainingJournal.md','Docs/Shared60Training.md'):
    p=o.ROOT/filename;text=p.read_text(encoding='utf-8');i=text.index('\n')+1
    p.write_text(text[:i]+'\n'+note+text[i:].lstrip('\n'),encoding='utf-8')
print(json.dumps(dict(run=a['run'],iteration=v['status']['iteration'],replay_step=d['step'],rows=20,verified=True)))
