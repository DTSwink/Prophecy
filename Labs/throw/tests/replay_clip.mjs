// Re-simulate a "Send to Claude" clip from its start snapshot and compare with the recorded poses.
//   node tests/replay_clip.mjs <clip.json>      (default: the newest clip in CLIPS, or clips/ next to the lab)
// A clip stored by the published page is gzip+base64 text (its row says encoding: 'gzip+base64'); both forms are read.
import fs from 'node:fs';
import zlib from 'node:zlib';
import path from 'node:path';
import { Rig, Agent, STEP } from '../js/runtime.js';
import { footGeometry } from '../js/footik.js';
import { WallRun } from '../js/wallrun.js';
import { loadNode } from './load.mjs';

const dir = process.env.CLIPS ? process.env.CLIPS.replace(/\/?$/, '/') : new URL('../clips/', import.meta.url).pathname;
const file = process.argv[2] || path.join(dir, fs.readFileSync(path.join(dir, 'latest.txt'), 'utf8').trim());
const raw = fs.readFileSync(file, 'utf8').trim();
const clip = JSON.parse(raw.startsWith('{') ? raw : zlib.gunzipSync(Buffer.from(raw, 'base64')).toString('utf8'));
const { contract, lower, upper } = loadNode();
const rig = new Rig(contract), a = new Agent(rig, clip.settings);
a.restore(clip.start);
const wr = clip.wallRun ? new WallRun(rig, footGeometry(contract, rig)) : null;
if (wr) a.rootCtl = wr;
let worst = 0;
for (const s of clip.steps.slice(1)) {
  const i = s.input, moving = Math.hypot(i.x, i.z) > 1e-6;
  a.setInput(i.x, i.z, i.run, moving ? Math.atan2(i.x, i.z) : null);
  if (!wr || wr.preStep(a, i, STEP)) a.step(lower, upper);
  if (wr && (a.ctl?.mode ?? 'ground') !== 'wall' && a.ctl?.mode !== 'slide') wr.collide(a);
  const w = a.published()[1].P;
  // root height follows the scene in the lab; compare horizontally and relative to the recorded root height
  const dy = s.root[1] - a.pubRoot[1];
  for (let b = 0; b < w.length; b++) worst = Math.max(worst, Math.hypot(w[b][0] - s.world[b][0], w[b][1] + dy - s.world[b][1], w[b][2] - s.world[b][2]));
}
console.log(path.basename(file), '-', 'snapshot ' + (clip.snapshot ?? '?'), '-', clip.steps.length, 'steps', `${clip.range[0] / clip.hz}s..${clip.range[1] / clip.hz}s`, '- replay max error', (worst * 1000).toFixed(3), 'mm');
