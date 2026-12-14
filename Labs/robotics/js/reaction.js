// lab/robotics: everything that shapes the victim's reaction to a hit, in one place (Options > Reaction). Defaults = the
// game's testNN setup as ported (the PoseAgent Blueprint's Event Hit chain and tick debugging, the native C++): see
// journal/robotics.md. `reaction` is the live settings object every module reads at use time (js/hitevent.js,
// js/sim.js, js/app.js); the tab edits it in place. Units are the tab's: s, m/s, cm, deg, kg-free factors 0..1.
export const REACTION_DEFAULTS = {
  // 1 . on contact (once per attack: the Blueprint's Attack Counter changed)
  pushMax: 4, pushDelay: 0.03, pushSpread: 0.1, pushBraking: 18,  // Set Root Magic Velocity 3: m/s cap, s, s, m/s^2
  stun: 0.5,  // StartStunned (s): no locomotion input
  balanceOff: 1,  // SuspendRootSelfBalancing (s)
  armOff: 1,  // Disable Arms Anti Jiggle For Duration (s)
  grace: 3,  // the Event Hit gate's GetTicksSinceLastAttack < 3: an attack's strikes still count this many ticks after it ends
  // 2 . a trunk body is touched (every contact): the body goes loose
  trunk: ['spine_01', 'spine_02', 'spine_03', 'spine_04', 'spine_05', 'clavicle_r', 'clavicle_l', 'neck_01', 'neck_02', 'head', 'pelvis'],
  looseMode: 0.19, looseStrength: 0.12,  // below spine_01: magnetization mode (debug float 1), strength (debug float 2)
  pelvisLin: 0.2, pelvisAng: 1, spineStrength: 0.5,  // pelvis linear / angular; spine_01..03
  armStrength: 0.2, armMode: 0.5,  // upper arms and below; elbows' mode
  thighMode: 0.5, clavicleStrength: 1,  // the legs' mode; clavicles back to 1
  hitTol: [['spine_01', 0, 0], ['pelvis', 0, 0]],  // Set Physical Feedback Tolerance (Below) spine_01, pelvis alone: cm, deg
  // 3 . recovery (restarted by each contact)
  hold: 0.08, modeBlend: 0.08, strengthBlend: 2.97,  // debug float 3 (hold, mode blend), debug float 4 (strength + tolerances)
  // 4 . head twist: a lateral attack touching the head (every contact)
  lateral: ['hookR', 'hookL', 'overR', 'overL', 'slashL', 'slashR'],
  twistGain: 5.5, twistMax: 1500,  // deg/s per cm/s of the attack's speed, cap deg/s
  // 5 . the body, always
  damping: 100,  // Set Jolt Joint Locomotion Damping, spine_01..head (the attacker: 0 during its attacks)
  feedback: true,  // physical feedback into the NN (the tolerances below act only with it)
  armRight: true, armLeft: false, armForce: 3000, armTorque: 500,  // Set Arms Anti Jiggle (N, N m)
  neckLimits: true,  // the asset's angular limits on neck_01, neck_02, head (all other joints free): applies at reset
  tolerances: [['pelvis', 20, 30], ['thigh_l', 7, 20], ['thigh_r', 7, 20], ['spine_01', 10, 30], ['upperarm_l', 5, 35], ['upperarm_r', 5, 35]],
  // 6 . the root, always
  balance: true, balanceHz: 2, balanceDamping: 1, balanceMaxSpeed: 0.3, balanceTolerance: 1, balanceSpeedGate: 0.6, balanceInputGate: 0.05,
  bounds: true, boundsCm: 20,  // Set Root Pelvis Bounds
  limits: true, limitSpeed: 9, limitTurn: 800,  // Set Root Velocity Limits (m/s, deg/s)
};
const clone = (o) => JSON.parse(JSON.stringify(o));
export const reaction = clone(REACTION_DEFAULTS);
export function setReaction(values) { for (const k of Object.keys(REACTION_DEFAULTS)) reaction[k] = values && values[k] !== undefined ? clone(values[k]) : clone(REACTION_DEFAULTS[k]); }
// the root self balancing spring (js/mover.js) and the velocity limits (js/runtime.js) from the settings
export const balanceConfig = (r = reaction) => (r.balance ? { speedThreshold: r.balanceSpeedGate, inputThreshold: r.balanceInputGate, frequencyHz: r.balanceHz, dampingRatio: r.balanceDamping, maximumSpeed: r.balanceMaxSpeed, tolerance: r.balanceTolerance / 100 } : null);
export const limitsConfig = (r = reaction) => (r.limits ? { lin: r.limitSpeed, ang: r.limitTurn * Math.PI / 180 } : null);
export const boundsRadius = (r = reaction) => (r.bounds ? r.boundsCm / 100 : null);

