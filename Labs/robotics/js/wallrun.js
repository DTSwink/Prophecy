// Wall run, realtime and closed form. The NN keeps running on its own flat ground; the wall is that ground bent up
// at the wall's foot (the floor and the wall "unfolded" into one plane, the Foot IK lab's surface frame):
//   ground -> wall:  running at the wall, the root is handed to a controller that keeps the NN's speed but lets
//                    gravity act on it with the Foot IK lab's root model (bounded foot thrust whose vertical part
//                    is mostly removed on a wall: fullGravity 70% at 80°+, the user's tuning), and feeds the NN
//                    the matching future window. The body follows the surface through a rounded corner (no snap),
//                    the torso leans back toward upright, the legs are placed on the real floor/wall by the slope
//                    IK solved in the body's surface frame.
//   wall -> slide:   at the top of the run the NN pose is held and the body slides down the wall with friction,
//                    turning further back toward upright, feet kept on the wall by the same IK.
//   slide -> ground: close to the floor the NN takes over again where the body is, facing the wall, crossfaded.
import * as M from './math.js';
import { SHAPES } from './scene.js';
import { SlopeIK } from './footik.js';
import { SlidePose } from './wallslide.js';

const G = 9.81, UPPER = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16];
const smooth = (a, b, x) => { const t = M.clamp((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t); };

export class WallRun {
  constructor(rig, geo) {
    this.rig = rig; this.ik = new SlopeIK(rig, geo);
    const w = SHAPES.wall || { x0: 0, x1: 0, z: 1e6, thickness: 0, height: 4 };  // lab/robotics: no wall (app.js keeps the wall run off)
    Object.assign(this, {
      x0: w.x0, x1: w.x1, face: w.z, top: w.height,
      R: 0.6,            // corner radius of the body's path from floor to wall (m)
      // root dynamics of the Foot IK lab (createRootMotion), with the user's bodyflip wall settings
      thrustGain: 10,    // 1/s: foot drive toward the run speed
      thrustCap: 18,     // m/s² on steep surfaces (28 below ~63°)
      gravityFrom: 80,   // deg: from this surface angle gravity is fully active (minGravityIncline)
      fullGravity: 0.7,  // share of the vertical thrust removed there (fullGravity 70%)
      slideAt: 2,        // vertical speed (m/s) at or below which the slide starts (slideSpeed -2: before the apex)
      minSpeed: 3.0,     // run speed toward the wall needed to start (m/s)
      maxAngle: 40,      // approach angle to the wall normal (deg)
      upright: 0.45,     // how much of the surface tilt the torso takes back toward upright
      slideTilt: 0.6,    // body frame tilt during the slide (share of the wall's 90°)
      slideFriction: 0,  // share of gravity friction removes while sliding (the lab: free fall, friction only on the contacts)
      landAbsorb: 0.35,  // m: the landing stops the fall over this distance (knees)
      maxTilt: 0.72,     // body frame tilt on the wall (share of 90°); the legs reach the rest
      tiltHz: 4,         // body tilt follows the surface through this spring
      landHeight: 0.45,  // slide root height where the landing starts
      blendTime: 0.3,
    });
    this.slide = new SlidePose(rig, geo, this.face, this.top); this.entryIK = new SlopeIK(rig, geo); this.heldCache = null; this.lastWall = null;
  }
  // In medias res (js/medias.js): the two foot IKs and the last wall pose (the run's own state is the agent's ctl)
  getState() { return { ik: this.ik.getState(), entryIK: this.entryIK.getState(), lastWall: structuredClone(this.lastWall) }; }
  setState(o) { this.ik.setState(o.ik); this.entryIK.setState(o.entryIK); this.lastWall = structuredClone(o.lastWall); this.heldCache = null; }
  // ---- unfolded surface: NN ground coordinate s along +Z from the start of the rounded corner
  sOf(z) { return z - (this.face - this.R); }
  arc() { return Math.PI * this.R / 2; }
  // surface point (world, at x = 0) and tilt (0 floor .. pi/2 wall) of the body path at s
  surf(s) {
    const R = this.R, f = this.face;
    if (s <= 0) return { p: [0, 0, f - R + s], phi: 0 };
    if (s <= this.arc()) { const a = s / R; return { p: [0, R - R * Math.cos(a), f - R + R * Math.sin(a)], phi: a }; }
    return { p: [0, R + s - this.arc(), f], phi: Math.PI / 2 };
  }
  // ---- root controller (Agent.rootCtl)
  owns(a) { return !!(a.ctl && a.ctl.mode === 'wall'); }
  // acceleration along +Z (up the unfolded wall): tangential gravity plus the feet's bounded drive toward the run
  // speed. Below the gravity angle the drive also cancels gravity (the run holds its speed); on the wall most of its
  // vertical part is removed, so the run up decelerates almost ballistically.
  accel(z, vz, cmd) {
    const phi = this.surf(this.sOf(z)).phi, sn = Math.sin(phi), deg = phi * 180 / Math.PI;
    const active = smooth(this.gravityFrom - 10, this.gravityFrom, deg), gT = -G * sn;
    const cap = Math.cos(phi) < 0.45 ? this.thrustCap : 28;
    const drive = M.clamp(this.thrustGain * (cmd - vz) - (1 - active) * gT, -cap, cap);
    return gT + drive * (1 - this.fullGravity * active * sn * sn);
  }
  integrate(st, dt) {
    for (let t = dt; t > 1e-9; t -= 1 / 120) {  // the lab's 120 Hz
      const h = Math.min(t, 1 / 120);
      st.vz += this.accel(st.z, st.vz, st.cmd) * h; st.vx *= Math.exp(-0.8 * h);
      st.x += st.vx * h; st.z += st.vz * h;
    }
  }
  future(a, dt) {
    const st = { x: a.mover.position.x, z: a.mover.position.z, vx: a.mover.velocity.x, vz: a.mover.velocity.z, cmd: a.ctl.cmd }, out = [];
    for (let i = 0; i < 8; i++) { this.integrate(st, dt); out.push({ x: st.x, z: st.z, yaw: a.mover.yaw }); }
    return out;
  }
  advance(a, dt) {
    const m = a.mover, st = { x: m.position.x, z: m.position.z, vx: m.velocity.x, vz: m.velocity.z, cmd: a.ctl.cmd };
    this.integrate(st, dt);
    m.distance += Math.hypot(st.x - m.position.x, st.z - m.position.z);
    m.position.x = st.x; m.position.z = st.z; m.velocity.x = st.vx; m.velocity.z = st.vz;
    m.previous_yaw = m.yaw; m.response = 0;
  }
  // ---- per NN step (before Agent.step). Returns false when the NN must not step (slide).
  preStep(a, input, dt) {
    const c = a.ctl || (a.ctl = { mode: 'ground', t: 0 });
    c.t += dt; c.cut = false;
    const m = a.mover, x = m.position.x, s = this.sOf(m.position.z), v = m.velocity, sp = Math.hypot(v.x, v.z);
    if (c.mode === 'land') {  // the held slide pose keeps moving while it hands over: knees absorb the landing
      this.slide.mark(c); c.hPrev = c.h; c.vh = Math.min(0, c.vh + (c.vLand * c.vLand / (2 * this.landAbsorb)) * dt); c.h += c.vh * dt;
      this.slide.advance(c, dt);
      if (c.t > this.blendTime) c.mode = 'ground';
    }
    if (c.mode === 'ground' || c.mode === 'land') {
      const toward = v.z / Math.max(sp, 1e-6), push = input ? input.z : 0;
      if (a.intent.mode === 1 && sp > this.minSpeed && toward > Math.cos(this.maxAngle * Math.PI / 180) && push > 0.3 &&
        x > this.x0 + 0.3 && x < this.x1 - 0.3 && s > -0.9 && s < 0.2) {
        Object.assign(c, { mode: 'wall', t: 0, entry: [x, m.position.z], cut: true, tilt: 0, tiltPrev: 0, tiltV: 0, cmd: v.z });
        this.lastWall = null;
        a.intent.orientation_yaw = m.yaw;
      }
      return true;
    }
    if (c.mode === 'wall') {
      a.intent.orientation_yaw = m.yaw;
      // body tilt: follows the surface under the root (after this step's move), capped, through a spring
      const ahead = this.sOf(m.position.z + m.velocity.z * dt);
      this.tiltSpring(c, Math.min(this.surf(ahead).phi, this.maxTilt * Math.PI / 2), dt);
      const sf = this.surf(s), vUp = v.z * Math.sin(sf.phi);
      if ((sf.phi * 180 / Math.PI >= this.gravityFrom && vUp <= this.slideAt) || v.z < 0.3 || sf.p[1] > this.top - 1.6) this.startSlide(a);
      else return true;
    }
    if (c.mode === 'slide') {  // the NN is held, the root slides down the wall, the slide pose takes over
      this.slide.mark(c); c.hPrev = c.h;
      c.vh -= G * (1 - this.slideFriction) * dt; c.h += c.vh * dt;
      this.tiltSpring(c, this.slideTilt * Math.PI / 2, dt);
      this.slide.advance(c, dt);
      if (c.h <= this.landHeight) this.land(a);
      return false;
    }
    return true;
  }
  tiltSpring(c, target, dt) {
    c.tiltPrev = c.tilt;
    const w0 = 2 * Math.PI * this.tiltHz;
    for (let t = dt; t > 1e-9; t -= 1 / 240) {
      const h = Math.min(t, 1 / 240);
      c.tiltV += (w0 * w0 * (target - c.tilt) - 2 * w0 * c.tiltV) * h; c.tilt += c.tiltV * h;
    }
  }
  // On the ground the wall is solid for the root (a 35 cm capsule): the mover is pushed back out and loses its
  // speed into the wall, like the game's capsule against a wall.
  collide(a, radius = 0.35) {
    if (!SHAPES.wall) return;  // lab/robotics: no wall
    const m = a.mover, x = m.position.x, z = m.position.z, back = this.face + SHAPES.wall.thickness;
    if (x < this.x0 - radius || x > this.x1 + radius || z < this.face - radius || z > back + radius) return;
    const toFront = z - (this.face - radius), toBack = back + radius - z;
    const toLeft = x - (this.x0 - radius), toRight = this.x1 + radius - x, d = Math.min(toFront, toBack, toLeft, toRight);
    if (d === toFront) { m.position.z = this.face - radius; m.velocity.z = Math.min(0, m.velocity.z); }
    else if (d === toBack) { m.position.z = back + radius; m.velocity.z = Math.max(0, m.velocity.z); }
    else if (d === toLeft) { m.position.x = this.x0 - radius; m.velocity.x = Math.min(0, m.velocity.x); }
    else { m.position.x = this.x1 + radius; m.velocity.x = Math.max(0, m.velocity.x); }
    a.curRoot = [m.position.x, a.curRoot[1], m.position.z];
  }
  startSlide(a) {  // continuous with the last wall frame: same root point, tilt and IK state
    const c = a.ctl, root = a.pubRoot, sf = this.surf(this.sOf(root[2]));
    Object.assign(c, { mode: 'slide', t: 0, h: sf.p[1], hPrev: sf.p[1], vh: a.mover.velocity.z * this.surf(this.sOf(a.mover.position.z)).phi / (Math.PI / 2) * Math.sin(this.surf(this.sOf(a.mover.position.z)).phi), x: root[0],
      held: { pub: Array.from(a.pub), uPub: Array.from(a.uPub), root: [...root], yaw: a.pubYaw, toe: [a.pub[24], a.pub[40]], pin: [...a.pin], sword: !!a.opts.sword } });
    const nn = this.heldPose(c);
    this.slide.begin(c, nn, this.relOf(nn, c.held.root), c.tilt, Math.abs(c.vh));
    // the entry pose (what the wall run shows at this moment), carried down with the root during the entry blend,
    // like the lab; computed once here so it is part of the recorded state
    // (the last wall frame drawn, so the slide continues exactly from the screen; recomputed only if none was drawn)
    const shown = this.lastWall, e = shown || { ...this.heldSlide(c, nn, c.h, c.tilt, 0, true, this.entryIK), h: c.h };
    c.sl.start = { h: e.h, P: e.P.flat(), R: e.R.flat() };
    this.lastWall = null;
  }
  heldPose(c) {  // the held NN pose (constant during a slide: cached)
    const held = c.held, key = held.root.join() + held.yaw + held.pub[0] + held.pub[3] + held.uPub[0];
    if (this.heldCache && this.heldCache.key === key) return this.heldCache.pose;
    const lower = Float64Array.from(held.pub), upper = Float64Array.from(held.uPub);
    const pose = this.rig.toWorld(this.rig.decode(lower, upper, { calf: true, calfLeeway: 0.02 }), held.root, held.yaw);
    this.heldCache = { key, pose };
    return pose;
  }
  relOf(nn, root) { return { P: nn.P.map((p) => [p[0] - root[0], p[1] - root[1], p[2] - root[2]]), R: nn.R }; }
  land(a) {
    const c = a.ctl, z = this.face - 0.45;
    // the NN resumes where the body is: root on the floor below the slide, facing the wall, at rest
    a.curRoot = [c.x, 0, z]; a.prevRoot = [c.x, 0, z]; a.pubRoot = [c.x, 0, z]; a.prevPubRoot = [c.x, 0, z];
    a.mover.position = { x: c.x, z }; a.mover.velocity = { x: 0, z: 0 };
    a.intent.speed_amplitude = 0;
    c.mode = 'land'; c.t = 0; c.cut = true; c.vLand = c.vh;
  }
  // ---- frame: NN pose (unfolded ground space) -> world
  mapRigid(pose, origin, phi, at) {  // pose relative to origin, rotated by phi about X, placed at surface point at
    const Rm = [1, 0, 0, 0, Math.cos(phi), -Math.sin(phi), 0, Math.sin(phi), Math.cos(phi)];
    return { P: pose.P.map((p) => M.add(at, M.tr(M.sub(p, origin), Rm))), R: pose.R.map((r) => M.mul(r, Rm)) };
  }
  // terrain height in the body's surface frame (tilt phi, origin at surface point at): first floor/wall hit
  // along the frame's up axis from (x, z)
  frameHeight(phi, at) {
    const c = Math.cos(phi), s = Math.sin(phi), up = [0, c, -s];
    return (x, z) => {
      const base = [at[0] + x, at[1] + z * s, at[2] + z * c];
      let hf = -10, hw = -10;
      if (up[1] > 1e-4) { const t = -base[1] / up[1], hz = base[2] + t * up[2]; if (hz <= this.face + 1e-6 || base[0] < this.x0 || base[0] > this.x1) hf = t; }
      if (up[2] < -1e-4 && base[0] >= this.x0 && base[0] <= this.x1) { const t = (this.face - base[2]) / up[2], hy = base[1] + t * up[1]; if (hy >= -1e-6 && hy <= this.top) hw = t; }
      // the corner is rounded for the feet (soft maximum, at most 3.5 cm above either plane right in the corner),
      // so a foot arriving at the wall meets a continuous surface instead of a step in its terrain
      if (hf > -10 && hw > -10) { const m = Math.max(hf, hw), k = 0.05; return m + k * Math.log(Math.exp((hf - m) / k) + Math.exp((hw - m) / k)); }
      return Math.max(hf, hw);
    };
  }
  uprightUpper(P, R, angle) {  // torso back toward world up, about the lateral (X) axis through spine_01
    if (Math.abs(angle) < 1e-6) return;
    const Q = M.axisAngleMatrix([1, 0, 0], angle), pivot = P[1];
    for (const b of UPPER) { P[b] = M.add(pivot, M.tr(M.sub(P[b], pivot), Q)); R[b] = M.mul(R[b], Q); }
  }
  // pose: interpolated NN world pose (unfolded); snap: the recorded agent state; returns the world pose or null
  render(pose, snap, alpha, dt, cut, toe, pin, fwd) {
    const c = snap.ctl;
    if (!c || c.mode === 'ground') return null;
    const cutAll = cut || c.cut;
    if (c.mode === 'wall') {
      const root = M.lerp3(snap.prevPubRoot, snap.pubRoot, alpha), sf = this.surf(this.sOf(root[2]));
      const tilt = c.tiltPrev + (c.tilt - c.tiltPrev) * alpha, at = [root[0], sf.p[1], sf.p[2]];
      const rel = { P: pose.P.map((p) => [p[0] - root[0], p[1] - root[1], p[2] - root[2]]), R: pose.R };
      const solved = this.ik.solve(rel, toe, 0, this.frameHeight(tilt, at), dt, cutAll, pin, fwd);
      this.uprightUpper(solved.P, solved.R, this.upright * tilt);
      const out = this.mapRigid(solved, [0, 0, 0], tilt, at);
      out.info = solved.info; out.wall = { mode: 'wall', tilt, height: sf.p[1] };
      this.lastWall = { P: out.P, R: out.R, h: sf.p[1] };
      return out;
    }
    if (c.mode === 'slide') return this.slidePose(c, alpha, dt, cutAll);
    return null;
  }
  // after landing, the held slide pose hands over to the NN ground pose
  blendLand(pose, snap, alpha, dt) {
    const c = snap.ctl, t = c.t - (1 - alpha) / 30;
    if (!c.held || t >= this.blendTime) return pose;
    const from = this.slidePose(c, alpha, dt, false), w = smooth(0, this.blendTime, t);
    return { P: pose.P.map((p, i) => M.lerp3(from.P[i], p, w)), R: pose.R.map((r, i) => M.quatToMatrix(M.quatSlerp(M.matrixToQuat(from.R[i]), M.matrixToQuat(r), w))), info: pose.info };
  }
  // the slide: the lab's slide pose (wallslide.js), entered from the held NN pose carried down the wall (that pose
  // is only computed during the entry blend)
  slidePose(c, alpha, dt, cut) {
    const nn = this.heldPose(c), h = c.hPrev + (c.h - c.hPrev) * alpha, tilt = c.tiltPrev + (c.tilt - c.tiltPrev) * alpha;
    if (!c.sl || !c.sl.start) return this.heldSlide(c, nn, h, tilt, dt, cut, this.ik);
    const t = c.sl.prev.t + (c.sl.t - c.sl.prev.t) * alpha, st = c.sl.start;
    let start = null;
    if (t < this.slide.legBlend) {
      start = { P: [], R: [] };
      for (let b = 0; b < 25; b++) { start.P.push([st.P[3 * b], st.P[3 * b + 1] + h - st.h, st.P[3 * b + 2]]); start.R.push(st.R.slice(9 * b, 9 * b + 9)); }
    }
    const out = this.slide.pose(c, alpha, nn, start);
    out.wall = { mode: 'slide', tilt, height: h, pelvisWall: out.info.dist };
    return out;
  }
  heldSlide(c, nn, h, tilt, dt, cut, ik) {  // the held NN pose carried down the wall with the root, feet on it by the slope IK
    const rel = this.relOf(nn, c.held.root);
    const solved = ik.solve(rel, c.held.toe, 0, this.frameHeight(tilt, [c.x, h, this.face]), dt, cut, [1, 1], [0, 0, 1]);
    this.uprightUpper(solved.P, solved.R, Math.min(Math.PI / 2 - tilt, this.upright * tilt + 0.25));
    const out = this.mapRigid(solved, [0, 0, 0], tilt, [c.x, h, this.face]);
    out.info = solved.info; out.wall = { mode: 'slide', tilt, height: h };
    return out;
  }
}
