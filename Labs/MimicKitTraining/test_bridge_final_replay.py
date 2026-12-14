"""Regression: a trainer failure must not truncate its three-chunk final replay."""
import base64,gzip,io,json,sys,tempfile,time
from pathlib import Path
import bridge

def run():
 root=Path(__file__).resolve().parents[2]
 name='20261109_063318_loco60_full_footcontact_2048'
 body=(bridge.STEPPER/'training/runs'/('mimickit_'+name)/'replay.npz').read_bytes()
 messages=[]
 for off in range(0,len(body),2097152):
  part=body[off:off+2097152]
  items={'replay.npz':dict(offset=off,data=base64.b64encode(part).decode(),complete=off+len(part)==len(body),version=[1,len(body)])}
  if off==0:
   failed=json.dumps(dict(reason='Synthetic startup failure')).encode()
   items['failure.json']=dict(offset=0,data=base64.b64encode(failed).decode(),complete=True,version=[1,len(failed)])
  messages.append(base64.b64encode(gzip.compress(json.dumps(items).encode())).decode()+'\n')
 with tempfile.TemporaryDirectory() as folder:
  work=Path(folder);state=work/'state';state.mkdir()
  (state/'geometry.json').write_bytes((root/'Saved/MimicKitShared60/loco/geometry.json').read_bytes())
  bridge.STEPPER=work;bridge.cloud.OUT=state
  bridge.cloud.state=lambda:dict(connection={},pod_id='test',created_unix=time.time(),max_initial_runtime_seconds=60)
  bridge.cloud.rp.ssh_base=lambda _:['ssh']
  class Client:
   def __init__(self,*a,**kw):self.stdin=io.StringIO();self.stdout=io.StringIO(''.join(messages))
  bridge.subprocess.Popen=Client;bridge.stop_child_tree=lambda _:None
  bridge.is_current_run=lambda *a:True
  def unexpected_sleep(*a):raise AssertionError('Final chunks must drain immediately')
  bridge.time.sleep=unexpected_sleep
  sys.argv=['bridge.py','--name',name]
  bridge.main()
  local=work/'training/runs'/('mimickit_'+name)
  assert (local/'replay.npz').read_bytes()==body
  assert not (local/'replay.part').exists()
  payload=json.loads((local/'debug/last_batch_rollout.json').read_text())
  assert len(payload['rows'])==20
  status=json.loads((state/(name+'-bridge-status.json')).read_text())
  assert status['finished'] and status['last_replay_unix']
  print('PASS: failure plus three chunks published all20locomotion rows')

if __name__=='__main__':run()