// the tab: sections in the order things happen; f: [key, label, unit, step, tip]; 'list' / 'bool' / 'tol' kinds
export const REACTION_UI = [
  { title: '1 · On contact', note: 'once per attack, at its first contact with you (the Blueprint\'s Event Hit)', f: [
    ['pushMax', 'Push speed cap', 'm/s', 0.1, 'Set Root Magic Velocity 3: your root is pushed along the attacking body\'s speed relative to you (flat), at most this'],
    ['pushDelay', 'Push delay', 's', 0.01, 'the push starts this long after the contact'],
    ['pushSpread', 'Push ramp', 's', 0.0167, 'the push is added over this time (6 ticks)'],
    ['pushBraking', 'Push braking', 'm/s²', 1, 'the pushed root slows down at this rate'],
    ['stun', 'Stun', 's', 0.05, 'StartStunned: your locomotion input is held at zero'],
    ['balanceOff', 'Root balancing off', 's', 0.05, 'SuspendRootSelfBalancing: the root stops being pulled under the feet (section 6)'],
    ['armOff', 'Arm anti-jiggle off', 's', 0.05, 'Disable Arms Anti Jiggle For Duration: the arm motors (section 5) let go'],
    ['grace', 'Strikes count after the attack', 'ticks', 1, 'the Event Hit gate (GetTicksSinceLastAttack < 3): its strikes still make contacts this many 60 Hz ticks after it ends, as that attack (sections 2 and 4 again; no second push or stun)'] ] },
  { title: '2 · Trunk hit: the body goes loose', note: 'every contact on a trunk body; strength 1 = follows the pose rigidly, 0 = free; mode 1 = world targets, 0 = relative to its parent', f: [
    ['trunk', 'Trunk bodies', 'list', 0, 'the bodies that count as trunk (bone names)'],
    ['looseMode', 'Mode below spine_01', '', 0.01, 'debug float 1: the magnetization mode of spine_01 and everything below it'],
    ['looseStrength', 'Strength below spine_01', '', 0.01, 'debug float 2: the magnetization strength of spine_01 and everything below it (feedback tolerance 0 there)'],
    ['spineStrength', 'Strength spine_01..03', '', 0.01, 'then spine_01, 02, 03 set to this'],
    ['pelvisLin', 'Pelvis strength, linear', '', 0.01, 'the pelvis: position'],
    ['pelvisAng', 'Pelvis strength, angular', '', 0.01, 'the pelvis: rotation'],
    ['armStrength', 'Arms strength', '', 0.01, 'both upper arms and everything below'],
    ['armMode', 'Elbows mode', '', 0.01, 'upperarm_r, lowerarm_r, lowerarm_l (as the graph has it)'],
    ['thighMode', 'Legs mode', '', 0.01, 'both thighs and everything below'],
    ['clavicleStrength', 'Clavicles strength', '', 0.01, 'the clavicles, set last'],
    ['hitTol', 'Feedback tolerances on a hit', 'tol', 0, 'Set Physical Feedback Tolerance (Below): the trunk\'s tolerances while loose (cm, °). 0 = the NN reads every bit of the body\'s deviation, so it takes the hit into its pose; then they blend back to section 5\'s over the strength blend (section 3)'] ] },
  { title: '3 · Recovery', note: 'back to the setup (strength 1, Main › Magnetization mode); each contact restarts it', f: [
    ['hold', 'Hold', 's', 0.01, 'debug float 3: nothing blends back during this'],
    ['modeBlend', 'Mode back over', 's', 0.01, 'debug float 3: the magnetization modes return to the setup (smoothstep)'],
    ['strengthBlend', 'Strength back over', 's', 0.05, 'debug float 4: strengths and feedback tolerances return to the setup (smoothstep)'] ] },
  { title: '4 · Head twist', note: 'a lateral attack touching the head, every contact (a few contacts add up)', f: [
    ['lateral', 'Lateral attacks', 'list', 0, 'the attacks that twist the head'],
    ['twistGain', 'Twist °/s per cm/s', '×', 0.1, 'the head\'s spin about up = the attack\'s speed relative to you x this (signed by the attack\'s side)'],
    ['twistMax', 'Twist cap', '°/s', 50, 'per contact'] ] },
  { title: '5 · The body, always', note: 'how stiff and damped the simulated body is, hit or not', f: [
    ['damping', 'Spine & neck damping', '', 5, 'Set Jolt Joint Locomotion Damping on the joints of spine_01..05, neck_01, neck_02, head (the attacker: none during its attacks; the arm damping nodes are not connected in the game)'],
    ['armRight', 'Right arm anti-jiggle', 'bool', 0, 'Set Arms Anti Jiggle: velocity motors carry the right arm\'s servo (steadier arm)'],
    ['armLeft', 'Left arm anti-jiggle', 'bool', 0, 'the same for the left arm (off in the game)'],
    ['armForce', 'Anti-jiggle force', 'N', 100, 'the motors\' force limit'],
    ['armTorque', 'Anti-jiggle torque', 'N·m', 10, 'the motors\' torque limit'],
    ['neckLimits', 'Neck & head joint limits', 'bool', 0, 'the asset\'s angular limits on neck_01, neck_02, head; every other joint rotates freely (applies at reset: R)'],
    ['feedback', 'Physical feedback into the NN', 'bool', 0, 'before each NN step the simulated body deviation from its pose, less the tolerances, goes into the NN state, so it moves on from where the body really is. Off: the NN ignores the body (the tolerances do nothing)'],
    ['tolerances', 'Feedback tolerances', 'tol', 0, 'the setup\'s physical feedback: how far a body may be off its pose (cm, °) before the NN reads where it really is; beyond it, the excess is fed back into the NN\'s state. Each row covers the bone and everything below it, later rows override earlier ones (so: pelvis 20/30 is the default, legs 7/20, spine to head 10/30, arms 5/35). A hit sets the trunk\'s to section 2\'s values, then blends back'] ] },
  { title: '6 · The root, always', note: 'where the NN thinks you stand', f: [
    ['balance', 'Root self balancing', 'bool', 0, 'Set Root Self Balancing: standing still, the root is pulled under the simulated feet'],
    ['balanceHz', 'Balancing frequency', 'Hz', 0.1, 'the spring\'s frequency'],
    ['balanceDamping', 'Balancing damping', 'ratio', 0.05, '1 = critical'],
    ['balanceMaxSpeed', 'Balancing max speed', 'm/s', 0.05, ''],
    ['balanceTolerance', 'Balancing dead zone', 'cm', 0.5, 'closer than this: no pull'],
    ['balanceSpeedGate', 'Only below root speed', 'm/s', 0.05, 'faster: the ordinary locomotion'],
    ['balanceInputGate', 'Only below stick input', '', 0.01, ''],
    ['bounds', 'Pelvis bounds', 'bool', 0, 'Set Root Pelvis Bounds: the root stays within the radius of the simulated pelvis (moved without moving the pose)'],
    ['boundsCm', 'Pelvis bounds radius', 'cm', 1, ''],
    ['limits', 'Root velocity limits', 'bool', 0, 'Set Root Velocity Limits on the NN\'s root window'],
    ['limitSpeed', 'Max root speed', 'm/s', 0.5, ''],
    ['limitTurn', 'Max root turn', '°/s', 10, ''] ] },
];
