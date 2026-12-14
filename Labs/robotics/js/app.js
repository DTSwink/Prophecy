import * as M from './math.js';
import { MLP } from './mlp.js';
import { Rig, Agent, STEP, ROOT_BALANCE, LEFT_HAND_LEEWAY, ROOT_LIMITS, ROOT_PELVIS_BOUNDS } from './runtime.js';
import { ResponseName, YAW_LIMITS } from './mover.js';
import { SHAPES, ground, groundBelow, build } from './scene.js';
import { Recorder, fetchBin } from './recorder.js';
import { footGeometry, SlopeIK } from './footik.js';
import { WallRun } from './wallrun.js';
import { createSim, SIM_HZ, SIM_FLOOR_FRICTION, JOINT_DAMPING } from './sim.js';
import { loadSkin, SkinView } from './skin.js';
import { Cylinder, limbShapes } from './cylinder.js';
import { cubeHit } from './hits.js';
import { CruiseModel, features as cruiseFeatures, GROUPS as CRUISE_GROUPS, GROUP_LABELS as CRUISE_LABELS } from './cruise.js';
import { loadRobot, trainToBone, W as robotW } from './robot.js';
import { RobotView, BoneMap, packRobot, blendRobot, robotRoot } from './robotview.js';
import { RootInertia } from './rootinertia.js';
import { animRootXZ } from './rootoffset.js';
import { SlashModel } from './slash.js';
import { Attacker, ATTACKS, TARGET_BONES, BP_TRIM, BP_EXTRA_REACH_CM, strikerSpecs, strikerWorld, strikeHit, strikeContacts, rng, BLADE, SWORD_ATTACKS } from './attack.js';
import { ParryModel, LiveParry } from './parry.js';
import { DodgeModel, LiveDodge } from './dodge.js';
import { DodgeReturn } from './upperinertia.js';
import { LowerTempering } from './tempering.js';
import { HitEvent, HIT_DEBUG_FLOATS, HIT_TRUNK, HIT_LATERAL, HIT_TRUNK_GUESS, HIT_LATERAL_GUESS } from './hitevent.js';
import { reaction, setReaction, REACTION_DEFAULTS, REACTION_UI, balanceConfig, limitsConfig, boundsRadius } from './reaction.js';
import { profile, initProfile, rx } from './profile.js';  // the Profile (top bar): when on, it replaces Options > Reaction
import { initProfileUI } from './profileui.js';
import { FKReturn } from './fkreturn.js';
import { AnkleLeeway, ANKLE } from './limbrange.js';
import { medias, keep, kept } from './medias.js';
import { makeCapture } from './capture.js';  // lab/robotics: the robotics part of in medias res

const THREE = window.THREE;
const $ = (id) => document.getElementById(id);
const store = {
  get(k, d) { try { const v = localStorage.getItem('minilab.' + k); return v === null ? d : JSON.parse(v); } catch (e) { return d; } },
  set(k, v) { try { localStorage.setItem('minilab.' + k, JSON.stringify(v)); } catch (e) { /* private window */ } },
};

// ---------------------------------------------------------------- load
async function load() {
  const get = async (f, kind) => { if (kind !== 'json') return fetchBin('data/' + f); const r = await fetch('data/' + f); if (!r.ok) throw new Error(f + ' ' + r.status); return r.json(); };
  const contract = await get('contract.json', 'json');
  const [lb, ub] = await Promise.all([get(contract.lower_model.file), get(contract.upper_model.file)]);
  const [sword, physics] = await Promise.all([get('sword.json', 'json'), get('physics.json', 'json')]);
  return { contract, sword, physics, lower: new MLP(lb, contract.lower_model), upper: new MLP(ub, contract.upper_model) };
}
const { contract, sword, physics, lower, upper } = await load();
const rig = new Rig(contract);
initProfile(physics, rig, store.get('profile', null));  // before the sim (it reads the Profile at build)

// ---------------------------------------------------------------- settings
// Fixed: slope IK, wall run, root gravity, the game player's calf clamp (2 cm) and upper horizon 0.2 are always on.
// The sword is toggled with Right Ctrl (the upper NN's has-sword input, and the game's sword in hand_r).
// opt stays writable from the console / automation (window.minilab.opt), e.g. opt.boxes = true for the IK debug dots.
// cruise hand-off thresholds per group (score 1 = the edge of cruising, js/cruise.js): arms looser, they settle last and the NN's upper body blends in quickly
function CRUISE_DEFAULT_TH() { return { pelvisHeight: 1, pelvisRotation: 1, pelvisVelocity: 1, pelvisAngvel: 1, torso: 1.2, armL: 1.5, armR: 1.5, legL: 1, legR: 1 }; }
const opt = { ground: true, calf: true, horizon: true, sword: false, boxes: false, speed: store.get('speed', 1), ik: true, wall: !!SHAPES.wall, mag: store.get('mag', 1), display: store.get('display', 'colliders'),
  autoReset: store.get('autoReset', false), resetEvery: store.get('resetEvery', 180), loopFrom: store.get('loopFrom', null), rootShow: store.get('rootShow', false), rootWin: store.get('rootWin', false), loop: store.get('loop', true),
  cylSpeed: store.get('cylSpeed', SHAPES.cylinder ? SHAPES.cylinder.speedDeg : 0),
  robotLimitBlend: store.get('robotLimitBlend', 1),
  robotOnHit: store.get('robotOnHit', true), robotHold: store.get('backAfter', 0.5), getupBelow: store.get('getupBelow', 0.5), getupHead: store.get('getupHead', 0), getupHands: store.get('getupHands', 0), rootAnim: store.get('rootAnim', true), robotHz: store.get('robotHz', 240), robotCkpt: store.get('robotCkpt', {}), oldLab: store.get('oldLab', false), realClock: store.get('realClock', false), playKeys: store.get('playKeys', false), seed: store.get('seed', 0),
  robotInSim: store.get('robotInSim', false),
  cruiseBack: store.get('cruiseBack', true), cruiseTh: { ...CRUISE_DEFAULT_TH(), ...store.get('cruiseTh', {}) },
  rootInertia: { on: true, dist: 0.15, decel: -1, dir: 0.2, ori: 0.2, blend: 1, ...store.get('rootInertia', {}) },  // R -> NN root window smoothing (js/rootinertia.js)
  dead: { on: true, hz: 1.2, damping: 0.7, strength: 0.2, posture: 0.7, ...store.get('dead', {}) },  // dead body (Backspace): limb tension toward a relaxed posture (js/robot.js setDead)
  atk: { attack: 'random', bone: 'random', wait: 0.75, dist: 4, firstWait: 0.5, player: 'stand', half: 'auto', sword: 'always', seed: 1, strikers: true, fk: true, startInertia: true, tempering: true, defense: 'parry', parryFK: true, dodgeReturn: true, hitEvent: true, collide: true,
    ...store.get('atk', {}), trim: store.get('atkTrim', [...BP_TRIM]), reach: store.get('atkReach', [...BP_EXTRA_REACH_CM]) } };  // Attack tab (js/attack.js)  // dead body (Backspace): limb tension toward a relaxed posture (js/robot.js setDead)  // the robot with the sim world's physics (check before merging the two worlds)  // robotics on a bar hit; s back to the NN: of continuous cruise clearance, or (cruise hand-off off) after standing (6 = stay)  // s: NN -> robot joint limit blend (the game's default 1 s)
// Options > Reaction (js/reaction.js), stored as 'react'; the first time, the Attack options' old hit values move there
// (their stored copies of the old guesses -> the Blueprint's real defaults)
{ const same = (a, b) => JSON.stringify(a) === JSON.stringify(b), a = opt.atk, r = store.get('react', null) || {};
  if (!store.get('react', null)) {
    if (a.hitDF && !same(a.hitDF, HIT_DEBUG_FLOATS)) Object.assign(r, { looseMode: a.hitDF[0], looseStrength: a.hitDF[1], hold: a.hitDF[2], modeBlend: a.hitDF[2], strengthBlend: a.hitDF[3] });
    if (a.hitTrunk && !same(a.hitTrunk, HIT_TRUNK_GUESS) && !same(a.hitTrunk, HIT_TRUNK)) r.trunk = a.hitTrunk;
    if (a.hitLateral && !same(a.hitLateral, HIT_LATERAL_GUESS) && !same(a.hitLateral, HIT_LATERAL)) r.lateral = a.hitLateral;
  }
  delete a.hitDF; delete a.hitTrunk; delete a.hitLateral;
  setReaction(r); }
// lab/robotics, Nov 11: the attacker holds its sword by default, as testNN's (begin_f2 equips every agent); a stored
// 'auto' (the old default) moves to 'always' once
if (!store.get('atkSwordAlways', false)) { if (opt.atk.sword === 'auto') { opt.atk.sword = 'always'; store.set('atk', { ...store.get('atk', {}), sword: 'always' }); } store.set('atkSwordAlways', true); }
// lab/robotics, Nov 11 (the user: "we're gonna do 240hz for everything for now so we share 1 unique world"): the
// physics rate defaults to 240 Hz for the robot and the characters; a stored 60 Hz (the old default) moves to 240 once
if (!store.get('physics240', false)) { opt.robotHz = 240; store.set('robotHz', 240); store.set('physics240', true); }
const agentOpts = () => ({ horizon: opt.horizon ? 0.2 : 1, sword: opt.sword, clampCalf: opt.calf, calfLeeway: 0.02, leftWrist: LEFT_HAND_LEEWAY, rootLimits: ROOT_LIMITS });
const playerOpts = () => ({ ...agentOpts(), rootLimits: () => limitsConfig(rx()) });  // the player: Options > Reaction's root velocity limits, live (the attacker keeps the setup's)
function setSword(on) { opt.sword = on; Object.assign(agent.opts, playerOpts()); Object.assign(ghost.opts, agentOpts()); toast(on ? 'sword drawn' : 'sword away'); updatePanel(); }
$('speed').value = String(opt.speed);
$('speed').addEventListener('change', () => { opt.speed = +$('speed').value; store.set('speed', opt.speed); frameDue = 0; $('speed').blur(); });  // the fps cap (frame())

const agent = new Agent(rig, playerOpts());
const ghost = new Agent(rig, agentOpts());  // decodes recorded snapshots
agent.balanceCfg = balanceConfig(rx()); agent.balanceTarget = () => balanceTarget(null);  // root self balancing (the game's setup)
// root self balancing's target (ProphecyRootBalance GetTarget / GetFlatFeetTarget): the flat midpoint of foot_l and foot_r,
// the simulated bodies in sim mode, else the NN pose's; none while robotics or a dodge owns the root, or after a hit
// (SuspendRootSelfBalancing). who: null = the player, else the attacker (js/attack.js: its kick exception)
function balanceTarget(who) {
  if (robotOn || globalThis.__noBalance) return null;  // (__noBalance: tests)
  const a = who ? who.agent : agent, on = simOn && sim && sim.active && !sim.parked;
  if (!who && ((dodge && dodge.active) || (hitEv && hitEv.balanceSuspended))) return null;
  const bodies = !on ? null : who ? (sim.foe && !sim.foe.parked ? sim.foe.bodies : null) : sim.bodies;
  const at = (bone) => { if (bodies) { const p = bodies[sim.bodyOf(bone)].GetPosition(); return [p.GetX(), p.GetZ()]; } const P = a.published()[1].P[rig.names.indexOf(bone)]; return [P[0], P[2]]; };
  const L = at('foot_l'), R = at('foot_r'), feet = { x: (L[0] + R[0]) / 2, z: (L[1] + R[1]) / 2 };
  const w = who && who.kickBalance ? who.kickBalance() : 1;  // the attacker after a kick: the pelvis, then back to the feet
  if (w >= 1) return feet;
  const pel = at('pelvis'); return { x: pel[0] + (feet.x - pel[0]) * w, z: pel[1] + (feet.z - pel[1]) * w };
}
const rec = new Recorder(120, 30);

// ---------------------------------------------------------------- three.js scene (AgentSim lab look)
const canvas = $('gl'), view = $('view');
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true });
// tests: ?norender skips drawing the view (the game, its state and loops do not depend on it): headless checks run as fast
// as the physics instead of software-rendering every frame
const NO_RENDER = new URLSearchParams(location.search).has('norender');
// the game loop's next frame: the browser's animation frame, or (?norender) at once through a message (headless Chrome
// paces animation frames to its compositor, ~18 a second in software; the game's own cap still applies: opt.speed)
const scheduleFrame = (() => {
  if (!NO_RENDER) return (fn) => requestAnimationFrame(fn);
  const mc = new MessageChannel(), q = [];
  mc.port1.onmessage = () => { const fn = q.shift(); if (fn) fn(performance.now()); };
  return (fn) => { q.push(fn); mc.port2.postMessage(0); };
})();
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
// lab/robotics: the rotating cylinder (js/cylinder.js); its yaw steps with the NN (30 Hz), drawn frames blend it
const cyl = SHAPES.cylinder ? new Cylinder(SHAPES.cylinder) : null;
// lab/robotics: the run's seed (Options > Lab, bottom): a seeded stream restarted at every reset (GW) gives the bar its
// start angle, so a reset replays the same run and double R moves on to the next seed
const seedYaw = () => (opt.seed ? rng(opt.seed)() * 2 * Math.PI : cyl.cfg.yawDeg * Math.PI / 180);  // seed 0: the original start angle
if (cyl) cyl.yaw = cyl.prevYaw = seedYaw();
function barStart() {
  if (!cyl) return;
  cyl.reset(); cyl.yaw = cyl.prevYaw = seedYaw();
  if (robot) robot.placeBar(cyl.yaw);
  if (sim) sim.setCylinder(cyl.yaw, true);
}
if (cyl) { cyl.speed = opt.cylSpeed; cyl.mesh(THREE, scene); }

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
// the root: the wall run owns it on the wall; after the robot, the root inertia filter (js/rootinertia.js) until it
// has blended back to the game's current factors (all 1); any reset ends it
const rootInertia = new RootInertia();
agent.rootCtl = { owns: (a) => wallrun.owns(a) || rootInertia.active, future: (a, dt) => (wallrun.owns(a) ? wallrun.future(a, dt) : rootInertia.future(a, dt)),
  advance: (a, dt) => (wallrun.owns(a) ? wallrun.advance(a, dt) : rootInertia.advance(a, dt)) };
