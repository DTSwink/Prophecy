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
import { Sitter, randomChair, buildChair, setChair, chairFrame } from './sit.js';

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
const opt = { ground: true, calf: true, horizon: true, sword: false, boxes: false, speed: store.get('speed', 1), ik: true, wall: true, mag: store.get('mag', 1), display: store.get('display', 'colliders') };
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
// lab/sitting: the chair, and the sit state machine (Space: sit / unsit, Enter: move the chair)
const sitter = new Sitter(), chairMesh = buildChair(THREE, scene);
setChair(chairMesh, sitter.chair);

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
function updateCamera(pose, dt, cut) {
  const pel = pose.P[0], f = follow.update([pel[0], pel[1] + 0.25, pel[2]], dt, cut), cp = Math.cos(orbit.pitch);
  camera.position.set(f[0] + orbit.dist * cp * Math.sin(orbit.yaw), f[1] + orbit.dist * Math.sin(orbit.pitch), f[2] + orbit.dist * cp * Math.cos(orbit.yaw));
  camera.lookAt(f[0], f[1], f[2]);
  sun.position.set(f[0] + 5, f[1] + 14, f[2] - 7); sun.target.position.set(f[0], f[1], f[2]);
}
// ---------------------------------------------------------------- lab/sitting: Edit pose
// "✎ Edit pose" button: while sitting, drag a handle (hands, knees, feet, hips, chest) to edit the seated target. The
// edits are part of the seated pose itself (sit.js PoseEdit: the sit-down ends exactly on them, the stand-up starts
// from them), the drawn pose follows them with a spring, and they are kept in this browser.
sitter.edit.load(store.get('sitEdit', null));
const EDIT_HANDLES = [['hand_l', 'hand', 0], ['hand_r', 'hand', 1], ['calf_l', 'knee', 0], ['calf_r', 'knee', 1],
  ['foot_l', 'foot', 0], ['foot_r', 'foot', 1], ['pelvis', 'pelvis', 0], ['spine_05', 'chest', 0]]
  .map(([name, kind, side]) => ({ name, kind, side, bone: rig.names.indexOf(name) })).filter((h) => h.bone >= 0);
