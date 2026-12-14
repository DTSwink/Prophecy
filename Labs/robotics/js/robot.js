// lab/robotics: the game's physical robot (MimicKit character on Jolt), as ported to Unreal on Oct 26
// (Prophecy Docs/RobotLocomotion.md; the frozen handoff Exports/MimicKitEquipment/Recovery_Pelvismax161960_Unreal_20261026,
// exported by tools/export_robot.py into data/robot/).
//   rig:     15 bodies / 23 primitives / 14 SixDOF joints / 34 motor axes, exactly as jolt/fixture.cpp builds them:
//            mass and inertia provided, compound + offset centre of mass, fixed translation, hinge limits, motors in
//            PositionAndVelocity with zero stiffness and the trained damping gains and torque caps, target angular
//            velocity in child constraint space; floor friction 1, restitution 0, self contacts frictionless; per-body
//            drag before every step; 40 velocity / 8 position iterations; 240 Hz physics, 8 substeps per policy tick.
//   limits:  'native-pelvismax-spherical32': ball joints are free in the SixDOF and limited by a total-angle sphere
//            (radius = largest exported bound), a 32 Hz critically damped soft limit. The fixture solves it inside
//            Jolt's solver (a custom constraint the JS build can't host); here the same soft-limit impulse
//            (Jolt's AngleConstraintPart with SpringSettings 32 Hz / 1) is applied before each substep.
//   contact: the fixture's rule ignores separated manifolds of the robot; its self-test shows that equals a zero
//            speculative contact distance, which this robot-only world uses.
//   policy:  the actor MLP (154 -> 1024 -> 1024 -> 512 -> 34 motor velocities + 2 phase), observation
//            normalisation / clamp 10, action scaling and per-axis bounds as in the ONNX, float32 weights.
// Frames: the robot world is the training frame (Z up, metres, quaternions x, y, z, w; body positions are body origins,
// linear velocities centre-of-mass velocities). The lab world (Y up) maps to it with W = [x, z, y] (a reflection, det -1,
// as the lab's bone frames are the training bone frames with local Y negated): p_lab = W p_train, and for a bone,
// C_lab = W C_train S with S = diag(1, -1, 1) (C: columns = local axes in world).
import { fetchBin } from './recorder.js';
import { loadJolt } from './jolt.js';
import { createBodyWithID, bodyIndex } from './medias.js';
import { registerClasses } from './capture.js';  // (in medias res: its classes rebuilt after a reload)
// in medias res (js/medias.js): hosted, every robot body has a chosen index, so a kept frame finds it whatever was made
// before it (the robot loads after the world): its bodies, its strikers, its cubes
const ROBOT_ID0 = 9300, RSTRIKER_ID0 = 9170, RCUBE_ID0 = 9190;

// ---------------------------------------------------------------- quaternions (x, y, z, w), Hamilton, column vectors
export const Q = {
  mul: (a, b) => [a[3] * b[0] + a[0] * b[3] + a[1] * b[2] - a[2] * b[1], a[3] * b[1] - a[0] * b[2] + a[1] * b[3] + a[2] * b[0],
    a[3] * b[2] + a[0] * b[1] - a[1] * b[0] + a[2] * b[3], a[3] * b[3] - a[0] * b[0] - a[1] * b[1] - a[2] * b[2]],
  conj: (q) => [-q[0], -q[1], -q[2], q[3]],
  rot: (q, v) => {  // v + w t + q x t, t = 2 q x v
    const t = [2 * (q[1] * v[2] - q[2] * v[1]), 2 * (q[2] * v[0] - q[0] * v[2]), 2 * (q[0] * v[1] - q[1] * v[0])];
    return [v[0] + q[3] * t[0] + q[1] * t[2] - q[2] * t[1], v[1] + q[3] * t[1] + q[2] * t[0] - q[0] * t[2], v[2] + q[3] * t[2] + q[0] * t[1] - q[1] * t[0]];
  },
  norm: (q) => { const n = Math.hypot(q[0], q[1], q[2], q[3]) || 1; return [q[0] / n, q[1] / n, q[2] / n, q[3] / n]; },
  fromMat: (m) => {  // m: 3x3 rows; columns = local axes
    const t = m[0][0] + m[1][1] + m[2][2]; let q;
    if (t > 0) { const s = Math.sqrt(t + 1) * 2; q = [(m[2][1] - m[1][2]) / s, (m[0][2] - m[2][0]) / s, (m[1][0] - m[0][1]) / s, 0.25 * s]; }
    else if (m[0][0] > m[1][1] && m[0][0] > m[2][2]) { const s = Math.sqrt(1 + m[0][0] - m[1][1] - m[2][2]) * 2; q = [0.25 * s, (m[0][1] + m[1][0]) / s, (m[0][2] + m[2][0]) / s, (m[2][1] - m[1][2]) / s]; }
    else if (m[1][1] > m[2][2]) { const s = Math.sqrt(1 + m[1][1] - m[0][0] - m[2][2]) * 2; q = [(m[0][1] + m[1][0]) / s, 0.25 * s, (m[1][2] + m[2][1]) / s, (m[0][2] - m[2][0]) / s]; }
    else { const s = Math.sqrt(1 + m[2][2] - m[0][0] - m[1][1]) * 2; q = [(m[0][2] + m[2][0]) / s, (m[1][2] + m[2][1]) / s, 0.25 * s, (m[1][0] - m[0][1]) / s]; }
    return Q.norm(q);
  },
  toMat: (q) => [Q.rot(q, [1, 0, 0]), Q.rot(q, [0, 1, 0]), Q.rot(q, [0, 0, 1])],  // columns
  axisAngle: (q) => { if (q[3] < 0) q = q.map((x) => -x); const s = Math.hypot(q[0], q[1], q[2]); if (s < 1e-9) return [[1, 0, 0], 0]; return [[q[0] / s, q[1] / s, q[2] / s], 2 * Math.atan2(s, q[3])]; },
};
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const add = (a, b) => [a[0] + b[0], a[1] + b[1], a[2] + b[2]];
const scl = (a, s) => [a[0] * s, a[1] * s, a[2] * s];
const v3 = (v) => [v.GetX(), v.GetY(), v.GetZ()];
// lab/robotics, one shared world (Nov 11): hosted in the characters' world (Y up, the lab frame) the robot's bodies are
// its training-frame bodies mirrored by W (det -1, an involution): positions / polar vectors (velocity, force) W v,
// rotations (-W qv, qw), pseudovectors (angular velocity, torque, angular impulse) -W v, body-local data (shape offsets,
// COM, joint anchors and axes) W, inertia W I W. A joint frame (W x, W y) has Z = -W z, so constraint-space vectors map
// (x, y, z) -> (-x, -y, z) for pseudovectors (motor angular velocity, target orientation) and (x, y, -z) for polar ones
// (translation limits). Physics is mirror symmetric, so the robot behaves as in its own world; every Jolt read / write
// goes through these (identity when the robot has its own world).
const reflQ = (q) => [-q[0], -q[2], -q[1], q[3]], negW = (v) => [-v[0], -v[2], -v[1]];
// the world-wide Jolt settings Robot.usePhysics swaps
const PHYS_FIELDS = ['mNumVelocitySteps', 'mNumPositionSteps', 'mSpeculativeContactDistance', 'mBaumgarte', 'mPenetrationSlop', 'mMaxPenetrationDistance',
  'mLinearCastThreshold', 'mLinearCastMaxPenetration', 'mManifoldTolerance', 'mMinVelocityForRestitution', 'mAllowSleeping', 'mTimeBeforeSleep',
  'mPointVelocitySleepThreshold', 'mConstraintWarmStart', 'mUseBodyPairContactCache', 'mUseManifoldReduction', 'mUseLargeIslandSplitter', 'mCheckActiveEdges',
  'mBodyPairCacheMaxDeltaPositionSq', 'mBodyPairCacheCosMaxDeltaRotationDiv', 'mContactNormalCosMaxDeltaRotation', 'mContactPointPreserveLambdaMaxDistSq'];
const IDLE_PELVIS_HEADING = -165 * Math.PI / 180;
// Dead mode (lab/robotics): the relaxed posture the joint springs pull toward, as rotations in degrees about the
// training-frame axes at the rest pose (this rig at rest: Z up, toes toward -X, right side -Y), applied at each joint
// (child relative to its parent), abduction first. After the microgravity neutral body posture (NASA Man-Systems
// Integration Standards): hips and knees flexed, ankles plantar-flexed, arms forward with the elbows bent, head and
// trunk tipped forward; toned down for a body lying on the ground. +Y flexes hips / shoulders / elbows (distal end
// toward the toes), -Y flexes knees, trunk, neck and plantar-flexes the ankles; -X abducts the right limbs, +X the left.
const DEAD_POSTURE = {
  torso: [['y', -8]], head: [['y', -18]],
  right_upper_arm: [['x', 15], ['y', 35]], left_upper_arm: [['x', -15], ['y', 35]],
  right_lower_arm: [['y', 70]], left_lower_arm: [['y', 70]],
  right_thigh: [['x', -8], ['y', 40]], left_thigh: [['x', 8], ['y', 40]],
  right_shin: [['y', -55]], left_shin: [['y', -55]],
  right_foot: [['y', -20]], left_foot: [['y', -20]],
};  // where idle settles the pelvis +X (training frame), see anchorFacing
function solve3(A, b) {  // Cramer's rule (A symmetric positive definite: a body's inertia)
  const det = (m) => m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1]) - m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0]) + m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0]);
  const D = det(A) || 1e-12;
  return [0, 1, 2].map((c) => det(A.map((row, r) => row.map((x, k) => (k === c ? b[r] : x)))) / D);
}
const q4 = (q) => [q.GetX(), q.GetY(), q.GetZ(), q.GetW()];

