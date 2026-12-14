// lab/robotics Attack tab: the PoseAgent Blueprint's Event Hit as wired again in Unreal on Nov 11 (the graph dump of that
// day, Saved/Diagnostics/SwordThigh/BlueprintGraph.txt: Event Hit -> not possessed / not dead / Other not static, not
// self, not its own sword -> MyComp is not the magic cube (that branch, the root pushed by its magic cube's contacts, is
// not ported) -> the hit chain), on the lab's sim mode. Event Hit fires for every contact of the victim's bodies with
// the attacker's, every physics tick (60 Hz) while they touch (contact(), called per frame per touching pair). A
// contact counts when the attacking body is in GetAttackBones(its attack) and the attack is Armed (the lab: the strikes
// after Armed; the Blueprint's other case, the previous attack's bones for 3 ticks after it ends, has no lab strikes).
//   - once per attack (Attack Counter changed): Set Root Magic Velocity 3, add to current: -RelativeVelocity (Get Hit
//     Impact Speed: receiving body - other body, cm/s), flattened, clamped to 400 cm/s, after .03 s, spread over 6
//     ticks, braking 1800 cm/s^2; SuspendRootSelfBalancing 1 s (balanceSuspended); StartStunned .5 s (the lab: the
//     player's locomotion input held at zero); Disable Arms Anti Jiggle 1 s (js/sim.js disableArmMotors);
//   - every contact on a `trunk` body: magnetization mode below spine_01 = debug float 1, magnetization below spine_01
//     = debug float 2 (tolerance 0), upper arms .2, arm modes .5 (upperarm_r set twice, upperarm_l never: as the
//     graph), pelvis .2 linear / 1 angular, thigh chains mode .5, spine_01..03 .5; then the mode blends back to
//     snapshot 1 over debug float 3 after a debug float 3 hold, magnetization (and tolerance) over debug float 4 after
//     the same hold (each contact restarts them); clavicles 1;
//   - and, a lateral attack touching the head: the head's angular velocity about up += min(|attack diff velocity|
//     (cm/s, attacking body - victim body, set at the attack's first contact) x 5.5, 1500) deg/s, signed by the
//     attack's side (R) and inverted for slashes, at every such contact (a few ticks of contact add up).
// The feedback tolerances (feedback into the NN): spine_01 and below 0 / 0, pelvis 0 / 0, blended back to the setup's
// profile (snapshot 1) with the magnetization (js/sim.js setTolerance, js/runtime.js physicalFeedback).
import * as M from './math.js';
import { profile, rx } from './profile.js';  // Options > Reaction: every value below (defaults: the Blueprint's, as listed above);
import { registerClasses } from './capture.js';  // (in medias res: its classes rebuilt after a reload)
// the Profile (top bar) on: its Misc values, and its Hit tab instead of the trunk chain (no arm anti-jiggle off)

