// Procedural conversational body layer (no mocap, no licences): runs on top of the game idle, under the Unreal head.
//  - alive: breathing (inhale before phrases), slow weight shifts with planted feet (leg IK), posture shifts at turns
//  - gestures: gesture units timed on stressed words (prep ~0.45 s before the stroke, beats on later prominent words,
//    hold between close phrases, retract at pauses / turn end); form + energy chosen from the script emotions
//  - pointing aims the eye -> fingertip line at the partner (how observers actually read pointing)
//  - listener self-touch adaptors (chin, hip, wrist hold, neck, nose) chosen by mood
// Everything is deterministic (seeded per character): the same scene always plays the same way.
import * as THREE from 'three';

const V = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z);
const Q = () => new THREE.Quaternion();
const _q1 = Q(), _q2 = Q(), _q3 = Q(), _v1 = V(), _v2 = V(), _v3 = V(), _v4 = V();
const smooth = (x) => { x = Math.min(Math.max(x, 0), 1); return x * x * (3 - 2 * x); };
const smoother = (x) => { x = Math.min(Math.max(x, 0), 1); return x * x * x * (x * (6 * x - 15) + 10); };
function rng(seed) { let s = seed >>> 0; return () => { s = (s + 0x6D2B79F5) >>> 0; let t = s; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }
const pick = (r, items) => { const tot = items.reduce((a, [, w]) => a + w, 0); let x = r() * tot; for (const [k, w] of items) { x -= w; if (x <= 0) return k; } return items[0][0]; };

const worldPos = (b, out = V()) => b.getWorldPosition(out);
const worldQuat = (b, out = Q()) => b.getWorldQuaternion(out);
// rotate a bone by a WORLD-space rotation (children follow)
function rotateWorld(b, qw) {
  b.updateWorldMatrix(true, false); const bw = worldQuat(b, _q1), pw = worldQuat(b.parent, _q2).invert();
  b.quaternion.copy(pw.multiply(_q3.copy(qw).multiply(bw))); b.updateMatrixWorld(true);
}
function setWorldQuat(b, qw) { b.parent.updateWorldMatrix(true, false); const pw = worldQuat(b.parent, _q2).invert(); b.quaternion.copy(pw.multiply(qw)); b.updateMatrixWorld(true); }
function fromTo(b, from, to) { if (from.lengthSq() < 1e-10 || to.lengthSq() < 1e-10) return; rotateWorld(b, _q3.setFromUnitVectors(from.clone().normalize(), to.clone().normalize())); }

// emotion -> arousal (energy, size, speed) and valence (open vs closed forms)
const AROUSAL = { HAPPY: 0.6, WARM: 0.35, SKEPTIC: 0.35, SURPRISE: 0.75, OFFENDED: 0.8, EXASPERATED: 0.65, SMUG: 0.3, THINK: 0.15, INDIGNANT: 0.85 };
// gesture forms per mood (speaker), weights
const FORMS = {
  NEUTRAL: [['offer', 3], ['beatHand', 4], ['open2', 1.5], ['none', 2.5]],
  HAPPY: [['offer', 3], ['open2', 3], ['beatHand', 2], ['none', 1]],
  WARM: [['offer', 3], ['chest', 2], ['open2', 1.5], ['beatHand', 2], ['none', 1.5]],
  SKEPTIC: [['dismiss', 2], ['offer', 1.5], ['beatHand', 2], ['none', 2]],
  SURPRISE: [['open2', 3], ['shrug', 1.5], ['offer', 1]],
  OFFENDED: [['point', 2.5], ['dismiss', 2], ['open2', 1.5], ['chest', 1.5]],
  EXASPERATED: [['shrug', 3], ['offer', 2], ['chest', 1.5], ['dismiss', 1]],
  SMUG: [['beatHand', 2], ['dismiss', 1], ['none', 3]],
  THINK: [['chin', 2.5], ['beatHand', 1], ['none', 3]],
  INDIGNANT: [['point', 2], ['open2', 2], ['chest', 2], ['shrug', 1]],
};
const ADAPTORS = {  // listener self-touch per mood
  NEUTRAL: [['wrist', 3], ['nose', 1], ['hip', 1.5], ['none', 3]],
  THINK: [['chin', 4], ['wrist', 1], ['none', 1]],
  SKEPTIC: [['hip', 3], ['chin', 1.5], ['wrist', 1], ['none', 1]],
  SMUG: [['hip', 4], ['wrist', 1], ['none', 1]],
  EXASPERATED: [['neck', 3], ['nose', 1.5], ['hip', 1], ['none', 1]],
  OFFENDED: [['hip', 2.5], ['wrist', 1.5], ['none', 1]],
  INDIGNANT: [['hip', 2], ['neck', 1], ['none', 1]],
  HAPPY: [['wrist', 2], ['none', 3]],
  WARM: [['wrist', 3], ['chin', 1], ['none', 2]],
  SURPRISE: [['none', 3], ['nose', 1]],
};

// finger presets: [curl01, curl02, curl03] per finger (rad), thumb likewise; spread for knuckles
const HANDS = {
  // relative to the bind hand, which is already relaxed-curled (~15-20 deg per joint): negative = straighten
  open: { index: [-0.2, -0.28, -0.15], middle: [-0.18, -0.25, -0.15], ring: [-0.12, -0.2, -0.12], pinky: [-0.06, -0.15, -0.1], thumb: [-0.15, -0.1, 0], spread: 0.1 },
  soft: { index: [0.22, 0.32, 0.2], middle: [0.3, 0.38, 0.25], ring: [0.38, 0.45, 0.3], pinky: [0.45, 0.5, 0.32], thumb: [0.1, 0.2, 0.2], spread: 0.04 },
  point: { index: [-0.15, -0.2, -0.1], middle: [1.25, 1.45, 0.9], ring: [1.3, 1.5, 0.9], pinky: [1.3, 1.5, 0.9], thumb: [0.35, 0.65, 0.55], spread: 0 },
  // "two" the French/Occitan way: thumb + index up, the rest folded
  two: { index: [-0.15, -0.2, -0.1], middle: [1.3, 1.5, 0.9], ring: [1.3, 1.5, 0.9], pinky: [1.3, 1.5, 0.9], thumb: [-0.35, -0.2, -0.1], spread: 0.05 },
  grip: { index: [0.7, 0.85, 0.5], middle: [0.75, 0.9, 0.55], ring: [0.8, 0.95, 0.55], pinky: [0.85, 0.95, 0.55], thumb: [0.25, 0.45, 0.4], spread: 0 },
  touch: { index: [0.25, 0.4, 0.3], middle: [0.35, 0.5, 0.35], ring: [0.45, 0.6, 0.4], pinky: [0.55, 0.65, 0.45], thumb: [0.15, 0.3, 0.3], spread: 0.02 },
};
const FINGERS = ['index', 'middle', 'ring', 'pinky', 'thumb'];

export function createBody(C, bindScene, partner, script, id) {
  const B = C.bones, sides = { r: +1, l: -1 };
  // ---- bind-pose measurements (from the untouched glTF scene) ----
  bindScene.updateMatrixWorld(true);
  const bindBones = {}; bindScene.traverse((o) => { if (o.isBone) bindBones[o.name] = o; });
  const fing = {};
  for (const s of ['r', 'l']) {
    const bb = (n) => bindBones[n + '_' + s], wp = (n) => worldPos(bb(n), V());
    const hand = wp('hand'), fdir = wp('middle_01').sub(hand).normalize();
    const across = wp('index_01').sub(wp('pinky_01')).normalize();
    let palm = V().crossVectors(fdir, across).normalize();
    const toBody = V(-hand.x, 0, 0).normalize(); if (palm.dot(toBody) < 0) palm.negate();  // bind A-pose: palms face the thighs
    const hq = worldQuat(bb('hand'), Q()).invert();
    fing[s] = { fdirL: fdir.clone().applyQuaternion(hq), palmL: palm.clone().applyQuaternion(hq), joints: [] };
    for (const f of FINGERS) for (let j = 1; j <= 3; j++) {
      const n = `${f}_0${j}_${s}`, b = bindBones[n], nxt = j < 3 ? bb(`${f}_0${j + 1}`) : null; if (!b) continue;
      const p = worldPos(b, V()), d = nxt ? worldPos(nxt, V()).sub(p) : p.clone().sub(worldPos(b.parent, V()));
      d.normalize(); const bq = worldQuat(b, Q()).invert();
      let ax = V().crossVectors(d, palm).normalize();
      if (f === 'thumb') ax = V().crossVectors(d, palm.clone().add(fdir.clone().multiplyScalar(0.3))).normalize();
      fing[s].joints.push({ f, j, b: B[n], bind: b.quaternion.clone(), curlL: ax.applyQuaternion(bq), spreadL: palm.clone().applyQuaternion(bq),
        k: f === 'index' ? 1 : f === 'middle' ? 0 : f === 'ring' ? -1 : f === 'pinky' ? -2 : 0 });
    }
  }
  const len = (a, b) => worldPos(bindBones[a], V()).distanceTo(worldPos(bindBones[b], V()));
  const ARM = { upper: len('upperarm_r', 'lowerarm_r'), lower: len('lowerarm_r', 'hand_r') };

  // ---- character frame ----
  const frame = () => {
    const F = V(0, 0, 1).applyQuaternion(C.root.quaternion).setY(0).normalize(), U = V(0, 1, 0), R = V().crossVectors(F, U).normalize();
    return { F, U, R };
  };

  // ---- emotion envelopes (script events; same timing rules as the face) ----
  const emos = script.emotions.filter((e) => e.char === id).map((e) => ({ ...e, rel: e.speaking ? 1.5 : 2.5 }));
  function moodAt(t) {
    let best = 'NEUTRAL', bw = 0.15, ar = 0;
    for (const e of emos) {
      const w = (t < e.on ? 0 : t < e.on + e.attack ? (t - e.on) / e.attack : t < e.off ? 1 : Math.max(0, 1 - (t - e.off) / e.rel)) * e.intensity;
      if (w > bw) { bw = w; best = e.preset; }
      ar = Math.max(ar, w * (AROUSAL[e.preset] || 0.3));
    }
    return { mood: best, w: bw, arousal: ar };
  }

  // which of my hands is on my partner's side (pointing / offering toward them uses that hand)
  const f0 = frame(); const toPartner = partner.root.position.clone().sub(C.root.position);
  const partnerSide = toPartner.dot(f0.R) > 0 ? 'r' : 'l';
  // ---- plan (deterministic) ----
  const r = rng(id === 'S1' ? 1201 : 3407);
  const lines = script.lines, T = script.T;
  const events = [];  // {kind, side, t0 (prep start), ts (first stroke), strokes[], tEnd (retract start), tOut (rest), form, amp}
  const shifts = [];  // posture shifts: {t, side(+1/-1), yaw}
  // speaking turns
  const turns = []; for (const L of lines) if (L.spk === id) turns.push(L);
  for (const L of lines) {
    if (L.spk !== id) continue;
    const g = L.start, ws = L.words;
    // phrases from the speech pauses
    const phrases = []; let cur = [];
    const ends = new Set(L.phraseEnds.map((p) => p[0]));
    for (const w of ws) { cur.push(w); if (ends.has(w[2])) { phrases.push(cur); cur = []; } }
    if (cur.length) phrases.push(cur);
    // posture shift at the start of a turn (Cassell: ~26% when the turn moves the talk on; we can't know, so 1 in 3)
    if (r() < 0.34) shifts.push({ t: g + Math.max(0, ws[0][1] - 0.6), side: r() < 0.5 ? -1 : 1, yaw: (r() - 0.5) * 6 });
    let prevEnd = -9, lastForm = null;
    phrases.forEach((ph, pi) => {
      const t0w = g + ph[0][1], t1w = g + ph[ph.length - 1][2], dur = t1w - t0w;
      const m = moodAt(t0w + 0.2);
      let form = dur < 0.45 ? 'none' : pick(r, (FORMS[m.mood] || FORMS.NEUTRAL).map(([k, w]) => [k, k === lastForm && k !== 'none' ? w * 0.25 : w]));
      // counting: "dos" / "doas" (two) gets two fingers up
      const two = ph.find((w) => /^d(o|ò)a?s\b/i.test(w[0].replace(/[^\p{L}]/gu, '')));
      if (two && r() < 0.85) form = 'count';
      if (form === 'none') return;
      // strokes: prominent words, stress ~ early in the word (Occitan: mostly penultimate syllable)
      const prom = ph.map((w) => w[3]); const med = [...prom].sort((a, b) => a - b)[Math.floor(prom.length / 2)];
      let strokes = [];
      for (const w of ph) {
        const ts = g + w[1] + 0.35 * (w[2] - w[1]);
        if ((w[3] >= med || ph.length <= 2) && (!strokes.length || ts - strokes[strokes.length - 1] > 0.42)) strokes.push(ts);
      }
      if (two) strokes = [g + two[1] + 0.3 * (two[2] - two[1])];
      if (!strokes.length) strokes = [t0w + 0.15];
      const side = form === 'open2' || form === 'shrug' ? 'both' : form === 'point' ? partnerSide
        : (form === 'chin' ? (r() < 0.7 ? 'r' : 'l') : (r() < 0.72 ? 'r' : 'l'));
      const amp = 0.75 + 0.5 * r();
      const ev = { kind: 'gesture', form, side, ts: strokes[0], strokes, t0: Math.max(strokes[0] - 0.45, prevEnd + 0.1), tEnd: t1w + 0.25, amp, mood: m.mood };
      // co-articulate with the previous unit if close: no retract in between
      const last = events[events.length - 1];
      if (last && last.kind === 'gesture' && ev.t0 - last.tEnd < 0.9) { last.tEnd = ev.t0 + 0.15; last.merge = true; }
      events.push(ev); prevEnd = ev.tEnd; lastForm = form;
    });
    // turn end: hold briefly, then retract (handled by tEnd + retract duration)
    const lastG = events[events.length - 1]; if (lastG && lastG.kind === 'gesture' && lastG.tEnd > g) lastG.tEnd = Math.min(lastG.tEnd + 0.35, g + L.dur + 0.4);
  }
  // listening: self-touch adaptors
  for (const L of lines) {
    if (L.spk === id) continue;
    let t = L.start + 0.6 + r() * 1.2; const tEndL = L.start + L.dur;
    while (t < tEndL - 1.4) {
      const m = moodAt(t + 0.5), form = pick(r, ADAPTORS[m.mood] || ADAPTORS.NEUTRAL);
      const hold = form === 'nose' ? 0.5 + r() * 0.4 : 1.4 + r() * 2.2;
      if (form !== 'none') {
        const side = form === 'wrist' ? 'both' : (r() < 0.65 ? 'r' : 'l');
        // never collide with my own next turn: finish 0.4 s before I speak
        const nextTurn = turns.find((x) => x.start > t); const lim = nextTurn ? nextTurn.start - 0.2 : T;
        const tEnd = Math.min(t + 0.7 + hold, lim - 0.7);
        if (tEnd > t + 0.9) events.push({ kind: 'adaptor', form, side, t0: t, ts: t + 0.7, strokes: [], tEnd, amp: 1, mood: m.mood });
        t = tEnd + 2.5 + r() * 4;
      } else t += 2 + r() * 3;
      if (r() < 0.25 && L.dur > 3) shifts.push({ t: t - 1, side: r() < 0.5 ? -1 : 1, yaw: (r() - 0.5) * 4 });
    }
  }
  events.sort((a, b) => a.t0 - b.t0);
  for (const ev of events) ev.tEnd = Math.max(ev.tEnd, Math.max(ev.ts, ev.t0 + 0.45) + 0.15);  // never retract before arriving
  for (let i = shifts.length - 1; i >= 0; i--) if (shifts[i].t > T) shifts.splice(i, 1);
  shifts.sort((a, b) => a.t - b.t);

  // ---- pose targets (character frame: lateral to the hand's own side, up from the chest, forward) ----
  function armTarget(form, s, ph, ctx) {
    // returns { pos(world), fdir(world), palm(world), hand preset, extra:{shrug} } ; ph = stroke phase info
    const { F, U, R, chest, head, pelvis } = ctx; const S = sides[s];
    const P = (lat, up, fwd, base = chest) => base.clone().addScaledVector(R, S * lat).addScaledVector(U, up).addScaledVector(F, fwd);
    const D = (lat, up, fwd) => V().addScaledVector(R, S * lat).addScaledVector(U, up).addScaledVector(F, fwd).normalize();
    const a = ctx.size;
    switch (form) {
      case 'offer': return { pos: P(0.2 * a, -0.24 + 0.04 * a, 0.27 + 0.06 * a), fdir: D(0.45, 0.05, 1), palm: D(-0.15, 1, 0.2), hand: 'open' };
      case 'open2': return { pos: P(0.23 * a, -0.2 + 0.05 * a, 0.25 + 0.05 * a), fdir: D(0.6, 0.2, 1), palm: D(-0.3, 0.6, 0.6), hand: 'open' };
      case 'beatHand': return { pos: P(0.15, -0.3 + 0.03 * a, 0.25 + 0.04 * a), fdir: D(0.2, 0.1, 1), palm: D(-0.7, 0.55, 0), hand: 'soft' };
      case 'shrug': return { pos: P(0.27 * a, -0.27, 0.2), fdir: D(0.8, 0.1, 0.6), palm: D(0.1, 1, 0.3), hand: 'open', shrug: 1 };
      case 'dismiss': {  // back of the hand flicks out and down on the stroke
        const k = ph.flick; return { pos: P(0.12 + 0.16 * k * a, -0.2 - 0.06 * k, 0.25), fdir: D(0.3 + 0.7 * k, 0.4 - 0.5 * k, 1 - 0.5 * k), palm: D(-0.5 + 1.2 * k, 0.2, -0.6), hand: 'soft' };
      }
      case 'chest': return { pos: P(-0.06, -0.06, 0.13), fdir: D(-0.9, 0.35, 0.1), palm: D(0, 0, -1), hand: 'open' };
      case 'count': return { pos: P(0.13, -0.1, 0.3), fdir: D(0.1, 1, 0.25), palm: D(-0.3, 0, -1), hand: 'two' };
      case 'point': {  // eye -> fingertip line at the partner's head
        // at conversational distance people point from chest height with a bent arm; the finger still aims at the
        // partner's chest along the (lowered) eye -> fingertip line
        const eye = head.clone().addScaledVector(U, 0.06).addScaledVector(F, 0.08);
        const tgt = partnerHead().addScaledVector(U, -0.35);
        const tip = chest.clone().addScaledVector(R, S * 0.12).addScaledVector(U, 0.02);
        const dir = tgt.clone().sub(tip).normalize(); tip.addScaledVector(dir, 0.36 + 0.05 * a);
        const aim = tgt.clone().sub(eye.clone().lerp(tip, 0.5)).normalize();  // finger direction: between eye-line and hand-line
        const pos = tip.clone().addScaledVector(aim, -0.17);
        return { pos, fdir: aim, palm: V().crossVectors(aim, U).multiplyScalar(-S).add(U.clone().multiplyScalar(-0.6)).normalize(), hand: 'point' };
      }
      case 'chin': { const p = head.clone().addScaledVector(F, 0.13).addScaledVector(U, -0.1).addScaledVector(R, S * 0.01);
        return { pos: p.addScaledVector(F, -0.03).addScaledVector(U, -0.05), fdir: D(-0.35, 0.85, 0.2), palm: D(-0.4, 0.1, -0.9), hand: 'touch' }; }
      case 'nose': { const p = head.clone().addScaledVector(F, 0.15).addScaledVector(U, -0.02);
        return { pos: p.addScaledVector(F, 0.0).addScaledVector(U, -0.1).addScaledVector(R, S * 0.02), fdir: D(-0.4, 0.9, 0.1), palm: D(-0.5, 0, -0.85), hand: 'touch' }; }
      case 'neck': { const p = head.clone().addScaledVector(F, -0.1).addScaledVector(U, -0.11).addScaledVector(R, S * 0.05);
        return { pos: p, fdir: D(-0.8, 0.4, -0.2), palm: D(-0.2, 0, -1).negate(), hand: 'touch' }; }
      case 'hip': return { pos: pelvis.clone().addScaledVector(R, S * 0.2).addScaledVector(U, 0.1).addScaledVector(F, -0.02), fdir: D(0.1, -0.6, -0.8), palm: D(-1, 0, 0.1), hand: 'grip' };
      case 'wrist': {  // hands meet low in front: this side holds, the other is held
        const c = pelvis.clone().addScaledVector(F, 0.17).addScaledVector(U, -0.02);
        // hands loosely clasped: the right hand rests over the left, both near the middle (no crossed forearms)
        return S > 0 ? { pos: c.clone().addScaledVector(R, 0.035).addScaledVector(F, 0.02), fdir: D(-0.85, -0.45, 0.25), palm: D(-0.2, 0.2, -1), hand: 'touch' }
                     : { pos: c.clone().addScaledVector(R, -0.045), fdir: D(-0.85, -0.45, 0.3), palm: D(-0.2, 0.2, -1), hand: 'soft' };
      }
    }
    return null;
  }
  const _ph = V(); function partnerHead() { return worldPos(partner.bones.head, _ph.set(0, 0, 0)).clone().add(V(0, 0.08, 0)); }

  // ---- runtime state & helpers ----
  const touched = new Set(); const saved = new Map();
  const mark = (b) => { if (!saved.has(b)) saved.set(b, [b.quaternion.clone(), b.position.clone()]); };
  function restore() { for (const [b, [q, p]] of saved) { b.quaternion.copy(q); b.position.copy(p); } saved.clear(); }

  function solveArm(s, tgt, pole, w) {
    const ua = B['upperarm_' + s], la = B['lowerarm_' + s], h = B['hand_' + s];
    mark(ua); mark(la); mark(h); mark(B['lowerarm_twist_01_' + s]); mark(B['lowerarm_twist_02_' + s]);
    const q0u = ua.quaternion.clone(), q0l = la.quaternion.clone();
    const a = worldPos(ua, V()), b = worldPos(la, V()), c = worldPos(h, V());
    const l1 = a.distanceTo(b), l2 = b.distanceTo(c), dv = tgt.clone().sub(a); let d = dv.length();
    d = Math.min(Math.max(d, Math.abs(l1 - l2) + 1e-3), (l1 + l2) * 0.999); const dir = dv.normalize();
    const pv = pole.clone().sub(a); pv.addScaledVector(dir, -pv.dot(dir)); if (pv.lengthSq() < 1e-8) pv.copy(b).sub(a); pv.normalize();
    const cosA = (l1 * l1 + d * d - l2 * l2) / (2 * l1 * d), sinA = Math.sqrt(Math.max(0, 1 - cosA * cosA));
    const e = a.clone().addScaledVector(dir, l1 * cosA).addScaledVector(pv, l1 * sinA);
    fromTo(ua, b.clone().sub(a), e.clone().sub(a));
    const b2 = worldPos(la, V()), c2 = worldPos(h, V());
    fromTo(la, c2.clone().sub(b2), a.clone().addScaledVector(dir, d).sub(b2));
    // blend with the idle arm
    ua.quaternion.copy(q0u.slerp(ua.quaternion, w)); la.quaternion.copy(q0l.slerp(la.quaternion, w));
    ua.updateMatrixWorld(true);
  }
  function orientHand(s, fdirW, palmW, w) {
    const h = B['hand_' + s], fl = fing[s];
    const z1 = fdirW.clone().normalize(), y1 = palmW.clone().addScaledVector(z1, -palmW.dot(z1)).normalize(), x1 = V().crossVectors(y1, z1);
    const z0 = fl.fdirL.clone().normalize(), y0 = fl.palmL.clone().addScaledVector(z0, -fl.palmL.dot(z0)).normalize(), x0 = V().crossVectors(y0, z0);
    const Mw = new THREE.Matrix4().makeBasis(x1, y1, z1), Ml = new THREE.Matrix4().makeBasis(x0, y0, z0);
    const qW = Q().setFromRotationMatrix(Mw.multiply(Ml.transpose()));
    const before = worldQuat(h, Q()); const target = before.clone().slerp(qW, w);
    setWorldQuat(h, target);
    // spread the forearm roll over the twist bones so the wrist does not candy-wrap
    const delta = target.clone().multiply(before.invert());
    const axis = worldPos(h, V()).sub(worldPos(B['lowerarm_' + s], V())).normalize();
    const p = V(delta.x, delta.y, delta.z).projectOnVector(axis); const tw = Q().set(p.x, p.y, p.z, delta.w).normalize();
    for (const [n, f] of [['lowerarm_twist_02_', 0.6], ['lowerarm_twist_01_', 0.3]]) { const tb = B[n + s]; if (tb) rotateWorld(tb, Q().slerp(tw, f)); }
  }
  function poseFingers(s, preset, w) {
    const P = HANDS[preset]; if (!P) return;
    for (const J of fing[s].joints) {
      mark(J.b); const curl = P[J.f][J.j - 1], spr = J.j === 1 ? P.spread * J.k : 0;
      const tq = J.bind.clone().multiply(Q().setFromAxisAngle(J.curlL, curl)).multiply(Q().setFromAxisAngle(J.spreadL, spr));
      J.b.quaternion.slerp(tq, w);
    }
  }

  // gesture weight envelope for one event at time t
  function envelope(ev, t, ctx) {
    const rise = Math.max(ev.ts, ev.t0 + 0.45), retr = ev.kind === 'adaptor' ? 0.8 : (ev.merge ? 0.45 : 0.7 / ctx.speedK);
    if (t < ev.t0 || t > ev.tEnd + retr) return 0;
    if (t < rise) return smoother((t - ev.t0) / (rise - ev.t0));
    if (t <= ev.tEnd) return 1;
    return 1 - smoother((t - ev.tEnd) / retr);
  }
  // beat motion: quick downward accent at each stroke (strike 0.12 s, rebound 0.3 s), size by energy
  function beat(ev, t) {
    let k = 0; for (const s of ev.strokes) { const x = t - s; if (x > -0.12 && x < 0.35) k = Math.max(k, x < 0 ? smooth((x + 0.12) / 0.12) : 1 - smooth(x / 0.35)); }
    return k;
  }

  let wShift = 0;  // current weight side (-1..1), eased
  function update(t, ctx) {
    const { R, U, F } = frame(); const m = moodAt(t);
    const energy = (0.75 + 0.6 * m.arousal * ctx.emoK) * ctx.amount;
    const sctx = { R, U, F, chest: worldPos(B.spine_05, V()), head: worldPos(B.head, V()), pelvis: worldPos(B.pelvis, V()), size: ctx.size * (0.85 + 0.3 * m.arousal * ctx.emoK), speedK: 1 + 0.4 * m.arousal };
    const speaking = lines.some((L) => L.spk === id && t >= L.start - 0.3 && t <= L.start + L.dur);

    if (ctx.alive) {
      // ---- weight shift + posture shifts, feet planted ----
      const feet = {}; for (const s of ['l', 'r']) feet[s] = { p: worldPos(B['foot_' + s], V()), q: worldQuat(B['foot_' + s], Q()), ball: worldPos(B['ball_' + s], V()) };
      let side = Math.sin(t * 2 * Math.PI / 11.3 + (id === 'S1' ? 0 : 2)) * 0.6, yaw = 0;
      for (const sh of shifts) { const k = smoother((t - sh.t) / 1.1); if (k > 0) { side = side * (1 - k) + sh.side * k; yaw = yaw * (1 - k) + sh.yaw * k; } }
      const amp = 0.018 * ctx.amount;
      mark(B.pelvis); B.pelvis.updateWorldMatrix(true, false);
      const off = R.clone().multiplyScalar(side * amp).add(U.clone().multiplyScalar(-Math.abs(side) * 0.006 * ctx.amount));
      const pw = B.pelvis.parent; const pinv = new THREE.Matrix4().copy(pw.matrixWorld).invert();
      const pWorld = worldPos(B.pelvis, V()).add(off); B.pelvis.position.copy(pWorld.applyMatrix4(pinv));
      B.pelvis.updateMatrixWorld(true);
      rotateWorld(B.pelvis, Q().setFromAxisAngle(F, side * 0.03 * ctx.amount).multiply(Q().setFromAxisAngle(U, THREE.MathUtils.degToRad(yaw * 0.5))));
      for (const n of ['spine_03', 'spine_05']) { mark(B[n]); rotateWorld(B[n], Q().setFromAxisAngle(F, -side * 0.017 * ctx.amount).multiply(Q().setFromAxisAngle(U, THREE.MathUtils.degToRad(yaw * 0.25)))); }
      // legs back onto the planted feet
      for (const s of ['l', 'r']) {
        const th = B['thigh_' + s], ca = B['calf_' + s], fo = B['foot_' + s]; mark(th); mark(ca); mark(fo);
        const a = worldPos(th, V()), kn = worldPos(ca, V()), tgt = feet[s].p;
        const l1 = a.distanceTo(kn), l2 = kn.distanceTo(worldPos(fo, V())); const dv = tgt.clone().sub(a); let d = Math.min(dv.length(), (l1 + l2) * 0.9995); const dir = dv.normalize();
        const pv = kn.clone().sub(a).addScaledVector(F, 0.3); pv.addScaledVector(dir, -pv.dot(dir)).normalize();
        const cosA = (l1 * l1 + d * d - l2 * l2) / (2 * l1 * d), sinA = Math.sqrt(Math.max(0, 1 - cosA * cosA));
        fromTo(th, kn.clone().sub(a), dir.clone().multiplyScalar(l1 * cosA).addScaledVector(pv, l1 * sinA));
        const k2 = worldPos(ca, V()); fromTo(ca, worldPos(fo, V()).sub(k2), a.clone().addScaledVector(dir, d).sub(k2));
        setWorldQuat(fo, feet[s].q);
      }
      // ---- breathing: chest rise; quick inhale before each phrase when speaking ----
      let br = 0.5 + 0.5 * Math.sin(t * 2 * Math.PI * (speaking ? 0.2 : 0.24) + (id === 'S1' ? 0 : 1.3));
      for (const L of lines) if (L.spk === id) { const x = (L.start + L.words[0][1]) - t; if (x > -0.2 && x < 0.55) br = Math.max(br, x > 0 ? 1 - smooth((x - 0.15) / 0.4) : 1 - smooth(-x / 0.2) * 0.4); }
      const bAmp = 0.012 * (1 + 0.5 * m.arousal) * ctx.amount;
      for (const n of ['spine_03', 'spine_05']) { mark(B[n]); rotateWorld(B[n], Q().setFromAxisAngle(R, -bAmp * br)); }
      for (const s of ['l', 'r']) { const cl = B['clavicle_' + s]; mark(cl); rotateWorld(cl, Q().setFromAxisAngle(F, -sides[s] * bAmp * 0.8 * br)); }
      // speakers lean in a little when energised; offended/skeptic listeners lean back
      const lean = speaking ? 0.02 * m.arousal * ctx.emoK : (['OFFENDED', 'SKEPTIC', 'INDIGNANT'].includes(m.mood) ? -0.02 * m.w : 0);
      mark(B.spine_03); rotateWorld(B.spine_03, Q().setFromAxisAngle(R, lean * ctx.amount));
    }

    if (!ctx.gestures && !ctx.selfTouch) return;
    // ---- arms ----
    const active = { r: [], l: [] };
    for (const ev of events) {
      if (ev.kind === 'gesture' && !ctx.gestures) continue; if (ev.kind === 'adaptor' && !ctx.selfTouch) continue;
      const w = envelope(ev, t, sctx); if (w <= 0) continue;
      for (const s of ev.side === 'both' ? ['r', 'l'] : [ev.side]) active[s].push([ev, w]);
    }
    let shrug = 0;
    for (const s of ['r', 'l']) {
      if (!active[s].length) continue;
      // blend overlapping events (co-articulation) by weight
      let pos = V(), fd = V(), pa = V(), wsum = 0, preset = null, pw = 0;
      for (const [ev, w] of active[s]) {
        const k = beat(ev, t) * (ev.kind === 'gesture' ? energy * ev.amp : 0);
        const tg = armTarget(ev.form, s, { flick: ev.form === 'dismiss' ? k : 0 }, sctx); if (!tg) continue;
        if (ev.kind === 'gesture' && ev.form !== 'dismiss') tg.pos.addScaledVector(U, -0.035 * k).addScaledVector(F, 0.015 * k);  // beat accent
        if (ev.kind === 'gesture' && ev.form !== 'point' && ev.form !== 'count') tg.pos.addScaledVector(U, 0.006 * Math.sin(t * 2.1 + (s === 'r' ? 0 : 1)));  // never frozen
        pos.addScaledVector(tg.pos, w); fd.addScaledVector(tg.fdir, w); pa.addScaledVector(tg.palm, w); wsum += w;
        if (w > pw) { pw = w; preset = tg.hand; } if (tg.shrug) shrug = Math.max(shrug, w * (0.6 + 0.4 * k));
      }
      if (wsum <= 0) continue; const W = Math.min(1, wsum); pos.divideScalar(wsum); fd.normalize(); pa.normalize();
      const S = sides[s], sh = worldPos(B['upperarm_' + s], V());
      const pole = sh.clone().addScaledVector(R, S * 0.5).addScaledVector(U, -0.6).addScaledVector(F, -0.35);
      // clavicle lifts a little when the hand goes high or wide
      const cl = B['clavicle_' + s]; mark(cl);
      const lift = Math.max(0, pos.clone().sub(sctx.chest).dot(U) + 0.15) * 0.4 * W;
      rotateWorld(cl, Q().setFromAxisAngle(F, -S * lift));
      solveArm(s, pos, pole, smoother(W));
      orientHand(s, fd, pa, smoother(W));
      poseFingers(s, preset, smoother(W));
    }
    if (shrug > 0) {
      for (const s of ['r', 'l']) { const cl = B['clavicle_' + s]; mark(cl); rotateWorld(cl, Q().setFromAxisAngle(F, -sides[s] * 0.16 * shrug * ctx.size)); }
    }
  }

  return { update, restore, events, shifts, frame, arm: ARM, _fing: fing, _orient: orientHand, _poseF: poseFingers };
}
