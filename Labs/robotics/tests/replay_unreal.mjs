// Replay of the Unreal hit capture through the lab's physics (lab/robotics, Nov 11). The lab's two simulated
// characters start from Unreal's recorded physical bodies and are driven, tick by tick, to Unreal's recorded NN poses
// (the "visible" pose, which already holds Unreal's root push, balancing, feedback ...). No lab NN runs, so the only
// thing compared is the physics port: servo, joints, damping, motors, the sword drive, contacts and the hit event's
// servo changes. Both characters hold their swords (testNN's begin_f2).
//   node tests/replay_unreal.mjs <capture.json> [first tick] [last tick]      (MAP=1: only check the frame mapping)
// Frames: Unreal world cm, Z up; lab world m, Y up: p_lab = W p_ue / 100 with W = (x, z, y) (a reflection). Bone
// axes: the rows of the lab matrix are W(the Unreal axes), the local Y negated (the lab's bone frames are the game's with
// local Y negated). Angular velocity (a pseudovector under the reflection): w_lab = -W w_ue (rad/s).
import * as M from '../js/math.js';
import { Rig } from '../js/runtime.js';
import { createSim, SIM_FLOOR_TOP } from '../js/sim.js';
import { ForearmStretch, AnkleLeeway, ANKLE } from '../js/limbrange.js';
import { HitEvent } from '../js/hitevent.js';
import { BLADE, attackBones } from '../js/attack.js';
import { loadNode } from './load.mjs';
import fs from 'fs';

