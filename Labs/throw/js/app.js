import * as M from './math.js';
import { MLP } from './mlp.js';
import { Rig, Agent, STEP } from './runtime.js';
import { ResponseName } from './mover.js';
import { SHAPES, ground, groundBelow, build } from './scene.js';
import { Recorder } from './recorder.js';
import { footGeometry, SlopeIK } from './footik.js';
import { WallRun } from './wallrun.js';
import { createSim } from './sim.js';
import { loadSkin, SkinView } from './skin.js';
import { createThrowLab } from './throwlab.js';

const THREE = window.THREE;
const $ = (id) => document.getElementById(id);
const store = {
  get(k, d) { try { const v = localStorage.getItem('minilab.' + k); return v === null ? d : JSON.parse(v); } catch (e) { return d; } },
  set(k, v) { try { localStorage.setItem('minilab.' + k, JSON.stringify(v)); } catch (e) { /* private window */ } },
};

// ---------------------------------------------------------------- load
async function load() {
  const get = async (f, kind) => { const r = await fetch('data/' + f); if (!r.ok) throw new Error(f + ' ' + r.status); return kind === 'json' ? r.json() : r.arrayBuffer(); };
  const contract = await get('contract.json', 'json');
  const [lb, ub] = await Promise.all([get(contract.lower_model.file), get(contract.upper_model.file)]);
  const [sword, physics] = await Promise.all([get('sword.json', 'json'), get('physics.json', 'json')]);
  return { contract, sword, physics, lower: new MLP(lb, contract.lower_model), upper: new MLP(ub, contract.upper_model) };
}
const { contract, sword, physics, lower, upper } = await load();
const rig = new Rig(contract);

// ---------------------------------------------------------------- settings
// Fixed: slope IK, wall run, root gravity, the game player's calf clamp (2 cm) and upper horizon 0.2 are always on.
// The sword is toggled with Right Ctrl (the upper NN's has-sword input, and the game's sword in hand_r).
// opt stays writable from the console / automation (window.minilab.opt), e.g. opt.boxes = true for the IK debug dots.
const opt = { ground: true, calf: true, horizon: true, sword: false, boxes: false, speed: store.get('speed', 1), ik: true, wall: true, mag: store.get('mag', 1), display: store.get('display', 'colliders'),
  autoReset: store.get('autoReset', false), resetEvery: store.get('resetEvery', 90), rootShow: store.get('rootShow', false), rootWin: store.get('rootWin', false), physHz: store.get('physHz', 240) };
const agentOpts = () => ({ horizon: opt.horizon ? 0.2 : 1, sword: opt.sword, clampCalf: opt.calf, calfLeeway: 0.02 });
function setSword(on) { opt.sword = on; Object.assign(agent.opts, agentOpts()); Object.assign(ghost.opts, agentOpts()); toast(on ? 'sword drawn' : 'sword away'); updatePanel(); }
$('speed').value = String(opt.speed);
$('speed').addEventListener('change', () => { opt.speed = +$('speed').value; store.set('speed', opt.speed); $('speed').blur(); });

const agent = new Agent(rig, agentOpts());
const ghost = new Agent(rig, agentOpts());  // decodes recorded snapshots
const rec = new Recorder(120, 30);

// ---------------------------------------------------------------- three.js scene (AgentSim lab look)
const canvas = $('gl'), view = $('view');
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true });
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 1.5));
renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFShadowMap;
const scene = new THREE.Scene();
scene.background = new THREE.Color(0xa9bfd6); scene.fog = new THREE.Fog(0xa9bfd6, 60, 200);
const camera = new THREE.PerspectiveCamera(60, 1, 0.05, 400);
scene.add(new THREE.HemisphereLight(0xdfe8f5, 0x5a5048, 0.75));
const sun = new THREE.DirectionalLight(0xffffff, 0.85);
sun.castShadow = true; sun.shadow.mapSize.set(2048, 2048);
Object.assign(sun.shadow.camera, { left: -8, right: 8, top: 8, bottom: -8, near: 1, far: 80 });
scene.add(sun, sun.target);
const floor = new THREE.Mesh(new THREE.PlaneGeometry(400, 400), new THREE.MeshLambertMaterial({ color: 0x6c7178 }));
floor.rotation.x = -Math.PI / 2; floor.receiveShadow = true; scene.add(floor);
const grid = new THREE.GridHelper(400, 400, 0x50555c, 0x5d6269); grid.position.y = 0.002; scene.add(grid);
const sceneInfo = build(THREE, scene);

function capsuleGeometry(r, half) {  // along local Z (Unreal capsule axis)
  const parts = [new THREE.CylinderGeometry(r, r, 2 * half, 16, 1, true)];
  const top = new THREE.SphereGeometry(r, 16, 8, 0, Math.PI * 2, 0, Math.PI / 2); top.translate(0, half, 0);
  const bot = new THREE.SphereGeometry(r, 16, 8, 0, Math.PI * 2, Math.PI / 2, Math.PI / 2); bot.translate(0, -half, 0);
  parts.push(top, bot);
  const pos = [], nor = [], idx = []; let base = 0;
  for (const g of parts) {
    const p = g.attributes.position, n = g.attributes.normal;
    for (let i = 0; i < p.count; i++) { pos.push(p.getX(i), p.getY(i), p.getZ(i)); nor.push(n.getX(i), n.getY(i), n.getZ(i)); }
    if (g.index) for (let i = 0; i < g.index.count; i++) idx.push(g.index.getX(i) + base); else for (let i = 0; i < p.count; i++) idx.push(i + base);
    base += p.count;
  }
  const out = new THREE.BufferGeometry();
  out.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); out.setAttribute('normal', new THREE.Float32BufferAttribute(nor, 3));
  out.setIndex(idx); out.rotateX(Math.PI / 2);
  return out;
}
const colorOf = (name) => name.endsWith('_l') ? 0xb9c6dc : name.endsWith('_r') ? 0xdcc6b9 : 0xc9ced6;
const bodies = [];  // {bone, mesh, rs (row matrix, policy local), p (policy local metres)}
for (const [name, shapes] of Object.entries(contract.body_shapes)) {
  const bone = rig.names.indexOf(name);
  if (bone < 0 || name.startsWith('foot_')) continue;
  for (const s of shapes) {
    const geo = s.kind === 'capsule' ? capsuleGeometry(s.radius_cm / 100, s.cylinder_length_cm / 200)
      : s.kind === 'box' ? new THREE.BoxGeometry(s.half_extent_cm[0] / 50, s.half_extent_cm[1] / 50, s.half_extent_cm[2] / 50)
        : new THREE.SphereGeometry(s.radius_cm / 100, 16, 12);
    const mesh = new THREE.Mesh(geo, new THREE.MeshLambertMaterial({ color: colorOf(name) }));
    mesh.castShadow = true; mesh.receiveShadow = true; mesh.matrixAutoUpdate = false; scene.add(mesh);
    bodies.push({ bone, mesh, base: new THREE.Color(colorOf(name)), foot: name.startsWith('foot_') ? (name.endsWith('_l') ? 0 : 1) : -1,
      rs: M.mirrorY(M.quatToMatrix(s.quat)), p: [s.pos[0] / 100, -s.pos[1] / 100, s.pos[2] / 100] });
  }
}
// Feet: the physics asset's foot box split at the ball joint, so the toe part bends with the NN toe.
const feetGeo = footGeometry(contract, rig);
feetGeo.forEach((g, li) => {
  const l = rig.limbs[li], color = colorOf(rig.names[l.end]);
  for (const [part, bone] of [[g.foot, l.end], [g.toe, l.toe]]) {
    const mesh = new THREE.Mesh(new THREE.BoxGeometry(...part.size), new THREE.MeshLambertMaterial({ color }));
    mesh.castShadow = true; mesh.receiveShadow = true; mesh.matrixAutoUpdate = false; scene.add(mesh);
    bodies.push({ bone, mesh, base: new THREE.Color(color), foot: li, rs: part.rs, p: part.p });
  }
});
// The game's sword (Sword_GL01) in hand_r with the agent BP's SwordGripTransform, baked by tools/export_sword.py.
const swordMesh = (() => {
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(sword.positions, 3)); g.setIndex(sword.indices); g.computeVertexNormals();
  const m = new THREE.Mesh(g, new THREE.MeshLambertMaterial({ color: 0xd8dde4, side: THREE.DoubleSide }));
  m.castShadow = true; m.matrixAutoUpdate = false; m.visible = false; scene.add(m);
  return m;
})();
// The simulated character: the same shapes, dark green. The kinematic target turns translucent beside it.
const simGreen = new THREE.MeshLambertMaterial({ color: 0x1f6b3a });
const simBodies = bodies.map((b) => {
  const mesh = new THREE.Mesh(b.mesh.geometry, simGreen);
  mesh.castShadow = true; mesh.receiveShadow = true; mesh.matrixAutoUpdate = false; mesh.visible = false; scene.add(mesh);
  return { ...b, mesh };
});
for (const b of bodies) { b.mesh.material.transparent = true; b.mesh.material.opacity = 1; }
// Thrown cubes (B): drawn from the physics world live, from the recorded frames in replay
const cubeGeo = new THREE.BoxGeometry(1, 1, 1), cubeMat = new THREE.MeshLambertMaterial({ color: 0xc9a227 }), cubeMeshes = [];
function drawCubes(list) {
  list = list || [];
  while (cubeMeshes.length < list.length) { const m = new THREE.Mesh(cubeGeo, cubeMat); m.castShadow = true; m.receiveShadow = true; scene.add(m); cubeMeshes.push(m); }
  cubeMeshes.forEach((m, i) => { const c = list[i]; m.visible = !!c; if (c) { m.position.set(c.p[0], c.p[1], c.p[2]); m.quaternion.set(c.q[0], c.q[1], c.q[2], c.q[3]); m.scale.setScalar(c.s); } });
}
const slopeIK = new SlopeIK(rig, feetGeo);
const wallrun = new WallRun(rig, feetGeo);
agent.rootCtl = wallrun; ghost.rootCtl = wallrun;
// IK debug overlay: the sole corners the IK stands on (green on the ground, yellow above) and the ground normal.
const dotGeo = new THREE.SphereGeometry(0.012, 8, 6), dotOn = new THREE.MeshBasicMaterial({ color: 0x4caf7d }), dotOff = new THREE.MeshBasicMaterial({ color: 0xffd38a });
const soleDots = [0, 1].map(() => Array.from({ length: 8 }, () => { const m = new THREE.Mesh(dotGeo, dotOff); scene.add(m); return m; }));
const normalLines = [0, 1].map(() => { const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(new Float32Array(6), 3)); const ln = new THREE.Line(g, new THREE.LineBasicMaterial({ color: 0x6aa0ff })); scene.add(ln); return ln; });
const pinGreen = new THREE.Color(0x4caf7d);

