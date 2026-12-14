// Wall slide pose, realtime and closed form: the Foot IK lab's slide (surface.js createSlidePose + slide-arms.js)
// without its search/planning, with its tuning (bodyflip-wall-scene.json, the scene the user tuned):
//   body:  pelvis upright, facing where the character faces, its top leaning 9° into the wall (bodyUp = up - 0.16 n),
//          10 cm closer to the wall than at entry (slideCloser), spine/neck/clavicles at the standing idle, a damped
//          band-limited torso gesture, the gaze going down with the fall speed;
//   feet:  on the wall below the hips (0.76 of the leg reach for a front-facing slide), raised with speed (20 cm at
//          10 m/s), knees toward the wall and kept 8.6 cm off it (the foot goes lower), relaxed ankle: the shoe touches
//          with its toe, heel or edge;
//   hands: palms on the wall at shoulder height, fingers up, 16 cm out to the side, raised with speed (20 cm at
//          10 m/s), elbows out/down/back; a hand that cannot reach goes back to the NN arm; wrist within its range;
//          with the sword drawn the right (sword) hand keeps the NN arm;
//   friction: each foot and the palms are contact particles with stick-slip drag on rough patches and a spring back
//          (the lab's dragContact, same constants): they catch and lag, then recover; their differential tension rocks
//          the torso. Visual only, the root keeps falling freely.
// Entry like the lab: torso/arms over 0.25 s, pelvis over 0.5 s, legs over 0.8 s, from the pose shown at entry.
// All state is stepped with the NN (120 Hz substeps) and lives in the agent's ctl, so it is in the recording; the
// rendered frame is a pure function of that state.
import * as M from './math.js';

const UP = [0, 1, 0], IDENT = [0, 0, 0, 1];
const clamp = M.clamp, smoothU = (x) => { x = clamp(x, 0, 1); return x * x * (3 - 2 * x); };
const tangent = (v, n) => M.sub(v, M.scale(n, M.dot(v, n)));
const unit = (v, f) => M.safeNormal(v, f);
const rotv = (v) => { const a = M.len(v); return a > 1e-12 ? M.axisAngleMatrix(v, a) : M.I3(); };
const slerpR = (A, B, t) => (t <= 0 ? A : t >= 1 ? B : M.quatToMatrix(M.quatSlerp(M.matrixToQuat(A), M.matrixToQuat(B), t)));
const localOf = (R, parentR) => M.mul(R, M.transpose(parentR));
function swing(a, b) {  // row matrix taking unit a to unit b by the shortest rotation
  const c = M.cross(a, b), d = clamp(M.dot(a, b), -1, 1);
  if (d > 0.999999) return M.I3();
  if (d < -0.999999) return M.axisAngleMatrix(M.stablePerpendicular(a), Math.PI);
  return M.axisAngleMatrix(c, Math.atan2(M.len(c), d));
}
function rotAngle(A, B) { const q = M.matrixToQuat(M.mul(A, M.transpose(B))); return 2 * Math.atan2(Math.hypot(q[0], q[1], q[2]), Math.abs(q[3])); }
// lab noise / hash (surface.js)
const hash = (x) => { const v = Math.sin(x * 127.1 + 311.7) * 43758.5453; return v - Math.floor(v); };
const upperNoise = (time, seed) => { const cell = Math.floor(time), x = time - cell, w = x * x * x * (10 + x * (-15 + 6 * x)); return (hash(cell + seed) * (1 - w) + hash(cell + seed + 1) * w) * 2 - 1; };
const vspring = (st, target, f, d, dt) => {  // the lab's spring(): explicit, frequency in rad/s
  st.v = M.add(st.v, M.scale(M.sub(M.scale(M.sub(target, st.x), f * f), M.scale(st.v, 2 * d * f)), dt));
  st.x = M.add(st.x, M.scale(st.v, dt));
};
const SPINE = [1, 2, 3, 4, 5], SPINE_W = [0.12, 0.17, 0.22, 0.25, 0.24], NECK = [14, 15, 16], NECK_W = [0.3, 0.35, 0.35];
const TORSO = [1, 2, 3, 4, 5, 6, 10, 14, 15, 16];

