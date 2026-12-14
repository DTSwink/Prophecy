// Sim mode: the game's physical character in Jolt (the game's own Jolt: js/jolt.js), driven by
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
//   step:   240 Hz (SIM_RATES, Sim.setHz; 60 Hz = the game's StepTiming today): a frame is split into
//           ceil(dt * hz) equal steps. The lab is frame-locked (GENERAL_WORKFLOW.md), so a frame is 1/60 s of game
//           time: 4 steps at 240 Hz, 1 at 60 Hz (fewer, shorter ones at slow-motion speeds).
// A lab can set sim.hook = { pre(h), post(h), teleport() }: called around every physics step, and before the character's
// bodies are moved by reset or park (lab/throw:
// js/pierce.js, its contact decisions and cut joints).
// Every moving body is Discrete (Unreal's character admission requires discrete bodies; no LinearCast / CCD).
// The scene's floor, incline (ramp and top) and wall are static bodies. The character is frictionless and without
// restitution, like the game's PhysicalMesh (material bouncelessAndFrictionless, Min combine).
import * as M from './math.js';
import { SHAPES } from './scene.js';
import { loadJolt } from './jolt.js';

// Physics rate (steps per second of game time; a frame's 1/60 s is split evenly): 240 Hz, the one shared world every
// lab runs (characters and robots alike; the user's decision, 2026-11-11). 60 Hz = one step per frame, today's Unreal
// (testNN), only to compare with it (Options > Main > Physics rate).
export const SIM_RATES = [240, 60];
const G = 9.81;
const qmul = M.quatMul, qrot = M.quatRotate;
const qinv = (q) => [-q[0], -q[1], -q[2], q[3]];
const qexp = (v) => { const a = M.len(v); if (a < 1e-12) return [0, 0, 0, 1]; const s = Math.sin(a / 2) / a; return [v[0] * s, v[1] * s, v[2] * s, Math.cos(a / 2)]; };
const qlog = (q) => { if (q[3] < 0) q = q.map((x) => -x); const s = Math.hypot(q[0], q[1], q[2]); if (s < 1e-12) return [0, 0, 0]; const a = 2 * Math.atan2(s, q[3]); return [q[0] * a / s, q[1] * a / s, q[2] * a / s]; };

// The game's Jolt (js/jolt.js): the page and node load vendor/jolt.mjs, never another build.
export async function createSim(physics, rig) {
  const J = await loadJolt();
  return new Sim(J, physics, rig);
}