const [capPath, t0Arg, t1Arg] = process.argv.slice(2);
for (const k of (process.env.GLOBALS || '').split(',').filter(Boolean)) globalThis[k] = true;  // e.g. GLOBALS=__noDamping,__linearBlend
globalThis.__simHz = +(process.env.SIMHZ || 60);  // Unreal's testNN steps once per 60 Hz frame: compare at 60 Hz (the lab's default is 240)
if (process.env.FLOORY) globalThis.__floorY = Number(process.env.FLOORY);  // metres, e.g. -0.005 (testNN Floor_0 top)
const cap = JSON.parse(fs.readFileSync(capPath, 'utf8')), rows = cap.rows;
const A = 'BP_ProphecyManualPoseAgent_C_0', V = 'BP_ProphecyManualPoseAgent_C_3';
const { contract } = loadNode(), rig = new Rig(contract);
const physics = JSON.parse(fs.readFileSync(new URL('../data/physics.json', import.meta.url)));
const sim = await createSim(physics, rig);
const W = (v) => [v[0], v[2], v[1]];
const F = [1, -1, 1];
const mapRot = (q) => { const r = M.quatToMatrix(q), rows3 = [0, 1, 2].map((k) => M.scale(W([r[3 * k], r[3 * k + 1], r[3 * k + 2]]), F[k])); return M.matrixToQuat([...rows3[0], ...rows3[1], ...rows3[2]]); };
const mapP = (p) => M.scale(W(p), 0.01);
const mapW = (w) => M.scale(W(w), -1);
// an agent's recorded pose -> lab pose { P, R } over the rig's bones (bones absent from the capture keep a neutral fill)
function labPose(rec, key) {
  const P = rig.names.map(() => [0, 0, 0]), R = rig.names.map(() => [1, 0, 0, 0, 1, 0, 0, 0, 1]);
  for (const [b, v] of Object.entries(rec[key])) { const i = rig.names.indexOf(b); if (i < 0) continue; P[i] = mapP(v); R[i] = M.quatToMatrix(mapRot(v.slice(3, 7))); }
  // the toes (not captured) on their feet, as the rest offsets
  for (const l of rig.limbs) { P[l.toe] = P[l.end]; R[l.toe] = R[l.end]; }
  return { P, R };
}
function setBodies(bodies, rec) {
  const J = sim.J, tp = new J.RVec3(0, 0, 0), tq = new J.Quat(0, 0, 0, 1), tv = new J.Vec3(0, 0, 0), tw = new J.Vec3(0, 0, 0);
  bodies.forEach((b, i) => {
    const name = rig.names[sim.phys.bodies[i].bone], s = rec.physical[name]; if (!s) return;
    const p = mapP(s), q = mapRot(s.slice(3, 7)), v = M.scale(W(s.slice(7, 10)), 0.01), w = mapW(s.slice(10, 13));
    tp.Set(...p); tq.Set(...q); sim.bi.SetPositionAndRotation(b.GetID(), tp, tq, J.EActivation_Activate);
    tv.Set(...v); tw.Set(...w); sim.bi.SetLinearAndAngularVelocity(b.GetID(), tv, tw);
  });
}
const t0 = +(t0Arg || rows[30].tick), t1 = +(t1Arg || rows[rows.length - 1].tick);
const ti = new Map(rows.map((r, i) => [r.tick, i]));
let i0 = ti.get(t0); if (i0 === undefined) i0 = 30;
const at = (i, who) => rows[i].agents[who];
// ---- start: both characters on Unreal's bodies, swords in hand
sim.mode = 1; sim.magReset();
const vp0 = labPose(at(i0, V), 'visible'), ap0 = labPose(at(i0, A), 'visible');
sim.reset(vp0); sim.setSword(sim, BLADE);
sim.foeEnsure(); sim.setFoePose(ap0, BLADE);
setBodies(sim.bodies, at(i0, V)); setBodies(sim.foe.bodies, at(i0, A));
sim.placeBlade(sim); sim.placeBlade(sim.foe);
const anchors = sim.errors(vp0).anchor;
console.log(`frame mapping check at tick ${rows[i0].tick}: player joint anchor gap max ${(Math.max(...anchors) * 100).toFixed(2)} cm (mean ${(anchors.reduce((a, b) => a + b, 0) / anchors.length * 100).toFixed(2)})`);
if (process.env.MAP) process.exit(0);
// ---- the attacks: Unreal's hits (the victim's 'last attack #'); each attack's window (start, first hit, end) is
// estimated around its hit tick for the attacker's own switches (joint damping 0, calves on bodies, the self mask)
const hits = []; for (let i = 1; i < rows.length; i++) { const a = at(i, V).vars['last attack #'], b = at(i - 1, V).vars['last attack #']; if (a !== b && b !== null && b !== undefined) hits.push(i); }
const PRE = +(process.env.PRE || 20), POST = +(process.env.POST || 20);
const attackAt = (i) => hits.find((h) => i >= h - PRE && i <= h + POST);
const hitEv = new HitEvent(sim), bones = new Set(attackBones('hookL'));
const B = ['pelvis', 'spine_05', 'head', 'hand_l', 'hand_r'], bi = B.map((n) => sim.bodyOf(n));
const headW = [];
const nb = sim.phys.bodies.length, err = [], devLab = [], devUe = [], labHits = [], atk = [], headSp = [], twist = [], calm = {};
let lastAttack = null;
const stretch = new ForearmStretch(rig), vicAnkle = new AnkleLeeway(), atkAnkle = new AnkleLeeway();
for (let i = i0 + 1; i < rows.length && rows[i].tick <= t1; i++) {
  const vp = labPose(at(i, V), 'visible'), ap = labPose(at(i, A), 'visible'), h = attackAt(i);
  if (!process.env.NORANGE) {  // the attacker's forearm stretch over its (estimated) attack window, with the 0.3 s return
    if (h !== undefined && (!stretch.s || stretch.returning)) stretch.begin();
    if (h === undefined && stretch.s && stretch.s.attack) stretch.end(ap, ['hand_l', 'hand_r'].map((b) => sim.limbLength(sim.foe, b)));
    stretch.advance(rows[i].dt || 1 / 60); if (stretch.returning && stretch.weight() <= 0) stretch.cancel();
  }
  sim.setFoePose(stretch.physicalTarget(ap), BLADE);
  sim.setFoeDamping(h !== undefined ? 0 : 100); sim.setCalvesLoco(sim.foe, h === undefined); sim.setSelfMask(sim.foe, h !== undefined && i < h);
  if (!process.env.NORANGE) {  // the ankles' calf leeway (2 cm; the attacker's attack: 0, eased), its wrists
    const dt = rows[i].dt || 1 / 60;
    vicAnkle.request(ANKLE.loco); vicAnkle.advance(dt); atkAnkle.request(h !== undefined ? ANKLE.attack : ANKLE.loco); atkAnkle.advance(dt);
    for (const f of ['foot_l', 'foot_r']) { sim.setLimbRange(sim, f, ...vicAnkle.range()); sim.setLimbRange(sim.foe, f, ...atkAnkle.range()); }
    ['hand_l', 'hand_r'].forEach((w, k) => sim.setLimbRange(sim.foe, w, ...stretch.range(k)));
  }
  sim.step(vp, rows[i].dt || 1 / 60);
  // the hit event from the lab's own contacts (gated by the hook's attacking bodies, inside an attack's window)
  // Armed: Unreal's gate opens with the attack's Armed latch, not recorded; the hit fires at its first armed contact, so
  // contacts count from GATE ticks before Unreal's hit (default 0)
  if (h !== undefined && i >= h - +(process.env.GATE || 0) && sim.foeContacts) for (const c of sim.foeContacts.values()) {
    if (c.p >= nb) continue;
    const attacker = c.f >= nb ? 'sword' : rig.names[sim.phys.bodies[c.f].bone]; if (!bones.has(attacker)) continue;
    const fb = c.f >= nb ? sim.foe.blade : sim.foe.bodies[c.f], v = fb.GetLinearVelocity();
    const ev = hitEv.contact({ attack: h, grace: false, family: 'hookL', attackerBone: attacker, victimBone: rig.names[sim.phys.bodies[c.p].bone], attackerVel: [v.GetX(), v.GetY(), v.GetZ()], victimVel: sim.bodyVelocity(c.p), rel: c.rel }, { ...(process.env.NOTWIST ? { lateral: [] } : {}), ...(process.env.DF ? { df: process.env.DF.split(',').map(Number) } : {}) });
    if (ev) labHits.push({ i, h, victim: ev.victim, attacker: ev.attacker });
  }
  if ((i - i0) % 2 === 0) hitEv.step(null, 1 / 30);
  // errors: lab body vs Unreal body (both physical), and each side's body vs its target (Unreal's visible pose)
  const ue = at(i, V).physical, st = sim.bodies;
  err.push(bi.map((k, j) => { const o = st[k].GetPosition(), u = mapP(ue[B[j]]); return Math.hypot(o.GetX() - u[0], o.GetY() - u[1], o.GetZ() - u[2]) * 100; }));
  devLab.push(bi.map((k, j) => { const o = st[k].GetPosition(), t = vp.P[rig.names.indexOf(B[j])]; return Math.hypot(o.GetX() - t[0], o.GetY() - t[1], o.GetZ() - t[2]) * 100; }));
  devUe.push(B.map((b) => M.len(M.sub(mapP(ue[b]), mapP(at(i, V).visible[b]))) * 100));
  if (!hits.some((hh) => i >= hh - 15 && i <= hh + 45)) {  // calm frames: every body's angle to its target, lab and Unreal
    const qa = (a, c) => 2 * Math.acos(Math.min(1, Math.abs(a[0] * c[0] + a[1] * c[1] + a[2] * c[2] + a[3] * c[3]))) * 57.2958;
    for (const [who, bodies, rec, pose] of [['atk', sim.foe.bodies, at(i, A), ap], ['vic', sim.bodies, at(i, V), vp]]) bodies.forEach((bd, k) => {
      const n = rig.names[sim.phys.bodies[k].bone], r = bd.GetRotation(), t = M.matrixToQuat(pose.R[sim.phys.bodies[k].bone]);
      const key = `${who} ${n}`; (calm[key] = calm[key] || []).push([qa([r.GetX(), r.GetY(), r.GetZ(), r.GetW()], t), qa(mapRot(rec.physical[n].slice(3, 7)), t)]); });
  }
  {  // the feet's lowest box corner (cm above the floor top), lab / Unreal
    const low = (p, q, sh) => { let m = 1e9; for (const a of [-1, 1]) for (const b of [-1, 1]) for (const c of [-1, 1]) m = Math.min(m, p[1] + M.quatRotate(q, M.add(sh.p, M.quatRotate(sh.q, [a * sh.half[0], b * sh.half[1], c * sh.half[2]])))[1]); return m; };
    for (const [who, bodies, rec] of [['atk', sim.foe.bodies, at(i, A)], ['vic', sim.bodies, at(i, V)]]) for (const f of ['foot_l', 'foot_r']) {
      const k = sim.bodyOf(f), sh = sim.phys.bodies[k].shapes[0], b = bodies[k], bp = b.GetPosition(), bq = b.GetRotation(), u = rec.physical[f];
      const fy = (globalThis.__floorY ?? SIM_FLOOR_TOP) * 100;
      ((globalThis.feet = globalThis.feet || {})[who + ' ' + f] = globalThis.feet[who + ' ' + f] || []).push([low([bp.GetX(), bp.GetY(), bp.GetZ()], [bq.GetX(), bq.GetY(), bq.GetZ(), bq.GetW()], sh) * 100 - fy, low(mapP(u), mapRot(u.slice(3, 7)), sh) * 100 + 0.5]);
    }
  }
  { const k = sim.bodyOf('hand_l'), r = sim.foe.bodies[k].GetRotation(), w = sim.foe.bodies[k].GetAngularVelocity();
    twist.push({ q: [r.GetX(), r.GetY(), r.GetZ(), r.GetW()], t: M.matrixToQuat(ap.P ? ap.R[rig.names.indexOf('hand_l')] : null), u: mapRot(at(i, A).physical.hand_l.slice(3, 7)),
      w: Math.hypot(w.GetX(), w.GetY(), w.GetZ()) * 57.2958, uw: M.len(at(i, A).physical.hand_l.slice(10, 13)) * 57.2958 }); }
  { const hv = st[sim.bodyOf('head')].GetLinearVelocity(); headSp.push([Math.hypot(hv.GetX(), hv.GetY(), hv.GetZ()), M.len(ue.head.slice(7, 10)) / 100]); }
  { const hw = st[sim.bodyOf('head')].GetAngularVelocity(); headW.push([[hw.GetX(), hw.GetY(), hw.GetZ()], mapW(ue.head.slice(10, 13))]); }  // the head's angular velocity (jiggle)
  // the attacker's left arm: lab and Unreal off their (shared) targets, and lab vs Unreal body speed
  const fa = sim.foe.bodies, ua = at(i, A);
  atk.push(['lowerarm_l', 'hand_l'].flatMap((n) => { const k = sim.bodyOf(n), o = fa[k].GetPosition(), t = ap.P[rig.names.indexOf(n)], v = fa[k].GetLinearVelocity();
    return [Math.hypot(o.GetX() - t[0], o.GetY() - t[1], o.GetZ() - t[2]) * 100, M.len(M.sub(mapP(ua.physical[n]), mapP(ua.visible[n]))) * 100, Math.hypot(v.GetX(), v.GetY(), v.GetZ()), M.len(ua.physical[n].slice(7, 10)) / 100]; }));
}
{
  const cols = ['lowerarm_l off (lab/UE cm)', 'hand_l off (lab/UE cm)', 'hand_l speed (lab/UE m/s)'], sel = [[0, 1], [4, 5], [6, 7]];
  console.log('the attacker\'s left arm around Unreal\'s hits (median over hits), ticks -8 -6 -4 -2 0 +2 +4:');
  sel.forEach(([a, c], s) => console.log(`  ${cols[s].padEnd(27)} ` + [-8, -6, -4, -2, 0, 2, 4].map((k) => { const v = hits.map((h) => atk[h + k - i0 - 1]).filter(Boolean); const med = (j) => { const x = v.map((r) => r[j]).sort((p, q) => p - q); return x[Math.floor(x.length / 2)]; }; return `${med(a).toFixed(1)}/${med(c).toFixed(1)}`; }).join('  ')));
}
const mean = (a) => a.reduce((x, y) => x + y, 0) / Math.max(1, a.length);
console.log(`replayed ticks ${t0}..${Math.min(t1, rows[rows.length - 1].tick)} (${err.length}); Unreal hits ${hits.length}, lab first contacts ${labHits.length}`);
console.log('lab body vs Unreal body (cm): mean / p95 / max per body, whole run');
B.forEach((b, j) => { const v = err.map((e) => e[j]).sort((x, y) => x - y); console.log(`  ${b.padEnd(9)} ${mean(v).toFixed(2)} / ${v[Math.floor(v.length * 0.95)].toFixed(2)} / ${v[v.length - 1].toFixed(2)}`); });
const Wn = [[0, 5], [5, 10], [10, 20], [20, 30], [30, 45], [45, 60]];
console.log('off its target after each Unreal hit (cm), windows 0-5 5-10 10-20 20-30 30-45 45-60: Unreal / lab replay');
B.forEach((b, j) => console.log(`  ${b.padEnd(9)} ` + Wn.map(([a, c]) => { const ix = hits.flatMap((h) => { const r = []; for (let k = a; k < c; k++) { const n = h + k - i0 - 1; if (n >= 0 && n < err.length) r.push(n); } return r; });
  return `${mean(ix.map((n) => devUe[n][j])).toFixed(1)}/${mean(ix.map((n) => devLab[n][j])).toFixed(1)}`; }).join('  ')));
{
  const qang = (a, c) => 2 * Math.acos(Math.min(1, Math.abs(a[0] * c[0] + a[1] * c[1] + a[2] * c[2] + a[3] * c[3]))) * 57.2958;
  const pct = (v, q) => { const s = [...v].sort((x, y) => x - y); return s[Math.min(s.length - 1, Math.floor(q * s.length))]; };
  let fl = 0, fu = 0; for (let n = 1; n < twist.length; n++) { if (qang(twist[n].q, twist[n - 1].q) > 60) fl++; if (qang(twist[n].u, twist[n - 1].u) > 60) fu++; }
  const W2 = [[-10, 0], [0, 10], [10, 20], [20, 40], [40, 60]];
  console.log(`attacker hand_l rotation: frames with a >60 deg turn lab ${fl} / Unreal ${fu}; windows ${W2.map(([a, c]) => `${a}..${c}`).join(' ')}`);
  const row = (name, f) => console.log(`  ${name.padEnd(40)}` + W2.map(([a, c]) => { const v = hits.flatMap((h) => { const r = []; for (let k = a; k < c; k++) { const n = h + k - i0 - 1; if (n >= 0 && n < twist.length) r.push(f(twist[n])); } return r; }); return `${pct(v, 0.5).toFixed(0)}/${pct(v, 0.95).toFixed(0)}`.padStart(10); }).join(''));
  row('lab angular speed deg/s (median/p95)', (x) => x.w); row('Unreal angular speed (median/p95)', (x) => x.uw);
  row('lab vs NN target angle deg', (x) => qang(x.q, x.t)); row('Unreal vs NN target angle deg', (x) => qang(x.u, x.t)); row('lab vs Unreal body angle deg', (x) => qang(x.q, x.u));
}
console.log('calm frames (away from hits), each body\'s angle to its NN target, median deg lab / Unreal:');
{ const med = (v) => { const s = [...v].sort((x, y) => x - y); return s[Math.floor(s.length / 2)]; };
  const ks = Object.keys(calm); for (let j = 0; j < ks.length; j += 6) console.log('  ' + ks.slice(j, j + 6).map((k) => `${k} ${med(calm[k].map((x) => x[0])).toFixed(1)}/${med(calm[k].map((x) => x[1])).toFixed(1)}`).join('  ')); }
