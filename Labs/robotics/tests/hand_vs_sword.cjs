// lab/robotics: the attacker's hand against the player's sword (the parry's blade). Over a seeded Attack-tab run (sim
// mode, parry), every frame where an attacker hand touches the player's blade: how far that hand is off its driven
// pose (cm), how fast it spins (deg/s), and how far the blade is off its own target (cm, deg). The hand "going crazy
// around the sword while the sword barely moves" shows as large hand numbers and near-zero blade ones.
//   node tests/hand_vs_sword.cjs <url> [frames] [variant]   variant: a JSON of globals set before the page loads
const { chromium } = require('playwright');
(async () => {
  const url = process.argv[2], NF = +(process.argv[3] || 900), variant = JSON.parse(process.argv[4] || '{}');
  const b = await chromium.launch({ executablePath: process.env.CHROME || undefined, args: ['--use-gl=swiftshader', '--enable-unsafe-swiftshader'] });
  const p = await b.newPage({ viewport: { width: 320, height: 240 } }), errs = [];
  p.on('pageerror', (e) => errs.push(e.message));
  await p.addInitScript(([v]) => {
    Object.assign(globalThis, v);
    localStorage.clear(); indexedDB.deleteDatabase('minilab');
    const S = (k, x) => localStorage.setItem('minilab.' + k, JSON.stringify(x));
    S('attackTab', true); S('simOnAttack', true); S('atk', { attack: 'random', defense: 'parry', sword: 'always' }); S('seed', +(v.__seed || 1));
  }, [variant]);
  await p.goto(url);
  await p.waitForFunction('window.minilab && window.minilab.sim && window.minilab.sim.foe && window.minilab.sim.blade', null, { timeout: 240000 });
  const r = await p.evaluate((NF) => new Promise((res) => {
    const m = window.minilab, s = m.sim, J = s.J, names = s.rig.names, nb = s.phys.bodies.length;
    const hands = ['hand_l', 'hand_r', 'lowerarm_l', 'lowerarm_r'].map((n) => s.bodyOf(n));
    const out = { frames: 0, touch: 0, hand: [], spin: [], blade: [], bladeDeg: [], events: [] };
    const pos = (b) => { const o = b.GetPosition(); return [o.GetX(), o.GetY(), o.GetZ()]; };
    window.__probe = (pose, simPose, atkShown, atkSim) => {
      out.frames++;
      // contacts foe hand -> player blade: the foe's bodies vs the player's blade index (nb)
      const touching = [];
      for (const [, c] of s.foeContacts || []) if (c.p === nb && hands.includes(c.f)) touching.push(c.f);
      if (touching.length && atkShown && atkSim) {
        out.touch++;
        for (const i of touching) {
          const bone = s.phys.bodies[i].bone, d = Math.hypot(...[0, 1, 2].map((k) => atkSim.P[bone][k] - atkShown.P[bone][k])) * 100;
          const w = s.foe.bodies[i].GetAngularVelocity(), spin = Math.hypot(w.GetX(), w.GetY(), w.GetZ()) * 180 / Math.PI;
          out.hand.push(d); out.spin.push(spin);
          if (out.events.length < 12) out.events.push(`f${m.liveFrame} ${names[bone]} off ${d.toFixed(1)} cm spin ${spin.toFixed(0)}°/s`);
        }
        // the blade vs where the hand's target puts it
        const T = s.end && s.end[s.bodyOf('hand_r')];
        const bp = pos(s.blade), hp = simPose.P[names.indexOf('hand_r')], tp = pose.P[names.indexOf('hand_r')];
        out.blade.push(Math.hypot(...[0, 1, 2].map((k) => (bp[k] - hp[k]) - 0)) * 0);  // (placeholder)
        out.bladeDeg.push(Math.hypot(...[0, 1, 2].map((k) => hp[k] - tp[k])) * 100);  // the player's hand off its pose (cm)
      }
      if (out.frames >= NF) { window.__probe = null; res(out); }
    };
  }), NF);
  const st = (a) => { if (!a.length) return '-'; const s = [...a].sort((x, y) => x - y); return `median ${s[s.length >> 1].toFixed(1)} p90 ${s[Math.floor(s.length * 0.9)].toFixed(1)} max ${s[s.length - 1].toFixed(1)}`; };
  console.log(JSON.stringify(variant), `frames ${r.frames}, hand-blade contact frames ${r.touch}`);
  console.log(`  attacker hand off its pose (cm): ${st(r.hand)}`);
  console.log(`  attacker hand spin (deg/s):      ${st(r.spin)}`);
  console.log(`  player's sword hand off its pose (cm): ${st(r.bladeDeg)}`);
  for (const e of r.events) console.log('   ', e);
  if (errs.length) console.log('errors', errs.slice(0, 3));
  await b.close();
})();