function setMatrix(mesh, W, p) {  // W: row matrix (rows = local axes in world), p: position
  const e = mesh.matrix.elements;
  e[0] = W[0]; e[1] = W[1]; e[2] = W[2]; e[3] = 0; e[4] = W[3]; e[5] = W[4]; e[6] = W[5]; e[7] = 0;
  e[8] = W[6]; e[9] = W[7]; e[10] = W[8]; e[11] = 0; e[12] = p[0]; e[13] = p[1]; e[14] = p[2]; e[15] = 1;
  mesh.matrixWorldNeedsUpdate = true;
}
// ---------------------------------------------------------------- pose (interpolated like the game: previous -> current publication)
const poseCache = new Map();
function pairOf(index) {  // index into the recording, or -1 for the live agent
  if (index < 0) return { pair: agent.published(), snap: agent };
  const item = rec.at(index);
  let pair = poseCache.get(item);
  if (!pair) { ghost.restore(item.s); pair = ghost.published(); poseCache.set(item, pair); if (poseCache.size > 400) poseCache.delete(poseCache.keys().next().value); }
  return { pair, snap: item.s };
}
function blend(pair, a) {
  const [p, c] = pair;
  return { P: c.P.map((x, i) => M.lerp3(p.P[i], x, a)), R: c.R.map((x, i) => M.quatToMatrix(M.quatSlerp(M.matrixToQuat(p.R[i]), M.matrixToQuat(x), a))) };
}
function drawPose(pose, snap, swordOn, simPose) {
  // sim mode: the simulated body in dark green; the kinematic target translucent, or hidden (H)
  const hand = simPose || pose;
  swordMesh.visible = !!swordOn;
  if (swordOn) setMatrix(swordMesh, hand.R[13], hand.P[13]);
  for (const b of simBodies) {
    b.mesh.visible = !!simPose;
    if (simPose) setMatrix(b.mesh, M.mul(b.rs, simPose.R[b.bone]), M.add(simPose.P[b.bone], M.tr(b.p, simPose.R[b.bone])));
  }
  const kin = !simPose || showTarget, alpha = simPose ? 0.35 : 1;
  // skinned display: the character's mesh on the kinematic pose (and a green one on the simulated pose)
  // while a newly selected skin loads, the previous display stays (never a flash of the colliders)
  let want = opt.display;
  if (want !== 'colliders' && !skins[want]) want = drawnDisplay;
  drawnDisplay = want;
  const skin = want !== 'colliders' && want !== 'none' ? skins[want] : null, none = want === 'none';
  for (const [k, s] of Object.entries(skins)) if (s && s !== skin) { s.kin.visible = false; s.sim.visible = false; }
  if (skin) {
    skin.kin.visible = kin; if (kin) { skin.kin.opacity = alpha; skin.kin.update(pose); }
    skin.sim.visible = !!simPose; if (simPose) skin.sim.update(simPose);
    for (const b of simBodies) b.mesh.visible = false;
  }
  if (none) { for (const b of simBodies) b.mesh.visible = false; swordMesh.visible = false; }
  for (const b of bodies) { b.mesh.visible = kin && !skin && !none; if (b.mesh.material.opacity !== alpha) { b.mesh.material.opacity = alpha; b.mesh.material.depthWrite = alpha === 1; } }
  for (const b of bodies) {
    const R = pose.R[b.bone];
    setMatrix(b.mesh, M.mul(b.rs, R), M.add(pose.P[b.bone], M.tr(b.p, R)));
    if (b.foot >= 0) b.mesh.material.color.copy(b.base).lerp(pinGreen, Math.max(0, Math.min(1, snap.pin[b.foot])));
  }
  for (let li = 0; li < 2; li++) {
    const S = slopeIK.sole(li, pose.P, pose.R), leg = pose.info && pose.info.legs[li];
    S.forEach((p, k) => { const m = soleDots[li][k]; m.visible = opt.boxes; m.position.set(p[0], p[1], p[2]); m.material = p[1] - terrain(p[0], p[2]) < 0.01 ? dotOn : dotOff; });
    normalLines[li].visible = opt.boxes && !!leg;
    if (leg) { const a = pose.P[rig.limbs[li].end], n = leg.normal, arr = normalLines[li].geometry.attributes.position.array;
      arr.set([a[0], a[1], a[2], a[0] + n[0] * 0.4, a[1] + n[1] * 0.4, a[2] + n[2] * 0.4]); normalLines[li].geometry.attributes.position.needsUpdate = true; }
  }
}
// NN root (Options): the root the NN steps from, a dot with an arrow for its facing; "Whole window": the 10 roots the
// lower NN's input saw for the published pose (previous, current, 8 future), red (previous) -> violet (8th future),
// joined by a line. Drawn through everything, blended between the last two publications like the pose.
const rootDraw = (() => {
  const N = 10, g = new THREE.Group(), marks = [];
  const dotGeo = new THREE.SphereGeometry(1, 12, 8);
  for (let i = 0; i < N; i++) {
    const col = new THREE.Color().setHSL(0.83 * i / (N - 1), 0.95, 0.55);
    const dot = new THREE.Mesh(dotGeo, new THREE.MeshBasicMaterial({ color: col, depthTest: false, transparent: true }));
    const arrow = new THREE.ArrowHelper(new THREE.Vector3(0, 0, 1), new THREE.Vector3(), 0.3, col.getHex(), 0.08, 0.05);
    for (const o of [dot, arrow.line, arrow.cone]) { o.material.depthTest = false; o.material.transparent = true; o.renderOrder = 999; }
    g.add(dot, arrow); marks.push({ dot, arrow, col });
  }
  const lineGeo = new THREE.BufferGeometry(), cols = [];
  lineGeo.setAttribute('position', new THREE.Float32BufferAttribute(new Float32Array(3 * N), 3));
  for (const m of marks) cols.push(m.col.r, m.col.g, m.col.b);
  lineGeo.setAttribute('color', new THREE.Float32BufferAttribute(cols, 3));
  const line = new THREE.Line(lineGeo, new THREE.LineBasicMaterial({ vertexColors: true, depthTest: false, transparent: true }));
  line.renderOrder = 998; g.add(line); g.visible = false; scene.add(g);
  const one = new THREE.Color(0xe0b44c), dir = new THREE.Vector3();
  const draw = (sn, a) => {
    const A = sn && sn.prevPubWin, B = sn && sn.pubWin;
    g.visible = !!(opt.rootShow && A && B); if (!g.visible) return;
    const pos = line.geometry.attributes.position.array;
    for (let i = 0; i < N; i++) {
      const k = 4 * i, m = marks[i], cur = i === 1, on = opt.rootWin || cur;
      m.dot.visible = m.arrow.visible = on;
      const x = A[k] + (B[k] - A[k]) * a, y = A[k + 1] + (B[k + 1] - A[k + 1]) * a + 0.02, z = A[k + 2] + (B[k + 2] - A[k + 2]) * a;
      const yaw = A[k + 3] + M.wrapAngle(B[k + 3] - A[k + 3]) * a;
      pos.set([x, y, z], 3 * i);
      if (!on) continue;
      const big = cur ? 1.6 : 1, c = opt.rootWin ? m.col : one;
      m.dot.position.set(x, y, z); m.dot.scale.setScalar(0.035 * big); m.dot.material.color.copy(c);
      m.arrow.position.set(x, y, z); m.arrow.setDirection(dir.set(Math.sin(yaw), 0, Math.cos(yaw)));
      m.arrow.setLength(0.3 * big, 0.08 * big, 0.05 * big); m.arrow.setColor(c);
    }
    line.visible = opt.rootWin; line.geometry.attributes.position.needsUpdate = true; line.geometry.computeBoundingSphere();
  };
  draw.marks = marks; draw.group = g; draw.line = line;
  return draw;
})();
let terrainHint = 0;
// terrain under a foot: surfaces up to 80 cm above the NN ground; a drop deeper than 40 cm (a ledge) is ignored
function terrain(x, z) { const h = groundBelow(x, z, terrainHint + 0.5); return h < terrainHint - 0.4 ? terrainHint : h; }

