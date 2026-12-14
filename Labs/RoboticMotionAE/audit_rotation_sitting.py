"""Read-only CPU diagnosis of saved sitting rollout and its policy snapshot."""
import os,sys,json,zipfile,io,xml.etree.ElementTree as ET
from pathlib import Path
os.environ['OMP_NUM_THREADS']='1';os.environ['PYGLET_HEADLESS']='true'
ROOT=Path(__file__).resolve().parents[2];P=ROOT/'Saved/MimicKitSlowLoco/package';D=P.parent/'sitting-stall-20261110'
sys.path[:0]=[str(P/'pipeline'),str(P/'MimicKit/mimickit')]
import numpy as np,torch,yaml,gymnasium.spaces as spaces
from scipy.spatial.transform import Rotation as R
from learning.ppo_model import PPOModel
from learning.nets import net_builder
from types import SimpleNamespace
def build_net(inputs,activation):
 size=sum(int(np.prod(v.shape)) for v in inputs.values());layers=[]
 for width in (1024,1024,512):layers.extend((torch.nn.Linear(size,width),activation()));size=width
 return torch.nn.Sequential(*layers),{}
net_builder.fc_1024_1024_512=SimpleNamespace(build_net=build_net)
class ProgressModel(PPOModel):
 def __init__(self,config,env):
  super().__init__(config,env);self._phase_out=torch.nn.Linear(512,2)
 def _build_critic_input_dict(self,env):return {'obs':SimpleNamespace(shape=(169,))}
 def eval_phase(self,obs):return torch.nn.functional.normalize(self._phase_out(self._actor_layers(obs)),dim=-1,eps=1e-6)
from envs.char_env import compute_char_obs
torch.set_num_threads(1)
with zipfile.ZipFile(D/'checkpoint_0078327.zip') as z:
 state=torch.load(io.BytesIO(z.read('model.pt')),map_location='cpu',weights_only=True)
 ac=yaml.safe_load(z.read('agent_config.yaml'));ec=yaml.safe_load(z.read('env_config.yaml'))
 raw=(D/'exact-replay.npz').read_bytes()
 bounds=json.loads(z.read('velocity_command_bounds.json'))
a=np.load(io.BytesIO(raw),allow_pickle=False);meta=json.loads(str(a['metadata']))
i=next(i for i,r in enumerate(meta['replay_rows']) if r['motion_name']=='sitting');row=meta['replay_rows'][i];suf='' if i==0 else '_'+str(i)
pose=a['pose'+suf].astype(np.float64);vel=a['world_velocities'+suf].astype(np.float64);loss=a['loss_terms'+suf];data=a['data'+suf]
nodes=list(ET.parse(P/'assets/uefn/humanoid_uefn.xml').getroot().find('worldbody').iter('body'));names=[n.get('name') for n in nodes]
limits=json.loads((P/'assets/uefn/limits.json').read_text());props=json.loads((P/'assets/uefn/physics.json').read_text())['bodies']
parents=[-1]+[names.index(next(j['parent'] for j in limits['joints'] if j['body']==n)) for n in names[1:]]
local=[R.from_quat(np.roll(np.fromstring(n.get('quat','1 0 0 0'),sep=' '),-1)) for n in nodes]
keys=[names.index(n) for n in ec['key_bodies']];n=len(pose);joints=[];dvel=[]
rot=[R.from_quat(pose[:,j,3:7]) for j in range(15)]
for j in range(1,15):
 joints.append((local[j].inv()*rot[parents[j]].inv()*rot[j]).as_quat())
 w=rot[j].inv().apply(vel[:,j,3:6]-vel[:,parents[j],3:6])
 dvel.append(w if len(nodes[j].findall('joint'))==3 else w[:,2:3])