export class SlidePose {
  constructor(rig, geo, face, top) {
    this.rig = rig; this.geo = geo; this.face = face; this.top = top;
    Object.assign(this, {
      blend: 0.25, legBlend: 0.8, pelvisBlend: 0.5,  // s (slideBlend, slideLegBlend, slidePelvisBlend)
      closer: 0.10, minClear: 0.15,                // m: slideCloser, pelvis clearance kept
      // the lab enters the slide with its wall-run pelvis already pulled toward the wall (pelvisCloser 40/20 cm) and
      // settles about 0.40 m from it; MiniLab's wall run has no pelvis pull, so the entry distance is capped there
      labEntry: 0.50,
      feetShift: 0.20, feetShiftSpeed: 10,         // m at m/s
      handShift: 0.20, handShiftSpeed: 10,
      headSpeed: 30,                               // m/s: gaze 70% down at this speed
      friction: 1, recovery: 1,                    // slideFriction 100%, slideRecovery 100%
      kneeClear: 0.086,                            // m: knee capsule off the wall
      wristLimit: 50 * Math.PI / 180,              // wrist swing from its idle relaxation (the lab's hand joint cone)
      reachSoft: +(globalThis.process?.env?.REACHSOFT ?? 0.04),  // arm soft reach margin (share of the arm): the stretched hand reaching for the wall slows into it
    });
    const n = rig.names.length;
    // standing idle (the lab's reference: the neutral stand idle): core locals from the upper idle seed, and the
    // idle wrist relaxation (hand relative to the forearm) from a decoded idle pose
    this.idleLocal = new Array(n).fill(null);
    for (let b = 0; b < 25; b++) if (rig.coreSlot[b] >= 0) this.idleLocal[b] = M.matrixFromRot6(rig.idle, rig.coreSlot[b] * 6);
    const seed = Float64Array.from(rig.seeds[0]), up = new Float64Array(281); rig.seedUpperIdle(seed, up);
    const idle = rig.decode(seed, up);
    this.wristIdle = rig.arms.map((a) => localOf(idle.R[a.end], idle.R[a.mid]));
    // relaxed ankle per leg: the NN's foot relative to its calf where that foot is planted lowest over the gait seeds
    this.ankle = rig.limbs.map((l) => {
      let best = null, low = Infinity;
      for (const s of rig.seeds) {
        const st = Float64Array.from(s), p = rig.decode(st, up), z = p.P[l.end][2];
        if (z < low) { low = z; best = localOf(p.R[l.end], p.R[l.mid]); }
      }
      return best;
    });
    this.legA = rig.limbs.map((l) => M.len(rig.offsets[l.mid]));
    this.legB = rig.limbs.map((l) => M.len(rig.offsets[l.end]));
    // hand boxes (physics asset), hand-local policy frame
    this.handBox = rig.arms.map((a) => {
      const s = rig.c.body_shapes[rig.names[a.end]].find((x) => x.kind === 'box');
      return { c: [s.pos[0] / 100, -s.pos[1] / 100, s.pos[2] / 100], rs: M.mirrorY(M.quatToMatrix(s.quat)), h: s.half_extent_cm.map((x) => x / 100) };
    });
  }
  // ---------------------------------------------------------------- state (agent ctl), stepped with the NN
  // c.held: the NN publication held at entry; entry: {h, x, tilt} of the start pose mapping
  begin(c, nn, rel, tilt, speed) {
    const cs = Math.cos(tilt), sn = Math.sin(tilt), p = rel.P[0];
    const pel = [c.x + p[0], c.h + p[1] * cs + p[2] * sn, this.face - p[1] * sn + p[2] * cs];
    const entryDist = this.face - pel[2];
    const zero = () => [0, 0, 0];
    const part = (seed) => ({ x: zero(), v: zero(), phase: seed, grip: 0 });
    const shift = (max, at) => { const r = max * clamp(speed / at, 0, 1); return { x: [0, r, 0], v: zero(), prev: [0, r, 0] }; };
    c.sl = {
      t: 0, tPrev: 0, h0: c.h, pelAbove: pel[1] - c.h, px: pel[0],
      dist: Math.max(this.minClear, Math.min(entryDist, this.labEntry) - this.closer), entryDist, speed0: speed,
      drag: { L: part(2.21), R: part(17.63), H: part(39.08) },
      body: { x: zero(), v: zero() }, torso: { x: zero(), v: zero() },
      fs: shift(this.feetShift, this.feetShiftSpeed), hs: shift(this.handShift, this.handShiftSpeed),
      prev: null,
    };
    c.sl.prev = this.sample(c.sl, c);
  }
  sample(s, c) { return { h: c.h, t: s.t, fs: s.fs.x[1], hs: s.hs.x[1], L: [...s.drag.L.x], R: [...s.drag.R.x], H: [...s.drag.H.x], body: [...s.body.x], torso: [...s.torso.x] }; }
  mark(c) { if (c.sl) c.sl.prev = this.sample(c.sl, c); }  // before the step moves the root: what alpha 0 shows
  // dt: NN step; c.vh: root vertical speed during the step
  advance(c, dt) {
    const s = c.sl; if (!s) return;
    const n = [0, 0, -1], side = M.safeNormal(M.cross(UP, n)), steps = Math.max(1, Math.round(dt * 120)), h = dt / steps;
    for (let k = 0; k < steps; k++) {
      s.t += h;
      const vel = [0, c.vh, 0], speed = Math.abs(c.vh);
      const shiftStep = (st, max, at) => {
        const before = st.x; vspring(st, [0, max * clamp(speed / at, 0, 1), 0], 10, 1, h);
        return M.scale(M.sub(st.x, before), 1 / h);
      };
      const fv = shiftStep(s.fs, this.feetShift, this.feetShiftSpeed), hv = shiftStep(s.hs, this.handShift, this.handShiftSpeed);
      const feetOn = s.t >= this.legBlend, handOn = s.t >= this.blend;
      this.drag(s.drag.L, M.add(vel, fv), n, h, feetOn, 1);
      this.drag(s.drag.R, M.add(vel, fv), n, h, feetOn, 1);
      this.drag(s.drag.H, M.add(vel, hv), n, h, handOn, 0.8);
      // differential contact tension rocks the torso (rotation vector, world)
      const mean = M.scale(M.add(s.drag.L.x, s.drag.R.x), 0.5), diff = M.dot(M.sub(s.drag.L.x, s.drag.R.x), UP), palm = M.dot(s.drag.H.x, UP);
      const balance = M.add(M.scale(side, clamp(M.dot(mean, UP) * 0.55 - palm * 0.3, -0.1, 0.1)), M.scale(n, clamp(diff * 0.8, -0.1, 0.1)));
      vspring(s.body, balance, 9, 0.6, h);
      // irregular band-limited torso gesture, pelvis frame (twist, side, forward)
      const e = s.t, req = M.scale([upperNoise(e * 0.9, 401) * 0.08, upperNoise(e * 1.35, 457) * 0.12, upperNoise(e * 1.1, 503) * 0.14], smoothU(e / 0.5));
      vspring(s.torso, req, 12, 0.85, h);
    }
  }
  // surface.js dragContact: a compliant contact particle in the wall plane, Coulomb drag on rough patches
  drag(st, velocity, n, dt, active, amount) {
    const carrier = tangent(velocity, n), speed = M.len(carrier);
    st.phase += Math.min(speed, 5) * dt / (3.1 * (0.7 + 0.6 * hash(Math.floor(st.phase) + 71)));
    const cell = Math.floor(st.phase), f = st.phase - cell;
    const release = 0.40 + 0.18 * hash(cell + 19), rough = (0.55 + 0.45 * hash(cell)) * smoothU(f / 0.22) * (1 - smoothU((f - release) / (0.94 - release)));
    st.grip += ((active ? rough : 0) - st.grip) * (1 - Math.exp(-dt * 18));
    const freq = 9, rec = this.recovery, stiff = () => 1 + 3 * (M.len(st.x) / 0.20) ** 4;
    const k0 = stiff(), damp = 2 * 1.05 * freq * Math.sqrt(k0) / rec;
    const steps = Math.max(1, Math.ceil(damp * dt / 0.35), Math.ceil(freq * Math.sqrt(k0) * dt / 0.2)), h = dt / steps;
    const friction = active ? amount * this.friction * (1.2 + 31 * st.grip) * smoothU(speed / 0.25) : 0;
    for (let i = 0; i < steps; i++) {
      const k = stiff(), acc = M.sub(M.scale(st.x, -freq * freq * k), M.scale(st.v, 2 * 1.05 * freq * Math.sqrt(k) / rec));
      const free = M.add(carrier, M.add(st.v, M.scale(acc, h)));
      const fl = M.len(free), force = fl > 1e-12 ? M.scale(free, -Math.min(friction, fl / h) / fl) : [0, 0, 0];
      st.v = tangent(M.add(st.v, M.scale(M.add(acc, force), h)), n);
      st.x = tangent(M.add(st.x, M.scale(st.v, h)), n);
    }
  }
  // ---------------------------------------------------------------- pose
  // c: ctl (slide or land); held: decoded held NN pose (world); start: the entry start pose (or null once blended in)
  pose(c, alpha, held, start) {
    const s = c.sl, a = s.prev, rig = this.rig, n = [0, 0, -1], face = this.face;
    const lerp = (x, y) => x + (y - x) * alpha, lv = (x, y) => M.lerp3(x, y, alpha);
    const h = lerp(a.h, c.h), t = lerp(a.t, s.t);
    const fs = lerp(a.fs, s.fs.x[1]), hs = lerp(a.hs, s.hs.x[1]), dL = lv(a.L, s.drag.L.x), dR = lv(a.R, s.drag.R.x), dH = lv(a.H, s.drag.H.x);
    const body = lv(a.body, s.body.x), torso = lv(a.torso, s.torso.x), speed = Math.abs(c.vh);
    const P = new Array(25), R = new Array(25);
    // pelvis: facing kept, upright with its top 0.16 n into the wall, closer to the wall, balance rock
    const f = unit(tangent([Math.sin(c.held.yaw), 0, Math.cos(c.held.yaw)], UP), [0, 0, 1]), fn = M.dot(f, n);
    const bodyUp = unit(M.add(UP, M.scale(n, -0.16 * fn * fn)));
    const Rn = held.R[0], latNN = M.row(Rn, 2);
    let lat = unit(M.cross(bodyUp, f)); if (M.dot(lat, latNN) < 0) lat = M.scale(lat, -1);
    const Rg = M.mul(M.fromRows(bodyUp, M.cross(lat, bodyUp), lat), rotv(body)), Pg = [s.px, h + s.pelAbove, face - s.dist];
    // torso: standing idle locals, the torso gesture through the spine (world rotation vector in the pelvis frame),
    // the gaze down with speed through the neck and head (from the head's facing before it)
    const torsoW = M.tr(torso, Rg);
    const gaze = 0.7 * smoothU(this.headSpeed > s.speed0 ? (speed - s.speed0) / (this.headSpeed - s.speed0) : speed / this.headSpeed) * smoothU(t / 0.65);
    const fk = (P0, R0, local, look) => {
      P[0] = P0; R[0] = R0;
      for (const b of TORSO) {
        const p = rig.parents[b];
        P[b] = M.add(P[p], M.tr(rig.upperOffsets[b], R[p]));
        R[b] = M.mul(local ? local[b] : this.idleLocal[b], R[p]);
        if (local) continue;
        const si = SPINE.indexOf(b); if (si >= 0) R[b] = M.mul(R[b], rotv(M.scale(torsoW, SPINE_W[si])));
        const ni = NECK.indexOf(b); if (ni >= 0 && look) R[b] = M.mul(R[b], rotv(M.scale(look, NECK_W[ni])));
      }
    };
    fk(Pg, Rg, null, null);
    if (gaze > 1e-6) fk(Pg, Rg, null, M.scale(rotationVector(M.scale(M.row(R[16], 1), -1), [0, -1, 0]), gaze));
    const local = []; for (const b of TORSO) local[b] = localOf(R[b], R[rig.parents[b]]);
    // the entry: from the start pose (pelvis over 0.5 s, torso locals over 0.25 s, legs below over 0.8 s)
    const bodyU = smoothU(t / this.blend), pelU = smoothU(t / this.pelvisBlend), legU = smoothU(t / this.legBlend);
    if (start && bodyU < 1) for (const b of TORSO) local[b] = slerpR(localOf(start.R[b], start.R[rig.parents[b]]), local[b], bodyU);
    if (start && pelU < 1) fk(M.lerp3(start.P[0], Pg, pelU), slerpR(start.R[0], Rg, pelU), local, null);
    else fk(Pg, Rg, local, null);
    const info = { pelvis: 0, legs: [], hands: [], dist: face - P[0][2] };
    // ---- legs
    const right = unit(M.cross(UP, f)), front = (1 - M.dot(f, n)) * 0.5;
    rig.limbs.forEach((l, li) => {
      const Hp = M.add(P[0], M.tr(rig.offsets[l.start], R[0])), A = this.legA[li], B = this.legB[li], reach = A + B;
      const thighRef = M.mul(localOf(held.R[l.start], held.R[0]), R[0]);
      const near = (1 + (li ? 1 : -1) * M.dot(right, M.scale(n, -1))) * 0.5;  // li 0 = left
      const drop = (0.70 - 0.25 * near) * (1 - front) + (0.82 - 0.12 * near) * front;
      const point = M.add(M.add([Hp[0], Hp[1], face], [0, -reach * drop + fs, 0]), li ? dR : dL);
      const toe = M.clamp(c.held.toe[li], -1, 1);
      const solve = (target, pole, footR) => this.leg(li, l, Hp, thighRef, target, pole, footR, toe);
      const poleOf = (tgt) => { const axis = unit(M.sub(tgt, Hp)); return unit(tangent(f, axis), M.stablePerpendicular(axis)); };
      const contact = (tgt, pole, footR, iters) => {  // the shoe's most-into-wall corner touches the wall (toe/heel/edge)
        let sol = null;
        for (let k = 0; k < iters; k++) {
          sol = solve(tgt, pole ? pole(tgt) : poleOf(tgt), footR);
          let into = -Infinity, below = Infinity;
          for (const q of this.shoe(li, sol)) { into = Math.max(into, q[2] - face); below = Math.min(below, q[1]); }
          if (footR) { into = Math.max(0, into); below = Math.min(0, below); }  // entry: only out of the wall/floor
          if (Math.abs(into) < 1e-5 && Math.max(0, -below) < 1e-5) break;
          tgt = [tgt[0], tgt[1] + Math.max(0, -below), tgt[2] - into];
        }
        return sol;
      };
      // a knee closer than kneeClear to the wall: the foot goes lower (the nearest lower contact, as the lab), found on
      // the knee alone (closed form) with the contact offset of the unlowered solve
      const kneeGap = (tgt, pole) => face - this.knee(li, Hp, tgt, pole ? pole(tgt) : poleOf(tgt))[2];
      const lowerFor = (tgt, pole) => {
        if (kneeGap(tgt, pole) >= this.kneeClear) return 0;
        let lo = 0, hi = reach * 16 / 24;
        if (kneeGap(M.sub(tgt, [0, hi, 0]), pole) < this.kneeClear) return hi;
        for (let i = 0; i < 9; i++) { const mid = (lo + hi) / 2; if (kneeGap(M.sub(tgt, [0, mid, 0]), pole) >= this.kneeClear) hi = mid; else lo = mid; }
        return hi;
      };
      let sol = contact(point, null, null, 3);
      const drop0 = lowerFor(sol.ankle, null);
      if (drop0 > 0) sol = contact(M.sub(point, [0, drop0, 0]), null, null, 3);
      if (start && legU < 1) {  // entry: ankle, foot and knee plane from the start pose toward the goal, knee kept off the wall
        const sA = start.P[l.end], sK = start.P[l.mid], sH = start.P[l.start];
        const footR = slerpR(start.R[l.end], sol.R[l.end], legU);
        const sAxis = unit(M.sub(sA, sH)), sPole = unit(tangent(M.sub(sK, sH), sAxis), M.stablePerpendicular(sAxis));
        const gAxis = unit(M.sub(sol.ankle, Hp)), gPole = unit(tangent(M.sub(sol.K, Hp), gAxis), sPole);
        // knee plane from the start's toward the goal's; where that knee would come closer than kneeClear to the wall
        // it swivels outward about the hip-ankle line instead (the lab's nearest legal swivel; knee bend unchanged)
        const outward = unit(tangent(M.sub(Hp, P[0]), UP));
        const pole = (tgt) => this.swivel(li, Hp, tgt, M.lerp3(sPole, gPole, legU), outward, face - this.kneeClear);
        const tgt = M.lerp3(sA, sol.ankle, legU);
        sol = contact(tgt, pole, footR, 3);
      }
      for (const [b, v] of Object.entries(sol.out)) { P[b] = v.P; R[b] = v.R; }
      const corners = this.shoe(li, sol);
      info.legs.push({ normal: [...n], w: 1, clear: 0, reach: 0, support: 1, dbg: [], wallGap: Math.min(...corners.map((q) => face - q[2])), kneeGap: face - sol.K[2] });
    });
    // ---- arms
    for (const ar of rig.arms) { const p = rig.parents[ar.start]; P[ar.start] = M.add(P[p], M.tr(rig.upperOffsets[ar.start], R[p])); }
    const sh = rig.arms.map((ar) => P[ar.start]);
    const dists = sh.map((p) => face - p[2]);
    const pref = 1;  // the lab's tie preference (only matters for a back-facing slide)
    const nearL = smoothU(0.5 + (dists[1] - dists[0] + pref * 0.055 * (1 - front)) / 0.10);
    rig.arms.forEach((ar, ai) => {
      const sign = ai ? -1 : 1, S0 = P[ar.start], l1 = rig.arms[ai].lengths[0], l2 = rig.arms[ai].lengths[1], reach = l1 + l2;
      const parent = R[rig.parents[ar.start]];
      // relaxed: the held NN arm on this torso
      const uaRef = M.mul(localOf(held.R[ar.start], held.R[rig.parents[ar.start]]), parent);
      const relaxed = this.armFK(ai, S0, uaRef, localOf(held.R[ar.mid], held.R[ar.start]), localOf(held.R[ar.end], held.R[ar.mid]));
      // brace: palm on the wall
      const outward = unit(M.sub(S0, sh[1 - ai])), lateral = unit(tangent(outward, n), [sign, 0, 0]);
      const base = M.add(M.add([S0[0], S0[1], face], M.scale(lateral, 0.10 + 0.06 * front)), [0, -0.08 + 0.15 * front + hs, 0]);
      const point = M.add(base, dH);
      const shoulderOut = unit(M.add(M.scale(outward, 0.7), [0, -0.5, 0]));
      const flat = M.fromRows(M.scale(UP, sign), M.scale(n, -sign), M.cross(M.scale(UP, sign), M.scale(n, -sign)));
      const box = this.handBox[ai];
      let W = M.sub(point, M.tr(box.c, flat)), arm = null;
      const braceAt = (Wt) => {
        const off = M.sub(Wt, S0), d = M.len(off), m = reach * this.reachSoft, max = reach * 0.996, x = (max - d) / m;
        const safe = max - m * (Math.max(x, 0) + Math.log1p(Math.exp(-Math.abs(x))));
        const axis = unit(off), pole = unit(tangent(M.add(M.scale(n, 0.65), shoulderOut), axis), M.stablePerpendicular(axis));
        return this.arm(ai, S0, uaRef, M.add(S0, M.scale(axis, Math.max(0, safe))), pole, flat);
      };
      for (let k = 0; k < 5; k++) {  // the wrist is fitted against the actually constrained hand (as the lab)
        arm = braceAt(W);
        // the palm: box centre tangentially on the point, nearest box corner on the wall
        const into = Math.max(...this.boxCorners(ai, arm.W, arm.Rh).map((q) => q[2] - face));
        const err = tangent(M.sub(point, M.add(arm.W, M.tr(box.c, arm.Rh))), n);
        if (M.len(err) < 3e-4 && Math.abs(into) < 3e-4) break;
        W = M.add(M.add(W, err), [0, 0, -into]);
      }
      const corners = this.boxCorners(ai, arm.W, arm.Rh), into = Math.max(...corners.map((q) => q[2] - face));
      const palmGap = Math.hypot(M.len(tangent(M.sub(point, M.add(arm.W, M.tr(box.c, arm.Rh))), n)), into);
      // a hand that cannot reach goes back to the NN arm; not during the entry, where the arm reaches out for the
      // wall while the body comes in (that release would switch it on and off within a few frames)
      const sideW = smoothU(2 * (ai ? 1 - nearL : nearL)), reachW = Math.max(1 - smoothU(Math.max(0, palmGap - 0.015) / 0.16), 1 - smoothU((t - this.pelvisBlend) / 0.25));
      let w = (front + (1 - front) * sideW) * reachW;
      w *= smoothU(t / this.blend);  // the entry: from the NN arm to the brace with the torso
      if (ai === 1 && c.held.sword) w = 0;  // the sword hand keeps the NN's sword arm; only the left palm braces
      // entry start arm (local), then relaxed vs brace by weight
      let from = relaxed;
      if (start && bodyU < 1) from = this.armFK(ai, S0, M.mul(localOf(start.R[ar.start], start.R[rig.parents[ar.start]]), parent), localOf(start.R[ar.mid], start.R[ar.start]), localOf(start.R[ar.end], start.R[ar.mid]));
      let res = w >= 1 ? arm : this.armBlend(ai, S0, parent, from, arm, w);
      const inW = Math.max(...this.boxCorners(ai, res.W, res.Rh).map((q) => q[2] - face));
      if (inW > 0) {  // a blended hand never goes into the wall
        const Wt = M.add(res.W, [0, 0, -inW]), axis = unit(M.sub(Wt, S0));
        res = this.arm(ai, S0, uaRef, Wt, unit(tangent(M.sub(res.K, S0), axis), M.stablePerpendicular(axis)), res.Rh);
      }
      P[ar.mid] = res.K; R[ar.start] = res.Ru; R[ar.mid] = res.Rf; P[ar.end] = res.W; R[ar.end] = res.Rh;
      info.hands.push({ w, gap: palmGap, wall: Math.min(...this.boxCorners(ai, res.W, res.Rh).map((q) => face - q[2])) });
    });
    return { P, R, info };
  }
  // two-bone leg from hip Hp to target; footR null: relaxed ankle (NN planted foot relative to its calf)
  leg(li, l, Hp, thighRef, target, pole, footR, toe) {
    const rig = this.rig, A = this.legA[li], B = this.legB[li];
    const v = M.sub(target, Hp), d0 = M.len(v), dir = unit(v, [0, -1, 0]), R0 = A + B;
    const start = 0.97 * R0, band = 0.999 * R0 - start, ds = d0 > start ? start + band * (1 - Math.exp(-(d0 - start) / band)) : d0;
    const d = clamp(ds, Math.abs(A - B) + 1e-4, R0 - 1e-4);
    const ca = clamp((A * A + d * d - B * B) / (2 * A * d), -1, 1), sa = Math.sqrt(1 - ca * ca);
    const K = M.add(Hp, M.add(M.scale(dir, A * ca), M.scale(pole, A * sa))), ankle = M.add(Hp, M.scale(dir, d));
    const u0 = unit(M.tr(rig.offsets[l.mid], thighRef)), Rt = M.mul(thighRef, swing(u0, unit(M.sub(K, Hp))));
    const Rc = M.calfRotationFromHinge(rig.offsets[l.mid], rig.offsets[l.end], l.poles[0], l.poles[1], Rt, M.sub(ankle, K));
    const Rf = footR || M.mul(this.ankle[li], Rc);
    const Rb = M.mul(M.axisAngleMatrix(l.toeAxis, toe * rig.toeAlpha), Rf);
    const out = { [l.start]: { P: Hp, R: Rt }, [l.mid]: { P: K, R: Rc }, [l.end]: { P: ankle, R: Rf }, [l.toe]: { P: M.add(ankle, M.tr(l.toeOffset, Rf)), R: Rb } };
    return { K, ankle, out, R: { [l.end]: Rf } };
  }
  // pole about the hip-ankle line keeping the knee at or before zMax (the wall plane minus the clearance): the nearest
  // swivel of the wanted pole, on the outward side; unchanged where the wanted knee is clear
  swivel(li, Hp, target, wanted, outward, zMax) {
    const A = this.legA[li], B = this.legB[li], R0 = A + B, v = M.sub(target, Hp), d0 = M.len(v), dir = unit(v, [0, -1, 0]);
    const e1 = unit(tangent(wanted, dir), M.stablePerpendicular(dir));
    const start = 0.97 * R0, band = 0.999 * R0 - start, ds = d0 > start ? start + band * (1 - Math.exp(-(d0 - start) / band)) : d0;
    const d = clamp(ds, Math.abs(A - B) + 1e-4, R0 - 1e-4), ca = clamp((A * A + d * d - B * B) / (2 * A * d), -1, 1), r = A * Math.sqrt(1 - ca * ca);
    const C = M.add(Hp, M.scale(dir, A * ca));
    if (C[2] + r * e1[2] <= zMax || r < 1e-6) return e1;
    let e2 = M.cross(dir, e1); if (M.dot(e2, outward) < 0) e2 = M.scale(e2, -1);  // positive swivel: knee outward
    // C_z + r (cos t e1_z + sin t e2_z) = zMax, smallest t >= 0
    const a = e1[2], b = e2[2], rho = Math.hypot(a, b), q = (zMax - C[2]) / r;
    let t;
    if (q <= -rho) t = Math.atan2(-b, -a);  // nowhere clear: the farthest swivel from the wall
    else { const phi = Math.atan2(b, a), dl = Math.acos(clamp(q / rho, -1, 1)); t = [phi + dl, phi - dl].map((x) => ((x % (2 * Math.PI)) + 2 * Math.PI) % (2 * Math.PI)).sort((x, y) => x - y)[0]; }
    t = Math.min(t, 0.5 * Math.PI);  // at most a quarter turn outward
    return unit(M.add(M.scale(e1, Math.cos(t)), M.scale(e2, Math.sin(t))));
  }
  knee(li, Hp, target, pole) {  // the knee of leg() alone
    const A = this.legA[li], B = this.legB[li], R0 = A + B, v = M.sub(target, Hp), d0 = M.len(v), dir = unit(v, [0, -1, 0]);
    const start = 0.97 * R0, band = 0.999 * R0 - start, ds = d0 > start ? start + band * (1 - Math.exp(-(d0 - start) / band)) : d0;
    const d = clamp(ds, Math.abs(A - B) + 1e-4, R0 - 1e-4), ca = clamp((A * A + d * d - B * B) / (2 * A * d), -1, 1), sa = Math.sqrt(1 - ca * ca);
    return M.add(Hp, M.add(M.scale(dir, A * ca), M.scale(pole, A * sa)));
  }
  shoe(li, sol) {
    const l = this.rig.limbs[li], g = this.geo[li], f = sol.out[l.end], t = sol.out[l.toe];
    return [...g.footSole.map((p) => M.add(f.P, M.tr(p, f.R))), ...g.toeSole.map((p) => M.add(t.P, M.tr(p, t.R)))];
  }
  boxCorners(ai, W, Rh) {
    const b = this.handBox[ai], Rw = M.mul(b.rs, Rh), c = M.add(W, M.tr(b.c, Rh)), out = [];
    for (const x of [-1, 1]) for (const y of [-1, 1]) for (const z of [-1, 1]) out.push(M.add(c, M.tr([x * b.h[0], y * b.h[1], z * b.h[2]], Rw)));
    return out;
  }
  // two-bone arm to wrist target T with elbow pole, hand towards handR within the wrist range
  arm(ai, S0, uaRef, T, pole, handR) {
    const rig = this.rig, ar = rig.arms[ai], l1 = ar.lengths[0], l2 = ar.lengths[1];
    const v = M.sub(T, S0), d = clamp(M.len(v), Math.abs(l1 - l2) + 1e-4, l1 + l2 - 1e-4), dir = unit(v, [0, -1, 0]);
    const ca = clamp((l1 * l1 + d * d - l2 * l2) / (2 * l1 * d), -1, 1), sa = Math.sqrt(1 - ca * ca);
    const K = M.add(S0, M.add(M.scale(dir, l1 * ca), M.scale(pole, l1 * sa))), W = M.add(S0, M.scale(dir, d));
    const u0 = unit(M.tr(rig.upperOffsets[ar.mid], uaRef)), Ru = M.mul(uaRef, swing(u0, unit(M.sub(K, S0))));
    const Rf = rig.forearmRotation(rig.upperOffsets[ar.end], M.sub(W, K), Ru, ai);
    const rest = M.mul(this.wristIdle[ai], Rf), ang = rotAngle(handR, rest);
    const Rh = ang > this.wristLimit ? slerpR(rest, handR, this.wristLimit / ang) : handR;
    return { K, W, Ru, Rf, Rh };
  }
  armFK(ai, S0, Ru, Lf, Lh) {
    const rig = this.rig, ar = rig.arms[ai];
    const K = M.add(S0, M.tr(rig.upperOffsets[ar.mid], Ru)), Rf = M.mul(Lf, Ru);
    const W = M.add(K, M.tr(rig.upperOffsets[ar.end], Rf)), Rh = M.mul(Lh, Rf);
    return { K, W, Ru, Rf, Rh };
  }
  armBlend(ai, S0, parent, a, b, w) {  // local-rotation blend of two arm poses on the same shoulder
    const Ru = slerpR(a.Ru, b.Ru, w);  // parent is shared: world slerp = local slerp
    const Lf = slerpR(localOf(a.Rf, a.Ru), localOf(b.Rf, b.Ru), w), Lh = slerpR(localOf(a.Rh, a.Rf), localOf(b.Rh, b.Rf), w);
    return this.armFK(ai, S0, Ru, Lf, Lh);
  }
}
function rotationVector(from, to) {  // rotation vector taking unit from to unit to
  const c = M.cross(from, to), s = M.len(c), d = clamp(M.dot(from, to), -1, 1);
  return s > 1e-9 ? M.scale(c, Math.atan2(s, d) / s) : [0, 0, 0];
}
