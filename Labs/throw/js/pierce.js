// lab/throw: the thrown sword and spear, and the game's piercing ("pike") in the MetaLab's Jolt world (240 Hz).
//
// A port of the game's Optimised cut path for a pike (thrust along the blade):
//   accept   A_Sword Event Hit's pike branch: the hit location's depth along the blade, measured from the hilt of the
//            pose before the step, over the blade length, > 0.99 (a tip hit); the tip's velocity along the blade
//            > `impulse cut threshold` (50 cm/s); the angle between that velocity and the blade < 80°; and (Accept
//            Pike Hit / clean continuation) a relative speed > 10 cm/s. Matter (`typematter`): A_Sword gives 2 (flesh)
//            to a hit on a bone and 0 (hard) to anything else; 1 (soft) only exists in the damping table. Here the
//            target slab takes the surface picked in the Lab tab, the physical character is flesh, the rest is hard.
//   joint    StartOptimisedSwordCut (ProphecyJoltConstraintRuntime.cpp): a SixDOF from the blade frame at the hilt
//            plane (moved across the blade onto the contact line, never along it) to the wound in the victim;
//            translation X/Y and all rotations locked; Z (along the blade) limited to [0, open) for the sword (the
//            hilt stops it), free for the spear (Prophecy.Spear.PassThrough); a velocity drive on Z, target 0, damping
//            `velocity cut dampings`[matter] = 100 / 10 / 1 (1/s, Unreal acceleration mode = Jolt
//            MassNormalizedStiffnessAndDamping, the game's ConfigureJointMotors); the joint's bodies do not collide.
//   friction SwordCuts::DirectionalFriction: the drive is on while the wound travels toward the hilt (penetration,
//            < -0.1 cm/s) and off while it travels toward the tip (withdrawal, > 0.1 cm/s): withdrawing is free.
//   cap      matter 0 (hard), sword only: after 5 game frames the depth is capped where it is (Z min = travel).
//   release  ProphecySpearCut::Cleared: the wound beyond the tip + 0.05 cm (withdrawn), or for the spear below the
//            forward exit (the whole spear, pommel included, past the far face of a `Pike Target Thickness` 15 cm
//            target) - 0.05 cm. Then the joint goes and the pair collides again.
//   stain    flesh: the blade's stain follows the deepest penetration (Stain Blade), shown in the readout.
//
// 240 Hz (the labs' rate) against the game's 60 Hz, what changes and what this port does about it:
//   - Acceptance happens before the contact is solved (OnContactValidate rejects the pair): the weapon keeps its
//     incoming motion, no bounce, no recoil. The game accepts after the step and rewinds with Accept Pike Hit, whose
//     clean continuation refuses more than one collision substep (ProphecyJoltHitContinuation.inl, Substeps != 1):
//     at 240 Hz in Unreal the pike would keep the contact impulse. The Unreal port needs that path to support substeps.
//   - Damping: Jolt's damper is implicit (v' = v / (1 + c h)), so the depth a pike stops at is v0 / c whatever the
//     step: the game's 100 / 10 / 1 are kept as they are (no rescaling). Only the deceleration's shape over a frame
//     differs (closer to the continuous e^-ct at 240 Hz).
//   - The hard cap counts game frames (the game's GFrameCounter), not physics steps: 5 frames = 20 steps at 240 Hz.
//   - Contacts are found up to v·h deep: 7.6 cm at 18 m/s and 240 Hz, 31 cm at 60 Hz (more than the 15 cm slab, so
//     Discrete bodies can tunnel through it at 60 Hz; the game's spear asks for CCD).
//   - The tip gate reads the pose before the step: at 240 Hz it is 4× closer, so a slow sword (its cut tip is 1.15 cm
//     past its collider tip) needs ~0.7 m/s along the blade to pass the 0.99 gate (~0.2 m/s at 60 Hz).
//   - The friction switch and the release check run every physics step (the game: once per frame).
// Not ported: slashes (the spear rejects them; a thrown sword hitting flat just bounces), the custom FPikeJoint block
// solver (stock SixDOF here; at 240 Hz the joint error is measured in tests/throw.mjs), wound / blood effects.
//
// Flight: the Throw Lab's Big Throw (Labs/ThrowLab, approved 2026-10-29): 18.34 m/s tip first, 14°/frame of axial
// twist, its reduced air model (aerodynamics.js: pressure 0.27, strength 1, damping 1) applied every physics step,
// gyroscopic force on (the Throw Lab's tumbling fix). Bodies are Discrete like every moving body of the labs.
import * as M from './math.js';

