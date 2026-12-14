// lab/throw: thrown sword and spear against the target slab on each surface (hard / soft / flesh), at 240 Hz (the
// labs) and 60 Hz (the game today), with the Big Throw launch (18.34 m/s, 14°/frame twist, air model).
//   node tests/throw.mjs [speed m/s] [distance m]
// Prints, per case: whether it pierced (and the gate values), depth reached, when it stopped / went through /
// came out, the 5-frame cap, the joint's transverse error and the blade's turn while in the cut, and the cost.
import fs from 'fs';
import * as M from '../js/math.js';
import { Rig } from '../js/runtime.js';
import { createSim } from '../js/sim.js';
import { Pierce, MATTERS, TARGET, BIG_THROW, aim } from '../js/pierce.js';
import { loadNode } from './load.mjs';

const { contract } = loadNode();
const rig = new Rig(contract);
const physics = JSON.parse(fs.readFileSync(new URL('../data/physics.json', import.meta.url)));
const weapons = JSON.parse(fs.readFileSync(new URL('../data/weapons.json', import.meta.url)));
const SPEED = +(process.argv[2] || BIG_THROW.speed), DIST = +(process.argv[3] || 8);


const rows = [];
for (const hz of [240, 60]) {
  globalThis.__simHz = hz;
  const sim = await createSim(physics, rig); sim.park();
  const pierce = new Pierce(sim, weapons);
  for (const kind of ['sword', 'spear']) for (let matter = 0; matter < 3; matter++) {
    pierce.clear(); pierce.surface = matter;
    const face = TARGET.center[2] - TARGET.half[2], hitAt = [TARGET.center[0], 1.2, face];
    const tipOff = weapons[kind].cut.hilt + weapons[kind].cut.bladeLength;
    let from = [hitAt[0], 1.5, face - DIST], vel = aim(from, hitAt, SPEED);
    from = M.sub(from, M.scale(vel, tipOff / SPEED));   // the pivot behind, so the tip starts at `from`
    const w = pierce.throw(kind, from, vel);
    let axis0 = null, turn = 0, frames = 0, cost = [], first = null, over = 0, final = null;
    for (let f = 0; f < 180; f++) {
      const t0 = performance.now(); sim.stepFree(1 / 60); pierce.endFrame(); cost.push(performance.now() - t0); frames++;
      if (!pierce.list.includes(w)) break;
      const r = w.body.GetRotation(), ax = M.quatRotate([r.GetX(), r.GetY(), r.GetZ(), r.GetW()], [0, 0, 1]);
      if (w.cut && (!first || first === w.cut)) {  // the first cut only (a spear through the slab can pierce the floor next)
        first = w.cut; if (!axis0) axis0 = ax; turn = Math.max(turn, Math.acos(Math.min(1, M.dot(ax, axis0))) * 180 / Math.PI);
        if (!w.cut.pass) over = Math.max(over, -w.cut.travel); final = w.cut.depthCm();
      }
    }
    const ev = w.log.events, pk = ev.find((e) => e.pierce), hit = ev.find((e) => e.hit);
    const out = ev.find((e) => e.release), stop = ev.find((e) => e.stopped !== undefined), cap = ev.find((e) => e.capped !== undefined);
    const cut = w.cut;
    rows.push({ hz, kind, surface: MATTERS[matter],
      hit: hit ? `${hit.hit} d${hit.depth} v${hit.along} ${hit.angle}°` : 'none',
      pierce: pk ? `${pk.speed} m/s in ${pk.depthCm} cm` : '-',
      result: out ? `${out.release} @${out.afterS}s (${out.axialSpeed} m/s)` : stop ? `stopped @${stop.afterS}s` : first ? 'in' : 'free',
      endCm: out ? '-' : final === null ? '-' : +final.toFixed(2), hiltOverMm: first && !first.pass ? +(over * 1000).toFixed(1) : '-',
      cap: cap ? `${cap.capped} cm` : '-',
      sideMm: first ? +(first.sideMax * 1000).toFixed(2) : '-', turnDeg: +turn.toFixed(2),
      ms: +(cost.reduce((a, b) => a + b, 0) / cost.length).toFixed(3) });
  }
}
console.table(rows);
