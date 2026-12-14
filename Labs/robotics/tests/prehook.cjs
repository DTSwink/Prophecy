// node tests/prehook.cjs (CHROME / NODE_PATH as tests/hitreaction.cjs; the lab served on 8896)
// lab, per hook: the attacker's hand_l distance to the player's blade line at -8/-4/-2/0 frames before the first body
// contact, sword contacts in -10..0, and the player's facing (hands direction) vs the direction to the attacker at -6
const { chromium } = require('playwright');
(async () => {
  const b = await chromium.launch({ executablePath: process.env.CHROME, args: ['--use-gl=swiftshader', '--enable-unsafe-swiftshader'] }), p = await b.newPage({ viewport: { width: 240, height: 160 } });
  p.on('pageerror', (e) => console.log('PAGEERROR', e.message));
  await p.addInitScript(() => { localStorage.setItem('minilab.simOnAttack', 'true'); localStorage.setItem('minilab.attackTab', 'true'); });
  await p.goto('http://127.0.0.1:8896/index.html');
  await p.waitForFunction('window.minilab && window.minilab.sim && window.minilab.simOn && document.body.classList.contains("attack")', null, { timeout: 240000 });
  await p.evaluate(() => {
    for (const [id, v] of [['atkDefense', 'off'], ['atkAttack', 'hookL'], ['atkBone', 'head']]) { const e = document.getElementById(id); e.value = v; e.dispatchEvent(new Event('change')); }
    const m = window.minilab, names = m.rig.names; window.__log = [];
    window.__probe = (pose, sp) => { try {
      const s = m.sim, f = s.foe; if (!f || f.parked || !s.blade) { window.__log.push(null); return; }
      const P = (bd) => { const o = bd.GetPosition(); return [o.GetX(), o.GetY(), o.GetZ()]; };
      const r = s.blade.GetRotation(), nb = s.phys.bodies.length;
      const sw = s.foeContacts ? [...s.foeContacts.values()].filter((c) => c.p >= nb).map((c) => c.f >= nb ? 'sword' : names[s.phys.bodies[c.f].bone]) : [];
      window.__log.push({ ev: m.hitEv && m.hitEv.cur ? m.hitEv.events.length : 0, who: m.hitEv && m.hitEv.cur ? m.hitEv.cur.victim : '', vp: sp.P[names.indexOf('pelvis')], vhr: sp.P[names.indexOf('hand_r')], vhl: sp.P[names.indexOf('hand_l')],
        bc: P(s.blade), bq: [r.GetX(), r.GetY(), r.GetZ(), r.GetW()], ap: P(f.bodies[s.bodyOf('pelvis')]), hl: P(f.bodies[s.bodyOf('hand_l')]), sw });
    } catch (e) { window.__log.push(null); } };
  });
  await p.keyboard.press('KeyR');
  await p.waitForFunction(() => window.__log.length >= 1200, null, { timeout: 1500000, polling: 1000 });
  const L = await p.evaluate(() => window.__log); await b.close();
  const sub = (a, c) => a.map((x, i) => x - c[i]), add = (a, c) => a.map((x, i) => x + c[i]), sc = (a, k) => a.map((x) => x * k), dot = (a, c) => a.reduce((s, x, i) => s + x * c[i], 0), len = (a) => Math.hypot(...a);
  const qrot = (q, v) => { const [x, y, z, w] = q, u = [x, y, z], cr = (a, c) => [a[1] * c[2] - a[2] * c[1], a[2] * c[0] - a[0] * c[2], a[0] * c[1] - a[1] * c[0]];
    const t = cr(u, v).map((k, i) => k + w * v[i]), t2 = cr(u, t); return v.map((k, i) => k + 2 * t2[i]); };
  const bdist = (x) => { let bd = qrot(x.bq, [0, 1, 0]); if (dot(bd, sub(x.bc, x.vhr)) < 0) bd = sc(bd, -1);
    const b0 = add(x.bc, sc(bd, -0.43)), ab = sc(bd, 0.86), t = Math.max(0, Math.min(1, dot(sub(x.hl, b0), ab) / dot(ab, ab))); return len(sub(x.hl, add(b0, sc(ab, t)))) * 100; };
  const sang = (a, c) => Math.atan2(a[0] * c[2] - a[2] * c[0], a[0] * c[0] + a[2] * c[2]) * 57.3;
  for (let i = 1; i < L.length; i++) if (L[i] && L[i - 1] && L[i].ev > L[i - 1].ev) {
    const at = (k) => L[i + k] || null, x6 = at(-6), toA = sub(x6.ap, x6.vp), hands = sub(sc(add(x6.vhl, x6.vhr), 0.5), x6.vp);
    const sw = new Set(); for (let k = -10; k <= 0; k++) if (at(k)) for (const n of at(k).sw) sw.add(n);
    console.log(`${String(i).padStart(5)} ${L[i].who.padEnd(9)} facing ${sang(toA, hands).toFixed(0).padStart(5)} deg Â· hand->blade line at -8/-4/-2/0: ${[-8, -4, -2, 0].map((k) => at(k) ? bdist(at(k)).toFixed(0) : '-').join(' / ')} cm Â· sword touched before: ${[...sw].join(',') || '-'}`);
  }
})();