const handleGeo = new THREE.SphereGeometry(0.03, 16, 12);
const handleMeshes = EDIT_HANDLES.map(() => {
  const m = new THREE.Mesh(handleGeo, new THREE.MeshBasicMaterial({ color: 0xe0b44c, depthTest: false, transparent: true, opacity: 0.9 }));
  m.renderOrder = 999; m.visible = false; scene.add(m); return m;
});
let editMode = false, editDrag = null, editHover = -1, lastDrawn = null, editHintText = '';
const editVisible = () => editMode && mode === 'live' && sitter.editable && !!lastDrawn;
function updateHandles(pose) {
  lastDrawn = pose;
  const vis = editVisible();
  handleMeshes.forEach((m, i) => {
    m.visible = vis; if (!vis) return;
    const p = pose.P[EDIT_HANDLES[i].bone], on = i === editHover || (editDrag && editDrag.h === i);
    m.position.set(p[0], p[1], p[2]); m.material.color.setHex(on ? 0xffffff : 0xe0b44c); m.scale.setScalar(on ? 1.4 : 1);
  });
  const hint = !editMode ? '' : mode !== 'live' ? 'Edit pose: back to live to edit' : !sitter.editable ? 'Edit pose: sit first (Space), then drag the yellow handles'
    : 'Edit pose: drag the yellow handles (hands, knees, feet, hips, chest) · hips and feet slide on the floor · knees turn around the leg';
  if (hint !== editHintText) { editHintText = hint; $('editHint').textContent = hint; $('editHint').style.display = hint ? 'block' : 'none'; }
}
function handleScreen(i) {  // screen position (client px) of handle i, or null behind the camera
  const r = canvas.getBoundingClientRect(), p = lastDrawn.P[EDIT_HANDLES[i].bone], v = new THREE.Vector3(p[0], p[1], p[2]).project(camera);
  return v.z > 1 ? null : [r.left + (v.x + 1) / 2 * r.width, r.top + (1 - v.y) / 2 * r.height];
}
function pickHandle(cx, cy) {
  if (!editVisible()) return -1;
  let best = -1, bd = 18;  // px
  EDIT_HANDLES.forEach((h, i) => { const s = handleScreen(i); if (!s) return; const d = Math.hypot(s[0] - cx, s[1] - cy); if (d < bd) { bd = d; best = i; } });
  return best;
}
function rayAt(cx, cy) {
  const r = canvas.getBoundingClientRect(), rc = new THREE.Raycaster();
  rc.setFromCamera({ x: (cx - r.left) / r.width * 2 - 1, y: -((cy - r.top) / r.height) * 2 + 1 }, camera);
  return rc.ray;
}
function hitPlane(ray, n, p0) {
  const d = ray.direction, o = ray.origin, den = d.x * n[0] + d.y * n[1] + d.z * n[2];
  if (Math.abs(den) < 1e-6) return null;
  const t = ((p0[0] - o.x) * n[0] + (p0[1] - o.y) * n[1] + (p0[2] - o.z) * n[2]) / den;
  return t > 0 ? [o.x + d.x * t, o.y + d.y * t, o.z + d.z * t] : null;
}
// a drag moves the handle on a plane through it: the floor plane for the hips and feet, else facing the camera
function startEdit(i, cx, cy, id) {
  const h = EDIT_HANDLES[i], P = lastDrawn.P, p0 = [...P[h.bone]], cf = new THREE.Vector3(); camera.getWorldDirection(cf);
  const n = h.kind === 'foot' || h.kind === 'pelvis' ? [0, 1, 0] : [cf.x, cf.y, cf.z], leg = rig.limbs[h.side];
  editDrag = { h: i, id, n, p0, w0: hitPlane(rayAt(cx, cy), n, p0) || p0, start: Float64Array.from(sitter.edit.target), frame: chairFrame(sitter.chair),
    hip: [...P[leg.start]], ankle: [...P[leg.end]], pelvis: [...P[0]] };
}
function moveEdit(cx, cy) {
  const d = editDrag, h = EDIT_HANDLES[d.h], w = hitPlane(rayAt(cx, cy), d.n, d.p0);
  if (!w) return;
  const D = M.sub(w, d.w0), { f, r } = d.frame, df = M.dot(D, f), dr = M.dot(D, r), E = sitter.edit, S = d.start;
  if (h.kind === 'hand') { const o = 4 + 3 * h.side; E.set(o, S[o] + df); E.set(o + 1, S[o + 1] + dr); E.set(o + 2, S[o + 2] + D[1]); }
  else if (h.kind === 'foot') { const o = 10 + 2 * h.side; E.set(o, S[o] + df); E.set(o + 1, S[o + 1] + dr); }
  else if (h.kind === 'pelvis') { E.set(0, S[0] + df); E.set(1, S[1] + dr); }
  else if (h.kind === 'chest') { const ht = Math.max(0.2, d.p0[1] - d.pelvis[1]); E.set(2, S[2] + Math.atan2(df, ht)); E.set(3, S[3] + Math.atan2(dr, ht)); }
  else if (h.kind === 'knee') {  // the knee turns around the hip-ankle line, towards the mouse
    const ax = M.safeNormal(M.sub(d.ankle, d.hip)), side = (v) => { const q = M.sub(v, d.hip); return M.safeNormal(M.sub(q, M.scale(ax, M.dot(q, ax)))); };
    const u0 = side(d.p0), u1 = side(M.add(d.p0, D)), o = 14 + h.side;
    E.set(o, S[o] + Math.atan2(M.dot(ax, M.cross(u0, u1)), M.dot(u0, u1)));
  }
}
function setEditMode(on) {
  editMode = on; editDrag = null; editHover = -1; canvas.style.cursor = '';
  document.body.classList.toggle('editing', on); $('editBtn').classList.toggle('on', on);
}
$('editBtn').onclick = () => { setEditMode(!editMode); $('editBtn').blur(); };
$('editReset').onclick = () => { sitter.edit.reset(); store.set('sitEdit', Array.from(sitter.edit.target)); $('editReset').blur(); };