// ---------------------------------------------------------------- camera
const orbit = store.get('orbit', { yaw: Math.PI, pitch: 0.3, dist: 5 });
class Follow {  // spring with a velocity lead (AgentSim lab camera)
  constructor(tau) { this.tau = tau; this.p = null; }
  update(t, dt, cut) {
    if (!this.p || cut || M.len(M.sub(t, this.p)) > 3) { this.p = [...t]; this.raw = [...t]; this.v = [0, 0, 0]; return this.p; }
    if (dt <= 0) return this.p;
    const v = M.scale(M.sub(t, this.raw), 1 / dt);
    this.v = M.lerp3(this.v, v, 1 - Math.exp(-dt / 0.12));
    const k = 1 - Math.exp(-dt / this.tau), lead = M.add(t, M.scale(this.v, this.tau));
    this.p = M.lerp3(this.p, lead, k); this.raw = [...t];
    return this.p;
  }
}
const follow = new Follow(0.12);
let camRoot = true, camTrace = null;  // automation: camRoot false = the old pelvis target; camTrace = [] records it
// The camera follows the root (pose.cam, set in finalPose and stored with each frame), not the pelvis, so the
// pelvis's side-to-side sway while walking doesn't swing the view.
// Free cam (C): the camera stops following and stays where it is; drag orbits, wheel zooms, right-drag pans.
let freeCam = false, freeFocus = null;
function placeCamera(f) {
  const cp = Math.cos(orbit.pitch);
  camera.position.set(f[0] + orbit.dist * cp * Math.sin(orbit.yaw), f[1] + orbit.dist * Math.sin(orbit.pitch), f[2] + orbit.dist * cp * Math.cos(orbit.yaw));
  camera.lookAt(f[0], f[1], f[2]);
  sun.position.set(f[0] + 5, f[1] + 14, f[2] - 7); sun.target.position.set(f[0], f[1], f[2]);
}
function camTarget(pose) { const pel = pose.P[0]; return camRoot && pose.cam ? pose.cam : [pel[0], pel[1] + 0.25, pel[2]]; }
// live: the follow spring; returns the focus it put the camera on (stored with each frame, so a replay shows it as is)
function updateCamera(pose, dt, cut) {
  const f = follow.update(camTarget(pose), dt, cut);  // also in free cam, so the recorded focus still follows
  camTrace && camTrace.push([...f]);
  placeCamera(freeCam ? freeFocus : f);
  return f;
}
// replay: the focus the live camera had for this frame (the movie); frames recorded before it existed follow the
// pose with the spring, at the display's own time step (so stepping and rewinding follow too)
function replayCamera(pose, fr, dt, cut) {
  if (freeCam) { placeCamera(freeFocus); return; }
  if (fr && fr.foc) { const f = Array.from(fr.foc); follow.p = f; follow.raw = camTarget(pose); follow.v = [0, 0, 0]; placeCamera(f); return; }
  placeCamera(follow.update(camTarget(pose), dt, cut));
}
function toggleFreeCam() {
  freeCam = !freeCam;
  if (freeCam) freeFocus = follow.p ? [...follow.p] : [0, 1, 0];
  toast(freeCam ? 'free cam: drag orbits, wheel zooms, right-drag pans (C to follow again)' : 'camera follows the character');
}
let drag = null;
canvas.addEventListener('mousedown', (e) => { canvas.focus(); drag = { x: e.clientX, y: e.clientY, pan: e.button === 2 }; });
canvas.addEventListener('contextmenu', (e) => e.preventDefault());
window.addEventListener('mouseup', () => { drag = null; });
window.addEventListener('mousemove', (e) => {
  if (!drag) return;
  if (drag.pan) {  // free cam: move the focus in the view plane
    if (freeCam) {
      const s = orbit.dist * 0.0015, dx = (e.clientX - drag.x) * s, dy = (e.clientY - drag.y) * s;
      const rx = Math.cos(orbit.yaw), rz = -Math.sin(orbit.yaw), up = Math.cos(orbit.pitch), fwd = Math.sin(orbit.pitch);
      freeFocus = [freeFocus[0] - rx * dx + Math.sin(orbit.yaw) * fwd * dy, freeFocus[1] + up * dy, freeFocus[2] - rz * dx + Math.cos(orbit.yaw) * fwd * dy];
    }
    drag = { x: e.clientX, y: e.clientY, pan: true }; return;
  }
  orbit.yaw -= (e.clientX - drag.x) * 0.006; orbit.pitch = Math.max(-0.3, Math.min(1.4, orbit.pitch + (e.clientY - drag.y) * 0.006));
  drag = { x: e.clientX, y: e.clientY }; store.set('orbit', orbit);
});
canvas.addEventListener('wheel', (e) => { orbit.dist = Math.max(1.2, Math.min(40, orbit.dist * (e.deltaY > 0 ? 1.1 : 0.9))); store.set('orbit', orbit); e.preventDefault(); }, { passive: false });
function resize() {
  renderer.setSize(view.clientWidth, view.clientHeight, false);
  camera.aspect = view.clientWidth / Math.max(1, view.clientHeight); camera.updateProjectionMatrix();
  const r = $('rcanvas'); r.width = r.clientWidth * devicePixelRatio; r.height = r.clientHeight * devicePixelRatio;
}
window.addEventListener('resize', resize);

// ---------------------------------------------------------------- input (physical keys: Z Q S D on AZERTY = W A S D codes)
const held = new Set();
let drive = null;  // automation: {x, z, run} in world axes overrides the keyboard
function stick() {
  if (drive) return { ...drive };
  const f = (held.has('KeyW') ? 1 : 0) - (held.has('KeyS') ? 1 : 0), r = (held.has('KeyD') ? 1 : 0) - (held.has('KeyA') ? 1 : 0);
  const fx = -Math.sin(orbit.yaw), fz = -Math.cos(orbit.yaw), rx = -fz, rz = fx;
  let x = fx * f + rx * r, z = fz * f + rz * r; const n = Math.hypot(x, z);
  if (n > 1) { x /= n; z /= n; }
  return { x, z, run: held.has('ShiftLeft') || held.has('ShiftRight') };
}
function applyInput(s) { agent.setInput(s.x, s.z, s.run, Math.hypot(s.x, s.z) > 1e-6 ? Math.atan2(s.x, s.z) : null); }

