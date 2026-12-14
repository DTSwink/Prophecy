"""Read-only frozen-policy Jolt transfer. Never touches the live trainer."""
from pathlib import Path
import os, sys, json, hashlib, zipfile, subprocess, shutil, tempfile, io, argparse
ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'Saved/MimicKitRunLR60/jolt60'
PACKAGE=ROOT/'Saved/MimicKitRunLR60/package'
OUT.mkdir(exist_ok=True)

def prepare():
 import operate_runlr60 as op
 run=json.loads((op.OUT/'active_run.json').read_text())['run']
 status=json.loads(op.remote(f"from pathlib import Path;print(Path('{op.R}/runs/{run}/status.json').read_text())"))
 receipt=json.loads(op.remote(f"from pathlib import Path;print(Path('{op.R}/runs/{run}/backup_status.json').read_text())"))
 path=OUT/Path(receipt['key']).name
 op.cloud.s3().download_file(op.cloud.rp.VOLUME_ID,receipt['key'],str(path))
 assert hashlib.sha256(path.read_bytes()).hexdigest()==receipt['sha256']
 with zipfile.ZipFile(path) as z: assert z.testzip() is None
 (OUT/'checkpoint.json').write_text(json.dumps(dict(receipt,local=str(path),training_before=status),indent=2))
 # Local paths only; the running package is never edited.
 prep=OUT/'prepared';prep.mkdir(exist_ok=True)
 for p in (PACKAGE/'prepared').iterdir():
  if p.suffix in ('.yaml','.json'):
   t=p.read_text().replace('/workspace/mimickit_trial/prepared',prep.as_posix()).replace('/workspace/mimickit_trial',PACKAGE.as_posix())
   (prep/p.name).write_text(t)
 print(json.dumps(dict(checkpoint=str(path),sha256=receipt['sha256'],iteration=status['iteration'])),flush=True)

def build():
 import yaml
 # Reuse the reviewed physical rig generator with the actual current assets/caps.
 t=(ROOT/'Labs/MimicKitTransfer/generate.py').read_text().split("cpp=(ROOT/")[0]
 t=t.replace("OUT=ROOT/'Saved/MimicKitTransfer'",'OUT=Path('+repr(str(OUT))+')')
 t=t.replace("ASSET=OUT/'source/assets/uefn'",'ASSET=Path('+repr(str(PACKAGE/'assets/uefn'))+')')
 scope={'__file__':str(ROOT/'Labs/MimicKitTransfer/generate.py')};exec(compile(t,'frozen rig','exec'),scope)
 caps=yaml.safe_load((PACKAGE/'prepared/engine_config.yaml').read_text())['uefn_motor_torque_caps_nm']
 values=[]
 for node in scope['nodes'][1:]:
  n=node.get('name');default=max(abs(scope['vals'](node.find('joint').get('actuatorfrcrange'))));ball=len(node.findall('joint'))==3
  values.append([caps.get(f'{n}:{a}' if ball else n,default) for a in range(3)])
 header=OUT/'jolt-rig-generated.h'
 header.write_text(header.read_text()+'\nstatic const float kTorqueCaps[][3]={'+','.join('{'+','.join(scope['num'](v) for v in row)+'}' for row in values)+'};\n')
 base=ROOT/'Saved/Diagnostics/RobotLocomotion20261026/transfer-audit/point/fixture.cpp'
 text=base.read_text()
 start=text.index('    void Step(const std::vector<float>& actions)');end=text.index('    void Print()',start)
 part=text[start:end]
 part=part.replace('std::fill(groundImpulse.begin(),groundImpulse.end(),0.0);','const float dt=1.f/60; std::fill(groundImpulse.begin(),groundImpulse.end(),0.0);')
 part=part.replace('substep<(std::getenv("TRANSFER_SUBSTEPS")?std::atoi(std::getenv("TRANSFER_SUBSTEPS")):8)','substep<2')
 part=part.replace('9.81f/240','9.81f*dt').replace('GetLinearDamping()/240','GetLinearDamping()*dt').replace('physics.Update(1.f/240,','physics.Update(dt,').replace('*240.f/kTorqueCaps','/dt/kTorqueCaps')
 assert '240' not in part and 'substep<2' in part and 'physics.Update(dt,1,' in part
 part=part.replace('physics.Update(dt,1,','physics.Update(dt,1,')
 text=text[:start]+part+text[end:]
 text=text.replace('std::cout<<"{\\"rig_sha256', 'std::cout<<"{\\"physics_hz\\":60,\\"physics_steps_per_policy\\":2,\\"rig_sha256',1)
 (OUT/'fixture.cpp').write_text(text)
 install=ROOT/'Intermediate/JoltMigration/Install/Development'
 args=['/nologo','/std:c++20','/O2','/MD','/EHsc','/GR-','/fp:precise','/DJPH_SHARED_LIBRARY','/DJPH_DOUBLE_PRECISION','/DJPH_OBJECT_STREAM','/DJPH_ENABLE_ASSERTS','/I'+str(ROOT/'Intermediate/JoltMigration/Upstream'),str(OUT/'fixture.cpp'),'/Fo'+str(OUT/'fixture.obj'),'/Fe'+str(OUT/'fixture.exe'),'/link',str(install/'lib/ProphecyJolt_5_6_Development.lib')]
 q=lambda s:"'"+s.replace("'","''")+"'"
 script="$ErrorActionPreference='Stop'\n& 'C:/Program Files/Microsoft Visual Studio/2022/Community/Common7/Tools/Launch-VsDevShell.ps1' -SkipAutomaticLocation -Arch amd64 -HostArch amd64\n& cl.exe "+' '.join(map(q,args))+"\nif($LASTEXITCODE -ne 0){throw 'Jolt60 test build failed'}\n"
 (OUT/'build.ps1').write_text(script)
 subprocess.run(['pwsh','-NoProfile','-File',str(OUT/'build.ps1')],check=True)
 dll=install/'bin/ProphecyJolt_5_6_Development.dll'
 (OUT/'build.json').write_text(json.dumps(dict(base=str(base),base_sha256=hashlib.sha256(base.read_bytes()).hexdigest(),source_sha256=hashlib.sha256(text.encode()).hexdigest(),dll=str(dll),dll_sha256=hashlib.sha256(dll.read_bytes()).hexdigest(),physics_hz=60,policy_hz=30,steps=2,torque_caps=values),indent=2))