// ---------------------------------------------------------------- lab <-> training frame
// W swaps Y and Z (lab Y up <-> training Z up); it is its own inverse.
export const W = (v) => [v[0], v[2], v[1]];
// a bone frame from the lab (row matrix R: rows = the bone's local axes in lab world) to a training quaternion
export function boneToTrain(R) {
  // C_lab = R^T (columns = local axes); C_train = W C_lab S
  const ax = [[R[0], R[1], R[2]], [-R[3], -R[4], -R[5]], [R[6], R[7], R[8]]].map(W);  // columns of C_train
  return Q.fromMat([[ax[0][0], ax[1][0], ax[2][0]], [ax[0][1], ax[1][1], ax[2][1]], [ax[0][2], ax[1][2], ax[2][2]]]);
}
// a training rotation to a lab row matrix (for a bone): R = (W C S)^T
export function trainToBone(q) {
  const c = Q.toMat(q).map(W); c[1] = scl(c[1], -1);
  return [c[0][0], c[0][1], c[0][2], c[1][0], c[1][1], c[1][2], c[2][0], c[2][1], c[2][2]];
}

// ---------------------------------------------------------------- the actor MLP (exactly the ONNX graph)
export class Policy {
  constructor(spec, buffer) {
    const f = new Float32Array(buffer), get = {};
    for (const l of spec.layout) get[l.name] = { a: f.subarray(l.offset, l.offset + l.shape.reduce((x, y) => x * y, 1)), shape: l.shape };
    this.g = get; this.inputs = spec.inputs; this.motors = spec.motors; this.name = spec.checkpoint;
    this.h = [new Float32Array(1024), new Float32Array(1024), new Float32Array(512)];
    this.x = new Float32Array(spec.inputs);
  }
  static dense(W, b, x, out, relu) {
    const n = W.shape[0], m = W.shape[1], w = W.a, bb = b.a;
    for (let i = 0; i < n; i++) {
      let s = bb[i]; const o = i * m;
      for (let k = 0; k < m; k++) s += w[o + k] * x[k];
      out[i] = relu && s < 0 ? 0 : s;
    }
    return out;
  }
  run(obs) {  // obs: 154 floats -> { motor: 34 rad/s child-local, phase: [cos, sin] }
    const g = this.g, x = this.x;
    for (let i = 0; i < x.length; i++) { const v = Math.fround((Math.fround(obs[i]) - g.obs_mean.a[i]) / g.obs_std.a[i]); x[i] = v < -10 ? -10 : v > 10 ? 10 : v; }
    const h0 = Policy.dense(g['layers.0.weight'], g['layers.0.bias'], x, this.h[0], true);
    const h1 = Policy.dense(g['layers.2.weight'], g['layers.2.bias'], h0, this.h[1], true);
    const h2 = Policy.dense(g['layers.4.weight'], g['layers.4.bias'], h1, this.h[2], true);
    const m = Policy.dense(g['motor.weight'], g['motor.bias'], h2, new Float32Array(this.motors), false);
    for (let i = 0; i < m.length; i++) { const v = m[i] * g.action_std.a[i] + g.action_mean.a[i]; m[i] = Math.min(Math.max(v, g.action_min.a[i]), g.action_max.a[i]); }
    const p = Policy.dense(g['phase.weight'], g['phase.bias'], h2, new Float32Array(2), false), n = Math.max(Math.hypot(p[0], p[1]), 1e-6);
    return { motor: m, phase: [p[0] / n, p[1] / n] };
  }
}

// ---------------------------------------------------------------- loading
export async function loadRobot(fetchJson = async (u) => (await fetch(u)).json(), bin = fetchBin) {
  const rig = await fetchJson('data/robot/rig.json');
  const policies = {};
  for (const [k, spec] of Object.entries(rig.policies)) if (!spec.lazy) policies[k] = new Policy(spec, await bin('data/robot/' + spec.file));
  const J = await loadJolt();  // the game's Jolt (js/jolt.js)
  const r = new Robot(J, rig, policies); r.loadBin = bin;
  return r;
}

