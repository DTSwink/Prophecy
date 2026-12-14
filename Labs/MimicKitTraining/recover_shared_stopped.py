import io,json,zipfile,tempfile,time
from pathlib import Path
import operate_shared60 as o
from bridge import publish_rollout
from replay import convert
from tensorboard.summary.writer.event_file_writer import EventFileWriter
from tensorboard.compat.proto.event_pb2 import Event
from tensorboard.compat.proto.summary_pb2 import Summary
class RemoteZip(io.RawIOBase):
 def __init__(self,c,key,size):self.c,self.key,self.size,self.pos=c,key,size,0
 def seekable(self):return True
 def readable(self):return True
 def tell(self):return self.pos
 def seek(self,n,w=0):self.pos=n if w==0 else self.pos+n if w==1 else self.size+n;return self.pos
 def read(self,n=-1):
  end=self.size if n<0 else min(self.size,self.pos+n)
  if end<=self.pos:return b''
  s=self.c.get_object(Bucket=o.cloud.rp.VOLUME_ID,Key=self.key,Range=f'bytes={self.pos}-{end-1}')['Body']
  try:b=s.read()
  finally:s.close()
  assert len(b)==end-self.pos;self.pos=end;return b
c=o.cloud.s3()
for kind in ['loco','getup']:
 a=json.loads((o.state(kind)/'active_run.json').read_text());name=a['run'];run='mimickit_'+name
 local=Path('C:/Users/singerie/Documents/Cursor/stepper/training/runs')/run;debug=local/'debug'
 existing=[int(p.stem.split('_')[-1]) for p in debug.glob('rollout_step_*.json')]
 last=max(existing,default=0);geom=json.loads((o.state(kind)/'geometry.json').read_text())
 items=[]
 for page in c.get_paginator('list_objects_v2').paginate(Bucket=o.cloud.rp.VOLUME_ID,Prefix='mimickit/pipeline_20261014/runs/'+name+'/checkpoint_'):
  items.extend(page.get('Contents',[]))
 items.sort(key=lambda x:x['Key']);writer=EventFileWriter(str(local));records=[]
 try:
  for item in items:
   iteration=int(Path(item['Key']).name.split('_')[1].split('.')[0])
   if iteration<=last:continue
   with zipfile.ZipFile(RemoteZip(c,item['Key'],item['Size'])) as z:
    raw=z.read('replay.npz');evaluation=json.loads(z.read('evaluation.json'))
   with tempfile.TemporaryDirectory() as tmp:
    p=Path(tmp)/'replay.npz';p.write_bytes(raw);payload=convert(p,geom,run)
   publish_rollout(debug,payload)
   (local/'replay.npz').write_bytes(raw);(local/'evaluation.json').write_text(json.dumps(evaluation))
   m=evaluation['replay'];step=m['samples'];wall=m['generated_unix']
   for tag,value in {'episode/test_seconds':evaluation['mean_ep_len']/30,'reward/test':evaluation['mean_return']}.items():
    writer.add_event(Event(wall_time=wall,step=step,summary=Summary(value=[Summary.Value(tag=tag,simple_value=value)])))
   records.append(dict(checkpoint=iteration,replay=payload['step'],samples=step));print(kind,iteration,'recovered',flush=True)
  writer.flush()
 finally:writer.close()
 (debug/'training.active.json').unlink(missing_ok=True)
 o.save(kind,'stopped-history-recovered.json',dict(records=records,training_event_gap_remaining=True,pod_restarted=False))