// the Blueprint's set debug float once (tick 5, Nov 5 dump): debug floats 1-4
export const HIT_DEBUG_FLOATS = [0.19, 0.12, 0.08, 2.97];
// the Blueprint's `trunk` and `lateral attack list` variable defaults, read in the editor on Nov 11 (BP_ProphecyManualPoseAgent
// CDO; the three testNN instances keep them); until then the lab guessed them (HIT_*_GUESS: stored options still equal
// to a guess are upgraded at load, js/app.js)
export const HIT_TRUNK = ['spine_01', 'spine_02', 'spine_03', 'spine_04', 'spine_05', 'clavicle_r', 'clavicle_l', 'neck_01', 'neck_02', 'head', 'pelvis'];
export const HIT_LATERAL = ['hookR', 'hookL', 'overR', 'overL', 'slashL', 'slashR'];
export const HIT_TRUNK_GUESS = ['pelvis', 'spine_01', 'spine_02', 'spine_03', 'spine_04', 'spine_05', 'neck_01', 'neck_02', 'head'];
export const HIT_LATERAL_GUESS = ['hookL', 'hookR', 'slashL', 'slashR'];
const D2R = Math.PI / 180;
export class HitEvent {
  constructor(sim) { this.sim = sim; this.reset(); }
  reset() { this.last = null; this.cur = null; this.diff = [0, 0, 0]; this.stun = 0; this.magic = null; this.balanceHold = 0; this.events = []; if (this.sim) this.sim.magReset(); }
  get stunned() { return this.stun > 1e-9; }
  get balanceSuspended() { return this.balanceHold > 0; }  // SuspendRootSelfBalancing: 60 world ticks after each attack's first contact
  // one contact this tick. h: { attack (the attack object), grace (the 3 ticks after it ended), rel (the contact's
  // relative point velocity, player body - attacker body, before the solve; else attackerVel - victimVel), family, attackerBone, victimBone, attackerVel, victimVel (m/s) }
  // cfg: overrides of the Reaction settings (tests); the old { df, trunk, lateral } form maps onto them
  contact(h, cfg = {}) {
    const r = { ...rx(), ...cfg }, S = this.sim, P = profile.on;
    if (cfg.df) Object.assign(r, { looseMode: cfg.df[0], looseStrength: cfg.df[1], hold: cfg.df[2], modeBlend: cfg.df[2], strengthBlend: cfg.df[3] });
    const trunk = r.trunk, lateral = r.lateral;
    const first = this.last !== h.attack;
    let ev = this.cur;
    if (first) {  // Attack Counter changed: the root push, the stun
      this.last = h.attack;
      const diff = M.sub(h.attackerVel, h.victimVel), rel = h.rel ? M.scale(h.rel, -1) : diff;  // -RelativeVelocity (Get Hit Impact Speed) when the contact gives it
      let push = [rel[0], 0, rel[2]]; const n = M.len(push); if (n > r.pushMax) push = M.scale(push, r.pushMax / n);
      this.magic = { add: push, t: 0, added: 0, v: this.magic ? this.magic.v : [0, 0, 0], delay: r.pushDelay, spread: Math.max(1, Math.round(r.pushSpread * 60)), braking: r.pushBraking };
      this.stun = r.stun; this.diff = diff;
      this.balanceHold = Math.round(r.balanceOff * 60);  // SuspendRootSelfBalancing 1 s (before the push, as the graph)
      if (!P && S && S.disableArmMotors && r.armOff > 0) S.disableArmMotors(S, r.armOff);  // Disable Arms Anti Jiggle For Duration 1 s (the victim)
      ev = this.cur = { victim: h.victimBone, attacker: h.attackerBone, family: h.family, push: M.len(push), speed: M.len(diff), contacts: 0, after: 0, trunk: 0, twist: 0, twists: 0 };
      this.events.push(ev);
    }
    ev.contacts++; if (h.grace) ev.after++;
    const twist = () => {
      if (lateral.includes(h.family) && h.victimBone === 'head') {
        const sign = (h.family.includes('R') !== /slash/i.test(h.family)) ? 1 : -1;
        const deg = Math.min(M.len(this.diff) * 100 * r.twistGain, r.twistMax) * sign, i = S.bodyOf('head');
        // Unreal +Z (up) in the lab's mirrored frame: about -Y
        if (i >= 0) { S.addAngularVelocity(i, [0, -deg * D2R, 0]); ev.twist = deg; ev.twists++; }
      }
    };
    if (P) { S.profileHit(r); twist(); return first ? ev : null; }  // the Profile: every contact, any body
    if (trunk.includes(h.victimBone)) {
      ev.trunk++;
      const below = (b) => S.bodiesBelow(b), one = (b) => { const i = S.bodyOf(b); return i >= 0 ? [i] : []; };
      S.setBodyMode(below('spine_01'), r.looseMode);
      S.setMagnetization(below('spine_01'), r.looseStrength, r.looseStrength);
      S.setTolerance(S.bonesBelow('spine_01'), r.hitTol[0][1], r.hitTol[0][2]);  // Set Physical Feedback Tolerance Below spine_01: 0 cm / 0 deg
      S.setMagnetization(below('upperarm_r'), r.armStrength, r.armStrength); S.setMagnetization(below('upperarm_l'), r.armStrength, r.armStrength);
      S.setBodyMode(one('upperarm_r'), r.armMode); S.setBodyMode(one('lowerarm_r'), r.armMode); S.setBodyMode(one('lowerarm_l'), r.armMode);
      S.setMagnetization(one('pelvis'), r.pelvisLin, r.pelvisAng);
      S.setTolerance([S.rig.names.indexOf('pelvis')], r.hitTol[1][1], r.hitTol[1][2]);  // Set Physical Feedback Tolerance pelvis 0 / 0
      S.setBodyMode(below('thigh_r'), r.thighMode); S.setBodyMode(below('thigh_l'), r.thighMode);
      for (const k of [1, 2, 3]) S.setMagnetization(one('spine_0' + k), r.spineStrength, r.spineStrength);
      S.blendModeToSnapshot(r.modeBlend, r.hold);
      S.blendTolerancesToSnapshot(r.strengthBlend, r.hold);  // BlendAllPhysicalFeedbackTolerancesToSnapshot (debug float 4, hold debug float 3)
      S.blendMagnetizationToSnapshot(r.strengthBlend, r.hold);
      S.setMagnetization(one('clavicle_r'), r.clavicleStrength, r.clavicleStrength); S.setMagnetization(one('clavicle_l'), r.clavicleStrength, r.clavicleStrength);
      twist();
    }
    return first ? ev : null;
  }
  // the old single-call form (tests): one contact
  hit(h, cfg = {}) { return this.contact(h, cfg); }
  // one 30 Hz step after the victim's locomotion step: the stun clock, and Root Magic Velocity 3's schedule over the
  // step's 60 Hz ticks (installments, braking). The velocity is handed to the agent for its next step (agent.magic),
  // where it goes the game's way (ProphecyNNLocomotionManager): into every future root of the NN's input window
  // (velocity x horizon, after the mover's prediction), so the lower NN sees the push coming and steps with it, into the
  // root the next state is rebased by, and onto the mover's position (not its momentum). It never moved the root
  // behind the NN's back (that slid the feet).
  step(agent, dt = 1 / 30) {
    this.stun = Math.max(0, this.stun - dt);
    this.balanceHold = Math.max(0, this.balanceHold - Math.round(dt * 60));
    const m = this.magic;
    if (m) {
      const ticks = Math.round(dt * 60);
      for (let k = 0; k < ticks; k++) {
        const h = 1 / 60; m.t += h;
        if (m.t >= m.delay && m.added < m.spread) { m.v = M.add(m.v, M.scale(m.add, 1 / m.spread)); m.added++; }
        const sp = M.len(m.v); if (sp > 0) m.v = M.scale(m.v, Math.max(0, sp - m.braking * h) / sp);
      }
      if (m.added >= m.spread && M.len(m.v) < 1e-6) this.magic = null;
    }
    if (agent) agent.magic = this.magic && M.len(this.magic.v) > 0 ? { v: [...this.magic.v], yaw: 0 } : null;
  }
}
registerClasses(HitEvent);
