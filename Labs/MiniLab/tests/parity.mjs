// Function-level parity against a dump of the game's own NN runtime (AgentSim headless, AGENTSIM_NN_DUMP).
// Each check rebuilds one stage of step k from the game's recorded state after step k-1 and compares.
//   node tests/parity.mjs [dump.jsonl[.gz]]   (default: tests/ref_agentsim.jsonl.gz)
// The AgentSim player also runs Blueprint add-ons (root magic, speed limits, pelvis/hand inertia, walk policy):
// steps they touch are skipped or show up as the residual in the future window and upper state.
import * as M from '../js/math.js';
import { Rig, Agent, resampleHorizon } from '../js/runtime.js';
import { stepLocomotion, cloneMover } from '../js/mover.js';
import { loadNode, readDump, maxAbs } from './load.mjs';

const { contract, lower, upper } = loadNode();
const rig = new Rig(contract);
const D = readDump(process.argv[2] || new URL('./ref_agentsim.jsonl.gz', import.meta.url).pathname);
const F = (a) => Float64Array.from(a);
const moverOf = (d) => ({ position: { x: d.mover[0], z: d.mover[1] }, velocity: { x: d.mover[2], z: d.mover[3] }, yaw: d.mover[4], previous_yaw: d.mover[5], distance: d.mover[6], response: d.mover[7] });
const intentOf = (d) => ({ mode: d.intent[0], speed_direction: d.intent[1], speed_amplitude: d.intent[2], orientation_yaw: d.intent[3], speed_scale: d.intent[4], turn_scale: d.intent[5] });
const stats = {};
const TOL = { 'decode position cm': 0.01, 'mover position': 1e-6 };
const note = (k, v, ok) => { const s = stats[k] || (stats[k] = { n: 0, max: 0, skipped: 0, exact: 0 }); if (!ok) { s.skipped++; return; } s.n++; s.max = Math.max(s.max, v); if (v < (TOL[k] ?? 1e-4)) s.exact++; };

function agentFrom(d, k) {  // agent holding the game's state after dump step d (k = the next dump, for its intent)
  const a = new Agent(rig, { horizon: k.flags.horizon, sword: !!k.flags.hassword, clampCalf: !!k.flags.ovcalf, calfLeeway: 0.02 });
  Object.assign(a, { prev: F(d.prev), cur: F(d.cur), pub: F(d.pub), prevPub: F(d.prev_pub), uPrev: F(d.uprev), uCur: F(d.ucur), uBase: F(d.ubase),
    uPub: F(d.upub), uPrevPub: F(d.uprev_pub), headPrev: F(d.prev_pelvis_heading), headCur: F(d.pelvis_heading),
    curRoot: [...d.cur_root], prevRoot: [...d.prev_root], pubRoot: [...d.pub_root], prevPubRoot: [...d.prev_pub_root],
    curYaw: d.yaws[0], prevYaw: d.yaws[1], pubYaw: d.yaws[2], prevPubYaw: d.yaws[3], mover: moverOf(d), intent: intentOf(k) });
  return a;
}
function toComp(pose) {  // lower-frame pose -> Unreal component transforms (cm, quat)
  return pose.P.map((p, i) => [p[0] * 100, -p[1] * 100, p[2] * 100, ...M.matrixToQuat(M.mirrorY(pose.R[i]))]);
}
const qdist = (a, b) => 2 * Math.acos(Math.min(1, Math.abs(a[0] * b[0] + a[1] * b[1] + a[2] * b[2] + a[3] * b[3])));