// ---------------------------------------------------------------- the robot world
export class Robot {
  constructor(J, rig, policies, host = null) {
    this.J = J; this.rig = rig; this.policies = policies; this.host = host;
    const m = !!host;
    // the mirror adapter (identity in the robot's own world)
    this.mp = m ? W : (v) => v; this.mq = m ? reflQ : (q) => q; this.mw = m ? negW : (v) => v;
    this.csW = m ? (v) => [-v[0], -v[1], v[2]] : (v) => v; this.csQ = m ? (q) => [-q[0], -q[1], q[2], q[3]] : (q) => q;
    this.csP = m ? (v) => [v[0], v[1], -v[2]] : (v) => v;
    if (host) this.hostWorld(host); else this.ownWorld(rig);
    this.v = new J.Vec3(0, 0, 0); this.v2 = new J.Vec3(0, 0, 0); this.rv = new J.RVec3(0, 0, 0); this.q = new J.Quat(0, 0, 0, 1);
    if (!host) this.system.SetGravity(this.vec([0, 0, -9.81]));
    this.buildRig(rig);
    if (host) { this.setRate(host.hz); this.park(); }
  }
  ownWorld(rig) {
    const J = this.J;
    const settings = new J.JoltSettings(); settings.mMaxWorkerThreads = 0;
    const filter = new J.ObjectLayerPairFilterTable(2); filter.EnableCollision(0, 1); filter.EnableCollision(1, 1);
    const bp = new J.BroadPhaseLayerInterfaceTable(2, 2);
    for (const l of [0, 1]) { const b = new J.BroadPhaseLayer(l); bp.MapObjectToBroadPhaseLayer(l, b); J.destroy(b); }
    settings.mObjectLayerPairFilter = filter; settings.mBroadPhaseLayerInterface = bp;
    settings.mObjectVsBroadPhaseLayerFilter = new J.ObjectVsBroadPhaseLayerFilterTable(bp, 2, filter, 2);
    this.world = new J.JoltInterface(settings); J.destroy(settings);
    this.system = this.world.GetPhysicsSystem(); this.bi = this.system.GetBodyInterface();
    const ps = this.system.GetPhysicsSettings();
    ps.mNumVelocitySteps = rig.profile.velocity_iterations; ps.mNumPositionSteps = rig.profile.position_iterations;
    ps.mSpeculativeContactDistance = 0;  // == the fixture's separated-manifold rule for the robot (its contact self-test)
    this.system.SetPhysicsSettings(ps);
    this.v = new J.Vec3(0, 0, 0);
    // floor: 200 x 200 m slab, top at z = 0 (fixture: BoxShape(100, 100, .1) at z -.1), friction 1, restitution 0
    {
      const c = new J.BodyCreationSettings(new J.BoxShape(new J.Vec3(100, 100, 0.1), 0), new J.RVec3(0, 0, -0.1), new J.Quat(0, 0, 0, 1), J.EMotionType_Static, 0);
      c.mFriction = rig.profile.floor_friction; c.mRestitution = rig.profile.floor_restitution;
      this.floor = this.bi.CreateBody(c); this.bi.AddBody(this.floor.GetID(), J.EActivation_DontActivate); J.destroy(c);
    }
    // self contacts frictionless (TRANSFER_FRICTIONLESS_SELF); the bar and the floor keep their friction
    const listener = new J.ContactListenerJS(), self = this;
    const frictionless = (b1, b2, m, s) => {
      const a = J.wrapPointer(b1, J.Body), b = J.wrapPointer(b2, J.Body);
      if (a.GetObjectLayer() === 1 && b.GetObjectLayer() === 1 && !self.isBar(a) && !self.isBar(b) && !self.isCube(a) && !self.isCube(b)) J.wrapPointer(s, J.ContactSettings).mCombinedFriction = 0;
    };
    listener.OnContactValidate = () => J.ValidateResult_AcceptAllContactsForThisBodyPair;
    listener.OnContactAdded = frictionless; listener.OnContactPersisted = frictionless;
    listener.OnContactRemoved = () => {};
    this.system.SetContactListener(listener); this.listener = listener;
  }
  // the characters' world (js/sim.js): its rate, settings and floor; the robot's own rules per body / contact, as the
  // game's one world has them (ProphecyJoltRobotState.inl RobotContact, the fixture's per-body iterations): a robot
  // contact uses touching points only (here: a separated manifold is ignored, the fixture's rule), robot self contacts are
  // frictionless, robot vs static friction 1 / restitution 0; 40 velocity / 8 position iterations on its bodies and joints
  hostWorld(host) {
    const J = this.J;
    this.world = host.world; this.system = host.system; this.bi = host.bi; this.floor = null;
    this.ids = new Set();
    if (!globalThis.__noHook) host.addContactHook((a, b, man, set) => {  // (__noHook: tests)
      const A = J.wrapPointer(a, J.Body), B = J.wrapPointer(b, J.Body);
      const ra = this.ids.has(A.GetID().GetIndexAndSequenceNumber()), rb = this.ids.has(B.GetID().GetIndexAndSequenceNumber());
      if (!ra && !rb) return;
      const s = J.wrapPointer(set, J.ContactSettings);
      if (!globalThis.__noSepRule && J.wrapPointer(man, J.ContactManifold).mPenetrationDepth < 0) { s.mIsSensor = true; return; }  // separated: no response (__noSepRule: tests)
      if (ra && rb) s.mCombinedFriction = 0;
      else if (A.IsStatic() || B.IsStatic()) { s.mCombinedFriction = 1; s.mCombinedRestitution = 0; }
    });
  }
  buildRig(rig) {
    const J = this.J, n = rig.bodies.length, host = this.host;
    // bodies
    const group = new J.GroupFilterTable(n);
    for (const [a, b] of rig.disabledPairs) group.DisableCollision(a, b);
    this.bodies = [];
    rig.bodies.forEach((b, i) => {
      const compound = new J.StaticCompoundShapeSettings();
      for (let si = b.shapes[0]; si < b.shapes[1]; si++) {
        const s = rig.shapes[si];
        let inner, r = s.q;
        if (s.kind === 'capsule') { inner = new J.CapsuleShapeSettings(s.size[1], s.size[0]); r = Q.mul(r, [Math.SQRT1_2, 0, 0, Math.SQRT1_2]); }
        else if (s.kind === 'box') inner = new J.BoxShapeSettings(new J.Vec3(...s.size), 0);
        else inner = new J.SphereShapeSettings(s.size[0]);
        // mirrored: offset W p, rotation W R S0 (S0 flips the shape's own x: boxes and capsules are symmetric, so this is
        // the same set, as a proper rotation)
        if (host) { const C = Q.toMat(r); r = Q.fromMat([[-C[0][0], C[1][0], C[2][0]], [-C[0][2], C[1][2], C[2][2]], [-C[0][1], C[1][1], C[2][1]]]); }
        compound.AddShape(new J.Vec3(...this.mp(s.p)), new J.Quat(...r), inner, 0);
      }
      const r0 = compound.Create();
      if (r0.HasError()) throw new Error('robot shape ' + b.name + ': ' + r0.GetError().c_str());
      const c0 = r0.Get().GetCenterOfMass(), offset = sub(this.mp(b.com), [c0.GetX(), c0.GetY(), c0.GetZ()]);
      const r1 = new J.OffsetCenterOfMassShapeSettings(new J.Vec3(...offset), compound).Create();
      if (r1.HasError()) throw new Error('robot shape ' + b.name + ': ' + r1.GetError().c_str());
      const shape = r1.Get();
      const c = new J.BodyCreationSettings(shape, new J.RVec3(...this.mp([0, 0, 1 + i])), new J.Quat(0, 0, 0, 1), J.EMotionType_Dynamic, 1);
      c.mFriction = rig.profile.floor_friction; c.mRestitution = rig.profile.floor_restitution;
      c.mLinearDamping = b.linearDamping; c.mAngularDamping = b.angularDamping; c.mAllowSleeping = false;
      c.mMaxAngularVelocity = b.maxAngular; c.mMaxLinearVelocity = Math.min(b.maxLinear, 1e6);
      c.mCollisionGroup.SetGroupFilter(group); c.mCollisionGroup.SetGroupID(host ? 2 : 0); c.mCollisionGroup.SetSubGroupID(i);  // (hosted: the characters are 0, 1)
      c.mOverrideMassProperties = J.EOverrideMassProperties_MassAndInertiaProvided;
      c.mMassPropertiesOverride.mMass = b.mass;
      // inertia = B diag(I) B^T (fixture), built here: Jolt's JS matrix products return shared temporaries
      const Bc = Q.toMat(b.inertiaQ), It = [0, 1, 2].map((r) => [0, 1, 2].map((cc) => Bc[0][r] * b.inertia[0] * Bc[0][cc] + Bc[1][r] * b.inertia[1] * Bc[1][cc] + Bc[2][r] * b.inertia[2] * Bc[2][cc]));
      const pm = host ? [0, 2, 1] : [0, 1, 2], I3 = pm.map((r) => pm.map((cc) => It[r][cc]));  // mirrored: W I W
      const Mi = new J.Mat44();
      for (let k = 0; k < 4; k++) { const col = new J.Vec4(k < 3 ? I3[0][k] : 0, k < 3 ? I3[1][k] : 0, k < 3 ? I3[2][k] : 0, k === 3 ? 1 : 0); Mi.SetColumn4(k, col); J.destroy(col); }
      c.mMassPropertiesOverride.mInertia = Mi; J.destroy(Mi);
      const body = this.make(c, ROBOT_ID0 + i); this.bi.AddBody(body.GetID(), J.EActivation_Activate); J.destroy(c);
      this.bodies.push(body); if (this.ids) this.ids.add(body.GetID().GetIndexAndSequenceNumber());
    });
    // joints
    this.joints = rig.joints.map((j, ji) => {
      const s = new J.SixDOFConstraintSettings();
      s.mSpace = J.EConstraintSpace_LocalToBodyCOM; s.mSwingType = J.ESwingType_Cone;
      const mp = this.mp;
      s.mPosition1 = new J.RVec3(...mp(sub(j.parentP, rig.bodies[j.parent].com))); s.mPosition2 = new J.RVec3(...mp(sub(j.childP, rig.bodies[j.child].com)));
      s.mAxisX1 = new J.Vec3(...mp(Q.rot(j.parentQ, [1, 0, 0]))); s.mAxisY1 = new J.Vec3(...mp(Q.rot(j.parentQ, [0, 1, 0])));
      s.mAxisX2 = new J.Vec3(...mp(Q.rot(j.childQ, [1, 0, 0]))); s.mAxisY2 = new J.Vec3(...mp(Q.rot(j.childQ, [0, 1, 0])));
      const ball = j.actions.every((a) => a >= 0);
      const A = [J.SixDOFConstraintSettings_EAxis_RotationX, J.SixDOFConstraintSettings_EAxis_RotationY, J.SixDOFConstraintSettings_EAxis_RotationZ];
      const T = [J.SixDOFConstraintSettings_EAxis_TranslationX, J.SixDOFConstraintSettings_EAxis_TranslationY, J.SixDOFConstraintSettings_EAxis_TranslationZ];
      for (let k = 0; k < 3; k++) {
        s.MakeFixedAxis(T[k]);
        if (j.modes[k] === 2) s.MakeFixedAxis(A[k]); else if (ball) s.MakeFreeAxis(A[k]); else s.SetLimitedAxis(A[k], -j.limits[k], j.limits[k]);
        // the bindings hand out copies of these structs: build them, then assign
        const spring = new J.SpringSettings(); spring.mMode = J.ESpringMode_StiffnessAndDamping; spring.mStiffness = 0; spring.mDamping = j.gains[1];
        const m = new J.MotorSettings(); m.mSpringSettings = spring; m.mMinTorqueLimit = -rig.torqueCaps[ji][k]; m.mMaxTorqueLimit = rig.torqueCaps[ji][k];
        s.set_mMotorSettings(3 + k, m); J.destroy(m); J.destroy(spring);
      }
      const c = J.castObject(s.Create(this.bodies[j.parent], this.bodies[j.child]), J.SixDOFConstraint);
      const check = c.GetMotorSettings(A[0]);
      if (Math.abs(check.mSpringSettings.mDamping - j.gains[1]) > 1e-3 || check.mSpringSettings.mStiffness !== 0) throw new Error('robot motor settings did not stick');
      for (let k = 0; k < 3; k++) c.SetMotorState(A[k], J.EMotorState_PositionAndVelocity);
      if (host) host.addC(c, 'r.' + ji); else this.system.AddConstraint(c); J.destroy(s);
      if (host) c.AddRef();  // hosted: park removes it from the world, which would free it (the world held its only reference)
      return { c, spec: j, ball, radius: Math.max(...j.limits), childInv: Q.conj(j.childQ) };
    });
    this.local = rig.local.map((q) => Q.conj(q));  // inverse rest local rotations
    this.actions = new Float32Array(34); this.phase = [1, 0]; this.bar = null; this.stats = { limitImpulses: 0, steps: 0 };
  }
  vec(a) { this.v.Set(a[0], a[1], a[2]); return this.v; }
  isBar(b) { const bar = this.host ? this.host.cyl : this.bar; return !!bar && this.J.getPointer(b) === this.J.getPointer(bar); }
  // hosted: out of the shared world while the NN has the character (its bodies and joints removed: parked inactive
  // bodies left in it changed the characters' simulation from one reset to the next); setState puts them back
  park() {
    if (!this.host || this.parked) return;
    for (const j of this.joints) this.host.remC(j.c);
    this.bodies.forEach((b, i) => {
      this.rv.Set(-1000 - 3 * i, -80, -1000); this.q.Set(0, 0, 0, 1);
      this.bi.SetPositionAndRotation(b.GetID(), this.rv, this.q, this.J.EActivation_DontActivate);
      this.v2.Set(0, 0, 0); this.bi.SetLinearAndAngularVelocity(b.GetID(), this.v2, this.v2); this.bi.RemoveBody(b.GetID());
    });
    this.parked = true;
  }
  unpark() {
    if (!this.host || !this.parked) return;
    for (const b of this.bodies) this.bi.AddBody(b.GetID(), this.J.EActivation_Activate);
    this.joints.forEach((j, ji) => this.host.addC(j.c, 'r.' + ji));
    this.parked = false;
  }
  // ---- whose physics (lab/robotics, "robot in the sim world" check): null = the robot's own world as trained (240 Hz,
  // its iterations, speculative distance 0, floor friction 1); or another world's: { system (its PhysicsSystem: every
  // world-wide setting is copied), hz (its step rate), floorFriction }. Physics is mirror- and rotation-symmetric, so
  // this is how the robot would behave living in that world (frames aside); its bodies keep their own settings.
  usePhysics(other = null) {
    if (this.host) return;  // hosted: the shared world's physics already
    const ps = this.system.GetPhysicsSettings();
    if (!this.ownPhysics) this.ownPhysics = Object.fromEntries(PHYS_FIELDS.map((k) => [k, ps[k]]));
    const src = other ? other.system.GetPhysicsSettings() : null;
    for (const k of PHYS_FIELDS) ps[k] = src ? src[k] : this.ownPhysics[k];
    this.system.SetPhysicsSettings(ps);
    this.floor.SetFriction(other ? other.floorFriction : this.rig.profile.floor_friction);
    this.hz = other ? other.hz : this.rig.physicsHz;
    this.physicsFrom = other ? other.name || 'other' : null;
  }
  // its own world at 60 or 240 Hz (lab Options > Robot physics). Below the trained rate the solver gets proportionally
  // more iterations per step (60 Hz: 80 velocity / 16 position): with the trained 40 / 8 the 60 Hz checkpoints sink
  // and fall within 3 s; with 80 / 16 they stand, walk, run and turn like the 240 Hz ones (measured 2026-11-10,
  // physics 1.3 ms per tick instead of 2.7). In another world (usePhysics) that world's rate and settings apply.
  setRate(hz) {
    if (this.host) {  // the shared world's rate; the robot's iterations per body and joint (x2 at 60 Hz, as its own world)
      this.hz = hz; const k = Math.max(1, Math.round(this.rig.physicsHz / hz / 2)), pv = this.rig.profile.velocity_iterations * k, pp = this.rig.profile.position_iterations * k;
      for (const b of this.bodies) { const m = b.GetMotionProperties(); m.SetNumVelocityStepsOverride(pv); m.SetNumPositionStepsOverride(pp); }
      for (const j of this.joints) { j.c.SetNumVelocityStepsOverride(pv); j.c.SetNumPositionStepsOverride(pp); }
      this.iterations = [pv, pp]; this.specLimits = hz < this.rig.physicsHz;
      return;
    }
    if (this.physicsFrom) return;
    if (!this.ownPhysics) this.usePhysics(null);
    this.hz = hz;
    const ps = this.system.GetPhysicsSettings(), k = Math.max(1, Math.round(this.rig.physicsHz / hz / 2));
    ps.mNumVelocitySteps = this.ownPhysics.mNumVelocitySteps * k; ps.mNumPositionSteps = this.ownPhysics.mNumPositionSteps * k;
    this.system.SetPhysicsSettings(ps);
    this.specLimits = hz < this.rig.physicsHz;  // below the trained rate the ball limits are speculative (sphericalLimits)
  }
  // OLD LAB (temporary, lab/robotics): as before frame-locked time: the cubes LinearCast (the bar stays dynamic)
  setOld(on) {
    if (!!this.old === on) return; this.old = on; const J = this.J;
    for (const c of this.cubes || []) this.bi.SetMotionQuality(c.body.GetID(), on ? J.EMotionQuality_LinearCast : J.EMotionQuality_Discrete);
  }
  isCube(b) { return !!this.cubes && this.cubes.some((c) => this.J.getPointer(c.body) === this.J.getPointer(b)); }
  // ---- thrown cubes (lab/robotics): the lab's cubes (js/sim.js, lab world) live here while the robot is on, so they
  // really hit it. States in and out are in the lab world (W, a reflection: q -> (-W qv, qw), w -> -W w).
  addCube(st) {
    const J = this.J; this.cubes = this.cubes || [];
    if (this.cubes.length >= 6) this.removeCube(this.cubes[0]);
    const h = st.size / 2, qv = W(st.q), q = [-qv[0], -qv[1], -qv[2], st.q[3]];
    const c = new J.BodyCreationSettings(new J.BoxShape(new J.Vec3(h, h, h), 0.01), new J.RVec3(...this.mp(W(st.p))), new J.Quat(...this.mq(q)), J.EMotionType_Dynamic, 1);
    c.mOverrideMassProperties = J.EOverrideMassProperties_CalculateInertia; c.mMassPropertiesOverride.mMass = st.mass;
    c.mFriction = 0.5; c.mRestitution = 0.1; c.mMotionQuality = this.old ? J.EMotionQuality_LinearCast : J.EMotionQuality_Discrete; c.mAllowSleeping = true;  // GW: every moving body Discrete (old lab: LinearCast)
    this.cubeSerial = this.cubeSerial || 0;
    const body = this.make(c, RCUBE_ID0 + (this.cubeSerial++ % 32)); this.bi.AddBody(body.GetID(), J.EActivation_Activate); J.destroy(c);
    this.v2.Set(...this.mw(W(st.w).map((x) => -x))); this.bi.SetLinearAndAngularVelocity(body.GetID(), this.vec(this.mp(W(st.v))), this.v2);
    const cube = { body, size: st.size, mass: st.mass, v0: st.v0, hit: st.hit ?? null };
    this.cubes.push(cube); cube.prev = cube.cur = this.cubeState(cube);
    return cube;
  }
  cubeState(c) {
    const p = this.mp(v3(c.body.GetPosition())), q = this.mq(q4(c.body.GetRotation())), v = this.mp(v3(c.body.GetLinearVelocity())), w = this.mw(v3(c.body.GetAngularVelocity()));
    const qv = W(q);
    return { p: W(p), q: [-qv[0], -qv[1], -qv[2], q[3]], v: W(v), w: W(w).map((x) => -x), size: c.size, mass: c.mass, v0: c.v0, hit: c.hit };
  }
  removeCube(c) { this.bi.RemoveBody(c.body.GetID()); this.bi.DestroyBody(c.body.GetID()); this.cubes = this.cubes.filter((x) => x !== c); }
  takeCubes() { const out = (this.cubes || []).map((c) => this.cubeState(c)); for (const c of [...(this.cubes || [])]) this.removeCube(c); return out; }
  // drawn at blend a between the last two ticks (lab: { p, q, s })
  cubesAt(a) {
    return (this.cubes || []).map((c) => {
      let qb = c.cur.q; const d = c.prev.q.reduce((s, x, k) => s + x * qb[k], 0); if (d < 0) qb = qb.map((x) => -x);
      return { p: c.prev.p.map((x, k) => x + (c.cur.p[k] - x) * a), q: Q.norm(c.prev.q.map((x, k) => x + (qb[k] - x) * a)), s: c.size };
    });
  }