export const MATTERS = ['hard', 'soft', 'flesh'];
export const DAMPINGS = [100, 10, 1];          // A_Sword / A_Spear velocity cut dampings (1/s)
export const GATES = { depth: 0.99, speed: 0.5, angleDeg: 80, relative: 0.1 };
export const CAP_FRAMES = 5;
export const CLEAR = 0.0005;                   // ProphecySpearCut ClearanceCm 0.05 cm
export const BIG_THROW = { speed: 18.34, twistDegPerFrame: 14, air: { strength: 1, pressure: 0.27, damping: 1 } };
// The target: a 2 m × 2 m slab, 15 cm thick (the spear's Pike Target Thickness), standing on the floor 12 m ahead of
// the start, facing the start (-Z), clear of the incline and the wall.
export const TARGET = { center: [-1, 1, 12], half: [1, 1, 0.075] };
const OPEN = 1e4, MAX_WEAPONS = 8, POS_STEPS = 10;

// launch velocity from `from` reaching `to` at `speed` (the low arc, gravity only)
export function aim(from, to, speed, g = 9.81) {
  const d = M.sub(to, from), hz = Math.hypot(d[0], d[2]), y = d[1], v2 = speed * speed;
  if (hz < 1e-6) return M.scale(unit(d), speed);
  const disc = v2 * v2 - g * (g * hz * hz + 2 * y * v2);
  const th = disc >= 0 ? Math.atan((v2 - Math.sqrt(disc)) / (g * hz)) : Math.PI / 4;   // out of reach: 45°
  return [d[0] / hz * speed * Math.cos(th), speed * Math.sin(th), d[2] / hz * speed * Math.cos(th)];
}

const qrot = M.quatRotate, qinv = (q) => [-q[0], -q[1], -q[2], q[3]];
function unit(v) { const l = M.len(v); return l > 1e-12 ? M.scale(v, 1 / l) : [0, 0, 0]; }

// The Throw Lab's reduced air model (Labs/ThrowLab/aerodynamics.js), unchanged, on this file's vector helpers.
function airShape(w) {
  const pts = w.hulls.flat(), z = pts.map((p) => p[2]), sx = w.scale, longScale = sx[2], areaScale = sx[0] * sx[1] * sx[2] / longScale;
  return { mass: w.mass, length: Math.max(...z) - Math.min(...z), sideArea: 0.96 * longScale * Math.sqrt(areaScale), axialArea: 0.001 * areaScale };
}
function airForces(shape, set, axis, velocity, omega, invI, dt) {
  const r = M.scale(axis, -set.pressure * shape.length);
  const pv = M.add(velocity, M.cross(omega, r)), along = M.scale(axis, M.dot(pv, axis)), side = M.sub(pv, along);
  const rho = 0.5 * 1.225 * set.strength;
  const drag = (c, area, flow = M.len(c)) => {
    const s = M.len(c); if (s < 1e-10) return [0, 0, 0];
    const n = M.scale(c, 1 / s), mom = M.cross(r, n), im = 1 / shape.mass + M.dot(mom, invI(mom)), k = rho * area * flow;
    return M.scale(c, -k / (1 + dt * k * im));
  };
  const force = M.add(drag(side, shape.sideArea, M.len(pv)), drag(along, shape.axialArea));
  const swing = M.sub(omega, M.scale(axis, M.dot(omega, axis))), rate = M.len(swing);
  let torque = M.cross(r, force);
  if (rate > 1e-10 && set.damping > 0) {
    const n = M.scale(swing, 1 / rate), k = rho * shape.sideArea * shape.length ** 2 / 12 * Math.max(M.len(velocity), rate * shape.length) * set.damping;
    torque = M.sub(torque, M.scale(swing, k / (1 + dt * k * M.dot(n, invI(n)))));
  }
  return { force, torque };
}

