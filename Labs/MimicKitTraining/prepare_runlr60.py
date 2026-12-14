"""Prepare an isolated original-locomotion 60 Hz runLR continuation."""
from pathlib import Path
import hashlib,json,shutil,zipfile,py_compile
import yaml
ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'Saved/MimicKitRunLR60'
SNAP=ROOT/'Saved/MimicKitIdleLive/snapshots/20261031_003531_loco329638'
P=OUT/'package'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def edit(name,old,new):
 p=P/name;s=p.read_text();assert s.count(old)==1,(name,old[:90],s.count(old));p.write_text(s.replace(old,new))
def main():
 OUT.mkdir(exist_ok=True)
 cp=json.loads((SNAP/'checkpoint.json').read_text());assert sha(SNAP/'checkpoint.zip')==cp['sha256']
 if P.exists():raise RuntimeError('Prepared package already exists; edit explicitly, do not overwrite')
 shutil.copytree(SNAP/'source',P,ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
 # Snapshot paths were relocated for the local idle viewer. Restore portable remote paths.
 oldroot=str(SNAP/'source').replace('\\','/')
 for f in P.rglob('*'):
  if f.is_file() and f.suffix in ('.json','.yaml','.xml'):
   s=f.read_text(encoding='utf-8');f.write_text(s.replace(oldroot,'/workspace/mimickit_trial'),encoding='utf-8')
 with zipfile.ZipFile(SNAP/'checkpoint.zip') as z:
  assert z.testzip() is None
  for n in ('env','engine','agent'):(P/f'prepared/{n}_config.yaml').write_bytes(z.read(n+'_config.yaml'))
 env=yaml.safe_load((P/'prepared/env_config.yaml').read_text())
 env.update(runlr_only=True,idle_row_fraction=0.,rand_reset=True,episode_length=10.)
 env['perturbed_motion'].update(fraction=0.,idle_minus_min_fraction=0.,normal_idle_min_fraction=0.,mse_only=True,pushed_idle_prior_handoff=False)
 env['idle_recovery']['fraction']=0.
 ec=yaml.safe_load((P/'prepared/engine_config.yaml').read_text());ec.update(sim_freq=60,uefn_preserve_solref_stiffness=True)
 for name,c in [('env',env),('engine',ec)]: (P/f'prepared/{name}_config.yaml').write_text(yaml.safe_dump(c,sort_keys=False))
 edit('pipeline/native_uefn_engine.py','def configure_native_model(model, metadata):','def configure_native_model(model, metadata, physics_hz=240):')
 edit('pipeline/native_uefn_engine.py','model.opt.timestep = 1/240','model.opt.timestep = 1/physics_hz')
 edit('pipeline/native_uefn_engine.py',"config['sim_freq'] != 240","config['sim_freq'] not in (60, 240)")
 edit('pipeline/native_uefn_engine.py','requires 240 Hz physics / 30 Hz velocity policy','requires 60 or 240 Hz physics / 30 Hz velocity policy')
 edit('pipeline/native_uefn_engine.py','configure_native_model(m, metadata)','configure_native_model(m, metadata, self._native_config[\'sim_freq\'])')
 edit('pipeline/native_uefn_engine.py','        solver.mjw_model = mjw.put_model(m)',"""        if self._native_config.get('uefn_preserve_solref_stiffness', False):
            # Equivalent direct-format stiffness/damping: avoid the 2*dt
            # positive-timeconstant clamp changing the authored 240Hz model.
            for ref in (m.geom_solref, m.jnt_solref):
                mask=(ref[:,0]>0)&(ref[:,1]>0)
                tc=ref[mask,0].copy();ratio=ref[mask,1].copy()
                ref[mask,0]=-1/(tc*tc*ratio*ratio);ref[mask,1]=-2/tc
        solver.mjw_model = mjw.put_model(m)""")
 edit('pipeline/native_uefn_engine.py','physics_hz=240, policy_hz=30',"physics_hz=self._native_config['sim_freq'], policy_hz=30")
 edit('pipeline/lossless_runtime.py','eng._sim_steps!=8','eng._sim_steps not in (2,8)')
 edit('pipeline/lossless_runtime.py','sp.hits!=dict(velocity=8,derivative=8) or factor.hits!=16 or cached48.hits!=16','sp.hits!=dict(velocity=eng._sim_steps,derivative=eng._sim_steps) or factor.hits!=2*eng._sim_steps or cached48.hits!=2*eng._sim_steps')
 edit('pipeline/lossless_runtime.py',"    e._dispatch_no_getups=True", "    if getattr(e, '_runlr_only', False):\n        return dict(physics_hz=round(1/eng.get_sim_timestep()),policy_hz=30,physics_kernel_intercepts=sp.hits,runlr_eager_reward_and_metrics=True)\n    e._dispatch_no_getups=True")
 # Retain the entire motion library: action normalization/envelope must not shrink.
 edit('pipeline/omni_walk.py',"            self._idle_rows, pools = row_motion_weights(self._gaits,\n                self._motion_lib.get_motion_weights(), idle_layout(config, self.get_num_envs())[0]/self.get_num_envs(), self.get_num_envs())\n            self._fixed_motion_ids = fixed_motion_rows(pools, self._idle_rows, self.get_num_envs())", """            self._runlr_only = bool(config.get('runlr_only', False))
            if self._runlr_only:
                chosen = [i for i,r in enumerate(rows) if r['id'] in
                    ('M_Neutral_Run_Loop_LR_Unarmed','M_Neutral_Run_Loop_LR_Drawn')]
                assert len(chosen)==2
                self._idle_rows = 0
                self._fixed_motion_ids = torch.tensor(chosen,device=self._device)[torch.arange(self.get_num_envs(),device=self._device)%2]
            else:
                self._idle_rows, pools = row_motion_weights(self._gaits,
                    self._motion_lib.get_motion_weights(), idle_layout(config, self.get_num_envs())[0]/self.get_num_envs(), self.get_num_envs())
                self._fixed_motion_ids = fixed_motion_rows(pools, self._idle_rows, self.get_num_envs())""")
 edit('pipeline/omni_walk.py','        if not self._idle_rows:\n            return super()._reset_ref_motion(env_ids)',"        if not self._idle_rows and not getattr(self, '_runlr_only', False):\n            return super()._reset_ref_motion(env_ids)")
 edit('pipeline/omni_walk.py','        self._motion_ids[env_ids] = motion_ids',"""        if getattr(self, '_runlr_eval', False):
            # A fixed grid includes phase zero; no pose/velocity perturbations.
            phase = torch.div(env_ids, 2, rounding_mode='floor').remainder(32).float()/32
            times = phase*self._motion_lib.get_motion_length(motion_ids)
        self._motion_ids[env_ids] = motion_ids""")
 edit('pipeline/train.py',"assert 0 < config['idle_row_fraction'] <= 1 and agent_config['model']['auto_phase_unit_output']", "assert (0 < config['idle_row_fraction'] <= 1 or config.get('runlr_only')) and agent_config['model']['auto_phase_unit_output']")
 edit('pipeline/train.py',"                if a.omni_run_lr:\n", """                if a.omni_run_lr:
                    if config.get('runlr_only'):
                        if name=='engine_config.yaml':
                            assert old['sim_freq'] in (240,60) and new['sim_freq']==60
                            assert old['control_freq']==new['control_freq']==30
                            old['sim_freq']=60
                            assert new['uefn_preserve_solref_stiffness'] is True
                            old['uefn_preserve_solref_stiffness']=True
                        if name=='env_config.yaml':
                            old.update(runlr_only=True,idle_row_fraction=0.,episode_length=10.,rand_reset=True)
""")
 # Metrics wrap the existing done path, with no changed rewards or terminations.
 edit('pipeline/train.py',"    upstream.save_config_files(args,str(directory))", "    from runlr60_metrics import RunLRMetrics\n    runlr_metrics = RunLRMetrics(env) if config.get('runlr_only') else None\n    upstream.save_config_files(args,str(directory))")
 edit('pipeline/train.py',"        latest_train=dict(result)","        latest_train=dict(result)\n        if runlr_metrics and agent._iter % 10 == 0:\n            runlr_metrics.log_training(agent._logger._writer, agent._sample_count+a.worlds*agent._steps_per_iter)")
 edit('pipeline/train.py',"    iteration_offset=resumed['iteration_offset']", "    iteration_offset=resumed['iteration_offset']\n    if runlr_metrics: runlr_metrics.sample_offset=resumed['prior_samples']")
 edit('pipeline/train.py',"        begun=time.perf_counter()\n        if a.task=='amp_standing':", "        begun=time.perf_counter()\n        if runlr_metrics: runlr_metrics.begin_eval(agent)\n        if a.task=='amp_standing':")
 edit('pipeline/train.py',"        recorded_iteration=iteration_offset+(agent._iter if evaluation_iteration is None else evaluation_iteration)", "        if runlr_metrics:\n            result['runlr'] = runlr_metrics.finish_eval(agent._logger._writer, agent._sample_count)\n        recorded_iteration=iteration_offset+(agent._iter if evaluation_iteration is None else evaluation_iteration)")
 for name in ('runlr60_metrics.py','preflight_runlr60.py'):
  shutil.copy2(ROOT/'Labs/MimicKitTraining'/name,P/'pipeline'/name)
 for name in ('backup.py','telemetry.py','runtime_deadline.py','runtime_cache.py'):
  shutil.copy2(ROOT/'Labs/MimicKitTraining'/name,P/'pipeline'/name)
 for f in (P/'pipeline').glob('*.py'):py_compile.compile(str(f),doraise=True)
 inv={f.relative_to(P).as_posix():sha(f) for f in P.rglob('*') if f.is_file() and '__pycache__' not in f.parts}
 (P/'source-inventory.json').write_text(json.dumps(inv,indent=2))
 archive=OUT/'source.zip'
 with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as z:
  for f in P.rglob('*'):
   if f.is_file() and '__pycache__' not in f.parts:z.write(f,f.relative_to(P).as_posix())
 plan=dict(checkpoint=cp,source=dict(local=str(archive),sha256=sha(archive),key='mimickit/runlr60_20261109/source_'+sha(archive)[:12]+'.zip'),
  gpu='NVIDIA RTX 4000 Ada Generation',ceiling=.28,worlds=2048,until_stopped=True,retain_allocation=True,
  physics_hz=60,policy_hz=30,motions=['M_Neutral_Run_Loop_LR_Unarmed','M_Neutral_Run_Loop_LR_Drawn'],perturbed_fraction=0,
  baseline_required=True,baseline_checkpoint_unchanged=True,success_metric='noise-free 10-second completion across 32 fixed phases per stance; existing failure conditions',
  notes='Keep velocity rad/s, torque Nm, seconds-based rewards/horizon and 30Hz phase/discount unchanged. No unverified x4 rescaling.')
 (OUT/'plan.json').write_text(json.dumps(plan,indent=2));print(json.dumps(dict(source_bytes=archive.stat().st_size,source_sha256=sha(archive),prepared=True)))
if __name__=='__main__':main()
