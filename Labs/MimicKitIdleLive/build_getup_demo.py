"""One seeded CPU recovery demonstration alongside untouched authored motions."""
import sys, os, json, hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'Labs/MimicKitTransfer'))
import getup_transfer as g
import numpy as np
import torch, warp as wp, mujoco
from anim.mjcf_char_model import MJCFCharModel
from anim.motion_lib import MotionLib
from engines.engine import ObjType
from util import mp_util
from perturbed_omni import floor_support_points,floor_reset_lift
from simulation import CpuEngine

DEST=ROOT/'Saved/MimicKitIdleLive/getup-comparison-20261108'
SEED=20261108


def main():
    DEST.mkdir(parents=True,exist_ok=True)
    assert hashlib.sha256((g.OUT/'native/model.pt').read_bytes()).hexdigest()=='566ca447fbe141050d3c8b88c331f671d3743b73fe1bb12fdf07e37f179f1376'
    wp.init();wp.set_device('cpu');mp_util.init(0,1,'cpu',6783)
    kin=MJCFCharModel('cpu');kin.load(str(g.ASSET/'humanoid_uefn.xml'))
    authored=[];bases={}
    for direction in ('front','back'):
        path=g.SOURCE/f'motions/recovery/getUp_{direction}_quick_robotic.pkl'
        lib=MotionLib(str(path),kin,'cpu');duration=float(lib.get_motion_length(torch.tensor([0]))[0])
        times=torch.arange(round(duration*30)+1,dtype=torch.float32)/30
        values=lib.calc_motion_frame(torch.zeros(len(times),dtype=torch.long),times)
        pos,rot=kin.forward_kinematics(values[0],values[1],values[4])
        authored.append(dict(name=f'Base animation · {direction}',kind='authored',success=True,
                             states=torch.cat((pos,rot),-1).numpy().tolist(),
                             source=str(path),sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
        bases[direction]=[v[:1].clone() for v in values]
    ec=g.yaml.safe_load((g.OUT/'native/engine_config.yaml').read_text().replace('/workspace/mimickit_trial',g.SOURCE.as_posix()))
    engine=CpuEngine(ec,1,'cpu',False)
    env=engine.create_env();engine.create_obj(env,ObjType.articulated,str(g.ASSET/'humanoid_uefn.xml'),'character',enable_self_collisions=True)
    engine.initialize_sim()
    root,rotation,_,_,joints,_=bases['back']
    rng=np.random.default_rng(SEED);bank=np.load(g.SOURCE/'assets/initializations/limp-inits.npz')
    index=int(rng.integers(len(bank['dof'])));blend=float(rng.uniform(0,1))
    base=kin.rot_to_dof(joints);dof=base+blend*(g.tensor(bank['dof'][index:index+1])-base)
    # Keep the authored back-facing-up root orientation; randomize limb pose only.
    # Place the lowest exact collider on the floor once; never assist during rollout.
    root[:,:2]=0
    pos,rot=kin.forward_kinematics(root,rotation,kin.dof_to_rot(dof))
    support=floor_support_points(str(g.ASSET/'humanoid_uefn.xml'),g.names,'cpu')
    lift=floor_reset_lift(pos,rot,support);root[:,2]+=lift
    engine.set_root_pos(None,0,root);engine.set_root_rot(None,0,rotation)
    engine.set_root_vel(None,0,torch.zeros((1,3)));engine.set_root_ang_vel(None,0,torch.zeros((1,3)))
    engine.set_dof_pos(None,0,dof);engine.set_dof_vel(None,0,torch.zeros((1,34)))
    engine._sim_state.pre_step_update();engine._sim_state.eval_fk();engine.refresh_body_velocities()
    def read():
        return np.concatenate([engine.get_body_pos(0)[0].numpy(),engine.get_body_rot(0)[0].numpy(),
            engine.get_body_vel(0)[0].numpy(),engine.get_body_ang_vel(0)[0].numpy()],-1).copy()
    rows=json.loads((g.OUT/'fresh-100/manifest.json').read_text())['rows']
    row=next(r for r in rows if 'back' in r['recovery_motion_file'] and not r['perturbed_plus_row'])
    row=dict(row,sword_drawn=False,arm_enabled=[1.,1.])
    policy=g.Policy('native');phase=np.array([1.,0.]);state=read();history=[state];actions=[];phases=[phase.copy()]
    for tick in range(1,181):
        action,pred=policy(g.observation(state,row,phase));phase=pred[0]
        engine.set_cmd(0,g.tensor(action));engine.step();state=read()
        assert np.isfinite(state).all()
        history.append(state);actions.append(action[0]);phases.append(phase.copy())
        terminal=g.outcome(state,tick,row)
        if terminal:break
    np.savez_compressed(DEST/'rollout.npz',states=history,actions=actions,phase=phases)
    report=dict(seed=SEED,limp_index=index,blend=blend,floor_lift_m=float(lift[0]),
        checkpoint='pelvismax161960_final',checkpoint_samples=3668983808,
        initialization='Back animation frame0 pelvis orientation; limb DOFs blended to one random limp-bank pose; zero initial velocities; exact collider floor correction',
        backend='Configured native MuJoCo CPU, 240Hz physics / 30Hz frozen policy',
        terminal=int(terminal),ticks=tick,seconds=tick/30,success=terminal==2,
        final_head_height_m=float(state[2,2]),final_pelvis_height_m=float(state[0,2]),
        attempts=1,training_performed=False,criteria={k:row[k] for k in ['head_reset_height_m','success_max_feet_height_m','success_max_head_vertical_speed_m_s','getup_failure_pelvis_after_tick','getup_failure_pelvis_height_m','getup_low_head_failure_tick','head_height_loss_target_m','getup_max_ticks']})
    (DEST/'report.json').write_text(json.dumps(report,indent=2))
    result=dict(name='Policy · random back start',kind='policy',success=terminal==2,
        states=np.asarray(history)[:,:,:7].tolist(),outcome={1:'Failure',2:'Success reset',3:'Timeout'}[terminal])
    bodies=json.loads((g.OUT/'comparison/data.json').read_text())['bodies']
    data=dict(bodies=bodies,clips=[dict(row=0,motion='back',blend=blend,plus=False,runs=authored+[result])],report=report)
    (DEST/'data.json').write_text(json.dumps(data,separators=(',',':')))
    html=(ROOT/'Labs/MimicKitTransfer/getup_comparison.html').read_text(encoding='utf-8')
    html=html.replace('Pelvismax · Jolt transfer','Get-up animations and recovery policy')
    html=html.replace('Same pelvismax checkpoint. Different joint limits.','Base get-up animations and a randomized back start')
    html=html.replace('Previous Jolt: 1/18 successes · adjusted Jolt inside Unreal: 18/18 · no retraining',
        f'Original front/back animation targets · accepted recovery checkpoint 161960 · seed {SEED} · limp pose {index}, blend {blend:.0%}')
    html=html.replace('let selected=1','let selected=0').replace('<select id="clip"></select>','<select id="clip" hidden></select>')
    html=html.replace("s.textContent=`${r.success?'Success':'Failure'} at frame ${r.states.length-1} · showing ${t}`;",
        "s.textContent=`${r.kind==='authored'?'Authored clip end':r.outcome} at frame ${r.states.length-1} · showing ${t}`;")
    html=html.replace('Recorded physics with live network feedback during each test. Each panel stops at its actual success or failure. Geometry is the physical collider rig; drag to orbit, scroll to zoom. Physics 240 Hz, policy 30 Hz. This is a finite flat-floor test set, not a claim of universal reliability.',
        'Left and middle: original retargeted training animations, with no physics. Right: a fresh closed-loop MuJoCo CPU simulation, with no pose assistance or retries. Root starts facing up on its back; limb pose is randomized from the trained limp bank. All panels share a 30fps clock and hold their final frame. Drag to orbit, scroll to zoom. One demonstration, not a general success-rate test.')
    (DEST/'index.html').write_text(html,encoding='utf-8');print(json.dumps(report,indent=2),flush=True)

if __name__=='__main__':main()
