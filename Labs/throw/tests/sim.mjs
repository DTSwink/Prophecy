// Sim mode: the physical character following the kinematic pose (60 fps frames; 240 Hz physics, or __simHz = 60 as the game today).
//   node tests/sim.mjs            absolute (mode 1) and local (mode 0) on walk/run, the incline and the wall run
import * as M from '../js/math.js';
import { Rig, Agent, STEP } from '../js/runtime.js';
import { footGeometry, SlopeIK } from '../js/footik.js';
import { WallRun } from '../js/wallrun.js';
import { ground, groundBelow } from '../js/scene.js';
import { createSim } from '../js/sim.js';
import { loadNode } from './load.mjs';
import fs from 'fs';

const { contract, lower, upper } = loadNode();
const rig = new Rig(contract), geo = footGeometry(contract, rig);
const physics = JSON.parse(fs.readFileSync(new URL('../data/physics.json', import.meta.url)));
const blend = ([p, c], a) => ({ P: c.P.map((x, i) => M.lerp3(p.P[i], x, a)), R: c.R.map((x, i) => M.quatToMatrix(M.quatSlerp(M.matrixToQuat(p.R[i]), M.matrixToQuat(x), a))) });
const pct = (a, q) => { const s = [...a].sort((x, y) => x - y); return s[Math.min(s.length - 1, Math.floor(q * s.length))]; };
const sim = await createSim(physics, rig);
function rootGravity(a, dt) {  // as in the app
  const r = a.curRoot, g = groundBelow(r[0], r[2], r[1]);
  if (r[1] <= g + 1e-6 || (!(a.vy < 0) && r[1] - g <= 0.25)) { r[1] = g; a.vy = 0; return; }
  a.vy -= 9.81 * dt; r[1] += a.vy * dt; if (r[1] <= g) { r[1] = g; a.vy = 0; }
}
const scenarios = [['walk then run', [0, 0, -8], 0, (t) => [0, 1, t > 2]], ['run up the incline', [-8, 0, -1], 0, () => [0, 1, true]], ['wall run', [5, 0, 4], 0, () => [0, 1, true]]];
for (const mode of [1, 0]) for (const [name, at, yaw, drive] of scenarios) {
  const a = new Agent(rig, { clampCalf: true, calfLeeway: 0.02, horizon: 0.2 }), wr = new WallRun(rig, geo), ik = new SlopeIK(rig, geo);
  a.reset(at, yaw); a.rootCtl = wr; sim.mode = mode;
  const track = [], turn = [], anchor = [], cost = [], low = [];
  let frames = 0, started = false;
  for (let st = 0; st < 30 * 4; st++) {
    const [x, z, run] = drive(st / 30), landed = a.ctl && a.ctl.mode === 'land';
    a.setInput(landed ? 0 : x, landed ? 0 : z, run, null);
    const go = wr.preStep(a, { x, z }, STEP); if (go) a.step(lower, upper);
    if (a.ctl.mode === 'ground' || a.ctl.mode === 'land') { wr.collide(a); rootGravity(a, STEP); }
    const sn = a.snapshot();
    for (const al of [0.5, 1]) {
      let pose = blend(a.published(), al);
      const toe = [24, 40].map((o) => a.prevPub[o] + (a.pub[o] - a.prevPub[o]) * al), pin = [0, 1].map((k) => a.prevPin[k] + (a.pin[k] - a.prevPin[k]) * al);
      const v = a.mover.velocity, sp = Math.hypot(v.x, v.z), fwd = sp > 0.3 ? [v.x / sp, 0, v.z / sp] : [0, 0, 1];
      const wp = wr.render(pose, sn, al, 1 / 60, frames === 0, toe, pin, fwd);
      if (wp) pose = wp; else { pose = ik.solve(pose, toe, sn.pubRoot[1], (px, pz) => ground(px, pz).h, 1 / 60, frames === 0, pin, fwd); if (a.ctl.mode === 'land') pose = wr.blendLand(pose, sn, al, 1 / 60); }
      if (!started) { sim.reset(pose); started = true; } else cost.push(sim.step(pose, 1 / 60));
      const e = sim.errors(pose);
      if (frames > 5) { track.push(...e.track); turn.push(...e.turn); anchor.push(...e.anchor); }
      const sp2 = sim.pose(pose); low.push(Math.min(...[19, 23].map((b) => sp2.P[b][1])));
      frames++;
    }
  }
  const f = (v, d = 1) => v.toFixed(d);
  console.log(`mode ${mode} ${name.padEnd(20)} body to target p50 ${f(pct(track, 0.5) * 100, 2)} p99 ${f(pct(track, 0.99) * 100)} max ${f(Math.max(...track) * 100)} cm · rotation p99 ${f(pct(turn, 0.99) * 57.3)}° · joint anchor gap p99 ${f(pct(anchor, 0.99) * 100, 2)} max ${f(Math.max(...anchor) * 100)} cm · ${f(cost.reduce((x, y) => x + y, 0) / cost.length, 2)} ms/frame (max ${f(Math.max(...cost), 1)})`);
}
