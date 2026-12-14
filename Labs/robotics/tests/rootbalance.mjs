// Root self balancing (the game's SetRootSelfBalancing, js/mover.js + Agent.prepareBalance): the mover's spring alone
// (convergence, speed cap, tolerance, gates), then a standing NN agent whose balance target is 20 cm to its side.
//   node tests/rootbalance.mjs
import { newMoverState, stepLocomotion, Mode } from '../js/mover.js';
import { Rig, Agent, STEP, ROOT_BALANCE } from '../js/runtime.js';
import { loadNode } from './load.mjs';
let ok = true;
const say = (pass, s) => { ok = ok && pass; console.log(`${pass ? 'ok  ' : 'FAIL'} ${s}`); };
const intent = (amp = 0) => ({ mode: Mode.Walk, speed_direction: 0, speed_amplitude: amp, orientation_yaw: 0, speed_scale: 1, turn_scale: 1 });
{
  const s = newMoverState(0, 0, 0), b = { ...ROOT_BALANCE, target: { x: 0.5, z: 0 } };
  let vmax = 0, t1 = null;
  for (let k = 0; k < 120; k++) { stepLocomotion(s, intent(), STEP, b); vmax = Math.max(vmax, Math.hypot(s.velocity.x, s.velocity.z)); if (t1 === null && 0.5 - s.position.x < 0.02) t1 = (k + 1) * STEP; }
  say(vmax <= 0.3 + 1e-9, `speed capped at 30 cm/s (max ${(vmax * 100).toFixed(1)} cm/s)`);
  say(Math.abs(0.5 - s.position.x) <= 0.0101 && Math.abs(s.position.z) < 1e-9, `settles on the 1 cm tolerance edge: ${((0.5 - s.position.x) * 100).toFixed(2)} cm short after 4 s (within 2 cm at ${t1 && t1.toFixed(2)} s)`);
  const x0 = s.position.x; for (let k = 0; k < 30; k++) stepLocomotion(s, intent(), STEP, b);
  say(Math.abs(s.position.x - x0) < 1e-3, `inside the tolerance it stays (${((s.position.x - x0) * 1000).toFixed(2)} mm in 1 s)`);
  const g = newMoverState(0, 0, 0); stepLocomotion(g, intent(0.5), STEP, b);
  const n = newMoverState(0, 0, 0); stepLocomotion(n, intent(0.5), STEP, null);
  say(g.position.x === n.position.x && g.position.z === n.position.z, 'stick input above .05: the ordinary motor (same as no spring)');
  const f = newMoverState(0, 0, 0); f.velocity = { x: 0, z: 1 }; const f2 = newMoverState(0, 0, 0); f2.velocity = { x: 0, z: 1 };
  stepLocomotion(f, intent(), STEP, b); stepLocomotion(f2, intent(), STEP, null);
  say(f.position.z === f2.position.z && f.position.x === f2.position.x, 'root faster than 60 cm/s: the ordinary motor');
}
{
  const { contract, lower, upper } = loadNode(), rig = new Rig(contract);
  const a = new Agent(rig, { clampCalf: true, calfLeeway: 0.02, horizon: 0.2 }); a.reset([0, 0, 0], 0);
  for (let i = 0; i < 15; i++) { a.setInput(0, 0, false, null); a.step(lower, upper); }
  const r0 = [...a.curRoot], tgt = { x: r0[0] + 0.2, z: r0[2] };
  a.balanceCfg = ROOT_BALANCE; a.balanceTarget = () => tgt;
  let vmax = 0, finite = true, fut = 0;
  for (let i = 0; i < 60; i++) {
    a.setInput(0, 0, false, null); const p = [...a.curRoot]; a.step(lower, upper);
    vmax = Math.max(vmax, Math.hypot(a.curRoot[0] - p[0], a.curRoot[2] - p[2]) / STEP);
    if (i === 0) fut = a.win[8 + 8 * 4 - 4] - p[0];  // the furthest future root's x offset seen at the first step
    finite = finite && a.pub.every(Number.isFinite);
  }
  const off = Math.hypot(a.curRoot[0] - tgt.x, a.curRoot[2] - tgt.z);
  say(fut > 0.02, `the NN's future window carries the spring (furthest root +${(fut * 100).toFixed(1)} cm at the first step)`);
  say(off < 0.03 && vmax <= 0.31, `standing agent: root ${(off * 100).toFixed(1)} cm from a target 20 cm aside after 2 s, root speed max ${(vmax * 100).toFixed(1)} cm/s`);
  say(finite, 'NN pose finite');
  a.balanceTarget = () => null; const p = [...a.curRoot]; a.setInput(0, 0, false, null); a.step(lower, upper);
  say(a.balance === null, 'target null (Get Up, a full attack, the hit suspension): no spring');
}
console.log(ok ? 'PASS' : 'FAIL');
process.exit(ok ? 0 : 1);