let drag = null;
// Orbit drag with pointer capture: the browser must never start a native drag of the canvas (the "no entry" cursor,
// after which the button release is lost and the camera keeps following the mouse), and a capture lost to the page
// (another window, the claude.ai frame) ends the drag. The orbit is saved once, at the end of the drag.
canvas.addEventListener('pointerdown', (e) => {
  if (e.button !== 0) return;
  e.preventDefault(); canvas.focus();
  try { canvas.setPointerCapture(e.pointerId); } catch (err) { /* not capturable */ }
  const hi = pickHandle(e.clientX, e.clientY);
  if (hi >= 0) { startEdit(hi, e.clientX, e.clientY, e.pointerId); canvas.style.cursor = 'grabbing'; return; }  // Edit pose
  drag = { x: e.clientX, y: e.clientY, id: e.pointerId };
});
canvas.addEventListener('pointermove', (e) => {
  if (editDrag && e.pointerId === editDrag.id) { if (!(e.buttons & 1)) { endDrag(); return; } moveEdit(e.clientX, e.clientY); return; }
  if (!drag && editMode) { editHover = pickHandle(e.clientX, e.clientY); canvas.style.cursor = editHover >= 0 ? 'grab' : ''; }
  if (!drag || e.pointerId !== drag.id) return;
  if (!(e.buttons & 1)) { endDrag(); return; }  // the release happened outside where we could see it
  orbit.yaw -= (e.clientX - drag.x) * 0.006; orbit.pitch = Math.max(-0.3, Math.min(1.4, orbit.pitch + (e.clientY - drag.y) * 0.006));
  drag.x = e.clientX; drag.y = e.clientY;
});
function endDrag() {
  if (editDrag) { editDrag = null; store.set('sitEdit', Array.from(sitter.edit.target)); canvas.style.cursor = editHover >= 0 ? 'grab' : ''; }
  if (!drag) return; drag = null; store.set('orbit', orbit);
}
for (const ev of ['pointerup', 'pointercancel', 'lostpointercapture']) canvas.addEventListener(ev, endDrag);
window.addEventListener('blur', endDrag);
canvas.addEventListener('dragstart', (e) => e.preventDefault());
canvas.addEventListener('contextmenu', (e) => e.preventDefault());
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
function applyInput(s) { agent.setInput(s.x, s.z, s.run, s.facing !== undefined ? s.facing : Math.hypot(s.x, s.z) > 1e-6 ? Math.atan2(s.x, s.z) : null); }

// ---------------------------------------------------------------- sim mode (js/sim.js), options panel
let sim = null, simOn = false, simReset = true, showTarget = true, lastSim = null;
createSim(physics, rig).then((s) => { sim = s; sim.mode = opt.mag; $('simCost').textContent = 'ready'; }).catch((e) => { $('simCost').textContent = 'failed: ' + e.message; });
function toggleSim() {
  if (!sim) { toast('physics still loading'); return; }
  simOn = !simOn; simReset = true; lastSim = null;
  toast(simOn ? 'sim mode on' : 'sim mode off'); updatePanel();
}
function updatePanel() {
  const pill = (id, on, a, b) => { $(id).textContent = on ? a : b; $(id).classList.toggle('on', on); };
  pill('simState', simOn, 'on', 'off'); pill('tgtState', showTarget, 'shown', 'hidden'); pill('swordState', opt.sword, 'drawn', 'away');
  $('magOut').textContent = opt.mag.toFixed(2);
}
$('magMode').value = String(opt.mag);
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
$('display').addEventListener('change', () => { opt.display = $('display').value; store.set('display', opt.display); ensureSkin(opt.display); $('display').blur(); });
function setOptions(open) { $('opts').classList.toggle('open', open); }
$('optsBtn').addEventListener('click', () => { setOptions(!$('opts').classList.contains('open')); $('optsBtn').blur(); });
$('optsClose').addEventListener('click', () => setOptions(false));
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
  if (document.body.classList.contains('replay') !== show) { document.body.classList.toggle('replay', show); if (!show) $('rbar').classList.remove('naming'); resize(); }
  $('mode').textContent = mode === 'live' ? 'LIVE' : (playing ? 'PLAYBACK ▶' : 'PLAYBACK');
  $('mode').className = mode === 'live' ? '' : 'play';
  $('rplay').textContent = playing ? '❚❚ Pause' : '▶ Play';
}
const timeOf = (i) => ((i + rec.dropped) / 30).toFixed(2) + ' s';