// ---------------------------------------------------------------- sim mode (js/sim.js), options panel
let sim = null, simOn = false, simReset = true, showTarget = true, lastSim = null;
// lab/throw (js/throwlab.js, js/pierce.js): T throws the sword or the spear; the Lab tab picks the target's surface
const throwLab = createThrowLab({ THREE, scene, camera, store, toast, $ });
createSim(physics, rig).then((s) => { sim = s; sim.mode = opt.mag; sim.setHz(opt.physHz); $('simCost').textContent = 'ready'; throwLab.attach(s); }).catch((e) => { $('simCost').textContent = 'failed: ' + e.message; });
function toggleSim() {
  if (!sim) { toast('physics still loading'); return; }
  simOn = !simOn; simReset = true; lastSim = null;
  toast(simOn ? 'sim mode on' : 'sim mode off'); updatePanel();
}
// B: a 20 kg cube from the camera at the middle torso (spine_03), fast. It is a body in the sim world: in sim mode it
// hits the physical character, with sim mode off it flies against the scene alone. The base only sends the cube; how
// the character reacts is each lab's.
const CUBE = { mass: 20, size: 0.3, speed: 20, bone: 3 };
let lastLivePose = null, pendingThrow = false, cubeWatch = null;
function throwCube() {
  if (mode !== 'live') { toast('back to live (< or Esc) to throw a cube'); return; }
  if (!sim) { toast('physics still loading'); return; }
  pendingThrow = true;
}
function cubeFrame(pose) {  // live, after the physics step: a pending throw, hits, the push it gave the torso (sim mode)
  if (pendingThrow) {
    pendingThrow = false;
    const from = [camera.position.x, camera.position.y, camera.position.z], t = pose.P[CUBE.bone];
    const v = agent.snapshot().mover.velocity, tof = M.len(M.sub(t, from)) / CUBE.speed;
    const aim = M.add(t, [v.x * tof, 0.5 * 9.81 * tof * tof, v.z * tof]);  // lead the character, lift for gravity
    const d = M.sub(aim, from), vel = M.scale(d, CUBE.speed / M.len(d));
    const fwd = M.scale(d, 0.6 / M.len(d));  // start just in front of the camera
    sim.throwCube(M.add(from, fwd), vel, CUBE.mass, CUBE.size);
    toast(`cube ${CUBE.mass} kg at ${CUBE.speed} m/s`);
  }
  for (const c of sim.checkCubes()) if (simOn) cubeWatch = { cube: c, t: 0, max: 0 };  // sim mode off: only the scene to hit
  if (cubeWatch && !simOn) cubeWatch = null;
  if (cubeWatch) {  // over the next 0.5 s: the largest offset of spine_03's body from its target
    const i = physics.bodies.findIndex((b) => b.bone === CUBE.bone), e = sim.errors(pose).track[i];
    cubeWatch.max = Math.max(cubeWatch.max, e); cubeWatch.t += 1 / 60;
    if (cubeWatch.t >= 0.5) {
      const h = cubeWatch.cube.hit; stats.cubeHit = { before: h.before, after: h.after, torso: cubeWatch.max };
      toast(`cube hit: ${h.before.toFixed(1)} → ${h.after.toFixed(1)} m/s, torso pushed ${(cubeWatch.max * 100).toFixed(1)} cm`);
      cubeWatch = null;
    }
  }
}
function updatePanel() {
  const pill = (id, on, a, b) => { $(id).textContent = on ? a : b; $(id).classList.toggle('on', on); };
  pill('simState', simOn, 'on', 'off'); pill('tgtState', showTarget, 'shown', 'hidden'); pill('swordState', opt.sword, 'drawn', 'away');
  $('magOut').textContent = opt.mag.toFixed(2);
}
$('magMode').value = String(opt.mag);
function rootUI() { $('rootShow').checked = opt.rootShow; $('rootWin').checked = opt.rootWin; $('rootWin').disabled = !opt.rootShow; }
$('rootShow').onchange = () => { opt.rootShow = $('rootShow').checked; store.set('rootShow', opt.rootShow); rootUI(); $('rootShow').blur(); };
$('rootWin').onchange = () => { opt.rootWin = $('rootWin').checked; store.set('rootWin', opt.rootWin); rootUI(); $('rootWin').blur(); };
rootUI();
// physics rate: 240 Hz (one shared world, every lab), or 60 Hz to compare with today's Unreal (js/sim.js)
$('physHz').value = String(opt.physHz);
$('physHz').onchange = () => { opt.physHz = +$('physHz').value; store.set('physHz', opt.physHz); if (sim) sim.setHz(opt.physHz); toast(`physics at ${opt.physHz} Hz`); $('physHz').blur(); };
$('magMode').addEventListener('input', () => { opt.mag = +$('magMode').value; store.set('mag', opt.mag); if (sim) sim.mode = opt.mag; updatePanel(); });
$('magMode').addEventListener('change', () => $('magMode').blur());
updatePanel();

// ---------------------------------------------------------------- display (colliders / skinned characters) and the panel
const skins = { uefn: null, boss: null }, skinLoading = {};
function ensureSkin(key) {
  if (key === 'colliders' || skins[key] || skinLoading[key]) return;
  skinLoading[key] = loadSkin(THREE, key).then((data) => {
    skins[key] = { kin: new SkinView(THREE, scene, data), sim: new SkinView(THREE, scene, data, 0x1f6b3a) };
  }).catch((e) => { toast('could not load ' + key + ': ' + e.message); opt.display = 'colliders'; $('display').value = 'colliders'; });
}
// both skins load at startup; until the selected one is ready nothing is drawn (then the previous display stays)
let drawnDisplay = opt.display === 'colliders' ? 'colliders' : 'none';
$('display').value = opt.display; ensureSkin(opt.display); ensureSkin(opt.display === 'boss' ? 'uefn' : 'boss'); ensureSkin('uefn');
function setDisplay(v) { opt.display = v; $('display').value = v; store.set('display', v); ensureSkin(v); }
$('display').addEventListener('change', () => { setDisplay($('display').value); $('display').blur(); });
function cycleDisplay() {  // * key: the next entry of the Display list (colliders, UEFN mannequin, Boss), live or in replay
  const vals = [...$('display').options].map((o) => o.value), v = vals[(vals.indexOf(opt.display) + 1) % vals.length];
  setDisplay(v); toast('display: ' + $('display').selectedOptions[0].textContent);
}
function setOptions(open) { $('opts').classList.toggle('open', open); }
$('optsBtn').addEventListener('click', () => { setOptions(!$('opts').classList.contains('open')); $('optsBtn').blur(); });
$('optsClose').addEventListener('click', () => setOptions(false));
// Options tabs (GENERAL_WORKFLOW.md): Main = the MetaLab's own options (main), Lab = this lab's own; the last one opened
// comes back
function setOptTab(t) {
  for (const b of document.querySelectorAll('#optTabs button')) b.classList.toggle('on', b.dataset.otab === t);
  $('optMain').hidden = t !== 'main'; $('optLab').hidden = t !== 'lab'; store.set('optTab', t);
}
for (const b of document.querySelectorAll('#optTabs button')) b.addEventListener('click', () => { setOptTab(b.dataset.otab); b.blur(); });
setOptTab(store.get('optTab', 'main') === 'lab' ? 'lab' : 'main');
// a click anywhere outside the panel (the viewport, the bars) closes it
window.addEventListener('pointerdown', (e) => { if ($('opts').classList.contains('open') && !$('opts').contains(e.target) && !$('optsBtn').contains(e.target)) setOptions(false); }, true);

