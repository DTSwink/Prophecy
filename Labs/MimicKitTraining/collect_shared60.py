import json
from pathlib import Path
import operate_shared60 as o
files=['preflight.log','standard-solref.log','instability-model.mjb','instability-start.npz','cpu-instability-diagnosis.json']
dest=o.state('getup')/'diagnosis';dest.mkdir(exist_ok=True)
import subprocess
conn=o.cloud.state()['connection'];ssh=o.cloud.rp.ssh_base(conn)
for name in files:
 remote='/workspace/mimickit_getup60/'+name
 with (dest/name).open('wb') as stream:
  result=subprocess.run(ssh+['cat',remote],stdout=stream,stderr=subprocess.PIPE,timeout=40)
  assert result.returncode==0,result.stderr.decode()[-300:]
report=json.loads((dest/'cpu-instability-diagnosis.json').read_text())
print(json.dumps([{ 'variant':r['variant'],'failed':sum(x['unstable'] for x in r['rows']),'tested':len(r['rows']),'max_speed':max(x['peak_speed'] for x in r['rows']) } for r in report]))