window.addEventListener('keydown', (e) => {
  if (e.target === $('note')) return;
  if (['Space', 'ArrowLeft', 'ArrowRight', 'ArrowUp', 'ArrowDown', 'Tab'].includes(e.code)) e.preventDefault();
  if (e.code === 'ArrowLeft' || e.code === 'ArrowRight') {
    if (e.repeat) return;
    const d = e.code === 'ArrowLeft' ? -1 : 1;
    if (mode === 'live') { if (d > 0) return; enterPlayback(rec.length - 1); }
    playing = false; cursor = Math.max(0, Math.min(rec.length - 1, cursor + d)); holdDir = d; holdSince = performance.now(); playAcc = 0; updateModeUI();
    return;
  }
  if (e.repeat) return;
  if (e.code === 'Space' && mode === 'live') { const m = sitter.toggle(agent); if (m !== 'approach') { slopeIK.reset(); poseCache.clear(); } toast(m === 'approach' ? 'going to sit' : m === 'stand' ? 'stand up' : 'stop'); return; }
  if ((e.code === 'Enter' || e.code === 'NumpadEnter') && mode === 'live') { sitter.reset(); sitter.chair = randomChair(agent.curRoot); setChair(chairMesh, sitter.chair); toast('chair moved'); return; }
  if (e.code === 'Space' && mode === 'play') { playing = !playing; const [ca, cb] = rec.range(); if (playing && (cursor >= cb || cursor < ca)) cursor = ca; playAcc = 0; updateModeUI(); return; }
  if (e.code === 'IntlBackslash' || e.key === '<' || e.key === '>' || e.code === 'Escape') { if (mode === 'play') { exitPlayback(); e.preventDefault(); } return; }  // < on AZERTY
  if (e.code === 'ControlRight') { if (mode === 'live') setSword(!opt.sword); e.preventDefault(); return; }
  if (e.code === 'Tab') { e.preventDefault(); if (mode === 'live') toggleSim(); return; }
  if (e.code === 'KeyH') { showTarget = !showTarget; updatePanel(); return; }
  if (e.code === 'BracketLeft' || e.key === '[') { markIn(); return; }
  if (e.code === 'BracketRight' || e.key === ']') { markOut(); return; }
  if (e.code === 'KeyR' && !e.ctrlKey) { reset(); return; }
  held.add(e.code);
});
window.addEventListener('keyup', (e) => { held.delete(e.code); if ((e.code === 'ArrowLeft' && holdDir < 0) || (e.code === 'ArrowRight' && holdDir > 0)) holdDir = 0; });
window.addEventListener('blur', () => { held.clear(); holdDir = 0; });
function markIn() { const i = mode === 'play' ? cursor : rec.length - 1; rec.trimIn = i; toast('clip start ' + timeOf(i)); }
function markOut() { const i = mode === 'play' ? cursor : rec.length - 1; rec.trimOut = i; toast('clip end ' + timeOf(i)); }
$('rback').onclick = () => { if (mode === 'live') enterPlayback(rec.length - 2); else enterPlayback(cursor - 1); };
$('rfwd').onclick = () => { if (mode === 'play') enterPlayback(cursor + 1); };
$('rplay').onclick = () => { const [ca, cb] = rec.range(); if (mode === 'live') enterPlayback(ca); playing = !playing; if (playing && (cursor >= cb || cursor < ca)) cursor = ca; playAcc = 0; updateModeUI(); };
$('rlive').onclick = () => { if (mode === 'play') exitPlayback(); };
$('rin').onclick = markIn; $('rout').onclick = markOut;
$('reset').onclick = () => { reset(); $('reset').blur(); };
function reset() { sitter.reset(); sitter.chair = new Sitter().chair; setChair(chairMesh, sitter.chair); agent.reset([0, 0, 0], 0); slopeIK.reset(); wallrun.ik.reset(); rec.clear(); poseCache.clear(); exitPlayback(); follow.p = null; simReset = true; record(); }