// ---------------------------------------------------------------- playback state
let mode = 'live', cursor = 0, playing = false, holdDir = 0, holdSince = 0, playAcc = 0;
function enterPlayback(at) {
  if (!rec.length) return;
  if (mode !== 'play') { mode = 'play'; playing = false; }
  cursor = Math.max(0, Math.min(rec.length - 1, at)); playAcc = 0; updateModeUI();
}
function exitPlayback() { mode = 'live'; playing = false; holdDir = 0; acc = 0; updateModeUI(); }
// Replays are static: the bar exists only in replay (← to enter, Right Ctrl / Esc to leave); the simulation pauses
// meanwhile and live continues from where it paused; a replay never changes it.
function updateModeUI() {
  const show = mode === 'play';
  if (document.body.classList.contains('replay') !== show) { document.body.classList.toggle('replay', show); resize(); }
  $('mode').textContent = mode === 'live' ? 'LIVE' : (playing ? 'PLAYBACK ▶' : 'PLAYBACK');
  $('mode').className = mode === 'live' ? '' : 'play';
  $('rplay').textContent = playing ? '❚❚ Pause' : '▶ Play';
}
const timeOf = (i) => ((i + rec.dropped) / 30).toFixed(2) + ' s';

window.addEventListener('keydown', (e) => {
  if (e.target === $('resetEvery') || (e.target.matches && e.target.matches('input[type=text], input[type=number], input:not([type]), textarea'))) return;  // typing in a field
  if (['Space', 'ArrowLeft', 'ArrowRight', 'ArrowUp', 'ArrowDown', 'Tab'].includes(e.code)) e.preventDefault();
  if (e.code === 'ArrowLeft' || e.code === 'ArrowRight') {
    if (e.repeat) return;
    const d = e.code === 'ArrowLeft' ? -1 : 1;
    if (mode === 'live') { if (d > 0) return; enterPlayback(rec.length - 1); }
    playing = false; cursor = Math.max(0, Math.min(rec.length - 1, cursor + d)); holdDir = d; holdSince = performance.now(); playAcc = 0; updateModeUI();
    return;
  }
  if (e.repeat) return;
  // replay: A / E place the clip start / end (the letters, any layout), ! sends the clip to Claude (STC)
  if (mode === 'play' && !e.ctrlKey && !e.altKey && !e.metaKey) {
    const k = e.key.toLowerCase();
    if (k === 'a') { markIn(); return; }
    if (k === 'e') { markOut(); return; }
    if (e.key === '!') { e.preventDefault(); sendClip(); return; }
  }
  if (e.code === 'Space' && mode === 'play') { playing = !playing; const [ca, cb] = rec.range(); if (playing && (cursor >= cb || cursor < ca)) cursor = ca; playAcc = 0; updateModeUI(); return; }
  if (e.code === 'IntlBackslash' || e.key === '<' || e.key === '>' || e.code === 'Escape') { if (mode === 'play') { exitPlayback(); e.preventDefault(); } return; }  // < on AZERTY
  if (e.code === 'ControlRight') { if (mode === 'live') setSword(!opt.sword); e.preventDefault(); return; }
  if (e.code === 'Tab') { e.preventDefault(); if (mode === 'live') toggleSim(); return; }
  if (e.code === 'KeyH') { showTarget = !showTarget; updatePanel(); return; }
  if (e.code === 'KeyB') { throwCube(); return; }
  if (e.code === 'KeyT') { if (mode !== 'live') toast('back to live (< or Esc) to throw'); else throwLab.request(); return; }
  if (e.code === 'KeyC') { toggleFreeCam(); return; }
  if (e.key === '*' || e.code === 'NumpadMultiply') { cycleDisplay(); return; }  // * on AZERTY (next to Enter) or the numpad
  if (e.code === 'BracketLeft' || e.key === '[') { markIn(); return; }
  if (e.code === 'BracketRight' || e.key === ']') { markOut(); return; }
  if (e.code === 'KeyR' && !e.ctrlKey) { reset(); return; }
  held.add(e.code);
});
window.addEventListener('keyup', (e) => { held.delete(e.code); if ((e.code === 'ArrowLeft' && holdDir < 0) || (e.code === 'ArrowRight' && holdDir > 0)) holdDir = 0; });
window.addEventListener('blur', () => { held.clear(); holdDir = 0; });
function markIn() { const i = rec.setIn(mode === 'play' ? cursor : rec.length - 1); toast('clip start ' + timeOf(i)); }
function markOut() { const i = rec.setOut(mode === 'play' ? cursor : rec.length - 1); toast('clip end ' + timeOf(i)); }
$('rback').onclick = () => { if (mode === 'live') enterPlayback(rec.length - 2); else enterPlayback(cursor - 1); };
$('rfwd').onclick = () => { if (mode === 'play') enterPlayback(cursor + 1); };
$('rplay').onclick = () => { const [ca, cb] = rec.range(); if (mode === 'live') enterPlayback(ca); playing = !playing; if (playing && (cursor >= cb || cursor < ca)) cursor = ca; playAcc = 0; updateModeUI(); };
$('rlive').onclick = () => { if (mode === 'play') exitPlayback(); };
$('rin').onclick = markIn; $('rout').onclick = markOut;
$('reset').onclick = () => { reset(); $('reset').blur(); };
function reset() { if (sim) sim.clearCubes(); throwLab.clear(); cubeWatch = null; agent.reset([0, 0, 0], 0); slopeIK.reset(); wallrun.ik.reset(); rec.clear(); poseCache.clear(); exitPlayback(); follow.p = null; camWall = 0; simReset = true; sinceReset = 0; record(); }
// Periodic reset (options panel): the character, IK, wall run and sim back to the start every N frames (30 Hz NN
// steps, as the replay's frame counter). The recording keeps going (rewind across resets); the camera keeps its
// orientation and zoom (orbit) and only its follow point jumps to the character.
let sinceReset = 0;
function periodicReset() { agent.reset([0, 0, 0], 0); slopeIK.reset(); wallrun.ik.reset(); follow.p = null; camWall = 0; simReset = true; sinceReset = 0; record(); }
$('autoReset').checked = opt.autoReset; $('resetEvery').value = String(opt.resetEvery);
$('autoReset').addEventListener('change', () => { opt.autoReset = $('autoReset').checked; store.set('autoReset', opt.autoReset); sinceReset = 0; $('autoReset').blur(); });
function setResetEvery(n) { opt.resetEvery = Math.max(1, Math.round(+n || 90)); $('resetEvery').value = String(opt.resetEvery); store.set('resetEvery', opt.resetEvery); }
$('resetEvery').addEventListener('change', () => setResetEvery($('resetEvery').value));
for (const [id, d] of [['resetUp', 1], ['resetDown', -1]]) {   // the entry's arrows; they never take the keyboard focus
  $(id).addEventListener('pointerdown', (e) => e.preventDefault());
  $(id).addEventListener('click', (e) => setResetEvery(opt.resetEvery + d * (e.shiftKey ? 10 : 1)));
}
$('resetEvery').addEventListener('keydown', (e) => { if (e.key === 'Enter') $('resetEvery').blur(); });

// timeline
const rc = $('rcanvas'), rtrack = $('rtrack');
let scrub = null;
function trackIndex(e) { const r = rtrack.getBoundingClientRect(); return Math.round((e.clientX - r.left) / r.width * (rec.length - 1)); }
rtrack.addEventListener('mousedown', (e) => {
  if (!rec.length) return;
  const i = trackIndex(e), [a, b] = rec.range(), px = (rec.length - 1) / Math.max(1, rtrack.clientWidth) * 6;
  const da = Math.abs(i - a), db = Math.abs(i - b);  // the nearer handle; when they touch, the side clicked
  scrub = Math.min(da, db) >= px ? 'cursor' : da < db || (da === db && i < b) ? 'in' : 'out';
  if (scrub === 'cursor') { enterPlayback(i); playing = false; updateModeUI(); }
});
window.addEventListener('mousemove', (e) => {
  if (!scrub) return;
  const i = Math.max(0, Math.min(rec.length - 1, trackIndex(e)));
  if (scrub === 'in') rec.setIn(i); else if (scrub === 'out') rec.setOut(i); else enterPlayback(i);
});
window.addEventListener('mouseup', () => { scrub = null; });
function drawTrack() {
  const g = rc.getContext('2d'), W = rc.width, H = rc.height, n = Math.max(1, rec.length - 1), x = (i) => i / n * W;
  g.clearRect(0, 0, W, H); g.fillStyle = '#272b33'; g.fillRect(0, H * 0.3, W, H * 0.4);
  // moving / running bands
  for (let i = 0; i < rec.length; i += 2) {
    const it = rec.items[i]; if (it.in.x === 0 && it.in.z === 0) continue;
    g.fillStyle = it.in.run ? '#4caf7d88' : '#6aa0ff66'; g.fillRect(x(i), H * 0.3, Math.max(1, W / n * 2), H * 0.4);
  }
  {  // clip start/end handles, always there (default: the last 10 s)
    const [a, b] = rec.range(), d = devicePixelRatio; g.fillStyle = '#e0b44c2a'; g.fillRect(x(a), 0, x(b) - x(a), H);
    g.fillStyle = '#e0b44c';
    for (const [i, dir] of [[a, 1], [b, -1]]) { g.fillRect(x(i) - 2 * d, 0, 4 * d, H); g.beginPath(); g.moveTo(x(i), 0); g.lineTo(x(i) + dir * 9 * d, 0); g.lineTo(x(i), 9 * d); g.fill(); }
  }
  const c = mode === 'play' ? cursor : rec.length - 1;
  g.fillStyle = mode === 'play' ? '#d6b8ff' : '#4caf7d'; g.fillRect(x(c) - devicePixelRatio, 0, 2 * devicePixelRatio, H);
}

