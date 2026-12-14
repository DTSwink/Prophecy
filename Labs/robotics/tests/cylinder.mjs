// lab/robotics: the rotating cylinder against the player.
//   node tests/cylinder.mjs        limb hits (Cylinder.hit): first contact, which collider, depth when detected,
//                                  against a dense 1 mm reference sweep (tunnelling), feet excluded, cost; the NN is
//                                  no longer pushed (the root goes on as the NN drives it)
//                                  sim mode (60 fps): how far the bar moves the simulated bodies, joint gaps, cost
import * as M from '../js/math.js';
import { Rig, Agent, STEP } from '../js/runtime.js';
import { footGeometry, SlopeIK } from '../js/footik.js';
import { ground, SHAPES } from '../js/scene.js';
import { Cylinder, limbShapes } from '../js/cylinder.js';
import { createSim } from '../js/sim.js';
import { loadNode } from './load.mjs';
import fs from 'fs';

const { contract, lower, upper } = loadNode();
const rig = new Rig(contract), geo = footGeometry(contract, rig), limbs = limbShapes(contract, rig.names);
const C = SHAPES.cylinder;
const f = (v, d = 1) => (Number.isFinite(v) ? v.toFixed(d) : '-');
const pct = (a, q) => { if (!a.length) return NaN; const s = [...a].sort((x, y) => x - y); return s[Math.min(s.length - 1, Math.floor(q * s.length))]; };
// the reference: the same shapes swept at 1 mm along the bar's tips
function dense(cyl, pose, shapes, y0, y1) {
  const n = Math.max(1, Math.ceil(Math.abs(y1 - y0) * cyl.cfg.halfLength / 0.001)), saved = [cyl.prevYaw, cyl.yaw];
  for (let k = 1; k <= n; k++) { const y = y0 + (y1 - y0) * k / n, h = cyl.hit(pose, shapes, y, y); if (h) return h; }
  return null;
}
const scenarios = [
  ['stand at the start', [0, 0, 0], () => [0, 0, false]],
  ['walk toward the pivot', [0, 0, 0], () => [0, 1, false]],
  ['run across the sweep', [-4, 0, 2], () => [1, 0, true]],
];
console.log(`cylinder: ${2 * C.halfLength} m bar, radius ${C.radius} m, axis ${C.y} m up, pivot (${C.x}, ${C.z}); ${limbs.length} colliders (feet excluded)`);
for (const speed of [0, 30, 90, 180, 360, -90]) for (const [name, at, drive] of scenarios) {
  const a = new Agent(rig, { clampCalf: true, calfLeeway: 0.02, horizon: 0.2 }), cyl = new Cylinder(C);
  a.reset(at, 0); cyl.speed = speed;
  let first = null, ref = null, cost = 0, moved = 0;
  for (let st = 0; st < 30 * 6 && !first; st++) {
    const [x, z, run] = drive(st / 30);
    a.setInput(x, z, run, Math.hypot(x, z) > 0 ? Math.atan2(x, z) : null);
    cyl.advance(STEP);
    const pose = a.published()[1], t0 = performance.now(), h = cyl.hit(pose, limbs); cost += performance.now() - t0;
    if (h) { first = { ...h, t: st / 30 }; ref = dense(cyl, pose, limbs, cyl.prevYaw, cyl.yaw); break; }
    const r0 = [...a.curRoot]; a.step(lower, upper); moved += Math.hypot(a.curRoot[0] - r0[0], a.curRoot[2] - r0[2]);
  }
  console.log(`${String(speed).padStart(4)}°/s ${name.padEnd(22)} ` + (first ? `hit at ${f(first.t, 2)} s on ${first.name} (bar at ${f(first.s, 2)} m, ${f(first.speed, 1)} m/s), depth when detected ${f(first.depth * 100)} cm · 1 mm reference: ${ref ? ref.name + ' ' + f(Math.abs(ref.yaw - first.yaw) * C.halfLength * 100) + ' cm of tip travel earlier' : 'none!'}` : 'no hit in 6 s') + ` · ${f(cost / 180 * 1000, 1)} µs/step`);
}
// feet don't count: a low bar (top 4 cm) through the standing pose touches only the feet
{
  const low = { ...C, y: 0.025, radius: 0.015 }, cyl = new Cylinder(low), a = new Agent(rig, {}); cyl.speed = 90;
  for (let i = 0; i < 20; i++) { a.setInput(0, 0, false, null); a.step(lower, upper); }
  const pose = a.published()[1], all = limbShapes({ ...contract, body_shapes: contract.body_shapes }, rig.names);
  const withFeet = [...all, ...Object.entries(contract.body_shapes).filter(([n]) => n.startsWith('foot_')).flatMap(([n, ss]) => ss.map((s) => ({ bone: rig.names.indexOf(n), name: n, kind: 'box', rs: M.mirrorY(M.quatToMatrix(s.quat)), p: [s.pos[0] / 100, -s.pos[1] / 100, s.pos[2] / 100], half: s.half_extent_cm.map((v) => v / 100) })))];
  const full = cyl.hit(pose, withFeet, 0, 2 * Math.PI), limbOnly = cyl.hit(pose, limbs, 0, 2 * Math.PI);
  console.log(`low bar (top 4 cm), one turn over the standing pose: with feet ${full ? 'hits ' + full.name : 'no hit'} · limbs only ${limbOnly ? 'hits ' + limbOnly.name + ' (!)' : 'no hit'}`);
}