  // ---- state: 15 x { p: body origin, q, v: COM linear velocity, w } in the training frame
  state() {
    // Jolt's JS getters return shared temporaries: read each value before the next call
    return this.bodies.map((b) => ({ p: this.mp(v3(b.GetPosition())), q: this.mq(q4(b.GetRotation())), v: this.mp(v3(b.GetLinearVelocity())), w: this.mw(v3(b.GetAngularVelocity())) }));
  }
  setState(st) {
    this.unpark();
    st.forEach((s, i) => {
      const id = this.bodies[i].GetID();
      this.rv.Set(...this.mp(s.p)); this.q.Set(...this.mq(Q.norm(s.q)));
      this.bi.SetPositionAndRotation(id, this.rv, this.q, this.J.EActivation_Activate);
      this.v2.Set(...this.mw(s.w)); this.bi.SetLinearAndAngularVelocity(id, this.vec(this.mp(s.v)), this.v2);
    });
    for (const j of this.joints) j.c.ResetWarmStart();
  }
  // ---- observation (char_env compute_char_obs, global obs, root height; getup_transfer.observation)
  // The policy's world frame. Both policies read global observations, and their idle command (direction [1, 0])
  // holds the robot facing training +x: from any start they turn there (measured: pelvis +X heading settles at
  // ~-165°, within ±10°). So the policy sees the world turned about Z by -frameYaw, and anchorFacing() picks frameYaw
  // so the robot's current facing is that idle facing: idle holds where it stands. Joint-local inputs and the
  // child-local actions don't change; the world quantities (pelvis rotation, velocities, key offsets, the command
  // direction) are turned.
  // average: the pelvis heading averaged over the last ~0.5 s (act keeps it), as it swings ±10° with each stride;
  // anchoring at a stop with the instant heading turned idle 8-10° afterwards, with the average 0-2° (one case 25°,
  // where the walk was still turning the robot)
  heading(st = this.state()) { const f = Q.rot(st[0].q, [1, 0, 0]); return Math.atan2(f[1], f[0]); }
  anchorFacing(average = false, st = this.state()) {
    const h = average && this.headAvg ? Math.atan2(this.headAvg[1], this.headAvg[0]) : this.heading(st);
    this.frameYaw = h - IDLE_PELVIS_HEADING;
    if (!average) this.headAvg = [Math.cos(h), Math.sin(h)];
  }
  // cmd (loco only): { gait: -1 idle / 0 walk / 1 run, dir: [x, y] training-world horizontal }; Get Up: [-1, 1, 0]
  observe(phase = this.phase, sword = 0, st = this.state(), cmd = null) {
    const r = this.rig, o = new Float32Array(154), P = r.parents;
    const tn = (q) => [...Q.rot(q, [1, 0, 0]), ...Q.rot(q, [0, 0, 1])];
    const h = -(this.frameYaw || 0) / 2, fz = [0, 0, Math.sin(h), Math.cos(h)], F = (v) => Q.rot(fz, v);
    const root = st[0];
    o[0] = root.p[2]; o.set(tn(Q.mul(fz, root.q)), 1); o.set(F(root.v), 7); o.set(F(root.w), 10);
    let at = 13;
    // hinges: the rotation about the hinge axis only. Exact once the joint holds (off-axis 0, as in training); while
    // a limit blend closes it the off-axis part would be an input the policy never saw (it answered with |76| rad/s)
    const qObs = this.hingeObs ? this.hingeObs(st) : null;
    for (let i = 1; i < 15; i++) { o.set(tn(Q.mul(this.local[i], Q.mul(Q.conj(st[P[i]].q), qObs && qObs[i] ? qObs[i] : st[i].q))), at); at += 6; }
    for (let i = 1; i < 15; i++) {
      const a = Q.rot(Q.conj(st[i].q), sub(st[i].w, st[P[i]].w));
      if (r.ball[i]) { o.set(a, at); at += 3; } else o[at++] = a[2];
    }
    for (const k of r.keys) { o.set(F(sub(st[k].p, root.p)), at); at += 3; }
    let gait = -1, dx = 1, dy = 0;  // native ProphecyRobotProfile Observation: idle or no direction -> [1, 0]
    if (cmd) { gait = cmd.gait; const n = Math.hypot(cmd.dir[0], cmd.dir[1]); if (gait >= 0 && n > 1e-6) { const d = F([cmd.dir[0] / n, cmd.dir[1] / n, 0]); dx = d[0]; dy = d[1]; } }
    o.set([gait, dx, dy, sword ? 1 : 0, 1, 1, phase[0], phase[1]], at); at += 8;
    if (at !== 154) throw new Error('observation size ' + at);
    return o;
  }
  // ---- one policy tick: run a policy, then 8 x 240 Hz physics substeps
  // mix < 1 (a hand-off from the NN): the motor targets blend from the joints' own current velocities (observation
  // 97..131, the same child-local axes as the actions) to the policy's, so the body keeps the motion it came in with
  act(policy, sword = 0, mix = 1, cmd = null) {
    const out = this.policy(policy, sword, mix, cmd);
    const t1 = performance.now(); this.step(this.actions, this.substepsPerTick()); this.lastPhysicsMs = performance.now() - t1;
    this.tickCubes(); this.headingTick();
    return out;
  }
  // the policy alone (the lab's frame-locked loop: the policy every other frame, the tick's physics substeps spread
  // over the frames with step(actions, n, u0, u1), then tickCubes and headingTick at the next tick)
  policy(policy, sword = 0, mix = 1, cmd = null) {
    const t0 = performance.now(), key = this.policyKey(policy), obs = this.observe(this.phase, sword, this.state(), policy === 'loco' ? cmd : null), out = this.policies[key].run(obs);
    this.actions.set(out.motor); this.phase = out.phase; this.lastPolicyMs = performance.now() - t0;
    if (mix < 1) for (let i = 0; i < 34; i++) this.actions[i] = obs[97 + i] + (this.actions[i] - obs[97 + i]) * Math.max(0, mix);
    return out;
  }
  // the checkpoint for a controller at the physics rate in use: 'loco' / 'getup' at 240 Hz, 'loco60' / 'getup60' at 60
  policyKey(policy) {
    const k = !this.old && this.pick && this.pick[this.hz] && this.pick[this.hz][policy];  // the checkpoint picked for this rate (Options)
    if (k && this.policies[k] && Robot.hzOf(this.rig.policies[k]) === this.hz) return k;
    return this.hz === 60 && this.policies[policy + '60'] ? policy + '60' : policy;
  }
  // the checkpoint pickers (lab Options > Robot checkpoints): every rig.policies entry has a role (loco / getup) and the
  // physics rate it was trained at (the original handoff's: 240 Hz); a checkpoint runs only at its own rate. pick =
  // { [hz]: { loco, getup } } (rig.policies keys); lazy entries are fetched the first time they are picked
  static roleOf(k, spec) { return spec.role || (k.startsWith('loco') ? 'loco' : 'getup'); }
  static hzOf(spec) { return spec.physicsHz || 240; }
  checkpoints(role, hz) {
    return Object.entries(this.rig.policies).filter(([k, s]) => Robot.roleOf(k, s) === role && Robot.hzOf(s) === hz).map(([k]) => k);
  }
  defaultKey(role, hz) { return hz === 60 && this.rig.policies[role + '60'] ? role + '60' : role; }
  async ensurePolicy(k) {
    if (this.policies[k]) return this.policies[k];
    const spec = this.rig.policies[k]; if (!spec || !this.loadBin) throw new Error('no checkpoint ' + k);
    if (!this.loading) this.loading = {};
    if (!this.loading[k]) this.loading[k] = this.loadBin('data/robot/' + spec.file).then((b) => (this.policies[k] = new Policy(spec, b)));
    return this.loading[k];
  }
  substepsPerTick() { return Math.max(1, Math.round((this.hz || this.rig.physicsHz) / this.rig.policyHz)); }
  headingTick() {
    const h = this.heading(), k = 1 - Math.exp(-1 / (this.rig.policyHz * 0.5));  // heading average, tau 0.5 s
    if (!this.headAvg) this.headAvg = [Math.cos(h), Math.sin(h)];
    this.headAvg[0] += (Math.cos(h) - this.headAvg[0]) * k; this.headAvg[1] += (Math.sin(h) - this.headAvg[1]) * k;
  }
  // substeps of 1/hz (the robot's physics rate: 240 or 60 Hz); u0..u1: the part of the tick they cover (the bar and the
  // strikers move along their tick sweep accordingly)
  step(actions, substeps = 8, u0 = 0, u1 = 1) {
    const J = this.J, h = 1 / (this.hz || this.rig.physicsHz);
    // motor targets: the policy's child-local velocities in child constraint space (constant over the tick); dead:
    // the motors hold the relaxed posture (setDead) and nothing here may wake a body Jolt has put to sleep
    if (!this.dead) for (const j of this.joints) {
      const l = [0, 0, 0];
      for (let a = 0; a < 3; a++) if (j.spec.actions[a] >= 0) l[a] = actions[j.spec.actions[a]];
      j.c.SetTargetAngularVelocityCS(this.vec(this.csW(Q.rot(j.childInv, l))));
    }
    for (let s = 0; s < substeps; s++) {
      const u = u0 + (u1 - u0) * (s + 1) / substeps;
      if (this.barPath) this.moveBar(u, h);
      if (this.strikerPath) this.moveStrikers(u, h);
      if (this.limitBlend) this.stepLimitBlend(h);
      if (this.dead && this.bodies.every((b) => !b.IsActive())) { this.world.Step(h, 1); continue; }  // all asleep: nothing to add
      this.drag();
      this.sphericalLimits(h);
      this.world.Step(h, 1);
    }
    this.stats.steps += substeps / this.substepsPerTick();
  }
  // at each tick: the cubes' states one tick apart (hit tests), and cubes gone far away or below the floor
  tickCubes() {
    for (const c of [...(this.cubes || [])]) {
      c.prev = c.cur; c.cur = this.cubeState(c);
      if (c.cur.p[1] < -5 || Math.hypot(c.cur.p[0], c.cur.p[2]) > 150) this.removeCube(c);
    }
  }
  // the cubes as they are now, for drawing (lab: { p, q, s })
  cubesNow() { return (this.cubes || []).map((c) => { const s = this.cubeState(c); return { p: s.p, q: s.q, s: c.size }; }); }
  // per-body drag (fixture): F = -c v - w x first_w, T = -first_w x v - (R second R^T) w
  drag() {
    const rig = this.rig;
    this.bodies.forEach((b, i) => {
      if (this.dead && !b.IsActive()) return;  // a sleeping body has no velocity (and adding to it would wake it)
      const d = rig.drag[i], q = this.mq(q4(b.GetRotation())), v = this.mp(v3(b.GetLinearVelocity())), w = this.mw(v3(b.GetAngularVelocity()));
      const first = Q.rot(q, d.first), wl = Q.rot(Q.conj(q), w);
      const sw = Q.rot(q, [dot(d.second[0], wl), dot(d.second[1], wl), dot(d.second[2], wl)]);
      const F = sub(scl(v, -d.c), cross(w, first)), T = sub(scl(cross(first, v), -1), sw);
      this.v2.Set(...this.mw(T));
      // dead: straight onto the (awake) body: the body interface's activation also restarts Jolt's sleep timer
      if (this.dead) { b.AddForce(this.vec(this.mp(F))); b.AddTorque(this.v2); }
      else this.bi.AddForceAndTorque(b.GetID(), this.vec(this.mp(F)), this.v2, this.J.EActivation_Activate);
    });
  }
  // the 32 Hz total-angle sphere on ball joints (fixture RecoverySphericalLimit), one soft-limit impulse per substep
  sphericalLimits(h) {
    const omega = 2 * Math.PI * 32, zeta = 1;
    for (const j of this.joints) {
      if (!j.ball) continue;
      const b1 = this.bodies[j.spec.parent], b2 = this.bodies[j.spec.child];
      if (this.dead && !b1.IsActive() && !b2.IsActive()) continue;
      const q1 = this.mq(q4(b1.GetRotation())), q2 = this.mq(q4(b2.GetRotation()));
      const world = Q.mul(q1, j.spec.parentQ);
      const [local, angle] = Q.axisAngle(Q.mul(Q.conj(world), Q.mul(q2, j.spec.childQ)));
      const error = angle - (j.radiusNow ?? j.radius);
      if (error <= 0 && !(this.specLimits && error > -0.35 && angle > 1e-6)) continue;
      const axis = Q.rot(world, local), ax = this.vec(this.mw(axis));
      const i1 = this.mw(v3(b1.GetInverseInertia().Multiply3x3(ax))), i2 = this.mw(v3(b2.GetInverseInertia().Multiply3x3(ax)));
      const inv = dot(axis, add(i1, i2));
      if (!(inv > 0)) continue;
      const jv = dot(axis, sub(this.mw(v3(b1.GetAngularVelocity())), this.mw(v3(b2.GetAngularVelocity()))));
      let lambda;
      if (error <= 0) lambda = Math.min(0, (jv - error / h) / inv);  // speculative: never cross the limit within this step
      else {
        const m = 1 / inv, k = m * omega * omega, c = 2 * m * zeta * omega, soft = 1 / (h * (c + h * k)), bias = h * k * soft * error;
        lambda = Math.min(0, (jv - bias) / (inv + soft));  // limit: lambda in [-inf, 0]
      }
      if (lambda === 0) continue;
      if (this.dead) {  // as drag: no sleep-timer restart (a body asleep has nothing to correct: both were checked above)
        if (b1.IsActive()) b1.AddAngularImpulse(this.vec(this.mw(scl(axis, -lambda))));
        if (b2.IsActive()) b2.AddAngularImpulse(this.vec(this.mw(scl(axis, lambda))));
      } else {
        this.bi.AddAngularImpulse(b1.GetID(), this.vec(this.mw(scl(axis, -lambda))));
        this.bi.AddAngularImpulse(b2.GetID(), this.vec(this.mw(scl(axis, lambda))));
      }
      this.stats.limitImpulses++;
    }
  }
  // ---- the rotating bar (lab/robotics scene) in the robot world: a heavy Discrete dynamic body without gravity
  // (GW: no kinematic bodies where a dynamic one works), driven every substep to its pose on the tick's sweep at the
  // end of that substep (moveBar: its target angular velocity carries it); contacts within a substep barely slow it
  setBar(cfg, mass = this.barMass || 2000) {
    const J = this.J;
    if (this.host) { this.barCfg = cfg; this.barMass = mass; return; }  // hosted: the shared world's bar (js/sim.js)
    if (this.bar) { this.bi.RemoveBody(this.bar.GetID()); this.bi.DestroyBody(this.bar.GetID()); this.bar = null; }
    this.barMass = mass;
    const c = new J.BodyCreationSettings(new J.CylinderShape(cfg.halfLength, cfg.radius, Math.min(0.05, cfg.radius * 0.5)), new J.RVec3(0, 0, 0), new J.Quat(0, 0, 0, 1), J.EMotionType_Dynamic, 1);
    c.mOverrideMassProperties = J.EOverrideMassProperties_CalculateInertia; c.mMassPropertiesOverride.mMass = mass;
    c.mGravityFactor = 0; c.mLinearDamping = 0; c.mAngularDamping = 0; c.mMotionQuality = J.EMotionQuality_Discrete; c.mAllowDynamicOrKinematic = true;  // (old lab: kinematic)
    c.mFriction = 0.7; c.mRestitution = 0; c.mAllowSleeping = false;
    this.bar = this.bi.CreateBody(c); this.bi.AddBody(this.bar.GetID(), J.EActivation_Activate); J.destroy(c);
    this.barCfg = cfg;
  }
  barPose(yaw) {  // lab: axis (cos yaw, 0, -sin yaw) at (x, y, z) -> training; Jolt cylinders lie along local Y
    const c = this.barCfg, a = W([Math.cos(yaw), 0, -Math.sin(yaw)]), z = [0, 0, 1], x = cross(a, z);
    return { p: W([c.x, c.y, c.z]), q: Q.fromMat([[x[0], a[0], z[0]], [x[1], a[1], z[1]], [x[2], a[2], z[2]]]) };
  }
  placeBar(yaw) {
    if (this.host) { this.barPath = null; if (this.host.cyl) this.host.setCylinder(yaw, true); return; }
    if (!this.bar) return;
    this.barU = 0;
    const t = this.barPose(yaw); this.rv.Set(...t.p); this.q.Set(...t.q);
    this.bi.SetPositionAndRotation(this.bar.GetID(), this.rv, this.q, this.J.EActivation_Activate);
    this.v2.Set(0, 0, 0); this.bi.SetLinearAndAngularVelocity(this.bar.GetID(), this.v2, this.v2);  // placed: at rest (it would
    this.barPath = null;  // otherwise keep its last drive velocity and go on turning from here)
  }
  sweepBar(from, to) { if (this.bar || (this.host && this.host.cyl)) this.barPath = [from, to]; }
  moveBar(u, h) {  // velocities that bring the bar to its pose at u of the tick's sweep by the end of this substep
    if (this.host) { const [a, b] = this.barPath; this.host.driveBar(a + (b - a) * u, h); return; }
    const [a, b] = this.barPath, B = this.bar, X = v3(B.GetPosition()), R = q4(B.GetRotation()), tau = Math.max(h, this.barTau || 0);
    const rotv = (q) => { let d = q; if (d[3] < 0) d = d.map((x) => -x); const s = Math.hypot(d[0], d[1], d[2]), g = s < 1e-12 ? 0 : 2 * Math.atan2(s, d[3]) / s; return [d[0] * g, d[1] * g, d[2] * g]; };
    let w, lin;
    if (tau > h) {  // the sweep's own angular velocity, plus a soft pull (over tau) back onto the sweep: no catch-up kick after a contact
      const t0 = this.barPose(a + (b - a) * (this.barU ?? 0)), t1 = this.barPose(a + (b - a) * u);
      const nom = rotv(Q.mul(t1.q, [-t0.q[0], -t0.q[1], -t0.q[2], t0.q[3]])), err = rotv(Q.mul(t0.q, [-R[0], -R[1], -R[2], R[3]]));
      w = nom.map((x, k) => x / h + err[k] / tau); lin = [0, 1, 2].map((k) => (t1.p[k] - X[k]) / tau);
    } else {
      const t = this.barPose(a + (b - a) * u), e = rotv(Q.mul(t.q, [-R[0], -R[1], -R[2], R[3]]));
      w = e.map((x) => x / h); lin = [0, 1, 2].map((k) => (t.p[k] - X[k]) / h);
    }
    this.barU = u >= 1 ? 0 : u;
    this.rv2 = this.rv2 || new this.J.Vec3(0, 0, 0);
    this.rv2.Set(lin[0], lin[1], lin[2]); this.v2.Set(w[0], w[1], w[2]);
    this.bi.SetLinearAndAngularVelocity(B.GetID(), this.rv2, this.v2);
  }

