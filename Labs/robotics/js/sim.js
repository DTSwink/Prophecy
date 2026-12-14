// Sim mode: the game's physical character in Jolt (the same jolt-physics WASM build as the Bodyflip lab), driven by
// the game's velocity servo toward the kinematic pose MiniLab shows (the NN + slope IK / wall run target).
//   rig:    PA_UEFN_Mannequin as captured by AgentSim (data/physics.json, tools/export_physics.py): 23 bodies with their
//           masses and shapes, 22 SixDOF joints at the authored frames and twist/swing limits (ProphecyJolt
//           BuildHardJointSettings: Twist -> RotationX, Swing2 -> RotationY, Swing1 -> RotationZ, cone swing,
//           locked translation), the asset's disabled collision pairs plus every jointed pair.
//   servo:  ProphecyJoltVelocityServo CalculateRewrite at strength 1, before every Jolt step: target interpolated
//           along the frame (the authored trajectory), origin velocity (target - actual) / h, gravity cancelled,
//           angular velocity axis * angle / h, COM velocity = origin velocity + w x COM offset.
//   mode:   the game's Magnetization Mode (Set Magnetization Mode): 1 = absolute world targets (default), 0 = each
//           body's target relative to its authored parent, carried by the parent's commanded endpoint for this
//           step (PredictCommandFrame), parents first; values between blend the two targets. The pelvis is world.
//   step:   the game's 60 Hz physics step (StepTiming): a frame is split into ceil(dt * 60) equal steps. The lab is
//           frame-locked (GENERAL_WORKFLOW.md), so a frame is 1/60 s of game time: always one step (one shorter step
//           at slow-motion speeds).
//   lab/robotics, per body (the hit event, js/hitevent.js): Body Magnetization strength (linear / angular: the
//           servo writes velocity += strength (target - velocity), 0 leaves the body free), a Magnetization Mode per
//           body over the global one, and the blends of both back to snapshot 1 (all 1, the global mode) after a
//           hold; the attacker's strikes as kinematic capsules (setStrikers / sweepStrikers, as js/robot.js).
// Every moving body is Discrete (Unreal's character admission requires discrete bodies; no LinearCast / CCD).
// The scene's floor, incline (ramp and top) and wall are static bodies (lab/robotics: the floor only), and the rotating
// cylinder a heavy dynamic body driven to the bar's angular velocity on its fixed axis (setCylinder), so it pushes the simulated character. The character is frictionless and without
// restitution, like the game's PhysicalMesh (material bouncelessAndFrictionless, Min combine).
import * as M from './math.js';
import { loadJolt } from './jolt.js';
import { SHAPES } from './scene.js';
import { Cylinder } from './cylinder.js';
import { joltSave, joltRestore, createBodyWithID, bodyIndex } from './medias.js';

const G = 9.81, HZ = 60, BAR_MASS = 2000;  // lab/robotics: the bar's mass (kg)
// lab/robotics: the PoseAgent Blueprint's setup (tick debugging, the Nov 11 graph dump): Set Jolt Joint Locomotion Damping
// 100 on the inbound joints of spine_01..05, neck_01, neck_02 and head (walk / run, sheathed / drawn alike; the arm
// damping nodes are not connected). ProphecyJolt SetJointDamping: the three rotation motors in PositionAndVelocity with
// a MassNormalizedStiffnessAndDamping spring of stiffness 0, damping d (1/s), target angular velocity 0: the child's
// angular velocity relative to its parent keeps about 1 / (1 + d h) per step. (The game zeroes it during the agent's
// own attacks: the lab's simulated character never attacks.)
// lab/robotics: the Blueprint's setup (tick debugging, Nov 11): Set Jolt Body Pair Self Collision Enabled false for these
// pairs (self-collision stays on otherwise; the pairs stay off: ProphecyJoltWorldSubsystem keeps them apart from the
// rig switch), and the calves on their own object layer in locomotion (CALF_LAYER, setCalvesLoco)
const SELF_PAIRS_OFF = [['foot_r', 'foot_l'], ['calf_r', 'calf_l'], ['foot_r', 'calf_l'], ['foot_l', 'calf_r'], ['foot_r', 'pelvis'], ['foot_l', 'pelvis'],
  ['foot_r', 'thigh_l'], ['foot_l', 'thigh_r'], ['hand_l', 'thigh_l'], ['hand_l', 'pelvis'], ['lowerarm_l', 'thigh_l'], ['lowerarm_l', 'pelvis']];
const CALF_LAYER = 2;
const BLADE_OFF_LAYER = 3;  // a held sword whose collision responses are all Ignore (setBladeGate): meets nothing
import { reaction } from './reaction.js';  // Options > Reaction: the player's body settings (the attacker keeps the setup's)
import { profile, profileArrays, profileTolerances, rx } from './profile.js';  // the Profile (top bar): supersedes Reaction when on
// lab/robotics: the swords welded to the hands: AProphecyAgent SwordMassKg, 1.0 kg on the three testNN agents (read in the
// editor, Nov 11; A_Sword held by a Fixed Jolt joint to hand_r, ProphecySwordComponent FinishJoltGrip, inertia scale 1)
const FOE_SWORD_KG = 1.0;
export const JOINT_DAMPING = [['spine_01', 100], ['spine_02', 100], ['spine_03', 100], ['spine_04', 100], ['spine_05', 100], ['neck_01', 100], ['neck_02', 100], ['head', 100]];
// the same setup's Physical Feedback Tolerances (snapshot 1), in order: below pelvis 20 cm / 30 deg, below each thigh
// 7 cm / 20 deg, below spine_01 10 cm / 30 deg, below each upper arm 5 cm / 35 deg (js/runtime.js physicalFeedback)
export const FEEDBACK_TOLERANCES = [['pelvis', 20, 30], ['thigh_l', 7, 20], ['thigh_r', 7, 20], ['spine_01', 10, 30], ['upperarm_l', 5, 35], ['upperarm_r', 5, 35]];
// lab/robotics: the same setup's Set Arms Anti Jiggle (LeftArm false, RightArm true), on both characters (ProphecyJolt
// ProphecyJoltArmMotors.inl, Docs/ArmsAntiJiggle.md): each selected arm body (upperarm, lowerarm, hand) is driven by a
// world-fixed SixDOF velocity motor (3000 N / 500 Nm per axis) whose target is the servo's velocity rewrite less the
// gravity compensation, which goes on the body directly; the servo no longer writes those bodies' velocity. Hits remove
// them for 1 s (Disable Arms Anti Jiggle For Duration: 60 ticks), and a sword attack from Armed to its end.
export const ARMS_ANTI_JIGGLE = { left: false, right: true };
export const AUTHORED_LIMIT_BONES = ['neck_01', 'neck_02', 'head'];  // the only joints with the asset's angular limits (testNN)
// the wrists' and ankles' length leeway (ProphecyJoltFootExtension.h, ProphecyJoltWorldSubsystem SetWristRange / SetFootRange):
// a second SixDOF on the joint's anchors, its translation along the parent's rest offset to the child (forearm, calf) limited
// to [min, max] (m), the other two locked, rotation free; the authored joint keeps the rotation. Locked (0, 0) until
// setLimbRange: the ankles take the calf clamp leeway (2 cm) in locomotion, the wrists +-5 cm during attacks (js/limbrange.js)
export const RANGE_BONES = ['hand_l', 'hand_r', 'foot_l', 'foot_r'];
export const ARM_BONES = { left: ['upperarm_l', 'lowerarm_l', 'hand_l'], right: ['upperarm_r', 'lowerarm_r', 'hand_r'] };
const ARM_FORCE = 3000, ARM_TORQUE = 500, MAX_W = 3600 * Math.PI / 180;
// lab/robotics, Nov 11: one world at 240 Hz for everything (the user's decision: robots and fighters share a single
// world, the robot's trained rate); 60 Hz = one step per frame as testNN today, for comparing with Unreal (Sim.setHz)
export const SIM_RATES = [240, 60];
// lab/robotics, Nov 12: the servo (velocity rewrite toward the pose) runs at 60 Hz whatever the physics rate: once per
// 60 Hz frame, aiming at the frame's end, then the physics steps (4 at 240 Hz) resolve joints and contacts. A per-step
// rewrite at strength s < 1 is a spring whose stiffness grows with the step rate squared: at 240 Hz the weakened head /
// torso of a hit oscillated 4x faster ("like chewing gum"). At 60 Hz physics this is exactly the previous servo. Gravity
// compensation over a block of k steps of h: G (k h + h) / 2 (the mean fall over the block, exact). Tried: re-aiming
// full-strength bodies every step (stiffer against the bar: walk-into-bar p99 9 cm vs 43) made the attacker's hand push
// through the head harder than at 60 Hz (head 17.6 cm off vs Unreal 10.2 right after a hit): not kept.
export const SERVO_HZ = 60;
export const SIM_HZ = HZ, SIM_FLOOR_FRICTION = 0.7, SIM_FLOOR_TOP = -0.005;  // testNN's Floor_0: its collision box's top at z -0.5 cm  // lab/robotics: the robot can run with this world's physics (Robot.usePhysics)
const CUBE_ID0 = 9000;  // the thrown cubes' body indices (CUBE_ID0 .. + 31; Jolt allows 10240 bodies)
// lab/robotics, in medias res: every body made while the lab runs has a chosen index too (a kept frame recreates it
// under the same ID): the attacker's bodies, the two swords, the strikers (js/robot.js: its strikers and cubes)
export const FOE_ID0 = 9100, BLADE_ID = { p: 9130, f: 9131 }, STRIKER_ID0 = 9140;
import { makeCapture, registerClasses } from './capture.js';
const qmul = M.quatMul, qrot = M.quatRotate;
const qinv = (q) => [-q[0], -q[1], -q[2], q[3]];
const qexp = (v) => { const a = M.len(v); if (a < 1e-12) return [0, 0, 0, 1]; const s = Math.sin(a / 2) / a; return [v[0] * s, v[1] * s, v[2] * s, Math.cos(a / 2)]; };
const qlog = (q) => { if (q[3] < 0) q = q.map((x) => -x); const s = Math.hypot(q[0], q[1], q[2]); if (s < 1e-12) return [0, 0, 0]; const a = 2 * Math.atan2(s, q[3]); return [q[0] * a / s, q[1] * a / s, q[2] * a / s]; };

export async function createSim(physics, rig) {
  const J = await loadJolt();  // the game's Jolt (js/jolt.js)
  return new Sim(J, physics, rig);
}