// ---------------------------------------------------------------- Send to Claude
$('send').onclick = () => { $('send').blur(); sendClip(); };
function clipData() {
  const [a, b] = rec.range();
  const plain = (s) => Object.fromEntries(Object.entries(s).map(([k, v]) => [k, v instanceof Float64Array ? Array.from(v) : v]));
  const r4 = (v) => Math.round(v * 1e4) / 1e4;
  const steps = [];
  for (let i = a; i <= b; i++) {
    const it = rec.at(i), { pair } = pairOf(i), s = it.s;
    steps.push({ i: i + rec.dropped, t: r4((i + rec.dropped) / 30), input: it.in, intent: s.intent, mover: s.mover, root: s.pubRoot.map(r4), yaw: r4(s.pubYaw),
      pin: s.pin.map(r4), frameMs: r4(it.ms), sword: !!it.sword, wall: s.ctl && s.ctl.mode !== 'ground' ? { mode: s.ctl.mode, tilt: r4(s.ctl.tilt || 0), h: r4(s.ctl.h || 0) } : undefined,
      world: pair[1].P.map((p) => p.map(r4)),
      shown: it.frames.map((f) => ({ a: r4(f.a), P: Array.from(f.P, r4), Q: Array.from(f.Q, (v) => Math.round(v * 1e5) / 1e5),
        ...(f.sim ? { sim: { P: Array.from(f.sim.P, r4), Q: Array.from(f.sim.Q, (v) => Math.round(v * 1e5) / 1e5) } } : {}),
        ...(f.cubes ? { cubes: f.cubes.map((c) => ({ p: c.p.map(r4), q: c.q.map(r4), s: c.s })) } : {}),
        ...(f.weapons ? { weapons: f.weapons.map((w) => ({ k: w.k, p: w.p.map(r4), q: w.q.map(r4), s: w.s })) } : {}),
        ...(f.foc ? { foc: Array.from(f.foc, r4) } : {}) })) });
  }
  return { app: 'minilab', version: 1, created: new Date().toISOString(), hz: 30, range: [a + rec.dropped, b + rec.dropped],
    bones: rig.names, settings: agentOpts(), rootGravity: opt.ground, wallRun: opt.wall, scene: SHAPES,
    checkpoints: contract.source, start: plain(rec.at(a).s), steps,
    shownFrames: 'steps[].shown: the frames shown on screen during that step (a = blend 0..1 to the next step; P = 25 bone positions x,y,z, Q = 25 quaternions x,y,z,w (Unreal convention, row matrices), lab world Y up, metres)',
    howToReplay: 'restore start into an Agent, then for each later step setInput from input (stick x/z, run, facing) and step(); poses are NN-ground points (Y up, metres) in bones order; during a wall run they are the unfolded ground, mapped to the wall by WallRun.render' };
}
// Send to Claude: one press saves the clip as the next numbered snapshot (the user just tells Claude "snapshot 4").
// The local lab server saves snapshot-<n>.json in its clips folder; on the published page the clip goes to the page's
// own storage (asset + clips/snapshot-<n>, counter in meta/snapshots), which Claude reads directly. A download is the
// last resort.
// Speed (a 10 s clip at 144 Hz is ~2.3 MB of JSON and took ~10 s to store): the button answers at once, the page
// storage is reached at load, the number is reserved first (shown while the clip uploads), and the clip is stored
// gzipped as base64 text (~12x smaller; the row says `encoding: 'gzip+base64'`; tests/replay_clip.mjs reads both).
const local = /^(127\.0\.0\.1|localhost)$/.test(location.hostname);
let sending = false, storage = null;
function pageStorage() {  // the published page's assets + db (null elsewhere); resolved once, early
  if (!storage) storage = (async () => {
    const claude = window.claude; if (!claude || !claude.use) return null;
    const [assets, db] = await Promise.all([claude.use('assets'), claude.use('db')]);
    return assets && db ? { assets, db } : null;
  })().catch(() => null);
  return storage;
}
if (!local) setTimeout(pageStorage, 0);
const nextFrame = () => new Promise((r) => requestAnimationFrame(() => setTimeout(r, 0)));
function sendState(t) { $('send').textContent = t; }
function showSnapshot(n) { sendState(`Send to Claude · #${n}`); toast(`snapshot #${n} sent to Claude`); }
async function gzipBase64(text) {
  const buf = new Uint8Array(await new Response(new Blob([text]).stream().pipeThrough(new CompressionStream('gzip'))).arrayBuffer());
  let s = ''; for (let i = 0; i < buf.length; i += 0x8000) s += String.fromCharCode.apply(null, buf.subarray(i, i + 0x8000));
  return btoa(s);
}
async function sendClip() {
  if (sending) return; sending = true;
  const label = $('send').textContent; sendState('Sending…'); toast('sending the clip to Claude…');
  try { if (!(await sendClipNow())) sendState(label); }
  catch (e) { console.warn('send', e); sendState(label); toast('sending failed: ' + (e && e.message || e)); }
  finally { sending = false; }
}
async function sendClipNow() {
  await nextFrame();  // let "Sending…" paint before the clip is built
  const clip = clipData();
  if (local) {
    try {
      const r = await fetch('clip', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(clip) });
      if (!r.ok) throw new Error(r.status);
      const j = await r.json(); showSnapshot(j.snapshot); return true;
    } catch (e) { /* fall through */ }
  }
  const st = await pageStorage();
  if (st) try {
    const { assets, db } = st, meta = db.doc('meta/snapshots');
    const packed = gzipBase64(JSON.stringify(clip));            // compresses while the counter is read
    const got = await meta.get(), n = ((got.exists && +got.data().n) || 0) + 1;
    const reserved = meta.set({ n });                              // reserve the number now
    sendState(`Sending… #${n}`);
    const up = await assets.upload(new Blob([await packed], { type: 'text/plain' }), { type: 'text/plain' });
    await Promise.all([reserved, db.doc('clips/snapshot-' + n).set({ snapshot: n, created: clip.created, asset: up.id,
      encoding: 'gzip+base64', bytes: up.sizeBytes, range: clip.range, steps: clip.steps.length })]);
    showSnapshot(n); return true;
  } catch (e) { console.warn('clip storage', e); }
  const body = JSON.stringify(clip);
  const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([body], { type: 'application/json' }));
  a.download = 'minilab-clip.json'; a.click(); toast('could not reach Claude from here: clip downloaded instead'); return false;
}
let toastTimer = 0;
function toast(t) { $('msg').textContent = t; clearTimeout(toastTimer); toastTimer = setTimeout(() => { $('msg').textContent = ''; }, 4000); }

