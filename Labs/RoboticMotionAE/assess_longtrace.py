"""Read-only remote summary for the two-hour long-trace decision. No ML locally."""
import json
import deploy_longtrace as h


def main():
    old=json.loads((h.D/'previous-run.json').read_text())['run']
    new=json.loads((h.D/'launched-run.json').read_text())['run']
    code='''import json,statistics,time
from pathlib import Path
r=Path('/workspace/mimickit_trial/runs');out={}
for label,name in RUNS.items():
 p=r/name
 reports=[json.loads(x) for x in (p/'adaptive_rows.jsonl').read_text().splitlines() if x.strip()]
 end=reports[-1]['updated_unix'];reports=[x for x in reports if x['updated_unix']>=end-7200]
 groups={}
 for window,rows in [('first30',[x for x in reports if x['updated_unix']<=reports[0]['updated_unix']+1800]),('last30',[x for x in reports if x['updated_unix']>=end-1800])]:
  values={}
  for report in rows:
   for task in report['tasks']:
    key=(task['motion'],task['cohort'],task['code'])
    values.setdefault(key,[]).append(task)
  groups[window]=[dict(task=list(k),**{f:statistics.mean(t[f] for t in v) for f in ['failure','survival','tracking_cost','rows']}) for k,v in values.items()]
 out[label]=dict(run=name,report_count=len(reports),window_seconds=end-reports[0]['updated_unix'],windows=groups,status=json.loads((p/'status.json').read_text()),budget=json.loads((p/'evaluation_budget.json').read_text()),failure=json.loads((p/'failure.json').read_text()) if (p/'failure.json').exists() else None)
print(json.dumps(out))
'''.replace('RUNS',repr(dict(before=old,after=new)))
    result=json.loads(h.remote(code));h.d.write(h.D/'two-hour-summary.json',result)
    for label,data in result.items():
        print(label,data['run'],data['report_count'],round(data['window_seconds']/60,1),'minutes')
        for row in data['windows']['last30']:
            if row['task'][0].startswith('limp'):
                print(row['task'],'failure',round(row['failure'],3),'survival',round(row['survival'],3))


if __name__=='__main__':main()