def export():
 import numpy as np,torch,yaml,gymnasium.spaces as spaces,onnxruntime as ort
 sys.path[:0]=[str(PACKAGE/'pipeline'),str(PACKAGE/'MimicKit/mimickit')]
 text=(PACKAGE/'pipeline/omni_policy.py').read_text().split('\nclass OmniPPOAgent(')[0].replace('from learning.ppo_agent import PPOAgent','')
 ns={};exec(compile(text,'frozen policy definition','exec'),ns)
 torch.set_num_threads(1)
 cp=json.loads((OUT/'checkpoint.json').read_text())
 with zipfile.ZipFile(cp['local']) as z:
  saved=torch.load(io.BytesIO(z.read('model.pt')),map_location='cpu',weights_only=True)
  ac=yaml.safe_load(z.read('agent_config.yaml'));bounds=json.loads(z.read('velocity_command_bounds.json'))
 class Spaces:
  def get_obs_space(self):return spaces.Box(-np.inf,np.inf,(154,),dtype=np.float32)
  def get_action_space(self):return spaces.Box(-np.inf,np.inf,(34,),dtype=np.float32)
 model=ns['OmniPPOModel'](ac['model'],Spaces()).eval()
 model.load_state_dict({k[7:]:v for k,v in saved.items() if k.startswith('_model.')})
 class Actor(torch.nn.Module):
  def __init__(self):
   super().__init__();self.layers=model._actor_layers;self.motor=model._action_dist._mean_net;self.phase=model._phase_out
   for name,key in [('obs_mean','_obs_norm._mean'),('obs_std','_obs_norm._std'),('action_mean','_a_norm._mean'),('action_std','_a_norm._std')]:self.register_buffer(name,saved[key])
   self.register_buffer('bounds',torch.tensor(bounds['command_bound_rad_s'],dtype=torch.float32))
  def forward(self,obs):
   hidden=self.layers(((obs-self.obs_mean)/self.obs_std).clamp(-10,10))
   return (self.motor(hidden)*self.action_std+self.action_mean).clamp(-self.bounds,self.bounds),torch.nn.functional.normalize(self.phase(hidden),dim=-1,eps=1e-6)
 wrapper=Actor().eval();path=OUT/'runlr60_330139.onnx'
 torch.onnx.export(wrapper,torch.zeros(1,154),str(path),opset_version=17,dynamo=False,input_names=['observations'],output_names=['joint_velocity_rad_s','next_phase'],dynamic_axes={k:{0:'batch'} for k in ['observations','joint_velocity_rad_s','next_phase']})
 opt=ort.SessionOptions();opt.intra_op_num_threads=opt.inter_op_num_threads=1
 session=ort.InferenceSession(str(path),sess_options=opt,providers=['CPUExecutionProvider'])
 torch.manual_seed(20261109);inputs=saved['_obs_norm._mean']+torch.randn(256,154)*saved['_obs_norm._std']*2
 with torch.no_grad():expected=wrapper(inputs)
 actual=session.run(None,{'observations':inputs.numpy()});errors=[]
 for i,(a,b) in enumerate(zip(actual,expected)):
  # Synthetic two-sigma inputs include heavily saturated OOD commands. Allow
  # <0.001 rad/s FP32 GEMM drift (0.057 deg/s), not any changed action scaling.
  np.testing.assert_allclose(a,b.numpy(),atol=1e-3 if i==0 else 3e-5,rtol=3e-5);errors.append(float(np.max(abs(a-b.numpy()))))
 (OUT/'export.json').write_text(json.dumps(dict(file=str(path),sha256=hashlib.sha256(path.read_bytes()).hexdigest(),checkpoint_sha256=cp['sha256'],tested_vectors=256,max_errors=errors,command_bounds=bounds['command_bound_rad_s'],installed=False,note='Preserves checkpoint per-axis action bounds; old PreparePolicies hardcoded 2*pi is unsuitable for this newer checkpoint.'),indent=2))
 print(json.dumps(dict(export=str(path),max_errors=errors)),flush=True)