// ---------------------------------------------------------------- main loop
let ikMs = 0, lastIKOff = true;
const stats = { ik: [], step: [], frame: [], sim: [], last: performance.now(), fps: 0, frames: 0, fpsT: performance.now() };
let acc = 0, lastIn = { x: 0, z: 0, run: false }, lastStepMs = 0;
function record() { rec.push(agent.snapshot(), { in: { ...lastIn }, ms: lastStepMs, sword: opt.sword }); }
function packPose(pose) {
  const P = new Float32Array(75), Q = new Float32Array(100);
  for (let b = 0; b < 25; b++) { P.set(pose.P[b], 3 * b); Q.set(M.matrixToQuat(pose.R[b]), 4 * b); }
  return { P, Q };
}
function unpackPose(f) {
  const pose = { P: [], R: [] };
  for (let b = 0; b < 25; b++) { pose.P.push([f.P[3 * b], f.P[3 * b + 1], f.P[3 * b + 2]]); pose.R.push(M.quatToMatrix([f.Q[4 * b], f.Q[4 * b + 1], f.Q[4 * b + 2], f.Q[4 * b + 3]])); }
  if (f.cam) pose.cam = [f.cam[0], f.cam[1], f.cam[2]];
  return pose;
}
function storeFrame(item, a, pose, simPose, cubes, foc, weapons) {
  if (!item || item.frames.length >= 40) return;
  item.frames.push({ a, ...packPose(pose), sim: simPose ? packPose(simPose) : null, cam: pose.cam ? Float32Array.from(pose.cam) : null,
    ...(cubes && cubes.length ? { cubes } : {}), ...(weapons && weapons.length ? { weapons } : {}), ...(foc ? { foc: Float32Array.from(foc) } : {}) });
}
function frameAt(item, a) {  // the last frame shown at or before blend a (paused: the step's last frame)
  const f = item && item.frames;
  if (!f || !f.length) {  // a step that got no frame: the nearest one drawn (replays never recompute a pose)
    const i = rec.items.indexOf(item);
    for (let k = 1; i >= 0 && k < rec.length; k++) for (const j of [i - k, i + k]) { const g = rec.items[j]; if (g && g.frames.length) return j < i ? g.frames[g.frames.length - 1] : g.frames[0]; }
    return null;
  }
  let best = f[0];
  for (const x of f) if (x.a <= a + 1e-6) best = x;
  return best;
}
function stepLive() {
  lastIn = stick(); applyInput(lastIn);
  const t0 = performance.now();
  const nnSteps = opt.wall ? wallrun.preStep(agent, lastIn, STEP) : true;
  if (nnSteps) agent.step(lower, upper, STEP);
  const wm = agent.ctl ? agent.ctl.mode : 'ground';
  if (wm === 'ground' || wm === 'land') { wallrun.collide(agent); if (opt.ground) rootGravity(agent, STEP); }
  lastStepMs = performance.now() - t0; stats.step.push(lastStepMs);
  record();
  if (opt.autoReset && ++sinceReset >= opt.resetEvery) periodicReset();
}
// Root gravity: stand on the highest surface at most a step above the root; a grounded root also follows it down
// up to 25 cm per step (slopes, stairs); anything lower is a fall at 9.81 m/s².
function rootGravity(a, dt) {
  const r = a.curRoot, g = groundBelow(r[0], r[2], r[1]);
  if (r[1] <= g + 1e-6 || (!(a.vy < 0) && r[1] - g <= 0.25)) { r[1] = g; a.vy = 0; return; }
  a.vy -= 9.81 * dt; r[1] += a.vy * dt;
  if (r[1] <= g) { r[1] = g; a.vy = 0; }
}