// weapons: data/weapons.json; bin: data/weapons.bin (ArrayBuffer, for the meshes; physics needs only the json)
export class Pierce {
  constructor(sim, weapons) {
    this.sim = sim; this.J = sim.J; this.bi = sim.bi; this.W = weapons;
    this.surface = 0;                // the target's matter (0 hard, 1 soft, 2 flesh)
    this.air = true; this.twist = true;
    this.list = []; this.byId = new Map(); this.frame = 0; this.events = []; this.pending = []; this.h = 1 / 240;
    this.shapes = {}; for (const k of ['sword', 'spear']) this.shapes[k] = this.makeShape(weapons[k]);
    this.target = this.makeTarget();
    this.t1 = new this.J.Vec3(0, 0, 0); this.t2 = new this.J.Vec3(0, 0, 0);
    sim.hook = this;                 // sim.js calls pre(h) / post(h) around every physics step, teleport() before it moves the character
    this.listen();
  }
  // ---- setup
  makeShape(w) {
    const J = this.J, cs = new J.StaticCompoundShapeSettings(), p = new J.Vec3(0, 0, 0), q = new J.Quat(0, 0, 0, 1);
    for (const pts of w.hulls) {
      const hs = new J.ConvexHullShapeSettings(); hs.mMaxConvexRadius = 0.001;
      for (const x of pts) { const v = new J.Vec3(x[0], x[1], x[2]); hs.mPoints.push_back(v); J.destroy(v); }
      const r = hs.Create(); if (r.HasError()) throw new Error('weapon hull: ' + r.GetError().c_str());
      cs.AddShapeShape(p, q, r.Get(), 0);
    }
    const r = cs.Create(); if (r.HasError()) throw new Error('weapon compound: ' + r.GetError().c_str());
    const shape = r.Get(); shape.AddRef();  // ours for the page's life; every throw shares it
    J.destroy(p); J.destroy(q);
    return shape;
  }
  makeTarget() {
    const J = this.J, t = TARGET, shape = new J.BoxShape(new J.Vec3(...t.half), 0.005), p = new J.RVec3(...t.center), r = new J.Quat(0, 0, 0, 1);
    const c = new J.BodyCreationSettings(shape, p, r, J.EMotionType_Static, 0); c.mFriction = 0.7;
    const b = this.bi.CreateBody(c); this.bi.AddBody(b.GetID(), J.EActivation_DontActivate);
    J.destroy(c); J.destroy(p); J.destroy(r);
    return b;
  }
  listen() {
    const J = this.J, L = new J.ContactListenerJS();
    L.OnContactValidate = (b1, b2, base, res) => this.validate(J.wrapPointer(b1, J.Body), J.wrapPointer(b2, J.Body), J.wrapPointer(base, J.RVec3), J.wrapPointer(res, J.CollideShapeResult));
    const keep = (b1, b2, man, set) => this.contact(J.wrapPointer(b1, J.Body), J.wrapPointer(b2, J.Body), J.wrapPointer(set, J.ContactSettings));
    L.OnContactAdded = keep; L.OnContactPersisted = keep; L.OnContactRemoved = () => {};
    this.sim.system.SetContactListener(L); this.listener = L;
  }
  id(b) { return b.GetID().GetIndexAndSequenceNumber(); }
  // the victim's matter: the target slab as picked, the physical character flesh (a bone), anything else hard
  matterOf(id) {
    if (id === this.id(this.target)) return this.surface;
    if (this.sim.active && this.isCharacter(id)) return 2;
    return 0;
  }
  // ---- throwing
  // from: world position of the weapon's pivot; vel: m/s (the weapon flies tip first, its +Z along vel); returns it
  throw(kind, from, vel, opts = {}) {
    const J = this.J, w = this.W[kind];
    if (this.list.length >= MAX_WEAPONS) this.remove(this.list[0]);
    const d = unit(vel), up = Math.abs(d[1]) > 0.95 ? [1, 0, 0] : [0, 1, 0];
    const x = unit(M.cross(up, d)), y = M.cross(d, x);         // breadth (X) level, +Z along the flight
    const q = M.matrixToQuat([...x, ...y, ...d]);  // rows: the local axes in world (flat, row major)
    const p = new J.RVec3(...from), r = new J.Quat(...q);
    const c = new J.BodyCreationSettings(this.shapes[kind], p, r, J.EMotionType_Dynamic, 1);
    c.mOverrideMassProperties = J.EOverrideMassProperties_CalculateInertia; c.mMassPropertiesOverride.mMass = w.mass;
    c.mFriction = w.material.friction; c.mRestitution = w.material.restitution;
    c.mLinearDamping = w.linearDamping; c.mAngularDamping = w.angularDamping;
    c.mMaxAngularVelocity = 3600 * Math.PI / 180; c.mMotionQuality = J.EMotionQuality_Discrete;
    c.mApplyGyroscopicForce = true; c.mAllowSleeping = true;
    const body = this.bi.CreateBody(c); this.bi.AddBody(body.GetID(), J.EActivation_Activate);
    J.destroy(c); J.destroy(p); J.destroy(r);
    const twist = (opts.twist ?? this.twist) ? BIG_THROW.twistDegPerFrame * 60 * Math.PI / 180 : 0;
    this.t1.Set(...vel); this.t2.Set(...M.scale(d, twist)); this.bi.SetLinearAndAngularVelocity(body.GetID(), this.t1, this.t2);
    const mp = body.GetMotionProperties(), m = mp.GetLocalSpaceInverseInertia();
    const invL = [m.GetAxisX(), m.GetAxisY(), m.GetAxisZ()].map((v) => [v.GetX(), v.GetY(), v.GetZ()]);  // columns
    J.destroy(m);
    const wpn = { kind, w, body, id: this.id(body), invL, air: (opts.air ?? this.air) ? airShape(w) : null, cut: null, cuts: 0,
      t: 0, v0: M.len(vel), log: { kind, speed: M.len(vel), events: [] }, done: false };
    this.list.push(wpn); this.byId.set(wpn.id, wpn);
    return wpn;
  }
  remove(wpn) {
    if (wpn.cut) this.unjoint(wpn);
    this.bi.RemoveBody(wpn.body.GetID()); this.bi.DestroyBody(wpn.body.GetID());
    this.byId.delete(wpn.id); this.list = this.list.filter((x) => x !== wpn);
  }
  clear() { for (const w of [...this.list]) this.remove(w); this.pending = []; this.events = []; }
  busy() { return this.list.length > 0; }
  // ---- per body helpers
  pose(b) { const o = b.GetPosition(), r = b.GetRotation(); return { p: [o.GetX(), o.GetY(), o.GetZ()], q: [r.GetX(), r.GetY(), r.GetZ(), r.GetW()] }; }
  pointVel(b, pw) {  // world velocity of the point pw of body b
    if (!b.IsDynamic()) return [0, 0, 0];
    const v = b.GetLinearVelocity(), w = b.GetAngularVelocity(), c = b.GetCenterOfMassPosition();
    return M.add([v.GetX(), v.GetY(), v.GetZ()], M.cross([w.GetX(), w.GetY(), w.GetZ()], M.sub(pw, [c.GetX(), c.GetY(), c.GetZ()])));
  }
  invI(wpn, q) { const ql = qinv(q); return (v) => { const l = qrot(ql, v), c = wpn.invL; return qrot(q, [0, 1, 2].map((i) => c[0][i] * l[0] + c[1][i] * l[1] + c[2][i] * l[2])); }; }
  // ---- contact listener (inside the step: only reads and decisions; joints are made after the step)
  validate(b1, b2, base, res) {
    const J = this.J, i1 = this.id(b1), i2 = this.id(b2), w1 = this.byId.get(i1), w2 = this.byId.get(i2);
    if (!w1 && !w2) return J.ValidateResult_AcceptAllContactsForThisBodyPair;
    const wpn = w1 || w2, mine = w1 ? b1 : b2, other = w1 ? b2 : b1, oid = w1 ? i2 : i1;
    if (wpn.cut && this.ignores(wpn, oid)) return J.ValidateResult_RejectAllContactsForThisBodyPair;  // the joint's pair
    const queued = this.pending.find((p) => p.wpn === wpn);
    if (queued && queued.skel && this.isCharacter(oid)) return J.ValidateResult_RejectAllContactsForThisBodyPair;  // the rest of the skeleton, this step too
    if (wpn.cut || queued || this.byId.has(oid)) return J.ValidateResult_AcceptAllContactsForThisBodyPair;
    const P = res[w1 ? 'mContactPointOn1' : 'mContactPointOn2'], Q = res[w1 ? 'mContactPointOn2' : 'mContactPointOn1'];
    const B = [base.GetX(), base.GetY(), base.GetZ()];
    const tipPt = M.add(B, [P.GetX(), P.GetY(), P.GetZ()]), wound = M.add(B, [Q.GetX(), Q.GetY(), Q.GetZ()]);
    const { p, q } = this.pose(mine), axis = qrot(q, [0, 0, 1]), cut = wpn.w.cut;
    const tipW = M.add(p, M.scale(axis, cut.hilt + cut.bladeLength));
    const vTip = M.sub(this.pointVel(mine, tipW), this.pointVel(other, tipW)), along = M.dot(vTip, axis);
    // the hit's depth along the blade from the hilt of the pose before the step (A_Sword `current location`)
    const depth = (M.dot(M.sub(tipPt, p), axis) - cut.hilt + along * this.h) / cut.bladeLength;
    const angle = Math.acos(Math.max(-1, Math.min(1, along / Math.max(1e-9, M.len(vTip))))) * 180 / Math.PI;
    const ok = depth > GATES.depth && along > GATES.speed && angle < GATES.angleDeg && M.len(vTip) > GATES.relative;
    const matter = this.matterOf(oid);
    if (!ok && wpn.t - (wpn.lastBounce ?? -1) < 0.1) { wpn.lastBounce = wpn.t; return J.ValidateResult_AcceptAllContactsForThisBodyPair; }  // one line per bounce
    if (!ok) wpn.lastBounce = wpn.t;
    wpn.log.events.push({ t: +wpn.t.toFixed(4), hit: ok ? 'pike' : 'bounce', depth: +depth.toFixed(3), along: +along.toFixed(2), angle: +angle.toFixed(1), matter: MATTERS[matter] });
    if (!ok) return J.ValidateResult_AcceptAllContactsForThisBodyPair;
    this.pending.push({ wpn, other, oid, wound, matter, speed: along, angle, skel: this.isCharacter(oid) });
    return J.ValidateResult_RejectAllContactsForThisBodyPair;
  }
  contact(b1, b2, set) {  // a cached contact of a jointed pair: no response either
    const i1 = this.id(b1), i2 = this.id(b2), w = this.byId.get(i1) || this.byId.get(i2);
    if (w && w.cut && this.ignores(w, w === this.byId.get(i1) ? i2 : i1)) set.mIsSensor = true;
  }
  // what a weapon in a cut does not collide with: its victim (the joint's own pair), and for a cut in the physical
  // character the whole character (A_Sword's flesh admission switches the sword to SLIDED_SKEL, which ignores the
  // skeleton, and restores the Sword channel when the last flesh cut ends)
  isCharacter(id) { return !!(this.sim.bodies && this.sim.bodies.some((b) => this.id(b) === id)); }
  ignores(wpn, oid) { return oid === wpn.cut.victim || (wpn.cut.skel && this.isCharacter(oid)); }
  // ---- around every physics step (sim.js)
  pre(h) {
    this.h = h;
    for (const wpn of this.list) {
      wpn.t += h;
      if (wpn.cut) { this.friction(wpn); continue; }
      if (!wpn.air || !wpn.body.IsActive()) continue;
      const { q } = this.pose(wpn.body), axis = qrot(q, [0, 0, 1]), v = wpn.body.GetLinearVelocity(), w = wpn.body.GetAngularVelocity();
      const f = airForces(wpn.air, BIG_THROW.air, axis, [v.GetX(), v.GetY(), v.GetZ()], [w.GetX(), w.GetY(), w.GetZ()], this.invI(wpn, q), h);
      this.t1.Set(...f.force); this.t2.Set(...f.torque); this.bi.AddForce(wpn.body.GetID(), this.t1, this.J.EActivation_Activate); this.bi.AddTorque(wpn.body.GetID(), this.t2, this.J.EActivation_Activate);
    }
  }
  post(h) {
    for (const a of this.pending.splice(0)) this.admit(a);
    for (const wpn of this.list) if (wpn.cut) this.track(wpn);
  }
  // the character's bodies are about to jump (sim reset, parking): cuts in them let go first
  teleport() { for (const wpn of this.list) if (wpn.cut && wpn.cut.skel) this.release(wpn, 'character moved'); }
  // once per game frame, after the frame's physics: the hard cap's frame count
  endFrame() {
    this.frame++;
    for (const wpn of [...this.list]) {
      const c = wpn.cut;
      if (c && c.capIn > 0 && --c.capIn === 0) {
        c.minZ = Math.max(0, Math.min(c.L, c.travel));
        const J = this.J; this.t1.Set(0, 0, c.minZ); this.t2.Set(0, 0, OPEN); c.joint.SetTranslationLimits(this.t1, this.t2);
        this.note(wpn, { capped: +(c.depthCm()).toFixed(2) });
      }
      const o = wpn.body.GetPosition();
      if (o.GetY() < -5 || Math.hypot(o.GetX(), o.GetZ()) > 150) this.remove(wpn);
    }
  }
  // ---- the cut joint
  admit(a) {
    const J = this.J, wpn = a.wpn, cut = wpn.w.cut, { p, q } = this.pose(wpn.body), axis = qrot(q, [0, 0, 1]);
    const X = qrot(q, [1, 0, 0]), Y = qrot(q, [0, 1, 0]);
    let hilt = M.add(p, M.scale(axis, cut.hilt));
    const off = M.sub(a.wound, hilt); hilt = M.add(hilt, M.sub(off, M.scale(axis, M.dot(off, axis))));  // onto the contact line
    const s = new J.SixDOFConstraintSettings(); s.mSpace = J.EConstraintSpace_WorldSpace;
    s.mPosition1 = new J.RVec3(...hilt); s.mPosition2 = new J.RVec3(...a.wound);
    s.mAxisX1 = new J.Vec3(...X); s.mAxisY1 = new J.Vec3(...Y); s.mAxisX2 = new J.Vec3(...X); s.mAxisY2 = new J.Vec3(...Y);
    for (const ax of ['TranslationX', 'TranslationY', 'RotationX', 'RotationY', 'RotationZ']) s.MakeFixedAxis(J['SixDOFConstraintSettings_EAxis_' + ax]);
    const Z = J.SixDOFConstraintSettings_EAxis_TranslationZ;
    if (cut.passThrough) s.MakeFreeAxis(Z); else s.SetLimitedAxis(Z, 0, OPEN);
    const joint = J.castObject(s.Create(wpn.body, a.other), J.SixDOFConstraint); J.destroy(s);
    const ms = joint.GetMotorSettings(Z);
    ms.mSpringSettings.mMode = J.ESpringMode_MassNormalizedStiffnessAndDamping; ms.mSpringSettings.mStiffness = 0; ms.mSpringSettings.mDamping = DAMPINGS[a.matter];
    this.t1.Set(0, 0, 0); joint.SetTargetVelocityCS(this.t1);
    // the game's FPikeJoint corrects its hard hilt stop fully inside the position iterations (beta 1); stock Jolt
    // corrects 20% an iteration, so this joint gets 10 (2 by default): the stop's overshoot at 18 m/s falls from 14.6 to
    // ~2 mm at 240 Hz. Not on the physical character: it would stiffen the whole character island while pierced.
    if (a.matter !== 2 || a.oid === this.id(this.target)) joint.SetNumPositionStepsOverride(globalThis.__pikePosSteps ?? POS_STEPS);
    this.sim.system.AddConstraint(joint);
    const ql = qinv(q), op = this.pose(a.other);
    const c = wpn.cut = {
      joint, victim: a.oid, other: a.other, matter: a.matter, L: cut.bladeLength, pass: cut.passThrough,
      exitZ: cut.passThrough ? cut.rear - cut.hilt - cut.thickness : -Infinity,
      hiltL: qrot(ql, M.sub(hilt, p)), woundL: qrot(qinv(op.q), M.sub(a.wound, op.p)),
      skel: this.isCharacter(a.oid), capIn: a.matter === 0 && !cut.passThrough ? CAP_FRAMES : 0, minZ: 0, on: null, travel: 0, maxDepth: 0, t0: wpn.t, frame0: this.frame,
      depthCm() { return (this.L - this.travel) * 100; },
    };
    this.measure(wpn); c.travel0 = c.travel; c.speed0 = a.speed;
    this.friction(wpn, true);
    wpn.cuts++;
    this.note(wpn, { pierce: MATTERS[a.matter], damping: DAMPINGS[a.matter], speed: +a.speed.toFixed(2), angle: +a.angle.toFixed(1), depthCm: +c.depthCm().toFixed(2), victim: a.oid === this.id(this.target) ? 'target' : this.matterOf(a.oid) === 2 ? 'character' : 'scene' });
  }
  unjoint(wpn) { this.sim.system.RemoveConstraint(wpn.cut.joint); wpn.cut = null; }  // the system held the only reference: freed
  release(wpn, why) {
    const c = wpn.cut, v = this.axial(wpn);
    this.note(wpn, { release: why, depthCm: +c.depthCm().toFixed(2), maxDepthCm: +(c.maxDepth * 100).toFixed(2), afterS: +(wpn.t - c.t0).toFixed(4), axialSpeed: +v.toFixed(2) });
    this.unjoint(wpn); this.bi.ActivateBody(wpn.body.GetID());
  }
  // blade-frame travel of the wound (Z: from the hilt toward the tip; the depth inside is L - Z) and transverse error
  measure(wpn) {
    const c = wpn.cut, a = this.pose(wpn.body), b = this.pose(c.other);
    const hilt = M.add(a.p, qrot(a.q, c.hiltL)), wound = M.add(b.p, qrot(b.q, c.woundL)), d = qrot(qinv(a.q), M.sub(wound, hilt));
    c.travel = d[2]; c.side = Math.hypot(d[0], d[1]);
    c.maxDepth = Math.max(c.maxDepth, Math.min(c.L, c.L - c.travel));
    return { hilt, wound, axis: qrot(a.q, [0, 0, 1]) };
  }
  axial(wpn) {  // wound travel speed along the blade (+ = toward the tip = withdrawal), m/s
    const c = wpn.cut, m = this.measure(wpn);
    return M.dot(M.sub(this.pointVel(c.other, m.wound), this.pointVel(wpn.body, m.wound)), m.axis);
  }
  friction(wpn, force = false) {
    const c = wpn.cut, s = this.axial(wpn), on = s > 0.001 ? false : s < -0.001 ? true : (c.on ?? true);
    if (on === c.on && !force) return;
    c.on = on; c.joint.SetMotorState(this.J.SixDOFConstraintSettings_EAxis_TranslationZ, on ? this.J.EMotorState_PositionAndVelocity : this.J.EMotorState_Off);
  }
  track(wpn) {
    const c = wpn.cut; this.measure(wpn);
    c.sideMax = Math.max(c.sideMax || 0, c.side);
    if (c.travel > c.L + CLEAR) this.release(wpn, 'withdrawn');
    else if (c.pass && c.travel < c.exitZ - CLEAR) this.release(wpn, 'through');
    else if (!c.stopped && Math.abs(this.axial(wpn)) < 0.01 && wpn.t - c.t0 > 0.05) {
      c.stopped = true; this.note(wpn, { stopped: +c.depthCm().toFixed(2), afterS: +(wpn.t - c.t0).toFixed(4) });
    }
  }
  note(wpn, e) { e.t = +wpn.t.toFixed(4); wpn.log.events.push(e); this.events.push({ kind: wpn.kind, ...e }); }
  // ---- for drawing / the recorder: [{ k: 0 sword | 1 spear, p, q, s: 0 flying, 1 in a cut, 2 resting }], and the readout
  states() {
    return this.list.map((w) => { const { p, q } = this.pose(w.body); return { k: w.kind === 'spear' ? 1 : 0, p, q, s: w.cut ? 1 : w.body.IsActive() ? 0 : 2 }; });
  }
  readout() {
    const w = this.list[this.list.length - 1]; if (!w) return null;
    const c = w.cut, v = w.body.GetLinearVelocity();
    return { kind: w.kind, t: w.t, speed: Math.hypot(v.GetX(), v.GetY(), v.GetZ()), cut: c ? { matter: MATTERS[c.matter], depthCm: c.depthCm(), maxCm: c.maxDepth * 100, friction: c.on, capIn: c.capIn, sideMm: c.side * 1000 } : null,
      cuts: w.cuts, last: w.log.events[w.log.events.length - 1] || null };
  }
}