def evaluate(backend='jolt',cases=64,gameplay=False,edges=False):
 for p in (PACKAGE/'prepared').iterdir():
  if p.is_file() and p.suffix not in ('.json','.yaml') and not (OUT/'prepared'/p.name).exists():shutil.copy2(p,OUT/'prepared'/p.name)
 # Reuse the previously verified CPU reset/kinematics adapter, importing the
 # CURRENT frozen source. No optimizer, CUDA context or cloud process is created.
 code=(ROOT/'Labs/MimicKitIdleLive/simulation.py').read_text().split('class IdleEnv(')[0]
 code=code.replace("SOURCE=SNAPSHOT/'source'",'SOURCE=Path('+repr(str(PACKAGE))+')')
 code=code.replace('configure_native_model(m,meta)','configure_native_model(m,meta,self.config["sim_freq"])')
 code=code.replace('for _ in range(8):','for _ in range(self._sim_steps):')
 ns={'__file__':str(ROOT/'Labs/MimicKitIdleLive/simulation.py')};exec(compile(code,'verified CPU adapter','exec'),ns)
 np,torch,wp,yaml,R=[ns[k] for k in ('np','torch','wp','yaml','R')]
 from perturbed_omni import PerturbedOmniEnv
 from omni_policy import OmniPPOModel
 from envs.base_env import EnvMode
 from util import torch_util as q
 class Cpu(ns['CpuEngine']):
  def _build_solver(self):
   super()._build_solver()
   if self.config.get('uefn_preserve_solref_stiffness'):
    for refs in (self._solver.mj_model.geom_solref,self._solver.mj_model.jnt_solref):
     mask=(refs[:,0]>0)&(refs[:,1]>0);tc=refs[mask,0].copy();ratio=refs[mask,1].copy()
     refs[mask,0]=-1/(tc*tc*ratio*ratio);refs[mask,1]=-2/tc
 class Env(PerturbedOmniEnv):
  def _build_engine(self,config,*args,**kwargs):return Cpu(config,*args,**kwargs)
 torch.set_num_threads(1);torch.set_num_interop_threads(1);wp.init();wp.set_device('cpu');ns['mp_util'].init(0,1,'cpu',6796)
 cfg,ec,ac=[yaml.safe_load((OUT/'prepared'/(k+'_config.yaml')).read_text()) for k in ('env','engine','agent')]
 env=Env(cfg,ec,1,'cpu',False);env.set_mode(EnvMode.TEST);engine=env._engine
 assert not env._perturbed_rows.any() and not env._recovery_rows.any()
 assert engine._sim_steps==2 and abs(engine._solver.mj_model.opt.timestep-1/60)<1e-10
 cp=json.loads((OUT/'checkpoint.json').read_text())
 with zipfile.ZipFile(cp['local']) as z:
  saved=torch.load(io.BytesIO(z.read('model.pt')),map_location='cpu',weights_only=True)
  checkpoint_bounds=torch.tensor(json.loads(z.read('velocity_command_bounds.json'))['command_bound_rad_s'])
 torch.testing.assert_close(env._action_bound_high,checkpoint_bounds)
 model=OmniPPOModel(ac['model'],env);model.load_state_dict({k[7:]:v for k,v in saved.items() if k.startswith('_model.')});model.eval()
 # Frozen asset mapping, identical to the native transfer observation adapter.
 import xml.etree.ElementTree as ET
 nodes=list(ET.parse(PACKAGE/'assets/uefn/humanoid_uefn.xml').getroot().find('worldbody').iter('body'))
 names=[n.get('name') for n in nodes];meta=json.loads((PACKAGE/'assets/uefn/limits.json').read_text())
 parents=[-1]+[names.index(next(j['parent'] for j in meta['joints'] if j['body']==n)) for n in names[1:]]
 local=[R.from_quat(np.roll(np.fromstring(n.get('quat','1 0 0 0'),sep=' '),-1)) for n in nodes]
 def tensor(a):return torch.as_tensor(np.asarray(a),dtype=torch.float32)
 def read():return torch.cat([engine.get_body_pos(0),engine.get_body_rot(0),engine.get_body_vel(0),engine.get_body_ang_vel(0)],-1)[0].numpy().copy()
 def inject(state,forces=None):
  rotations=R.from_quat(state[:,3:7]);jr=[];dv=[]
  for i in range(1,15):
   jr.append((local[i].inv()*rotations[parents[i]].inv()*rotations[i]).as_quat())
   av=rotations[i].inv().apply(state[i,10:13]-state[parents[i],10:13]);dv.extend(av if len(nodes[i].findall('joint'))==3 else [av[2]])
  engine.get_body_pos(0).copy_(tensor(state[None,:,:3]));engine.get_body_rot(0).copy_(tensor(state[None,:,3:7]))
  engine.get_body_vel(0).copy_(tensor(state[None,:,7:10]));engine.get_body_ang_vel(0).copy_(tensor(state[None,:,10:13]))
  engine.get_root_pos(0).copy_(tensor(state[None,0,:3]));engine.get_root_rot(0).copy_(tensor(state[None,0,3:7]))
  engine.get_root_vel(0).copy_(tensor(state[None,0,7:10]));engine.get_root_ang_vel(0).copy_(tensor(state[None,0,10:13]))
  engine.get_dof_pos(0).copy_(env._kin_char_model.rot_to_dof(tensor(np.asarray(jr)[None])))
  engine.get_dof_vel(0).copy_(tensor(np.asarray(dv)[None]))
  engine.get_ground_contact_forces(0).zero_()
  if forces is not None:engine.get_ground_contact_forces(0)[0,:,2]=tensor(forces)*30
 class Jolt:
  def __init__(self,state):
   f=tempfile.NamedTemporaryFile(mode='w',suffix='.txt',dir=OUT,delete=False);np.savetxt(f,state,fmt='%.12g');f.close()
   e=dict(os.environ)
   for k in list(e):
    if k.startswith(('TRANSFER_','CAND_','AUDIT_')):del e[k]
   e.update(TRANSFER_RIG_VELOCITY_STEPS='40',TRANSFER_RIG_POSITION_STEPS='8',TRANSFER_TRAINING_CONTACT='1',TRANSFER_FRICTIONLESS_SELF='1',CAND_SPHERICAL='1',CAND_LIMIT_HZ='32')
   e['PATH']=str(ROOT/'Intermediate/JoltMigration/Install/Development/bin')+os.pathsep+e['PATH']
   self.log=open(OUT/'stderr.log','a');self.p=subprocess.Popen([str(OUT/'fixture.exe'),f.name],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=self.log,text=True,env=e,creationflags=subprocess.CREATE_NO_WINDOW)
   self.receipt=self.read();Path(f.name).unlink()
   # Jolt normalizes incoming quaternions. Authored FK carries small float32
   # norm error; compare rotations after that required normalization, while
   # retaining the strict position/velocity comparison.
   expected=state.copy();expected[:,3:7]/=np.linalg.norm(expected[:,3:7],axis=-1,keepdims=True)
   np.testing.assert_allclose(self.receipt['bodies'],expected,atol=1e-5,rtol=1e-5)
  def read(self):
   line=self.p.stdout.readline()
   if not line:raise RuntimeError('Jolt exited; see stderr.log')
   r=json.loads(line);assert r['physics_hz']==60 and r['physics_steps_per_policy']==2;return r
  def step(self,action):
   self.p.stdin.write('step '+' '.join(map(str,action))+'\n');self.p.stdin.flush();self.receipt=self.read()
   inject(np.array(self.receipt['bodies']),self.receipt['ground_vertical_impulse_ns'])
  def close(self):self.p.stdin.write('quit\n');self.p.stdin.flush();self.p.wait(5);self.log.close()
 motions=[i for i in range(env._motion_lib.get_num_motions()) if Path(env._motion_lib.get_motion_file(i)).stem in ('M_Neutral_Run_Loop_LR_Unarmed','M_Neutral_Run_Loop_LR_Drawn')]
 results=[];cpu_step=engine.step;label=backend+('-gameplay' if gameplay else '')+('-edge' if edges else '')
 if (OUT/f'{label}-results.json').exists():
  previous=json.loads((OUT/f'{label}-results.json').read_text());assert previous['checkpoint_sha256']==cp['sha256']
  results=previous['cases']
 selection=range(cases)
 if edges:
  assert gameplay
  selection=sorted({r['case'] for name in ('jolt','mujoco') for r in json.loads((OUT/f'{name}-results.json').read_text())['cases'] if not r['complete']})
 for case in selection:
  if any(r['case']==case for r in results):continue
  mid=motions[case%2];phase=(case//2)/(cases//2 if gameplay and not edges else 32);env._fixed_motion_ids[:]=mid
  env._runlr_eval=False
  env._motion_lib.sample_time=lambda ids:torch.ones(len(ids))*phase*env._motion_lib.get_motion_length(ids)
  obs,_=env.reset();initial=read();original=obs.clone();inject(initial)
  delta=(env._compute_obs()-original).abs();err=float(delta.max())
  # Motion FK quaternions are float32 and slightly non-unit; SciPy/Jolt
  # normalize them. Joint angular velocities amplify that rounding slightly.
  # Jolt initialization separately checks positions/velocities at 1e-5;
  # require the reconstructed observation to stay within 0.002 SI units.
  assert err<2e-3,('reset observation mismatch',err,int(delta.argmax()))
  sim=Jolt(initial) if backend=='jolt' else None
  actions=[];history=[initial];distances=[];end=0;next_phase=original[:,-2:].clone();first_tracking_failure=None
  try:
   for tick in range(1,302):
    with torch.inference_mode():
     obs=env._compute_obs()
     if gameplay:obs[:,-2:]=next_phase
     norm=((obs-saved['_obs_norm._mean'])/saved['_obs_norm._std']).clamp(-10,10)
     action=model.eval_actor(norm).mode*saved['_a_norm._std']+saved['_a_norm._mean']
     action=action.clamp(env._action_bound_low,env._action_bound_high)
     if gameplay:next_phase=torch.nn.functional.normalize(model.eval_phase(norm),dim=-1,eps=1e-6)
     if sim:engine.step=lambda:sim.step(action[0].numpy())
     else:engine.step=cpu_step
     obs,_,done,_=env.step(action)
    history.append(read());actions.append(action[0].numpy());distances.append(env.target_distances_sq.sqrt()[0].numpy().copy())
    assert np.isfinite(history[-1]).all()
    if done.item()==1 and first_tracking_failure is None:first_tracking_failure=tick
    if gameplay:
     if history[-1][0,2]<.6:end=1;break
     if tick>=300:end=3;break
    elif done.item():end=int(done.item());break
   row=dict(case=case,stance='drawn' if env._equipment[mid] else 'unarmed',phase=phase,ticks=tick,done=end,complete=end==3 and tick>=300,mapping_max_error=err,min_pelvis_m=float(np.array(history)[:,0,2].min()),max_target_error_m=float(np.max(distances)))
   row['command_travel_m']=float(np.dot(history[-1][0,:2]-initial[0,:2],env._directions[mid].numpy()))
   row['first_authored_tracking_failure']=first_tracking_failure
   if gameplay:row['complete']=row['complete'] and row['command_travel_m']>1
   results.append(row);np.savez_compressed(OUT/f'{label}-{case:02d}.npz',states=history,actions=actions,distances=distances)
   report=dict(backend=backend,phase_mode='predicted feedback' if gameplay else 'authored clock',success_criterion='pelvis >= 0.6 m throughout 10 seconds and >1 m commanded travel' if gameplay else 'unchanged training termination, 10 seconds',checkpoint_sha256=cp['sha256'],physics_hz=60,policy_hz=30,cases=results)
   for stance in ('unarmed','drawn','all'):
    rows=[r for r in results if stance=='all' or r['stance']==stance]
    if rows:report[stance]=dict(episodes=len(rows),complete=sum(r['complete'] for r in rows),completion_percent=100*sum(r['complete'] for r in rows)/len(rows),mean_seconds=sum(r['ticks']/30 for r in rows)/len(rows))
   (OUT/f'{label}-results.json').write_text(json.dumps(report,indent=2));print(json.dumps(row),flush=True)
  finally:
   if sim:sim.close()
   engine.step=cpu_step

def finish():
 import operate_runlr60 as op
 import numpy as np
 results={name:json.loads((OUT/(name+'-results.json')).read_text()) for name in ('jolt','mujoco','jolt-gameplay')}
 assert len(results['jolt']['cases'])==len(results['mujoco']['cases'])==64
 assert len(results['jolt-gameplay']['cases'])==16
 cp=json.loads((OUT/'checkpoint.json').read_text());assert hashlib.sha256(Path(cp['local']).read_bytes()).hexdigest()==cp['sha256']
 run=json.loads((op.OUT/'active_run.json').read_text())['run']
 after=json.loads(op.remote(f"from pathlib import Path;print(Path('{op.R}/runs/{run}/status.json').read_text())"))
 assert after['state']=='training' and after['iteration']>cp['training_before']['iteration']
 builds=json.loads((OUT/'build.json').read_text());dll=ROOT/'Plugins/ProphecyJolt/Binaries/Win64/ProphecyJolt_5_6_Development.dll'
 assert hashlib.sha256(dll.read_bytes()).hexdigest()==builds['dll_sha256']
 failures={name:[r for r in data['cases'] if not r['complete']] for name,data in results.items()}
 report=dict(checkpoint=cp['local'],checkpoint_sha256=cp['sha256'],training_untouched=True,training_before_iteration=cp['training_before']['iteration'],training_after=after,
  physics_hz=60,policy_hz=30,physics_steps_per_policy=2,project_dll_sha256=builds['dll_sha256'],
  results={name:{key:data[key] for key in ('all','unarmed','drawn')} for name,data in results.items()},failures=failures,
  max_reset_observation_error=max(r['mapping_max_error'] for r in results['jolt']['cases']),
  game_scope='Installed production Jolt DLL, production robot equations/contact rules in isolated native harness; no actual Unreal/NNE/world integration or asset change.',
  phase_scope='64 fixed authored-clock tracking starts; separate 16 predicted-phase feedback running tests. Feedback success is 10 seconds pelvis >=0.6m and >1m commanded travel, not authored-phase sphere tracking.',
  export=json.loads((OUT/'export.json').read_text()))
 edge_path=OUT/'jolt-gameplay-edge-results.json'
 if edge_path.exists():report['gameplay_edge_cases']=json.loads(edge_path.read_text())
 (OUT/'report.json').write_text(json.dumps(report,indent=2))
 print(json.dumps(dict(results=report['results'],failures={k:[r['case'] for r in v] for k,v in failures.items()},trainer_iteration=after['iteration'],speed=after['training_transitions_per_second'])),flush=True)

if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('command',choices=['prepare','build','evaluate','export','finish']);p.add_argument('--backend',default='jolt',choices=['jolt','mujoco']);p.add_argument('--cases',type=int,default=64);p.add_argument('--gameplay',action='store_true');p.add_argument('--edges',action='store_true');a=p.parse_args()
 if a.command=='evaluate':evaluate(a.backend,a.cases,a.gameplay,a.edges)
 else:globals()[a.command]()