t=lambda x:torch.tensor(np.asarray(x),dtype=torch.float32)
rootv=vel[:,0,:3]+np.cross(vel[:,0,3:6],rot[0].apply(np.broadcast_to(props['pelvis']['com'],(n,3))))
physical=compute_char_obs(t(pose[:,0,:3]),t(pose[:,0,3:7]),t(rootv),t(vel[:,0,3:6]),t(np.stack(joints,1)),t(np.concatenate(dvel,1)),t(pose[:,keys,:3]),True,True)
tail=np.zeros((n,14));tail[:,7]=1;tail[:,8:12]=1;tail[:,12:]=np.asarray(row['frame_phase'])[:,:2]
obs=torch.cat((physical,t(tail)),-1)
class Space:
 def get_obs_space(self):return spaces.Box(-np.inf,np.inf,(160,),dtype=np.float32)
 def get_action_space(self):return spaces.Box(-np.inf,np.inf,(34,),dtype=np.float32)
model=ProgressModel(ac['model'],Space());model.load_state_dict({k[7:]:v for k,v in state.items() if k.startswith('_model.')});model.eval()
x=(obs-state['_obs_norm._mean'])/state['_obs_norm._std']
with torch.no_grad():
 dist=model.eval_actor(x.clamp(-10,10));actions=dist.mode*state['_a_norm._std']+state['_a_norm._mean'];pred=model.eval_phase(x.clamp(-10,10))
assert np.allclose(data[1:,2],1/(1+loss[1:,:4].sum(-1)),rtol=1e-5)
report=dict(iteration=meta['iteration'],row=i,label=row['replay_row_label'],initialization=row['initialization_type'],all_motors_enabled=not row['disabled_limbs'],
 phase_prediction_reconstruction_max_error=float(abs(pred.numpy()-np.asarray(row['frame_phase'])[:,2:4]).max()),
 observation_clipped_fraction=float((x.abs()>10).float().mean()),clipped_channels=torch.where((x.abs()>10).any(0))[0].tolist(),
 checkpoint_phase_supervision_weight=ac['auto_phase_weight'],normalizer_samples=ac['normalizer_samples'],
 timestep285=dict(losses=dict(zip(row['loss_term_names'],loss[285].tolist())),reward=float(data[285,2]),target_origin_velocity_max=float(abs(vel[285,:,6:9]).max()),target_angular_velocity_max=float(abs(vel[285,:,9:12]).max())),windows=[])
for start,end in [(1,30),(31,90),(91,180),(181,300)]:
 sl=slice(start,end+1);L=loss[sl,:4];posecost=L[:,0]+L[:,2];vcost=L[:,1]+L[:,3]
 report['windows'].append(dict(ticks=[start,end],mean_pose_cost=float(posecost.mean()),mean_velocity_cost=float(vcost.mean()),mean_reward=float(data[sl,2].mean()),
  reward_same_states_old_velocity_weights=float((1/(1+posecost+vcost/10)).mean()),mean_body_speed_m_s=float(np.linalg.norm(vel[sl,:,:3],axis=-1).mean()),
  action_rms_rad_s=float(actions[sl].square().mean().sqrt()),mean_action_abs_rad_s=float(actions[sl].abs().mean()),max_action_abs_rad_s=float(actions[sl].abs().max())))
L=float(loss[285,:4].sum());report['reward_compression']=dict(current=1/(1+L),pose_error_10percent_better=1/(1+.9*L),pose_error_halved=1/(1+.5*L),one_cost_point_improvement=1/(L)-1/(1+L),one_cost_point_improvement_near_perfect=.5)
report['same_states_old_velocity_weights_is_not_a_rollout']=True
report['late_clipped_channels']=torch.where((x[180:].abs()>10).any(0))[0].tolist()
report['clipped_values_at285']={str(j):float(x[285,j]) for j in report['late_clipped_channels']}
report['physical_action_noise_rad_s']=dict(mean=float((state['_a_norm._std']*.05).mean()),minimum=float((state['_a_norm._std']*.05).min()),maximum=float((state['_a_norm._std']*.05).max()))
(D/'audit.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