// timeline
const rc = $('rcanvas'), rtrack = $('rtrack');
let scrub = null;
function trackIndex(e) { const r = rtrack.getBoundingClientRect(); return Math.round((e.clientX - r.left) / r.width * (rec.length - 1)); }
rtrack.addEventListener('mousedown', (e) => {
  if (!rec.length) return;
  const i = trackIndex(e), [a, b] = rec.range(), px = (rec.length - 1) / Math.max(1, rtrack.clientWidth) * 6;
  scrub = Math.abs(i - a) < px ? 'in' : Math.abs(i - b) < px ? 'out' : 'cursor';
  if (scrub === 'cursor') { enterPlayback(i); playing = false; updateModeUI(); }
});
window.addEventListener('mousemove', (e) => {
  if (!scrub) return;
  const i = Math.max(0, Math.min(rec.length - 1, trackIndex(e)));
  if (scrub === 'in') rec.trimIn = i; else if (scrub === 'out') rec.trimOut = i; else enterPlayback(i);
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
$('send').onclick = () => { $('rbar').classList.add('naming'); $('note').focus(); };
$('note').addEventListener('keydown', async (e) => {
  if (e.key === 'Escape') { $('rbar').classList.remove('naming'); $('note').blur(); return; }
  if (e.key !== 'Enter') return;
  const note = $('note').value.trim(); $('rbar').classList.remove('naming'); $('note').blur();
  await sendClip(note);
});
function clipData(note) {
  const [a, b] = rec.range();
  const plain = (s) => Object.fromEntries(Object.entries(s).map(([k, v]) => [k, v instanceof Float64Array ? Array.from(v) : v]));
  const r4 = (v) => Math.round(v * 1e4) / 1e4;
  const steps = [];
  for (let i = a; i <= b; i++) {
    const it = rec.at(i), { pair } = pairOf(i), s = it.s;
    steps.push({ i: i + rec.dropped, t: r4((i + rec.dropped) / 30), input: it.in, intent: s.intent, mover: s.mover, root: s.pubRoot.map(r4), yaw: r4(s.pubYaw),
      pin: s.pin.map(r4), frameMs: r4(it.ms), sword: !!it.sword, wall: s.ctl && s.ctl.mode !== 'ground' ? { mode: s.ctl.mode, tilt: r4(s.ctl.tilt || 0), h: r4(s.ctl.h || 0) } : undefined,
      sit: it.sit, world: pair[1].P.map((p) => p.map(r4)),
      shown: it.frames.map((f) => ({ a: r4(f.a), P: Array.from(f.P, r4), Q: Array.from(f.Q, (v) => Math.round(v * 1e5) / 1e5),
        ...(f.sim ? { sim: { P: Array.from(f.sim.P, r4), Q: Array.from(f.sim.Q, (v) => Math.round(v * 1e5) / 1e5) } } : {}) })) });
  }
  return { app: 'minilab', version: 1, created: new Date().toISOString(), note, hz: 30, range: [a + rec.dropped, b + rec.dropped],
    bones: rig.names, settings: agentOpts(), rootGravity: opt.ground, wallRun: opt.wall, scene: SHAPES,
    checkpoints: contract.source, start: plain(rec.at(a).s), steps,
    shownFrames: 'steps[].shown: the frames shown on screen during that step (a = blend 0..1 to the next step; P = 25 bone positions x,y,z, Q = 25 quaternions x,y,z,w (Unreal convention, row matrices), lab world Y up, metres)',
    howToReplay: 'restore start into an Agent, then for each later step setInput from input (stick x/z, run, facing) and step(); poses are NN-ground points (Y up, metres) in bones order; during a wall run they are the unfolded ground, mapped to the wall by WallRun.render' };
}
// Send to Claude: the local lab server (MiniLab.cmd) saves into Saved/MiniLab/clips; on the published page the clip
// goes to the page's own storage, which Claude reads directly. A download is the last resort.
const local = /^(127\.0\.0\.1|localhost)$/.test(location.hostname);
async function sendClip(note) {
  const clip = clipData(note), body = JSON.stringify(clip);
  if (local) {
    try {
      const r = await fetch('clip', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body });
      if (!r.ok) throw new Error(r.status);
      const j = await r.json(); toast('sent to Claude: ' + j.file); return;
    } catch (e) { /* fall through */ }
  }
  try {
    const claude = window.claude, assets = claude && await claude.use('assets'), db = claude && await claude.use('db');
    if (!assets) throw new Error('no storage');
    const up = await assets.upload(new Blob([body], { type: 'application/json' }), { type: 'application/json' });
    const id = new Date().toISOString().replace(/[:.]/g, '-');
    if (db) await db.doc('clips/' + id).set({ note, created: clip.created, asset: up.id, range: clip.range, steps: clip.steps.length });
    toast('sent to Claude: clip ' + id); return;
  } catch (e) { console.warn('clip storage', e); }
  const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([body], { type: 'application/json' }));
  a.download = 'minilab-clip.json'; a.click(); toast('could not reach Claude from here: clip downloaded instead');
}
let toastTimer = 0;
function toast(t) { $('msg').textContent = t; clearTimeout(toastTimer); toastTimer = setTimeout(() => { $('msg').textContent = ''; }, 4000); }

