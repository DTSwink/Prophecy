"""Verify native JSONL evidence, rejecting missing or failed checks."""
from pathlib import Path
import json, math, statistics, sys

root=Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parents[3]/'Intermediate/PairSubstepLab'
def read(name):
    return [json.loads(line) for line in (root/name).read_text().splitlines() if line.strip()]
impacts=read('impacts-accepted.jsonl')
assert len(impacts)==36
for row in impacts:
    assert row['momentum_error']<1e-4 and row['peak_energy_ratio']<=1.00001
    if row['mode']==2:
        baseline=next(r for r in impacts if r['mode']==0 and all(r[k]==row[k] for k in ('mass','welded','restitution')))
        assert abs(row['va']-baseline['va'])<1e-5 and abs(row['vb']-baseline['vb'])<1e-5
checks=read('interaction-accepted.jsonl')
stock=read('stock-interaction.jsonl')
for reference in stock:
    if reference['kind']=='trace_digest':
        candidate=next(r for r in checks if r['kind']=='trace_digest' and all(r[k]==reference[k] for k in ('mode','boundary','toggle')))
        assert candidate['fnv64']==reference['fnv64'], 'Disabled candidate differs from installed Jolt'
assert next(r for r in checks if r['kind']=='cadence')['pass']
assert next(r for r in checks if r['kind']=='selection')['pass']
pair=next(r for r in checks if r.get('label')=='selected_pair_vs_global4')
assert all(pair[k]==0 for k in ('max_position_cm','max_velocity','max_angvel','max_angle_deg'))
normal=next(r for r in checks if r['kind']=='glancing' and r['mode']==0)
selective=next(r for r in checks if r['kind']=='glancing' and r['mode']==2)
for key in ('outside_velocity','outside_angvel'):
    assert max(abs(a-b) for a,b in zip(normal[key],selective[key]))<1e-6
assert selective['momentum_error']<1e-4
crowd=read('crowd-accepted.jsonl')
assert len(crowd)==6 and all(r['workers']==7 and r['bodies']==2300 and r['joints']==2200 for r in crowd)
means={str(mode):statistics.mean(r['mean_ms'] for r in crowd if r['mode']==mode) for mode in (0,1,2)}
for row in crowd:
    if row['mode']==2:
        base=next(r for r in crowd if r['mode']==0 and r['run']==row['run'])
        assert row['coarse_probe']==base['coarse_probe']
summary={'native_checks_pass':True,'scope':'synthetic native discrete rigid-body prototype; not Unreal gameplay acceptance',
         'mode_legend':{'0':'global one step','1':'global four steps','2':'only designated pair four steps'},
         'mean_physics_ms':means,'saving_vs_global4_percent':100*(1-means['2']/means['1']),
         'overhead_vs_global1_percent':100*(means['2']/means['0']-1),
         'max_momentum_error':max(r['momentum_error'] for r in impacts),
         'selected_pair_trace_exact':True,
         'disabled_baselines_match_installed_project_dll':True,
         'limits':['Dynamic outsiders interact at 60 Hz, not 240 Hz.',
                   'A 3-second chaotic boundary rollout diverges from uniform stepping; no visual equivalence claim.',
                   'No UE PHAT, NN, rendering, CCD, sleeping, moving kinematic or soft-body acceptance.']}
(root/'verification.json').write_text(json.dumps(summary,indent=2)+'\n')
print(json.dumps(summary,indent=2))
