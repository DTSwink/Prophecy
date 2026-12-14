import fs from 'node:fs';
import { stepLocomotion, predictFutureRoots, newMoverState } from '../js/mover.js';
const L = fs.readFileSync(process.argv[2], 'utf8').trim().split('\n');
const s = newMoverState(0, 0, 0); let mp = 0, my = 0, mf = 0, resp = 0;
for (let i = 0; i < L.length; i += 2) {
  const a = L[i].split(' ').map(Number), b = L[i + 1].split(' ').slice(1).map(Number);
  const intent = { mode: a[0], speed_direction: a[1], speed_amplitude: a[2], orientation_yaw: a[3], speed_scale: 1, turn_scale: 1 };
  const f = predictFutureRoots(s, intent, 1 / 30)[7];
  mf = Math.max(mf, Math.hypot(f.x - a[7], f.z - a[8]), Math.abs(f.yaw - a[9]));
  stepLocomotion(s, intent, 1 / 30);
  mp = Math.max(mp, Math.hypot(s.position.x - b[0], s.position.z - b[1]), Math.hypot(s.velocity.x - b[2], s.velocity.z - b[3]));
  my = Math.max(my, Math.abs(s.yaw - b[4])); if (s.response !== b[6]) resp++;
  // re-sync to the C++ state so one tiny difference does not hide later ones
  Object.assign(s, { position: { x: b[0], z: b[1] }, velocity: { x: b[2], z: b[3] }, yaw: b[4], previous_yaw: b[5] });
}
console.log('steps', L.length / 2, 'max pos/vel err', mp, 'yaw err', my, 'future err', mf, 'response mismatches', resp);