console.log('per hit, the kick and the recovery: head speed (m/s) lab/UE at +1 +2 +3 +4 · head lab-vs-UE error (cm) at -1 +2 +5 +10 +20 +30');
for (const h of hits) { const n = (k) => h + k - i0 - 1; if (n(30) >= err.length) continue;
  console.log(`  ${String(rows[h].tick).padStart(5)} ${String(at(h, V).vars['victim body']).padEnd(9)} ${[1, 2, 3, 4].map((k) => `${headSp[n(k)][0].toFixed(1)}/${headSp[n(k)][1].toFixed(1)}`).join(' ')}  ·  ${[-1, 2, 5, 10, 20, 30].map((k) => err[n(k)][2].toFixed(1).padStart(5)).join(' ')}`); }
const tw = hitEv.events.map((e) => e.twists), tv = hitEv.events.filter((e) => e.twists).map((e) => Math.abs(e.twist));
console.log(`head twists: ${tw.reduce((a, b) => a + b, 0)} over ${hitEv.events.length} attacks (per attack ${tw.join(' ')}); last twist per attack ${tv.map((x) => x.toFixed(0)).join(' ')} deg/s; trunk contacts per attack ${hitEv.events.map((e) => e.trunk).join(' ')}`);
console.log('per hit: Unreal tick, victim body | lab first contact (ticks from Unreal\'s), victim body | max lab-vs-Unreal error over the next 30 ticks (pelvis spine_05 head hand_l hand_r, cm)');
for (const h of hits) {
  const l = labHits.find((x) => x.h === h), w = []; for (let k = 0; k < 30; k++) { const n = h + k - i0 - 1; if (n >= 0 && n < err.length) w.push(err[n]); }
  if (!w.length) continue;
  console.log(`  ${String(rows[h].tick).padStart(5)} ${String(at(h, V).vars['victim body']).padEnd(9)} | ${l ? `${(l.i - h >= 0 ? '+' : '') + (l.i - h)} ${l.victim}` : 'none'.padEnd(5)} | ${B.map((_, j) => Math.max(...w.map((e) => e[j])).toFixed(1).padStart(5)).join(' ')}`);
}
{ const q = (v, f) => { const x = [...v].sort((a, b) => a - b); return x[Math.floor(f * (x.length - 1))].toFixed(2); };
  console.log('feet: lowest box corner above the floor top (cm), p1 / p10 / median, lab | Unreal');
  for (const [k, v] of Object.entries(globalThis.feet || {})) console.log(`  ${k.padEnd(12)} ${q(v.map((x) => x[0]), 0.01)} / ${q(v.map((x) => x[0]), 0.1)} / ${q(v.map((x) => x[0]), 0.5)}  |  ${q(v.map((x) => x[1]), 0.01)} / ${q(v.map((x) => x[1]), 0.1)} / ${q(v.map((x) => x[1]), 0.5)}`); }
{ // head jiggle after each hit: reversals of the head's angular velocity (consecutive ticks pointing > 90 deg apart, both
  // over 1 rad/s) in the 45 ticks after the hit, and the mean angular velocity change per tick (rad/s), lab / Unreal
  let rl = 0, ru = 0, al = 0, au = 0, c = 0;
  for (const h of hits) for (let k = h - i0; k < h - i0 + 45 && k < headW.length; k++) {
    if (k < 1) continue;
    const [l0, u0] = headW[k - 1], [l1, u1] = headW[k];
    const rev = (a, b) => M.len(a) > 1 && M.len(b) > 1 && M.dot(a, b) < 0;
    if (rev(l0, l1)) rl++; if (rev(u0, u1)) ru++;
    al += M.len(M.sub(l1, l0)); au += M.len(M.sub(u1, u0)); c++;
  }
  console.log(`head jiggle, 45 ticks after each hit: angular velocity reversals lab ${rl} / Unreal ${ru} (over ${hits.length} hits) · mean change per tick ${(al / c).toFixed(2)} / ${(au / c).toFixed(2)} rad/s`);
}
