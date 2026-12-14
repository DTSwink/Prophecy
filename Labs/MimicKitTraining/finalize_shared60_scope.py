"""Record verified production and local viewer evidence without touching trainers."""
import json,urllib.request,collections
from pathlib import Path
import operate_shared60 as o
verified={}
for k in ('loco','getup'):
 a=json.loads((o.state(k)/'active_run.json').read_text())
 v=json.loads((o.state(k)/'production-verified.json').read_text())
 assert a['run'] in v['backup']['key'] and v['verified']
 d=json.load(urllib.request.urlopen('http://127.0.0.1:8021/api/rollout?run=mimickit_'+a['run'],timeout=20))
 assert len(d['rows'])==20
 names=[r['clip_name'] for r in d['rows']]
 if k=='loco':
  for family in ('walk','run','idle'):assert any(family in n.lower() for n in names),(family,names)
 receipt=dict(run=a['run'],step=d['step'],rows=20,clips=dict(collections.Counter(names)))
 o.save(k,'replayer-verified.json',receipt);verified[k]=dict(active=a,production=v,replayer=receipt)
 print(k,a['run'],'iteration',v['status']['iteration'],'replay',d['step'])
with urllib.request.urlopen('http://127.0.0.1:8041/data/plugin/scalars/tags',timeout=10) as response:tags=json.load(response)
assert any('Locomotion60' in n for n in tags) and any('Getups60' in n for n in tags)
o.save('loco','tensorboard-verified.json',dict(url='http://127.0.0.1:8041/',runs=list(tags)))
l=verified['loco']['active']['run'];g=verified['getup']['active']['run']
note=f'''**November9 shared60 correction COMPLETE — both production trainers verified.** Full locomotion `{l}` resumes latest334564_final (local/S3 verified), all50 walk/run/idle motions, original perturbation and pushed-idle setup. Actual2048allocation:554normal moving,1291perturbed moving,103normal idle including pushed-minus,100perturbed idle. Foot-foot failure stays firsttick6; counters include it without adding a reward penalty. Full60Hz perturbations exposed nonfinite native direct-motor physics by tick3 (also without dispatch and with safe solref). Same recovery-proven original-gain bounded implicit motor integration plus safe solref passed20full2048discarded updates/1,310,720transitions and graph/eager done parity. Native contacts/limits, caps,60Hz/30Hz retained; no added damping/inertia/substeps/clipping. Recovery `{g}` resumes latest162500_final; from tick1 lateral angle/ankle separation above BOTH init and authored+5% fails; tick15 absolute cap remains. Both advancing with restored optimizers/normalizers and independent S3 backup readback. Replayer8021 now20rows each; full-loco walk/run/idle coverage HTTP-verified. TB8041 contains both current runs;8040 is the obsolete RunLR test dashboard. Five-minute monitor remains active; sharedagvm1bwopoo431 retained, unrelated slow-loco untouched. No new Jolt transfer claim. [Details](Docs/Shared60Training.md).\n\n'''
f=o.ROOT/'TrainingJournal.md';text=f.read_text(encoding='utf-8');marker='# Standalone training journal\n\n';assert marker in text;f.write_text(text.replace(marker,marker+note,1),encoding='utf-8')
topic=f'''## Current verified runs after the scope correction

- Locomotion: `{l}`,2048worlds, latest334564_final pinned locally and on S3.
- Recovery: `{g}`,1024worlds, latest162500_final pinned locally and on S3.
- Both train at60Hz physics/30Hz policy on retainedagvm1bwopoo431 ($0.28/hour total).
- Full locomotion is50clips, NOT RunLR-only. Actual allocation:554normal moving,
  1291perturbed moving,103normal idle (includes61pushed-minus),100perturbed idle.
  Original config idle_row_fraction=.07 and idle cohort minimums are preserved;
  actual idle total203 due those existing minimums. Moving walk/run weights50/50.
- Native direct-motor full perturbation fails by tick3 with or without optional
  dispatch, including safe solref. Full batch uses the same bounded implicit
  motor integration as recovery, original gains/caps, positive safe solref.
  Native contacts and spherical limits retained; no added damping/inertia,
  extra physics steps, velocity clipping or invalid-row masking.
-20full2048discarded PPOupdates passed finite states/rewards/weights and exact
  eager-versus-graphed done outputs.2full1024guard updates and10boundary cases
  passed. Actual recovery done-method test checks single100penalty, failure over
  success bonus, early baseline equality/narrowing, nonrecovery exclusion.
- Production optimizers/normalizers restored; advancing iterations, independent
  S3 readback and20-row local replays each verified. Both appear inTB8041.
  Old8040 is RunLR-only history; retained, not the active training dashboard.
- Foot-foot failure tick6 retains no new reward penalty; full-batch episode and
  failure counters count newly added failures once. Recovery new early rule is
  additive to existing tick15 caps and uses existing failure cost/success priority.
- Monitoring remains the same five-minute automation and current active_run files.
  Diagnostics are informative except truly nonfinite physics/learning or storage
  overflow; such failures are not discarded to keep a bad run superficially alive.
  No new Jolt compatibility evidence has been claimed.

Receipts under Saved/MimicKitShared60/{{loco,getup}}: plan.json,
production-verified.json, preflight.json, replayer-verified.json. All source
overlays retained by SHA filename and independent persistent readback. Helpers:
prepare_shared60_scope_fix.py, prepare_loco60_bounded_motors.py,
deploy_shared60_scope.py, test_initial_spread_terminal.py.

'''
f=o.ROOT/'Docs/Shared60Training.md';text=f.read_text(encoding='utf-8');marker='# Shared 60 Hz locomotion and recovery training\n\n';f.write_text(text.replace(marker,marker+topic,1),encoding='utf-8')