// ---- sim mode: the kinematic bar in Jolt pushing the servo-driven character (60 fps frames)
const physics = JSON.parse(fs.readFileSync(new URL('../data/physics.json', import.meta.url)));
const sim = await createSim(physics, rig);
const blend = ([p, c], al) => ({ P: c.P.map((x, i) => M.lerp3(p.P[i], x, al)), R: c.R.map((x, i) => M.quatToMatrix(M.quatSlerp(M.matrixToQuat(p.R[i]), M.matrixToQuat(x), al))) });
for (const mode of [1, 0]) for (const speed of [90, 180]) {
  const a = new Agent(rig, { clampCalf: true, calfLeeway: 0.02, horizon: 0.2 }), cyl = new Cylinder(C), ik = new SlopeIK(rig, geo);
  a.reset([0, 0, 0], 0); cyl.speed = speed; sim.mode = mode;
  const track = [], anchor = [], cost = []; let frames = 0, deflect = 0, hits = 0;
  for (let st = 0; st < 30 * 4; st++) {
    a.setInput(0, 0, false, null); cyl.advance(STEP);
    if (cyl.hit(a.published()[1], limbs)) hits++;
    a.step(lower, upper);
    const sn = a.snapshot();
    for (const al of [0.5, 1]) {
      let pose = blend(a.published(), al);
      const toe = [24, 40].map((o) => a.prevPub[o] + (a.pub[o] - a.prevPub[o]) * al), pin = [0, 1].map((k) => a.prevPin[k] + (a.pin[k] - a.prevPin[k]) * al);
      pose = ik.solve(pose, toe, sn.pubRoot[1], (px, pz) => ground(px, pz).h, 1 / 60, frames === 0, pin, [0, 0, 1]);
      if (!frames) { sim.reset(pose); sim.setCylinder(cyl.at(al), true); } else { sim.setCylinder(cyl.at(al)); cost.push(sim.step(pose, 1 / 60)); }
      const e = sim.errors(pose);
      if (frames > 5) { track.push(...e.track); anchor.push(...e.anchor); deflect = Math.max(deflect, ...e.track); }
      frames++;
    }
  }
  console.log(`sim mode ${mode} ${speed}°/s standing: limb contact steps ${hits} · body to target p50 ${f(pct(track, 0.5) * 100, 2)} p99 ${f(pct(track, 0.99) * 100)} max ${f(deflect * 100)} cm · joint gap p99 ${f(pct(anchor, 0.99) * 100, 2)} max ${f(Math.max(...anchor) * 100)} cm · ${f(cost.reduce((x, y) => x + y, 0) / cost.length, 2)} ms/frame`);
}