for (let i = 1; i < D.length; i++) {
  const d0 = D[i - 1], d = D[i], f = d.flags;
  if (d.tick - d0.tick > 2) continue;
  const runOnly = f.walk === 0 && f.recw[0] === 0 && f.recw[1] === 0 && f.recw[2] === 0 && !f.tempering && !f.slash && !f.inertia;
  const a = agentFrom(d0, d);
  // (a) lower input: pose history part and root delta part are exact; the future window is the mover's
  a.buildInput();
  note('input pose+root delta [0,120)', maxAbs(a.input.subarray(0, 120), d.input.slice(0, 120)), true);
  note('input future window [120,152)', maxAbs(a.input.subarray(120), d.input.slice(120)), true);
  // (b) lower NN
  const raw = lower.run(F(d.input));
  note('lower NN', maxAbs(raw, d.output), f.walk === 0);
  // (c) residual + pins + foot roll + ground clamp, from the game's input/output
  const out = new Float64Array(41); a.correctPolicy(F(d.output), out);
  note('correct policy (pub)', maxAbs(out, d.pub), runOnly);
  // (d) rebase onto the next root
  const next = F(d.pub); rig.rebaseStateRoot(next, [d.input[120] * rig.mss, 0, d.input[121] * rig.mss], Math.atan2(d.input[123], d.input[122]));
  note('rebase (cur)', maxAbs(next, d.cur), runOnly);
  // (e) mover
  const mv = moverOf(d0); stepLocomotion(mv, intentOf(d), 1 / 30);
  note('mover position', Math.hypot(mv.position.x - d.mover[0], mv.position.z - d.mover[1]), true);
  note('mover yaw', Math.abs(M.wrapAngle(mv.yaw - d.mover[4])), true);
  // (f) upper input from the game's states
  const b = agentFrom(d0, d); b.prev = F(d.prev); b.cur = F(d.cur); b.input.set(d.input);
  const u = b.uinput, nb = new Float64Array(90); rig.upperBaseFromLower(b.cur, nb);
  u.set(b.uPrev, 0); for (let j = 0; j < 90; j++) u[90 + j] = nb[j] + b.uCur[j] - b.uBase[j]; rig.cleanUpper(u.subarray(90, 180));
  let w = 180; u.set(b.headPrev, w); w += 9; u.set(b.headCur, w); w += 9; rig.lowerToHeading(b.cur, 0, 3, u, w); w += 9;
  for (let j = 0; j < 35; j++) u[w + j] = d.input[117 + j]; resampleHorizon(u.subarray(w, w + 35), f.horizon); w += 35;
  u[w++] = f.hassword ? 1 : -1;
  for (const s of [b.prev, b.cur]) for (const [po, ro] of [[9, 12], [25, 28]]) { rig.lowerToHeading(s, po, ro, u, w); w += 9; }
  u[w++] = f.gaze[0]; u[w++] = f.gaze[1];
  note('upper input', maxAbs(u, d.uinput), true);
  note('upper NN', maxAbs(upper.run(F(d.uinput)), d.uoutput), true);
  // (g) upper apply + publish rebase
  const uc = new Float64Array(90); for (let j = 0; j < 90; j++) uc[j] = d.uinput[90 + j] + d.uoutput[j]; rig.cleanUpper(uc);
  note('upper cur', maxAbs(uc, d.ucur), true);
  const up = F(uc); rig.rebaseUpper(up, M.tr(M.sub(d.pub_root, d.cur_root), M.yawMatrix(d.yaws[0])), M.wrapAngle(d.yaws[2] - d.yaws[0]));
  note('upper pub', maxAbs(up, d.upub), true);
  // (h) decode of the published pair -> component transforms
  const comp = toComp(rig.decode(F(d.pub), F(d.upub), { calf: !!f.ovcalf, calfLeeway: 0.02 }));
  let pm = 0, rm = 0, worst = 0;
  comp.forEach((c, j) => { const e = Math.hypot(c[0] - d.comp[j][0], c[1] - d.comp[j][1], c[2] - d.comp[j][2]); if (e > pm) { pm = e; worst = j; } rm = Math.max(rm, qdist(c.slice(3), d.comp[j].slice(3))); });
  note('decode position cm', pm, runOnly); note('decode rotation rad', rm, runOnly);
  if (runOnly && pm > 0.01 && !stats.worstShown) { stats.worstShown = 1; console.log('worst decode bone', rig.names[worst], comp[worst], d.comp[worst]); }
}
delete stats.worstShown;
for (const [k, s] of Object.entries(stats)) console.log(k.padEnd(32), `matching ${String(s.exact).padStart(3)}/${s.n}`, 'worst', s.max.toExponential(2), s.skipped ? `(skipped ${s.skipped} walk-policy steps)` : '');
