// Slope IK measurements on scripted runs over the incline, rendered at 60 Hz like the lab (no browser).
//   node tests/slope.mjs [--ik off]
import * as M from '../js/math.js';
import { Rig, Agent, STEP } from '../js/runtime.js';
import { groundBelow, SHAPES } from '../js/scene.js';
import { footGeometry, SlopeIK } from '../js/footik.js';
import { loadNode } from './load.mjs';

const { contract, lower, upper } = loadNode();
const rig = new Rig(contract), geo = footGeometry(contract, rig);
const useIK = !process.argv.includes('off');
const blend = ([p, c], a) => ({ P: c.P.map((x, i) => M.lerp3(p.P[i], x, a)), R: c.R.map((x, i) => M.quatToMatrix(M.quatSlerp(M.matrixToQuat(p.R[i]), M.matrixToQuat(x), a))) });
function gravity(a) { const r = a.curRoot, g = groundBelow(r[0], r[2], r[1]); if (r[1] <= g + 1e-6 || (!(a.vy < 0) && r[1] - g <= 0.25)) { r[1] = g; a.vy = 0; return; } a.vy -= 9.81 * STEP; r[1] += a.vy * STEP; if (r[1] <= g) { r[1] = g; a.vy = 0; } }
const deg = Math.PI / 180;
// [name, start [x,z], start yaw, segments: [seconds, move dir (deg, 0 = +Z uphill), run]]
const S = [
  ['walk up', [-8, -1], 0, [[6, 0, false]]],
  ['run up', [-8, -2], 0, [[3, 0, true]]],
  ['walk down', [-8, 12], 180, [[6, 180, false]]],
  ['run down', [-8, 12.5], 180, [[3, 180, true]]],
  ['traverse walk', [-11, 6], 90, [[3, 90, false]]],
  ['traverse run', [-11.5, 6], 90, [[1.2, 90, true]]],
  ['diagonal up', [-11.5, 0.5], 40, [[5, 40, false]]],
  ['up then turn', [-10, 0], 0, [[2.5, 0, false], [2.5, 90, false]]],
  ['stand on slope', [-8, 6], 0, [[1, 0, false], [3, null, false]]],
  ['stand sideways', [-8, 6], 90, [[1, 90, false], [3, null, false]]],
  ['flat run (baseline)', [6, -10], 0, [[3, 0, true]]],
];
const pct = (a, q) => { if (!a.length) return NaN; const s = [...a].sort((x, y) => x - y); return s[Math.min(s.length - 1, Math.floor(q * s.length))]; };
const f = (v, d = 1) => (Number.isFinite(v) ? v.toFixed(d) : '-');
const kneeRows = [];
process.on('exit', () => { console.log('\nknees'); for (const r of kneeRows) console.log(r); });
console.log(`slope IK ${useIK ? 'ON' : 'OFF'} · incline ${SHAPES.incline.angleDeg}°`);
console.log('scenario              planted sole gap cm (mean/max|.|)  lowest cm  slide mm/f  pelvis acc p99  knee flips  short cm  IK µs (avg/max)');
for (const [name, start, yaw0, segs] of S) {
  const a = new Agent(rig, { clampCalf: true, calfLeeway: 0.02, horizon: 0.2 });
  a.reset([start[0], 0, start[1]], yaw0 * deg); a.vy = 0;
  a.curRoot[1] = a.prevRoot[1] = a.pubRoot[1] = a.prevPubRoot[1] = groundBelow(start[0], start[1], 10);
  const ik = new SlopeIK(rig, geo); if (process.env.HZ) ik.hz = +process.env.HZ;
  const planted = [], lows = [], slides = [], pel = [], cost = [], shorts = [];
  let flips = 0, prevAnk = null, frames = 0;
  const knee = [[], []], plane = [[], []], ext = [[], []];
  for (const [secs, dir, run] of segs) {
    for (let st = 0; st < secs * 30; st++) {
      if (dir === null) a.setInput(0, 0, false, null); else a.setInput(Math.sin(dir * deg), Math.cos(dir * deg), run, dir * deg);
      a.step(lower, upper); gravity(a);
      const pair = a.published();
      for (const al of [0.5, 1]) {
        let pose = blend(pair, al);
        const rootY = a.prevPubRoot[1] + (a.pubRoot[1] - a.prevPubRoot[1]) * al;
        const h = (x, z) => { const g = groundBelow(x, z, rootY + 0.5); return g < rootY - 0.4 ? rootY : g; };
        let info = null;
        if (useIK && !(a.vy < 0)) {
          const toe = [24, 40].map((o) => a.prevPub[o] + (a.pub[o] - a.prevPub[o]) * al);
          const t0 = performance.now(); const v = a.mover.velocity, sp = Math.hypot(v.x, v.z), fw = sp > 0.3 ? [v.x / sp, 0, v.z / sp] : [Math.sin(a.pubYaw), 0, Math.cos(a.pubYaw)];
          pose = ik.solve(pose, toe, rootY, h, 1 / 60, frames === 0, [0, 1].map((k) => a.prevPin[k] + (a.pin[k] - a.prevPin[k]) * al), fw); cost.push((performance.now() - t0) * 1000);
          pose.info.legs.forEach((l, li) => { if (l.clear < 0.03) { shorts.push(l.reach * 100); if (process.env.SHORT === name && l.reach > 0.02) console.log('   short', frames, li ? 'R' : 'L', (l.reach * 100).toFixed(1), 'cm pin', a.pin[li].toFixed(2), 'support', l.support.toFixed(2), 'ext/want', l.dbg[3].toFixed(3), l.dbg[2].toFixed(3)); } }); info = pose.info;
        }
        frames++;
        if (frames < 20) continue;  // settle from the seed pose
        const fwd = [Math.sin(a.pubYaw), 0, Math.cos(a.pubYaw)];
        for (let li = 0; li < 2; li++) {
          const l = rig.limbs[li], sole = ik.sole(li, pose.P, pose.R), gap = Math.min(...sole.map((p) => p[1] - h(p[0], p[2])));
          lows.push(gap * 100);
          if (a.pin[li] > 0.9 && info) planted.push(info.legs[li].soleGap * 100);
          const ank = pose.P[l.end];
          if (prevAnk && a.pin[li] > 0.9) slides.push(Math.hypot(ank[0] - prevAnk[li][0], ank[1] - prevAnk[li][1], ank[2] - prevAnk[li][2]) * 1000);
          // knee side: the knee must stay in front of the hip-ankle line (relative to the body's forward)
          const H = pose.P[l.start], K = pose.P[l.mid], d = M.safeNormal(M.sub(ank, H)), k = M.sub(K, H), off = M.sub(k, M.scale(d, M.dot(k, d)));
          if (M.len(off) > 0.03 && M.dot(off, fwd) < -0.01) flips++;
          // knee flexion (deg) and the bend plane normal, to find knee pops
          const u = M.safeNormal(M.sub(K, H)), w2 = M.safeNormal(M.sub(ank, K));
          knee[li].push(Math.acos(M.clamp(M.dot(u, w2), -1, 1)) * 180 / Math.PI);
          plane[li].push(M.safeNormal(M.cross(u, w2), [0, 0, 0]));
          if (process.env.TRACE === name && li === +process.env.LEG && info) console.log('  ', frames, 'flex', knee[li][knee[li].length - 1].toFixed(1), 'pin', a.pin[li].toFixed(2), 'clr', info.legs[li].clear.toFixed(3), 'd0/lf/want/ext/ds/start/R', info.legs[li].dbg.map((v) => v.toFixed(3)).join(' '), 'pel', info.pelvis.toFixed(3), 'hard', info.hard.toFixed(3));
          ext[li].push(M.len(M.sub(ank, H)) / (M.len(rig.offsets[l.mid]) + M.len(rig.offsets[l.end])));
        }
        prevAnk = [rig.limbs[0], rig.limbs[1]].map((l) => [...pose.P[l.end]]);
        pel.push([...pose.P[0], a.pubRoot[2], pose.info ? `${pose.info.pelvis.toFixed(3)} sp ${pose.info.spring.toFixed(3)} hard ${pose.info.hard.toFixed(3)} ry ${pose.info.ry.toFixed(3)} nnpel ${(pose.P[0][1] - pose.info.pelvis - rootY).toFixed(3)} root ${rootY.toFixed(3)}` : 0, pose.info ? pose.info.legs.map((l) => l.support.toFixed(2)).join(',') : '']);
      }
    }
  }
  const acc = []; for (let i = 2; i < pel.length; i++) acc.push(Math.abs(pel[i][1] - 2 * pel[i - 1][1] + pel[i - 2][1]) * 3600);
  if (process.env.TOP && name === process.env.TOP) { const top = acc.map((v, i) => [v, i + 2]).sort((x, y) => y[0] - x[0]).slice(0, 12); for (const [v, i] of top) console.log('   acc', v.toFixed(0), 'frame', i, 'z', pel[i][3].toFixed(2), 'pelvisY', pel[i][1].toFixed(3), 'off', pel[i][4], 'support', pel[i][5]); }
  // knee pop: flexion acceleration (deg/frame²) and bend-plane turn rate (deg/frame) at 60 Hz
  const kAcc = [], kPlane = [], popAt = [];
  for (let li = 0; li < 2; li++) for (let i = 2; i < knee[li].length; i++) {
    const acc2 = Math.abs(knee[li][i] - 2 * knee[li][i - 1] + knee[li][i - 2]); kAcc.push(acc2);
    const n0 = plane[li][i - 1], n1 = plane[li][i];
    const turn = (M.len(n0) > 0.5 && M.len(n1) > 0.5 && knee[li][i] > 8) ? Math.acos(M.clamp(M.dot(n0, n1), -1, 1)) * 180 / Math.PI : 0; kPlane.push(turn);
    if (acc2 > 6) popAt.push(`${li ? 'R' : 'L'}@${i} flex ${knee[li][i].toFixed(0)} ext ${ext[li][i].toFixed(3)}`);
  }
  const offs = pel.slice(40).map((x) => +String(x[4]).split(' ')[0]).filter(Number.isFinite);
  kneeRows.push(`${name.padEnd(21)} pelvis off ${f(Math.min(...offs) * 100)}..${f(Math.max(...offs) * 100)} cm  flex acc p99 ${f(pct(kAcc, 0.99)).padStart(5)} max ${f(Math.max(...kAcc)).padStart(5)} deg/f²  plane turn p99 ${f(pct(kPlane, 0.99)).padStart(5)} max ${f(Math.max(...kPlane)).padStart(5)} deg/f  pops>6: ${popAt.length}  ${popAt.slice(0, +(process.env.NPOP || 3)).join(' | ')}`);
  const absP = planted.map(Math.abs);
  console.log(`${name.padEnd(21)} ${f(absP.reduce((x, y) => x + y, 0) / Math.max(1, absP.length)).padStart(6)} / ${f(Math.max(...absP)).padEnd(10)} ${f(Math.min(...lows)).padStart(9)}  ${f(pct(slides, 0.5)).padStart(5)}/${f(pct(slides, 0.95)).padEnd(5)} ${f(pct(acc, 0.99), 0).padStart(9)} m/s²  ${String(flips).padStart(6)}   ${f(Math.max(0, ...shorts)).padStart(6)}   ${cost.length ? f(cost.reduce((x, y) => x + y, 0) / cost.length, 0) + '/' + f(Math.max(...cost), 0) : '-'}`);
}
