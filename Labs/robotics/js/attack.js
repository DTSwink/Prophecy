// lab/robotics Attack tab: the attacker. Its own NN locomotion (js/runtime.js Agent) and the game's attack model
// (js/slash.js), driven the way the PoseAgent Blueprint drives them (Saved/Diagnostics/SwordThigh/BlueprintGraph.txt):
//   - the attack loop ("tick debugging" -> go attack -> event start go attack -> NewFunction every tick): pick an
//     attack and a target bone, hunt until the attack is over, then (the lab's rule) wait, then the next one;
//   - NewFunction, the "distant attack": the target is the victim's bone; Compute Catch Up from the attacker's flat
//     pelvis at its root speed; while the catch-up time is >= 0.35 s and the target is not 40 cm inside the attack's
//     reach cylinder (Get Valid Attack Target: GT radius + extra reach, about the flat feet midpoint), run along the
//     optimal pursuit velocity; then Trigger NN Attack (half when the victim moves away faster than 70 cm/s along
//     the attack direction), and Set NN Attack Target every tick after that;
//   - the attack itself (ProphecyNNSlashRuntime.inl TriggerAgentNNAttack / AdvanceSlashAttacks / StepSimulation's end
//     check): seeded from the runtime contract, the two published poses encoded in the fixed start carrier, labels,
//     latched Armed / Hit, finished at Hit + post-hit tail steps minus the per-attack trim (ProphecyAttackTrim:
//     trim 60 Hz frames / 2 NN steps; an odd trim hands off a game tick early: here from the half-step pose);
//   - the return to locomotion (CatchUpFullAttackRoot + ReturnAttackLowerToLocomotion): the root on the flat feet
//     midpoint, facing the target, the NN restarted from the attack's last two poses.
// Not yet here (see journal/robotics.md): the half attack's ghost mount, the FK return / start inertias / armed
// pose / forearm stretch presentation layers, the Run / Walk recovery checkpoint blend (the lab has the run policy).
import * as M from './math.js';
import { Agent, STEP } from './runtime.js';
import { capsuleSegment, boxSegment } from './hits.js';
import { FKReturn } from './fkreturn.js';
import { ForearmStretch } from './limbrange.js';
import { PelvisEntry, CoreEntry, HandEntry } from './startinertia.js';
import { LowerTempering, temperingProfile } from './tempering.js';
import { registerClasses } from './capture.js';  // (in medias res: its classes rebuilt after a reload)

export const ATTACKS = ['slashL', 'slashR', 'slashLD', 'slashRD', 'slashLU', 'slashRU', 'pike', 'jabL', 'jabR', 'hookL', 'hookR', 'overL', 'overR', 'headbutt', 'kickL', 'kickR'];
export const SWORD_ATTACKS = new Set(['slashL', 'slashR', 'slashLD', 'slashRD', 'slashLU', 'slashRU', 'pike']);
// Blueprint tick 5 (tick debugging): Set Trim Attack and Set Attack Target Extra Reach, same order as ATTACKS
export const BP_TRIM = [0, 0, 0, 0, 1, 0, 0, 1, 1, 2, 2, 2, 2, 2, 2, 5];
export const KICK_BALANCE = { hold: 0.5, fade: 1 };  // tick debugging: Set Kick Self Balancing Exception Durations
export const BP_EXTRA_REACH_CM = [50, 50, 50, 50, 50, 50, 50, 45, 45, 45, 45, 45, 45, 45, 15, 15];
// Get NN Attack Colliders: the attacking bodies per family (slashes / pike: hand_r and the sword)
export function attackBones(a) {
  const n = a.toLowerCase();
  if (/^(jab|hook|over)l$/.test(n)) return ['hand_l', 'lowerarm_l'];
  if (/^(jab|hook|over)r$/.test(n)) return ['hand_r', 'lowerarm_r'];
  if (n === 'kickl') return ['calf_l', 'foot_l'];
  if (n === 'kickr') return ['calf_r', 'foot_r'];
  if (n === 'headbutt') return ['head'];
  return ['hand_r', 'sword'];
}
export const TARGET_BONES = ['head', 'neck_01', 'spine_05', 'spine_03', 'spine_01', 'pelvis', 'clavicle_l', 'clavicle_r', 'upperarm_l', 'upperarm_r', 'lowerarm_l', 'lowerarm_r', 'thigh_l', 'thigh_r'];

