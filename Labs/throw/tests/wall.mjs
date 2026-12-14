// Wall run measurements: run at the wall (straight and at an angle), up, slide, land. 60 Hz render like the lab.
//   node tests/wall.mjs
import * as M from '../js/math.js';
import { Rig, Agent, STEP } from '../js/runtime.js';
import { SHAPES } from '../js/scene.js';
import { footGeometry, SlopeIK } from '../js/footik.js';
import { WallRun } from '../js/wallrun.js';
import { loadNode } from './load.mjs';

const { contract, lower, upper } = loadNode();
const rig = new Rig(contract), geo = footGeometry(contract, rig);
const blend = ([p, c], a) => ({ P: c.P.map((x, i) => M.lerp3(p.P[i], x, a)), R: c.R.map((x, i) => M.quatToMatrix(M.quatSlerp(M.matrixToQuat(p.R[i]), M.matrixToQuat(x), a))) });
const W = SHAPES.wall, deg = Math.PI / 180;
const pct = (a, q) => { if (!a.length) return NaN; const s = [...a].sort((x, y) => x - y); return s[Math.min(s.length - 1, Math.floor(q * s.length))]; };
const f = (v, d = 1) => (Number.isFinite(v) ? v.toFixed(d) : '-');
// distance of a point to the nearest real surface (floor or wall face), negative inside
const gap = (p) => { const floor = p[1]; if (p[0] < W.x0 || p[0] > W.x1) return floor; return Math.min(floor, Math.max(W.face - p[2], p[2] > W.face ? -(p[2] - W.face) : W.face - p[2])); };
W.face = W.z;
const scenarios = [['straight', 5, 4, 0], ['angled 30°', 3.5, 4.5, 30], ['walk (no wall run)', 5, 6, 0, false]];
for (const [name, x0, z0, ang, run = true] of scenarios) {
  const a = new Agent(rig, { clampCalf: true, calfLeeway: 0.02, horizon: 0.2 }), wr = new WallRun(rig, geo), ik = new SlopeIK(rig, geo);
  for (const [k, v] of Object.entries(process.env)) { if (k.startsWith("WR_")) wr[k.slice(3)] = +v; if (k.startsWith("WIK_")) wr.ik[k.slice(4)] = +v; }
  a.reset([x0, 0, z0], ang * deg); a.rootCtl = wr;
  const modes = [], heights = [], bodyIn = [], soles = [], cost = [], knee = [[], []], pel = [], tags = [], byMode = {}, wrist = [[], []], slideInfo = [];
  let peak = 0, frames = 0, last = '';
  for (let st = 0; st < 30 * 6; st++) {
    const dir = [Math.sin(ang * deg), Math.cos(ang * deg)];
    const landed = a.ctl && (a.ctl.mode === 'land' || (a.ctl.mode === 'ground' && modes.length > 1));
    if (landed) a.setInput(0, 0, false, null); else a.setInput(dir[0], dir[1], run, ang * deg);
    const go = wr.preStep(a, landed ? { x: 0, z: 0 } : { x: dir[0], z: dir[1] }, STEP);
    if (go) a.step(lower, upper);
    if (a.ctl.mode === 'ground' || a.ctl.mode === 'land') wr.collide(a);
    const c = a.ctl;
    if (c.mode !== last) { modes.push(`${c.mode}@${(st / 30).toFixed(2)}s${c.mode === 'land' ? ` (falling ${(-c.vLand).toFixed(1)} m/s)` : c.mode === 'slide' ? ` (h ${c.h.toFixed(2)} m, up ${c.vh.toFixed(1)} m/s)` : ''}`); last = c.mode; }
    const pair = a.published(), sn = a.snapshot();
    for (const al of [0.5, 1]) {
      let pose = blend(pair, al);
      const toe = [24, 40].map((o) => a.prevPub[o] + (a.pub[o] - a.prevPub[o]) * al), pin = [0, 1].map((k) => a.prevPin[k] + (a.pin[k] - a.prevPin[k]) * al);
      const v = a.mover.velocity, sp = Math.hypot(v.x, v.z), fwd = sp > 0.3 ? [v.x / sp, 0, v.z / sp] : [0, 0, 1];
      const t0 = performance.now();
      const wp = wr.render(pose, sn, al, 1 / 60, frames === 0, toe, pin, fwd);
      if (wp && process.env.TRACEW && frames >= +process.env.TRACEW && frames < +process.env.TRACEW + 30) console.log('     f', frames, 'tilt', (wp.wall.tilt / deg).toFixed(1), 'h', wp.wall.height.toFixed(3), 'pel', wp.P[0].map((q) => q.toFixed(3)).join(','), 'off', wp.info.pelvis.toFixed(3), 'tgt', wp.info.pelvisTarget.toFixed(3), 'hard', wp.info.hard.toFixed(3), 'ry', wp.info.ry.toFixed(3), 'clr', wp.info.legs.map((l) => l.clear.toFixed(2)).join(','), 'pin', pin.map((q) => q.toFixed(2)).join(','));
      if (wp && process.env.LEGW && frames >= +process.env.LEGW && frames < +process.env.LEGW + 10) { const L = wp.info.legs[0]; console.log('     leg0', frames, 'tilt', (wp.wall.tilt / deg).toFixed(1), 'clr', L.clear.toFixed(3), 'sup', L.support.toFixed(2), 'd0/lf/want/ext/ds/Ty/Ay/follow/w/Hy', L.dbg.map((q) => q.toFixed(3)).join(' '), 'reach', L.reach.toFixed(3), 'pin', pin[0].toFixed(2)); }
      if (wp) { pose = wp; cost.push((performance.now() - t0) * 1000); heights.push(wp.wall.height); peak = Math.max(peak, wp.wall.height); }
      else { pose = ik.solve(pose, toe, 0, () => 0, 1 / 60, frames === 0, pin, fwd); if (c.mode === 'land') pose = wr.blendLand(pose, sn, al, 1 / 60); }
      frames++;
      // body inside the wall (any bone past the face within its width) and sole gap to the real surfaces
      let worst = 0;
      for (const p of pose.P) if (p[0] > W.x0 && p[0] < W.x1 && p[1] < W.height) worst = Math.max(worst, p[2] - W.face);
      bodyIn.push(worst * 100);
      for (let li = 0; li < 2; li++) {
        const S = ik.sole(li, pose.P, pose.R); soles.push(Math.min(...S.map(gap)) * 100);
        const l = rig.limbs[li], u = M.safeNormal(M.sub(pose.P[l.mid], pose.P[l.start])), w = M.safeNormal(M.sub(pose.P[l.end], pose.P[l.mid]));
        knee[li].push(Math.acos(M.clamp(M.dot(u, w), -1, 1)) / deg);
      }
      pel.push(pose.P[0]); tags.push(c.mode); wrist[0].push(pose.P[9]); wrist[1].push(pose.P[13]);
      if (wp && wp.info && wp.info.hands) slideInfo.push({ i: pel.length - 1, t: c.sl ? c.sl.t : 0, hands: wp.info.hands, legs: wp.info.legs, dist: wp.info.dist, us: cost[cost.length - 1] });
    }
  }
  const kAcc = []; for (const k of knee) for (let i = 2; i < k.length; i++) kAcc.push(Math.abs(k[i] - 2 * k[i - 1] + k[i - 2]));
  const pAcc = []; for (let i = 2; i < pel.length; i++) pAcc.push(M.len(M.add(M.sub(pel[i], M.scale(pel[i - 1], 2)), pel[i - 2])) * 3600);
  console.log(`${name.padEnd(20)} ${modes.join(' -> ')}`);
  for (const m of ['ground', 'wall', 'slide', 'land']) {
    const ix = tags.map((t, i) => (t === m ? i : -1)).filter((i) => i >= 2);
    if (!ix.length) continue;
    const ka = ix.flatMap((i) => [0, 1].map((li) => Math.abs(knee[li][i] - 2 * knee[li][i - 1] + knee[li][i - 2])));
    const pa = ix.map((i) => M.len(M.add(M.sub(pel[i], M.scale(pel[i - 1], 2)), pel[i - 2])) * 3600);
    const bi = ix.map((i) => bodyIn[i]), so = ix.flatMap((i) => [soles[2 * i], soles[2 * i + 1]]);
    console.log(`   ${m.padEnd(7)} frames ${String(ix.length).padStart(3)} · body past wall face max ${f(Math.max(...bi))} cm · lowest sole ${f(Math.min(...so))} cm · knee acc p99 ${f(pct(ka, 0.99))} max ${f(Math.max(...ka))} · pelvis acc p99 ${f(pct(pa, 0.99), 0)} max ${f(Math.max(...pa), 0)} m/s²`);
  }
  if (process.env.KSPIKES) for (const li of [0, 1]) knee[li].map((v, i) => [i < 2 ? 0 : Math.abs(v - 2 * knee[li][i - 1] + knee[li][i - 2]), i]).sort((x, y) => y[0] - x[0]).slice(0, 4).forEach(([v, i]) => console.log("     knee", li, v.toFixed(1), "frame", i, tags[i], "flex", knee[li].slice(i - 3, i + 2).map((q) => q.toFixed(0)).join(" ")));
  if (process.env.SPIKES) { const pa = pel.map((_, i) => (i < 2 ? 0 : M.len(M.add(M.sub(pel[i], M.scale(pel[i - 1], 2)), pel[i - 2])) * 3600)); pa.map((v, i) => [v, i]).sort((x, y) => y[0] - x[0]).slice(0, 10).forEach(([v, i]) => console.log('     spike', v.toFixed(0), 'frame', i, tags[i - 2], tags[i - 1], tags[i], 'pelvis', pel[i].map((q) => q.toFixed(3)).join(','))); }
  if (slideInfo.length) {
    const sI = slideInfo, set = sI.filter((x) => x.t >= 0.5);
    const touch = set.flatMap((x) => x.hands.map((hd) => hd.w > 0.9 && hd.gap < 0.004 ? 1 : 0));
    const wa = sI.flatMap((x) => [0, 1].map((k) => { const i = x.i, w = wrist[k]; return i < 2 ? 0 : M.len(M.add(M.sub(w[i], M.scale(w[i - 1], 2)), w[i - 2])) * 3600; })).slice(4);
    console.log(`   slide pose: palms on the wall ${f(100 * touch.reduce((a, b) => a + b, 0) / Math.max(1, touch.length), 0)}% of settled samples (body in, t ≥ 0.5 s) · palm gap max ${f(Math.max(...set.flatMap((x) => x.hands.map((hd) => hd.gap * 100))), 2)} cm · hand into wall max ${f(-Math.min(...sI.flatMap((x) => x.hands.map((hd) => hd.wall * 100))), 2)} cm · knee off wall min ${f(Math.min(...sI.flatMap((x) => x.legs.map((l) => l.kneeGap * 100))))} cm · shoe off wall min ${f(Math.min(...sI.flatMap((x) => x.legs.map((l) => l.wallGap * 100))), 2)} cm`);
    console.log(`               pelvis from wall ${f(sI[0].dist, 2)} -> ${f(sI[sI.length - 1].dist, 2)} m · wrist acc p99 ${f(pct(wa, 0.99), 0)} max ${f(Math.max(...wa), 0)} m/s² · slide pose ${f(sI.reduce((a, x) => a + x.us, 0) / sI.length, 0)} µs (max ${f(Math.max(...sI.map((x) => x.us)), 0)})`);
    if (process.env.WSPIKES) sI.flatMap((x) => [0, 1].map((k) => { const i = x.i, w = wrist[k]; return [M.len(M.add(M.sub(w[i], M.scale(w[i - 1], 2)), w[i - 2])) * 3600, k, x.t, x.hands[k].w, i]; })).sort((p, q) => q[0] - p[0]).slice(0, 8).forEach((v) => console.log('     wrist', v[1] ? 'R' : 'L', v[0].toFixed(0), 'm/s² at slide t', v[2].toFixed(3), 'w', v[3].toFixed(2), 'frame', v[4], tags[v[4] - 2], tags[v[4]]));
    if (process.env.SLIDETRACE) for (const x of sI) console.log('     t', x.t.toFixed(3), 'dist', x.dist.toFixed(3), 'hands', x.hands.map((hd) => `w${hd.w.toFixed(2)} g${(hd.gap * 100).toFixed(1)} in${(-hd.wall * 100).toFixed(1)}`).join(' '), 'knee', x.legs.map((l) => (l.kneeGap * 100).toFixed(1)).join(','), 'shoe', x.legs.map((l) => (l.wallGap * 100).toFixed(1)).join(','), 'pel', pel[x.i].map((q) => q.toFixed(2)).join(','));
  }
  console.log(`   peak root height ${f(peak, 2)} m · wall pose ${cost.length ? f(cost.reduce((x, y) => x + y, 0) / cost.length, 0) : '-'} µs`);
}