  // ---- strikers (lab/robotics Attack tab): the attacker's attacking bodies as kinematic capsules in this world, so
  // a strike pushes the robot like the bar does. specs: [{ r, half }]; sweep(from, to): per striker { c, a } (lab
  // centre and unit axis) at the start and end of this tick, or null to park it away; moved every substep.
  setStrikers(specs) {
    const J = this.J, key = specs.map((k) => `${k.r.toFixed(4)}:${k.half.toFixed(4)}`).join(',');
    if (this.strikerKey === key) return;
    for (const b of this.strikers || []) { this.bi.RemoveBody(b.GetID()); this.bi.DestroyBody(b.GetID()); }
    this.strikers = specs.map((k, i) => {
      const shape = k.half > 1e-4 ? new J.CapsuleShape(k.half, k.r) : new J.SphereShape(k.r);
      const c = new J.BodyCreationSettings(shape, new J.RVec3(...this.mp([1000 + i, -50, 1000])), new J.Quat(0, 0, 0, 1), J.EMotionType_Kinematic, 1);
      c.mFriction = 0.6; c.mRestitution = 0; c.mAllowSleeping = false;
      const b = this.make(c, RSTRIKER_ID0 + i); this.bi.AddBody(b.GetID(), J.EActivation_Activate); J.destroy(c);
      return b;
    });
    this.strikerKey = key; this.strikerSpecs = specs.map((k) => ({ r: k.r, half: k.half })); this.strikerPath = null;
  }
  strikerPose(t) {  // lab capsule (centre, axis) -> training position and quaternion (Jolt capsules lie along local Y)
    const a = W(t.a), ref = Math.abs(a[2]) < 0.9 ? [0, 0, 1] : [1, 0, 0], d = a[0] * ref[0] + a[1] * ref[1] + a[2] * ref[2];
    let z = [ref[0] - a[0] * d, ref[1] - a[1] * d, ref[2] - a[2] * d]; const n = Math.hypot(...z) || 1; z = z.map((x) => x / n);
    const x = cross(a, z);
    return { p: W(t.c), q: Q.fromMat([[x[0], a[0], z[0]], [x[1], a[1], z[1]], [x[2], a[2], z[2]]]) };
  }
  parkStrikers() {
    for (const [i, b] of (this.strikers || []).entries()) {
      this.rv.Set(...this.mp([1000 + i, -50, 1000])); this.q.Set(0, 0, 0, 1);
      this.bi.SetPositionAndRotation(b.GetID(), this.rv, this.q, this.J.EActivation_DontActivate);
      this.v2.Set(0, 0, 0); this.bi.SetLinearAndAngularVelocity(b.GetID(), this.v2, this.v2);
    }
    this.strikerPath = null;
  }
  sweepStrikers(from, to) {
    if (!this.strikers) return;
    const lerp = (a, b, u) => a.map((x, i) => x + (b[i] - x) * u);
    this.strikerPath = to.map((t, i) => (t && from[i] ? [from[i], t] : null));
    this.strikerPath.forEach((p, i) => {  // start each sweep where it begins (no stale kinematic velocity)
      if (!p) return;
      const s = this.strikerPose(p[0]); this.rv.Set(...this.mp(s.p)); this.q.Set(...this.mq(s.q));
      this.bi.SetPositionAndRotation(this.strikers[i].GetID(), this.rv, this.q, this.J.EActivation_Activate);
    });
    this.strikerLerp = lerp;
  }
  moveStrikers(u, h) {
    this.strikerPath.forEach((p, i) => {
      if (!p) return;
      const a = this.strikerLerp(p[0].a, p[1].a, u), n = Math.hypot(...a) || 1;
      const t = this.strikerPose({ c: this.strikerLerp(p[0].c, p[1].c, u), a: a.map((x) => x / n) });
      this.rv.Set(...this.mp(t.p)); this.q.Set(...this.mq(t.q)); this.bi.MoveKinematic(this.strikers[i].GetID(), this.rv, this.q, h);
    });
  }