// Compute Catch Up (Prophecy | Physics | Trajectory): earliest t with |R + V t| = S t; velocity V + R / t
export function computeCatchUp(victim, victimVel, attacker, speed) {
  const R = M.sub(victim, attacker), V = victimVel, S = speed;
  if (![...R, ...V, S].every(Number.isFinite) || S < 0) return { ok: false, t: 10000, v: [0, 0, 0] };
  const rr = M.dot(R, R);
  if (rr === 0) return { ok: true, t: 0, v: [0, 0, 0] };
  const a = M.dot(V, V) - S * S, b = 2 * M.dot(R, V), c = rr;
  let t = Infinity;
  if (Math.abs(a) < 1e-12) { if (b < 0) t = -c / b; }
  else {
    const disc = b * b - 4 * a * c;
    if (disc >= 0) {
      const q = -0.5 * (b + Math.sign(b || 1) * Math.sqrt(disc)), r1 = q / a, r2 = q !== 0 ? c / q : Infinity;
      for (const r of [r1, r2]) if (r > 0 && r < t) t = r;
    }
  }
  if (!Number.isFinite(t)) {
    const n = Math.sqrt(rr);
    return { ok: false, t: 10000, v: M.scale(R, S / n) };
  }
  return { ok: true, t, v: M.add(V, M.scale(R, 1 / t)) };
}
// deterministic random stream (the Blueprint's Random Stream debug, reset at tick 1)
export function rng(seed) {
  let s = seed >>> 0;
  const f = () => { s = (s + 0x6D2B79F5) >>> 0; let t = s; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
  f.getState = () => s; f.setState = (v) => { s = v >>> 0; };  // in medias res (js/capture.js): the stream's position
  return f;
}

export class Attacker {
  // rig: the locomotion Rig; nets: { lower, upper } locomotion MLPs; model: SlashModel; c: data/attack/attack.json
  constructor(rig, nets, model, agentOpts) {
    this.rig = rig; this.nets = nets; this.model = model; this.c = model.c;
    this.agent = new Agent(rig, agentOpts);
    this.fk = new FKReturn(rig.names, rig.parents);
    this.stretch = new ForearmStretch(rig); this.agent.post = (p) => this.stretch.present(p);
    this.temper = new LowerTempering(rig);
    this.agent.lowerHook = this.temper;
    this.pelvisIn = new PelvisEntry(rig.names); this.coreIn = new CoreEntry(rig.names, rig.parents); this.handIn = new HandEntry(rig.names);
    this.seedT = M.transpose(rig.seedRot);
    this.radius = {};
    for (const f of (this.c.target_reach && this.c.target_reach.families) || []) this.radius[f.attack.toLowerCase()] = f.radius_cm / 100;
    this.reset([0, 0, 0], 0, {});
  }
  reset(root, yaw, opt) {
    this.stretch.cancel(); this.agent.reset(root, yaw); this.fk.cancel(); this.temper.cancel(); this.pelvisIn.cancel(); this.coreIn.cancel(); this.handIn.cancel();
    this.slash = null; this.phase = 'wait'; this.waitLeft = opt.firstWait ?? 0.5; this.count = 0; this.pick = null;  // waitLeft: Lab > First attack after
    this.rand = rng(opt.seed ?? 1); this.last = null; this.events = []; this.kickRet = null;
    this.pair = this.agent.published(); this.hunt = null;
  }
  // the Blueprint's Set Kick Self Balancing Exception Durations (hold .5 s, fade 1 s; Docs/RootSelfBalancing.md): after a
  // kick hands back to locomotion, root balancing aims at the live pelvis during the hold, then smoothstep back to the feet
  // midpoint over the fade. The weight of the feet (0 = the pelvis); the clock runs per step (stepKickBalance)
  kickBalance() {
    const k = this.kickRet; if (!k) return 1;
    if (k.t <= KICK_BALANCE.hold) return 0;
    const u = Math.min(1, (k.t - KICK_BALANCE.hold) / KICK_BALANCE.fade); return u * u * (3 - 2 * u);
  }
  stepKickBalance() { if (this.kickRet && (this.kickRet.t += STEP) >= KICK_BALANCE.hold + KICK_BALANCE.fade) this.kickRet = null; }
  // ---- frames: lab world <-> the start carrier's component frame <-> the attack model's native frame
  carrier(root, yaw) { return M.mul(this.rig.seedRot, M.transpose(M.yawMatrix(yaw))); }
  toNative(world, s) {
    const comp = M.tr(M.sub(world, s.root), M.transpose(this.carrier(s.root, s.yaw)));
    return M.add(M.tr(comp, this.model.rootR), this.model.rootP);
  }
  ghostWorld(out, s) {  // the 25 output bones (native) -> lab world
    const m = this.carrier(s.root, s.yaw), P = [], R = [];
    for (let b = 0; b < 25; b++) {
      const p = M.tr(M.sub([out[131 + 3 * b], out[132 + 3 * b], out[133 + 3 * b]], this.model.rootP), this.model.rootRT);
      const rr = M.mul([...out.slice(206 + 9 * b, 215 + 9 * b)], this.model.rootRT);
      P.push(M.add(s.root, M.tr(p, m))); R.push(M.mul(rr, m));
    }
    return { P, R };
  }
  encode(pose, s, lowerOut, lo, upperOut, uo) {  // EncodeSlashPose: the locomotion encoding with root-relative hands
    const e = this.rig.encode(pose, s.root, s.yaw);
    for (const o of [60, 75]) {
      M.writeV3(e.upper, o, M.tr(M.readV3(e.upper, o), this.seedT));
      M.writeRot6(M.mul(M.matrixFromRot6(e.upper, o + 3), this.seedT), e.upper, o + 3);
      M.writeRot6(M.mul(M.matrixFromRot6(e.upper, o + 9), this.seedT), e.upper, o + 9);
    }
    lowerOut.set(e.lower, lo); upperOut.set(e.upper, uo);
  }
  attacking() { return !!this.slash; }
  tailSteps(family, opt) {  // ProphecyAttackTrim::TailSteps
    const authored = this.model.tails[family.toLowerCase()] ?? 0, i = ATTACKS.indexOf(family);
    const trim = i >= 0 ? (opt.trim ? opt.trim[i] : BP_TRIM[i]) : 0;
    return { tail: authored - Math.min(Math.max(authored, 0), Math.floor(trim / 2)), odd: (trim & 1) === 1 && authored > 0 };
  }
  trigger(family, target, half, opt) {
    if (/^kick/i.test(family)) half = false;  // kicks need the legs (TriggerAgentNNAttack)
    const label = this.model.labels[family.toLowerCase()];
    if (!label) return false;
    this.kickRet = null;  // a new valid attack cancels a kick's balancing exception
    const [prev, cur] = this.agent.published();
    const s = { family, half, root: [...this.agent.pubRoot], yaw: this.agent.pubYaw, target: [...target], realTarget: [...target], frame: 0, hitFrame: -1, armedFrame: -1,
      state: Float64Array.from(this.c.seed_input), startPelvis: [...cur.P[0]] };
    if ((cur.P[0][0] - target[0]) ** 2 + (cur.P[0][2] - target[2]) ** 2 < 1e-8) return false;
    const st = s.state;
    for (let i = 0; i < 5; i++) st[265 + i] = label[i];
    st[270] = st[271] = 0;
    // the previous publication is encoded in the start carrier too (its own carrier moved it there: Previous *
    // PreviousCarrier, relative to the anchor)
    this.encode(prev, s, st, 0, st, 82); this.encode(cur, s, st, 41, st, 172);
    Object.assign(s, this.tailSteps(family, opt));
    s.ghostPrev = prev; s.ghostCur = cur; s.authPelvis = { p: cur.P[0], q: M.matrixToQuat(cur.R[0]) };
    this.fk.cancel();  // a new attack cancels a running return
    this.pelvisIn.cancel(); this.coreIn.cancel(); this.handIn.cancel(); this.temper.cancel();
    if (opt.startInertia !== false) {  // the Blueprint's tick-5 start inertias (pelvis: full attacks only)
      if (!half) this.pelvisIn.begin(prev, cur);
      this.coreIn.begin(prev, cur); this.handIn.begin(prev, cur);
    }
    this.slash = s; this.count++;
    this.stretch.begin();  // ProphecyForearmStretch::Begin (every attack)
    this.events.push({ t: 'start', family, half });
    return true;
  }
  // one attack step; false when the model rejects the geometry (the game stops the attack then)
  attackStep() {
    const s = this.slash, st = s.state;
    const tn = this.toNative(s.target, s);
    const pn = M.add(M.tr(M.readV3(st, 41), this.model.rootR), this.model.rootP);
    if ((tn[0] - pn[0]) ** 2 + (tn[2] - pn[2]) ** 2 < 1e-10) return false;
    M.writeV3(st, 262, tn);
    const out = this.model.run(st);
    if (!out || !out.every(Number.isFinite)) return false;
    s.ghostPrev = s.ghostCur; s.ghostCur = this.ghostWorld(out, s);
    if (!s.half) this.entryLayers(s);
    if (!globalThis.__noRollFix) this.rollFix(s.ghostCur, !s.half);
    st.copyWithin(0, 41, 82); for (let i = 0; i < 41; i++) st[41 + i] = out[i];
    st.copyWithin(82, 172, 262); for (let i = 0; i < 90; i++) st[172 + i] = out[41 + i];
    if (out[431] > 0.5 && st[270] <= 0.5 && s.armedFrame < 0) { s.armedFrame = s.frame + 1; this.events.push({ t: 'armed', family: s.family }); }
    st[270] = out[431]; st[271] = out[432];
    s.armedOut = out[433]; s.hitOut = out[434]; s.pins = [out[435], out[436]];
    s.frame++;
    if (s.hitFrame < 0 && out[432] > 0.5) { s.hitFrame = s.frame; this.events.push({ t: 'hit', family: s.family }); }
    return true;
  }
  // StopAgentNNAttack + ReturnAttackLowerToLocomotion: the NN restarts from the attack's last two poses, its root
  // on the flat feet midpoint (root balancing target), facing the target (CatchUpFullAttackRoot's yaw)
  endAttack(reason = 'end', opt = {}) {
    this.agent.physPrev = this.agent.uPhysPrev = null;  // lab/robotics: the physical feedback history restarts with locomotion
    const s = this.slash; if (!s) return;
    // ProphecyForearmStretch::End (StopAgentNNAttack, returning to locomotion): the authored and simulated stretches
    if (opt.stretch !== false) this.stretch.end(this.pair[1], this.env && this.env.wristStretch ? this.env.wristStretch() : null, opt.stretchReturn);
    else this.stretch.cancel();
    if (s.half) {  // the legs are the NN's already: only the upper body returns (Upper Special Ended)
      const [vp, vc] = this.pair;
      if (opt.fk !== false) this.fk.begin(s.family, vp, vc, opt.fkTiming ? opt.fkTiming[s.family.toLowerCase()] : null);
      this.last = { family: s.family, frames: s.frame, hitFrame: s.hitFrame, reason, half: true };
      this.events.push({ t: 'end', family: s.family, reason, half: true });
      this.slash = null; return;
    }
    let cur = s.ghostCur, prev = s.ghostPrev;
    if (reason === 'end' && s.odd) cur = blendPose(prev, cur, 0.5);  // the odd trim's game-tick-early hand-off
    const fl = cur.P[this.rig.limbs[0].end], fr = cur.P[this.rig.limbs[1].end], kick = /^kick/i.test(s.family);
    // the root: on the flat feet midpoint; a kick's (with the kick balancing exception) right under the pelvis, then the
    // exception starts (the lab: the attack pose's pelvis, not the simulated one)
    const root = kick ? [cur.P[0][0], s.root[1], cur.P[0][2]] : [(fl[0] + fr[0]) / 2, s.root[1], (fl[2] + fr[2]) / 2];
    this.kickRet = kick ? { t: 0 } : null;
    const d = [s.target[0] - cur.P[0][0], s.target[2] - cur.P[0][2]];
    const yaw = Math.hypot(d[0], d[1]) > 1e-6 ? Math.atan2(d[0], d[1]) : s.yaw;
    this.agent.resetToPose(cur, root, yaw, prev, root, yaw);
    // the legs and pelvis with the Blueprint's lower-body tempering (Event Lower Special Ended)
    if (opt.tempering !== false) {
      const moving = this.agent.intent.speed_amplitude > 0.001;
      this.temper.start(temperingProfile(s.family, moving));
    }
    // the upper body returns with the attack FK return (ProphecyFKReturn::Begin at StopAgentNNAttack)
    if (opt.fk !== false) this.fk.begin(s.family, prev, cur, opt.fkTiming ? opt.fkTiming[s.family.toLowerCase()] : null);
    this.last = { family: s.family, frames: s.frame, hitFrame: s.hitFrame, reason };
    this.events.push({ t: 'end', family: s.family, reason });
    this.slash = null;
  }
  // the UE boundary's roll conventions on an attack pose (ProphecyNNSlashRuntime: SetForearmRollFromUpperArm on full and
  // half attacks, SetCalfRollFromThigh on full ones; Set Special Forearm / Calf Roll Correction, on by default): the
  // forearm carries the idle local roll with its upper arm and swings to the wrist, the calf the locomotion knee hinge,
  // instead of the attack decoder's projected-pole rule. Shown pose, physics and strikes only: the decoder state / NN
  // history keep the trained rule. Positions and the hand / foot rotations are untouched.
  rollFix(pose, calves) {
    const r = this.rig;
    r.arms.forEach((a, side) => { pose.R[a.mid] = r.forearmRotation(r.upperOffsets[a.end], M.sub(pose.P[a.end], pose.P[a.mid]), pose.R[a.start], side); });
    if (calves) for (const l of r.limbs) pose.R[l.mid] = M.calfRotationFromHinge(r.offsets[l.mid], r.offsets[l.end], l.poles[0], l.poles[1], pose.R[l.start], M.sub(pose.P[l.end], pose.P[l.mid]));
  }
  // ---- the Blueprint's sequence, one 30 Hz step. env: { target: () => world point of the chosen victim bone,
  // victimVel: () => its velocity (m/s), opt }. Returns the published pair to draw.
  step(env) {
    const opt = env.opt, a = this.agent; this.env = env;
    this.events = []; this.stepKickBalance();
    // StepSimulation: a finished attack hands back BEFORE this step's inference
    if (this.slash && this.slash.hitFrame >= 0 && this.slash.frame >= this.slash.hitFrame + this.slash.tail) {
      this.endAttack('end', opt); this.phase = 'wait'; this.waitLeft = opt.wait ?? 0.75;
    }
    if (!this.slash && this.phase === 'wait') {
      this.waitLeft -= STEP;
      a.setInput(0, 0, false, null);
      if (this.waitLeft <= 1e-9) this.choose(opt);
    }
    if (this.phase === 'hunt' || this.phase === 'attack') this.newFunction(env);
    if (this.slash && this.slash.half) return this.halfStep(opt);
    if (this.slash) {
      if (!this.attackStep()) { this.endAttack('rejected', opt); this.phase = 'wait'; this.waitLeft = opt.wait ?? 0.75; }
      else this.pair = [this.slash.ghostPrev, this.slash.ghostCur];
    }
    if (!this.slash) {
      a.opts.sword = this.swordFor(opt);
      if (env.feedback) env.feedback(a);  // lab/robotics: sim mode, the physical feedback of the simulated attacker (js/runtime.js)
      a.step(this.nets.lower, this.nets.upper); this.separate(env);
      const pp = env.pelvis && env.pelvis(); if (pp) a.boundToPelvis(pp);  // Set Root Pelvis Bounds (simulated pelvis)
      if (this.fk.active) {  // the accepted FK / NN mixture is the published pose and the next upper NN input
        const pose = a.published()[1];
        if (this.fk.apply(pose)) { a.uPub = this.rig.encode(pose, a.pubRoot, a.pubYaw).upper; a.uCur = this.rig.encode(pose, a.curRoot, a.curYaw).upper; }
      }
      if (this.stretch.returning && this.stretch.weight() > 0) {  // the length-returned hands are the next upper input too (CommitFKReturnUpperPose)
        const pose = a.published()[1]; a.uPub = this.rig.encode(pose, a.pubRoot, a.pubYaw).upper; a.uCur = this.rig.encode(pose, a.curRoot, a.curYaw).upper;
      }
      this.pair = a.published();
    }
    return this.pair;
  }
  // the entry layers on a full attack's new pose (js/startinertia.js), in the game's order: pelvis (two 60 Hz ticks
  // per policy step), FK core, hands; the accepted core and arms are written back into the model's current upper
  // state (Set Attack NN Feedback: StartCoreInertia, StartHandInertia), as component-frame values
  entryLayers(s) {
    const g = s.ghostCur, st = s.state;
    if (this.pelvisIn.active) {
      const cur = { p: g.P[0], q: M.matrixToQuat(g.R[0]) }, a = s.authPelvis;
      const mid = { p: M.lerp3(a.p, cur.p, 0.5), q: M.quatNormalize(M.quatSlerp(a.q, cur.q, 0.5)) };
      this.pelvisIn.tick(mid); const out = this.pelvisIn.tick(cur);
      s.authPelvis = cur;
      if (out) this.pelvisIn.apply(g, cur, out);
    } else s.authPelvis = { p: g.P[0], q: M.matrixToQuat(g.R[0]) };
    const core = this.coreIn.apply(g), hands = this.handIn.apply(g);
    if (!core && !hands) return;
    const mT = M.transpose(this.carrier(s.root, s.yaw)), par = this.rig.parents;
    if (core) this.c.core_bones.forEach((n, c) => {
      const b = this.rig.names.indexOf(n);
      M.writeRot6(M.mul(g.R[b], M.transpose(g.R[par[b]])), st, 172 + 6 * c);
    });
    for (const A of this.model.arms) {
      M.writeV3(st, 172 + A.so, M.tr(M.sub(g.P[A.end], s.root), mT));
      M.writeRot6(M.mul(g.R[A.end], mT), st, 172 + A.so + 3);
      M.writeRot6(M.mul(g.R[A.start], mT), st, 172 + A.so + 9);
    }
  }
  // ---- half attack (ProphecyNNSlashRuntime ApplySlashPose + ProphecyHalfAttackMount, the Blueprint's tick-5 Enable
  // Spine01 Compensation Half Attack: distributed along spine_01..05, compensated position, 30 cm minimum reach): the
  // ghost attacks from its fixed start carrier; the legs and pelvis stay the running NN's; the spine_01 subtree is
  // mounted on the real pelvis, the pelvis difference spread over the five spines; the ghost aims at the target as
  // seen from the mounted spine_05 (ReachTarget), so the mounted hands reach it. The visible upper body is fed back
  // as the NN's upper history; at the end the FK return takes it back.
  halfStep(opt) {
    const s = this.slash, a = this.agent;
    const real = a.published()[1], ghost = s.ghostCur;
    s.target = this.reachTarget(s.realTarget || s.target, ghost, real);
    if (!this.attackStep()) { this.endAttack('rejected', opt); this.phase = 'wait'; this.waitLeft = opt.wait ?? 0.75; return this.step2(opt); }
    a.opts.sword = this.swordFor(opt);
    a.step(this.nets.lower, this.nets.upper); this.separate(this.env);
    { const pp = this.env.pelvis && this.env.pelvis(); if (pp) a.boundToPelvis(pp); }  // half attacks: locomotion's root, bounded too
    const vis = this.mount(s.ghostCur, a.published()[1]);
    this.coreIn.apply(vis); this.handIn.apply(vis);  // half: presentation only (the ghost keeps its own recurrence)
    if (!globalThis.__noRollFix) this.rollFix(vis, false);
    a.uPub = this.rig.encode(vis, a.pubRoot, a.pubYaw).upper; a.uCur = this.rig.encode(vis, a.curRoot, a.curYaw).upper;
    this.pair = [this.pair[1], vis];
    return this.pair;
  }
  step2(opt) {  // after a rejected half step: plain locomotion this step
    const a = this.agent; a.opts.sword = this.swordFor(opt); a.step(this.nets.lower, this.nets.upper); this.pair = a.published(); return this.pair;
  }
  static T(pose, b) { return { q: M.matrixToQuat(pose.R[b]), p: pose.P[b] }; }
  static rel(A, B) { const qi = [-B.q[0], -B.q[1], -B.q[2], B.q[3]]; return { q: M.quatNormalize(M.quatMul(qi, A.q)), p: M.quatRotate(qi, M.sub(A.p, B.p)) }; }
  static comp(L, P) { return { q: M.quatNormalize(M.quatMul(P.q, L.q)), p: M.add(P.p, M.quatRotate(P.q, L.p)) }; }
  spines() { if (!this.spineIdx) this.spineIdx = ['spine_01', 'spine_02', 'spine_03', 'spine_04', 'spine_05'].map((n) => this.rig.names.indexOf(n)); return this.spineIdx; }
  distributed(ghost, realPelvis) {  // BuildDistributedSpines, world frame
    const sp = this.spines(), G0 = Attacker.T(ghost, 0), counter = M.quatNormalize(M.quatMul(G0.q, [-realPelvis.q[0], -realPelvis.q[1], -realPelvis.q[2], realPelvis.q[3]]));
    const step = slerpQ([0, 0, 0, 1], counter, 0.2), out = [];
    for (let i = 0; i < 5; i++) {
      const gp = i === 0 ? G0 : Attacker.T(ghost, sp[i - 1]), rp = i === 0 ? realPelvis : out[i - 1];
      const c = Attacker.comp(Attacker.rel(Attacker.T(ghost, sp[i]), gp), rp);
      c.q = M.quatNormalize(M.quatMul(step, c.q)); out.push(c);
    }
    return out;
  }
  mount(ghost, real) {  // MountDistributed: the visible pose = real lower body + the ghost's spine subtree on its pelvis
    const sp = this.spines(), par = this.rig.parents, corr = this.distributed(ghost, Attacker.T(real, 0));
    const out = { P: real.P.map((p) => [...p]), R: real.R.map((r) => [...r]) };
    for (let b = 0; b < 25; b++) {
      let slot = -1;
      for (let x = b, n = 30; x >= 0 && n-- > 0; x = par[x]) { slot = sp.indexOf(x); if (slot >= 0) break; }
      if (slot < 0) continue;
      const t = b === sp[slot] ? corr[slot] : Attacker.comp(Attacker.rel(Attacker.T(ghost, b), Attacker.T(ghost, sp[slot])), corr[slot]);
      out.P[b] = t.p; out.R[b] = M.quatToMatrix(t.q);
    }
    return out;
  }
  // ClampHorizontalReach (30 cm about the real pelvis) + ReachTarget: the world point the ghost must aim at
  reachTarget(target, ghost, real, minReach = 0.3) {
    const rp = real.P[0], d = M.sub(target, rp), flat = [d[0], 0, d[2]], d2 = flat[0] * flat[0] + flat[2] * flat[2];
    let clamped = target;
    if (d2 < minReach * minReach) {
      const f = d2 > 1e-12 ? M.scale(flat, 1 / Math.sqrt(d2)) : (() => { const y = this.agent.pubYaw; return [Math.sin(y), 0, Math.cos(y)]; })();
      clamped = M.add(M.sub(target, flat), M.scale(f, minReach));
    }
    const corr = this.distributed(ghost, Attacker.T(real, 0)), g5 = Attacker.T(ghost, this.spines()[4]), c5 = corr[4];
    const local = M.quatRotate([-c5.q[0], -c5.q[1], -c5.q[2], c5.q[3]], M.sub(clamped, c5.p));
    return M.add(g5.p, M.quatRotate(g5.q, local));
  }
  // the two characters' capsules: the attacker's root stays at least opt.minGap from the player's (the lab has no
  // pawn collision; without it a half attack runs through the player)
  separate(env) {
    if (!env.victimRoot || env.opt.collide === false) return;
    const a = this.agent, v = env.victimRoot(), gap = env.opt.minGap ?? 0.6;
    const d = [a.curRoot[0] - v[0], a.curRoot[2] - v[2]], n = Math.hypot(d[0], d[1]);
    if (n >= gap) return;
    const u = n > 1e-6 ? [d[0] / n, d[1] / n] : [-Math.sin(a.curYaw), -Math.cos(a.curYaw)], k = gap - n;
    a.curRoot = [a.curRoot[0] + u[0] * k, a.curRoot[1], a.curRoot[2] + u[1] * k];
    a.mover.position.x = a.curRoot[0]; a.mover.position.z = a.curRoot[2];
    const vn = a.mover.velocity.x * -u[0] + a.mover.velocity.z * -u[1];  // no speed into the player
    if (vn > 0) { a.mover.velocity.x += u[0] * vn; a.mover.velocity.z += u[1] * vn; }
  }
  swordFor(opt) {
    if (opt.sword === 'always') return true;
    if (opt.sword === 'never') return false;
    const f = (this.slash && this.slash.family) || (this.pick && this.pick.family);
    return !!f && SWORD_ATTACKS.has(f);
  }
  choose(opt) {  // go attack: the attack and the bone (random from the stream when asked)
    const list = opt.attacks && opt.attacks.length ? opt.attacks : ATTACKS;
    const family = opt.attack === 'random' ? list[Math.floor(this.rand() * list.length) % list.length] : opt.attack;
    const bones = opt.bones && opt.bones.length ? opt.bones : TARGET_BONES;
    const bone = opt.bone === 'random' ? bones[Math.floor(this.rand() * bones.length) % bones.length] : opt.bone;
    this.pick = { family, bone }; this.phase = 'hunt'; this.halfStart = false;
    this.events.push({ t: 'pick', family, bone });
  }
  feetMid(pose) {
    const fl = pose.P[this.rig.limbs[0].end], fr = pose.P[this.rig.limbs[1].end];
    return [(fl[0] + fr[0]) / 2, 0, (fl[2] + fr[2]) / 2];
  }
  // Get Valid Attack Target's Distance To Limit (m): radius - planar distance from the flat feet midpoint
  distanceToLimit(family, target, opt) {
    const i = ATTACKS.indexOf(family), extra = (opt.reach ? opt.reach[i] : BP_EXTRA_REACH_CM[i]) / 100;
    const r = (this.radius[family.toLowerCase()] ?? 0) + extra, c = this.feetMid(this.pair[1]);
    return Math.max(0, r - Math.hypot(target[0] - c[0], target[2] - c[2]));
  }
  newFunction(env) {
    const opt = env.opt, a = this.agent, pick = this.pick, target = env.target(pick.bone), vel = env.victimVel(pick.bone);
    const pel = this.pair[1].P[0], my = [pel[0], 0, pel[2]], speed = Math.hypot(a.mover.velocity.x, a.mover.velocity.z);
    const d = M.sub(target, pel);
    const cu = computeCatchUp(target, vel, my, speed), dtl = this.distanceToLimit(pick.family, target, opt);
    this.hunt = { catchUp: cu.t, inside: dtl, speed };
    const attacking = !!this.slash;
    if (((cu.t < 0.35 || dtl > 0.4) && !attacking) || attacking) {
      if (!this.halfStart && !attacking) {
        const dir = M.safeNormal([d[0], d[1], d[2]], [0, 0, 1]);
        this.halfStart = opt.half === 'auto' ? M.dot(vel, dir) > 0.7 : opt.half === 'always';
      }
      if (this.halfStart) {  // half attack: the legs keep running at the target (mmmove debug)
        const f = M.safeNormal([d[0], 0, d[2]], [0, 0, 1]);
        a.setInput(f[0], f[2], M.len(vel) > 3 || Math.hypot(a.intent.speed_amplitude) > 0.5, Math.atan2(f[0], f[2]));
      }
      if (!attacking) { if (!this.trigger(pick.family, target, this.halfStart, opt)) { this.phase = 'wait'; this.waitLeft = opt.wait ?? 0.75; } }
      else if (this.slash.half) this.slash.realTarget = [...target]; else this.slash.target = [...target];  // Set NN Attack Target
    } else {
      const v = [cu.v[0], 0, cu.v[2]], n = Math.hypot(v[0], v[2]);
      const f = n > 1e-6 ? [v[0] / n, v[2] / n] : (() => { const m = Math.hypot(d[0], d[2]) || 1; return [d[0] / m, d[2] / m]; })();
      a.setInput(f[0], f[1], true, Math.atan2(f[0], f[1]));
    }
    if (this.slash) this.phase = 'attack';
  }
}
export function blendPose(a, b, t) {
  return { P: b.P.map((p, i) => M.lerp3(a.P[i], p, t)), R: b.R.map((r, i) => M.quatToMatrix(M.quatSlerp(M.matrixToQuat(a.R[i]), M.matrixToQuat(r), t))) };
}

// ---- strikes: the attacking bodies as capsules (lab world), from the attacker's colliders (limbShapes) and the
// sword's blade (hand_r local, from data/sword.json: hilt end to tip). Boxes (hands, feet) become the capsule along
// their longest axis that holds them.
export const BLADE = { a: [-0.09, -0.015, 0.12], b: [-0.25, 0.067, 0.96], r: 0.025 };
export function strikerSpecs(family, shapes, names) {
  const out = [];
  for (const n of attackBones(family)) {
    if (n === 'sword') { out.push({ bone: names.indexOf('hand_r'), blade: true, r: BLADE.r, half: M.len(M.sub(BLADE.b, BLADE.a)) / 2 }); continue; }
    for (const sh of shapes) if (sh.name === n) {
      if (sh.kind === 'box') {
        const k = sh.half.indexOf(Math.max(...sh.half)), rest = sh.half.filter((x, i) => i !== k);
        out.push({ bone: sh.bone, sh, axisRow: k, r: Math.max(...rest), half: Math.max(0, sh.half[k] - Math.max(...rest)) });
      } else out.push({ bone: sh.bone, sh, axisRow: 2, r: sh.r, half: sh.half });
    }
  }
  return out;
}
export function strikerWorld(spec, pose) {  // { c (centre), a (unit axis), half, r }
  const R = pose.R[spec.bone], P = pose.P[spec.bone];
  if (spec.blade) {
    const A = M.add(P, M.tr(BLADE.a, R)), B = M.add(P, M.tr(BLADE.b, R));
    return { c: M.lerp3(A, B, 0.5), a: M.safeNormal(M.sub(B, A)), half: spec.half, r: spec.r };
  }
  const Rs = M.mul(spec.sh.rs, R), C = M.add(P, M.tr(spec.sh.p, R));
  return { c: C, a: M.row(Rs, spec.axisRow), half: spec.half, r: spec.r };
}
// the deepest contact of the strikers (world capsules) with the victim's colliders (limbShapes, on its pose)
export function strikeHit(pose, shapes, strikers) {
  let best = null;
  for (const sh of shapes) {
    const R = M.mul(sh.rs, pose.R[sh.bone]), C = M.add(pose.P[sh.bone], M.tr(sh.p, pose.R[sh.bone]));
    const w = { sh, R, C }, ext = sh.kind === 'box' ? Math.hypot(...sh.half) : sh.half + sh.r;
    for (const k of strikers) {
      if (M.len(M.sub(C, k.c)) > ext + k.half + k.r + 0.05) continue;
      const d = sh.kind === 'box' ? boxSegment(w, k.c, k.a, k.half) : capsuleSegment(w, k.c, k.a, k.half);
      const depth = (sh.kind === 'box' ? 0 : sh.r) + k.r - d.dist;
      if (depth > 0 && (!best || depth > best.depth)) best = { bone: sh.bone, name: sh.name, depth, striker: k };
    }
  }
  return best;
}
// every touching pair (one per victim collider and striker, the deepest point): what Event Hit reports each tick
export function strikeContacts(pose, shapes, strikers) {
  const out = [];
  for (const sh of shapes) {
    const R = M.mul(sh.rs, pose.R[sh.bone]), C = M.add(pose.P[sh.bone], M.tr(sh.p, pose.R[sh.bone]));
    const w = { sh, R, C }, ext = sh.kind === 'box' ? Math.hypot(...sh.half) : sh.half + sh.r;
    for (const [i, k] of strikers.entries()) {
      if (M.len(M.sub(C, k.c)) > ext + k.half + k.r + 0.05) continue;
      const d = sh.kind === 'box' ? boxSegment(w, k.c, k.a, k.half) : capsuleSegment(w, k.c, k.a, k.half);
      const depth = (sh.kind === 'box' ? 0 : sh.r) + k.r - d.dist;
      if (depth > 0) out.push({ bone: sh.bone, name: sh.name, depth, striker: i });
    }
  }
  return out;
}
function slerpQ(a, b, t) {
  const raw = a[0] * b[0] + a[1] * b[1] + a[2] * b[2] + a[3] * b[3], c = Math.abs(raw);
  let s0, s1;
  if (c < 0.9999) { const o = Math.acos(c), inv = 1 / Math.sin(o); s0 = Math.sin((1 - t) * o) * inv; s1 = Math.sin(t * o) * inv; } else { s0 = 1 - t; s1 = t; }
  if (raw < 0) s1 = -s1;
  return M.quatNormalize([0, 1, 2, 3].map((i) => s0 * a[i] + s1 * b[i]));
}
registerClasses(Attacker);
