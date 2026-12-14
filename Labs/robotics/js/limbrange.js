// lab/robotics: the game's physical wrist / ankle length leeway (the joints: js/sim.js setLimbRange, RANGE_BONES) and the
// attack forearm stretch return. Lengths in metres, times in seconds (the game's ticks are 60 Hz).
// - ForearmStretch (ProphecyForearmStretch.cpp, Begin / End from ProphecyNNSlashRuntime; the Blueprint's tick debugging
//   Set Attack Forearm Stretch Return: enabled, 0.3 s; its 0.7 s call runs earlier in the same Sequence, so 0.3 s wins):
//   from an attack's start the wrists slide +-5 cm along the forearm (the attack decoder's trained stretch, js/slash.js);
//   at its end the authored stretch (Delta: the published hand's distance to the elbow minus the rest length) and the
//   physical one (PD: the simulated wrist's) are captured and return over the return time, w = 1 - ticks / total:
//   the published hand at Rest + Delta * w on its elbow -> hand line (rotation kept; the accepted pose is the NN's next
//   upper input), the physical wrist locked at PD * w and the hand's drive target at Rest + PD * w (PhysicalTarget).
// - AnkleLeeway (ProphecyPhysicalFootTargetLibrary CalfLeeway, ProphecyClampEase, ProphecyKickFootLeeway): the ankle
//   slides +-the calf clamp leeway of the legs' owner (Set Locomotion Calf Clamp, tick debugging: 2 cm, also half
//   attacks; full attacks Set Attack Calf Clamp: disabled, 0; parry / dodge 0). Opening is immediate, tightening a 0.25 s
//   smoothstep. A kick extends it to 7 cm (Set Kick Foot Joint Leeway 7, return 1 s smoothstep after the kick).
//   Not here: the kick's calf presentation length return, the foot drive target's calf-end rule (a no-op while the
//   calf clamp holds the presented foot within the leeway).
import * as M from './math.js';
import { registerClasses } from './capture.js';  // (in medias res: its classes rebuilt after a reload)

export const FOREARM = { leeway: 0.05, returnTime: 0.3 };
export const ANKLE = { loco: 0.02, attack: 0, kick: 0.07, kickReturn: 1, ease: 0.25 };
const ticks = (s) => Math.max(0, Math.ceil(s * 60 - 1e-5));
const smooth = (x) => x * x * (3 - 2 * x);

export class ForearmStretch {
  constructor(rig) {
    this.arms = rig.arms.map((a) => ({ mid: a.mid, end: a.end, rest: a.lengths[1] }));  // the forearm rest length
    this.names = rig.arms.map((a) => rig.names[a.end]);
    this.s = null;
  }
  cancel() { this.s = null; }
  begin() { this.s = { attack: true }; }
  // pose: the last published pose; physical: [left, right] simulated stretch (m) or null (no simulation: 0, as native)
  end(pose, physical, returnTime = FOREARM.returnTime) {
    if (!this.s || !this.s.attack) return;
    const delta = this.arms.map((a) => M.len(M.sub(pose.P[a.end], pose.P[a.mid])) - a.rest);
    this.s = { attack: false, delta, pd: physical ? [...physical] : [0, 0], t: 0, total: ticks(returnTime) / 60 };
  }
  get returning() { return !!(this.s && !this.s.attack); }
  weight() { const s = this.s; return !s || s.attack || !s.total ? 0 : 1 - Math.min(s.t / s.total, 1); }
  advance(dt) { if (this.returning) this.s.t += dt; }
  // the hands at Rest + len[side] * w along their elbow -> hand lines (a new pose; rotations untouched)
  place(pose, lens) {
    const w = this.weight(), P = pose.P.slice();
    this.arms.forEach((a, i) => {
      const d = M.sub(pose.P[a.end], pose.P[a.mid]), n = M.len(d); if (n < 1e-9) return;
      P[a.end] = M.add(pose.P[a.mid], M.scale(d, (a.rest + lens[i] * w) / n));
    });
    return { ...pose, P };
  }
  present(pose) { return this.returning ? this.place(pose, this.s.delta) : pose; }  // Apply (presentation)
  physicalTarget(pose) { return this.returning ? this.place(pose, this.s.pd) : pose; }  // PhysicalTarget
  range(side) {  // the wrist's [min, max] (m)
    const s = this.s; if (!s) return [0, 0];
    if (s.attack) return [-FOREARM.leeway, FOREARM.leeway];
    const v = s.pd[side] * this.weight(); return [v, v];
  }
}

export class AnkleLeeway {
  constructor() { this.reset(); }
  reset() { this.target = -1; this.value = -1; this.start = 0; this.el = 0; this.active = false; this.kick = null; }
  request(next) {  // ProphecyClampEase FReduction::Request (no observation)
    if (next === this.target) return;
    const from = this.value < 0 ? next : this.value;
    this.target = next;
    if (next >= from) { this.value = next; this.active = false; return; }
    if (this.active) { const T = this.el / ANKLE.ease, S = smooth(T); this.start = (this.value - next * S) / (1 - S); return; }
    this.start = this.value = from; this.el = 0; this.active = from > next;
  }
  advance(dt) {
    if (this.active) {
      this.el += dt;
      if (this.el + 1e-8 >= ANKLE.ease) { this.value = this.target; this.active = false; } else this.value = this.start + (this.target - this.start) * smooth(this.el / ANKLE.ease);
    }
    if (this.kick && this.kick.ret) { this.kick.t += dt; if (this.kick.t >= ANKLE.kickReturn) this.kick = null; }
  }
  kickBegin() { this.kick = { ret: false, t: 0 }; }
  kickEnd() { if (this.kick) this.kick = { ret: true, t: 0 }; }
  kickValue() { const k = this.kick; return !k ? 0 : !k.ret ? ANKLE.kick : ANKLE.kick * (1 - smooth(Math.min(k.t / ANKLE.kickReturn, 1))); }
  range() { const c = Math.max(0, this.value); return [-c, Math.max(this.kickValue(), c)]; }
}
registerClasses(AnkleLeeway, ForearmStretch);