  // ---- handoff: the lab's kinematic pose (25 NN bones, lab world, row matrices) -> body states
  // body origin = its anchor bone's position; body rotation = bone rotation x (bone -> body offset at rest)
  // rigid = false: the pose as it is, joints unsatisfied (limit blend: blendLimits lets them close over time)
  fromPose(pose, prevPose = null, dt = 1 / 30, boneIndex, rigid = true) {
    const r = this.rig;
    if (!this.offsets) this.offsets = r.names.map((n) => Q.mul(Q.conj(r.frames[n].bone.quaternion), r.frames[n].body.quaternion));
    const frame = (P, i) => { const b = boneIndex[r.anchor[r.names[i]]]; return { p: W(P.P[b]), q: Q.mul(boneToTrain(P.R[b]), this.offsets[i]) }; };
    // The NN skeleton is not the robot's: its elbows / knees bend a few degrees off the robot's hinge axes and its
    // spine / clavicles put the torso and shoulders 2-3 cm off the robot's joint anchors. Left as is, Jolt snaps the
    // joints back on the first substep and the policy sees off-axis hinge rotations it never saw in training (always
    // exactly 0 there): its first command was ~30x its idle one (the entry hop). So the hand-off state is made to
    // satisfy the joints: hinges keep only their rotation about the hinge axis (clamped to the limit), and every
    // child body sits on its parent's joint anchor (down the tree, rotations otherwise as the pose has them).
    const fit = (P) => {
      const F = r.names.map((n, i) => frame(P, i));
      if (!rigid) return F;
      for (const j of r.joints) {
        const a = F[j.parent], b = F[j.child], base = Q.mul(a.q, j.parentQ);
        if (j.actions[0] < 0) {  // hinge: free about the joint's Z only
          const rel = Q.mul(Q.conj(base), Q.mul(b.q, j.childQ));
          let tw = Q.norm([0, 0, rel[2], rel[3]]); if (tw[3] < 0) tw = tw.map((x) => -x);
          const lim = j.limits[2], ang = 2 * Math.atan2(tw[2], tw[3]), c = Math.max(-lim, Math.min(lim, ang));
          b.q = Q.norm(Q.mul(Q.mul(base, [0, 0, Math.sin(c / 2), Math.cos(c / 2)]), Q.conj(j.childQ)));
        }
        b.p = sub(add(a.p, Q.rot(a.q, j.parentP)), Q.rot(b.q, j.childP));
      }
      return F;
    };
    const cur = fit(pose), old = prevPose ? fit(prevPose) : null;
    return r.names.map((n, i) => {
      const f = cur[i];
      let v = [0, 0, 0], w = [0, 0, 0];
      if (old) {
        const g = old[i], [ax, an] = Q.axisAngle(Q.mul(f.q, Q.conj(g.q)));
        w = scl(ax, an / dt);
        const com = r.bodies[i].com;  // COM velocity = origin velocity + w x (R com)
        v = add(scl(sub(f.p, g.p), 1 / dt), cross(w, Q.rot(f.q, com)));
      }
      return { p: f.p, q: f.q, v, w };
    });
  }
  // ---- joint limit blend (the game's BlendToAuthoredAngularLimits, ProphecyAngularLimitBlendLibrary.cpp): after a
  // hand-off from a pose that does not satisfy the joints (fromPose rigid = false), each limit starts where the joint
  // is and closes to the rig's with a smoothstep over the duration; locked axes stay limited (0.5° floor) and lock at
  // the end. The game starts every axis free (180°); here the hinges' off-axis directions have no motor at all, so a
  // free start would let the forearms / shins flop: they start at their current deviation (+50 %, +1°) instead. Also
  // the joint anchors (the robot's are 2-3 cm from the NN's at the torso / shoulders): linear limits open to the
  // current gap, closing to 0. Ball joints: the 32 Hz sphere radius from the current angle back to its own.
  blendLimits(duration, st = this.state()) {
    this.limitBlend = null; this.hingeObs = null;
    for (const j of this.joints) j.radiusNow = undefined;
    if (!(duration > 0)) { this.restoreLimits(); return; }
    const D = Math.PI / 180, joints = [];
    for (const j of this.joints) {
      const sp = j.spec, a = st[sp.parent], b = st[sp.child], base = Q.mul(a.q, sp.parentQ);
      const rel = Q.mul(Q.conj(base), Q.mul(b.q, sp.childQ));
      const gap = Q.rot(Q.conj(base), sub(add(b.p, Q.rot(b.q, sp.childP)), add(a.p, Q.rot(a.q, sp.parentP))));
      const e = { j, gap: gap.map((x) => (Math.abs(x) > 1e-3 ? x : 0)) };
      if (!j.ball) {  // Jolt swing-twist about X: twist X, swing Y / Z (cone)
        let tw = Q.norm([rel[0], 0, 0, rel[3]]); if (tw[3] < 0) tw = tw.map((x) => -x);
        let sw = Q.mul(rel, Q.conj(tw)); if (sw[3] < 0) sw = sw.map((x) => -x);
        const ang = [2 * Math.atan2(tw[0], tw[3]), 2 * Math.asin(Math.min(1, Math.abs(sw[1]))), 2 * Math.asin(Math.min(1, Math.abs(sw[2])))];
        e.target = [0, 0, sp.limits[2]];  // modes [2, 2, 1]: twist and swing Y locked, swing Z limited
        e.start = ang.map((x, k) => Math.max(e.target[k], Math.abs(x) * 1.5 + D));
      } else {
        const [, angle] = Q.axisAngle(rel); e.r0 = Math.max(j.radius, angle * 1.02 + D);
      }
      if (e.start || e.r0 > j.radius || e.gap.some((x) => x)) joints.push(e);
    }
    this.limitBlend = { t: 0, duration, joints };
    this.hingeObs = this.makeHingeObs();
    this.stepLimitBlend(0);
  }
  // during a limit blend: the hinges' observed rotation, their off-axis part left out (a function of this robot only,
  // so a kept frame makes it again: in medias res)
  makeHingeObs() {
    return (s) => this.joints.map((j) => {
      if (j.ball) return null;
      const sp = j.spec, base = Q.mul(s[sp.parent].q, sp.parentQ), rel = Q.mul(Q.conj(base), Q.mul(s[sp.child].q, sp.childQ));
      let tw = Q.norm([0, 0, rel[2], rel[3]]); if (tw[3] < 0) tw = tw.map((x) => -x);
      return Q.norm(Q.mul(Q.mul(base, tw), Q.conj(sp.childQ)));
    }).reduce((out, q, k) => { out[this.joints[k].spec.child] = q; return out; }, []);
  }
  stepLimitBlend(h) {
    const B = this.limitBlend, J = this.J, D = Math.PI / 180;
    B.t += h;
    const u = Math.min(1, B.t / B.duration), w = u * u * (3 - 2 * u), done = u >= 1;
    const lim = (from, to, floor) => (done ? to : Math.max(from + (to - from) * w, to > 0 ? to : floor));
    const mn = new J.Vec3(0, 0, 0), mx = new J.Vec3(0, 0, 0);
    for (const e of B.joints) {
      const j = e.j;
      if (e.start) {
        const a = e.start.map((s, k) => lim(s, e.target[k], 0.5 * D));
        mn.Set(-a[0], -a[1], -a[2]); mx.Set(a[0], a[1], a[2]); j.c.SetRotationLimits(mn, mx);
      }
      if (e.r0 !== undefined) j.radiusNow = done ? undefined : e.r0 + (j.radius - e.r0) * w;
      if (e.gap.some((x) => x)) {
        const g = this.csP(e.gap.map((x) => (done ? 0 : x * (1 - w))));
        mn.Set(...g.map((x) => (done ? 0 : Math.min(0, x) - 2.5e-4))); mx.Set(...g.map((x) => (done ? 0 : Math.max(0, x) + 2.5e-4)));
        j.c.SetTranslationLimits(mn, mx);
      }
    }
    J.destroy(mn); J.destroy(mx);
    if (done) { this.limitBlend = null; this.hingeObs = null; }
  }
  restoreLimits() {  // the rig's own limits (an interrupted blend, a new hand-off without one)
    const J = this.J, mn = new J.Vec3(0, 0, 0), mx = new J.Vec3(0, 0, 0);
    for (const j of this.joints) {
      j.radiusNow = undefined;
      mn.Set(0, 0, 0); mx.Set(0, 0, 0); j.c.SetTranslationLimits(mn, mx);
      if (!j.ball) { const L = j.spec.limits[2]; mn.Set(0, 0, -L); mx.Set(0, 0, L); j.c.SetRotationLimits(mn, mx); }
    }
    J.destroy(mn); J.destroy(mx);
  }
  // whole-body motion (training frame): centre of mass, its velocity (total momentum / total mass), and the angular
  // velocity about the centre of mass (total angular momentum L = sum m (c - C) x v + R I R^T w, solved with the
  // whole-body inertia about C). Smooth where the pelvis alone jitters.
  // ---- dead mode (lab/robotics). Targets: each joint's constraint-space orientation for DEAD_POSTURE x amount, built
  // top-down from the rest pose (hinges keep only their own axis), within the joint's limits.
  deadTargets(amount = 1) {
    const rig = this.rig, n = rig.names.length, W0 = [[0, 0, 0, 1]], W1 = [[0, 0, 0, 1]], out = [];
    const axis = { x: [1, 0, 0], y: [0, 1, 0], z: [0, 0, 1] }, aa = (a, deg) => { const h = deg * Math.PI / 360, s = Math.sin(h); return [a[0] * s, a[1] * s, a[2] * s, Math.cos(h)]; };
    const byChild = {}; rig.joints.forEach((j, ji) => { byChild[j.child] = ji; });
    for (let i = 1; i < n; i++) {
      const p = rig.parents[i];
      let D = [0, 0, 0, 1];
      for (const [a, deg] of DEAD_POSTURE[rig.names[i]] || []) D = Q.mul(aa(axis[a], deg * amount), D);
      W0[i] = Q.mul(W0[p], rig.local[i]);
      W1[i] = Q.norm(Q.mul(Q.mul(W1[p], Q.conj(W0[p])), Q.mul(D, W0[i])));
      const ji = byChild[i], j = rig.joints[ji], J = this.joints[ji];
      let q = Q.norm(Q.mul(Q.conj(Q.mul(W1[p], j.parentQ)), Q.mul(W1[i], j.childQ)));
      if (q[3] < 0) q = q.map((x) => -x);
      if (!J.ball) {  // hinge (elbow, knee): its free axis only, within its limit
        const k = j.modes.indexOf(1), lim = j.limits[k] * 0.95, ang = Math.max(-lim, Math.min(lim, 2 * Math.atan2(q[k], q[3])));
        q = [0, 0, 0, Math.cos(ang / 2)]; q[k] = Math.sin(ang / 2);
      } else {  // ball: inside the total-angle sphere
        const [ax, ang] = Q.axisAngle(q), lim = J.radius * 0.95;
        if (ang > lim) { const h = lim / 2; q = [ax[0] * Math.sin(h), ax[1] * Math.sin(h), ax[2] * Math.sin(h), Math.cos(h)]; }
      }
      out[ji] = q;
    }
    return out;
  }
  // dead: { tension (Hz, 0 = none), damping (ratio; with no tension, x the trained damping gain), strength (fraction of
  // the trained torque caps), posture (0 = rest pose .. 1 = DEAD_POSTURE) }: the joint motors pull toward the relaxed
  // posture as weak, damped springs (Jolt's motors, solved in its constraint solver: no per-step script), and the bodies
  // may sleep once still. null: back to the trained motors (no stiffness, the trained damping and torque caps), no
  // sleeping, all awake.
  // Numpad 0: gravity on / off in this world (all bodies woken so sleeping ones feel the change)
  // determinism (lab reset): the same robot world built anew (no contact cache, no warm start, no sleep timers, no
  // heading average carried over), this one freed; the bar comes back, the caller sets rate, gravity, old lab again
  // host: the shared world to live in (js/sim.js; its own fresh world first), or null for a world of its own
  // a body: hosted, under a chosen index (in medias res); its own world: Jolt's next
  make(c, index) { return (this.host && createBodyWithID(this.J, this.bi, c, index)) || this.bi.CreateBody(c); }
  // ---- in medias res (hosted; js/sim.js saveState / restoreState): the structure, its constraints, what Jolt does not keep
  saveStruct() {
    return { parked: !!this.parked, strikers: this.strikerSpecs || null,
      cubes: (this.cubes || []).map((c) => ({ index: bodyIndex(c.body), size: c.size, mass: c.mass, v0: c.v0, hit: c.hit ?? null })) };
  }
  restoreStruct(d) {
    if (d.parked && !this.parked) this.park(); else if (!d.parked && this.parked) this.unpark();
    if (JSON.stringify(this.strikerSpecs || null) !== JSON.stringify(d.strikers)) {
      for (const b of this.strikers || []) { this.bi.RemoveBody(b.GetID()); this.bi.DestroyBody(b.GetID()); }
      this.strikers = null; this.strikerKey = null; this.strikerSpecs = null; this.strikerPath = null;
      if (d.strikers) this.setStrikers(d.strikers);
    }
    for (const c of [...(this.cubes || [])]) this.removeCube(c);
    this.cubes = d.cubes.map((k) => {  // the world puts them where they were (joltRestore)
      const J = this.J, h = k.size / 2, c = new J.BodyCreationSettings(new J.BoxShape(new J.Vec3(h, h, h), 0.01), new J.RVec3(0, -60, 0), new J.Quat(0, 0, 0, 1), J.EMotionType_Dynamic, 1);
      c.mOverrideMassProperties = J.EOverrideMassProperties_CalculateInertia; c.mMassPropertiesOverride.mMass = k.mass;
      c.mFriction = 0.5; c.mRestitution = 0.1; c.mMotionQuality = this.old ? J.EMotionQuality_LinearCast : J.EMotionQuality_Discrete; c.mAllowSleeping = true;
      const body = createBodyWithID(J, this.bi, c, k.index); J.destroy(c); if (!body) return null;
      this.bi.AddBody(body.GetID(), J.EActivation_Activate);
      return { body, size: k.size, mass: k.mass, v0: k.v0, hit: k.hit };
    }).filter(Boolean);
  }
  constraintsByKey() { return this.joints.map((j, ji) => ['r.' + ji, j.c]); }
  // the joint limits (a limit blend at its time) and the motors' springs (dead or trained): Jolt keeps neither
  // after a kept frame: the limits as at its time (the rig's, then a blend's) and the springs. Canonical, not neutral:
  // Prophecy's Jolt resets a six-axis joint's solver blocks when an axis turns locked / limited, so setting the limits
  // again (same values) can change the next step; restored this way, every loop pass and reload repeats exactly. The
  // live run never goes through it (saving reads only): during a robot hand-off's limit blend the first pass and the
  // loops from one of its frames can part (Jolt's joint history is not in its saved state)
  reapply() {
    if (this.limitBlend) this.hingeObs = this.makeHingeObs();  // (a function: not kept; null / undefined are)
    this.restoreLimits(); if (this.limitBlend) this.stepLimitBlend(0);
    this.reapplySprings();
  }
  reapplySprings() {
    const J = this.J, A = [J.SixDOFConstraintSettings_EAxis_RotationX, J.SixDOFConstraintSettings_EAxis_RotationY, J.SixDOFConstraintSettings_EAxis_RotationZ], d = this.dead;
    this.joints.forEach((jt, ji) => {
      for (let k = 0; k < 3; k++) {
        const ms = jt.c.GetMotorSettings(A[k]), spring = new J.SpringSettings(), cap = this.rig.torqueCaps[ji][k] * (d ? d.strength : 1);
        if (d && d.tension > 0) { spring.mMode = J.ESpringMode_FrequencyAndDamping; spring.mFrequency = d.tension; spring.mDamping = d.damping; }
        else { spring.mMode = J.ESpringMode_StiffnessAndDamping; spring.mStiffness = 0; spring.mDamping = jt.spec.gains[1] * (d ? d.damping : 1); }
        ms.mSpringSettings = spring; ms.mMinTorqueLimit = -cap; ms.mMaxTorqueLimit = cap; J.destroy(spring);
      }
    });
  }
  fresh(host = this.host) {
    const r = new Robot(host ? host.J : this.J, this.rig, this.policies, host);  // hosted: the world's own Jolt instance
    r.loadBin = this.loadBin; r.loading = this.loading; r.pick = this.pick;
    if (this.barCfg) r.setBar(this.barCfg, this.barMass); r.barTau = this.barTau;
    if (!this.host) this.J.destroy(this.world);  // hosted: the world is the characters' (freed by Sim.fresh)
    this.world = null;
    return r;
  }
  setGravity(on) {
    if (!this.host) this.system.SetGravity(this.vec([0, 0, on ? -9.81 : 0]));  // hosted: the shared world's (Sim.setGravity)
    for (const b of this.bodies) this.bi.ActivateBody(b.GetID());
  }
  setDead(d) {
    const J = this.J, A = [J.SixDOFConstraintSettings_EAxis_RotationX, J.SixDOFConstraintSettings_EAxis_RotationY, J.SixDOFConstraintSettings_EAxis_RotationZ];
    const targets = d ? this.deadTargets(d.posture) : null;
    this.joints.forEach((jt, ji) => {
      for (let k = 0; k < 3; k++) {
        const ms = jt.c.GetMotorSettings(A[k]), spring = new J.SpringSettings(), cap = this.rig.torqueCaps[ji][k] * (d ? d.strength : 1);
        if (d && d.tension > 0) { spring.mMode = J.ESpringMode_FrequencyAndDamping; spring.mFrequency = d.tension; spring.mDamping = d.damping; }
        else { spring.mMode = J.ESpringMode_StiffnessAndDamping; spring.mStiffness = 0; spring.mDamping = jt.spec.gains[1] * (d ? d.damping : 1); }
        ms.mSpringSettings = spring; ms.mMinTorqueLimit = -cap; ms.mMaxTorqueLimit = cap; J.destroy(spring);
      }
      jt.c.SetTargetAngularVelocityCS(this.vec([0, 0, 0]));
      const q = targets ? targets[ji] : [0, 0, 0, 1];
      const qc = this.csQ(q); this.q.Set(qc[0], qc[1], qc[2], qc[3]); jt.c.SetTargetOrientationCS(this.q);
    });
    for (const b of this.bodies) { b.SetAllowSleeping(!!d); this.bi.ActivateBody(b.GetID()); }  // new settings: awake to settle again
    this.dead = d ? { ...d } : null;
  }
  // dead mode's tick: physics only, the motors hold the relaxed posture on their own (no policy, no motor targets)
  coast() {
    const t1 = performance.now(); this.step(this.actions, this.substepsPerTick());
    this.lastPhysicsMs = performance.now() - t1; this.lastPolicyMs = 0; this.tickCubes();
  }
  // bodies Jolt has put to sleep (dead mode)
  sleeping() { return this.bodies.filter((b) => !b.IsActive()).length; }
  momentum(st = this.state()) {
    const r = this.rig;
    let M = 0, C = [0, 0, 0], P = [0, 0, 0];
    const cs = st.map((b, i) => Q.rot(b.q, r.bodies[i].com).map((x, k) => x + b.p[k]));
    st.forEach((b, i) => { const m = r.bodies[i].mass; M += m; C = add(C, scl(cs[i], m)); P = add(P, scl(b.v, m)); });
    C = scl(C, 1 / M); const V = scl(P, 1 / M);
    const L = [0, 0, 0], I = [[0, 0, 0], [0, 0, 0], [0, 0, 0]];
    st.forEach((b, i) => {
      const B = r.bodies[i], m = B.mass, d = sub(cs[i], C), R = Q.toMat(Q.mul(b.q, B.inertiaQ));  // columns: principal axes
      const Iw = [0, 1, 2].map((x) => [0, 1, 2].map((y) => R[0][x] * B.inertia[0] * R[0][y] + R[1][x] * B.inertia[1] * R[1][y] + R[2][x] * B.inertia[2] * R[2][y]));
      const dd = dot(d, d);
      for (let x = 0; x < 3; x++) for (let y = 0; y < 3; y++) I[x][y] += Iw[x][y] + m * ((x === y ? dd : 0) - d[x] * d[y]);
      const own = [0, 1, 2].map((x) => Iw[x][0] * b.w[0] + Iw[x][1] * b.w[1] + Iw[x][2] * b.w[2]);
      const orb = scl(cross(d, sub(b.v, V)), m);
      for (let k = 0; k < 3; k++) L[k] += own[k] + orb[k];
    });
    return { mass: M, com: C, v: V, w: solve3(I, L), L, I };
  }
  // pelvis-body heading in the lab (yaw about lab Y, 0 = facing +Z like the NN start) from the pelvis anchor bone
  pelvis() { const s = this.state()[0]; return { p: W(s.p), q: s.q, h: s.p[2] }; }
}
registerClasses(Robot);
