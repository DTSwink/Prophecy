// lab/robotics: the Profile (top bar, Profile panel): the victim's reaction to hits from scratch, per collider (its
// Always acts on the attacker too: js/sim.js applyFoeProfile). Two body
// states, each a value set per physics body: Always (the body at rest; defaults = the Unreal setup as ported, Options >
// Reaction sections 5-6) and Hit (applied to every body at each counted hit contact, then blended back to Always; it
// starts equal to Always, so a hit changes nothing on the body until it is edited). Misc: the rest of what acts on the
// victim (the root push, stun, head twist, the blend timings, the root settings). On (the big checkbox, default) it
// supersedes Options > Reaction's Unreal chain; off, that chain runs as before. Read at use time by js/sim.js,
// js/hitevent.js and js/app.js (rx(): the active Misc / Reaction settings).
import { reaction, REACTION_DEFAULTS, REACTION_UI } from './reaction.js';
import { JOINT_DAMPING, AUTHORED_LIMIT_BONES, ARM_BONES } from './sim.js';

// the per-body values, in the popup's order: [key, label, unit, min, max, step, tip]; joint: only bodies with a parent joint
export const BODY_FIELDS = [
  ['lin', 'Magnetisation, position', '', 0, 1, 0.01, 'how hard the servo pulls the body to its pose position: 1 = rigid, 0 = free'],
  ['ang', 'Magnetisation, rotation', '', 0, 1, 0.01, 'how hard the servo turns the body to its pose rotation: 1 = rigid, 0 = free'],
  ['tolL', 'Tolerance, position', 'cm', 0, 50, 1, 'physical feedback: how far the body may be off its pose before the NN reads where it really is (0 = the NN takes every bit of the deviation into its pose)'],
  ['tolA', 'Tolerance, rotation', '°', 0, 180, 1, 'the same for its rotation'],
  ['damp', 'Joint damping', '', 0, 300, 5, 'angular damping on the joint to its parent (Set Jolt Joint Locomotion Damping): resists the joint turning fast', true],
  ['mode', 'Magnetisation mode', '', 0, 1, 0.01, '1 = the body follows its world target, 0 = its target relative to its parent body'],
  ['limits', 'Joint limits', 'bool', 0, 1, 1, "the physics asset's angular limits on the joint to its parent (off: it rotates freely)", true],
  ['motor', 'Anti-jiggle motor', 'bool', 0, 1, 1, 'a velocity motor carries this body\'s servo instead of setting its velocity: steadier (force / torque: Misc)'],
];

// Misc: the Reaction settings kept (their tab's labels and tips) and the Hit blend timings
export const MISC_DEFAULTS = (() => {
  const keys = ['pushMax', 'pushDelay', 'pushSpread', 'pushBraking', 'stun', 'balanceOff', 'grace', 'hold', 'modeBlend', 'strengthBlend', 'lateral', 'twistGain', 'twistMax',
    'feedback', 'armForce', 'armTorque', 'balance', 'balanceHz', 'balanceDamping', 'balanceMaxSpeed', 'balanceTolerance', 'balanceSpeedGate', 'balanceInputGate', 'bounds', 'boundsCm', 'limits', 'limitSpeed', 'limitTurn'];
  const o = Object.fromEntries(keys.map((k) => [k, JSON.parse(JSON.stringify(REACTION_DEFAULTS[k]))]));
  o.switchBack = 1;  // the Unreal chain's arm anti-jiggle off: 1 s
  return o;
})();
const RX = Object.fromEntries(REACTION_UI.flatMap((s) => s.f).map((f) => [f[0], f]));
const mf = (k, label, tip) => { const f = RX[k] || [k, '', '', 0.01, '']; return [k, label || f[1], f[2], f[3], tip || f[4]]; };
export const MISC_UI = [
  { title: 'On a hit', note: 'once per attack, at its first contact with you', f: ['pushMax', 'pushDelay', 'pushSpread', 'pushBraking', 'stun', 'balanceOff', 'grace'].map((k) => mf(k)) },
  { title: 'Hit profile: back to Always', note: 'every counted contact applies the Hit tab to the whole body; then', f: [
    mf('hold', 'Hold', 'nothing blends back during this; each contact restarts it'),
    mf('modeBlend', 'Mode back over', 'the magnetisation modes return to Always (smoothstep)'),
    mf('strengthBlend', 'Magnetisation, tolerance, damping back over', 'they return to Always (smoothstep)'),
    ['switchBack', 'Joint limits & motors back after', 's', 0.05, 'the Hit tab\'s joint limits and anti-jiggle motors hold this long, then Always\'s'] ] },
  { title: 'Head twist', note: 'a lateral attack touching the head, every contact', f: ['lateral', 'twistGain', 'twistMax'].map((k) => mf(k)) },
  { title: 'Always', note: 'the body, hit or not', f: [
    mf('feedback'), mf('armForce', 'Anti-jiggle motor force', 'the motors\' force limit (the bodies with Anti-jiggle motor on)'), mf('armTorque', 'Anti-jiggle motor torque')] },
  { title: 'The root, always', note: 'where the NN thinks you stand', f: ['balance', 'balanceHz', 'balanceDamping', 'balanceMaxSpeed', 'balanceTolerance', 'balanceSpeedGate', 'balanceInputGate', 'bounds', 'boundsCm', 'limits', 'limitSpeed', 'limitTurn'].map((k) => mf(k)) },
];