class Sim {
  constructor(J, phys, rig) {
    this.J = J; this.phys = phys; this.rig = rig; this.mode = 1; this.hz = globalThis.__simHz ?? SIM_RATES[0];  // (__simHz: tests)
    const settings = new J.JoltSettings(); settings.mMaxWorkerThreads = 0;
    // object layers: 0 static, 1 moving, 2 (lab/robotics) the calves in locomotion: Set Jolt Limb Collision Response
    // calf_l / calf_r PhysicsBody Ignore, so they meet the static scene only
    // 3: a held sword ignoring every channel during parts of its owner's attacks (setBladeGate): no pair
    const filter = new J.ObjectLayerPairFilterTable(4); filter.EnableCollision(0, 1); filter.EnableCollision(1, 1); filter.EnableCollision(0, 2);
    const bp = new J.BroadPhaseLayerInterfaceTable(4, 2);
    for (const l of [0, 1, 2, 3]) { const b = new J.BroadPhaseLayer(Math.min(l, 1)); bp.MapObjectToBroadPhaseLayer(l, b); J.destroy(b); }
    settings.mObjectLayerPairFilter = filter; settings.mBroadPhaseLayerInterface = bp;
    settings.mObjectVsBroadPhaseLayerFilter = new J.ObjectVsBroadPhaseLayerFilterTable(bp, 2, filter, 4);
    this.world = new J.JoltInterface(settings); J.destroy(settings);
    this.system = this.world.GetPhysicsSystem(); this.bi = this.system.GetBodyInterface();
    this.tv = new J.Vec3(0, 0, 0); this.tw = new J.Vec3(0, 0, 0); this.tp = new J.RVec3(0, 0, 0); this.tq = new J.Quat(0, 0, 0, 1);
    this.system.SetGravity(this.v3([0, -G, 0]));
    // lab/robotics: the setup's SetJoltPenetrationSlop 0 (tick debugging; a shared-world setting, Docs/JoltPenetrationSlop.md)
    const ps = this.system.GetPhysicsSettings(); ps.mPenetrationSlop = globalThis.__defaultSlop ? 0.02 : 0; if (globalThis.__noPairCache) ps.mUseBodyPairContactCache = false; this.system.SetPhysicsSettings(ps);  // (__noPairCache: tests)  // (__defaultSlop: tests)
    this.statics();
    this.kinematics();
    this.build();
    this.magReset();  // the physical profile (snapshot 1): magnetization 1, the setup's feedback tolerances
  }
  v3(a) { this.tv.Set(a[0], a[1], a[2]); return this.tv; }
  setHz(hz) { this.hz = hz; }  // physics steps per second of game time (the frame's dt is split evenly)
  // ---- the scene
  // lab/robotics, determinism (R): the same world built anew (no contact cache, no warm start, no sleep timers
  // carried over), this one freed; the caller sets mode, gravity and the old-lab switch again
  fresh() {
    const s = new Sim(this.J, this.phys, this.rig); s.mode = this.mode; s.hz = this.hz;
    this.J.destroy(this.world); this.world = null;
    return s;
  }
  setGravity(on) {  // Numpad 0
    this.system.SetGravity(this.v3([0, on ? -G : 0, 0]));
    for (const b of this.bodies || []) this.bi.ActivateBody(b.GetID());
  }
  statics() {
    const J = this.J, add = (center, half, q = [0, 0, 0, 1]) => {
      const shape = new J.BoxShape(new J.Vec3(...half), globalThis.__staticRadius ?? 0.02), p = new J.RVec3(...center), r = new J.Quat(...q);  // (__staticRadius: tests)
      const c = new J.BodyCreationSettings(shape, p, r, J.EMotionType_Static, 0); c.mFriction = SIM_FLOOR_FRICTION;
      const b = this.bi.CreateBody(c); this.bi.AddBody(b.GetID(), J.EActivation_DontActivate); J.destroy(c); J.destroy(p); J.destroy(r);
    };
    const fh = globalThis.__floorHalf || [200, 0.5, 200];  // (__floorHalf: tests)
    add([0, (globalThis.__floorY ?? SIM_FLOOR_TOP) - fh[1], 0], fh);  // floor (__floorY: tests, its top in m)
    const w = SHAPES.wall;
    if (w) add([(w.x0 + w.x1) / 2, w.height / 2, w.z + w.thickness / 2], [(w.x1 - w.x0) / 2, w.height / 2, w.thickness / 2]);
    if (!SHAPES.incline) return;
    const s = SHAPES.incline, a = s.angleDeg * Math.PI / 180, len = (s.z1 - s.z0) / Math.cos(a), h = (s.z1 - s.z0) * Math.tan(a);
    // ramp: a slab whose top face is the slope (it reaches below the floor and under the top block)
    const dir = [0, Math.sin(a), Math.cos(a)], n = [0, Math.cos(a), -Math.sin(a)], ext = 0.6;  // reaches 0.6 m below the floor at its low end
    const mid = M.sub([(s.x0 + s.x1) / 2, h / 2, (s.z0 + s.z1) / 2], M.scale(dir, ext / 2));
    add(M.sub(mid, M.scale(n, 0.5)), [(s.x1 - s.x0) / 2, 0.5, (len + ext) / 2], [-Math.sin(a / 2), 0, 0, Math.cos(a / 2)]);
    add([(s.x0 + s.x1) / 2, h / 2, s.z1 + s.topDepth / 2], [(s.x1 - s.x0) / 2, h / 2, s.topDepth / 2]);
  }
  // lab/robotics: the rotating cylinder, a heavy Discrete dynamic body (GW: no kinematic bodies where a dynamic one
  // works) without gravity, driven every step to the bar's pose at the end of that step (driveBar): its target angular
  // velocity carries it along the drawn sweep; contacts within a step barely slow it (BAR_MASS)
  kinematics() {
    const J = this.J, c = SHAPES.cylinder;
    this.cyl = null;
    if (!c) return;
    const shape = new J.CylinderShape(c.halfLength, c.radius, Math.min(0.05, c.radius * 0.5));
    this.cylPose = new Cylinder(c);
    const t = this.cylPose.pose(c.yawDeg * Math.PI / 180), p = new J.RVec3(...t.p), r = new J.Quat(...t.q);
    const cs = new J.BodyCreationSettings(shape, p, r, J.EMotionType_Dynamic, 1);
    cs.mOverrideMassProperties = J.EOverrideMassProperties_CalculateInertia; cs.mMassPropertiesOverride.mMass = BAR_MASS;
    cs.mGravityFactor = 0; cs.mLinearDamping = 0; cs.mAngularDamping = 0; cs.mMotionQuality = J.EMotionQuality_Discrete; cs.mAllowDynamicOrKinematic = true;  // (old lab: kinematic)
    cs.mFriction = 0; cs.mRestitution = 0; cs.mAllowSleeping = false;
    const b = this.bi.CreateBody(cs); this.bi.AddBody(b.GetID(), J.EActivation_Activate); J.destroy(cs); J.destroy(p); J.destroy(r);
    this.cyl = b; this.cylFrom = this.cylTo = c.yawDeg * Math.PI / 180;
  }
  // the cylinder's yaw drawn at the end of the coming frame (step moves it there from the last one); reset: place it
  setCylinder(yaw, reset = false) {
    if (!this.cyl) return;
    if (this.barOff) { this.cylFrom = this.cylTo = yaw; return; }
    this.cylFrom = reset ? yaw : this.cylTo; this.cylTo = yaw;
    if (reset) {
      const t = this.cylPose.pose(yaw); this.tp.Set(...t.p); this.tq.Set(...t.q);
      this.bi.SetPositionAndRotation(this.cyl.GetID(), this.tp, this.tq, this.J.EActivation_Activate);
      this.tw.Set(0, 0, 0); this.bi.SetLinearAndAngularVelocity(this.cyl.GetID(), this.v3([0, 0, 0]), this.tw);
    }
  }
  // OLD LAB (temporary, lab/robotics): as before frame-locked time: every moving body LinearCast (the bar stays dynamic)
  setOld(on) {
    if (!!this.old === on) return; this.old = on; const J = this.J, q = on ? J.EMotionQuality_LinearCast : J.EMotionQuality_Discrete;
    for (const b of this.bodies) this.bi.SetMotionQuality(b.GetID(), q);
    for (const c of this.cubes || []) this.bi.SetMotionQuality(c.body.GetID(), q);
  }
  // the bar's velocities so that it reaches yaw (its pose on the sweep) at the end of the coming step of h
  // lab/robotics: the bar out of the world (the Attack tab hides it: its body must not sweep the player unseen)
  setBarActive(on) {
    if (!this.cyl || this.barOff === !on) return; this.barOff = !on;
    if (!on) {
      this.tp.Set(1000, -100, 1000); this.tq.Set(0, 0, 0, 1);
      this.bi.SetPositionAndRotation(this.cyl.GetID(), this.tp, this.tq, this.J.EActivation_DontActivate);
      this.tw.Set(0, 0, 0); this.bi.SetLinearAndAngularVelocity(this.cyl.GetID(), this.v3([0, 0, 0]), this.tw); this.bi.DeactivateBody(this.cyl.GetID());
    } else this.setCylinder(this.cylTo, true);
  }
  driveBar(yaw, h) {
    if (this.barOff) return;
    const t = this.cylPose.pose(yaw), b = this.cyl, o = b.GetPosition(), r = b.GetRotation();
    const X = [o.GetX(), o.GetY(), o.GetZ()], Q = [r.GetX(), r.GetY(), r.GetZ(), r.GetW()];
    let d = qmul(t.q, qinv(Q)); if (d[3] < 0) d = d.map((x) => -x);
    const w = M.scale(qlog(d), 1 / h), v = M.scale(M.sub(t.p, X), 1 / h);
    this.tw.Set(w[0], w[1], w[2]); this.bi.SetLinearAndAngularVelocity(b.GetID(), this.v3(v), this.tw);
  }
  // ---- the character (bodies created at the bind-free pose given to reset; built once at the origin)
  // the physical character: bodies, joints, servo order, into o (this: the player; lab/robotics: the attacker, js/sim.js
  // Foe, group 1, so the two collide with each other and not with themselves)
  build(o = this, gid = 0, extra = 1) {
    const J = this.J, ph = this.phys, n = ph.bodies.length;
    const group = new J.GroupFilterTable(n + extra); o.group = group;  // extra: subgroups for attached bodies (the Foe's blade)
    o.basePairsOff = [...ph.disabledPairs, ...ph.joints.map((j) => [j.child, j.parent])];
    for (const [a, b] of SELF_PAIRS_OFF) { const i = this.bodyOf(a), k = this.bodyOf(b); if (i >= 0 && k >= 0) o.basePairsOff.push([i, k]); }
    for (const [a, b] of o.basePairsOff) group.DisableCollision(a, b);
    o.bodies = []; o.com = [];
    const toY = [Math.SQRT1_2, 0, 0, Math.SQRT1_2];  // Jolt capsules are along Y, Unreal's along Z: +90° about X
    ph.bodies.forEach((b, i) => {
      const s = b.shapes[0];
      const inner = s.kind === 'capsule' ? new J.CapsuleShapeSettings(s.halfLength, s.radius)
        : s.kind === 'box' ? new J.BoxShapeSettings(new J.Vec3(...s.half), Math.min(0.01, ...s.half) * 0.5) : new J.SphereShapeSettings(s.radius);
      const q = s.kind === 'capsule' ? qmul(s.q, toY) : s.q;
      const off = new J.Vec3(...s.p), rq = new J.Quat(...q), rts = new J.RotatedTranslatedShapeSettings(off, rq, inner);
      const shape = rts.Create().Get();
      const p = new J.RVec3(0, 1, 0), r = new J.Quat(0, 0, 0, 1);
      const calf = /^calf_/.test(this.rig.names[b.bone]);  // the calves in locomotion: the static scene only (CALF_LAYER)
      const c = new J.BodyCreationSettings(shape, p, r, J.EMotionType_Dynamic, calf ? CALF_LAYER : 1);
      c.mOverrideMassProperties = J.EOverrideMassProperties_CalculateInertia; c.mMassPropertiesOverride.mMass = b.mass;
      c.mAllowSleeping = false; c.mFriction = 0; c.mRestitution = 0;  // the game's PhysicalMesh material: bouncelessAndFrictionless (Min combine)
      // PA_UEFN_Mannequin's body instances (read in the editor, Nov 11): linear damping 0.01 (the pelvis 0), angular 0
      // (Jolt's own defaults, 0.05 / 0.05, were used before)
      c.mLinearDamping = this.rig.names[b.bone] === 'pelvis' ? 0 : 0.01; c.mAngularDamping = 0;
      c.mMaxAngularVelocity = 3600 * Math.PI / 180;  // Unreal's default body cap
      if (globalThis.__limbInertia && /^(hand|lowerarm)_/.test(this.rig.names[b.bone])) c.mInertiaMultiplier = globalThis.__limbInertia;  // (experiments: tests/hand_vs_sword.cjs)
      c.mMotionQuality = J.EMotionQuality_Discrete;
      c.mCollisionGroup.SetGroupFilter(group); c.mCollisionGroup.SetGroupID(gid); c.mCollisionGroup.SetSubGroupID(i);
      const body = o === this ? this.bi.CreateBody(c) : createBodyWithID(J, this.bi, c, FOE_ID0 + i); this.bi.AddBody(body.GetID(), J.EActivation_Activate);
      o.bodies.push(body);
      const cm = body.GetCenterOfMassPosition(), op = body.GetPosition();
      o.com.push([cm.GetX() - op.GetX(), cm.GetY() - op.GetY(), cm.GetZ() - op.GetZ()]);  // body local (identity rotation here)
      for (const x of [c, p, r, off, rq]) J.destroy(x);
    });
    const A = J.SixDOFConstraintSettings_EAxis_RotationX, axes = [A, J.SixDOFConstraintSettings_EAxis_RotationY, J.SixDOFConstraintSettings_EAxis_RotationZ];
    const T = [J.SixDOFConstraintSettings_EAxis_TranslationX, J.SixDOFConstraintSettings_EAxis_TranslationY, J.SixDOFConstraintSettings_EAxis_TranslationZ];
    o.joints = ph.joints.map((jt) => {
      const c = new J.SixDOFConstraintSettings();
      c.mSpace = J.EConstraintSpace_LocalToBodyCOM; c.mSwingType = J.ESwingType_Cone;
      const set = (f, com, pos, ax, ay) => {
        c[pos] = new J.RVec3(...M.sub(f.p, com)); c[ax] = new J.Vec3(...qrot(f.q, [1, 0, 0])); c[ay] = new J.Vec3(...qrot(f.q, [0, 1, 0]));
      };
      set(jt.parentFrame, o.com[jt.parent], 'mPosition1', 'mAxisX1', 'mAxisY1');  // body 1: parent (Unreal Body2)
      set(jt.childFrame, o.com[jt.child], 'mPosition2', 'mAxisX2', 'mAxisY2');
      const child = this.rig.names[ph.bodies[jt.child].bone], ranged = RANGE_BONES.includes(child);
      for (let k = 0; k < 3; k++) { if (jt.linear[k] === 0 || ranged) c.MakeFreeAxis(T[k]); else c.MakeFixedAxis(T[k]); }
      const freed = globalThis.__freeJoints || (!globalThis.__authoredLimits && !AUTHORED_LIMIT_BONES.includes(child));
      (o.limOn = o.limOn || [])[jt.child] = !freed;  // built limited (the asset's) or free
      for (let k = 0; k < 3; k++) {
        const mode = jt.modes[k], deg = jt.limitsDeg[k];
        if (!globalThis.__freeJoints) ((o.assetLim = o.assetLim || {})[child] = o.assetLim[child] || [])[k] = mode === 2 || (mode === 1 && deg === 0) ? 0 : mode === 0 || deg >= 180 ? Math.PI : deg * Math.PI / 180;
        // the setup's angular limits: Set Use Authored Angular Limits false (BeginPlay) frees every joint's rotation, then
        // tick debugging's Reset Physical Joint Angular Limits restores the asset's on neck_01, neck_02 and head only
        // (its hand_l reset hangs off a disconnected node). Linear locks stay. (__authoredLimits: tests, the asset's everywhere)
        if (globalThis.__freeJoints || (!globalThis.__authoredLimits && !AUTHORED_LIMIT_BONES.includes(child))) { c.MakeFreeAxis(axes[k]); continue; }
        const lim = mode === 2 || (mode === 1 && deg === 0) ? 0 : mode === 0 || deg >= 180 ? Math.PI : deg * Math.PI / 180;
        if (!globalThis.__authoredLimits) ((o.authLim = o.authLim || {})[child] = o.authLim[child] || [])[k] = lim;
        if (mode === 2 || (mode === 1 && deg === 0)) c.MakeFixedAxis(axes[k]);
        else if (mode === 0 || deg >= 180) c.MakeFreeAxis(axes[k]);
        else c.SetLimitedAxis(axes[k], -deg * Math.PI / 180, deg * Math.PI / 180);
      }
      const joint = c.Create(o.bodies[jt.parent], o.bodies[jt.child]);
      this.addC(joint, `${o === this ? 'p' : 'f'}.j.${ph.joints.indexOf(jt)}`); J.destroy(c);
      if (ranged) {
        const e = new J.SixDOFConstraintSettings(), ax = M.safeNormal(jt.parentFrame.p);
        const perp = Math.abs(ax[0]) > Math.abs(ax[1]) ? M.safeNormal([ax[2], 0, -ax[0]]) : M.safeNormal([0, ax[2], -ax[1]]);  // Vec3::GetNormalizedPerpendicular
        e.mSpace = J.EConstraintSpace_LocalToBodyCOM;
        e.mPosition1 = new J.RVec3(...M.sub(jt.parentFrame.p, o.com[jt.parent])); e.mPosition2 = new J.RVec3(...M.sub(jt.childFrame.p, o.com[jt.child]));
        e.mAxisX1 = new J.Vec3(...ax); e.mAxisY1 = new J.Vec3(...perp); e.mAxisX2 = new J.Vec3(1, 0, 0); e.mAxisY2 = new J.Vec3(0, 1, 0);
        for (let k = 0; k < 3; k++) { e.MakeFixedAxis(T[k]); e.MakeFreeAxis(axes[k]); }
        const x = J.castObject(e.Create(o.bodies[jt.parent], o.bodies[jt.child]), J.SixDOFConstraint);
        this.addC(x, `${o === this ? 'p' : 'f'}.x.${child}`); J.destroy(e);
        (o.ext = o.ext || {})[child] = { c: x, min: 0, max: 0 };
      }
      return joint;
    });
    o.jointOf = new Array(n).fill(-1); ph.joints.forEach((jt, k) => { o.jointOf[jt.child] = k; });
    for (const [bone, d] of JOINT_DAMPING) this.setJointDamping(this.bodyOf(bone), globalThis.__noDamping ? 0 : o === this ? reaction.damping : d, o);  // (__noDamping: tests)
    if (o === this) { this.neckOn = true; this.setNeckLimits(reaction.neckLimits); }  // built with them; off: freed now
    if (o === this && profile.on) this.applyProfileBody();  // the Profile's Always: damping, joint limits, motors
    // parents first (the local mode carries children with their parent's commanded endpoint)
    o.parent = new Array(n).fill(-1);
    for (const jt of ph.joints) o.parent[jt.child] = jt.parent;
    const depth = (i) => (o.parent[i] < 0 ? 0 : 1 + depth(o.parent[i]));
    o.order = [...Array(n).keys()].sort((a, b) => depth(a) - depth(b));
    o.end = new Array(n); o.prev = null; o.active = false;
    o.armHold = 0; o.armGate = false; this.armApply(o);
  }
  // ---- thrown cubes (B in the lab): free dynamic boxes in the same world. In sim mode they hit the physical
  // character through Jolt's own contacts; with sim mode off the character's bodies are parked out of the world
  // (park) and stepFree flies the cubes against the scene alone. How a character reacts is up to each lab. A few at a
  // time; the oldest goes when a new one is thrown, all go with clearCubes (the lab's reset). Each cube takes the body
  // index CUBE_ID0 + its serial (mod 32), never one Jolt picks, so a kept frame recreates it under the same ID.
  throwCube(from, vel, mass = 20, size = 0.3) {
    this.cubes = this.cubes || []; this.cubeSerial = this.cubeSerial || 0;
    if (this.cubes.length >= 6) this.removeCube(this.cubes[0]);
    const index = CUBE_ID0 + (this.cubeSerial++ % 32), body = this.cubeBody(index, size, mass, from);
    if (!body) return null;
    this.tw.Set(0, 0, 0); this.bi.SetLinearAndAngularVelocity(body.GetID(), this.v3(vel), this.tw);
    const cube = { body, size, mass, v0: Math.hypot(...vel), hit: null }; this.cubes.push(cube);
    return cube;
  }
  cubeBody(index, size, mass, at = [0, -50, 0]) {
    const J = this.J, h = size / 2, shape = new J.BoxShape(new J.Vec3(h, h, h), 0.01), p = new J.RVec3(...at), r = new J.Quat(0, 0, 0, 1);
    const c = new J.BodyCreationSettings(shape, p, r, J.EMotionType_Dynamic, 1);
    c.mOverrideMassProperties = J.EOverrideMassProperties_CalculateInertia; c.mMassPropertiesOverride.mMass = mass;
    c.mFriction = 0.5; c.mRestitution = 0.1; c.mMotionQuality = this.old ? J.EMotionQuality_LinearCast : J.EMotionQuality_Discrete; c.mAllowSleeping = true;
    const body = createBodyWithID(J, this.bi, c, index);
    if (body) this.bi.AddBody(body.GetID(), J.EActivation_Activate);
    for (const x of [c, p, r]) J.destroy(x);
    return body;
  }
  // lab/robotics: a cube's full state (lab world) to hand it to the robot's world and back
  cubeState(c) {
    const o = c.body.GetPosition(), x = [o.GetX(), o.GetY(), o.GetZ()], r = c.body.GetRotation(), q = [r.GetX(), r.GetY(), r.GetZ(), r.GetW()];
    const l = c.body.GetLinearVelocity(), v = [l.GetX(), l.GetY(), l.GetZ()], a = c.body.GetAngularVelocity(), w = [a.GetX(), a.GetY(), a.GetZ()];
    return { p: x, q, v, w, size: c.size, mass: c.mass, v0: c.v0, hit: c.hit };
  }
  addCube(st) {
    const c = this.throwCube(st.p, st.v, st.mass, st.size);
    this.tq.Set(...st.q); this.tp.Set(...st.p); this.bi.SetPositionAndRotation(c.body.GetID(), this.tp, this.tq, this.J.EActivation_Activate);
    this.tw.Set(...st.w); this.bi.SetLinearAndAngularVelocity(c.body.GetID(), this.v3(st.v), this.tw);
    c.v0 = st.v0 ?? c.v0; c.hit = st.hit ?? null; return c;
  }
  removeCube(cube) {
    this.bi.RemoveBody(cube.body.GetID()); this.bi.DestroyBody(cube.body.GetID());
    this.cubes = this.cubes.filter((c) => c !== cube);
  }
  // sim mode off: the character's bodies far below the scene and asleep, so free cubes meet nothing of it
  park() {
    if (this.parked) return;
    this.bodies.concat(this.blade ? [this.blade] : []).forEach((b, i) => {
      this.tp.Set(i, -1000, 0); this.tq.Set(0, 0, 0, 1);
      this.bi.SetPositionAndRotation(b.GetID(), this.tp, this.tq, this.J.EActivation_DontActivate);
      this.tw.Set(0, 0, 0); this.bi.SetLinearAndAngularVelocity(b.GetID(), this.v3([0, 0, 0]), this.tw); this.bi.DeactivateBody(b.GetID());
    });
    this.parked = true; this.active = false; this.prev = null;
  }
  // the world without the character's servo (sim mode off): the cubes fly, the parked character sleeps
  stepFree(dt) {
    if (dt <= 0) return;
    const n = Math.max(1, Math.ceil(dt * this.hz - 1e-9)), h = dt / n;
    for (let k = 1; k <= n; k++) {
      if (this.cyl) {  // lab/robotics: the bar keeps sweeping (setCylinder before this), so free cubes meet it where it is drawn
        this.driveBar(this.cylFrom + (this.cylTo - this.cylFrom) * k / n, h);
      }
      this.world.Step(h, 1);
    }
  }
  clearCubes() { for (const c of [...(this.cubes || [])]) this.removeCube(c); }
  // ---- In medias res (js/medias.js): the world (Jolt's own state: bodies, joints, contacts) and the servo's memory
  // lab/robotics: the structure (the attacker, the swords, the strikers, the hosted robot's parking, strikers and
  // cubes, the constraint order), every JS field of the sim and the robot (js/capture.js), then Jolt's own state;
  // robot: the hosted robot (js/robot.js) or null
  saveState(robot = null) {
    const cap = this.capture();
    return { jolt: joltSave(this.J, this.system), motion: this.motionHash(robot), serial: this.cubeSerial || 0,
      cubes: (this.cubes || []).map((c) => ({ index: bodyIndex(c.body), size: c.size, mass: c.mass, v0: c.v0, hit: c.hit, last: c.last })),
      foe: !!this.foe, blades: { p: this.bladeKey || null, f: this.foe ? this.foe.bladeKey || null : null }, strikers: this.strikerSpecs || null,
      cons: (this.cons || []).map((e) => ({ key: e.key, make: e.make || null })),
      robot: robot && robot.host === this ? robot.saveStruct() : null,
      js: cap.save({ sim: this, robot: robot && robot.host === this ? robot : null }) };
  }
  restoreState(s, robot = null) {
    if (!s.cons) {  // a frame kept before this (main's form): the world only
      this.clearCubes(); this.cubes = s.cubes.map((c) => ({ body: this.cubeBody(c.index, c.size, c.mass), size: c.size, mass: c.mass, v0: c.v0, hit: c.hit, last: c.last })).filter((c) => c.body);
      this.cubeSerial = s.serial; const ok = joltRestore(this.J, this.system, s.jolt);
      this.prev = s.prev; this.end = Array.from(s.end, (e) => e || undefined); this.active = s.active; this.parked = s.parked; return ok;
    }
    const J = this.J, hosted = robot && robot.host === this;
    // 1. the bodies: the cubes, the attacker, the swords, the strikers; the robot's parking, strikers and cubes
    this.clearCubes();
    this.cubes = s.cubes.map((c) => ({ body: this.cubeBody(c.index, c.size, c.mass), size: c.size, mass: c.mass, v0: c.v0, hit: c.hit, last: c.last })).filter((c) => c.body);
    this.cubeSerial = s.serial;
    if (s.foe && !this.foe) this.foeEnsure(); else if (!s.foe && this.foe) this.foeDrop();
    const spec = (k) => (k ? JSON.parse(k) : null);
    if ((this.bladeKey || null) !== s.blades.p) this.setSword(this, spec(s.blades.p), 0);
    if (this.foe && (this.foe.bladeKey || null) !== s.blades.f) this.setSword(this.foe, spec(s.blades.f), 1);
    if (JSON.stringify(this.strikerSpecs || null) !== JSON.stringify(s.strikers)) { if (s.strikers) this.setStrikers(s.strikers); else this.dropStrikers(); }
    if (hosted && s.robot) robot.restoreStruct(s.robot);
    // 2. the constraints in the kept order (missing motors made again as they were made)
    const have = new Map((this.cons || []).map((e) => [e.key, e]));
    if (hosted) for (const [k, c] of robot.constraintsByKey()) if (!have.has(k)) have.set(k, { c, make: null });
    const order = s.cons.map((e) => {
      const h = have.get(e.key); let c = h && h.c, make = h ? h.make : null;
      if (!c && e.make) { const [w, , i] = e.key.split('.'), o = w === 'p' ? this : this.foe; c = this.motorMake(o, +i, e.make.p1, e.make.F, e.make.T); make = e.make; }
      if (!c) throw new Error('in medias res: no constraint ' + e.key);
      return { c, key: e.key, make: e.make || make };
    });
    const cur = this.cons || [], P = (c) => J.getPointer(c);
    if (cur.length !== order.length || cur.some((e, i) => P(e.c) !== P(order[i].c))) {  // (the same list: left alone)
      const held = cur.map((e) => e.c);
      for (const c of held) { c.AddRef(); this.system.RemoveConstraint(c); }
      for (const e of order) this.system.AddConstraint(e.c);
      for (const c of held) c.Release();  // the world holds the kept ones again; the others are freed
    }
    this.cons = order;
    // 3. the JS state, then what Jolt does not keep (motor settings, limits, layers, collision groups) from it
    this.capture().restore(s.js, { sim: this, robot: hosted ? robot : undefined });
    for (const o of [this, this.foe]) if (o) o.armMotors = new Map(order.filter((e) => e.key.startsWith((o === this ? 'p' : 'f') + '.m.')).map((e) => [+e.key.split('.')[2], e.c]));
    this.settingsNow();
    this.reapply();
    if (hosted) robot.reapply();
    // 4. Jolt's own state: bodies, constraints, contacts; then the motors the settings add / remove since F
    const ok = joltRestore(J, this.system, s.jolt);
    this.settingsMotors();
    if (globalThis.__optBP) this.system.OptimizeBroadPhase();  // (experiment)
    return ok;
  }
  // every moving body's position, rotation, velocities and active flag as one 32-bit hash (tests/medias_loop.cjs: a
  // loop's motion against the first pass's, whose Jolt bytes differ in the cache of overlapping, non-touching body pairs:
  // which of those Jolt finds depends on its broadphase's history, which it neither saves nor restores)
  motionHash(robot = null) {
    const f = this.foe, list = [...this.bodies, ...(f ? f.bodies : []), this.blade, f && f.blade, this.cyl, ...(this.strikers || []), ...(this.cubes || []).map((c) => c.body),
      ...(robot && robot.host === this && !robot.parked ? robot.bodies : [])].filter(Boolean);
    const dv = this.mhBuf || (this.mhBuf = new DataView(new ArrayBuffer(8))); let h = 2166136261;
    const put = (x) => { dv.setFloat64(0, x); for (let i = 0; i < 8; i++) h = Math.imul(h ^ dv.getUint8(i), 16777619); };
    for (const b of list) {
      const o = b.GetPosition(), r = b.GetRotation(), v = b.GetLinearVelocity(), w = b.GetAngularVelocity();
      for (const x of [o.GetX(), o.GetY(), o.GetZ(), r.GetX(), r.GetY(), r.GetZ(), r.GetW(), v.GetX(), v.GetY(), v.GetZ(), w.GetX(), w.GetY(), w.GetZ(), b.IsActive() ? 1 : 0]) put(x);
    }
    return h >>> 0;
  }
  // the JS fields kept (js/capture.js): everything but Jolt / config objects and what the structure step rebuilds
  capture() {
    if (this.cap) return this.cap;
    const sk = new Set(['cap', 'mhBuf', 'noStruct', 'lastPolicyMs', 'lastPhysicsMs', 'J', 'phys', 'rig', 'cons', 'armMotors', 'cubes', 'hooks', 'contactListener', 'host', 'policies', 'cylPose', 'foeA', 'foeTolA']);
    return (this.cap = makeCapture((v, k) => sk.has(k) || (v != null && (v === this.phys || v === this.rig || (v.constructor === Sim && k !== 'sim') || (v.constructor && v.constructor.name === 'Policy'))), this.J));
  }
  // what Jolt's state does not hold, put back from the JS fields: joint damping (motor springs), joint limits, the
  // wrist / ankle leeways, the calves' and swords' layers, the self-collision masks, the swords' owner pairs
  reapply() {
    // only what differs from Jolt's current setting: re-setting an equal one is not neutral (a layer re-inserts the body in
    // the broadphase; limits on a joint made free add limit rows), and the run would drift from the kept frame
    const J = this.J, R = [J.SixDOFConstraintSettings_EAxis_RotationX, J.SixDOFConstraintSettings_EAxis_RotationY, J.SixDOFConstraintSettings_EAxis_RotationZ];
    const near = (a, b) => Math.abs(a - b) < 1e-9;
    for (const o of [this, this.foe]) {
      if (!o || !o.bodies) continue;
      const n = this.phys.bodies.length;
      for (let i = 0; i < n; i++) {
        const k = o.jointOf[i]; if (k < 0) continue;
        const c = J.castObject(o.joints[k], J.SixDOFConstraint);
        if (o.dampSet && o.dampSet[i] !== undefined) {
          const d = o.dampSet[i], m = c.GetMotorSettings(R[0]), cur = c.GetMotorState(R[0]) === J.EMotorState_Off ? 0 : m.mSpringSettings.mDamping;
          if (!near(cur, d)) this.setJointDamping(i, d, o);
        }
        const lim = o.assetLim && o.assetLim[this.rig.names[this.phys.bodies[i].bone]];
        if (lim && o.limOn && o.limOn[i] !== undefined) {
          const want = o.limOn[i] ? lim : [Math.PI, Math.PI, Math.PI], cur = R.map((ax) => c.GetLimitsMax(ax));
          const same = want.every((w, a) => near(cur[a], w) || (w >= Math.PI - 1e-9 && cur[a] >= Math.PI - 1e-9));
          if (!same) this.setJointLimits(i, o.limOn[i], o, true);
        }
      }
      for (const e of Object.values(o.ext || {})) {
        const lo = c3(e.c.GetTranslationLimitsMin()), hi = c3(e.c.GetTranslationLimitsMax());
        if (!near(lo, e.min) || !near(hi, e.max)) { const a = new J.Vec3(e.min, 0, 0), b = new J.Vec3(e.max, 0, 0); e.c.SetTranslationLimits(a, b); J.destroy(a); J.destroy(b); }
      }
      for (const bone of ['calf_l', 'calf_r']) { const i = this.bodyOf(bone), want = o.calvesLoco ? CALF_LAYER : 1; if (globalThis.__dbg) globalThis.__dbg.push([o === this ? 'p' : 'f', bone, o.bodies[i].GetID().GetIndexAndSequenceNumber(), o.bodies[i].IsInBroadPhase(), o.bodies[i].GetObjectLayer(), want, this.J.getPointer(o.bodies[i])]); if (i >= 0 && o.calvesLoco !== undefined && o.bodies[i].GetObjectLayer() !== want) this.bi.SetObjectLayer(o.bodies[i].GetID(), want); }
      const m = o.selfMasked; if (m !== undefined) { o.selfMasked = !m; this.setSelfMask(o, !!m); o.selfMasked = m; }
      if (o.blade) {
        const want = o.bladeExt === false ? BLADE_OFF_LAYER : 1; if (o.blade.GetObjectLayer() !== want) this.bi.SetObjectLayer(o.blade.GetID(), want);
        const own = o.bladeOwner; o.bladeOwner = undefined; const ext = o.bladeExt; this.setBladeGate(o, ext !== false, own !== false); o.bladeExt = ext; o.bladeOwner = own;
      }
    }
    function c3(v) { return v.GetX(); }
  }
  // the attacker out of the world (a kept frame from before it existed)
  foeDrop() {
    const f = this.foe; if (!f) return;
    for (const e of [...(this.cons || [])]) if (e.key.startsWith('f.')) this.remC(e.c);
    if (f.blade) { this.bi.RemoveBody(f.blade.GetID()); this.bi.DestroyBody(f.blade.GetID()); }
    for (const b of f.bodies) { this.bi.RemoveBody(b.GetID()); this.bi.DestroyBody(b.GetID()); }
    if (this.idOf) for (const [k, v] of [...this.idOf]) if (v.who === 'f') this.idOf.delete(k);
    this.foe = null;
  }
  dropStrikers() { for (const b of this.strikers || []) { this.bi.RemoveBody(b.GetID()); this.bi.DestroyBody(b.GetID()); } this.strikers = null; this.strikerKey = null; this.strikerSpecs = null; this.strikerPath = null; }
  // cube transforms for drawing / the recorder: [{ p, q, s (edge, m) }]
  cubeStates() {
    return (this.cubes || []).map((c) => { const o = c.body.GetPosition(), r = c.body.GetRotation();
      return { p: [o.GetX(), o.GetY(), o.GetZ()], q: [r.GetX(), r.GetY(), r.GetZ(), r.GetW()], s: c.size }; });
  }
  // after a step: the first substantial speed change of each cube is its hit (speed before / after, m/s); cubes far
  // away or below the floor are removed
  checkCubes() {
    const out = [];
    for (const c of [...(this.cubes || [])]) {
      const v = c.body.GetLinearVelocity(), sp = Math.hypot(v.GetX(), v.GetY(), v.GetZ()), o = c.body.GetPosition();
      if (!c.hit && c.last !== undefined && sp < c.last * 0.8 && c.last > 3) { c.hit = { before: c.last, after: sp }; out.push(c); }
      c.last = sp;
      if (o.GetY() < -5 || Math.hypot(o.GetX(), o.GetZ()) > 150) this.removeCube(c);
    }
    return out;
  }
  // world pose {P, R} (25 bones, row matrices) -> body targets {p, q}
  targets(pose) { return this.phys.bodies.map((b) => ({ p: pose.P[b.bone], q: M.matrixToQuat(pose.R[b.bone]) })); }
  // ---- per-body magnetization (the Blueprint's Physical Profile library on this lab's servo)
  bodiesBelow(bone, includeParent = true) {  // the body indices at the bone and every body under it
    const r = this.rig, b0 = r.names.indexOf(bone), under = (b) => { for (let p = b; p >= 0; p = r.parents[p]) if (p === b0) return includeParent || b !== b0; return false; };
    return this.phys.bodies.map((b, i) => (under(b.bone) ? i : -1)).filter((i) => i >= 0);
  }
  bodyOf(bone) { const b = this.rig.names.indexOf(bone); return this.phys.bodies.findIndex((x) => x.bone === b); }
  magReset() {
    const n = this.phys.bodies.length;
    if (profile.on) {  // the Profile: Always per body is the rest state and every blend's target (snap)
      const A = profileArrays('always'), T = profileTolerances('always');
      this.mag = { lin: Float64Array.from(A.lin), ang: Float64Array.from(A.ang), mode: Float64Array.from(A.mode), blendMag: null, blendMode: null, snap: A };
      this.tol = { lin: Float64Array.from(T.lin), ang: Float64Array.from(T.ang), snapLin: T.lin, snapAng: T.ang, blend: null };
      this.dampBlend = null; this.profSwitch = 0; this.profUsed = true; this.applyProfileBody();
      return;
    }
    this.mag = { lin: new Float64Array(n).fill(1), ang: new Float64Array(n).fill(1), mode: new Float64Array(n).fill(NaN), blendMag: null, blendMode: null };
    // the feedback tolerances per rig bone (cm, deg): the setup's profile, which is snapshot 1
    const nb = this.rig.names.length, lin = new Float64Array(nb).fill(10000), ang = new Float64Array(nb).fill(360);
    for (const [b, l, a] of reaction.tolerances) for (const i of this.bonesBelow(b)) { lin[i] = l; ang[i] = a; }
    this.tol = { lin, ang, snapLin: Float64Array.from(lin), snapAng: Float64Array.from(ang), blend: null };
  }
  bonesBelow(bone, includeParent = true) {  // rig bone indices at the bone and under it
    const r = this.rig, b0 = r.names.indexOf(bone), out = [];
    for (let b = 0; b < r.names.length; b++) for (let p = b; p >= 0; p = r.parents[p]) if (p === b0) { if (includeParent || b !== b0) out.push(b); break; }
    return out;
  }
  // Set Physical Feedback Tolerance (Below): rig bone indices, cm, deg; a bone set during a blend restarts from it
  setTolerance(bones, lin, ang) {
    if (!this.mag) this.magReset(); const t = this.tol;
    for (const i of bones) { t.lin[i] = lin; t.ang[i] = ang; if (t.blend) { t.blend.lin[i] = lin; t.blend.ang[i] = ang; } }
  }
  blendTolerancesToSnapshot(dur, hold = 0) { if (!this.mag) return; this.tol.blend = { t: 0, dur, hold, lin: Float64Array.from(this.tol.lin), ang: Float64Array.from(this.tol.ang) }; }
  // the tolerance of a rig bone by name: { lin (m), ang (rad) }
  tolerance(name) { const i = this.rig.names.indexOf(name), t = this.tol; return i < 0 || !t ? { lin: 100, ang: Math.PI } : { lin: t.lin[i] / 100, ang: t.ang[i] * Math.PI / 180 }; }
  // the setup's tolerance profile (snapshot 1), untouched by hits: the Foe's (its own hit events are not modelled)
  // the Profile's Always per body for the attacker (null: Profile off), cached until the next edit (applyFoeProfile)
  foeAlways() { return profile.on ? (this.foeA || (this.foeA = profileArrays('always'))) : null; }
  foeTolerance(name) {
    if (profile.on && this.foeTolA && !globalThis.__foeSetupTol) { const i = this.rig.names.indexOf(name); return i < 0 ? { lin: 100, ang: Math.PI } : { lin: this.foeTolA.lin[i] / 100, ang: this.foeTolA.ang[i] * Math.PI / 180 }; }  // the Profile's Always (applyFoeProfile)
    if (!this.foeTol) { this.foeTol = new Map(); for (const [b, l, a] of FEEDBACK_TOLERANCES) for (const i of this.bonesBelow(b)) this.foeTol.set(this.rig.names[i], { lin: l / 100, ang: a * Math.PI / 180 }); }
    return this.foeTol.get(name) || { lin: 100, ang: Math.PI };
  }
  // the length leeway of a wrist or ankle (RANGE_BONES), metres along the parent's rest offset (+ = longer)
  setLimbRange(o, bone, min, max) {
    const e = o && o.ext && o.ext[bone]; if (!e || (e.min === min && e.max === max)) return;
    e.min = min; e.max = max;
    const J = this.J, a = new J.Vec3(min, 0, 0), b = new J.Vec3(max, 0, 0); e.c.SetTranslationLimits(a, b); J.destroy(a); J.destroy(b);
  }
  limbLength(o, bone) {  // the current translation along the leeway axis (m), from the two anchors
    const e = o && o.ext && o.ext[bone]; if (!e) return 0;
    const k = o.jointOf[this.bodyOf(bone)], jt = this.phys.joints[k], pb = o.bodies[jt.parent], cb = o.bodies[jt.child];
    const pq = pb.GetRotation(), pp = pb.GetPosition(), cq = cb.GetRotation(), cp = cb.GetPosition();
    const Q = (q) => [q.GetX(), q.GetY(), q.GetZ(), q.GetW()], P = (p) => [p.GetX(), p.GetY(), p.GetZ()];
    const a1 = M.add(P(pp), M.quatRotate(Q(pq), jt.parentFrame.p)), a2 = M.add(P(cp), M.quatRotate(Q(cq), jt.childFrame.p));
    return M.dot(M.sub(a2, a1), M.quatRotate(Q(pq), M.safeNormal(jt.parentFrame.p)));
  }
  // Set Jolt Joint Angular Damping on the body's inbound joint (ProphecyJolt SetJointDamping)
  setJointDamping(i, d, o = this) {
    const k = i >= 0 ? o.jointOf[i] : -1; if (k < 0) return;
    (o.dampSet = o.dampSet || [])[i] = d;
    const J = this.J, c = J.castObject(o.joints[k], J.SixDOFConstraint);
    for (const ax of [J.SixDOFConstraintSettings_EAxis_RotationX, J.SixDOFConstraintSettings_EAxis_RotationY, J.SixDOFConstraintSettings_EAxis_RotationZ]) {
      c.SetMotorState(ax, J.EMotorState_Off);
      if (d > 0) {
        const m = c.GetMotorSettings(ax), sp = m.mSpringSettings;
        sp.mMode = J.ESpringMode_MassNormalizedStiffnessAndDamping; sp.mStiffness = 0; sp.mDamping = d;
        c.SetTargetAngularVelocityCS(this.v3([0, 0, 0])); c.SetMotorState(ax, J.EMotorState_PositionAndVelocity);
      }
    }
  }
  // ---- arm anti-jiggle motors (ARMS_ANTI_JIGGLE), per character o (this = the player, this.foe = the attacker)
  armAnchor() {  // the motors' world-fixed body (Jolt's sFixedToWorld is not in the JS build): static, identity, out of reach
    if (this.armBase) return this.armBase;
    const J = this.J, s = new J.SphereShape(0.01), p = new J.RVec3(0, -500, 0), q = new J.Quat(0, 0, 0, 1);
    const c = new J.BodyCreationSettings(s, p, q, J.EMotionType_Static, 0);
    this.armBase = createBodyWithID(J, this.bi, c, 9139); this.bi.AddBody(this.armBase.GetID(), J.EActivation_DontActivate);  // (a chosen index: in medias res)
    for (const x of [c, p, q]) J.destroy(x);
    return this.armBase;
  }
  armWanted(o) {
    if (globalThis.__noArmMotors || o.armHold > 0 || o.armGate) return [];  // (__noArmMotors: tests)
    if (o === this.foe && profile.on && !o.armPref) return this.foeAlways().motor.map((m, i) => (m ? i : -1)).filter((i) => i >= 0);  // the attacker: Always's
    if (o === this && profile.on && !o.armPref) return (this.profSwitch > 0 ? profileArrays('hit') : profileArrays('always')).motor.map((m, i) => (m ? i : -1)).filter((i) => i >= 0);  // the Profile's per body
    const pref = o.armPref || (o === this ? { left: reaction.armLeft, right: reaction.armRight } : ARMS_ANTI_JIGGLE);
    return [...(pref.left ? ARM_BONES.left : []), ...(pref.right ? ARM_BONES.right : [])].map((b) => this.bodyOf(b)).filter((i) => i >= 0);
  }
  // add / remove the motors to match the wanted set (SetArmsAntiJiggle -> ArmMotors::Set: removing frees the body at once)
  armApply(o = this) {
    if (!o.bodies || this.noStruct) return;  // (noStruct: a kept frame's settings, before Jolt's restore; settingsNow)
    const J = this.J, want = new Set(this.armWanted(o)); o.armMotors = o.armMotors || new Map();
    for (const [i, c] of o.armMotors) if (!want.has(i)) { this.remC(c); o.armMotors.delete(i); }
    if (!this.AX6) this.AX6 = ['TranslationX', 'TranslationY', 'TranslationZ', 'RotationX', 'RotationY', 'RotationZ'].map((k) => J['SixDOFConstraintSettings_EAxis_' + k]);
    for (const i of want) {
      if (o.armMotors.has(i)) continue;
      const base = this.armAnchor(), cm = o.bodies[i].GetCenterOfMassPosition(), bp = base.GetCenterOfMassPosition();
      const make = { p1: [cm.GetX() - bp.GetX(), cm.GetY() - bp.GetY(), cm.GetZ() - bp.GetZ()], F: o === this || profile.on ? rx().armForce : ARM_FORCE, T: o === this || profile.on ? rx().armTorque : ARM_TORQUE };
      const c = this.motorMake(o, i, make.p1, make.F, make.T);
      this.addC(c, `${o === this ? 'p' : 'f'}.m.${i}`, make); o.armMotors.set(i, c);
    }
  }
  // one anti-jiggle motor (not added): p1 the body's COM from the anchor's at its making (kept, a restore makes it again)
  motorMake(o, i, p1v, F, T) {
    const J = this.J, base = this.armAnchor(), body = o.bodies[i];
    const s = new J.SixDOFConstraintSettings(), p1 = new J.RVec3(...p1v), p2 = new J.RVec3(0, 0, 0);
    s.mSpace = J.EConstraintSpace_LocalToBodyCOM; s.mPosition1 = p1; s.mPosition2 = p2;  // all six axes free (the defaults): motors only
    const c = J.castObject(s.Create(base, body), J.SixDOFConstraint);
    for (const x of [s, p1, p2]) J.destroy(x);
    if (!this.AX6) this.AX6 = ['TranslationX', 'TranslationY', 'TranslationZ', 'RotationX', 'RotationY', 'RotationZ'].map((k) => J['SixDOFConstraintSettings_EAxis_' + k]);
    for (const a of this.AX6) {
      const m = c.GetMotorSettings(a); m.mMinForceLimit = -F; m.mMaxForceLimit = F; m.mMinTorqueLimit = -T; m.mMaxTorqueLimit = T;
      c.SetMotorState(a, J.EMotorState_Off);
    }
    return c;
  }
  // ---- in medias res: the constraint list as Jolt orders it (ConstraintManager: Add appends, Remove moves the last
  // into the hole) with what each one is, so a kept frame can rebuild that order (Jolt restores constraints by index)
  // make: how a motor was made (kept here, never on Jolt's wrapper: the binding hands an old wrapper, properties and all,
  // to a new object at a freed address)
  addC(c, key, make = null) { this.system.AddConstraint(c); (this.cons = this.cons || []).push({ c, key, make }); }
  remC(c) {
    const L = this.cons || [], ptr = this.J.getPointer(c), i = L.findIndex((e) => this.J.getPointer(e.c) === ptr);
    this.system.RemoveConstraint(c); if (i < 0) return;
    if (i < L.length - 1) L[i] = L[L.length - 1];
    L.pop();
  }
  // Disable Arms Anti Jiggle For Duration: off now, back after ceil(s * 60) world ticks (a repeat restarts the count)
  disableArmMotors(o, seconds) { o.armHold = Math.max(1, Math.ceil(seconds * 60 - 1e-5)); this.armApply(o); }  // game ticks, whatever the physics rate
  // the automatic sword-attack window (Armed to end) of that character's own attacks
  setArmGate(o, on) { if (!o || !!o.armGate === on) return; o.armGate = on; this.armApply(o); }
  armTick(o) {
    if (o && o.armHold > 0 && --o.armHold === 0) this.armApply(o);
    if (o === this && this.profSwitch > 0 && --this.profSwitch === 0) this.applyProfileBody(true);  // the Hit tab's limits / motors end
  }
  // ArmMotors::Apply: the rewrite (v, w: world velocity of the COM, angular) as the motor's target, the gravity
  // compensation (its share at strength sl) on the body directly; a channel at strength 0 has its motors off
  armDrive(c, body, v, w, sl, sa, Q, h) {
    const J = this.J, A = this.AX6, gc = G * (this.gcNow ?? h) * sl;
    for (let a = 0; a < 6; a++) c.SetMotorState(A[a], (a < 3 ? sl > 0 : sa > 0) ? J.EMotorState_Velocity : J.EMotorState_Off);
    const n = M.len(w), wl = qrot(qinv(Q), n > MAX_W ? M.scale(w, MAX_W / n) : w);
    c.SetTargetVelocityCS(this.v3([v[0], v[1] - gc, v[2]]));
    c.SetTargetAngularVelocityCS(this.v3(wl));  // body 2's constraint space = the body's own axes
    if (sl > 0) { const cv = body.GetLinearVelocity(), cw = body.GetAngularVelocity(); this.tw.Set(cw.GetX(), cw.GetY(), cw.GetZ()); this.bi.SetLinearAndAngularVelocity(body.GetID(), this.v3([cv.GetX(), cv.GetY() + gc, cv.GetZ()]), this.tw); }
  }
  // a body set during a blend starts its own way back from the new value (the others keep blending)
  setMagnetization(idx, lin, ang) {
    if (!this.mag) this.magReset(); const g = this.mag;
    for (const i of idx) { g.lin[i] = lin; g.ang[i] = ang; if (g.blendMag) { g.blendMag.lin[i] = lin; g.blendMag.ang[i] = ang; } }
  }
  setBodyMode(idx, mode) {
    if (!this.mag) this.magReset(); const g = this.mag;
    for (const i of idx) { g.mode[i] = mode; if (g.blendMode) g.blendMode.mode[i] = mode; }
  }
  // blends to snapshot 1 (strength 1, the global mode) over dur after hold (s); the values held, then linear
  blendMagnetizationToSnapshot(dur, hold = 0) { if (!this.mag) return; this.mag.blendMag = { t: 0, dur, hold, lin: Float64Array.from(this.mag.lin), ang: Float64Array.from(this.mag.ang) }; }
  blendModeToSnapshot(dur, hold = 0) { if (!this.mag) return; this.mag.blendMode = { t: 0, dur, hold, mode: this.mag.mode.map((m) => (Number.isNaN(m) ? this.mode : m)) }; }
  magAdvance(h) {
    const g = this.mag; if (!g) return;
    // ProphecyPhysicalContext FCell::Sample: held, then a smoothstep T^2 (3 - 2T) from the start value to the snapshot
    // (magnetization, feedback tolerance and mode alike)
    const w = (b) => { b.t += h; if (b.t <= b.hold) return 0; const T = b.dur > 0 ? Math.min(1, (b.t - b.hold) / b.dur) : 1; return globalThis.__linearBlend ? T : T * T * (3 - 2 * T); };
    const S = g.snap;  // the Profile's Always (else strength 1, the global mode)
    if (g.blendMag) { const a = w(g.blendMag); for (let i = 0; i < g.lin.length; i++) { g.lin[i] = g.blendMag.lin[i] + ((S ? S.lin[i] : 1) - g.blendMag.lin[i]) * a; g.ang[i] = g.blendMag.ang[i] + ((S ? S.ang[i] : 1) - g.blendMag.ang[i]) * a; } if (a >= 1) g.blendMag = null; }
    const tb = this.tol && this.tol.blend;
    if (tb) { const a = w(tb), t = this.tol; for (let i = 0; i < t.lin.length; i++) { t.lin[i] = tb.lin[i] + (t.snapLin[i] - tb.lin[i]) * a; t.ang[i] = tb.ang[i] + (t.snapAng[i] - tb.ang[i]) * a; } if (a >= 1) t.blend = null; }
    if (g.blendMode) { const a = w(g.blendMode); for (let i = 0; i < g.mode.length; i++) g.mode[i] = g.blendMode.mode[i] + ((S ? S.mode[i] : this.mode) - g.blendMode.mode[i]) * a; if (a >= 1) { g.blendMode = null; if (S) g.mode.set(S.mode); else g.mode.fill(NaN); } }
    const db = this.dampBlend;  // the Profile: the joint damping back to Always (applied when it moved by .5 or at the end)
    if (db && S) { const a = w(db); for (let i = 0; i < db.d.length; i++) { const v = db.d[i] + (S.damp[i] - db.d[i]) * a; if (a >= 1 || Math.abs(v - this.damp[i]) > 0.5) { this.damp[i] = v; this.setJointDamping(i, globalThis.__noDamping ? 0 : v, this); } } if (a >= 1) this.dampBlend = null; }
  }
  // the body's world angular velocity (rad/s) added to (SetPhysicsAngularVelocity, bAddToCurrent)
  addAngularVelocity(i, w) {
    const b = this.bodies[i], cur = b.GetAngularVelocity(), lv = b.GetLinearVelocity();
    this.tw.Set(cur.GetX() + w[0], cur.GetY() + w[1], cur.GetZ() + w[2]);
    this.bi.SetLinearAndAngularVelocity(b.GetID(), this.v3([lv.GetX(), lv.GetY(), lv.GetZ()]), this.tw); this.bi.ActivateBody(b.GetID());
  }
  bodyVelocity(i) { const b = i >= this.bodies.length ? this.blade : this.bodies[i], v = b.GetLinearVelocity(); return [v.GetX(), v.GetY(), v.GetZ()]; }
  // ---- lab/robotics: the attacker as a physical character (the Foe). In the game the attacker is simulated too: its
  // striking hand gives way on contact (Unreal capture of Nov 11: hand_l 10.8 -> 4.4 m/s, 18-29 cm off its pose).
  // Its servo is the game's at strength 1 in the global mode, toward the attacker's pose drawn this frame
  // (setFoePose before step); joint damping 0 during its attacks, the setup's 100 otherwise. The sword in its hand is a
  // capsule body welded (fixed constraint) to hand_r, FOE_SWORD_KG (the game's SwordMassKg). Every
  // touching pair player body / Foe body during a step is collected (foeContacts: Jolt's contact callbacks, as the
  // game's Jolt Hit events), with the relative point velocity before the solve (Get Hit Impact Speed).
  foeEnsure() {
    if (this.foe) return this.foe;
    const f = this.foe = {}; this.build(f, 1, 1); f.parked = false; f.goal = null; f.damping = -1; f.limBuilt = f.limOn.slice();  // (as built: Profile off)
    this.applyFoeProfile();
    const J = this.J;
    this.idOf = this.idOf || new Map();
    this.bodies.forEach((b, i) => this.idOf.set(b.GetID().GetIndexAndSequenceNumber(), { who: 'p', i }));
    f.bodies.forEach((b, i) => this.idOf.set(b.GetID().GetIndexAndSequenceNumber(), { who: 'f', i }));
    this.contactsOn();
    this.foePark();
    return f;
  }
  // the world's contact listener (one per Jolt system): the attacker-player contacts (foeEnsure) and the hooks of other
  // bodies living in this world (the robot's contact rule: js/robot.js hostWorld)
  addContactHook(fn) { (this.hooks = this.hooks || []).push(fn); this.contactsOn(); }
  contactsOn() {
    if (this.contactListener) return;
    const J = this.J;
    const cl = new J.ContactListenerJS(), seen = (a, b, man) => {
      if (!this.idOf) return;
      const A = this.idOf.get(J.wrapPointer(a, J.Body).GetID().GetIndexAndSequenceNumber()), B = this.idOf.get(J.wrapPointer(b, J.Body).GetID().GetIndexAndSequenceNumber());
      if (A && B && A.who === B.who && globalThis.__selfContacts) { const k = A.who + ':' + Math.min(A.i, B.i) + ':' + Math.max(A.i, B.i); globalThis.__selfContacts.add(k); }  // tests
      if (!A || !B || A.who === B.who) return;
      const [P, F, bp, bf] = A.who === 'p' ? [A, B, a, b] : [B, A, b, a];
      const key = P.i + ':' + F.i; if (this.foeContacts.has(key)) return;
      const m = J.wrapPointer(man, J.ContactManifold), pt = m.GetWorldSpaceContactPointOn1(0), x = [pt.GetX(), pt.GetY(), pt.GetZ()];
      const pv = (ptr) => { const body = J.wrapPointer(ptr, J.Body), v = body.GetLinearVelocity(), w = body.GetAngularVelocity(), c = body.GetCenterOfMassPosition();
        return M.add([v.GetX(), v.GetY(), v.GetZ()], M.cross([w.GetX(), w.GetY(), w.GetZ()], M.sub(x, [c.GetX(), c.GetY(), c.GetZ()]))); };
      this.foeContacts.set(key, { p: P.i, f: F.i, rel: M.sub(pv(bp), pv(bf)), at: x });
    };
    const hook = (a, b, man, set) => { if (this.hooks) for (const h of this.hooks) h(a, b, man, set); };
    cl.OnContactValidate = () => J.ValidateResult_AcceptAllContactsForThisBodyPair;
    cl.OnContactAdded = (a, b, man, set) => { hook(a, b, man, set); seen(a, b, man); };
    cl.OnContactPersisted = (a, b, man, set) => { hook(a, b, man, set); seen(a, b, man); };
    cl.OnContactRemoved = () => {};
    this.system.SetContactListener(cl); this.contactListener = cl; this.foeContacts = this.foeContacts || new Map();
  }
  // the calves' collision: locomotion (true) the static scene only, attacks (false) the original filters (every body)
  setCalvesLoco(o, loco) {
    if (o.calvesLoco === loco) return; o.calvesLoco = loco;
    for (const bone of ['calf_l', 'calf_r']) { const i = this.bodyOf(bone); if (i >= 0) this.bi.SetObjectLayer(o.bodies[i].GetID(), loco ? CALF_LAYER : 1); }
  }
  // the game's attack self-collision mask (ProphecySwordAttackCollision, Docs/SwordAttackCollision.md): from a full or
  // half attack's start until its first NN Hit output the rig's body-body self-collision is off (every pair); then
  // the configured pairs again (the asset's, the joints', SELF_PAIRS_OFF). The sword's own pairs are not touched.
  setSelfMask(o, masked) {
    if (!o || !!o.selfMasked === masked) return; o.selfMasked = masked;
    const n = this.phys.bodies.length, g = o.group;
    for (let a = 0; a < n; a++) for (let b = a + 1; b < n; b++) if (masked) g.DisableCollision(a, b); else g.EnableCollision(a, b);
    if (!masked) for (const [a, b] of o.basePairsOff) g.DisableCollision(a, b);
  }
  // Options > Reaction changed: the player's damping, arm motors, neck limits and feedback tolerance profile, live
  applyReaction() {
    if (profile.on) return;  // the Profile supersedes Options > Reaction
    for (const [bone] of JOINT_DAMPING) this.setJointDamping(this.bodyOf(bone), globalThis.__noDamping ? 0 : reaction.damping, this);
    this.motorLimits(this, reaction.armForce, reaction.armTorque); this.armApply(this);  // (force / torque in place: the motors stay)
    this.setNeckLimits(reaction.neckLimits);
    if (this.tol) {  // the profile (snapshot 1); the current values too unless a hit is blending back
      const nb = this.rig.names.length, lin = new Float64Array(nb).fill(10000), ang = new Float64Array(nb).fill(360);
      for (const [b, l, a] of reaction.tolerances) for (const i of this.bonesBelow(b)) { lin[i] = l; ang[i] = a; }
      this.tol.snapLin = lin; this.tol.snapAng = ang; if (!this.tol.blend) { this.tol.lin = Float64Array.from(lin); this.tol.ang = Float64Array.from(ang); }
    }
  }
  // the asset's angular limits on neck_01, neck_02, head (AUTHORED_LIMIT_BONES) on or off (free), the player's
  setNeckLimits(on) {
    const o = this; if (!o.authLim || o.neckOn === on) return; o.neckOn = on;
    for (const bone of Object.keys(o.authLim)) this.setJointLimits(this.bodyOf(bone), on, o);
  }
  // the asset's angular limits on the body's joint to its parent, on or off (free: +-pi)
  setJointLimits(i, on, o = this, force = false) {
    const k = i >= 0 ? o.jointOf[i] : -1, lim = k >= 0 && o.assetLim ? o.assetLim[this.rig.names[this.phys.bodies[i].bone]] : null;
    if (!lim || (o.limOn[i] === on && !force)) return; o.limOn[i] = on;
    const J = this.J, c = J.castObject(o.joints[k], J.SixDOFConstraint), L = on ? lim : [Math.PI, Math.PI, Math.PI];
    const a = new J.Vec3(-L[0], -L[1], -L[2]), b = new J.Vec3(L[0], L[1], L[2]); c.SetRotationLimits(a, b); J.destroy(a); J.destroy(b);
  }
  // ---- the Profile (js/profile.js), the player only
  // the joint damping (unless blending back), joint limits and anti-jiggle motors: Always (or Hit while its switches hold)
  applyProfileBody(switchesOnly = false) {
    if (!this.bodies) return;
    const A = profileArrays('always'), sw = this.profSwitch > 0 ? profileArrays('hit') : A, n = this.phys.bodies.length;
    if (!switchesOnly && !this.dampBlend) { this.damp = A.damp.slice(); for (let i = 0; i < n; i++) this.setJointDamping(i, globalThis.__noDamping ? 0 : A.damp[i], this); }
    for (let i = 0; i < n; i++) this.setJointLimits(i, !!sw.limits[i], this);
    const ft = rx().armForce + ':' + rx().armTorque;
    if (this.motorFT !== ft) this.motorLimits(this, rx().armForce, rx().armTorque);  // in place: the motors stay
    this.motorFT = ft; this.armApply(this);
  }
  // the anti-jiggle motors' force / torque limits, every axis (Jolt does not keep motor settings in its state)
  motorLimits(o, F, T) {
    if (!o || !o.armMotors) return;
    if (!this.AX6) this.AX6 = ['TranslationX', 'TranslationY', 'TranslationZ', 'RotationX', 'RotationY', 'RotationZ'].map((k) => this.J['SixDOFConstraintSettings_EAxis_' + k]);
    for (const c of o.armMotors.values()) for (const a of this.AX6) { const m = c.GetMotorSettings(a); m.mMinForceLimit = -F; m.mMaxForceLimit = F; m.mMinTorqueLimit = -T; m.mMaxTorqueLimit = T; }
  }
  // after a kept frame: the settings are the page's (an edit acts from F on): the Profile's or Options > Reaction's
  // body settings and the motors' force / torque, as live edits apply them (no structural change when they are equal)
  // Values only here (before Jolt's restore); a motor added or removed waits for the restored world (settingsMotors):
  // made now, it would take its anchor from where the last pass left the body
  settingsNow() {
    delete this.motorFT; if (this.foe) delete this.foe.motorFT; this.noStruct = true;  // (deleted, not null: as a run that never set them)
    try {
      if (profile.on || (this.mag && this.mag.snap)) this.applyProfile(); else this.applyReaction();
      if (!profile.on) this.motorLimits(this, reaction.armForce, reaction.armTorque);
      this.applyFoeProfile();  // (the attacker's too: the Profile-off path above may return before it)
    } finally { delete this.noStruct; }
  }
  settingsMotors() { this.armApply(this); if (this.foe) this.armApply(this.foe); }
  // the Profile edited, switched on or off: live (a hit blending back keeps blending, toward the new Always)
  applyProfile() {
    const n = this.phys.bodies.length;
    if (!profile.on) {  // back to Options > Reaction's Unreal setup
      if (!this.profUsed) return; this.profUsed = false; this.profSwitch = 0; this.dampBlend = null;
      for (let i = 0; i < n; i++) { this.setJointDamping(i, 0, this); this.setJointLimits(i, false, this); }
      this.neckOn = false; this.setNeckLimits(reaction.neckLimits);
      this.motorFT = null; this.magReset(); this.applyReaction(); this.applyFoeProfile(); return;  // (applyReaction's armApply removes / adds the motors)
    }
    if (!this.mag || !this.mag.snap) { this.magReset(); return; }
    const A = profileArrays('always'), T = profileTolerances('always'), g = this.mag;
    g.snap = A;
    if (!g.blendMag) { g.lin.set(A.lin); g.ang.set(A.ang); }
    if (!g.blendMode) g.mode.set(A.mode);
    this.tol.snapLin = T.lin; this.tol.snapAng = T.ang; if (!this.tol.blend) { this.tol.lin = Float64Array.from(T.lin); this.tol.ang = Float64Array.from(T.ang); }
    this.applyProfileBody(); this.applyFoeProfile();
  }
  // a counted hit contact: every body to the Hit tab's values, then back to Always (m: the Misc timings); the joint
  // limits and motors hold the Hit tab's for switchBack s
  profileHit(m) {
    if (!this.mag || !this.mag.snap) this.magReset();
    const H = profileArrays('hit'), A = this.mag.snap, T = profileTolerances('hit'), n = this.phys.bodies.length, all = [...Array(n).keys()];
    all.forEach((i) => { this.setMagnetization([i], H.lin[i], H.ang[i]); this.setBodyMode([i], H.mode[i]); });
    for (let b = 0; b < T.lin.length; b++) this.setTolerance([b], T.lin[b], T.ang[b]);
    this.damp = H.damp.slice(); for (let i = 0; i < n; i++) this.setJointDamping(i, globalThis.__noDamping ? 0 : H.damp[i], this);
    this.blendModeToSnapshot(m.modeBlend, m.hold); this.blendTolerancesToSnapshot(m.strengthBlend, m.hold); this.blendMagnetizationToSnapshot(m.strengthBlend, m.hold);
    this.dampBlend = { t: 0, dur: m.strengthBlend, hold: m.hold, d: H.damp.slice() };
    if (all.some((i) => !!H.limits[i] !== !!A.limits[i] || !!H.motor[i] !== !!A.motor[i])) { this.profSwitch = Math.max(1, Math.ceil(m.switchBack * 60 - 1e-5)); this.applyProfileBody(true); }
  }
  // d: 0 during its attacks (the game zeroes the added damping then), else the setup's (Profile: Always's per joint)
  setFoeDamping(d) { const f = this.foe; if (!f || f.damping === d) return; f.damping = d; this.foeDampApply(); }
  foeDampApply() {
    const f = this.foe; if (!f || f.damping < 0) return;  // (-1: not set yet)
    const A = this.foeAlways(), n = this.phys.bodies.length, want = new Array(n).fill(0);
    if (A) for (let i = 0; i < n; i++) want[i] = f.damping === 0 ? 0 : A.damp[i];
    else for (const [bone] of JOINT_DAMPING) want[this.bodyOf(bone)] = f.damping;
    for (let i = 0; i < n; i++) { const d = globalThis.__noDamping ? 0 : want[i], had = f.dampSet && f.dampSet[i] !== undefined ? f.dampSet[i] : 0; if (had !== d) this.setJointDamping(i, d, f); }
  }
  // the attacker under the Profile's Always too (a game's characters share it): magnetisation and mode (foeServo),
  // joint damping (still 0 during its attacks), joint limits, anti-jiggle motors and their force (its attack holds /
  // gates first), feedback tolerances (foeTolerance). Profile off: the Unreal setup's attacker. Not the Hit tab: the
  // attacker's own hits are not modelled
  applyFoeProfile() {
    const f = this.foe; if (!f || !f.bodies) return;
    this.foeA = null; const A = this.foeAlways(), n = this.phys.bodies.length;
    this.foeTolA = A ? profileTolerances('always') : null;
    this.foeDampApply();
    for (let i = 0; i < n; i++) this.setJointLimits(i, A ? !!A.limits[i] : !!(f.limBuilt && f.limBuilt[i]), f);
    const F = A ? rx().armForce : ARM_FORCE, T = A ? rx().armTorque : ARM_TORQUE, ft = F + ':' + T;
    if (f.motorFT !== ft) this.motorLimits(f, F, T);
    f.motorFT = ft; this.armApply(f);
  }
  foeBodies() { const f = this.foe; return f ? f.bodies.concat(f.blade ? [f.blade] : []) : []; }
  foePark() {
    const f = this.foe; if (!f || f.parked) return;
    this.foeBodies().forEach((b, i) => {
      this.tp.Set(50 + i, -1000, 0); this.tq.Set(0, 0, 0, 1);
      this.bi.SetPositionAndRotation(b.GetID(), this.tp, this.tq, this.J.EActivation_DontActivate);
      this.tw.Set(0, 0, 0); this.bi.SetLinearAndAngularVelocity(b.GetID(), this.v3([0, 0, 0]), this.tw); this.bi.DeactivateBody(b.GetID());
    });
    f.parked = true; f.prev = null; f.goal = null;
  }
  // the Foe's pose drawn at the end of the coming frame (null parks it); sword: the blade { a, b, r } on hand_r or null
  setFoePose(pose, sword = null) {
    const f = this.foeEnsure();
    if (!pose) { this.foePark(); return; }
    this.setFoeSword(sword);
    if (f.parked) {  // placed on the pose, at rest
      const t = this.targets(pose);
      f.bodies.forEach((b, i) => { this.tp.Set(...t[i].p); this.tq.Set(...t[i].q); this.bi.SetPositionAndRotation(b.GetID(), this.tp, this.tq, this.J.EActivation_Activate);
        this.tw.Set(0, 0, 0); this.bi.SetLinearAndAngularVelocity(b.GetID(), this.v3([0, 0, 0]), this.tw); });
      if (f.blade) this.placeBlade(f);
      f.parked = false; f.prev = t;
    }
    f.goal = this.targets(pose);
  }
  setFoeSword(sword) { this.setSword(this.foe, sword, 1); }
  // a sword welded to a character's hand_r (o: this = the player, group 0; the Foe, group 1); null removes it
  setSword(o, sword, gid = 0) {
    const f = o, J = this.J, want = sword ? JSON.stringify(sword) : null;
    if (f.bladeKey === want) return;
    if (f.blade) { this.remC(f.bladeJoint); this.bi.RemoveBody(f.blade.GetID()); this.bi.DestroyBody(f.blade.GetID()); f.blade = null; }
    f.bladeKey = want; if (!sword) return;
    const half = M.len(M.sub(sword.b, sword.a)) / 2, shape = new J.CapsuleShape(half, sword.r), p = new J.RVec3(0, -1000, 0), q = new J.Quat(0, 0, 0, 1);
    const c = new J.BodyCreationSettings(shape, p, q, J.EMotionType_Dynamic, 1);
    c.mOverrideMassProperties = J.EOverrideMassProperties_CalculateInertia; c.mMassPropertiesOverride.mMass = globalThis.__bladeKg ?? FOE_SWORD_KG;
    c.mFriction = 0; c.mRestitution = 0; c.mAllowSleeping = false; c.mMotionQuality = J.EMotionQuality_Discrete;
    const n = this.phys.bodies.length, hand = this.bodyOf('hand_r');
    f.group.DisableCollision(n, hand); f.group.DisableCollision(n, this.bodyOf('lowerarm_r'));
    c.mCollisionGroup.SetGroupFilter(f.group); c.mCollisionGroup.SetGroupID(gid); c.mCollisionGroup.SetSubGroupID(n);
    f.blade = createBodyWithID(J, this.bi, c, gid ? BLADE_ID.f : BLADE_ID.p); this.bi.AddBody(f.blade.GetID(), J.EActivation_Activate); J.destroy(c); J.destroy(p); J.destroy(q);
    if (this.idOf) this.idOf.set(f.blade.GetID().GetIndexAndSequenceNumber(), { who: gid ? 'f' : 'p', i: n });
    f.bladeSpec = sword; this.placeBlade(f);
    const fc = new J.FixedConstraintSettings(); fc.mAutoDetectPoint = true;
    f.bladeJoint = fc.Create(f.bodies[hand], f.blade); this.addC(f.bladeJoint, gid ? 'f.b' : 'p.b'); J.destroy(fc);
    f.bladeExt = true; f.bladeOwner = null; this.setBladeGate(f, true, true);  // a new blade: every channel, its owner's bodies too
  }
  // the held sword's attack-phase collision (ProphecySwordAttackCollision, Docs/SwordAttackCollision.md; app.js
  // swordGateStep decides): ext false = its responses all Ignore (other characters, the world, its owner); owner false =
  // no contact with its own bodies. The gripping hand and forearm never touch it either way.
  setBladeGate(o, ext, owner) {
    if (!o || !o.blade) return;
    if (o.bladeExt !== ext) { o.bladeExt = ext; this.bi.SetObjectLayer(o.blade.GetID(), ext ? 1 : BLADE_OFF_LAYER); }
    if (o.bladeOwner === owner) return; o.bladeOwner = owner;
    const n = this.phys.bodies.length, grip = [this.bodyOf('hand_r'), this.bodyOf('lowerarm_r')];
    for (let i = 0; i < n; i++) if (owner && !grip.includes(i)) o.group.EnableCollision(n, i); else o.group.DisableCollision(n, i);
  }
  placeBlade(f = this.foe) {  // the blade capsule on hand_r as the sword sits in the hand (attack.js BLADE: hand_r local, lab rows)
    const hb = f.bodies[this.bodyOf('hand_r')], o = hb.GetPosition(), r = hb.GetRotation(), s = f.bladeSpec;
    const P = [o.GetX(), o.GetY(), o.GetZ()], R = M.quatToMatrix([r.GetX(), r.GetY(), r.GetZ(), r.GetW()]);
    const A = M.add(P, M.tr(s.a, R)), B = M.add(P, M.tr(s.b, R)), t = this.strikerPose({ c: M.lerp3(A, B, 0.5), a: M.safeNormal(M.sub(B, A)) });
    this.tp.Set(...t.p); this.tq.Set(...t.q); this.bi.SetPositionAndRotation(f.blade.GetID(), this.tp, this.tq, this.J.EActivation_Activate);
    // the grip: the sword body in the hand body's frame, as authored (not as deflected later): SetDriveFollower's BodyToParent
    f.bladeOff = { p: M.lerp3(s.a, s.b, 0.5), q: M.quatNormalize(qmul(qinv([r.GetX(), r.GetY(), r.GetZ(), r.GetW()]), t.q)) };
    const v = hb.GetLinearVelocity(), w = hb.GetAngularVelocity(); this.tw.Set(w.GetX(), w.GetY(), w.GetZ());
    this.bi.SetLinearAndAngularVelocity(f.blade.GetID(), this.v3([v.GetX(), v.GetY(), v.GetZ()]), this.tw);
  }
  // the held sword's own magnetisation (ProphecySwordComponent FinishJoltGrip -> SetDriveFollower; ProphecyJolt
  // DriveFollowers): each step the sword body gets a copy of its hand's servo target, shifted by the grip (BodyToParent),
  // with the hand's strengths and gravity compensation; with the hand's magnetisation at 0 / 0 it is not driven. The
  // Fixed joint stays. Without it the 1 kg sword hangs on the hand (the anti-jiggle motors then fight it).
  swordFollow(o, T, sl, sa, h) {
    const b = o.blade, off = o.bladeOff; if (!b || !off || globalThis.__noSwordFollow || (sl <= 0 && sa <= 0)) return;
    if (o === this && globalThis.__bladeFollow !== undefined) { sl *= globalThis.__bladeFollow; sa *= globalThis.__bladeFollow; }  // (experiments: tests/hand_vs_sword.cjs)
    const Tb = { p: M.add(T.p, M.tr(off.p, M.quatToMatrix(T.q))), q: M.quatNormalize(qmul(T.q, off.q)) };
    const op = b.GetPosition(), r = b.GetRotation(), X = [op.GetX(), op.GetY(), op.GetZ()], Q = [r.GetX(), r.GetY(), r.GetZ(), r.GetW()];
    let d = qmul(Tb.q, qinv(Q)); if (d[3] < 0) d = d.map((x) => -x);
    const w = M.scale(qlog(d), 1 / h), des = M.scale(M.sub(Tb.p, X), 1 / h);  // the capsule's COM is its origin
    let vA = M.add(des, [0, G * (this.gcNow ?? h), 0]), wA = w;
    if (sl !== 1 || sa !== 1) {
      const cv = b.GetLinearVelocity(), cw = b.GetAngularVelocity(), V0 = [cv.GetX(), cv.GetY(), cv.GetZ()], W0 = [cw.GetX(), cw.GetY(), cw.GetZ()];
      wA = sa > 0 ? M.add(W0, M.scale(M.sub(w, W0), sa)) : W0;
      vA = sl > 0 ? M.add(M.add(V0, M.scale(M.sub(des, V0), sl)), [0, G * (this.gcNow ?? h) * sl, 0]) : V0;
    }
    this.tw.Set(wA[0], wA[1], wA[2]); this.bi.SetLinearAndAngularVelocity(b.GetID(), this.v3(vA), this.tw);
  }
  // the Foe's servo for one substep toward its interpolated pose: the Profile's Always per body (magnetisation, mode),
  // as the player's servo (a game's characters share the profile); Profile off: strength 1, mode 1 (the Unreal setup)
  foeServo(u, h) {
    const f = this.foe; if (!f || f.parked || !f.goal) return;
    const start = f.prev || f.goal, hand = this.bodyOf('hand_r'), A = this.foeAlways(), gc = this.gcNow ?? h;
    const at = (i) => ({ p: M.lerp3(start[i].p, f.goal[i].p, u), q: M.quatSlerp(start[i].q, f.goal[i].q, u) });
    if (!A) {  // (the Unreal setup's attacker, unchanged)
      if (f.blade) this.swordFollow(f, at(hand), 1, 1, h);
      for (const i of f.order) {
        const body = f.bodies[i], o = body.GetPosition(), r = body.GetRotation();
        const X = [o.GetX(), o.GetY(), o.GetZ()], Q = [r.GetX(), r.GetY(), r.GetZ(), r.GetW()], T = at(i);
        let d = qmul(T.q, qinv(Q)); if (d[3] < 0) d = d.map((x) => -x);
        const w = M.scale(qlog(d), 1 / h), v = M.add(M.add(M.scale(M.sub(T.p, X), 1 / h), [0, G * gc, 0]), M.cross(w, qrot(Q, f.com[i])));
        const motor = f.armMotors && f.armMotors.get(i);
        if (motor) this.armDrive(motor, body, v, w, 1, 1, Q, h);
        else { this.tw.Set(w[0], w[1], w[2]); this.bi.SetLinearAndAngularVelocity(body.GetID(), this.v3(v), this.tw); }
      }
      return;
    }
    f.end = f.end || []; let handCmd = null;
    for (const i of f.order) {  // (the player's servo, step(), per body)
      const mode = Number.isNaN(A.mode[i]) ? this.mode : A.mode[i], sl = A.lin[i], sa = A.ang[i];
      const body = f.bodies[i], o = body.GetPosition(), r = body.GetRotation();
      const X = [o.GetX(), o.GetY(), o.GetZ()], Q = [r.GetX(), r.GetY(), r.GetZ(), r.GetW()];
      let T = at(i);
      const par = this.parent[i];
      if (mode < 1 && par >= 0 && f.end[par]) {  // the authored local target on the parent's commanded endpoint
        const Pa = at(par), E = f.end[par], inv = qinv(Pa.q), lp = qrot(inv, M.sub(T.p, Pa.p)), lq = qmul(inv, T.q);
        const L = { p: M.add(E.p, qrot(E.q, lp)), q: qmul(E.q, lq) };
        T = { p: M.lerp3(L.p, T.p, mode), q: M.quatNormalize(M.quatSlerp(L.q, T.q, mode)) };
      }
      let d = qmul(T.q, qinv(Q)); if (d[3] < 0) d = d.map((x) => -x);
      const w = M.scale(qlog(d), 1 / h), comW = qrot(Q, f.com[i]);
      const v = M.add(M.add(M.scale(M.sub(T.p, X), 1 / h), [0, G * gc, 0]), M.cross(w, comW));
      let vA = v, wA = w;
      if (sl !== 1 || sa !== 1) {
        const cv = body.GetLinearVelocity(), cw = body.GetAngularVelocity(), V0 = [cv.GetX(), cv.GetY(), cv.GetZ()], W0 = [cw.GetX(), cw.GetY(), cw.GetZ()];
        wA = sa > 0 ? M.add(W0, M.scale(M.sub(w, W0), sa)) : W0;
        vA = sl > 0 ? M.add(M.add(M.add(V0, M.scale(M.sub(M.scale(M.sub(T.p, X), 1 / h), V0), sl)), [0, G * gc * sl, 0]), M.scale(M.cross(wA, comW), sl)) : V0;
      }
      if (i === hand) handCmd = { T, sl, sa };
      const motor = f.armMotors && f.armMotors.get(i);
      if (motor) this.armDrive(motor, body, vA, wA, sl, sa, Q, h);
      else if (sl > 0 || sa > 0) { this.tw.Set(wA[0], wA[1], wA[2]); this.bi.SetLinearAndAngularVelocity(body.GetID(), this.v3(vA), this.tw); }
      const ov = M.sub(M.sub(vA, M.cross(wA, comW)), [0, G * gc * (globalThis.__fullGravityPredict ? 1 : sl), 0]);
      f.end[i] = { p: M.add(X, M.scale(ov, h)), q: M.quatNormalize(qmul(qexp(M.scale(wA, h)), Q)) };
    }
    if (f.blade && handCmd) this.swordFollow(f, handCmd.T, handCmd.sl, handCmd.sa, h);
  }
  foePose(target) {  // the Foe's simulated pose for drawing (as pose())
    const f = this.foe; if (!f || f.parked) return null;
    return this.poseOf(f.bodies, target);
  }
  // ---- strikers: the attacker's attacking bodies as kinematic capsules (lab world: centre, unit axis per tick)
  setStrikers(specs) {
    const J = this.J, key = specs.map((k) => `${k.r.toFixed(4)}:${k.half.toFixed(4)}`).join(',');
    if (this.strikerKey === key) return;
    for (const b of this.strikers || []) { this.bi.RemoveBody(b.GetID()); this.bi.DestroyBody(b.GetID()); }
    this.strikers = specs.map((k, i) => {
      const shape = k.half > 1e-4 ? new J.CapsuleShape(k.half, k.r) : new J.SphereShape(k.r);
      const p = new J.RVec3(1000 + i, -50, 1000), q = new J.Quat(0, 0, 0, 1);
      const c = new J.BodyCreationSettings(shape, p, q, J.EMotionType_Kinematic, 1);
      c.mFriction = 0; c.mRestitution = 0; c.mAllowSleeping = false;
      const b = createBodyWithID(J, this.bi, c, STRIKER_ID0 + i); this.bi.AddBody(b.GetID(), J.EActivation_Activate); J.destroy(c); J.destroy(p); J.destroy(q);
      return b;
    });
    this.strikerKey = key; this.strikerSpecs = specs.map((k) => ({ r: k.r, half: k.half })); this.strikerPath = null;
  }
  strikerPose(t) {  // capsule (centre, axis) -> Jolt pose (capsules lie along local Y)
    const a = t.a, ref = Math.abs(a[2]) < 0.9 ? [0, 0, 1] : [1, 0, 0], d = M.dot(a, ref);
    const z = M.safeNormal(M.sub(ref, M.scale(a, d))), x = M.cross(a, z);
    return { p: t.c, q: M.matrixToQuat([...x, ...a, ...z]) };
  }
  parkStrikers() {
    for (const [i, b] of (this.strikers || []).entries()) {
      this.tp.Set(1000 + i, -50, 1000); this.tq.Set(0, 0, 0, 1);
      this.bi.SetPositionAndRotation(b.GetID(), this.tp, this.tq, this.J.EActivation_DontActivate);
      this.tw.Set(0, 0, 0); this.bi.SetLinearAndAngularVelocity(b.GetID(), this.v3([0, 0, 0]), this.tw);
    }
    this.strikerPath = null;
  }
  sweepStrikers(from, to) {  // from / to: per striker { c, a } at the start and end of the coming frame, or null
    if (!this.strikers) return;
    this.strikerPath = to.map((t, i) => (t && from[i] ? [from[i], t] : null));
    this.strikerPath.forEach((p, i) => {
      if (!p) return;
      const s = this.strikerPose(p[0]); this.tp.Set(...s.p); this.tq.Set(...s.q);
      this.bi.SetPositionAndRotation(this.strikers[i].GetID(), this.tp, this.tq, this.J.EActivation_Activate);
    });
  }
  moveStrikers(u, h) {
    for (const [i, p] of (this.strikerPath || []).entries()) {
      if (!p) continue;
      const a = M.safeNormal(M.lerp3(p[0].a, p[1].a, u)), t = this.strikerPose({ c: M.lerp3(p[0].c, p[1].c, u), a });
      this.tp.Set(...t.p); this.tq.Set(...t.q); this.bi.MoveKinematic(this.strikers[i].GetID(), this.tp, this.tq, h);
    }
  }
  reset(pose) {
    const t = this.targets(pose);
    this.bodies.forEach((b, i) => {
      this.tp.Set(...t[i].p); this.tq.Set(...t[i].q);
      this.bi.SetPositionAndRotation(b.GetID(), this.tp, this.tq, this.J.EActivation_Activate);
      this.tw.Set(0, 0, 0); this.bi.SetLinearAndAngularVelocity(b.GetID(), this.v3([0, 0, 0]), this.tw);
    });
    if (this.blade) this.placeBlade(this);
    this.armHold = 0; this.armApply(this);
    this.prev = t; this.active = true; this.parked = false;
  }
  // advance by dt toward the kinematic pose shown at the end of this frame
  step(pose, dt) {
    if (!this.active || dt <= 0) return 0;
    const t0 = performance.now(), goal = this.targets(pose), start = this.prev || goal;
    if (this.foeContacts) this.foeContacts.clear();
    if (globalThis.__selfContacts) globalThis.__selfContacts.clear();
    const n = Math.max(1, Math.ceil(dt * this.hz - 1e-9)), h = dt / n, g = this.mag, handR = this.bodyOf('hand_r');
    const every = Math.max(1, Math.round(this.hz / (globalThis.__servoHz ?? SERVO_HZ)));  // physics steps per servo update (__servoHz: tests)
    for (let k = 1; k <= n; k++) {
      const u = k / n; let handCmd = null;
      if ((k - 1) % every === 0) {  // the servo: once per block of `every` steps (the 60 Hz frame), toward the target at its end
      const block = Math.min(every, n - k + 1), hS = h * block, uS = (k - 1 + block) / n; this.gcNow = (hS + h) / 2;
      const at = (i) => ({ p: M.lerp3(start[i].p, goal[i].p, uS), q: M.quatSlerp(start[i].q, goal[i].q, uS) });
      for (const i of this.order) {
        const mode = g && !Number.isNaN(g.mode[i]) ? g.mode[i] : this.mode, sl = g ? g.lin[i] : 1, sa = g ? g.ang[i] : 1;
        const body = this.bodies[i], o = body.GetPosition(), r = body.GetRotation();
        const X = [o.GetX(), o.GetY(), o.GetZ()], Q = [r.GetX(), r.GetY(), r.GetZ(), r.GetW()];
        let T = at(i);
        const par = this.parent[i];
        if (mode < 1 && par >= 0 && this.end[par]) {  // the authored local target on the parent's commanded endpoint
          const A = at(par), E = this.end[par], inv = qinv(A.q);
          const lp = qrot(inv, M.sub(T.p, A.p)), lq = qmul(inv, T.q);
          const L = { p: M.add(E.p, qrot(E.q, lp)), q: qmul(E.q, lq) };
          T = { p: M.lerp3(L.p, T.p, mode), q: M.quatNormalize(M.quatSlerp(L.q, T.q, mode)) };
        }
        let d = qmul(T.q, qinv(Q)); if (d[3] < 0) d = d.map((x) => -x);
        const w = M.scale(qlog(d), 1 / hS);
        const comW = qrot(Q, this.com[i]);
        const v = M.add(M.add(M.scale(M.sub(T.p, X), 1 / hS), [0, G * this.gcNow, 0]), M.cross(w, comW));
        let vA = v, wA = w;
        const motor = this.armMotors && this.armMotors.get(i);
        if (sl !== 1 || sa !== 1) {  // CalculateRewrite at strength < 1; a channel at strength 0 keeps its velocity
          const cv = body.GetLinearVelocity(), cw = body.GetAngularVelocity(), V0 = [cv.GetX(), cv.GetY(), cv.GetZ()], W0 = [cw.GetX(), cw.GetY(), cw.GetZ()];
          // W += s (desired - W); V (at the COM) += s (desired origin velocity - V), + s g h, + s (W x COM offset) with the
          // blended W (Unreal's order: at strength 1 this equals v above)
          wA = sa > 0 ? M.add(W0, M.scale(M.sub(w, W0), sa)) : W0;
          vA = sl > 0 ? M.add(M.add(M.add(V0, M.scale(M.sub(M.scale(M.sub(T.p, X), 1 / hS), V0), sl)), [0, G * this.gcNow * sl, 0]), M.scale(M.cross(wA, comW), sl)) : V0;
        }
        if (i === handR) handCmd = { T, sl, sa };  // the sword's follower target (after the mode blend)
        if (motor) this.armDrive(motor, body, vA, wA, sl, sa, Q, hS);  // the arm anti-jiggle motor carries the rewrite
        else if (sl > 0 || sa > 0) { this.tw.Set(wA[0], wA[1], wA[2]); this.bi.SetLinearAndAngularVelocity(body.GetID(), this.v3(vA), this.tw); }
        // PredictCommandFrame: the commanded origin velocity (without the gravity cancellation) and end rotation
        // PredictCommandFrame: the child servos cancel their own gravity, so the parent's endpoint drops the gravity
        // compensation at its own strength (Unreal: GravityCompensation x H x LinearStrength)
        const ov = M.sub(M.sub(vA, M.cross(wA, comW)), [0, G * this.gcNow * (globalThis.__fullGravityPredict ? 1 : sl), 0]);
        this.end[i] = { p: M.add(X, M.scale(ov, hS)), q: M.quatNormalize(qmul(qexp(M.scale(wA, hS)), Q)) };
      }
      if (this.blade && handCmd) this.swordFollow(this, handCmd.T, handCmd.sl, handCmd.sa, hS);
      this.foeServo(uS, hS);
      }
      if (this.strikerPath) this.moveStrikers(u, h);
      this.magAdvance(h);
      if (this.cyl) this.driveBar(this.cylFrom + (this.cylTo - this.cylFrom) * u, h);  // the cylinder reaches this substep's yaw over h
      this.world.Step(h, 1);
    }
    // the contacts in a fixed order (player body, then attacker body): Jolt calls back in its broadphase's pair order,
    // which depends on the world's history (not in its saved state), so a restored world can call back in another order
    if (this.foeContacts && this.foeContacts.size > 1) {
      const L = [...this.foeContacts].sort((x, y) => x[1].p - y[1].p || x[1].f - y[1].f); this.foeContacts.clear();
      for (const [k, v] of L) this.foeContacts.set(k, v);
    }
    this.armTick(this); this.armTick(this.foe);  // the timed disables count world (game) ticks: once per frame
    this.prev = goal;
    if (this.foe && this.foe.goal) this.foe.prev = this.foe.goal;
    return performance.now() - t0;
  }
  // diagnostics: joint anchor separation (m) and per-body distance to the target (m)
  errors(pose) {
    const t = this.targets(pose), st = this.bodies.map((b) => { const o = b.GetPosition(), r = b.GetRotation(); return { p: [o.GetX(), o.GetY(), o.GetZ()], q: [r.GetX(), r.GetY(), r.GetZ(), r.GetW()] }; });
    const anchor = this.phys.joints.map((j) => M.len(M.sub(M.add(st[j.parent].p, qrot(st[j.parent].q, j.parentFrame.p)), M.add(st[j.child].p, qrot(st[j.child].q, j.childFrame.p)))));
    const track = st.map((s, i) => M.len(M.sub(s.p, t[i].p)));
    const turn = st.map((s, i) => { let d = qmul(t[i].q, qinv(s.q)); return M.len(qlog(d)); });
    return { anchor, track, turn };
  }
  // simulated pose for drawing: physical bones from their bodies, the toes on the simulated feet as in the target
  pose(target) { return this.poseOf(this.bodies, target); }
  poseOf(bodies, target) {
    const P = target.P.slice(), R = target.R.slice();
    bodies.forEach((b, i) => {
      const bone = this.phys.bodies[i].bone, o = b.GetPosition(), r = b.GetRotation();
      P[bone] = [o.GetX(), o.GetY(), o.GetZ()]; R[bone] = M.quatToMatrix([r.GetX(), r.GetY(), r.GetZ(), r.GetW()]);
    });
    for (const l of this.rig.limbs) {
      const Rf = target.R[l.end], local = M.mul(target.R[l.toe], M.transpose(Rf)), off = M.tr(M.sub(target.P[l.toe], target.P[l.end]), M.transpose(Rf));
      R[l.toe] = M.mul(local, R[l.end]); P[l.toe] = M.add(P[l.end], M.tr(off, R[l.end]));
    }
    return { P, R };
  }
}
registerClasses(Sim);
