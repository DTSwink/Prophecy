// lab/robotics: the rotating cylinder. A horizontal bar spinning about a vertical axis through its middle, at a fixed
// height above the floor (SHAPES.cylinder), sweeping through the start. Analytic like the rest of the scene.
//   state  the bar's yaw (rad, unwrapped), advanced once per 30 Hz NN step at `speed` (deg/s, the option; positive =
//          counter-clockwise seen from above). Drawn frames blend the previous and the current step's yaw, like the
//          NN publications, so a replay can draw exactly the yaw that was shown.
//   axis   e(yaw) = (cos yaw, 0, -sin yaw) (three.js rotation.y = yaw turns +X into it); a point at s along the axis
//          moves at s * omega * m(yaw), m = de/dyaw = (-sin yaw, 0, -cos yaw).
//   hit    (lab/robotics) the bar against the character's own colliders, the physics asset shapes the Colliders
//          display draws (contract.body_shapes), feet excluded: each step tests the bar's whole sweep from the
//          previous yaw to the new one in 4 cm steps at its tips (no tunnelling at any speed) against the pose. The
//          bar no longer pushes the NN (the root circle and its kick are gone): a hit hands the character to the
//          physical robot (js/app.js), whose Jolt world has the bar as a kinematic body.
import { SHAPES } from './scene.js';
import * as M from './math.js';
import { capsuleSegment, boxSegment } from './hits.js';
import { registerClasses } from './capture.js';  // (in medias res: its classes rebuilt after a reload)
export { limbShapes } from './hits.js';

const D2R = Math.PI / 180;

export class Cylinder {
  constructor(cfg = SHAPES.cylinder) {
    this.cfg = cfg; this.speed = cfg.speedDeg;
    this.reset();
  }
  reset() { this.yaw = this.cfg.yawDeg * D2R; this.prevYaw = this.yaw; }
  get omega() { return this.speed * D2R; }
  // yaw drawn at blend a (0 = the previous step, 1 = this step)
  at(a) { return this.prevYaw + (this.yaw - this.prevYaw) * a; }
  advance(dt) { this.prevYaw = this.yaw; this.yaw += this.omega * dt; }
  // surface speed of the bar at distance r from the pivot (m/s)
  surfaceSpeed(r) { return Math.abs(this.omega) * Math.min(r, this.cfg.halfLength); }

  // The first contact of the bar's sweep from yaw0 to yaw1 with a pose (25 bones, lab world, row matrices), or null:
  // { bone, name, yaw (first yaw touching), free (the last sampled yaw before it), depth (m), s (along the bar from
  // the pivot, m), speed (the bar's surface speed there, m/s) }. shapes: limbShapes(contract).
  hit(pose, shapes, yaw0 = this.prevYaw, yaw1 = this.yaw) {
    const c = this.cfg, n = Math.max(1, Math.ceil(Math.abs(yaw1 - yaw0) * c.halfLength / 0.04));
    const W = shapes.map((sh) => {  // world shape frames (capsule axis = local Z, box axes = rows)
      const R = M.mul(sh.rs, pose.R[sh.bone]), C = M.add(pose.P[sh.bone], M.tr(sh.p, pose.R[sh.bone]));
      return { sh, R, C, ext: sh.kind === 'box' ? Math.hypot(...sh.half) : sh.half + sh.r };
    });
    const ctr = [c.x, c.y, c.z];
    for (let k = 1; k <= n; k++) {
      const y = yaw0 + (yaw1 - yaw0) * k / n, e = [Math.cos(y), 0, -Math.sin(y)];
      let best = null;
      for (const w of W) {
        // cheap reject: the shape's centre against the bar's axis segment
        const s0 = M.clamp(M.dot(M.sub(w.C, ctr), e), -c.halfLength, c.halfLength), axisPt = M.add(ctr, M.scale(e, s0));
        if (M.len(M.sub(w.C, axisPt)) > w.ext + c.radius) continue;
        const d = w.sh.kind === 'box' ? boxSegment(w, ctr, e, c.halfLength) : capsuleSegment(w, ctr, e, c.halfLength);
        const depth = (w.sh.kind === 'box' ? 0 : w.sh.r) + c.radius - d.dist;
        if (depth > 0 && (!best || depth > best.depth)) best = { bone: w.sh.bone, name: w.sh.name, depth, s: d.s };
      }
      if (best) return { ...best, yaw: y, free: yaw0 + (yaw1 - yaw0) * (k - 1) / n, speed: Math.abs(this.omega * best.s) };
    }
    return null;
  }

  // ---- drawing (three.js r128): one mesh, its axis along local X, turned by rotation.y = yaw
  mesh(THREE, scene) {
    const c = this.cfg, g = new THREE.CylinderGeometry(c.radius, c.radius, 2 * c.halfLength, 32, 1);
    g.rotateZ(Math.PI / 2);
    const mesh = new THREE.Mesh(g, new THREE.MeshLambertMaterial({ color: 0xd9822b }));
    mesh.position.set(c.x, c.y, c.z); mesh.castShadow = true; mesh.receiveShadow = true;
    scene.add(mesh); this.view = mesh;
    return mesh;
  }
  draw(yaw) { if (this.view) this.view.rotation.y = yaw; }
  // Jolt transform of the bar (Jolt cylinders are along Y): position and quaternion (x, y, z, w) at yaw
  pose(yaw) {
    const c = this.cfg, h = yaw / 2, z = Math.SQRT1_2;
    // yaw about +Y after +90° about +Z (Y -> -X, then -X -> -e(yaw): the same line)
    const a = [0, Math.sin(h), 0, Math.cos(h)], b = [0, 0, z, z];
    const q = [a[3] * b[0] + a[0] * b[3] + a[1] * b[2] - a[2] * b[1], a[3] * b[1] - a[0] * b[2] + a[1] * b[3] + a[2] * b[0],
      a[3] * b[2] + a[0] * b[1] - a[1] * b[0] + a[2] * b[3], a[3] * b[3] - a[0] * b[0] - a[1] * b[1] - a[2] * b[2]];
    return { p: [c.x, c.y, c.z], q };
  }
}
registerClasses(Cylinder);