ghost.rootCtl = wallrun;
{ const plainReset = agent.reset.bind(agent); agent.reset = (...args) => { rootInertia.stop(); return plainReset(...args); }; }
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
// Right-drag pans: following, it offsets the camera's focus from the character (world space) and the offset stays
// (kept in this browser) until the free cam is left. Free cam (C): the camera stops following and starts from where it
// is (the pan included); drag orbits, wheel zooms, right-drag pans; Z Q S D move it (camera relative, level), Space
// lifts it, Shift lowers it (the character gets no input meanwhile). Back to following (C) clears the pan.
let freeCam = false, freeFocus = null, camPan = store.get('camPan', [0, 0, 0]);
const FREE_SPEED = 5;  // m/s of real time
// The free cam is the viewer's: resets, loops and replayed keys (Play keys) never move it or switch it off; it moves
// with the keys physically held (camKeys), so it flies during a replay too.
const camKeys = new Set();
function moveFreeCam(dt) {
  if (!freeCam || !freeFocus) return;
  const held = camKeys;
  const f = (held.has('KeyW') ? 1 : 0) - (held.has('KeyS') ? 1 : 0), r = (held.has('KeyD') ? 1 : 0) - (held.has('KeyA') ? 1 : 0);
  const u = (held.has('Space') ? 1 : 0) - (held.has('ShiftLeft') || held.has('ShiftRight') ? 1 : 0);
  if (!f && !r && !u) return;
  const fx = -Math.sin(orbit.yaw), fz = -Math.cos(orbit.yaw), n = Math.hypot(f, r) || 1, s = FREE_SPEED * dt;
  freeFocus = [freeFocus[0] + (fx * f - fz * r) / n * s, freeFocus[1] + u * s, freeFocus[2] + (fz * f + fx * r) / n * s];
}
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
  placeCamera(freeCam ? freeFocus : M.add(f, camPan));
  return f;
}
// replay: the focus the live camera had for this frame (the movie); frames recorded before it existed follow the
// pose with the spring, at the display's own time step (so stepping and rewinding follow too)
function replayCamera(pose, fr, dt, cut) {
  if (freeCam) { placeCamera(freeFocus); return; }
  if (fr && fr.foc) { const f = Array.from(fr.foc); follow.p = f; follow.raw = camTarget(pose); follow.v = [0, 0, 0]; placeCamera(M.add(f, camPan)); return; }
  placeCamera(M.add(follow.update(camTarget(pose), dt, cut), camPan));
}
function toggleFreeCam() {
  freeCam = !freeCam;
  if (freeCam) freeFocus = M.add(follow.p ? follow.p : [0, 1, 0], camPan);  // from the current view
  else { camPan = [0, 0, 0]; store.set('camPan', camPan); }  // following again: the pan is cleared
  toast(freeCam ? 'free cam: Z Q S D move, Space / Shift up / down, drag orbits, wheel zooms, right-drag pans (C to follow again)' : 'camera follows the character (pan cleared)');
}
let drag = null;
canvas.addEventListener('mousedown', (e) => { canvas.focus(); drag = { x: e.clientX, y: e.clientY, pan: e.button === 2 }; });
canvas.addEventListener('contextmenu', (e) => e.preventDefault());
window.addEventListener('mouseup', () => { drag = null; });
window.addEventListener('mousemove', (e) => {
  if (!drag) return;
  if (drag.pan) {  // move the focus in the view plane: the free cam's, or the follow camera's lasting offset
    const s = orbit.dist * 0.0015, dx = (e.clientX - drag.x) * s, dy = (e.clientY - drag.y) * s;
    const rx = Math.cos(orbit.yaw), rz = -Math.sin(orbit.yaw), up = Math.cos(orbit.pitch), fwd = Math.sin(orbit.pitch);
    const d = [-rx * dx + Math.sin(orbit.yaw) * fwd * dy, up * dy, -rz * dx + Math.cos(orbit.yaw) * fwd * dy];
    if (freeCam) freeFocus = M.add(freeFocus, d); else { camPan = M.add(camPan, d); store.set('camPan', camPan); }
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
// lab/robotics: key recording and replay (top bar: Play keys), for replaying a run exactly. Frames are counted from the
// last reset (the clock is frame-locked, so frame k is the same game time in every run). Play keys off (recording):
// the keys that drive the simulation, and the camera that turns Z Q S D into a direction and aims the cubes, are
// logged by frame; at the next reset that run becomes the stored one. Play keys on: every reset (T, R, ◀, a tab, the
// periodic reset) replays the stored run's keys and camera from frame 0 while the keyboard's simulation keys wait;
// when it ends, the keyboard is back. Stored in this browser (the last run only).
const SIM_KEYS = new Set(['KeyW', 'KeyA', 'KeyS', 'KeyD', 'ShiftLeft', 'ShiftRight', 'Space', 'Backspace', 'ControlRight', 'Tab', 'KeyB', 'KeyC', 'Numpad0']);
let liveFrame = 0, keylog = null, keyplay = null;  // keylog: the run being recorded; keyplay: the run being replayed
const camState = () => [orbit.yaw, orbit.pitch, orbit.dist, freeCam && freeFocus ? [...freeFocus] : null];  // exact (a rounded yaw turns the stick a hair and the run drifts)
function keylogKey(e, type) {  // true: swallowed (a replay is running)
  if (!SIM_KEYS.has(e.code) || (e.target && e.target.matches && e.target.matches('input[type=text], input[type=number], input:not([type]), textarea'))) return false;
  if (keyplay && mode === 'live') { if (e.code === 'KeyC') return false; if (['Space', 'Tab', 'Backspace'].includes(e.code)) e.preventDefault(); return true; }  // (replay: the keys are the replay's; C stays the viewer's free cam)
  if (keylog && mode === 'live' && !(type === 'd' && e.repeat)) keylog.ev.push([liveFrame, type, e.code, e.key]);
  return false;
}
function keylogStore() { if (keylog && liveFrame > 0 && !opt.playKeys) { keylog.frames = liveFrame; store.set('keylog', keylog); } }  // the run so far becomes the stored one
function keylogReset() {
  keylogStore();  // the run just ended
  liveFrame = 0; keyplay = null;
  if (opt.playKeys) {
    const k = store.get('keylog', null);
    if (k && k.frames) {
      keyplay = { ...k, at: 0, cam: 0, cur: k.cams[0] }; held.clear(); for (const c of k.held0) held.add(c); spaceDown = null;
      const s = k.init || {};  // the switches the keys toggle, as they were when the run started
      if (s.sword !== undefined && !!opt.sword !== s.sword) setSword(s.sword);
      if (s.sim !== undefined && simOn !== s.sim) toggleSim();
      if (s.gravity !== undefined && gravityOn !== s.gravity) toggleGravity();
    }
    keylog = null;
  } else keylog = { seed: opt.seed, held0: [...held].filter((c) => SIM_KEYS.has(c)), init: { sword: !!opt.sword, sim: simOn, free: freeCam, gravity: gravityOn }, ev: [], cams: [[0, ...camState()]] };
  updateKeysUI();
}
// the stored run from frame f on (the loop's start): the keys logged at or after f (the state at f has the earlier ones)
function keyplayFrom(f) {
  const k = store.get('keylog', null);
  if (!k || !k.frames || f >= k.frames) return null;
  let at = 0; while (at < k.ev.length && k.ev[at][0] < f) at++;
  return { ...k, at, cam: 0, cur: k.cams[0] };  // the camera catches up to f on the next frame
}
function keylogFrame() {
  if (keyplay) {
    const k = keyplay;
    while (k.cam < k.cams.length && k.cams[k.cam][0] <= liveFrame) k.cur = k.cams[k.cam++];
    // the run's camera steers its keys only (runYaw / runFree read it); the view is the viewer's, follow or free (held
    // to the recording, the follow cam could not be turned during a loop)
    while (k.at < k.ev.length && k.ev[k.at][0] <= liveFrame) {
      const [, type, code, key] = k.ev[k.at++], e = { code, key, repeat: false, ctrlKey: false, altKey: false, metaKey: false, target: document.body, preventDefault() {} };
      if (code === 'KeyC') continue;  // the run's free cam is in its camera (runFree), the viewer's stays as it is
      if (type === 'd') onKeyDown(e); else onKeyUp(e);
    }
    if (liveFrame >= k.frames) { keyplay = null; held.clear(); spaceRelease(); updateKeysUI(); toast('replay done: the keyboard is back'); }
  } else if (keylog) {
    const c = camState(), last = keylog.cams[keylog.cams.length - 1];
    if (JSON.stringify(c) !== JSON.stringify(last.slice(1))) keylog.cams.push([liveFrame, ...c]);
  }
  liveFrame++;
  if (liveFrame % 30 === 0) updateKeysUI();
}
function updateKeysUI() {
  const el = document.getElementById('keysState'); if (!el) return;
  el.textContent = keyplay ? `▶ ${(liveFrame / 60).toFixed(0)} / ${(keyplay.frames / 60).toFixed(0)} s` : opt.playKeys ? 'done' : keylog ? `● ${(liveFrame / 60).toFixed(0)} s` : '';
  el.className = keyplay ? 'play' : opt.playKeys ? '' : 'rec';
}
let drive = null;  // automation: {x, z, run} in world axes overrides the keyboard
// the camera the keys are read with: the replayed run's own (Play keys), else the viewer's
const runFree = () => (keyplay && keyplay.cur ? !!keyplay.cur[4] : freeCam);
const runYaw = () => (keyplay && keyplay.cur ? keyplay.cur[1] : orbit.yaw);
function stick() {
  if (drive) return { ...drive };
  if (runFree()) return { x: 0, z: 0, run: false };  // the keys move the free camera
  const f = (held.has('KeyW') ? 1 : 0) - (held.has('KeyS') ? 1 : 0), r = (held.has('KeyD') ? 1 : 0) - (held.has('KeyA') ? 1 : 0);
  const yaw = runYaw(), fx = -Math.sin(yaw), fz = -Math.cos(yaw), rx = -fz, rz = fx;
  let x = fx * f + rx * r, z = fz * f + rz * r; const n = Math.hypot(x, z);
  if (n > 1) { x /= n; z /= n; }
  return { x, z, run: held.has('ShiftLeft') || held.has('ShiftRight') };
}
function applyInput(s) { agent.setInput(s.x, s.z, s.run, Math.hypot(s.x, s.z) > 1e-6 ? Math.atan2(s.x, s.z) : null); }

// ---------------------------------------------------------------- sim mode (js/sim.js), options panel
let sim = null, simOn = false, simReset = true, showTarget = true, lastSim = null, simTarget = null;  // simTarget: the pose the last physics step drove to
// sim mode is kept per tab and across sessions: Tab stores it for the tab it was pressed in (Lab: simOn, Attack: simOnAttack),
// and switching tabs or reloading puts that tab's choice back (robotics switching it off in the Lab tab is not stored)
const simKey = () => attackMode ? 'simOnAttack' : 'simOn';
const simWanted = () => attackMode ? store.get('simOnAttack', store.get('simOn', false)) : store.get('simOn', false);
createSim(physics, rig).then((s) => { sim = s; sim.mode = opt.mag; if (!gravityOn) sim.setGravity(false); $('simCost').textContent = 'ready'; hostRobot(); applyRobotPhysics(); if (simWanted() && !simOn && !robotOn) toggleSim(); }).catch((e) => { $('simCost').textContent = 'failed: ' + e.message; });
// ---------------------------------------------------------------- lab/robotics: the physical robot (Space; Backspace: dead)
// NN locomotion <-> robotics. In robotics the robot (js/robot.js) owns the character: each 30 Hz step it picks a
// checkpoint (rule for now: pelvis below 50 cm = Get Up, else the loco checkpoint; until that checkpoint is in the lab,
// Get Up runs the loco slot) and runs 8 physics substeps. The NN agent waits; leaving puts it back where the robot stands.
const ROBOT_YAW_OFFSET = 3.019;  // Get Up below opt.getupBelow m (pelvis body origin, Options; 0.5 default); robot pelvis +X vs the NN's facing (default; each entry measures it)
let robot = null, robotView = null, boneMap = null, robotOn = false, robotPrev = null, robotCur = null, robotCtl = '', lastDrawn = null, prevDrawn = null;
let robotYawOffset = ROBOT_YAW_OFFSET, robotBlendIn = null, robotCmd = null, robotT = 0, robotCamFrom = null, robotLast = null, blendOut = null, robotExit = null;  // hand-off state (see robotPose, applyBlendOut)
// Hand-offs. NN -> robot: the robot starts from the pose on screen with its velocities, and is drawn through the same 25
// bones (BoneMap: the first robot frame is that pose exactly), so every display works and nothing pops; the camera
// target eases from the NN's to the robot's over 0.5 s. Robot -> NN: the NN starts at the robot's root, facing its way,
// with the whole robot's centre-of-mass velocity and yaw rate (leaveRobot); the drawn pose blends from the robot's last pose (carried along with the NN root) to
// the NN's, bone-local rotations and offsets, with the game's switch blend durations (Docs/RobotLocomotion.md: lower
// 1.5 s, upper 0.39 s; smoothstep here, no inertia term). The recording stores what was drawn, so replays match.
const BLEND_LOWER = 1.5, BLEND_UPPER = 0.39, ROBOT_CAM_EASE = 0.5, ROBOT_ENTRY_TICKS = 6, BLEND_IN = 0.2;
// NN -> robot: the robot's joints can't hold the NN pose exactly (js/robot.js fromPose puts each body on its parent's
// joint anchor and the hinges on their axis: up to 2 cm, the head), so the drawn bones ease from the NN pose to the
// robot's over BLEND_IN, bone-local; the pelvis is the robot's from the start (it starts where the NN's is)
const LOWER_BONES = new Set(['pelvis', 'thigh_l', 'calf_l', 'foot_l', 'ball_l', 'thigh_r', 'calf_r', 'foot_r', 'ball_r'].map((n) => rig.names.indexOf(n)));
const smooth01 = (x) => { const t = Math.min(1, Math.max(0, x)); return t * t * (3 - 2 * t); };
const boneIndex = Object.fromEntries(rig.names.map((n, i) => [n, i]));
// the loads that finish after the page starts (models a run reads later): a kept loop frame waits for them (in medias res)
let pendingLoads = 0; const trackLoad = (pr) => { pendingLoads++; return pr.finally(() => { pendingLoads--; }); };
loadRobot(async (u) => { const r = await fetch(u); if (!r.ok) throw new Error(u + ' ' + r.status); return r.json(); }).then((r) => {
  robot = r; robotView = new RobotView(THREE, scene, r.rig, capsuleGeometry);
  boneMap = new BoneMap(r.rig, M, rig.names, trainToBone, robotW);
  if (cyl) { r.setBar(SHAPES.cylinder); r.placeBar(cyl.yaw); }
  if (!gravityOn) r.setGravity(false);
  r.pick = opt.robotCkpt; for (const hz in r.pick) for (const k of Object.values(r.pick[hz])) if (r.rig.policies[k] && r.rig.policies[k].lazy) trackLoad(r.ensurePolicy(k)).then(updateRobotPanel, (e) => toast('checkpoint: ' + e.message));
  hostRobot(); applyRobotPhysics(); updateRobotPanel();
}).catch((e) => { console.warn('robot', e); robotFailed = true; $('robotState').textContent = 'failed: ' + e.message; });
// lab/robotics, Nov 11: one world. The robot lives in the characters' world (js/sim.js), at its rate (Options > Physics),
// as the game will have it (js/robot.js host: its training frame mirrored in, the game's per-contact robot rule and
// per-body iterations; parked far below while the NN has the character). OLD LAB (temporary): its own world, as before.
function hostRobot() {
  if (!robot || !sim || robotOn) return;
  const want = opt.oldLab || window.__noHost ? null : sim;  // (__noHost: tests)
  if (robot.host !== want) { robot = robot.fresh(want); if (cyl) robot.placeBar(cyl.yaw); if (!gravityOn) robot.setGravity(false); }
}
// the rule picks the slot (drawn red for Get Up, purple for loco); until the loco checkpoint is in, Get Up runs the loco slot
// Get Up when the pelvis (body 0), the head (2) or either hand (5, 8) is below its threshold (Options; 0 = that test off)
function robotController() {
  if (!robotCur) return 'getup';
  const z = (i) => robotCur[i].p[2];
  return z(0) < opt.getupBelow || (opt.getupHead > 0 && z(2) < opt.getupHead) || (opt.getupHands > 0 && Math.min(z(5), z(8)) < opt.getupHands) ? 'getup' : 'loco';
}
const robotPolicy = (ctl) => (ctl === 'loco' && !robot.policies.loco ? 'getup' : ctl);
// lab/robotics: the bar hits the character -> robotics. The test runs on the NN's colliders (the Colliders display's
// shapes, feet excluded: a foot on the bar is not a hit; js/cylinder.js hit), over the bar's whole sweep each step.
// The robot then holds for opt.robotHold (also after Space; held, Space keeps it the robot), then hands back to the NN (leaveRobot). With the
// cruise hand-off on, that is opt.robotHold of continuous cruise clearance (every group under its threshold); without it,
// opt.robotHold out of Get Up. Either way Get Up restarts the clock, and so does a new hit while it is the robot.
const limbs = limbShapes(contract, rig.names), ROBOT_STAY = 6;
let robotLocoAt = null, barContact = false;
// cruise hand-off (js/cruise.js): the scores this tick, which groups are under their thresholds, how long all have been
let cruise = null, robotCruise = null, robotClean = null, cruiseRun = 0;
let rootAnimTab = null;  // robot -> NN root from the base animations (js/rootoffset.js)
trackLoad(fetch('data/robot/rootoffset.json').then((r) => r.json())).then((t) => { rootAnimTab = t; }).catch((e) => console.warn('root offsets', e));
trackLoad(fetch('data/robot/cruise.json').then((r) => r.json())).then((m) => { cruise = new CruiseModel(m); }).catch((e) => console.warn('cruise model', e));  // robotT when the robot last became non-Get-Up; the bar touching now
function hitInfo(h) { return { on: h.name, speed: Math.round(h.speed * 100) / 100, s: Math.round(h.s * 100) / 100, depth: Math.round(h.depth * 1000) / 1000 }; }
function toggleRobot(barYaw = null, quiet = false) {
  if (!robot) { toast('robot still loading'); return; }
  if (!robotOn) {
    if (simOn) toggleSim();
    if (sim && robot.host === sim) { sim.park(); if (sim.foe) sim.foePark(); }  // one world: the NN character's bodies leave it
    const now = lastDrawn || { pose: finalPose(pairOf(-1), 1, 0, true), t: performance.now(), yaw: agent.pubYaw };
    // limit blend on (Options > Robotics): the robot starts as the NN pose exactly, its hinges a few degrees off axis
    // and its torso / shoulders 2-3 cm off their joint anchors, and the joint limits close over that time (js/robot.js
    // blendLimits, the game's BlendToAuthoredAngularLimits). Off (0): the pose is fitted to the joints at once and the
    // drawn bones ease over BLEND_IN (the elbows / shoulders visibly snap 2-4 cm)
    const blendT = opt.robotLimitBlend;
    const st = robot.fromPose(now.pose, prevDrawn && prevDrawn.pose, prevDrawn ? (opt.oldLab && opt.realClock ? Math.max(1e-3, (now.t - prevDrawn.t) / 1000 * opt.speed) : FRAME_DT) : 1 / 30, boneIndex, !(blendT > 0));
    robot.setState(st); robot.blendLimits(blendT, st); robot.phase = [1, 0]; if (cyl) robot.placeBar(barYaw ?? cyl.yaw);
    if (parry) { if (parry.active) atkParryNote = ` · parry cut by robotics after ${parry.p.steps} steps`; parry.reset(); agent.shown = null; }
    if (dodge) { if (dodge.active) atkParryNote = ` · dodge cut by robotics after ${dodge.p.steps} steps`; dodge.reset(); }
    if (playerTemper) playerTemper.cancel();
    if (robot.strikers) robot.parkStrikers();
    robotLocoAt = null; barContact = false; robotCruise = robotClean = null; cruiseRun = 0;
    if (sim && sim.cubes && sim.cubes.length) { for (const c of [...sim.cubes]) robot.addCube(sim.cubeState(c)); sim.clearCubes(); }
    // the robot's pelvis +X vs the NN's facing, as it is in this pose (it swings with the pose: a fixed offset turned
    // every round trip by the difference, ~10° in idle); leaving uses the same offset, so idle round trips don't turn
    // (the feet are no help: their +X yaw swings 6-19° on planted feet)
    if (now.yaw !== undefined) robotYawOffset = M.wrapAngle(robotRoot(packRobot(st)).yaw - now.yaw);
    robot.anchorFacing(); robotCmd = null;  // the policy's idle facing = where it stands (js/robot.js anchorFacing)
    boneMap.capture(now.pose); blendOut = null; robotT = 0; robotBlendIn = blendT > 0 ? null : now.pose;
    robotPrev = robotCur = robot.state(); robotOn = true; robotCtl = robotController();
    robotShown = robotCur; robotCubesShown = null; robotPhysMs = 0; robotDone = robot.substepsPerTick();  // no physics until its first policy (stepLive)
    const c0 = robotCam(packRobot(robotCur)), nnCam = now.pose.cam || [now.pose.P[0][0], now.pose.P[0][1] + 0.25, now.pose.P[0][2]];
    robotCamFrom = M.sub(nnCam, c0);
    if (barYaw === null && !quiet) toast('robotics: the physical robot (hold Space: it stays · tap Space: back to the NN · Backspace: dead)');
  } else leaveRobot();
  updateRobotPanel();
}
function leaveRobot(blend = true) {  // the NN starts again where the robot is, facing its way, at its speed
  const st = packRobot(robotCur || robot.state()), r = robotRoot(st);
  const from = robotLast || robotPose(1);
  if (robotDead) { robot.setDead(null); robotDead = false; }  // reset while dead: the trained motors back first
  robotOn = false; tint(null); showCruise(null);
  if (robot.cubes && robot.cubes.length) { const out = robot.takeCubes(); if (sim) for (const c of out) sim.addCube(c); }
  if (robot.host) { robot.park(); if (cyl && sim) sim.setCylinder(cyl.yaw, true); }  // one world: out of the way; the bar on the sim's sweep again
  // the root inherits the whole robot's motion: centre-of-mass velocity (horizontal) and angular velocity about the
  // vertical (js/robot.js momentum). Lab = W x training is a reflection, so the lab yaw rate is -w_z (training).
  const mo = robot.momentum(robotCur || robot.state()), v = robotW(mo.v), D2R = Math.PI / 180;
  const yaw = M.wrapAngle(r.yaw - robotYawOffset);
  // root under the pelvis, or (Options, default) where the base animations keep it from the pelvis at this velocity
  const cur = robotCur ? boneMap.pose(st) : null, pel = cur ? cur.P[0] : r.p;
  const xz = opt.rootAnim && rootAnimTab ? animRootXZ(rootAnimTab, pel, v, yaw) : [r.p[0], r.p[2]];
  const root = [xz[0], groundBelow(xz[0], xz[1], 100), xz[1]];
  const rate = Math.max(-YAW_LIMITS.maxRate * D2R, Math.min(YAW_LIMITS.maxRate * D2R, -mo.w[2]));
  // the NN's history starts as the robot's last two poses (Rig.encode), not the seed phase: from the seed (a stride,
  // one foot 0.5 m up, torso 12° forward) the NN stepped and leaned for ~1 s after every switch, through the blend
  if (robotCur) {
    const prev = boneMap.pose(packRobot(robotPrev || robotCur));
    agent.resetToPose(cur, root, yaw, prev, [root[0] - v[0] * STEP, root[1], root[2] - v[2] * STEP], yaw - rate * STEP);
  } else agent.reset(root, yaw);
  slopeIK.reset(); wallrun.ik.reset(); poseCache.clear();
  agent.mover.velocity = { x: v[0], z: v[2] };
  agent.mover.previous_yaw = agent.mover.yaw - rate * STEP;  // the mover's yaw motor reads its rate from this
  // facing target: where that spin brakes to at the mover's own yaw brake (the stick replaces it once it moves)
  const stop = rate * Math.abs(rate) / (2 * YAW_LIMITS.brake * D2R);
  agent.intent.orientation_yaw = agent.mover.yaw + stop;
  robotExit = { v: [v[0], v[2]], rate };
  if (opt.rootInertia.on && blend) rootInertia.start(agent, opt.rootInertia, opt.rootInertia.blend, STEP);
  // drawn pose: the NN now starts as the robot's pose (legs within 0.2 cm, arms ~4 cm off: its spine / arm lengths),
  // so only that difference fades out (offset, below). Blending from the robot's last pose carried along with the
  // root (the old way, still the fallback) slid the planted foot along at walking speed for the 1.5 s lower blend.
  blendOut = !blend ? null : robotCur ? { offset: null, from, t: 0 } : { pose: from, root: [root[0], root[2]], t: 0 };
  if (robotView) robotView.hide();
  // sim mode as it was chosen (Tab, stored per tab): robotics only paused it (dead / revive, a bar hit, Space)
  if (sim && simWanted() && !simOn) toggleSim();
  toast(simOn ? 'NN locomotion · sim mode' : 'NN locomotion');
}
// lab/robotics: dead (Backspace). The robot goes limp: its joint motors become weak damped springs toward a relaxed
// posture (Options > Dead body; js/robot.js setDead), no policy runs and it never hands back to the NN; Jolt puts the
// bodies to sleep once they are still, so a body at rest costs almost nothing. Backspace again revives it: the trained
// motors come back (no dead settings left) and the usual rule runs: Get Up, loco, back to the NN.
let robotDead = false;
const deadCfg = () => ({ tension: opt.dead.on ? opt.dead.hz : 0, damping: opt.dead.damping, strength: opt.dead.strength, posture: opt.dead.posture });
function killRevive() {
  if (!robot) { toast('robot still loading'); return; }
  if (!robotDead) {
    if (!robotOn) toggleRobot(null, true);
    if (!robotOn) return;
    robot.setDead(deadCfg()); robotDead = true; robotCtl = 'dead';
    robotCruise = robotClean = null; cruiseRun = 0; robotLocoAt = null; showCruise(null);
    toast('dead (Backspace: revive)');
  } else {
    robot.setDead(null); robotDead = false; robot.phase = [1, 0]; robot.anchorFacing(); robotCmd = null;
    robotCtl = robotController(); robotLocoAt = null; cruiseRun = 0;
    toast('revived: Get Up, then back to the NN as usual');
  }
  updateRobotPanel();
}
// Space: robotics. Pressed in NN locomotion: the robot; held, it stays the robot (no hand-back) until released, then
// the usual hand-back rule; a tap (under 0.3 s) while it is already the robot: back to the NN at once
let spaceDown = null;
function spacePress() {
  if (document.activeElement && document.activeElement !== document.body) document.activeElement.blur();  // no checkbox toggles
  if (robotDead) { toast('dead: Backspace revives'); return; }
  spaceDown = { f: liveFrame, wasOn: robotOn };  // (game frames: a replayed tap stays a tap)
  if (!robotOn) toggleRobot(); else updateRobotPanel();
}
function spaceRelease() {
  const d = spaceDown; spaceDown = null; if (!d) return;
  if (d.wasOn && robotOn && !robotDead && (liveFrame - d.f) * FRAME_DT < 0.3) leaveRobot();
  updateRobotPanel();
}
// lab/robotics: Numpad 0 switches gravity off / on in the physics worlds (the robot's and sim mode's); the NN
// locomotion itself is kinematic and unaffected. Session only (back on after a page reload).
let gravityOn = true;
function toggleGravity() {
  gravityOn = !gravityOn;
  if (robot) robot.setGravity(gravityOn);
  if (sim) sim.setGravity(gravityOn);
  toast(gravityOn ? 'gravity on' : 'gravity off (robot / sim physics; Numpad 0: back on)');
}
// ---------------------------------------------------------------- lab/robotics: the Attack tab (js/attack.js, js/slash.js)
// The character becomes the target ("the player"); a second character, the attacker, runs the game's attack model
// the way the PoseAgent Blueprint drives it (NewFunction: catch up, trigger, retarget; the trims and reaches its tick
// 5 sets), one attack after another with a wait between. The keyboard does not steer anyone: the player stands or
// walks / runs back (the Blueprint's victim loco debug), so the same options replay the same fight (R restarts it).
// A strike is the attacking bodies (Get NN Attack Colliders: fists + forearms, feet + calves, the head, the sword)
// touching the player's colliders after Armed; it is the game's Event Hit -> robotic (Set Locomotion Type), and the
// attacking bodies push the robot as kinematic capsules in its world until the attack ends.
let attackMode = false, atk = null, atkLoading = null, atkPair = null, atkShown = null, atkContact = null, atkSpecs = null, atkHitThis = false, atkPrevStrikers = null;
let hitEv = null, simStrikeLast = null, hitPrevTo = null, hitGrace = null, atkSim = null, atkSimTarget = null;  // atkSim: the attacker's simulated pose this frame  // the pre-robotics Event Hit in sim mode (js/hitevent.js); the strikers drawn last frame
const playerAnkle = new AnkleLeeway(), atkAnkle = new AnkleLeeway();  // the physical ankles' calf leeway (js/limbrange.js)
let parry = null, dodge = null, playerTemper = null, atkVictim = null, atkParryNote = '';  // the player's NN parry / dodge (js/parry.js, js/dodge.js), its lower tempering; its poses before this step; this attack's defense, for the log
const atkStats = { attacks: 0, hits: 0, log: [] };
const boneIndex2 = Object.fromEntries(rig.names.map((n, i) => [n, i]));
function loadAttack() {
  if (atkLoading) return atkLoading;
  atkLoading = (async () => {
    const r = await fetch('data/attack/attack.json'); if (!r.ok) throw new Error('attack.json ' + r.status);
    const c = await r.json();
    const [lb, ub] = await Promise.all([fetchBin('data/attack/' + c.lower_model.file), fetchBin('data/attack/' + c.upper_model.file)]);
    atk = new Attacker(rig, { lower, upper }, new SlashModel(c, lb, ub), agentOpts());
    atk.model.leftWristDeg = LEFT_HAND_LEEWAY;  // Set Left Hand Constraint, Attack mode (the decoder's clamp, recurrent included)
    atk.agent.balanceCfg = ROOT_BALANCE; atk.agent.balanceTarget = () => (atk.slash && !atk.slash.half ? null : balanceTarget(atk));  // full attacks own their root
    const pr = await fetch('data/defense/parry.json'); if (!pr.ok) throw new Error('parry.json ' + pr.status);
    const pc = await pr.json();
    parry = new LiveParry(new ParryModel(pc, await fetchBin('data/defense/' + pc.model.file)), rig, new FKReturn(rig.names, rig.parents));
    const dr = await fetch('data/defense/dodge.json'); if (!dr.ok) throw new Error('dodge.json ' + dr.status);
    const dc = await dr.json();
    playerTemper = new LowerTempering(rig); agent.lowerHook = playerTemper;
    dodge = new LiveDodge(new DodgeModel(dc, await fetchBin('data/defense/' + dc.model.file)), parry.model, rig, lower, new DodgeReturn(rig), playerTemper);
  })();
  return atkLoading;
}
const atkColorOf = (name) => name.endsWith('_l') ? 0xe0a08e : name.endsWith('_r') ? 0xc77b66 : 0xd38f7c;
let atkBodies = null, atkSwordMesh = null;
function drawAttacker(pose, swordOn) {
  if (!pose && !atkBodies) return;
  if (!atkBodies) {
    atkBodies = bodies.map((b) => {
      const mesh = new THREE.Mesh(b.mesh.geometry, new THREE.MeshLambertMaterial({ color: atkColorOf(rig.names[b.bone]) }));
      mesh.castShadow = true; mesh.receiveShadow = true; mesh.matrixAutoUpdate = false; scene.add(mesh);
      return { ...b, mesh };
    });
    atkSwordMesh = new THREE.Mesh(swordMesh.geometry, swordMesh.material); atkSwordMesh.castShadow = true; atkSwordMesh.matrixAutoUpdate = false; scene.add(atkSwordMesh);
  }
  for (const b of atkBodies) { b.mesh.visible = !!pose; if (pose) setMatrix(b.mesh, M.mul(b.rs, pose.R[b.bone]), M.add(pose.P[b.bone], M.tr(b.p, pose.R[b.bone]))); }
  atkSwordMesh.visible = !!pose && !!swordOn;
  if (pose && swordOn) setMatrix(atkSwordMesh, pose.R[13], pose.P[13]);
}
const atkSwordOn = () => !!(attackMode && atk && atk.agent.opts.sword);
// the attacker's held sword during its attacks (ProphecySwordAttackCollision, Docs/SwordAttackCollision.md; the testNN
// Blueprint leaves the native defaults: melee gap threshold 2 ticks, cooldown 4, own sword collision on). An attack
// starting more than 2 ticks after the last one ended (the lab's waits: always) is a gap attack: the sword meets nothing
// until the first NN Hit output. Otherwise: slashes / pike skip only their owner's bodies until Armed; other melee
// nothing until Hit. Right punches (jabR, hookR, overR): nothing from Armed to the end, whatever Hit. The owner's bodies
// come back at the first Hit (slash / pike, short gap: at Armed). After an armed slash / pike, 4 ticks of cooldown keep
// a short-gap melee's sword colliding with the rest.
const swordGate = { slash: null, gap: Infinity, cool: 0, g: null };
function swordGateStep(s, tick) {
  const G = swordGate;
  if (s !== G.slash) {
    if (G.g && G.g.weapon && G.g.armed) G.cool = 4;  // Set Sword Collision Cooldown (an armed slash / pike ended)
    G.g = s ? { weapon: SWORD_ATTACKS.has(s.family), right: ['jabR', 'hookR', 'overR'].includes(s.family), gap: G.gap > 2, allowed: false, armed: false, punch: false, hit: false } : null;
    G.slash = s;
  }
  if (s) G.gap = 0; else if (tick) G.gap++;
  const g = G.g;
  if (g && s.armedFrame >= 0 && !g.armed) { g.armed = true; if (g.right) g.punch = true; else if (g.weapon && !g.gap) g.allowed = true; }
  if (g && s.hitFrame >= 0 && !g.hit) { g.hit = true; if (!(g.weapon && !g.gap)) g.allowed = true; }
  const ext = !g || (!g.punch && (g.allowed || (!g.gap && (g.weapon || G.cool > 0))));
  const owner = !g || (g.weapon && !g.gap ? g.allowed : g.hit);
  if (tick && G.cool > 0) G.cool--;
  return [ext, owner];
}
function startPose() { return attackMode ? [[0, 0, opt.atk.dist], Math.PI] : [[0, 0, 0], 0]; }
function resetAttacker() {
  atkPair = null; atkShown = null; atkContact = null; atkHitThis = false; atkPrevStrikers = null; atkStats.attacks = 0; atkStats.hits = 0; atkStats.log = [];
  atkVictim = null; atkParryNote = ''; if (parry) parry.reset(); if (dodge) dodge.reset(); if (playerTemper) playerTemper.cancel(); agent.shown = null;
  if (hitEv) hitEv.reset(); hitGrace = null; if (sim && sim.strikers) sim.parkStrikers(); simStrikeLast = null; atkAnkle.reset();
  Object.assign(swordGate, { slash: null, gap: Infinity, cool: 0, g: null });
  if (robot && robot.strikers) robot.parkStrikers();
  if (!attackMode || !atk) return;
  Object.assign(atk.agent.opts, agentOpts());
  atk.reset([0, 0, 0], 0, { ...opt.atk, seed: opt.seed }); atkPair = atk.pair;  // the run's seed (top bar)
  updateAttackPanel();
}
// the player: stands, or walks / runs away from the attacker's start while facing it (+z, facing -z)
function victimInput() {
  if (hitEv && hitEv.stunned) return { x: 0, z: 0, run: false, face: null };  // StartStunned (the hit event)
  const p = opt.atk.player;
  if (p === 'walk back' || p === 'run back') return { x: 0, z: 1, run: p === 'run back', face: Math.PI };
  return { x: 0, z: 0, run: false, face: null };
}
// the player's pose now (the robot's when it is the robot) and a step earlier
function victimPair() {
  if (robotOn && robotCur && boneMap) return [boneMap.pose(packRobot(robotPrev || robotCur)), boneMap.pose(packRobot(robotCur))];
  return agent.published();
}
function attackStep() {
  const [vp, vc] = victimPair();
  atkVictim = robotOn ? null : { pair: [vp, vc], roots: [[[...agent.prevPubRoot], agent.prevPubYaw], [[...agent.pubRoot], agent.pubYaw]] };
  const vroot = () => (robotOn && robotCur ? [vc.P[0][0], 0, vc.P[0][2]] : agent.pubRoot);
  const env = { opt: opt.atk, target: (b) => vc.P[boneIndex2[b]], victimVel: (b) => M.scale(M.sub(vc.P[boneIndex2[b]], vp.P[boneIndex2[b]]), 1 / STEP), victimRoot: vroot,
    // sim mode: the attacker's locomotion NN gets its simulated body's deviation, as every agent in the game (its setup profile)
    feedback: (a) => { if (simOn && sim && !robotOn && atkSim && atkSimTarget && !window.__noFeedback) a.physicalFeedback(atkSim, atkSimTarget, (n) => sim.foeTolerance(n)); },
    // the simulated wrists' stretch at the attack's end (ProphecyForearmStretch::End's PhysicalDelta; no simulation: none)
    wristStretch: () => (simOn && sim && !robotOn && sim.foe && !sim.foe.parked ? ['hand_l', 'hand_r'].map((h) => sim.limbLength(sim.foe, h)) : null),
    pelvis: () => (simOn && sim && !robotOn && atkSim ? atkSim.P[0] : null) };  // the simulated pelvis (Set Root Pelvis Bounds)
  const wasAttacking = atk.attacking();
  atkPair = atk.step(env);
  for (const e of atk.events) {
    if (e.t === 'start' && !e.half && /^kick/i.test(e.family)) atkAnkle.kickBegin();  // Set Kick Foot Joint Leeway (ProphecyKickFootLeeway Begin / End)
    if (e.t === 'end') atkAnkle.kickEnd();
    if (e.t === 'start') { atkStats.attacks++; atkHitThis = false; atkSpecs = strikerSpecs(e.family, limbs, rig.names); atkPrevStrikers = null; atkParryNote = ''; }
    if (e.t === 'end') {
      if (parry && parry.active) atkParryNote = ` · parried ${parry.p.steps} steps (attack ended)`;  // it stops after the victim's step
      if (dodge && dodge.active) atkParryNote = ` · dodged ${dodge.p.steps} steps (attack ended)`;
      atkStats.log.unshift(`${e.family} → ${atk.pick ? atk.pick.bone : '?'}: ${atkHitThis ? 'hit ' + atkHitThis : 'missed'}${e.reason !== 'end' ? ' (' + e.reason + ')' : ''}${atkParryNote}`);
    }
  }
  if (atk.slash && parry && opt.atk.defense === 'parry' && !robotOn) parry.request(atk.slash);  // NewFunction: Start NN Parry / Dodge on the victim
  if (atk.slash && dodge && opt.atk.defense === 'dodge' && !robotOn) dodge.request(atk.slash);
  if (atkStats.log.length > 6) atkStats.log.length = 6;
  // strikes: after Armed, the attacking bodies (this step's sweep) against the player
  atkContact = null;
  const s = atk.slash;
  if (s && s.armedFrame >= 0 && atkSpecs) {
    const cur = atkSpecs.map((k) => strikerWorld(k, atkPair[1])), mid = atkSpecs.map((k) => strikerWorld(k, blendPoseHalf(atkPair)));
    const vs = simOn && lastSim && !robotOn ? lastSim : vc;  // sim mode: the simulated body
    const h = strikeHit(vs, limbs, mid) || strikeHit(vs, limbs, cur);
    if (h) {
      atkContact = { ...h, speed: 0, s: 0 };
      if (!atkHitThis) {
        atkHitThis = h.name; atkStats.hits++;
        const toRobot = !robotOn && !simOn && opt.robotOnHit && robot && opt.atk.hitRobot;  // (Options > Lab: off for now; sim mode: the hit event)
        if (!simOn) toast(`${s.family} hit ${h.name}${toRobot ? ' · robotics' : ''}`);
        if (toRobot) toggleRobot(null, true);
      }
    }
    if (robotOn && robot && opt.atk.strikers) {
      robot.setStrikers(atkSpecs);
      const prev = atkPrevStrikers || atkSpecs.map((k) => strikerWorld(k, atkPair[0]));
      robot.sweepStrikers(prev, cur);
    }
    atkPrevStrikers = cur;
  } else if (robot && robot.strikers && (wasAttacking || atkPrevStrikers)) { robot.parkStrikers(); atkPrevStrikers = null; }
  updateAttackPanel();
}
// the Event Hit (js/hitevent.js), every frame (60 Hz physics tick) in sim mode: each touching pair of the attacker's
// strikes (after Armed, drawn this frame) and the simulated player's colliders is one contact. The Blueprint also takes
// the previous attack's bones while GetTicksSinceLastAttack < 3: for 3 frames after an attack ends its strikes (the
// attacker's pose as drawn) still count, as that attack (no second push / stun)
function hitEventFrame(simPose) {
  const cur = attackMode && atk ? atk.slash : null;
  let s = cur && cur.armedFrame >= 0 ? cur : null;
  if (s) hitGrace = { s, n: 0, specs: atkSpecs };
  else if (hitGrace && hitGrace.s !== cur && ++hitGrace.n <= rx().grace) s = hitGrace.s;  // Options > Reaction (3)
  else hitGrace = null;
  if (!s || !atkSpecs || opt.atk.hitEvent === false || !sim.foeContacts || !sim.foeContacts.size) return;
  const specs = s === cur ? atkSpecs : hitGrace.specs, nb = sim.phys.bodies.length;
  const bones = new Set(specs.map((k) => (k.blade ? 'sword' : rig.names[k.bone])));  // GetAttackBones(the attack)
  if (!hitEv) hitEv = new HitEvent(sim);
  for (const c of sim.foeContacts.values()) {
    if (c.p >= nb) continue;  // the player's own sword is another actor (A_Sword): a strike on it is not the player's Event Hit
    const victim = rig.names[sim.phys.bodies[c.p].bone], attacker = c.f >= nb ? 'sword' : rig.names[sim.phys.bodies[c.f].bone];
    if (!bones.has(attacker)) continue;
    const fb = c.f >= nb ? sim.foe.blade : sim.foe.bodies[c.f], v = fb.GetLinearVelocity();
    const ev = hitEv.contact({ attack: s, grace: s !== cur, family: s.family, attackerBone: attacker, victimBone: victim,
      attackerVel: [v.GetX(), v.GetY(), v.GetZ()], victimVel: sim.bodyVelocity(c.p), rel: c.rel });  // values: Options > Reaction
    if (ev) toast(`hit event: ${ev.attacker} → ${ev.victim} at ${ev.speed.toFixed(1)} m/s · push ${ev.push.toFixed(1)} m/s${ev.trunk ? ' · trunk' : ''}`);
  }
}
function blendPoseHalf(pair) { return blend(pair, 0.5); }
// the player's defense, after its locomotion step (the game: lower locomotion, the attack, then the defenses)
function defenseStep() {
  const d = opt.atk.defense;
  if (d !== 'parry') { if (parry.active) parry.stop(agent, 'off', false); parry.want = null; parry.returnStep(agent); }
  if (d !== 'dodge' && dodge) { if (dodge.active) dodge.stop(agent, 'off', false); dodge.want = null; dodge.returnStep(agent); }
  const D = d === 'parry' ? parry : d === 'dodge' ? dodge : null, word = d === 'parry' ? ['parry', 'parried'] : ['dodge', 'dodged'];
  if (!D) return;
  D.step(agent, atk, atkPair, atkVictim, { ...opt.atk, fk: opt.atk.parryFK !== false, dodgeReturn: opt.atk.dodgeReturn !== false });
  for (const e of D.events) {
    if (e.t === 'start') atkParryNote = ` · ${word[0]} from frame ${e.frame}`;
    if (e.t === 'end') atkParryNote = ` · ${word[1]} ${e.steps} steps (${e.reason})`;
  }
  if (D.events.length) updateAttackPanel();
}
function atkRecord() {
  const s = atk.slash;
  return { phase: atk.phase, pick: atk.pick ? { ...atk.pick } : null, ...(s ? { family: s.family, frame: s.frame, armed: s.armedFrame, hit: s.hitFrame, tail: s.tail, odd: s.odd } : {}),
    ...(atk.hunt && !s ? { catchUp: Math.round(atk.hunt.catchUp * 1000) / 1000, inside: Math.round(atk.hunt.inside * 1000) / 1000 } : {}),
    ...(atkContact ? { contact: atkContact.name } : {}), root: atk.agent.pubRoot.map((x) => Math.round(x * 1e4) / 1e4), yaw: Math.round(atk.agent.pubYaw * 1e4) / 1e4 };
}
// the camera between the two in the Attack tab
function attackFocus(pose, ap) {
  if (!attackMode || !ap) return pose;
  const a = camTarget(pose), b = [ap.P[0][0], a[1], ap.P[0][2]];
  return { ...pose, cam: M.lerp3(a, b, 0.5) };
}
async function setAttackMode(on) {
  if (on === attackMode) return;
  if (on) {
    $('tabAttack').textContent = 'Attack (loading…)';
    try { await loadAttack(); } catch (e) { toast('attack model failed: ' + e.message); $('tabAttack').textContent = 'Attack'; return; }
    $('tabAttack').textContent = 'Attack';
  }
  attackMode = on; store.set('attackTab', on);  // the open tab is kept across reloads
  document.body.classList.toggle('attack', on);
  $('tabLab').classList.toggle('on', !on); $('tabAttack').classList.toggle('on', on);
  if (cyl && cyl.view) cyl.view.visible = !on;
  if (robot && cyl) { robot.barCfg = on ? { ...SHAPES.cylinder, x: 1000, z: 1000 } : { ...SHAPES.cylinder }; robot.placeBar(cyl.yaw); }
  if (!on) drawAttacker(null, false);
  reset(); updateAttackPanel();
  if (sim && !robotOn && simWanted() !== simOn) toggleSim();  // this tab's own sim mode
  toast(on ? 'Attack tab: the attacker hunts the player (options: Attack)' : 'Lab tab');
}
function updateAttackPanel() {
  const el = $('atkState'); if (!el) return;
  if (!attackMode || !atk) { el.textContent = '-'; $('atkLog').textContent = ''; return; }
  const s = atk.slash, p = atk.pick, h = atk.hunt;
  el.textContent = s ? `${s.family} → ${p ? p.bone : '?'} · frame ${s.frame}${s.armedFrame >= 0 ? ' · armed' : ''}${s.hitFrame >= 0 ? ` · hit, ends at ${s.hitFrame + s.tail}` : ''}${s.half ? ' · half' : ''}`
    + (parry && parry.active ? ` · parrying (${parry.p.steps})` : parry && parry.want ? ' · parry waits for Armed' : '')
    + (dodge && dodge.active ? ` · dodging (${dodge.p.steps})` : dodge && dodge.want ? ' · dodge waits for Armed' : '')
    : atk.phase === 'hunt' && p ? `hunting: ${p.family} → ${p.bone} · catch-up ${h ? h.catchUp >= 9999 ? '∞' : h.catchUp.toFixed(2) + ' s' : '-'} · inside reach ${h ? (h.inside * 100).toFixed(0) + ' cm' : '-'}`
      : `waiting ${Math.max(0, atk.waitLeft).toFixed(2)} s`;
  $('atkCount').textContent = `${atkStats.attacks} attacks · ${atkStats.hits} hits`;
  $('atkLog').textContent = atkStats.log.join('\n');
}
// the robot on screen at blend a, as the NN's 25 bones (+ camera target and the packed body state)
function robotCam(st) { const p = robotW([st[0], st[1], st[2]]); return [p[0], Math.max(p[1], 0.35) + 0.25, p[2]]; }
function robotPose(a) {
  const st = opt.oldLab ? blendRobot(packRobot(robotPrev || robotCur), packRobot(robotCur), a) : packRobot(robotShown || robotCur), pose = boneMap.pose(st);  // frame-locked: the robot as it was at the end of the last frame (OLD LAB: interpolated ticks)
  pose.cam = robotCam(st);
  if (robotCamFrom) { const k = 1 - smooth01((robotT + a * STEP) / ROBOT_CAM_EASE); pose.cam = M.add(pose.cam, M.scale(robotCamFrom, k)); if (k <= 0) robotCamFrom = null; }
  let out = pose;
  if (robotBlendIn) {
    const w = smooth01((robotT + a * STEP) / BLEND_IN);
    if (w >= 1) robotBlendIn = null; else { out = blendBones(robotBlendIn, pose, () => w, [0, 0, 0], 1); out.cam = pose.cam; }
  }
  out.robot = st; robotLast = out;
  return out;
}
// robot -> NN: blend the drawn NN pose from the robot's last pose (moved along with the NN root), bone-local
function applyBlendOut(pose, a) {
  if (!blendOut) return pose;
  if ('offset' in blendOut) return fadeOffset(pose, a);
  const e = blendOut.t + a * STEP, wl = smooth01(e / BLEND_LOWER), wu = smooth01(e / BLEND_UPPER);
  if (wl >= 1 && wu >= 1) { blendOut = null; return pose; }
  const src = blendOut.pose, shift = [agent.pubRoot[0] - blendOut.root[0], 0, agent.pubRoot[2] - blendOut.root[1]];
  const out = blendBones(src, pose, (b) => (LOWER_BONES.has(b) ? wl : wu), shift);
  if (pose.cam && src.cam) out.cam = M.lerp3(M.add(src.cam, shift), pose.cam, wl);
  return out;
}
// robot -> NN (the NN started as the robot's pose): the first frame drawn is the robot's last pose exactly, and the
// bone-local difference to the NN's (rotations, offsets to the parent; the root in the world) fades out over
// BLEND_UPPER. Planted feet stay planted: they only move by their own small difference, never with the root.
function fadeOffset(pose, a) {
  const e = blendOut.t + a * STEP, k = 1 - smooth01(e / BLEND_UPPER);
  if (k <= 0) { blendOut = null; return pose; }
  const par = rig.parents, I3 = [1, 0, 0, 0, 1, 0, 0, 0, 1];
  const local = (q) => q.P.map((p, b) => par[b] < 0 ? { R: q.R[b], O: p } : { R: M.mul(q.R[b], M.transpose(q.R[par[b]])), O: M.tr(M.sub(p, q.P[par[b]]), M.transpose(q.R[par[b]])) });
  if (!blendOut.offset) {  // measured on the first frame drawn after the switch
    const f = local(blendOut.from), n = local(pose);
    blendOut.offset = f.map((x, b) => ({ R: M.mul(x.R, M.transpose(n[b].R)), O: M.sub(x.O, n[b].O) }));
    blendOut.cam = blendOut.from.cam && pose.cam ? M.sub(blendOut.from.cam, pose.cam) : null;
  }
  const slerpI = (D) => M.quatToMatrix(M.quatSlerp(M.matrixToQuat(I3), M.matrixToQuat(D), k));
  const n = local(pose), P = [], R = [];
  for (let b = 0; b < pose.P.length; b++) {
    const d = blendOut.offset[b], L = M.mul(slerpI(d.R), n[b].R), O = M.add(n[b].O, M.scale(d.O, k)), p = par[b];
    if (p < 0) { R[b] = L; P[b] = O; continue; }
    R[b] = M.mul(L, R[p]); P[b] = M.add(P[p], M.tr(O, R[p]));
  }
  const out = { ...pose, P, R };
  if (blendOut.cam) out.cam = M.add(pose.cam, M.scale(blendOut.cam, k));
  return out;
}
// bone-local blend src -> pose (weight per bone; the root's position / rotation blend in the world, src moved by shift;
// rootW overrides the root's weight)
function blendBones(src, pose, weight, shift, rootW = null) {
  const par = rig.parents, P = [], R = [];
  const slerpM = (A, B, w) => M.quatToMatrix(M.quatSlerp(M.matrixToQuat(A), M.matrixToQuat(B), w));
  for (let b = 0; b < pose.P.length; b++) {
    const p = par[b], w = p < 0 && rootW !== null ? rootW : weight(b);
    if (p < 0) { P[b] = M.lerp3(M.add(src.P[b], shift), pose.P[b], w); R[b] = slerpM(src.R[b], pose.R[b], w); continue; }
    const sT = M.transpose(src.R[p]), nT = M.transpose(pose.R[p]);
    const rl = slerpM(M.mul(src.R[b], sT), M.mul(pose.R[b], nT), w);
    const off = M.lerp3(M.tr(M.sub(src.P[b], src.P[p]), sT), M.tr(M.sub(pose.P[b], pose.P[p]), nT), w);
    R[b] = M.mul(rl, R[p]); P[b] = M.add(P[p], M.tr(off, R[p]));
  }
  return { ...pose, P, R };
}
// robotics: the colliders show the checkpoint driving the robot (red Get Up, purple loco); null restores them
const TINT = { getup: new THREE.Color(0xc8413b), loco: new THREE.Color(0x8b4fc8), clean: new THREE.Color(0xf08a24), dead: new THREE.Color(0x7a7f88) };
let tinted = null;
// cruise hand-off: in loco, a group under its thresholds is drawn orange (the pelvis: all four), so all orange = PCA ready
const BONE_GROUP = (n) => (/^(pelvis|spine_0[12])$/.test(n) ? 'pelvis' : /^(spine_0[345]|neck|head|clavicle)/.test(n) ? 'torso'
  : /^(upperarm|lowerarm|hand)_l/.test(n) ? 'armL' : /^(upperarm|lowerarm|hand)_r/.test(n) ? 'armR' : n.endsWith('_l') ? 'legL' : n.endsWith('_r') ? 'legR' : 'torso');
const PELVIS_GROUPS = ['pelvisHeight', 'pelvisRotation', 'pelvisVelocity', 'pelvisAngvel'];
function tint(ctl, clean = null) {  // after drawPose (it recolours the feet by their pins every frame)
  if (!ctl && !tinted) return; tinted = ctl;
  for (const b of bodies) {
    if (!ctl) { if (b.foot < 0) b.mesh.material.color.copy(b.base); continue; }
    const n = rig.names[b.bone], g = BONE_GROUP(n);
    const ok = ctl === 'loco' && clean && (g === 'pelvis' ? PELVIS_GROUPS.every((x) => clean[x]) : clean[g]);
    b.mesh.material.color.copy(TINT[ok ? 'clean' : ctl]).multiplyScalar(n.endsWith('_l') ? 1.18 : n.endsWith('_r') ? 0.82 : 1);
  }
}
// on screen while it is the robot: which pelvis thresholds fail (and which limbs), live
// replay: a recorded step's cruise scores judged with the thresholds set now (tune by scrubbing a clip), and how long
// every group had been clean by then
function replayCruise(i) {
  const it = rec.at(i), r = it && it.robot;
  if (!r || !r.cruise) return { ctl: r ? r.ctl : null, sc: null, clean: null, run: 0 };
  const judge = (x) => Object.fromEntries(CRUISE_GROUPS.map((g) => [g, x.ctl === 'loco' && x.cruise[g] <= opt.cruiseTh[g]]));
  const clean = judge(r);
  let run = 0;
  for (let k = i; k >= 0; k--) { const x = rec.at(k).robot; if (!x || !x.cruise || x.contact || !CRUISE_GROUPS.every((g) => judge(x)[g])) break; run += STEP; if (k === 0) break; }
  return { ctl: r.ctl, sc: r.cruise, clean, run };
}
function showCruise(ctl, sc = null, clean = null, run = cruiseRun, replay = false) {
  const el = $('cruiseDbg'); if (!el) return;
  if (!ctl || !sc) { el.hidden = true; return; }
  el.hidden = false;
  if (ctl === 'getup') { el.textContent = 'cruise: Get Up' + (replay ? '  (replay)' : ''); return; }
  const bad = (gs) => gs.filter((g) => !clean[g]).map((g) => `${CRUISE_LABELS[g].replace('Pelvis ', '')} ${sc[g].toFixed(2)} > ${opt.cruiseTh[g].toFixed(2)}`);
  const pel = bad(PELVIS_GROUPS), limbs = bad(CRUISE_GROUPS.filter((g) => !PELVIS_GROUPS.includes(g)));
  el.textContent = `pelvis ${pel.length ? '✗ ' + pel.join(' · ') : '✓'}\n` + (limbs.length ? 'limbs ✗ ' + limbs.join(' · ') : 'limbs ✓') +
    (opt.cruiseBack ? `\nclean ${run.toFixed(2)} / ${opt.robotHold >= ROBOT_STAY ? 'stay' : opt.robotHold.toFixed(2) + ' s'}` : '') + (replay ? '  (replay: thresholds as set now)' : '');
}
function updateRobotPanel() {
  const pill = $('robotState'); if (!pill) return;
  pill.textContent = robotOn ? 'on' : robot ? 'off' : 'loading'; pill.classList.toggle('on', robotOn);
  $('robotCtl').textContent = robotOn ? (robotDead ? 'none: dead (gray)' : robotCtl === 'getup' ? 'Get Up (red)' : robot.policies.loco ? 'loco (purple)' : 'loco (purple), Get Up stands in') : '-';
  $('robotLoco').textContent = robot && robot.policies.loco ? `${robot.policies[robot.policyKey('loco')].name} · ${robot.policies[robot.policyKey('getup')].name}` : 'not in the lab yet';
  $('robotBadge').hidden = !robotOn; $('robotBadge').textContent = 'ROBOT · ' + (robotDead ? 'DEAD' : robotCtl === 'getup' ? 'GET UP' : 'LOCO');
  const dp = $('deadState'); if (dp) { dp.textContent = robotDead ? 'dead' : 'alive'; dp.classList.toggle('on', robotDead); }
  if ($('cruiseRows') && $('cruiseRows').children.length) updateCruisePanel();
  const back = $('holdState');
  if (back) back.textContent = !robotOn ? '-' : robotDead ? 'dead: stays (Backspace revives)' : spaceDown ? 'stays while Space is held' : opt.robotHold >= ROBOT_STAY ? 'stays (tap Space)' : opt.cruiseBack && cruise ? (robotCtl === 'getup' ? 'after Get Up, when cruising' : `when cruising: clean ${cruiseRun.toFixed(2)} / ${opt.robotHold.toFixed(2)} s`) : robotLocoAt === null ? (robotCtl === 'getup' ? 'after Get Up' : 'waiting') : `back to NN in ${Math.max(0, opt.robotHold - (robotT - robotLocoAt)).toFixed(1)} s`;
}
function toggleSim() {
  if (!sim) { toast('physics still loading'); return; }
  if (robotOn) { toast('sim mode is off in robotics'); return; }
  simOn = !simOn; simReset = true; lastSim = simTarget = atkSim = atkSimTarget = null; agent.physPrev = agent.uPhysPrev = null; if (atk) atk.agent.physPrev = atk.agent.uPhysPrev = null; if (sim.magReset) sim.magReset(); if (hitEv) hitEv.reset(); if (sim.strikers) sim.parkStrikers(); simStrikeLast = null;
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
function launchFrom() {  // where a cube leaves from: the camera, or the replayed run's camera when the viewer flies the free cam
  if (!(keyplay && keyplay.cur && freeCam)) return [camera.position.x, camera.position.y, camera.position.z];
  const c = keyplay.cur, f = c[4] || M.add(follow.p || [0, 1, 0], camPan), cp = Math.cos(c[2]);
  return [f[0] + c[3] * cp * Math.sin(c[1]), f[1] + c[3] * Math.sin(c[2]), f[2] + c[3] * cp * Math.cos(c[1])];
}
function cubeLaunch(pose, v = agent.snapshot().mover.velocity) {  // from the camera at the middle torso: start, velocity
  const from = launchFrom(), t = pose.P[CUBE.bone];
  const tof = M.len(M.sub(t, from)) / CUBE.speed;
  const aim = M.add(t, [v.x * tof, 0.5 * 9.81 * tof * tof, v.z * tof]);  // lead the character, lift for gravity
  const d = M.sub(aim, from);
  return { p: M.add(from, M.scale(d, 0.6 / M.len(d))), v: M.scale(d, CUBE.speed / M.len(d)) };  // just in front of the camera
}
function cubeFrame(pose) {  // live, after the physics step: a pending throw, hits, the push it gave the torso (sim mode)
  if (pendingThrow) {
    pendingThrow = false;
    const l = cubeLaunch(pose);
    sim.throwCube(l.p, l.v, CUBE.mass, CUBE.size);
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
// lab/robotics: a cube hitting the character (the physical one in sim mode, else the pose shown; feet excluded) ->
// robotics, with the cubes handed to the robot's world: the one that hit from just before the contact, at the speed it
// came in with, so it strikes the robot. before: each cube's state before this frame's physics step.
const CUBE_HIT_SPEED = 2;  // m/s: a slower cube (lying, rolling) touching the character is not a hit
function cubeToRobot(before, hitPose) {
  if (!opt.robotOnHit || !robot || robotOn) return false;
  let hit = null;
  for (const c of sim.cubes) {
    const b = before.get(c); if (!b || M.len(b.v) < CUBE_HIT_SPEED) continue;  // thrown this frame, or too slow to be a hit
    const cur = sim.cubeState(c), h = cubeHit(hitPose, limbs, b.p, cur.p, cur.q, c.size);
    if (h) { hit = { c, b, cur, h }; break; }
  }
  if (!hit) return false;
  const { c, b, cur, h } = hit, back = Math.max(0, h.t - 0.15), sp = M.len(b.v);
  const states = sim.cubes.map((x) => (x === c ? { ...b, p: M.lerp3(b.p, cur.p, back), q: cur.q } : sim.cubeState(x)));
  sim.clearCubes();
  lastHit = { on: h.name, speed: Math.round(sp * 10) / 10, cube: true }; stats.hits++; updateCylPanel();
  toast(`cube hit on ${h.name} at ${sp.toFixed(1)} m/s · robotics`);
  toggleRobot(); barContact = true;
  for (const st of states) robot.addCube(st);
  return true;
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
// physics rate (main's Options > Main): in lab/robotics it is the lab's own rate, opt.robotHz (the robot and the
// characters' world together, applyRobotPhysics); the two selects show the same value
$('physHz').value = String(opt.robotHz);
$('physHz').onchange = () => { $('robotHz').value = $('physHz').value; $('robotHz').dispatchEvent(new Event('change')); $('physHz').blur(); };
$('robotHz').addEventListener('change', () => { $('physHz').value = $('robotHz').value; });
$('magMode').addEventListener('input', () => { opt.mag = +$('magMode').value; store.set('mag', opt.mag); if (sim) sim.mode = opt.mag; updatePanel(); });
$('magMode').addEventListener('change', () => $('magMode').blur());
updatePanel();
// lab/robotics: the cylinder's rotation speed (deg/s, remembered); it changes the turn rate only, the bar never jumps
function updateCylPanel() {
  if (!cyl) return;
  const r0 = Math.hypot(cyl.cfg.x, cyl.cfg.z);
  $('cylOut').textContent = `${opt.cylSpeed}°/s`;
  $('cylInfo').textContent = `${cyl.surfaceSpeed(r0).toFixed(1)} m/s at the start (${r0.toFixed(1)} m out) · ${stats.hits} hit${stats.hits === 1 ? '' : 's'}`;
}
// lab/robotics: NN -> robot joint limit blend time (remembered); 0 = fit the pose to the joints at once
function updateLimitPanel() { $('limitOut').textContent = opt.robotLimitBlend > 0 ? `${opt.robotLimitBlend.toFixed(2)} s` : 'off'; }
$('limitBlend').value = String(opt.robotLimitBlend); updateLimitPanel();
$('limitBlend').addEventListener('input', () => { opt.robotLimitBlend = +$('limitBlend').value; store.set('robotLimitBlend', opt.robotLimitBlend); updateLimitPanel(); });
$('limitBlend').addEventListener('change', () => $('limitBlend').blur());
// lab/robotics: robotics on a bar hit (on / off) and the hold before handing back to the NN (remembered)
function updateHoldPanel() { $('holdOut').textContent = opt.robotHold >= ROBOT_STAY ? 'stay' : `${opt.robotHold.toFixed(2)} s`; }
$('rootAnim').checked = !!opt.rootAnim;
$('rootAnim').addEventListener('change', () => { opt.rootAnim = $('rootAnim').checked; store.set('rootAnim', opt.rootAnim); $('rootAnim').blur(); });
$('robotOnHit').checked = !!opt.robotOnHit;
$('robotOnHit').addEventListener('change', () => { opt.robotOnHit = $('robotOnHit').checked; store.set('robotOnHit', opt.robotOnHit); $('robotOnHit').blur(); });
$('robotHold').value = String(opt.robotHold); updateHoldPanel();
$('robotHold').addEventListener('input', () => { opt.robotHold = +$('robotHold').value; store.set('backAfter', opt.robotHold); updateHoldPanel(); updateRobotPanel(); });
$('robotHold').addEventListener('change', () => $('robotHold').blur());
// the Get Up / loco threshold: the robot's pelvis height below which Get Up drives it
const cmOff = (v) => (v > 0 ? `${Math.round(v * 100)} cm` : 'off');
const updateGetupPanel = () => { $('getupOut').textContent = `${Math.round(opt.getupBelow * 100)} cm`; $('getupHeadOut').textContent = cmOff(opt.getupHead); $('getupHandsOut').textContent = cmOff(opt.getupHands); };
for (const [id, key] of [['getupBelow', 'getupBelow'], ['getupHead', 'getupHead'], ['getupHands', 'getupHands']]) {
  $(id).value = String(opt[key]);
  $(id).addEventListener('input', () => { opt[key] = +$(id).value; store.set(key, opt[key]); updateGetupPanel(); });
  $(id).addEventListener('change', () => $(id).blur());
}
updateGetupPanel();
// lab/robotics: the robot with the sim world's physics (step rate, every world-wide Jolt setting, floor friction), as
// it would behave if the two worlds were one (physics is mirror / rotation symmetric: the frames don't change it)
function applyRobotPhysics() {
  if (!robot) return;
  if (sim) sim.setHz(opt.oldLab ? 60 : opt.robotHz);  // the characters' world at the same rate (OLD LAB: as it was, 60 Hz)
  hostRobot();
  robot.setRate(opt.oldLab ? 240 : opt.robotHz);  // (OLD LAB: its own world, 240 Hz, the original checkpoints)
  robot.setOld(!!opt.oldLab); if (sim) sim.setOld(!!opt.oldLab);  // its own world at 60 or 240 Hz (Options > Robot physics); the checkpoints follow (Robot.policyKey)
  const ps = robot.system.GetPhysicsSettings();
  fillCheckpoints();
  $('robotPhys').textContent = robot.host ? `${robot.hz} Hz · one world with the characters · robot ${robot.iterations[0]}/${robot.iterations[1]} iterations per body · touching contacts only, floor friction 1`
    : `${robot.hz} Hz · its own world · ${ps.mNumVelocitySteps}/${ps.mNumPositionSteps} iterations · speculative ${(ps.mSpeculativeContactDistance * 100).toFixed(0)} cm · floor ${robot.floor.GetFriction().toFixed(1)}`;
  updateRobotPanel();
}
$('robotHz').value = String(opt.robotHz);
// the checkpoint pickers (Options > Lab, bottom): the loco and Get Up checkpoints at the robot's current physics rate
// (each runs only at the rate it was trained at), stored per rate; a lazy one is fetched when picked, the previous one
// runs until it is in
const CKPT_IDS = { loco: 'ckptLoco', getup: 'ckptGetup' };
function fillCheckpoints() {
  if (!robot) return;
  const hz = robot.hz;
  for (const [role, id] of Object.entries(CKPT_IDS)) {
    const el = $(id), keys = robot.checkpoints(role, hz), cur = (opt.robotCkpt[hz] || {})[role] || robot.defaultKey(role, hz);
    el.innerHTML = keys.map((k) => { const sp = robot.rig.policies[k]; return `<option value="${k}">${sp.checkpoint}${sp.label ? ' · ' + sp.label : ''}${k === robot.defaultKey(role, hz) ? ' (default)' : ''}</option>`; }).join('');
    el.value = keys.includes(cur) ? cur : robot.defaultKey(role, hz);
    el.disabled = !!opt.oldLab || keys.length < 2;
  }
}
for (const [role, id] of Object.entries(CKPT_IDS)) $(id).addEventListener('change', () => {
  if (!robot) return;
  const hz = robot.hz, k = $(id).value;
  opt.robotCkpt[hz] = { ...(opt.robotCkpt[hz] || {}), [role]: k }; store.set('robotCkpt', opt.robotCkpt); robot.pick = opt.robotCkpt;
  if (!robot.policies[k]) $('robotLoco').textContent = 'loading ' + robot.rig.policies[k].checkpoint + '…';
  trackLoad(robot.ensurePolicy(k)).then(() => { updateRobotPanel(); toast(robot.rig.policies[k].checkpoint); }, (e) => toast('checkpoint: ' + e.message));
  $(id).blur();
});
// OLD LAB (temporary, for comparing): the robot as it was before frame-locked time (2026-11-10): its whole tick at
// once at 240 Hz with the original checkpoints, drawn interpolated, the character and cubes LinearCast (the bar is
// dynamic in both). The clock stays frame-locked (real frame time can't replay the same motion after a reset); switching
// resets. Remove with its checkbox once compared.
$('oldLab').checked = !!opt.oldLab;
$('realClock').checked = !!opt.realClock;
$('realClock').addEventListener('change', () => { opt.realClock = $('realClock').checked; store.set('realClock', opt.realClock); acc = 0; $('realClock').blur(); });
// the run's seed (top bar): T resets with the same seed, R with the next one; typing a number resets with it; the
// arrow goes back through the seeds used before (a wrong R or a typo)
const seedHist = store.get('seedHist', []);
function setSeed(n, back = false) {
  const v = Math.max(0, Math.floor(+n || 0));
  if (!back && v !== opt.seed) { seedHist.push(opt.seed); if (seedHist.length > 50) seedHist.shift(); }
  opt.seed = v; store.set('seed', v); store.set('seedHist', seedHist); $('seed').value = String(v); $('seedBack').disabled = !seedHist.length;
}
$('seed').value = String(opt.seed); $('seedBack').disabled = !seedHist.length;
$('seed').addEventListener('change', () => { setSeed($('seed').value); reset(); toast(`seed ${opt.seed}`); $('seed').blur(); });
$('playKeys').checked = !!opt.playKeys;
$('playKeys').addEventListener('change', () => {
  if ($('playKeys').checked && keylog && liveFrame > 0) { keylog.frames = liveFrame; store.set('keylog', keylog); keylog = null; }  // the run so far is the one to replay
  opt.playKeys = $('playKeys').checked; store.set('playKeys', opt.playKeys);
  const k = store.get('keylog', null);
  if (opt.playKeys && k && k.seed !== undefined && k.seed !== opt.seed) setSeed(k.seed);  // replays on the seed it was recorded with
  restartLoop(); toast(opt.playKeys ? (k ? `replaying the stored run (${(k.frames / 60).toFixed(1)} s, seed ${opt.seed})` : 'nothing stored yet') : 'recording the keys from this reset'); $('playKeys').blur();
});
$('seedBack').addEventListener('click', () => { if (seedHist.length) { setSeed(seedHist.pop(), true); reset(); toast(`back to seed ${opt.seed}`); } $('seedBack').blur(); });
$('oldLab').addEventListener('change', () => { opt.oldLab = $('oldLab').checked; store.set('oldLab', opt.oldLab); if (robot) robot.setRate(240); reset(); $('oldLab').blur(); });  // switching resets, so both start alike
$('robotHz').addEventListener('change', () => { opt.robotHz = +$('robotHz').value; store.set('robotHz', opt.robotHz); applyRobotPhysics(); $('robotHz').blur(); });
// lab/robotics: cruise hand-off options (bottom of the panel): on / off, the clean window, a threshold per group with
// its live score (the thresholds tab)
function updateCruisePanel(scores = robotOn ? robotCruise : null) {  // replay passes the shown step's scores
  for (const g of CRUISE_GROUPS) {
    const o = $('thv_' + g), sc = scores ? scores[g] : null;
    o.textContent = (sc === null ? '' : `${sc.toFixed(2)} / `) + opt.cruiseTh[g].toFixed(2);
    o.classList.toggle('over', sc !== null && sc > opt.cruiseTh[g]);
  }
}
$('cruiseRows').innerHTML = CRUISE_GROUPS.map((g) => `<label for="th_${g}" title="Score 1 = the 99th percentile of cruising locomotion (live score / threshold)">${CRUISE_LABELS[g]} <output id="thv_${g}"></output></label><input id="th_${g}" type="range" min="0.3" max="5" step="0.05">`).join('');
for (const g of CRUISE_GROUPS) {
  $('th_' + g).value = String(opt.cruiseTh[g]);
  $('th_' + g).addEventListener('input', () => { opt.cruiseTh[g] = +$('th_' + g).value; store.set('cruiseTh', opt.cruiseTh); updateCruisePanel(); });
  $('th_' + g).addEventListener('change', () => $('th_' + g).blur());
}
$('cruiseBack').checked = !!opt.cruiseBack;
$('cruiseBack').addEventListener('change', () => { opt.cruiseBack = $('cruiseBack').checked; store.set('cruiseBack', opt.cruiseBack); $('cruiseBack').blur(); updateRobotPanel(); });
const setCruiseTh = (th) => { opt.cruiseTh = th; store.set('cruiseTh', opt.cruiseTh); for (const g of CRUISE_GROUPS) $('th_' + g).value = String(opt.cruiseTh[g]); updateCruisePanel(); };
$('cruiseReset').addEventListener('click', () => { setCruiseTh(CRUISE_DEFAULT_TH()); $('cruiseReset').blur(); });
// Save / Return to save: a saved set of thresholds, kept across sessions
$('cruiseLoad').disabled = !store.get('cruiseThSaved', null);
$('cruiseSave').addEventListener('click', () => { store.set('cruiseThSaved', { ...opt.cruiseTh }); $('cruiseLoad').disabled = false; toast('thresholds saved'); $('cruiseSave').blur(); });
$('cruiseLoad').addEventListener('click', () => { const s = store.get('cruiseThSaved', null); if (s) { setCruiseTh({ ...CRUISE_DEFAULT_TH(), ...s }); toast('thresholds back to the save'); } $('cruiseLoad').blur(); });
// lab/robotics: root inertia after the robot (js/rootinertia.js), remembered
function updateRootInertiaPanel() {
  const r = opt.rootInertia;
  $('riOn').checked = r.on; $('riDist').value = String(r.dist); $('riDecel').value = String(r.decel < 0 ? -0.05 : r.decel);
  $('riDir').value = String(r.dir); $('riOri').value = String(r.ori); $('riBlend').value = String(r.blend);
  $('riDistOut').textContent = r.dist.toFixed(2); $('riDecelOut').textContent = r.decel < 0 ? 'same' : r.decel.toFixed(2);
  $('riDirOut').textContent = r.dir.toFixed(2); $('riOriOut').textContent = r.ori.toFixed(2); $('riBlendOut').textContent = `${r.blend.toFixed(2)} s`;
}
updateRootInertiaPanel();
$('riOn').addEventListener('change', () => { opt.rootInertia.on = $('riOn').checked; store.set('rootInertia', opt.rootInertia); if (!opt.rootInertia.on) rootInertia.stop(); $('riOn').blur(); });
for (const [id, key] of [['riDist', 'dist'], ['riDecel', 'decel'], ['riDir', 'dir'], ['riOri', 'ori'], ['riBlend', 'blend']]) {
  $(id).addEventListener('input', () => { const v = +$(id).value; opt.rootInertia[key] = key === 'decel' && v < 0 ? -1 : v; store.set('rootInertia', opt.rootInertia); updateRootInertiaPanel(); });
  $(id).addEventListener('change', () => $(id).blur());
}
// lab/robotics: the dead body's limb tension (Backspace), remembered; changed while dead, it applies at once
function updateDeadPanel() {
  const d = opt.dead;
  $('deadOn').checked = d.on; $('deadHz').value = String(d.hz); $('deadDamp').value = String(d.damping); $('deadStr').value = String(d.strength); $('deadPose').value = String(d.posture);
  $('deadHzOut').textContent = `${d.hz.toFixed(2)} Hz`; $('deadDampOut').textContent = d.damping.toFixed(2);
  $('deadStrOut').textContent = `${Math.round(d.strength * 100)}%`; $('deadPoseOut').textContent = d.posture.toFixed(2);
  for (const id of ['deadHz', 'deadStr', 'deadPose']) $(id).disabled = !d.on;
}
const applyDead = () => { store.set('dead', opt.dead); updateDeadPanel(); if (robotDead) robot.setDead(deadCfg()); };
updateDeadPanel();
$('deadOn').addEventListener('change', () => { opt.dead.on = $('deadOn').checked; applyDead(); $('deadOn').blur(); });
for (const [id, key] of [['deadHz', 'hz'], ['deadDamp', 'damping'], ['deadStr', 'strength'], ['deadPose', 'posture']]) {
  $(id).addEventListener('input', () => { opt.dead[key] = +$(id).value; applyDead(); });
  $(id).addEventListener('change', () => $(id).blur());
}
// lab/robotics: the Attack tab's options (remembered); a change restarts the fight (it replays the same unless changed)
{
  const fill = (id, list, val) => { $(id).innerHTML = ['random', ...list].map((v) => `<option value="${v}">${v === 'random' ? 'Random' : v}</option>`).join(''); $(id).value = val; };
  fill('atkAttack', ATTACKS, opt.atk.attack); fill('atkBone', TARGET_BONES, opt.atk.bone);
  const rows = ATTACKS.map((a, i) => `<div class="row" style="margin:2px 0"><span style="width:62px;flex:none">${a}</span>
    <span title="trim (60 Hz frames)" style="flex:1">trim <input id="atkTrim${i}" type="number" min="0" max="20" step="1" style="width:40px"></span>
    <span title="extra reach (cm)" style="flex:1">reach <input id="atkReach${i}" type="number" min="0" max="200" step="5" style="width:46px"></span></div>`).join('');
  $('atkPerRows').innerHTML = rows;
  const sync = () => {
    const a = opt.atk;
    $('atkAttack').value = a.attack; $('atkBone').value = a.bone; $('atkPlayer').value = a.player; $('atkHalf').value = a.half; $('atkSword').value = a.sword;
    $('atkWait').value = String(a.wait); $('atkWaitOut').textContent = a.wait.toFixed(2) + ' s';
    $('atkDist').value = String(a.dist); $('atkDistOut').textContent = a.dist.toFixed(2) + ' m';
    $('atkFirst').value = String(a.firstWait); $('atkFirstOut').textContent = a.firstWait.toFixed(2) + ' s';
    $('atkStrikers').checked = a.strikers; $('atkFK').checked = a.fk !== false; $('atkStartIn').checked = a.startInertia !== false; $('atkTemper').checked = a.tempering !== false; $('atkDefense').value = a.defense || 'parry'; $('atkParryFK').checked = a.parryFK !== false; $('atkDodgeRet').checked = a.dodgeReturn !== false; $('atkHitEv').checked = a.hitEvent !== false; $('atkHitRobot').checked = !!a.hitRobot;
    ATTACKS.forEach((x, i) => { $('atkTrim' + i).value = String(a.trim[i]); $('atkReach' + i).value = String(a.reach[i]); });
  };
  const save = (restart = true) => {
    const { trim, reach, ...rest } = opt.atk; store.set('atk', rest); store.set('atkTrim', trim); store.set('atkReach', reach);
    sync(); if (restart && attackMode) reset();
  };
  sync();
  for (const [id, key] of [['atkAttack', 'attack'], ['atkBone', 'bone'], ['atkPlayer', 'player'], ['atkHalf', 'half'], ['atkSword', 'sword']])
    $(id).addEventListener('change', () => { opt.atk[key] = $(id).value; save(); $(id).blur(); });
  for (const [id, key] of [['atkWait', 'wait'], ['atkDist', 'dist'], ['atkFirst', 'firstWait']]) {
    $(id).addEventListener('input', () => { opt.atk[key] = +$(id).value; save(key !== 'wait'); });
    $(id).addEventListener('change', () => $(id).blur());
  }
  $('atkStrikers').addEventListener('change', () => { opt.atk.strikers = $('atkStrikers').checked; save(false); $('atkStrikers').blur(); });
  $('atkFK').addEventListener('change', () => { opt.atk.fk = $('atkFK').checked; save(); $('atkFK').blur(); });
  $('atkStartIn').addEventListener('change', () => { opt.atk.startInertia = $('atkStartIn').checked; save(); $('atkStartIn').blur(); });
  $('atkTemper').addEventListener('change', () => { opt.atk.tempering = $('atkTemper').checked; save(); $('atkTemper').blur(); });
  $('atkDefense').addEventListener('change', () => { opt.atk.defense = $('atkDefense').value; save(); $('atkDefense').blur(); });
  $('atkParryFK').addEventListener('change', () => { opt.atk.parryFK = $('atkParryFK').checked; save(); $('atkParryFK').blur(); });
  $('atkDodgeRet').addEventListener('change', () => { opt.atk.dodgeReturn = $('atkDodgeRet').checked; save(); $('atkDodgeRet').blur(); });
  $('atkHitEv').addEventListener('change', () => { opt.atk.hitEvent = $('atkHitEv').checked; save(); $('atkHitEv').blur(); });
  $('atkHitRobot').addEventListener('change', () => { opt.atk.hitRobot = $('atkHitRobot').checked; save(false); $('atkHitRobot').blur(); });
  ATTACKS.forEach((x, i) => {
    $('atkTrim' + i).addEventListener('change', () => { opt.atk.trim[i] = Math.max(0, Math.round(+$('atkTrim' + i).value || 0)); save(); });
    $('atkReach' + i).addEventListener('change', () => { opt.atk.reach[i] = Math.max(0, +$('atkReach' + i).value || 0); save(); });
  });
  $('atkPerReset').addEventListener('click', () => { opt.atk.trim = [...BP_TRIM]; opt.atk.reach = [...BP_EXTRA_REACH_CM]; save(); $('atkPerReset').blur(); });
  $('tabLab').addEventListener('click', () => { setAttackMode(false); $('tabLab').blur(); });
  $('tabAttack').addEventListener('click', () => { setAttackMode(true); $('tabAttack').blur(); });
}
if (store.get('attackTab', false)) setAttackMode(true);  // back on the Attack tab after a reload
updateCruisePanel();
$('cylSpeed').value = String(opt.cylSpeed);
$('cylSpeed').addEventListener('input', () => { opt.cylSpeed = +$('cylSpeed').value; store.set('cylSpeed', opt.cylSpeed); if (cyl) cyl.speed = opt.cylSpeed; updateCylPanel(); });
$('cylSpeed').addEventListener('change', () => $('cylSpeed').blur());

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
  $('optMain').hidden = t !== 'main'; $('optLab').hidden = t !== 'lab'; $('optReact').hidden = t !== 'react'; store.set('optTab', t);
}
for (const b of document.querySelectorAll('#optTabs button')) b.addEventListener('click', () => { setOptTab(b.dataset.otab); b.blur(); });
setOptTab(['lab', 'react'].includes(store.get('optTab', 'main')) ? store.get('optTab', 'main') : 'main');
// Options > Reaction (lab/robotics, Nov 12): every setting of js/reaction.js, rendered from REACTION_UI; edits apply live
// (no reset); Save stores them as 'react' (the changes from the game). Values changed from the game glow; an entry that
// differs from the last save shows an arrow that reverts it; Reset reverts all to the last save.
{
  const same = (a, b) => JSON.stringify(a) === JSON.stringify(b), clone = (o) => JSON.parse(JSON.stringify(o));
  let saved = clone(reaction);  // what Save last stored (the page loads it)
  const UNDO = (k, i) => `<button type="button" class="rxUndo same" data-undo="${k}"${i === undefined ? '' : ` data-i="${i}"`} tabindex="-1">↶</button>`;
  const gate = { balance: /^balance(?!Off)/, bounds: /^boundsCm$/, limits: /^limit(Speed|Turn)$/, feedback: /^(tolerances|hitTol)$/ };  // a switch dims its own values
  const fmt = (v) => String(Math.round(v * 10000) / 10000);
  const apply = () => {
    agent.balanceCfg = balanceConfig(rx());
    if (sim && sim.applyReaction) sim.applyReaction();
    paint();
  };
  const tip = (f) => `${f[4] ? f[4] + '. ' : ''}Game: ${Array.isArray(REACTION_DEFAULTS[f[0]]) ? REACTION_DEFAULTS[f[0]].join(' ') : typeof REACTION_DEFAULTS[f[0]] === 'boolean' ? (REACTION_DEFAULTS[f[0]] ? 'on' : 'off') : fmt(REACTION_DEFAULTS[f[0]]) + ' ' + (f[2] || '')}`.replace(/"/g, '&quot;');
  const row = (f) => {
    const [k, label, unit, step] = f;
    if (unit === 'list') return `<div class="rxList" data-k="${k}" title="${tip(f)}"><span>${label}</span><div class="rxLine"><input type="text" data-k="${k}">${UNDO(k)}</div></div>`;
    if (unit === 'bool') return `<label class="rxRow" data-k="${k}" title="${tip(f)}"><span>${label}</span><span></span><input type="checkbox" data-k="${k}">${UNDO(k)}</label>`;
    if (unit === 'tol') return `<div data-k="${k}" title="${f[4].replace(/"/g, '&quot;')}"><span>${label}</span>` + REACTION_DEFAULTS[k].map((t, i) => {
      const name = k === 'hitTol' ? (t[0] === 'pelvis' ? 'pelvis alone' : t[0] + ' & up') : t[0];
      return `<div class="rxTol" title="${name} (game: ${t[1]} cm, ${t[2]}°)"><span>${name}</span><input type="number" step="1" min="0" data-k="${k}" data-tol="1" data-i="${i}" data-j="1"><span class="u">cm</span><input type="number" step="1" min="0" data-k="${k}" data-tol="1" data-i="${i}" data-j="2"><span class="u">°</span>${UNDO(k, i)}</div>`;
    }).join('') + '</div>';
    return `<label class="rxRow" data-k="${k}" title="${tip(f)}"><span>${label}</span><input type="number" step="${step}" data-k="${k}"><span class="u">${unit}</span>${UNDO(k)}</label>`;
  };
  $('rxBody').innerHTML = REACTION_UI.map((s, n) => `<details class="rxSec" data-sec="${n}"${store.get('rxShut', []).includes(n) ? '' : ' open'}><summary>${s.title} <b></b></summary><div class="rxNote">${s.note}</div>${s.f.map(row).join('')}</details>`).join('');
  for (const d of $('rxBody').querySelectorAll('details')) d.addEventListener('toggle', () => store.set('rxShut', [...$('rxBody').querySelectorAll('details:not([open])')].map((x) => +x.dataset.sec)));
  function paint() {
    let changed = 0;
    for (const el of $('rxBody').querySelectorAll('input[data-k]')) {
      const k = el.dataset.k, v = reaction[k];
      if (el.dataset.tol) { const x = v[+el.dataset.i][+el.dataset.j]; if (document.activeElement !== el) el.value = fmt(x); el.classList.toggle('rxModIn', x !== REACTION_DEFAULTS[k][+el.dataset.i][+el.dataset.j]); el.style.borderColor = el.classList.contains('rxModIn') ? 'var(--accent)' : ''; continue; }
      if (el.type === 'checkbox') el.checked = !!v; else if (document.activeElement !== el) el.value = Array.isArray(v) ? v.join(' ') : fmt(v);
    }
    for (const box of $('rxBody').querySelectorAll('[data-k]:not(input)')) {
      const k = box.dataset.k, mod = !same(reaction[k], REACTION_DEFAULTS[k]); box.classList.toggle('rxMod', mod); if (mod) changed++;
      const g = Object.keys(gate).find((s) => gate[s].test(k)), arm = /^arm(Force|Torque)$/.test(k) && !reaction.armRight && !reaction.armLeft;
      box.classList.toggle('off', (g && !reaction[g]) || arm);
    }
    for (const d of $('rxBody').querySelectorAll('details')) { const n = d.querySelectorAll('.rxMod').length; d.querySelector('summary b').textContent = n ? `· ${n} changed` : ''; }
    const show = (v) => (typeof v === 'boolean' ? (v ? 'on' : 'off') : Array.isArray(v) ? v.join(' ') : fmt(v));
    for (const u of $('rxBody').querySelectorAll('.rxUndo')) {
      const k = u.dataset.undo, i = u.dataset.i, now = i === undefined ? reaction[k] : reaction[k][+i], was = i === undefined ? saved[k] : saved[k][+i];
      u.classList.toggle('same', same(now, was)); u.title = `Back to the saved value: ${i === undefined ? show(was) : `${was[1]} cm, ${was[2]}°`}`;
    }
    const unsaved = Object.keys(REACTION_DEFAULTS).filter((k) => !same(reaction[k], saved[k])).length;
    $('rxSave').classList.toggle('hot', unsaved > 0);
    $('rxChanged').textContent = (unsaved ? `${unsaved} unsaved` : 'saved') + (changed ? ` · ${changed} changed from the game` : ' · the game\'s values');
  }
  const read = (el) => {
    const k = el.dataset.k;
    if (el.dataset.tol) { const v = parseFloat(el.value); if (!(v >= 0)) return; reaction[k] = reaction[k].map((t) => [...t]); reaction[k][+el.dataset.i][+el.dataset.j] = v; }
    else if (el.type === 'checkbox') reaction[k] = el.checked;
    else if (el.type === 'text') reaction[k] = el.value.split(/[\s,]+/).filter(Boolean);
    else { const v = parseFloat(el.value); if (!Number.isFinite(v)) return; reaction[k] = v; }
    apply();
  };
  $('rxBody').addEventListener('change', (e) => { if (e.target.dataset && e.target.dataset.k) { read(e.target); if (e.target.type === 'checkbox') e.target.blur(); } });
  $('rxBody').addEventListener('keydown', (e) => { if (e.key === 'Enter' && e.target.dataset && e.target.dataset.k) e.target.blur(); });
  $('rxBody').addEventListener('click', (e) => {
    const u = e.target.closest && e.target.closest('.rxUndo'); if (!u) return;
    e.preventDefault(); const k = u.dataset.undo, i = u.dataset.i;
    if (i === undefined) reaction[k] = clone(saved[k]); else { reaction[k] = reaction[k].map((t) => [...t]); reaction[k][+i] = [...saved[k][+i]]; }
    apply();
  });
  $('rxSave').addEventListener('click', () => {
    store.set('react', Object.fromEntries(Object.keys(REACTION_DEFAULTS).filter((k) => !same(reaction[k], REACTION_DEFAULTS[k])).map((k) => [k, reaction[k]])));
    saved = clone(reaction); paint(); $('rxSave').blur(); toast('Reaction saved');
  });
  $('rxRevert').addEventListener('click', () => { setReaction(saved); apply(); $('rxRevert').blur(); toast('Reaction: back to the last save'); });
  $('rxReset').addEventListener('click', () => { setReaction(null); apply(); $('rxReset').blur(); toast('Reaction: the game\'s values (Save to keep them)'); });
  paint();
}
// the Profile panel (top bar): js/profileui.js; it and Options share the right side (opening one closes the other)
const profUI = initProfileUI({ $, store, physics, rig, closeOthers: () => setOptions(false), apply: () => {
  if (sim && sim.applyProfile) sim.applyProfile();
  agent.balanceCfg = balanceConfig(rx());
  $('rxProfNote').hidden = !profile.on; $('magMode').classList.toggle('pfOff', profile.on); $('magLabel').classList.toggle('pfOff', profile.on);
  $('magLabel').dataset.prof = profile.on ? '1' : '';
} });
$('rxProfNote').hidden = !profile.on; $('magMode').classList.toggle('pfOff', profile.on); $('magLabel').classList.toggle('pfOff', profile.on);
$('optsBtn').addEventListener('click', () => { if ($('opts').classList.contains('open')) profUI.setOpen(false); });
// a click anywhere outside the panel (the viewport, the bars) closes it
window.addEventListener('pointerdown', (e) => { if ($('opts').classList.contains('open') && !$('opts').contains(e.target) && !$('optsBtn').contains(e.target)) setOptions(false); }, true);

// ---------------------------------------------------------------- playback state
let mode = 'live', cursor = 0, playing = false, holdDir = 0, holdSince = 0, playAcc = 0;
function enterPlayback(at) {
  if (!rec.length) return;
  if (mode !== 'play') { mode = 'play'; playing = false; }
  cursor = Math.max(0, Math.min(rec.length - 1, at)); playAcc = 0; updateModeUI();
}
function exitPlayback() { mode = 'live'; playing = false; holdDir = 0; acc = 0; updateModeUI(); if (!robotOn) showCruise(null); updateCruisePanel(); }
// Replays are static: the bar exists only in replay (← to enter, Right Ctrl / Esc to leave); the simulation pauses
// meanwhile and live continues from where it paused; a replay never changes it.
// Pause (the button left of the title, or P): live time stops (no NN steps, no physics, nothing recorded); the camera,
// free cam and drawing go on. Resume continues exactly where it stopped. Replay is unaffected.
let paused = false;
function setPaused(p) {
  paused = p; const b = $('pauseBtn');
  b.textContent = paused ? '▶' : '❚❚'; b.classList.toggle('on', paused); b.title = paused ? 'Resume (P)' : 'Pause (P)';
  toast(paused ? 'paused (P or the button resumes)' : 'resumed'); updateModeUI();
}
$('pauseBtn').onclick = () => { setPaused(!paused); $('pauseBtn').blur(); };
function updateModeUI() {
  const show = mode === 'play';
  if (document.body.classList.contains('replay') !== show) { document.body.classList.toggle('replay', show); resize(); }
  $('mode').textContent = mode === 'live' ? (paused ? 'PAUSED' : 'LIVE') : (playing ? 'PLAYBACK ▶' : 'PLAYBACK');
  $('mode').className = mode === 'live' ? '' : 'play';
  $('rplay').textContent = playing ? '❚❚ Pause' : '▶ Play';
}
const timeOf = (i) => ((i + rec.dropped) / 30).toFixed(2) + ' s';

const typing = (e) => e.target && e.target.matches && e.target.matches('input[type=text], input[type=number], input:not([type]), textarea');
window.addEventListener('keydown', (e) => {
  if (!typing(e)) camKeys.add(e.code);  // the free cam's own keys (physical)
  if (keylogKey(e, 'd')) return;  // replaying: the keyboard's simulation keys wait; recording: logged
  onKeyDown(e);
});
function onKeyDown(e) {
  if (e.target === $('resetEvery') || (e.target.matches && e.target.matches('input[type=text], input[type=number], input:not([type]), textarea'))) return;  // typing in a field
  if (['Space', 'ArrowLeft', 'ArrowRight', 'ArrowUp', 'ArrowDown', 'Tab'].includes(e.code)) e.preventDefault();
  if (runFree() && e.code === 'Space') { held.add('Space'); return; }  // free cam: Space lifts the camera (not play / jump)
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
  if (e.code === 'Tab') { e.preventDefault(); if (mode === 'live') { toggleSim(); store.set(simKey(), simOn); } return; }  // (kept per tab and across sessions: Tab only, not robotics switching it off)
  if (e.code === 'Space') { if (mode === 'live') spacePress(); return; }  // robotics (replay: play, above)
  if (e.code === 'Backspace') { e.preventDefault(); if (mode === 'live') killRevive(); return; }  // dead / revive
  if (e.code === 'KeyH') { showTarget = !showTarget; updatePanel(); return; }
  if (e.code === 'Numpad0') { toggleGravity(); return; }
  if (e.code === 'KeyB') { throwCube(); return; }
  if (e.code === 'KeyC') { toggleFreeCam(); return; }
  if (e.code === 'KeyP') { setPaused(!paused); return; }
  if (e.key === '*' || e.code === 'NumpadMultiply') { cycleDisplay(); return; }  // * on AZERTY (next to Enter) or the numpad
  if (e.code === 'BracketLeft' || e.key === '[') { markIn(); return; }
  if (e.code === 'BracketRight' || e.key === ']') { markOut(); return; }
  if (e.code === 'KeyR' && !e.ctrlKey) { reset(); toast(`reset · seed ${opt.seed}`); return; }  // the same run again
  if (e.code === 'KeyT' && !e.ctrlKey) { setSeed(opt.seed + 1); reset(); toast(`reset · seed ${opt.seed}`); return; }  // the next seed
  held.add(e.code);
}
window.addEventListener('keyup', (e) => { camKeys.delete(e.code); if (keylogKey(e, 'u')) return; onKeyUp(e); });
function onKeyUp(e) { held.delete(e.code); if (e.code === 'Space') spaceRelease(); if ((e.code === 'ArrowLeft' && holdDir < 0) || (e.code === 'ArrowRight' && holdDir > 0)) holdDir = 0; }
window.addEventListener('blur', () => { held.clear(); holdDir = 0; spaceDown = null; });
function markIn() { const i = rec.setIn(mode === 'play' ? cursor : rec.length - 1); toast('clip start ' + timeOf(i)); }
function markOut() { const i = rec.setOut(mode === 'play' ? cursor : rec.length - 1); toast('clip end ' + timeOf(i)); }
$('rback').onclick = () => { if (mode === 'live') enterPlayback(rec.length - 2); else enterPlayback(cursor - 1); };
$('rfwd').onclick = () => { if (mode === 'play') enterPlayback(cursor + 1); };
function loopUI() { $('rloop').classList.toggle('on', opt.loop); $('rloop').title = opt.loop ? 'Loop: Play repeats the clip (start…end); click: stop at the end' : 'Play stops at the clip end; click: loop'; }
$('rloop').onclick = () => { opt.loop = !opt.loop; store.set('loop', opt.loop); loopUI(); $('rloop').blur(); };
loopUI();
$('rplay').onclick = () => { const [ca, cb] = rec.range(); if (mode === 'live') enterPlayback(ca); playing = !playing; if (playing && (cursor >= cb || cursor < ca)) cursor = ca; playAcc = 0; updateModeUI(); };
$('rlive').onclick = () => { if (mode === 'play') exitPlayback(); };
$('rin').onclick = markIn; $('rout').onclick = markOut;
$('reset').onclick = () => { reset(); $('reset').blur(); };
// lab/robotics: in the Attack tab the player spawns with the sword in hand, as testNN's begin_f2 equips it (simulated) on
// every agent; Right Ctrl still puts it away until the next reset
function attackSpawnSword() { if (attackMode && !opt.sword) { opt.sword = true; Object.assign(agent.opts, playerOpts()); Object.assign(ghost.opts, agentOpts()); updatePanel(); } }
// The loop (top bar:  start – end  and its box): at the end frame (the frame counter's, 60 a second) the run goes back to
// the start frame, the whole lab as it was there (in medias res, js/medias.js), or, without a start frame, to the reset:
// the character, IK, wall run and sim back to the start. The recording keeps going (rewind across loops); the camera
// keeps its orientation and zoom (orbit) and only its follow point jumps to the character.
function reset() { attackSpawnSword(); keylogReset(); if (sim) sim.clearCubes(); if (robot) robot.takeCubes(); cubeWatch = null; if (robotOn) leaveRobot(false); freshWorlds(); blendOut = null; lastHit = null; barContact = false; updateRobotPanel(); barStart(); agent.reset(...startPose()); resetAttacker(); slopeIK.reset(); wallrun.ik.reset(); rec.clear(); poseCache.clear(); exitPlayback(); follow.p = null; camWall = 0; simReset = true; record(); framesFresh(); }
let replayFrame = null;  // liveFrame (the keys' frame counter, keylogFrame): also the HUD's frame counter after the fps
// lab/robotics, determinism: every reset (R, the periodic one) starts from the same state, so the same input replays the
// same motion: new physics worlds (Jolt keeps contact caches, warm starts and sleep timers from one run to the next),
// and no hand-off state, root inertia or tempering carried over
function freshWorlds() {
  if (sim) { sim = sim.fresh(); sim.mode = opt.mag; if (!gravityOn) sim.setGravity(false); simReset = true; hitEv = null; }
  if (robot) { robot = robot.fresh(opt.oldLab || !sim || window.__noHost ? null : sim); if (cyl) robot.placeBar(cyl.yaw); if (!gravityOn) robot.setGravity(false); robotDead = false; }
  lastSim = simTarget = atkSim = atkSimTarget = null; hitPrevTo = hitGrace = null;  // nothing of the last world reaches the first step (physical feedback, hits)
  applyRobotPhysics();
  robotYawOffset = ROBOT_YAW_OFFSET; robotCmd = null; robotExit = null; robotLast = null; robotShown = null; robotCubesShown = null;
  robotPrev = robotCur = null; lastDrawn = prevDrawn = null; rootInertia.stop(); if (playerTemper) playerTemper.cancel();
}
function periodicReset() { attackSpawnSword(); keylogReset(); if (robotOn) { leaveRobot(false); updateRobotPanel(); } if (sim) sim.clearCubes(); if (robot) robot.takeCubes(); cubeWatch = null; freshWorlds(); acc = 0; blendOut = null; lastHit = null; barContact = false; barStart(); agent.reset(...startPose()); resetAttacker(); slopeIK.reset(); wallrun.ik.reset(); follow.p = null; camWall = 0; simReset = true; record(); framesFresh(); }
$('autoReset').checked = opt.autoReset; $('resetEvery').value = String(opt.resetEvery); $('playKeys').checked = !!opt.playKeys;
$('loopFrom').value = opt.loopFrom === null ? '' : String(opt.loopFrom);
const fitDigits = (el) => { el.style.width = `calc(${Math.max(3, el.value.length)}ch + ${el.id === 'loopFrom' ? 12 : 10}px)`; };  // room for 3 digits, wider for more
for (const id of ['loopFrom', 'resetEvery']) { fitDigits($(id)); $(id).addEventListener('input', () => fitDigits($(id))); }
function setLoop(on) { opt.autoReset = on; $('autoReset').checked = on; store.set('autoReset', on); }
$('autoReset').addEventListener('change', () => { setLoop($('autoReset').checked); $('autoReset').blur(); });
function setResetEvery(n) { opt.resetEvery = Math.max(1, Math.round(+n || 180)); $('resetEvery').value = String(opt.resetEvery); fitDigits($('resetEvery')); store.set('resetEvery', opt.resetEvery); }
$('resetEvery').addEventListener('change', () => setResetEvery($('resetEvery').value));
for (const [id, d] of [['resetUp', 1], ['resetDown', -1]]) {   // the entry's arrows; they never take the keyboard focus
  $(id).addEventListener('pointerdown', (e) => e.preventDefault());
  $(id).addEventListener('click', (e) => setResetEvery(opt.resetEvery + d * (e.shiftKey ? 10 : 1)));
}
// the start frame: Enter starts the loop from it when the run has reached it (frames kept), else nothing happens
$('loopFrom').addEventListener('change', () => {
  const v = $('loopFrom').value.trim();
  if (v === '') { opt.loopFrom = null; store.set('loopFrom', null); return; }
  if (!startMedias(Math.max(0, Math.round(+v)))) { $('loopFrom').value = opt.loopFrom === null ? '' : String(opt.loopFrom); fitDigits($('loopFrom')); }
});
$('loopFrom').addEventListener('keydown', (e) => { if (e.key === 'Enter') $('loopFrom').blur(); });
$('resetEvery').addEventListener('keydown', (e) => { if (e.key === 'Enter') $('resetEvery').blur(); });

// timeline
const rc = $('rcanvas'), rtrack = $('rtrack');
let scrub = null;
function trackIndex(e) { const r = rtrack.getBoundingClientRect(); return Math.round((e.clientX - r.left) / r.width * (rec.length - 1)); }
rtrack.addEventListener('mousedown', (e) => {
  if (!rec.length) return;
  const i = trackIndex(e), [a, b] = rec.range(), px = (rec.length - 1) / Math.max(1, rtrack.clientWidth) * 16;  // a handle grabs within 16 px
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
    steps.push({ i: i + rec.dropped, t: r4((i + rec.dropped) / 30), input: it.in, ...(cyl ? { cyl: r4(it.cyl), cylSpeed: it.cylSpeed, hit: it.hit || undefined } : {}),
      ...(it.robot ? { robot: { ctl: it.robot.ctl, policy: it.robot.policy, cmd: it.robot.cmd, ...(it.robot.dead ? { dead: it.robot.dead } : {}), phase: it.robot.phase.map(r4), bodies: Array.from(it.robot.st, (v) => Math.round(v * 1e5) / 1e5), ...(it.robot.cruise ? { cruise: it.robot.cruise, clean: it.robot.clean } : {}) } } : {}), intent: s.intent, mover: s.mover, root: s.pubRoot.map(r4), yaw: r4(s.pubYaw),
      pin: s.pin.map(r4), frameMs: r4(it.ms), sword: !!it.sword, wall: s.ctl && s.ctl.mode !== 'ground' ? { mode: s.ctl.mode, tilt: r4(s.ctl.tilt || 0), h: r4(s.ctl.h || 0) } : undefined,
      world: pair[1].P.map((p) => p.map(r4)),
      shown: it.frames.map((f) => ({ a: r4(f.a), ...(cyl ? { cyl: r4(f.cyl) } : {}), P: Array.from(f.P, r4), Q: Array.from(f.Q, (v) => Math.round(v * 1e5) / 1e5),
        ...(f.sim ? { sim: { P: Array.from(f.sim.P, r4), Q: Array.from(f.sim.Q, (v) => Math.round(v * 1e5) / 1e5) } } : {}),
        ...(f.cubes ? { cubes: f.cubes.map((c) => ({ p: c.p.map(r4), q: c.q.map(r4), s: c.s })) } : {}),
        ...(f.foc ? { foc: Array.from(f.foc, r4) } : {}) })) });
  }
  return { app: 'minilab', version: 1, created: new Date().toISOString(), hz: 30, range: [a + rec.dropped, b + rec.dropped],
    bones: rig.names, settings: agentOpts(), rootGravity: opt.ground, wallRun: opt.wall, scene: SHAPES,
    stored: (() => { const o = {}; try { for (let i = 0; i < localStorage.length; i++) { const k = localStorage.key(i); if (k.startsWith('minilab.') && k !== 'minilab.keylog' && !k.startsWith('minilab.kept.')) o[k.slice(8)] = store.get(k.slice(8)); } } catch (e) { /* private window */ } return o; })(),
    loop: { from: opt.loopFrom, end: opt.resetEvery, on: opt.autoReset, playKeys: !!opt.playKeys, frame: liveFrame, keylog: store.get('keylog', null),
      passes: loopLog.passes, startFrame: opt.loopFrom !== null && frames.has(opt.loopFrom) ? JSON.parse(JSON.stringify(frames.get(opt.loopFrom), (k, x) => (ArrayBuffer.isView(x) ? Array.from(x) : x))) : null },
    robot: 'steps[].robot (robotics mode, Space): ctl = the slot the rule picked that step (getup when the pelvis, head or a hand is below its Get Up threshold, Options: pelvis 50 cm, head / hands off by default / loco; drawn red / purple; dead = Backspace, no policy, dead = its settings and bodies asleep), policy = the checkpoint that ran it, cmd = the loco command fed (gait -1 idle / 0 walk / 1 run, dir = lab stick x, z = training x, y), phase = the policy phase fed next, bodies = 15 x (origin x, y, z, quaternion x, y, z, w) of the robot after the step, training frame (Z up, metres; lab = (x, z, y)); body order data/robot/rig.json names; cruise = the cruise scores per group (1 = the edge of cruising loco, js/cruise.js), clean = under the thresholds that step (all clean for the window -> back to the NN)',
    cylinder: cyl ? 'steps[].cyl: the bar yaw (rad) after that step (axis (cos, 0, -sin) of it, about scene.cylinder x/z at height y), cylSpeed deg/s, hit: the bar touched one of the character colliders that step (feet excluded; on = the bone, speed = the bar surface speed there m/s, s = along the bar from the pivot m, depth m): in NN locomotion it switches to robotics, in robotics it restarts the hold; shown[].cyl: the yaw drawn' : undefined,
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
const stats = { ik: [], step: [], frame: [], sim: [], robot: [], hits: 0, last: performance.now(), fps: 0, frames: 0, fpsT: performance.now() };
let acc = 0, lastIn = { x: 0, z: 0, run: false }, lastStepMs = 0;
function record() { rec.push(agent.snapshot(), { in: { ...lastIn }, ms: lastStepMs, sword: opt.sword, ...(cyl ? { cyl: cyl.yaw, cylSpeed: cyl.speed, hit: lastHit } : {}), ...(attackMode && atk ? { atk: atkRecord() } : {}),
  ...(robotOn && robotCur ? { robot: { ctl: robotCtl, policy: robotDead ? null : robot.policyKey(robotPolicy(robotCtl)), hz: robot.hz, cmd: robotDead ? null : robotCmd, ...(robotDead ? { dead: { ...robot.dead, asleep: robot.sleeping() } } : {}), st: packRobot(robotCur), phase: [...robot.phase], policyMs: robot.lastPolicyMs, physicsMs: robot.lastPhysicsMs,
    ...(robotCruise ? { cruise: Object.fromEntries(CRUISE_GROUPS.map((g) => [g, Math.round(robotCruise[g] * 100) / 100])), clean: { ...robotClean }, contact: barContact } : {}) } } : {}) }); }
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
function storeFrame(item, a, pose, simPose, cylYaw, robotSt = null, cubes = null, foc = null) {
  if (!item || item.frames.length >= 40) return;
  const ap = attackMode && atkPair ? atkSim || blend(atkPair, a) : null;  // sim mode: the attacker as simulated
  item.frames.push({ a, n: liveFrame, ...packPose(pose), ...(ap ? { atk: packPose(ap), atkSword: atkSwordOn() } : {}), sim: simPose ? packPose(simPose) : null, cam: pose.cam ? Float32Array.from(pose.cam) : null, cyl: cylYaw, robot: robotSt, robotCtl: robotSt ? robotCtl : undefined,
    ...(cubes && cubes.length ? { cubes } : {}), ...(foc ? { foc: Float32Array.from(foc) } : {}) });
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
// lab/robotics, frame-locked (GW): the robot's policy runs at each 30 Hz tick (stepLive); the tick's physics substeps
// (8 at 240 Hz, 2 at 60 Hz) are spread over the frames by game time (robotFrame: the substeps due by the end of the
// frame), and whatever is left runs at the start of the next tick (robotFinishTick) before anything reads the state.
// The robot is drawn as it was at the end of the previous frame (robotShown), one frame behind like the NN's
// interpolated poses, so hand-offs between the two stay in step.
let robotDone = 0, robotShown = null, robotCubesShown = null, robotPhysMs = 0;
function robotSubsteps(upTo) {
  const N = robot.substepsPerTick(), t = performance.now();
  robot.step(robot.actions, upTo - robotDone, robotDone / N, upTo / N); robotDone = upTo; robotPhysMs += performance.now() - t;
}
function robotFinishTick() {
  if (!robotOn || !robot || opt.oldLab) return;
  const N = robot.substepsPerTick();
  if (robotDone < N) robotSubsteps(N);
  robot.tickCubes(); if (!robotDead) robot.headingTick();
  robot.lastPhysicsMs = robotPhysMs; robotPhysMs = 0; robotDone = 0;
}
function robotFrame(a) {
  const N = robot.substepsPerTick(), due = Math.min(N, Math.round(N * Math.min(1, a + FRAME_DT / STEP) + 1e-9));
  if (due > robotDone) robotSubsteps(due);
}
let lastHit = null;
function stepLive() {
  robotFinishTick();
  if (attackMode && atk) { const v = victimInput(); lastIn = { x: v.x, z: v.z, run: v.run }; agent.setInput(v.x, v.z, v.run, v.face); }
  else { lastIn = stick(); applyInput(lastIn); }
  if (attackMode && atk && mode === 'live') attackStep();
  const t0 = performance.now();
  lastHit = null;
  let barMoved = false;
  if (!robotOn && cyl && !attackMode) {  // the bar turns; a hit on a limb (the pose on screen, over the whole sweep) -> robotics
    cyl.advance(STEP); barMoved = true;
    const h = opt.robotOnHit && robot && mode === 'live' ? cyl.hit(agent.published()[1], limbs) : null;
    if (h) {
      lastHit = hitInfo(h); stats.hits++; updateCylPanel();
      toast(`hit on ${h.name}: bar ${h.speed.toFixed(1)} m/s · robotics`);
      toggleRobot(cyl.prevYaw);  // the robot starts from the pose shown, the bar where it was drawn: this step sweeps it in
      barContact = true;
    }
  }
  if (robotOn && opt.oldLab) {  // OLD LAB (temporary): the robot's whole tick here, as before frame-locked time
    if (cyl && !attackMode) { if (!barMoved) cyl.advance(STEP); robot.sweepBar(cyl.prevYaw, cyl.yaw); }
    if (robotDead) {  // dead: physics only (the motors hold the relaxed posture); no policy, cruise or hand-back
      robotPrev = robotCur; robot.coast(); robotCur = robot.state(); robotT += STEP; barContact = false;
      lastStepMs = performance.now() - t0; stats.step.push(lastStepMs); stats.robot.push(lastStepMs);
      record(); updateRobotPanel();
      return;
    }
    robotPrev = robotCur; robotCtl = robotController();
    // the first 0.2 s the motor targets blend from the joints' own velocities to the policy's (js/robot.js act)
    // loco command = the NN's: stick direction (lab x, z -> training x, y), idle / walk / run (Shift)
    const moving = Math.hypot(lastIn.x, lastIn.z) > 1e-6, cmd = { gait: moving ? (lastIn.run ? 1 : 0) : -1, dir: [lastIn.x, lastIn.z] };
    // re-anchor the idle facing where the robot is: when a controller takes over, and when it stops (averaged heading)
    const lastCtl = robotCmd ? robotCmd.ctl : robotCtl;
    if (robotCmd && robotCtl !== lastCtl) robot.anchorFacing();
    else if (robotCmd && robotCmd.gait >= 0 && cmd.gait < 0) robot.anchorFacing(true);
    cmd.ctl = robotCtl;
    robot.act(robotPolicy(robotCtl), opt.sword ? 1 : 0, (robotT / STEP + 1) / ROBOT_ENTRY_TICKS, cmd); robotCur = robot.state(); robotT += STEP; robotCmd = cmd;
    // the hold: the clock runs from when it last became non-Get-Up; a new hit on a limb restarts it
    const rp = boneMap.pose(packRobot(robotCur));
    let ch = null;  // a moving cube (a cube lying on it is not a hit)
    if (opt.robotOnHit && robot.cubes) for (const c of robot.cubes) {
      const sp = M.len(c.prev.v); if (sp < CUBE_HIT_SPEED) continue;
      const x = cubeHit(rp, limbs, c.prev.p, c.cur.p, c.cur.q, c.size); if (x) { ch = { ...x, speed: Math.round(sp * 10) / 10, s: 0, depth: 0, cube: true }; break; }
    }
    const h = (cyl && opt.robotOnHit && !attackMode ? cyl.hit(rp, limbs) : null) || ch || atkContact;
    if (h) { if (!lastHit) lastHit = hitInfo(h); if (!barContact) { stats.hits++; updateCylPanel(); } }
    barContact = !!h;
    if (robotCtl === 'getup') robotLocoAt = null; else if (robotLocoAt === null || h) robotLocoAt = robotT;
    // cruise scores: a group is clean under its threshold (never in Get Up); all clean, with no new hit, for opt.robotHold -> the NN
    if (cruise) {
      robotCruise = cruise.score(cruiseFeatures(robot.rig, robotCur, robot.local));
      robotClean = Object.fromEntries(CRUISE_GROUPS.map((g) => [g, robotCtl === 'loco' && robotCruise[g] <= opt.cruiseTh[g]]));
      cruiseRun = !h && CRUISE_GROUPS.every((g) => robotClean[g]) ? cruiseRun + STEP : 0;
    }
    lastStepMs = performance.now() - t0; stats.step.push(lastStepMs); stats.robot.push(lastStepMs);
    record(); updateRobotPanel(); showCruise(robotCtl, robotCruise, robotClean);
    const back = spaceDown || opt.robotHold >= ROBOT_STAY ? false : opt.cruiseBack && cruise ? cruiseRun >= opt.robotHold - 1e-6
      : robotLocoAt !== null && robotT - robotLocoAt >= opt.robotHold - 1e-6;
    if (back) { leaveRobot(); updateRobotPanel(); showCruise(null); }
    return;
  }
  if (robotOn) {  // robotics: the robot's tick (its physics runs every frame, robotFrame); the NN waits
    if (cyl && !attackMode) { if (!barMoved) cyl.advance(STEP); robot.sweepBar(cyl.prevYaw, cyl.yaw); }
    robotPrev = robotCur; robotCur = robot.state(); robotT += STEP;  // the last tick's physics, finished (robotFinishTick)
    robotDone = 0;  // this tick's substeps: spread over the next frames (robotFrame)
    if (robotDead) {  // dead: physics only (the motors hold the relaxed posture); no policy, cruise or hand-back
      barContact = false;
      lastStepMs = performance.now() - t0; stats.step.push(lastStepMs); stats.robot.push(lastStepMs + robot.lastPhysicsMs);
      record(); updateRobotPanel();
      return;
    }
    // the hold: the clock runs from when it last became non-Get-Up; a new hit on a limb restarts it
    const rp = boneMap.pose(packRobot(robotCur));
    let ch = null;  // a moving cube (a cube lying on it is not a hit)
    if (opt.robotOnHit && robot.cubes) for (const c of robot.cubes) {
      if (!c.prev) continue;
      const sp = M.len(c.prev.v); if (sp < CUBE_HIT_SPEED) continue;
      const x = cubeHit(rp, limbs, c.prev.p, c.cur.p, c.cur.q, c.size); if (x) { ch = { ...x, speed: Math.round(sp * 10) / 10, s: 0, depth: 0, cube: true }; break; }
    }
    const h = (cyl && opt.robotOnHit && !attackMode ? cyl.hit(rp, limbs, cyl.prevYaw - (cyl.yaw - cyl.prevYaw), cyl.prevYaw) : null) || ch || atkContact;
    if (h) { if (!lastHit) lastHit = hitInfo(h); if (!barContact) { stats.hits++; updateCylPanel(); } }
    barContact = !!h;
    if (robotCtl === 'getup') robotLocoAt = null; else if (robotLocoAt === null || h) robotLocoAt = robotT;
    // cruise scores: a group is clean under its threshold (never in Get Up); all clean, with no new hit, for opt.robotHold -> the NN
    if (cruise) {
      robotCruise = cruise.score(cruiseFeatures(robot.rig, robotCur, robot.local));
      robotClean = Object.fromEntries(CRUISE_GROUPS.map((g) => [g, robotCtl === 'loco' && robotCruise[g] <= opt.cruiseTh[g]]));
      cruiseRun = !h && CRUISE_GROUPS.every((g) => robotClean[g]) ? cruiseRun + STEP : 0;
    }
    const back = spaceDown || opt.robotHold >= ROBOT_STAY ? false : opt.cruiseBack && cruise ? cruiseRun >= opt.robotHold - 1e-6
      : robotLocoAt !== null && robotT - robotLocoAt >= opt.robotHold - 1e-6;
    if (!back) {  // the next tick's policy (its physics: the next two frames)
      robotCtl = robotController();
      // the first 0.2 s the motor targets blend from the joints' own velocities to the policy's (js/robot.js policy)
      // loco command = the NN's: stick direction (lab x, z -> training x, y), idle / walk / run (Shift)
      const moving = Math.hypot(lastIn.x, lastIn.z) > 1e-6, cmd = { gait: moving ? (lastIn.run ? 1 : 0) : -1, dir: [lastIn.x, lastIn.z] };
      // re-anchor the idle facing where the robot is: when a controller takes over, and when it stops (averaged heading)
      const lastCtl = robotCmd ? robotCmd.ctl : robotCtl;
      if (robotCmd && robotCtl !== lastCtl) robot.anchorFacing();
      else if (robotCmd && robotCmd.gait >= 0 && cmd.gait < 0) robot.anchorFacing(true);
      cmd.ctl = robotCtl;
      robot.policy(robotPolicy(robotCtl), opt.sword ? 1 : 0, robotT / STEP / ROBOT_ENTRY_TICKS, cmd); robotCmd = cmd;
    }
    if (back) { leaveRobot(); updateRobotPanel(); showCruise(null); }  // the NN steps this same tick (below), as it did when the
    else {  // robot's tick ran in one go: the hand-back reads the last tick's physics, which has just finished
      lastStepMs = performance.now() - t0; stats.step.push(lastStepMs); stats.robot.push(lastStepMs + robot.lastPhysicsMs);
      record(); updateRobotPanel(); showCruise(robotCtl, robotCruise, robotClean);
      return;
    }
  }
  if (blendOut) blendOut.t += STEP;
  const nnSteps = opt.wall ? wallrun.preStep(agent, lastIn, STEP) : true;
  // physical feedback (the game's tolerances): the NN's recurrent state takes the simulated body's deviation first
  if (nnSteps && simOn && sim && !robotOn && lastSim && simTarget && !window.__noFeedback && rx().feedback) agent.physicalFeedback(lastSim, simTarget, (n) => sim.tolerance(n));
  if (nnSteps) agent.step(lower, upper, STEP);
  // Set Root Pelvis Bounds (20 cm): the root kept near the simulated pelvis (pose-preserving), not during defense or a
  // root controller (wall run)
  if (nnSteps && simOn && sim && !robotOn && lastSim && !(parry && parry.active) && !(dodge && dodge.active) && !(agent.rootCtl && agent.rootCtl.owns(agent)) && boundsRadius(rx()) !== null) agent.boundToPelvis(lastSim.P[0], boundsRadius(rx()));
  if (nnSteps && attackMode && atk && parry) defenseStep();
  if (nnSteps && attackMode && hitEv) hitEv.step(agent, STEP);
  const wm = agent.ctl ? agent.ctl.mode : 'ground';
  if (wm === 'ground' || wm === 'land') { if (opt.wall) wallrun.collide(agent); if (opt.ground) rootGravity(agent, STEP); }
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

// ---------------------------------------------------------------- in medias res (js/medias.js; the loop: top bar)
// The whole lab's state is kept at the end of every live frame since the last reset (the last KEEP_FRAMES frames), so
// the loop can go back to any of them. The base keeps the NN agent, the root, the IK springs, the wall run, the follow
// camera, the switches and the keys held (with Play keys); js/sim.js keeps the Jolt world (bodies, joints, contacts,
// the thrown cubes) and its servo. A lab registers the state it adds with medias.part (GENERAL_WORKFLOW.md).
const KEEP_FRAMES = 7200;  // 2 min
const frames = new Map();  // live frame -> the lab's state at its end
medias.part('sim', () => (sim ? sim.saveState() : null), (s) => { if (sim && s) sim.restoreState(s); }, () => !!sim);
medias.part('base', () => ({
  agent: agent.snapshot(), acc, lastIn: { ...lastIn }, camWall, lastIKOff, simOn, simReset, pendingThrow, sword: !!opt.sword,
  lastSim: lastSim && structuredClone(lastSim), simTarget: simTarget && structuredClone(simTarget),  // (the next NN tick's physical feedback: needed from an odd frame, mid-tick)
  free: freeCam, freeFocus: freeFocus && [...freeFocus], follow: follow.p ? { p: [...follow.p], raw: [...follow.raw], v: [...follow.v] } : null,
  ik: slopeIK.getState(), wall: wallrun.getState(), held: [...held].filter((c) => SIM_KEYS.has(c)),
  cubeWatch: cubeWatch && sim ? { i: sim.cubes.indexOf(cubeWatch.cube), t: cubeWatch.t, max: cubeWatch.max } : null,
}), (s) => {
  agent.restore(s.agent); acc = s.acc; lastIn = { ...s.lastIn }; camWall = s.camWall; lastIKOff = s.lastIKOff;
  if (!!opt.sword !== s.sword) { opt.sword = s.sword; Object.assign(agent.opts, playerOpts()); Object.assign(ghost.opts, agentOpts()); }  // lab/robotics: the player's opts
  simOn = s.simOn; simReset = s.simReset; pendingThrow = s.pendingThrow; lastSim = s.lastSim ? structuredClone(s.lastSim) : null; simTarget = s.simTarget ? structuredClone(s.simTarget) : null; updatePanel();
  if (s.follow) { follow.p = [...s.follow.p]; follow.raw = [...s.follow.raw]; follow.v = [...s.follow.v]; } else follow.p = null;
  slopeIK.setState(s.ik); wallrun.setState(s.wall);
  if (opt.playKeys) { held.clear(); for (const c of s.held) held.add(c); }  // the replayed keys go on from these (the free cam stays the viewer's)
  cubeWatch = s.cubeWatch && sim && sim.cubes[s.cubeWatch.i] ? { cube: sim.cubes[s.cubeWatch.i], t: s.cubeWatch.t, max: s.cubeWatch.max } : null;
});
// lab/robotics (GENERAL_WORKFLOW.md, In medias res): the world part keeps the hosted robot and the world's structure
// too (js/sim.js saveState: the attacker, the swords, the strikers, the constraint order, every JS field of the sim);
// the robotics part keeps everything the Attack tab and the robot hand-offs add (js/capture.js: the attacker and its
// seeded stream, the hit events and grace, the Reaction / Profile blends (the sim's), parry / dodge, the tempering,
// the sword gate, the robot hand-off and cruise state, the bar). Settings (opt, Profile, Reaction) are never restored:
// an edit acts from F on.
let robotFailed = false;
medias.version = 'robotics 2026-11-13b';  // the kept frames' format: change it when a part's data changes (an older kept frame is then played to again)
// saving reads only: the live run's physics is the same with or without in medias res (nothing is set back into it)
const simSave = () => (sim ? sim.saveState(robot) : null);
medias.part('sim', simSave, (s) => { if (sim && s && !sim.restoreState(s, robot)) console.warn('in medias res: Jolt restore failed'); }, () => !!sim && (!!robot || robotFailed));
const RX_STATIC = new Set(['MLP', 'Rig', 'SlashModel', 'ParryModel', 'DodgeModel', 'CruiseModel', 'Geometry', 'Policy', 'RobotView', 'Recorder', 'SkinView', 'Sim', 'Robot', 'Follow', 'Promise']);
const rxCap = makeCapture((v, k) => k === 'opts' || k === 'rig' || k === 'nets' || k === 'model' || k === 'env' || (v != null && (v === opt || v === profile || v === reaction || v === contract || v === physics
  || (atk && v === atk.c) || RX_STATIC.has(v.constructor && v.constructor.name) || (sim && v instanceof sim.J.WrapperObject))));
const rxVars = () => ({ atkPair, atkShown, atkContact, atkSpecs, atkHitThis, atkPrevStrikers, simStrikeLast, hitPrevTo, hitGrace, atkSim, atkSimTarget, atkVictim, atkParryNote,
  robotOn, robotPrev, robotCur, robotCtl, lastDrawn: lastDrawn && { ...lastDrawn, t: 0 }, prevDrawn: prevDrawn && { ...prevDrawn, t: 0 }, robotYawOffset, robotBlendIn, robotCmd, robotT, robotCamFrom, robotLast, blendOut, robotExit,
  robotLocoAt, barContact, robotCruise, robotClean, cruiseRun, robotDead, spaceDown, gravityOn, robotDone, robotShown, robotCubesShown, lastHit });
const rxRoots = () => ({ agent, atk, playerAnkle, atkAnkle, swordGate, atkStats, parry, dodge, playerTemper, hitEv, cyl, rootInertia, boneMap, v: rxVars() });
medias.part('robotics', () => rxCap.save(rxRoots()), (d) => {
  const r = rxCap.restore(d, rxRoots());
  // (a frame kept before a model finished loading never takes a loaded one away)
  parry = r.parry || parry; dodge = r.dodge || dodge; playerTemper = r.playerTemper || playerTemper; hitEv = r.hitEv; boneMap = r.boneMap || boneMap;
  if (hitEv) hitEv.sim = sim;  // (its world is the page's)
  agent.balanceCfg = balanceConfig(rx());  // settings are the page's (an edit acts from F on)
  ({ atkPair, atkShown, atkContact, atkSpecs, atkHitThis, atkPrevStrikers, simStrikeLast, hitPrevTo, hitGrace, atkSim, atkSimTarget, atkVictim, atkParryNote,
    robotOn, robotPrev, robotCur, robotCtl, lastDrawn, prevDrawn, robotYawOffset, robotBlendIn, robotCmd, robotT, robotCamFrom, robotLast, blendOut, robotExit,
    robotLocoAt, barContact, robotCruise, robotClean, cruiseRun, robotDead, spaceDown, gravityOn, robotDone, robotShown, robotCubesShown, lastHit } = r.v);
  if (cyl) cyl.draw(cyl.yaw);
  if (robotView && !robotOn) robotView.hide();
  updateRobotPanel();
}, () => pendingLoads === 0 && (!store.get('attackTab', false) || (attackMode && !!atk && !!dodge)));  // the Attack tab set up (it resets the fight once loaded)
// the loop's last passes, frame by frame (Send to Claude): the world's motion hash and a hash of the JS state, so a
// pass that plays out differently shows from which frame on
const loopLog = { passes: [], last: -1 };
function loopLogFrame(f, snap) {
  if (f <= loopLog.last || !loopLog.passes.length) { loopLog.passes.push({}); if (loopLog.passes.length > 3) loopLog.passes.shift(); }
  loopLog.last = f;
  const sim = snap && snap.sim; let h = 2166136261; const str = JSON.stringify(snap && snap.robotics) || '';
  for (let i = 0; i < str.length; i++) h = Math.imul(h ^ str.charCodeAt(i), 16777619);
  loopLog.passes[loopLog.passes.length - 1][f] = [sim ? sim.motion ?? null : null, h >>> 0];
}
const keptNote = (r) => { if (!r.ok) toast("the loop's start frame could not be kept across reloads (this page's storage is blocked): a reload plays to it again"); };
let rekeep = null;  // a start frame to keep again across reloads once the run reaches it (resumeKept)
function keepFrame() {
  if (globalThis.__noKeep) { if (window.minilab && window.minilab.frames.__probe) window.minilab.frames.__probe(liveFrame); return; }  // (tests: the run without in medias res, its frames probed)
  const snap = medias.save(); frames.set(liveFrame, snap); loopLogFrame(liveFrame, snap);
  if (rekeep === liveFrame && opt.loopFrom === rekeep) { keep('medias', { f: rekeep, snap: structuredClone(snap), keylog: store.get('keylog', null) }).then(keptNote); rekeep = null; }
  if (liveFrame % 60 === 0) for (const k of frames.keys()) if (k < liveFrame - KEEP_FRAMES) frames.delete(k);
}
function framesFresh() { frames.clear(); keepFrame(); }  // a reset: frame 0
// back to frame f (kept): the lab as it was at its end, the stored run's keys from there (Play keys)
function restoreFrame(f) {
  medias.restore(structuredClone(frames.get(f))); liveFrame = f;  // (a copy: the parts may keep what they are given, and the kept frame must never change)
  keylog = null; keyplay = opt.playKeys ? keyplayFrom(f) : null;
  record(); updateKeysUI();
}
const loopStart = () => (opt.loopFrom !== null && opt.loopFrom > 0 && opt.loopFrom < opt.resetEvery && frames.has(opt.loopFrom) ? opt.loopFrom : null);
function loopEnd() {  // after a live frame: at the end frame, back to the start frame (or the reset)
  if (!opt.autoReset || liveFrame < opt.resetEvery) return;
  const f = loopStart();
  if (f !== null) restoreFrame(f); else periodicReset();
}
function restartLoop() { const f = loopStart(); if (opt.autoReset && f !== null) { if (mode === 'play') exitPlayback(); restoreFrame(f); } else reset(); }
// the start frame typed in: reached -> the loop from it (the loop and Play keys switched on, out of replay, playing);
// not reached -> a short note, nothing else
function startMedias(f) {
  if (f >= opt.resetEvery) { pop(`the start must come before the end frame (${opt.resetEvery})`, 1500); return false; }
  if (!frames.has(f)) { pop(f > liveFrame ? `frame ${f} not reached yet` : `frame ${f} is no longer kept`, 1000); return false; }
  if (mode === 'play') exitPlayback();
  if (paused) setPaused(false);
  if (!opt.playKeys) { keylogStore(); keylog = null; opt.playKeys = true; $('playKeys').checked = true; store.set('playKeys', true); }  // the run so far is the one the loop replays
  setLoop(true); opt.loopFrom = f; store.set('loopFrom', f);
  const snap = structuredClone(frames.get(f));  // (copied now: IndexedDB stores it later, after the run went on)
  restoreFrame(f);
  keep('medias', { f, snap, keylog: store.get('keylog', null) }).then(keptNote);  // kept across reloads: a code change acts from here
  pop(`loop ${f} – ${opt.resetEvery}`, 1000);
  return true;
}
// after a reload: the kept start frame (same start, loop on), once every part can restore
// The run waits (no game frame) until the kept frame is read and, if there is one, restored: a reload (or the page
// coming back) starts at F at once instead of playing from frame 0 up to it. Given up after 120 s (a part never ready).
let resume = null, resumeWait = true, resumeT0 = performance.now();
kept('medias').then((k) => { if (k && k.snap && opt.autoReset && opt.loopFrom === k.f) resume = k; resumeWait = !!resume; resumeT0 = performance.now(); }, () => { resumeWait = false; });
function resumeKept() {
  if (!resume) return;
  try { resumeKeptNow(); } catch (e) {  // a kept frame that cannot be resumed: dropped, the run from the reset (the error shown)
    console.error(e); resume = null; resumeWait = false; framesFresh(); toast('the kept loop frame could not be restored: the run starts from the reset'); if (window.__showErr) window.__showErr(e, 'kept frame');
  }
}
function resumeKeptNow() {
  if (!medias.ready() || mode !== 'live') { if (performance.now() - resumeT0 > 120000) { resume = null; resumeWait = false; } return; }
  const k = resume; resume = null;
  if (k.keylog) store.set('keylog', k.keylog);
  if (!medias.fits(k.snap)) {  // kept by an older version (a part missing or changed): the run plays to F again, then loops; F kept anew
    framesFresh(); rekeep = k.f; resumeWait = false; toast(`the kept frame ${k.f} is from an older version: the run plays to it once, then loops from it`); return;
  }
  frames.set(k.f, k.snap);
  try { restoreFrame(k.f); pop(`loop ${k.f} – ${opt.resetEvery} (kept frame)`, 1500); } catch (e) { console.error(e); framesFresh(); toast(`the kept frame ${k.f} does not fit this version: run to it again`); if (window.__showErr) window.__showErr(e, 'kept frame'); }
  resumeWait = false;
}
let popTimer = 0;
function pop(text, ms = 1000, el = $('loopFrom')) {  // a short note under the loop's entries
  const p = $('pop'), r = el.getBoundingClientRect();
  p.textContent = text; p.style.left = `${r.left}px`; p.style.top = `${r.bottom + 6}px`; p.style.display = 'block';
  clearTimeout(popTimer); popTimer = setTimeout(() => { p.style.display = 'none'; }, ms);
}

record();
updateCylPanel();
resize();
$('loading').remove();
// Frame-locked (GENERAL_WORKFLOW.md, Frame-locked time): every presented frame advances the game by exactly
// FRAME_DT (1/60 s), like the game's fixed 60 Hz clock: the NN steps every other frame, the physics takes one 1/60 s
// step per frame. Frames are presented at most 60 x speed times a second (the top bar's speed is the fps cap: ½× = 30
// fps, so the game runs at half speed; on faster displays a frame waits for its due time); a frame that takes longer
// than its due time slows the game down instead of catching up.
const FRAME_DT = 1 / 60, FRAME_EARLY_MS = 3.5;
let prevT = performance.now(), lastShown = null, frameDue = 0;
// a frame that throws shows its error (index.html) and the next frame still comes: the view never stops on one error
function frame(now) { try { frameBody(now); } catch (e) { console.error(e); if (window.__showErr) window.__showErr(e, 'frame'); scheduleFrame(frame); } }
function frameBody(now) {
  if (opt.oldLab && opt.realClock) frameDue = now;  // (old real-time clock: no cap, the due time stays on the clock, and the speed scales its measured time)
  else if (now < frameDue - FRAME_EARLY_MS) { if (NO_RENDER) setTimeout(() => frame(performance.now()), Math.max(0, frameDue - FRAME_EARLY_MS - now)); else scheduleFrame(frame); return; }  // the fps cap: 60 x speed (?norender: a timer, not a busy loop)
  const every = 1000 * FRAME_DT / opt.speed;
  frameDue = now - frameDue > every ? now + every : frameDue + every;
  const real = opt.oldLab && opt.realClock, realDt = Math.min(0.25, (now - prevT) / 1000), dt = real ? Math.min(0.1, realDt) * opt.speed : FRAME_DT; prevT = now;  // (OLD LAB + its real-time clock: the pre-overhaul clock, not replayable)
  moveFreeCam(realDt);  // the free cam is the viewer's, not the game's: real time at any speed
  resumeKept();  // a loop kept across a reload, once the worlds are loaded
  const f0 = performance.now();
  let shown, alpha = 1, cut = false;
  if (mode === 'live') {
    const hold = paused || resumeWait;  // (resumeWait: a kept loop frame not restored yet)
    if (!hold) keylogFrame();  // the replayed keys and camera of this frame (or the camera recorded); paused: no game frame
    acc += hold ? 0 : dt;
    let n = 0;
    const due = () => acc >= STEP;
    while (due() && n++ < 4) {
      stepLive(); acc -= STEP;
      // a step that will not get a frame of its own (slow frame): its end pose still goes into the movie
      if (due() && n < 4) { const p = livePose(pairOf(-1), 1, STEP, false); storeFrame(rec.items[rec.length - 1], 1, p, simOn ? lastSim : null, cyl ? cyl.yaw : 0, p.robot || null, null, follow.p); }
    }
    if (due()) acc %= STEP;
    alpha = Math.min(1, acc / STEP);
    // lab/robotics: the robot drawn as it was at the end of the last frame, then this frame's physics (robotFrame)
    if (robotOn && robot && !opt.oldLab && !hold) { robotShown = robot.state(); robotCubesShown = robot.cubesNow(); robotFrame(alpha); }
    shown = pairOf(-1);
  } else {
    const rate = playing ? 1 : (holdDir && now - holdSince > 250 ? holdDir : 0);
    if (rate) {
      playAcc += dt * 30 * Math.abs(rate);
      const [ca, cb] = rec.range();
      while (playAcc >= 1) {
        playAcc -= 1; cursor += playing ? 1 : rate;
        if (playing && cursor > cb) {  // the clip's end: Loop (default) starts it again, else Play stops there
          if (opt.loop) cursor = ca; else { cursor = cb; playing = false; playAcc = 0; updateModeUI(); break; }
        }
      }
      if (playing && cursor < ca) { cursor = ca; playAcc = 0; }
      if (cursor >= rec.length - 1) { cursor = rec.length - 1; if (playing && !opt.loop) { playing = false; updateModeUI(); } }
      if (cursor < 0) cursor = 0;
    }
    alpha = playing ? playAcc : 1;
    cut = lastShown !== null && Math.abs(lastShown - cursor) > 1;
    lastShown = cursor;
    const item = rec.at(cursor), fr = frameAt(item, alpha);
    replayFrame = fr ? fr.n : null;
    if (fr) {  // the movie: exactly what was shown live, nothing recomputed
      const pose = unpackPose(fr);
      if (cyl) cyl.draw(fr.cyl ?? item.cyl);
      drawPose(pose, fr.robot ? { pin: [0, 0] } : item.s, item.sword, fr.sim ? unpackPose(fr.sim) : null);
      rootDraw(fr.robot ? null : item.s, fr.a);  // NN root: not while the robot drives
      drawAttacker(fr.atk ? unpackPose(fr.atk) : null, !!fr.atkSword);
      drawCubes(fr.cubes);
      const rc = fr.robot ? replayCruise(cursor) : null;
      tint(fr.robot ? fr.robotCtl || (item.robot && item.robot.ctl) || 'getup' : null, rc && rc.clean);
      showCruise(rc ? rc.ctl || 'getup' : null, rc && rc.sc, rc && rc.clean, rc ? rc.run : 0, true);
      updateCruisePanel(rc && rc.sc);
      if (fr.robot && opt.robotShapes && robotView) robotView.draw(fr.robot, fr.robotCtl); else if (robotView) robotView.hide();
      replayCamera(pose, fr, dt, cut);
      if (!NO_RENDER) renderer.render(scene, camera);
      stats.frame.push(performance.now() - f0); stats.frames++;
      if (now - stats.fpsT > 500) { stats.fps = stats.frames * 1000 / (now - stats.fpsT); stats.frames = 0; stats.fpsT = now; }
      hud(); drawTrack(); scheduleFrame(frame); return;
    }
    shown = pairOf(cursor);
  }
  if (mode === 'live') lastShown = null;
  const frozen = (mode === 'play' && !playing) || (mode === 'live' && paused);
  const pose = mode === 'live' ? livePose(shown, alpha, frozen ? 0 : dt, cut) : finalPose(shown, alpha, frozen ? 0 : dt, cut);
  let simPose = null;
  let cubes = null;
  const cylYaw = !cyl ? 0 : mode === 'live' ? cyl.at(alpha) : rec.at(cursor).cyl;
  if (cyl) cyl.draw(cylYaw);
  if (mode === 'live') atkShown = attackMode && atkPair ? blend(atkPair, alpha) : null;
  if (mode === 'live' && attackMode && atk) atk.stretch.advance(frozen ? 0 : dt);  // the forearm stretch return's clock (game ticks)
  drawAttacker(mode === 'live' ? atkShown : null, atkSwordOn());
  const before = mode === 'live' && sim && !robotOn && sim.cubes && sim.cubes.length ? new Map(sim.cubes.map((c) => [c, sim.cubeState(c)])) : null;
  if (sim && sim.setBarActive) sim.setBarActive(!attackMode);  // the Attack tab hides the bar: out of the sim world too
  if (mode === 'live' && sim && sim.setFoePose) {  // the attacker as a physical character in the sim world (js/sim.js Foe), driven to the pose drawn this frame
    const on = simOn && !robotOn && attackMode && atkShown && opt.atk.strikers;
    sim.setFoePose(on ? atk.stretch.physicalTarget(atkShown) : null, on && atkSwordOn() ? BLADE : null);  // the hands' drive targets at the returning physical length
    if (on) {  // the wrists' and ankles' length leeway (js/limbrange.js)
      ['hand_l', 'hand_r'].forEach((h, i) => sim.setLimbRange(sim.foe, h, ...atk.stretch.range(i)));
      atkAnkle.request(atk.slash && !atk.slash.half ? ANKLE.attack : opt.calf ? ANKLE.loco : 0); atkAnkle.advance(frozen ? 0 : dt);
      for (const f of ['foot_l', 'foot_r']) sim.setLimbRange(sim.foe, f, ...atkAnkle.range());
    }
    if (on) sim.setFoeDamping(atk.slash ? 0 : JOINT_DAMPING[0][1]);  // the game zeroes the added damping during the agent's attacks
    if (on) sim.setCalvesLoco(sim.foe, !atk.slash);  // its calves meet bodies only during its attacks (the game's limb filters)
    if (on) sim.setSelfMask(sim.foe, !!(atk.slash && atk.slash.hitFrame < 0));  // no body-body self-collision from its attack's start to the first Hit output
    if (on) sim.setArmGate(sim.foe, !!(atk.slash && atk.slash.armedFrame >= 0 && SWORD_ATTACKS.has(atk.slash.family)));  // sword attacks: no arm anti-jiggle from Armed to the end
    if (on && sim.setBladeGate) { const [ext, own] = swordGateStep(atk.slash, !frozen); sim.setBladeGate(sim.foe, globalThis.__noSwordGate ? true : ext, globalThis.__noSwordGate ? true : own); }  // the sword's attack-phase collision
  }
  if (mode === 'live' && simOn && sim && !robotOn && sim.setSword) sim.setSword(sim, opt.sword ? BLADE : null);  // the player's drawn sword, welded to hand_r
  if (mode === 'live') atkSim = atkSimTarget = null;
  if (mode === 'live' && simOn && sim && !robotOn) {  // the physical character follows the pose shown this frame
    // the player's ankles: the calf clamp leeway in locomotion, none in parry / dodge
    if (simReset || sim.parked) playerAnkle.reset();
    playerAnkle.request((parry && parry.active) || (dodge && dodge.active) ? 0 : opt.calf ? ANKLE.loco : 0); playerAnkle.advance(frozen ? 0 : dt);
    for (const f of ['foot_l', 'foot_r']) sim.setLimbRange(sim, f, ...playerAnkle.range());
    if (simReset || sim.parked) { sim.reset(pose); sim.setCylinder(cylYaw, true); simReset = false; simTarget = null; } else { sim.setCylinder(cylYaw); stats.sim.push(sim.step(pose, frozen ? 0 : dt)); simTarget = pose; }
    simPose = lastSim = sim.pose(pose);
    atkSim = attackMode && atkShown ? sim.foePose(atkShown) : null; atkSimTarget = atkSim ? atkShown : null;
    if (atkSim) drawAttacker(atkSim, atkSwordOn());  // the attacker as simulated
    hitEventFrame(simPose);
    if (window.__probe) window.__probe(pose, simPose, atkShown, atkSim, atk);  // tests (tests/hitreaction.cjs, tests/attacker_jiggle.cjs)
    cubeFrame(pose); cubes = sim.cubeStates();
  } else if (mode === 'live' && sim && !robotOn && (pendingThrow || (sim.cubes && sim.cubes.length))) {  // sim mode off: the cubes alone
    sim.setCylinder(cylYaw); sim.park(); sim.stepFree(frozen ? 0 : dt); cubeFrame(pose); cubes = sim.cubeStates();  // lab/robotics: the bar too
  } else if (mode === 'live' && robotOn) {  // robotics: the cubes are in the robot's world (B throws there)
    if (pendingThrow) { pendingThrow = false; const l = cubeLaunch(pose, { x: 0, z: 0 }); robot.addCube({ p: l.p, q: [0, 0, 0, 1], v: l.v, w: [0, 0, 0], size: CUBE.size, mass: CUBE.mass, v0: CUBE.speed }); toast(`cube ${CUBE.mass} kg at ${CUBE.speed} m/s`); }
    cubes = opt.oldLab ? robot.cubesAt(alpha) : robotCubesShown || robot.cubesNow();
  }
  if (before && cubeToRobot(before, simPose || pose)) cubes = robot.cubesAt(0);
  const robotSt = pose.robot || null;
  const foc = mode === 'live' ? updateCamera(attackFocus(pose, atkShown), dt, cut) : (replayCamera(pose, null, dt, cut), null);
  if (mode === 'live') { lastLivePose = pose; if (!paused && !resumeWait) storeFrame(rec.items[rec.length - 1], alpha, pose, simPose, cylYaw, robotSt, cubes, foc); }
  drawCubes(mode === 'live' ? cubes : null);
  if (mode === 'live' && !robotOn) { prevDrawn = lastDrawn; lastDrawn = { pose, t: now, yaw: shown.snap.prevPubYaw + M.wrapAngle(shown.snap.pubYaw - shown.snap.prevPubYaw) * alpha }; }
  if (mode === 'live' && !paused && !resumeWait) { keepFrame(); loopEnd(); }  // this frame's state kept (in medias res), then the loop
  drawPose(pose, robotSt ? { pin: [0, 0] } : shown.snap, mode === 'live' ? opt.sword : rec.at(cursor).sword, simPose);
  rootDraw(robotSt ? null : shown.snap, alpha);  // NN root: not while the robot drives
  tint(robotSt ? robotCtl : null, robotSt ? robotClean : null);
  if (robotSt && opt.robotShapes && robotView) robotView.draw(robotSt, robotCtl); else if (robotView) robotView.hide();
  if (!NO_RENDER) renderer.render(scene, camera);
  stats.frame.push(performance.now() - f0); stats.frames++;
  if (now - stats.fpsT > 500) { stats.fps = stats.frames * 1000 / (now - stats.fpsT); stats.frames = 0; stats.fpsT = now; }
  hud();
  drawTrack();
  scheduleFrame(frame);
}
// live: the robot in robotics, else the NN (with the robot -> NN blend while it runs)
function livePose(shown, alpha, dt, cut) { return robotOn && robotCur ? robotPose(alpha) : applyBlendOut(finalPose(shown, alpha, dt, cut), alpha); }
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
// The viewport's top left shows only the frame counter since the last reset (live frames, 60 a second of game time; in
// replay the replayed moment's) and, in replay, the recording's 30 Hz step (as in sent clips: steps[].i); the fps sits
// at the top bar's right end.
function hud() {
  const avg = (a) => (a.length ? a.reduce((x, y) => x + y, 0) / a.length : 0);
  if (stats.sim.length > 120) stats.sim.splice(0, stats.sim.length - 120);
  $('fps').textContent = `${stats.fps.toFixed(0)} fps`;
  $('hud').textContent = (mode === 'live' ? `${liveFrame}` : replayFrame != null ? `${replayFrame}` : '') + (mode === 'play' ? `\nstep ${cursor + rec.dropped} / ${rec.length - 1 + rec.dropped}` : '');
  if (simOn && stats.sim.length) $('simCost').textContent = `${avg(stats.sim).toFixed(2)} ms / frame`;
  if (stats.robot.length > 60) stats.robot.splice(0, stats.robot.length - 60);
  if (robotOn && stats.robot.length && robotCur) $('robotCost').textContent = `${avg(stats.robot).toFixed(1)} ms / step · pelvis ${(robotCur[0].p[2] * 100).toFixed(0)} cm` + (robotDead ? ` · asleep ${robot.sleeping()} / ${robot.bodies.length}` : '');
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
keylogReset();  // recording (or replaying) from the start
framesFresh();  // frame 0 kept (every part is defined by now)
scheduleFrame(frame);
function place(x, z, yawDeg = 0) {  // automation: put the character standing on the terrain at (x, z)
  if (cyl) cyl.reset();
  const y = groundBelow(x, z, 100); agent.reset([x, y, z], yawDeg * Math.PI / 180); slopeIK.reset(); wallrun.ik.reset(); rec.clear(); poseCache.clear(); follow.p = null; camWall = 0; simReset = true; record();
}
window.minilab = { agent, rec, rig, opt, stats, get hitEv() { return hitEv; }, setSwordForTests: (on) => setSword(on), place, camera, rootDraw, medias, frames, startMedias, restoreFrame, get liveFrame() { return liveFrame; }, get loading() { return pendingLoads + (medias.ready() ? 0 : 1); }, get keyplay() { return keyplay; }, get mode() { return mode; }, get cursor() { return cursor; }, held, clipData, enterPlayback, set drive(v) { drive = v; }, get drive() { return drive; }, exitPlayback, orbit, hudFull, get skins() { return skins; }, get sim() { return sim; }, get simOn() { return simOn; }, toggleSim, throwCube, set camRoot(v) { camRoot = v; }, set camTrace(v) { camTrace = v; }, get camTrace() { return camTrace; }, cyl, get robot() { return robot; }, get robotOn() { return robotOn; }, toggleRobot, get robotCur() { return robotCur; }, get robotView() { return robotView; }, get robotExit() { return robotExit; } };