class Sim {
  constructor(J, phys, rig) {
    this.J = J; this.phys = phys; this.rig = rig; this.mode = 1; this.hz = globalThis.__simHz ?? SIM_RATES[0];  // (__simHz: tests)
    const settings = new J.JoltSettings(); settings.mMaxWorkerThreads = 0;
    const filter = new J.ObjectLayerPairFilterTable(2); filter.EnableCollision(0, 1); filter.EnableCollision(1, 1);
    const bp = new J.BroadPhaseLayerInterfaceTable(2, 2);
    for (const l of [0, 1]) { const b = new J.BroadPhaseLayer(l); bp.MapObjectToBroadPhaseLayer(l, b); J.destroy(b); }
    settings.mObjectLayerPairFilter = filter; settings.mBroadPhaseLayerInterface = bp;
    settings.mObjectVsBroadPhaseLayerFilter = new J.ObjectVsBroadPhaseLayerFilterTable(bp, 2, filter, 2);
    this.world = new J.JoltInterface(settings); J.destroy(settings);
    this.system = this.world.GetPhysicsSystem(); this.bi = this.system.GetBodyInterface();
    this.tv = new J.Vec3(0, 0, 0); this.tw = new J.Vec3(0, 0, 0); this.tp = new J.RVec3(0, 0, 0); this.tq = new J.Quat(0, 0, 0, 1);
    this.system.SetGravity(this.v3([0, -G, 0]));
    this.statics();
    this.build();
  }
  v3(a) { this.tv.Set(a[0], a[1], a[2]); return this.tv; }
  setHz(hz) { this.hz = hz; }  // physics steps per second of game time
  // ---- the scene
  statics() {
    const J = this.J, add = (center, half, q = [0, 0, 0, 1]) => {
      const shape = new J.BoxShape(new J.Vec3(...half), 0.02), p = new J.RVec3(...center), r = new J.Quat(...q);
      const c = new J.BodyCreationSettings(shape, p, r, J.EMotionType_Static, 0); c.mFriction = 0.7;
      const b = this.bi.CreateBody(c); this.bi.AddBody(b.GetID(), J.EActivation_DontActivate); J.destroy(c); J.destroy(p); J.destroy(r);
    };
    add([0, -0.5, 0], [200, 0.5, 200]);  // floor
    const s = SHAPES.incline, a = s.angleDeg * Math.PI / 180, len = (s.z1 - s.z0) / Math.cos(a), h = (s.z1 - s.z0) * Math.tan(a);
    // ramp: a slab whose top face is the slope (it reaches below the floor and under the top block)
    const dir = [0, Math.sin(a), Math.cos(a)], n = [0, Math.cos(a), -Math.sin(a)], ext = 0.6;  // reaches 0.6 m below the floor at its low end
    const mid = M.sub([(s.x0 + s.x1) / 2, h / 2, (s.z0 + s.z1) / 2], M.scale(dir, ext / 2));
    add(M.sub(mid, M.scale(n, 0.5)), [(s.x1 - s.x0) / 2, 0.5, (len + ext) / 2], [-Math.sin(a / 2), 0, 0, Math.cos(a / 2)]);
    add([(s.x0 + s.x1) / 2, h / 2, s.z1 + s.topDepth / 2], [(s.x1 - s.x0) / 2, h / 2, s.topDepth / 2]);
    const w = SHAPES.wall;
    add([(w.x0 + w.x1) / 2, w.height / 2, w.z + w.thickness / 2], [(w.x1 - w.x0) / 2, w.height / 2, w.thickness / 2]);
  }
  // ---- the character (bodies created at the bind-free pose given to reset; built once at the origin)
  build() {
    const J = this.J, ph = this.phys, n = ph.bodies.length;
    const group = new J.GroupFilterTable(n);
    for (const [a, b] of ph.disabledPairs) group.DisableCollision(a, b);
    for (const j of ph.joints) group.DisableCollision(j.child, j.parent);
    this.bodies = []; this.com = [];
    const toY = [Math.SQRT1_2, 0, 0, Math.SQRT1_2];  // Jolt capsules are along Y, Unreal's along Z: +90° about X
    ph.bodies.forEach((b, i) => {
      const s = b.shapes[0];
      const inner = s.kind === 'capsule' ? new J.CapsuleShapeSettings(s.halfLength, s.radius)
        : s.kind === 'box' ? new J.BoxShapeSettings(new J.Vec3(...s.half), Math.min(0.01, ...s.half) * 0.5) : new J.SphereShapeSettings(s.radius);
      const q = s.kind === 'capsule' ? qmul(s.q, toY) : s.q;
      const off = new J.Vec3(...s.p), rq = new J.Quat(...q), rts = new J.RotatedTranslatedShapeSettings(off, rq, inner);
      const shape = rts.Create().Get();
      const p = new J.RVec3(0, 1, 0), r = new J.Quat(0, 0, 0, 1);
      const c = new J.BodyCreationSettings(shape, p, r, J.EMotionType_Dynamic, 1);
      c.mOverrideMassProperties = J.EOverrideMassProperties_CalculateInertia; c.mMassPropertiesOverride.mMass = b.mass;
      c.mAllowSleeping = false; c.mFriction = 0; c.mRestitution = 0;  // the game's PhysicalMesh material: bouncelessAndFrictionless (Min combine) c.mLinearDamping = 0; c.mAngularDamping = 0;
      c.mMaxAngularVelocity = 3600 * Math.PI / 180;  // Unreal's default body cap
      c.mMotionQuality = J.EMotionQuality_Discrete;
      c.mCollisionGroup.SetGroupFilter(group); c.mCollisionGroup.SetGroupID(0); c.mCollisionGroup.SetSubGroupID(i);
      const body = this.bi.CreateBody(c); this.bi.AddBody(body.GetID(), J.EActivation_Activate);
      this.bodies.push(body);
      const cm = body.GetCenterOfMassPosition(), o = body.GetPosition();
      this.com.push([cm.GetX() - o.GetX(), cm.GetY() - o.GetY(), cm.GetZ() - o.GetZ()]);  // body local (identity rotation here)
      for (const x of [c, p, r, off, rq]) J.destroy(x);
    });
    const A = J.SixDOFConstraintSettings_EAxis_RotationX, axes = [A, J.SixDOFConstraintSettings_EAxis_RotationY, J.SixDOFConstraintSettings_EAxis_RotationZ];
    const T = [J.SixDOFConstraintSettings_EAxis_TranslationX, J.SixDOFConstraintSettings_EAxis_TranslationY, J.SixDOFConstraintSettings_EAxis_TranslationZ];
    this.joints = ph.joints.map((jt) => {
      const c = new J.SixDOFConstraintSettings();
      c.mSpace = J.EConstraintSpace_LocalToBodyCOM; c.mSwingType = J.ESwingType_Cone;
      const set = (f, com, pos, ax, ay) => {
        c[pos] = new J.RVec3(...M.sub(f.p, com)); c[ax] = new J.Vec3(...qrot(f.q, [1, 0, 0])); c[ay] = new J.Vec3(...qrot(f.q, [0, 1, 0]));
      };
      set(jt.parentFrame, this.com[jt.parent], 'mPosition1', 'mAxisX1', 'mAxisY1');  // body 1: parent (Unreal Body2)
      set(jt.childFrame, this.com[jt.child], 'mPosition2', 'mAxisX2', 'mAxisY2');
      for (let k = 0; k < 3; k++) { if (jt.linear[k] === 0) c.MakeFreeAxis(T[k]); else c.MakeFixedAxis(T[k]); }
      for (let k = 0; k < 3; k++) {
        const mode = jt.modes[k], deg = jt.limitsDeg[k];
        if (mode === 2 || (mode === 1 && deg === 0)) c.MakeFixedAxis(axes[k]);
        else if (mode === 0 || deg >= 180) c.MakeFreeAxis(axes[k]);
        else c.SetLimitedAxis(axes[k], -deg * Math.PI / 180, deg * Math.PI / 180);
      }
      const joint = c.Create(this.bodies[jt.parent], this.bodies[jt.child]);
      this.system.AddConstraint(joint); J.destroy(c);
      return joint;
    });
    // parents first (the local mode carries children with their parent's commanded endpoint)
    this.parent = new Array(n).fill(-1);
    for (const jt of ph.joints) this.parent[jt.child] = jt.parent;
    const depth = (i) => (this.parent[i] < 0 ? 0 : 1 + depth(this.parent[i]));
    this.order = [...Array(n).keys()].sort((a, b) => depth(a) - depth(b));
    this.end = new Array(n); this.prev = null; this.active = false;
  }
  // ---- thrown cubes (B in the lab): free dynamic boxes in the same world. In sim mode they hit the physical
  // character through Jolt's own contacts; with sim mode off the character's bodies are parked out of the world
  // (park) and stepFree flies the cubes against the scene alone. How a character reacts is up to each lab. A few at a
  // time; the oldest goes when a new one is thrown, all go with clearCubes (the lab's reset).
  throwCube(from, vel, mass = 20, size = 0.3) {
    const J = this.J; this.cubes = this.cubes || [];
    if (this.cubes.length >= 6) this.removeCube(this.cubes[0]);
    const h = size / 2, shape = new J.BoxShape(new J.Vec3(h, h, h), 0.01), p = new J.RVec3(...from), r = new J.Quat(0, 0, 0, 1);
    const c = new J.BodyCreationSettings(shape, p, r, J.EMotionType_Dynamic, 1);
    c.mOverrideMassProperties = J.EOverrideMassProperties_CalculateInertia; c.mMassPropertiesOverride.mMass = mass;
    c.mFriction = 0.5; c.mRestitution = 0.1; c.mMotionQuality = J.EMotionQuality_Discrete; c.mAllowSleeping = true;
    const body = this.bi.CreateBody(c); this.bi.AddBody(body.GetID(), J.EActivation_Activate);
    this.tw.Set(0, 0, 0); this.bi.SetLinearAndAngularVelocity(body.GetID(), this.v3(vel), this.tw);
    for (const x of [c, p, r]) J.destroy(x);
    const cube = { body, size, mass, v0: Math.hypot(...vel), hit: null }; this.cubes.push(cube);
    return cube;
  }
  removeCube(cube) {
    this.bi.RemoveBody(cube.body.GetID()); this.bi.DestroyBody(cube.body.GetID());
    this.cubes = this.cubes.filter((c) => c !== cube);
  }
  // sim mode off: the character's bodies far below the scene and asleep, so free cubes meet nothing of it
  park() {
    if (this.parked) return;
    this.hook?.teleport?.();
    this.bodies.forEach((b, i) => {
      this.tp.Set(i, -1000, 0); this.tq.Set(0, 0, 0, 1);
      this.bi.SetPositionAndRotation(b.GetID(), this.tp, this.tq, this.J.EActivation_DontActivate);
      this.tw.Set(0, 0, 0); this.bi.SetLinearAndAngularVelocity(b.GetID(), this.v3([0, 0, 0]), this.tw); this.bi.DeactivateBody(b.GetID());
    });
    this.parked = true; this.active = false; this.prev = null;
  }
  // the world without the character's servo (sim mode off): the cubes fly, the parked character sleeps
  stepFree(dt) {
    if (dt <= 0) return;
    const n = Math.max(1, Math.ceil(dt * this.hz - 1e-9));
    for (let k = 0; k < n; k++) { this.hook?.pre(dt / n); this.world.Step(dt / n, 1); this.hook?.post(dt / n); }
  }
  clearCubes() { for (const c of [...(this.cubes || [])]) this.removeCube(c); }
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
  reset(pose) {
    this.hook?.teleport?.();
    const t = this.targets(pose);
    this.bodies.forEach((b, i) => {
      this.tp.Set(...t[i].p); this.tq.Set(...t[i].q);
      this.bi.SetPositionAndRotation(b.GetID(), this.tp, this.tq, this.J.EActivation_Activate);
      this.tw.Set(0, 0, 0); this.bi.SetLinearAndAngularVelocity(b.GetID(), this.v3([0, 0, 0]), this.tw);
    });
    this.prev = t; this.active = true; this.parked = false;
  }
  // advance by dt toward the kinematic pose shown at the end of this frame
  step(pose, dt) {
    if (!this.active || dt <= 0) return 0;
    const t0 = performance.now(), goal = this.targets(pose), start = this.prev || goal;
    const n = Math.max(1, Math.ceil(dt * this.hz - 1e-9)), h = dt / n, mode = this.mode;
    for (let k = 1; k <= n; k++) {
      const u = k / n;
      const at = (i) => ({ p: M.lerp3(start[i].p, goal[i].p, u), q: M.quatSlerp(start[i].q, goal[i].q, u) });
      for (const i of this.order) {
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
        const w = M.scale(qlog(d), 1 / h);
        const comW = qrot(Q, this.com[i]);
        const v = M.add(M.add(M.scale(M.sub(T.p, X), 1 / h), [0, G * h, 0]), M.cross(w, comW));
        this.tw.Set(w[0], w[1], w[2]); this.bi.SetLinearAndAngularVelocity(body.GetID(), this.v3(v), this.tw);
        // PredictCommandFrame: the commanded origin velocity (without the gravity cancellation) and end rotation
        const ov = M.sub(M.sub(v, M.cross(w, comW)), [0, G * h, 0]);
        this.end[i] = { p: M.add(X, M.scale(ov, h)), q: M.quatNormalize(qmul(qexp(M.scale(w, h)), Q)) };
      }
      this.hook?.pre(h); this.world.Step(h, 1); this.hook?.post(h);
    }
    this.prev = goal;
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
  pose(target) {
    const P = target.P.slice(), R = target.R.slice();
    this.bodies.forEach((b, i) => {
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