record();
resize();
$('loading').remove();
// Frame-locked (GENERAL_WORKFLOW.md, Frame-locked time): every presented frame advances the game by exactly
// FRAME_DT (1/60 s, times the speed setting), like the game's fixed 60 Hz clock: the NN steps every other frame, the
// physics takes one 1/60 s step per frame. Frames are presented at most 60 times a second (on faster displays a frame
// waits for its due time); a frame that takes longer than 16.7 ms slows the game down instead of catching up.
const FRAME_DT = 1 / 60, FRAME_EARLY_MS = 3.5;
let prevT = performance.now(), lastShown = null, frameDue = 0;
function frame(now) {
  if (now < frameDue - FRAME_EARLY_MS) { requestAnimationFrame(frame); return; }  // the 60 fps cap
  frameDue = now - frameDue > 1000 * FRAME_DT ? now + 1000 * FRAME_DT : frameDue + 1000 * FRAME_DT;
  const dt = FRAME_DT; prevT = now;
  const f0 = performance.now();
  let shown, alpha = 1, cut = false;
  if (mode === 'live') {
    acc += dt * opt.speed;
    let n = 0;
    while (acc >= STEP && n++ < 4) {
      stepLive(); acc -= STEP;
      // a step that will not get a frame of its own (slow frame): its end pose still goes into the movie
      if (acc >= STEP && n < 4) storeFrame(rec.items[rec.length - 1], 1, finalPose(pairOf(-1), 1, STEP, false), simOn ? lastSim : null, null, follow.p);
    }
    if (acc >= STEP) acc %= STEP;
    alpha = Math.min(1, acc / STEP);
    shown = pairOf(-1);
  } else {
    const rate = playing ? 1 : (holdDir && now - holdSince > 250 ? holdDir : 0);
    if (rate) {
      playAcc += dt * opt.speed * 30 * Math.abs(rate);
      while (playAcc >= 1) { playAcc -= 1; cursor += playing ? 1 : rate; }
      const [ca, cb] = rec.range();
      if (playing && (cursor > cb || cursor < ca)) { cursor = ca; playAcc = 0; }  // Play loops the clip (start..end)
      if (cursor >= rec.length - 1) { cursor = rec.length - 1; if (playing) { playing = false; updateModeUI(); } }
      if (cursor < 0) cursor = 0;
    }
    alpha = playing ? playAcc : 1;
    cut = lastShown !== null && Math.abs(lastShown - cursor) > 1;
    lastShown = cursor;
    const item = rec.at(cursor), fr = frameAt(item, alpha);
    if (fr) {  // the movie: exactly what was shown live, nothing recomputed
      const pose = unpackPose(fr);
      drawPose(pose, item.s, item.sword, fr.sim ? unpackPose(fr.sim) : null); rootDraw(item.s, fr.a); drawCubes(fr.cubes); throwLab.draw(fr.weapons); replayCamera(pose, fr, dt, cut); renderer.render(scene, camera);
      stats.frame.push(performance.now() - f0); stats.frames++;
      if (now - stats.fpsT > 500) { stats.fps = stats.frames * 1000 / (now - stats.fpsT); stats.frames = 0; stats.fpsT = now; }
      hud(); drawTrack(); requestAnimationFrame(frame); return;
    }
    shown = pairOf(cursor);
  }
  if (mode === 'live') lastShown = null;
  const pose = finalPose(shown, alpha, mode === 'play' && !playing ? 0 : dt, cut);
  let simPose = null;
  let cubes = null, weapons = null;
  if (mode === 'live') throwLab.beforePhysics({ simOn, torso: pose.P[CUBE.bone] });
  if (mode === 'live' && simOn && sim) {  // the physical character follows the pose shown this frame
    if (simReset || sim.parked) { sim.reset(pose); simReset = false; } else stats.sim.push(sim.step(pose, dt * opt.speed));  // parked: cubes flew without it
    simPose = lastSim = sim.pose(pose);
    cubeFrame(pose); cubes = sim.cubeStates(); weapons = throwLab.afterPhysics();
  } else if (mode === 'live' && sim && (pendingThrow || (sim.cubes && sim.cubes.length) || throwLab.busy())) {  // sim mode off: cubes and weapons alone
    sim.park(); sim.stepFree(dt * opt.speed); cubeFrame(pose); cubes = sim.cubeStates(); weapons = throwLab.afterPhysics();
  }
  const foc = mode === 'live' ? updateCamera(pose, dt, cut) : (replayCamera(pose, null, dt, cut), null);
  if (mode === 'live') { lastLivePose = pose; storeFrame(rec.items[rec.length - 1], alpha, pose, simPose, cubes, foc, weapons); drawCubes(cubes); throwLab.draw(weapons); }
  drawPose(pose, shown.snap, mode === 'live' ? opt.sword : rec.at(cursor).sword, simPose);
  rootDraw(shown.snap, alpha);
  renderer.render(scene, camera);
  stats.frame.push(performance.now() - f0); stats.frames++;
  if (now - stats.fpsT > 500) { stats.fps = stats.frames * 1000 / (now - stats.fpsT); stats.frames = 0; stats.fpsT = now; }
  hud();
  drawTrack();
  requestAnimationFrame(frame);
}
const CAM_H = 1.15;  // the old target's height (pelvis + 0.25) when standing
let camWall = 0;
function finalPose(shown, alpha, dt, cut) {  // NN pose -> slope IK / wall run -> what is drawn
  let pose = blend(shown.pair, alpha);
  const sn = shown.snap, rootY = sn.prevPubRoot[1] + (sn.pubRoot[1] - sn.prevPubRoot[1]) * alpha;
  ikMs = 0;
  const wmode = sn.ctl ? sn.ctl.mode : 'ground', fdt = dt;
  if (wmode === 'wall' || wmode === 'slide') {
    const toe = [24, 40].map((o) => sn.prevPub[o] + (sn.pub[o] - sn.prevPub[o]) * alpha);
    const pp = sn.prevPin || sn.pin, pin = [0, 1].map((k) => pp[k] + (sn.pin[k] - pp[k]) * alpha);
    const v = sn.mover.velocity, sp = Math.hypot(v.x, v.z), fwd = sp > 0.3 ? [v.x / sp, 0, v.z / sp] : [0, 0, 1];
    const t0 = performance.now();
    pose = wallrun.render(pose, sn, alpha, fdt, cut, toe, pin, fwd) || pose;
    ikMs = performance.now() - t0; stats.ik.push(ikMs); lastIKOff = true;
  } else if (opt.ik && !(sn.vy < 0)) {
    terrainHint = rootY;
    const toe = [24, 40].map((o) => sn.prevPub[o] + (sn.pub[o] - sn.prevPub[o]) * alpha);
    const t0 = performance.now();
    const pp = sn.prevPin || sn.pin, pin = [0, 1].map((k) => pp[k] + (sn.pin[k] - pp[k]) * alpha);
    const v = sn.mover.velocity, sp = Math.hypot(v.x, v.z), yaw = sn.prevPubYaw + M.wrapAngle(sn.pubYaw - sn.prevPubYaw) * alpha;
    const fwd = sp > 0.3 ? [v.x / sp, 0, v.z / sp] : [Math.sin(yaw), 0, Math.cos(yaw)];
    pose = slopeIK.solve(pose, toe, rootY, terrain, fdt, cut || lastIKOff, pin, fwd);
    ikMs = performance.now() - t0; stats.ik.push(ikMs);
    lastIKOff = false;
  } else lastIKOff = true;
  if (wmode === 'land') pose = wallrun.blendLand(pose, sn, alpha, fdt);
  // camera target: the root (+ CAM_H) on the ground; on the wall the pelvis (the wall run's root is not where the body
  // is), eased in and out over ~0.2 s so the switch doesn't jump
  const root = M.lerp3(sn.prevPubRoot, sn.pubRoot, alpha), onWall = wmode === 'wall' || wmode === 'slide' ? 1 : 0;
  camWall = cut ? onWall : camWall + (onWall - camWall) * (1 - Math.exp(-fdt / 0.2));
  const pel = pose.P[0];
  pose.cam = M.lerp3([root[0], rootY + CAM_H, root[2]], [pel[0], pel[1] + 0.25, pel[2]], camWall);
  return pose;
}
const tiltDeg = (l) => (Math.acos(M.clamp(l.normal[1], -1, 1)) * l.w * 180 / Math.PI).toFixed(0);
// The viewport shows only the fps, and the frame number in replay (the recording's 30 Hz step, as in sent clips).
function hud() {
  const avg = (a) => (a.length ? a.reduce((x, y) => x + y, 0) / a.length : 0);
  if (stats.sim.length > 120) stats.sim.splice(0, stats.sim.length - 120);
  $('hud').textContent = `${stats.fps.toFixed(0)} fps` + (mode === 'play' ? `\nframe ${cursor + rec.dropped} / ${rec.length - 1 + rec.dropped}` : '');
  if (simOn && stats.sim.length) $('simCost').textContent = `${avg(stats.sim).toFixed(2)} ms / frame`;
  const [a, b] = rec.range();
  $('rinfo').textContent = `clip ${timeOf(a)} → ${timeOf(b)} (${((b - a) / 30).toFixed(1)} s)`;
  if (stats.frames % 6 === 0 && $('opts').classList.contains('open')) throwLab.hud();  // the Lab tab's readout, 10 times a second
}
function hudFull(s, pose) {  // the former HUD (kept for debugging from the console: minilab.hudFull)
  const avg = (a) => (a.length ? a.reduce((x, y) => x + y, 0) / a.length : 0), mx = (a) => (a.length ? Math.max(...a) : 0);
  if (stats.step.length > 60) stats.step.splice(0, stats.step.length - 60);
  if (stats.frame.length > 120) stats.frame.splice(0, stats.frame.length - 120);
  const m = s.mover, sp = Math.hypot(m.velocity.x, m.velocity.z), g = ground(s.pubRoot[0], s.pubRoot[2]);
  if (stats.ik.length > 120) stats.ik.splice(0, stats.ik.length - 120);
  const gap = [0, 1].map((li) => Math.min(...slopeIK.sole(li, pose.P, pose.R).map((p) => p[1] - terrain(p[0], p[2]))) * 100);
  $('hud').textContent = [
    `${stats.fps.toFixed(0)} fps · frame ${avg(stats.frame).toFixed(2)} ms · NN step ${avg(stats.step).toFixed(2)} ms (max ${mx(stats.step).toFixed(2)}) at 30 Hz`,
    `${s.intent.mode ? 'run ' : 'walk'} ${sp.toFixed(2)} m/s · ${ResponseName[m.response]} · yaw ${(s.pubYaw * 180 / Math.PI).toFixed(0)}°${(mode === 'live' ? opt.sword : rec.at(cursor).sword) ? ' · sword drawn' : ''}`,
    `pins L ${s.pin[0].toFixed(2)} R ${s.pin[1].toFixed(2)} · sole above ground L ${gap[0].toFixed(1)} R ${gap[1].toFixed(1)} cm`,
    pose.wall ? (pose.wall.mode === 'slide' && pose.info && pose.info.hands
      ? `WALL slide · height ${pose.wall.height.toFixed(2)} m · pelvis ${pose.info.dist.toFixed(2)} m from the wall · palms L ${pose.info.hands[0].w > 0.9 && pose.info.hands[0].gap < 0.004 ? 'on' : 'off'} R ${pose.info.hands[1].w > 0.9 && pose.info.hands[1].gap < 0.004 ? 'on' : 'off'} · ${(avg(stats.ik) * 1000).toFixed(0)} µs`
      : `WALL ${pose.wall.mode} · height ${pose.wall.height.toFixed(2)} m · surface tilt ${(pose.wall.tilt * 180 / Math.PI).toFixed(0)}° · ${(avg(stats.ik) * 1000).toFixed(0)} µs`) : '',
    pose.info && pose.info.hands ? 'slide pose (the Foot IK lab\'s)' : pose.info ? `slope IK ${(avg(stats.ik) * 1000).toFixed(0)} µs · pelvis ${(pose.info.pelvis * 100).toFixed(1)} cm · foot tilt L ${tiltDeg(pose.info.legs[0])}° R ${tiltDeg(pose.info.legs[1])}°` : 'slope IK off',
    `root height ${s.pubRoot[1].toFixed(2)} m${(s.vy || 0) < -0.01 ? ` · falling ${(-s.vy).toFixed(1)} m/s` : ''} · under: ${g.surface} ${g.h.toFixed(2)} m · ${sceneInfo.label}`,
    `${mode === 'play' ? 'step ' + timeOf(cursor) + ' / ' + timeOf(rec.length - 1) : 'recording ' + timeOf(rec.length - 1)}`,
  ].join('\n');
}
updateModeUI();
requestAnimationFrame(frame);
function place(x, z, yawDeg = 0) {  // automation: put the character standing on the terrain at (x, z)
  const y = groundBelow(x, z, 100); agent.reset([x, y, z], yawDeg * Math.PI / 180); slopeIK.reset(); wallrun.ik.reset(); rec.clear(); poseCache.clear(); follow.p = null; camWall = 0; simReset = true; record();
}
window.minilab = { agent, rec, rig, opt, stats, place, camera, rootDraw, get mode() { return mode; }, get cursor() { return cursor; }, held, clipData, enterPlayback, set drive(v) { drive = v; }, get drive() { return drive; }, exitPlayback, orbit, hudFull, get skins() { return skins; }, get sim() { return sim; }, get simOn() { return simOn; }, toggleSim, throwCube, toggleFreeCam, get freeCam() { return freeCam; }, get follow() { return follow; }, set camRoot(v) { camRoot = v; }, set camTrace(v) { camTrace = v; }, get camTrace() { return camTrace; }, throwLab };