const clone = (o) => JSON.parse(JSON.stringify(o));
export const profile = { on: false, always: {}, hit: {}, misc: clone(MISC_DEFAULTS) };  // off until initProfile (the page; node tests keep the Unreal path)
let bodyNames = [], bodyBone = [], rigNames = [], rigParents = [], rigBody = [], unreal = {};
export const profileBodies = () => bodyNames;
export const unrealAlways = () => unreal;
// the bodies under a body (itself included), by the rig's hierarchy
export function bodiesBelow(name) {
  const b0 = rigNames.indexOf(name), under = (b) => { for (let p = b; p >= 0; p = rigParents[p]) if (p === b0) return true; return false; };
  return bodyNames.filter((n, i) => under(bodyBone[i]));
}
export const hasJoint = (name) => rigParents[rigNames.indexOf(name)] >= 0 && name !== 'pelvis';
// phys: data/physics.json (bodies[].bone = rig index); stored: the saved { on, always, hit, misc } or null
export function initProfile(phys, rig, stored) {
  rigNames = rig.names; rigParents = rig.parents;
  bodyBone = phys.bodies.map((b) => b.bone); bodyNames = bodyBone.map((b) => rigNames[b]);
  rigBody = rigNames.map((n, b) => { for (let p = b; p >= 0; p = rigParents[p]) { const i = bodyBone.indexOf(p); if (i >= 0) return i; } return -1; });
  const R = REACTION_DEFAULTS, damped = JOINT_DAMPING.map(([b]) => b), motors = [...(R.armLeft ? ARM_BONES.left : []), ...(R.armRight ? ARM_BONES.right : [])];
  unreal = {};
  for (const n of bodyNames) unreal[n] = { lin: 1, ang: 1, tolL: 10000, tolA: 360, damp: damped.includes(n) ? R.damping : 0, mode: 1, limits: R.neckLimits && AUTHORED_LIMIT_BONES.includes(n), motor: motors.includes(n) };
  for (const [b, l, a] of R.tolerances) for (const n of bodiesBelow(b)) { unreal[n].tolL = l; unreal[n].tolA = a; }
  setProfile(stored);
}
// stored values over the defaults (Always: the Unreal setup; Hit: Always's; Misc: Misc's)
export function setProfile(s) {
  profile.on = s && s.on !== undefined ? !!s.on : true;
  const merge = (base, over) => Object.fromEntries(bodyNames.map((n) => [n, { ...base[n], ...((over && over[n]) || {}) }]));
  profile.always = merge(unreal, s && s.always);
  profile.hit = merge(profile.always, s && s.hit);
  profile.misc = { ...clone(MISC_DEFAULTS), ...clone((s && s.misc) || {}) };
}
export const profileState = () => clone({ on: profile.on, always: profile.always, hit: profile.hit, misc: profile.misc });
// the active Misc / Reaction settings: the Profile's Misc when on, else Options > Reaction
export const rx = () => (profile.on ? { ...reaction, ...profile.misc } : reaction);
// per body index (the physics asset's order): { lin, ang, mode, damp, limits, motor }
export function profileArrays(tab) {
  const P = profile[tab], out = { lin: [], ang: [], mode: [], damp: [], limits: [], motor: [] };
  bodyNames.forEach((n, i) => { for (const k of Object.keys(out)) out[k][i] = P[n][k]; });
  return out;
}
// the feedback tolerances per rig bone (cm, deg): each bone takes its own body's, else its nearest body ancestor's
export function profileTolerances(tab) {
  const P = profile[tab], lin = new Float64Array(rigNames.length).fill(10000), ang = new Float64Array(rigNames.length).fill(360);
  rigBody.forEach((i, b) => { if (i >= 0) { lin[b] = P[bodyNames[i]].tolL; ang[b] = P[bodyNames[i]].tolA; } });
  return { lin, ang };
}