// ---------------------------------------------------------------- main loop
let ikMs = 0, lastIKOff = true;
const stats = { ik: [], step: [], frame: [], sim: [], sit: [], last: performance.now(), fps: 0, frames: 0, fpsT: performance.now() };
let acc = 0, lastIn = { x: 0, z: 0, run: false }, lastStepMs = 0;
function record() { rec.push(agent.snapshot(), { in: { ...lastIn }, ms: lastStepMs, sword: opt.sword, sit: sitter.state() }); }
function packPose(pose) {
  const P = new Float32Array(75), Q = new Float32Array(100);
  for (let b = 0; b < 25; b++) { P.set(pose.P[b], 3 * b); Q.set(M.matrixToQuat(pose.R[b]), 4 * b); }
  return { P, Q };
}
function unpackPose(f) {
  const pose = { P: [], R: [] };
  for (let b = 0; b < 25; b++) { pose.P.push([f.P[3 * b], f.P[3 * b + 1], f.P[3 * b + 2]]); pose.R.push(M.quatToMatrix([f.Q[4 * b], f.Q[4 * b + 1], f.Q[4 * b + 2], f.Q[4 * b + 3]])); }
  return pose;
}
function storeFrame(item, a, pose, simPose) {
  if (!item || item.frames.length >= 40) return;
  item.frames.push({ a, ...packPose(pose), sim: simPose ? packPose(simPose) : null });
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
  lastIn = sitter.steering ? sitter.steer(agent) : stick(); applyInput(lastIn);
  const t0 = performance.now();
  const nnSteps = opt.wall ? wallrun.preStep(agent, lastIn, STEP) : true;
  if (nnSteps) agent.step(lower, upper, STEP);
  const wm = agent.ctl ? agent.ctl.mode : 'ground';
  if (wm === 'ground' || wm === 'land') { wallrun.collide(agent); if (opt.ground) rootGravity(agent, STEP); }
  sitter.step(agent, STEP);
  lastStepMs = performance.now() - t0; stats.step.push(lastStepMs);
  record();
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
let prevT = performance.now(), lastShown = null;
function frame(now) {
  const dt = Math.min(0.1, (now - prevT) / 1000); prevT = now;
  const f0 = performance.now();
  let shown, alpha = 1, cut = false;
  if (mode === 'live') {
    sitter.edit.tick(dt);  // Edit pose spring (real time: it follows the mouse at any sim speed)
    acc += dt * opt.speed;
    let n = 0;
    while (acc >= STEP && n++ < 4) {
      stepLive(); acc -= STEP;
      // a step that will not get a frame of its own (slow frame): its end pose still goes into the movie
      if (acc >= STEP && n < 4) storeFrame(rec.items[rec.length - 1], 1, finalPose(pairOf(-1), 1, STEP, false), simOn ? lastSim : null);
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
      if (item.sit) setChair(chairMesh, item.sit.chair);
      drawPose(pose, item.s, item.sword, fr.sim ? unpackPose(fr.sim) : null); updateHandles(pose); updateCamera(pose, playing ? dt : 0, cut); renderer.render(scene, camera);
      stats.frame.push(performance.now() - f0); stats.frames++;
      if (now - stats.fpsT > 500) { stats.fps = stats.frames * 1000 / (now - stats.fpsT); stats.frames = 0; stats.fpsT = now; }
      hud(); drawTrack(); requestAnimationFrame(frame); return;
    }
    shown = pairOf(cursor);
  }
  if (mode === 'live') { lastShown = null; setChair(chairMesh, sitter.chair); }
  const pose = finalPose(shown, alpha, mode === 'play' && !playing ? 0 : dt, cut);
  let simPose = null;
  if (mode === 'live' && simOn && sim) {  // the physical character follows the pose shown this frame
    if (simReset) { sim.reset(pose); simReset = false; } else stats.sim.push(sim.step(pose, dt * opt.speed));
    simPose = lastSim = sim.pose(pose);
  }
  if (mode === 'live') storeFrame(rec.items[rec.length - 1], alpha, pose, simPose);
  drawPose(pose, shown.snap, mode === 'live' ? opt.sword : rec.at(cursor).sword, simPose);
  updateHandles(pose);
  updateCamera(pose, mode === 'play' && !playing ? 0 : dt, cut);
  renderer.render(scene, camera);
  stats.frame.push(performance.now() - f0); stats.frames++;
  if (now - stats.fpsT > 500) { stats.fps = stats.frames * 1000 / (now - stats.fpsT); stats.frames = 0; stats.fpsT = now; }
  hud();
  drawTrack();
  requestAnimationFrame(frame);
}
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
  if (sn === agent && sitter.active) {  // lab/sitting: the sit-down blend on top of the NN pose (live only; replays are movies)
    const t0 = performance.now(), yaw = sn.prevPubYaw + M.wrapAngle(sn.pubYaw - sn.prevPubYaw) * alpha;
    pose = sitter.pose(rig, pose, yaw, alpha); stats.sit.push(performance.now() - t0);
  }
  return pose;
}
const tiltDeg = (l) => (Math.acos(M.clamp(l.normal[1], -1, 1)) * l.w * 180 / Math.PI).toFixed(0);
// The viewport shows only the fps, and the frame number in replay (the recording's 30 Hz step, as in sent clips).
function hud() {
  const avg = (a) => (a.length ? a.reduce((x, y) => x + y, 0) / a.length : 0);
  if (stats.sim.length > 120) stats.sim.splice(0, stats.sim.length - 120);
  if (stats.sit.length > 120) stats.sit.splice(0, stats.sit.length - 120);
  $('hud').textContent = `${stats.fps.toFixed(0)} fps` + (mode === 'play' ? `\nframe ${cursor + rec.dropped} / ${rec.length - 1 + rec.dropped}` : '');
  if (simOn && stats.sim.length) $('simCost').textContent = `${avg(stats.sim).toFixed(2)} ms / frame`;
  const [a, b] = rec.range();
  $('rinfo').textContent = `clip ${timeOf(a)} → ${timeOf(b)} (${((b - a) / 30).toFixed(1)} s)`;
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
  const y = groundBelow(x, z, 100); agent.reset([x, y, z], yawDeg * Math.PI / 180); slopeIK.reset(); wallrun.ik.reset(); rec.clear(); poseCache.clear(); follow.p = null; simReset = true; record();
}
window.minilab = { agent, rec, rig, opt, stats, place, sitter, chairMesh, setEditMode, get editMode() { return editMode; }, editHandles: () => EDIT_HANDLES.map((h, i) => ({ name: h.name, at: lastDrawn ? handleScreen(i) : null })), setChair: (c) => { sitter.chair = c; setChair(chairMesh, c); }, get mode() { return mode; }, get cursor() { return cursor; }, held, clipData, enterPlayback, set drive(v) { drive = v; }, get drive() { return drive; }, exitPlayback, orbit, hudFull, get skins() { return skins; }, get sim() { return sim; }, get simOn() { return simOn; }, toggleSim };
