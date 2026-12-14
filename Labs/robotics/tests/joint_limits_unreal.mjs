// Do Unreal's recorded poses fit the lab's joint limits? For each joint of physics.json, Unreal's recorded physical
// bodies (mapped to the lab as tests/replay_unreal.mjs does) give the child's rotation in the parent's constraint frame;
// its twist (about X) and swing (Y / Z cone, as Jolt's SixDOF with ESwingType_Cone) are compared with the limits:
// usage 1.0 = at the limit, above = Unreal's pose is outside the lab's limits.
//   node tests/joint_limits_unreal.mjs <capture.json>
import * as M from '../js/math.js';
import { Rig } from '../js/runtime.js';
import { loadNode } from './load.mjs';
import fs from 'fs';
const cap = JSON.parse(fs.readFileSync(process.argv[2], 'utf8')), rows = cap.rows;
const { contract } = loadNode(), rig = new Rig(contract);
const phys = JSON.parse(fs.readFileSync(new URL('../data/physics.json', import.meta.url)));
const W = (v) => [v[0], v[2], v[1]], F = [1, -1, 1];
const mapRot = (q) => { const r = M.quatToMatrix(q), rr = [0, 1, 2].map((k) => M.scale(W([r[3 * k], r[3 * k + 1], r[3 * k + 2]]), F[k])); return M.matrixToQuat([...rr[0], ...rr[1], ...rr[2]]); };
const qmul = M.quatMul, qinv = (q) => [-q[0], -q[1], -q[2], q[3]];
const names = phys.bodies.map((b) => rig.names[b.bone]);
const out = {};
for (const who of ['BP_ProphecyManualPoseAgent_C_0', 'BP_ProphecyManualPoseAgent_C_3']) for (const r of rows.filter((_, i) => i % 3 === 0)) {
  const P = r.agents[who].physical; if (!P.pelvis) continue;
  for (const j of phys.joints) {
    const pn = names[j.parent], cn = names[j.child]; if (!P[pn] || !P[cn]) continue;
    const qp = mapRot(P[pn].slice(3, 7)), qc = mapRot(P[cn].slice(3, 7));
    let q = qmul(qinv(qmul(qp, j.parentFrame.q)), qmul(qc, j.childFrame.q)); if (q[3] < 0) q = q.map((x) => -x);
    const tw = Math.atan2(q[0], q[3]), twist = Math.abs(2 * tw) * 57.2958;                     // twist about X
    const t = [Math.sin(tw), 0, 0, Math.cos(tw)], s = qmul(q, qinv(t));                          // swing = q * twist^-1
    const lim = j.limitsDeg, modes = j.modes;
    const sy = s[1], sz = s[2], ay = Math.sin(lim[1] * Math.PI / 360), az = Math.sin(lim[2] * Math.PI / 360);
    const uTw = modes[0] === 1 ? twist / lim[0] : modes[0] === 2 ? twist / 0.5 : 0;
    const uSw = Math.sqrt((modes[1] === 1 ? (sy / ay) ** 2 : modes[1] === 2 ? (sy / 0.004) ** 2 : 0) + (modes[2] === 1 ? (sz / az) ** 2 : modes[2] === 2 ? (sz / 0.004) ** 2 : 0));
    (out[cn] = out[cn] || []).push([uTw, uSw]);
  }
}
const pct = (v, q) => { const s = [...v].sort((a, b) => a - b); return s[Math.min(s.length - 1, Math.floor(q * s.length))]; };
console.log('joint (child): limit usage of Unreal\'s poses, twist median/p95/max · swing median/p95/max · share of poses outside');
for (const [k, v] of Object.entries(out)) {
  const tw = v.map((x) => x[0]), sw = v.map((x) => x[1]), outside = v.filter((x) => x[0] > 1.01 || x[1] > 1.01).length / v.length;
  console.log(`  ${k.padEnd(11)} twist ${pct(tw, 0.5).toFixed(2)}/${pct(tw, 0.95).toFixed(2)}/${Math.max(...tw).toFixed(2)} · swing ${pct(sw, 0.5).toFixed(2)}/${pct(sw, 0.95).toFixed(2)}/${Math.max(...sw).toFixed(2)} · outside ${(outside * 100).toFixed(0)}%`);
}
